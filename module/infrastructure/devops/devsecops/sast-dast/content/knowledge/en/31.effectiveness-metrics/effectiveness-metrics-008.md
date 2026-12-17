# Comparing Trends Before and After Rule or Policy Changes

## Objectives and Scope of This Lesson

An AppSec team edits a Semgrep rule, causing alerts to jump from 40 to 90. Another team upgrades a CodeQL query suite, and findings drop from 70 to 25. A ZAP pipeline shifts from public pages to authenticated APIs and uncovers far more issues. **Do these count changes mean security improved, degraded, or simply that the measurement instrument changed?**

Two bare numbers cannot answer that. Whenever **detectors, query packs, rule severities, triage policies, CI gates, scan scope, or the application itself change**, measured outputs shift even without fixing a single vulnerability. Responsible trend comparison separates **changes in the subject under test** from **changes in the measurement or evaluation system**.

This lesson belongs to the **Effectiveness Metrics** chapter of module **DEVSECOPS_SAST_DAST**: distinguishing **SAST and DAST**, reading and verifying vulnerabilities, and integrating **Semgrep, CodeQL, and OWASP ZAP in CI/CD**. The topic is measuring **before–after trends** when modifying **rules (rules/queries/models)** or **policies (triage, severity, scope, suppression, gating, cadence)** so outcomes guide sound decisions without obscuring risk.

Prime note: **“Previous Knowledge 299 verified WRITTEN with nonempty Markdown.”** This note merely confirms the preceding lesson was authored and is **not a data source for calculating trends**. This lesson is self-contained and requires neither reading nor modifying prior files.

After this lesson, learners will be able to:

1. Explain why **raw finding increases/decreases** do not equate to true vulnerability increases/decreases.
2. Define **baseline, candidate/treatment, observation window, denominator, cohort, comparator, and guardrails**.
3. Design **paired replays** on identical source/build/fixtures to isolate rule/query effects.
4. Calculate **TP/FP/FN, precision, recall on ground-truth sets, alert churn, coverage, triage lead time, and quality metrics**.
5. Compare **Semgrep, CodeQL, and ZAP** validly within each tool's proper scope.
6. Separate **rule changes** from **policy changes** when assessing PR block rates or severity remappings.
7. Read time series, recognize seasonality, coverage drift, and confounding variables.
8. Use dashboards, acceptance criteria, shadow rollouts, and rollbacks when changes cause regressions.
9. Execute a PoC with case studies, checklists, evidence, and self-check exercises.

> **Safety and Scope:** All assets, results, dates, thresholds, and arithmetic in this lesson are **synthetic examples**, not live reports. Run DAST only against authorized staging/systems under Rules of Engagement (ROE); never use live customer accounts/tokens/data, and never enable ZAP active scans on production without explicit authorization. CLI/YAML/script examples are illustrative and depend on tool versions, rule packs, engines, licenses, and CI integrations. A comparison proves only what it actually measured once **source, scope, denominator, ground truth, provenance, and execution validity** are verified.

## 1. The Measurement System May Change Before the Product Does

### 1.1. Two Numbers, Multiple Explanations

Suppose a Java/Spring repository holds 100 unchanged source files:

| Scan | Semgrep Rules | Raw Alerts | Files Evaluated | Verified Findings |
| --- | --- | ---: | ---: | --- |
| Before | R1 | 20 | 100 | Insufficient triage |
| After | R2 added rule | 37 | 100 | Insufficient triage |

**You cannot conclude 17 new vulnerabilities were introduced.** R2 may have spotted **pre-existing TPs**, emitted FPs, generated multiple locations for one root cause, or altered fingerprints and severities. If 30 files were dropped from scope at the same time, comparing counts becomes even less valid.

### 1.2. What Determines Observed Output

~~~text
Observed detection results
 = f(source/build/runtime state,
     scanner engine and rule/query revisions,
     suppression/severity/triage policies,
     source/route/user coverage,
     authentication and test fixtures,
     timeouts, report parsing and ingestion,
     finding identity and deduplication)
~~~

This is a **conceptual relationship**, not an additive or probabilistic equation. Changing any single factor shifts outputs.

### 1.3. Four Questions to Measure Separately

| Question | Example | How to Measure |
|---|---|---|
| **Better detector?** | Did new Semgrep rule catch more unsafe sinks? | Verified TP/FP, recall on fixtures |
| **Better scan quality?** | Did CodeQL extract an extra module? | Actual vs planned coverage, errors |
| **Better handling policy?** | Faster triage, more accurate gates? | SLA, false block/allow, exceptions |
| **Product actually safer?** | Was SQLi patched and retested? | Confirmed remediation on matching artifact |

A rule update can be superior even as alerts climb. A code fix can cut real flaws even while overall alerts climb from simultaneously expanding the ruleset.

### 1.4. Controlled Comparison

~~~mermaid
flowchart TD
    A["Fixed source, staging, fixtures"] --> B["Baseline rule/policy R1"]
    A --> C["Candidate rule/policy R2"]
    B --> D["Findings + diagnostics + coverage"]
    C --> E["Findings + diagnostics + coverage"]
    D --> F["Normalize and match comparable evidence"]
    E --> F
    F --> G["Paired TP/FP/new/lost + resource metrics"]
    G --> H{"Guardrails and ground truth pass?"}
    H -->|Yes| I["Staged rollout and monitor"]
    H -->|No| J["Hold, tune or rollback"]
~~~

When inputs cannot be frozen, use **observational time-series/cohort analysis** and disclose confounders rather than calling it a controlled experiment.

## 2. Classify the Change Before Picking KPIs

### 2.1. Rules/Queries Alter the Detector

| Change | Output Can Shift Because | Evidence |
| --- | --- | --- |
| Semgrep adds SQL rule | Detects more flows/FPs | Positive/negative fixtures |
| Semgrep removes ignore pattern | Scans additional files | Scope manifest |
| Semgrep INFO → ERROR | Blocking counts rise | Severity mapping |
| CodeQL upgrades query pack | Newly detected/lost results | Query revision + SARIF |
| CodeQL edits source/sink/sanitizer | Dataflow paths change | Source–sink test fixtures |
| CodeQL switches build mode | Extracted modules change | Build/database diagnostics |
| ZAP updates passive rule | HTTP alerts shift | Identical traffic / reproducible test |
| ZAP adds authenticated context | API/role coverage expands | Valid principal/route/handler |

An **engine upgrade** can change parsers/dataflow even when rule text stays untouched. Distinguish engine version, rule revision, and configuration.

### 2.2. Policy Changes How Results Are Handled

Common policy edits:

- Severity → priority mapping.
- PR/release block thresholds.
- False-positive suppressions/ignores/waivers.
- Triage SLAs, ownership, deduplication.
- Scan cadence, rule selection, and minimum coverage.
- ZAP contexts/users/allowed scan modes.
- Risk-acceptance approvals and exception expiries.

Changing policy from `High alerts block PR` to `Critical only` immediately boosts green PR rates—**proving nothing about fixing High vulnerabilities**.

### 2.3. Source/Product Changes the Subject Under Observation

A code fix adding prepared queries cuts real TPs; a new endpoint widens the attack surface. Feature flags, gateway routes, and deployed configs alter runtime even when Git source stays static. Trace **source commit → build artifact → target deployment**.

### 2.4. Changing Multiple Things Together Creates Confounding

~~~text
Week 1: Semgrep R1, 200 files, API v3, 80 PRs
Week 2: Semgrep R2, 280 files, API v4, 130 PRs
~~~

Rising raw alerts cannot be attributed cleanly to R2, newly added files/features, or higher PR counts. To measure **rule effect**, run **paired replay on identical source**. Then observe **operational effect** in live CI with caveats.

### 2.5. Two Complementary Evaluation Stages

1. **Controlled evaluation:** identical code/fixtures/build, varying one rule/query/policy to isolate direct impact.
2. **Live CI process observation:** evaluating diverse PRs/deployments over time to gauge practical utility while accounting for confounders.

Lab results alone do not prove live developer behavior or triage times; live operational results alone do not prove a rule caused the shift.

## 3. Write an Evaluation Charter Before Viewing Outcomes

### 3.1. Testable Hypothesis

> “Rule R2 catches additional ground-truth unsafe SQL flows without losing existing high-severity TPs, keeps FP review within budget, and keeps PR latency within SLO.”

This beats “R2 is effective because alert counts went up.”

### 3.2. Illustrative Internal Charter

~~~yaml
# Internal evaluation schema, not native Semgrep/CodeQL/ZAP config.
evaluation:
  id: "RULE-EVAL-042"
  owner: "appsec-detection"
  change: "semgrep rule R1 to R2"
  comparator: "paired replay on fixed Java fixture source"
  source_revision: "fixture-sha"
  engine_revision: "pinned-semgrep-version"
  baseline_rule: "R1"
  candidate_rule: "R2"
  primary_metric: "recall on labeled fixture set"
  secondary_metrics:
    - "precision on reviewed labeled alerts"
    - "triage minutes per confirmed issue"
  guardrails:
    - "no existing high-impact TP lost"
    - "FP within approved review budget"
    - "file/query coverage no regression"
    - "p95 execution within PR SLO"
  rollout: "shadow -> limited CI -> general"
  rollback: "restore R1 and preserve raw reports"
  approval: "authorized security rule owner"
~~~

For CI gate changes, the primary metric should be **correct block/allow decisions** across labeled PRs/issues. Never use one KPI for every type of change.

### 3.3. Metric Taxonomy

| Type | Question | Example |
| --- | --- | --- |
| Primary | Did the change achieve its goal? | Recall rises to target |
| Secondary | What are the trade-offs? | FPs, latency, triage workload |
| Guardrail | What must never degrade? | Existing critical TPs lost |
| Context | Which background variables shifted? | PR count, KLOC, deployments |
| Decision | Accept or roll back? | Approve / hold / revise |

If the primary metric improves while a guardrail loses a confirmed auth vulnerability, **never auto-approve** merely because average scores rose.

### 3.4. Timestamps to Store

- **Effective-at:** when rule/policy R2 actually took effect.
- **Before window:** valid R1 data.
- **After window:** valid R2 data.
- **Burn-in:** stabilization period for tests/caches/adoption, if used.
- **Decision checkpoint:** pre-defined review time and sample threshold.

Never mix R1 and R2 runs inside the same time bucket without version tags. A cron switching configs mid-week requires **per-run rule revisions**.

### 3.5. Pick the Right Unit of Analysis

Units can be **finding/root cause, labeled fixture, PR, scan assessment, repository, endpoint/role case, day, or week**. Never mismatch units between numerator and denominator: `alerts/PR` is not precision, and `TP/files` is not recall.

### 3.6. Bound the Relevant Population

A Java rule applies only to applicable Java files/languages/sinks; a ZAP cookie rule applies only to responses per contract. Never divide arbitrarily by all static files to make alert density look tiny.

## 4. Baselines, Comparators, and Controlled Design

### 4.1. Paired Replay — Same Sample, Measured Twice

A strong experiment to isolate **pure rule impact**:

~~~text
Fixed source revision X
Fixed scanner engine and global config
Fixed planned modules/files, same build inputs
Fixed labeled positive/negative fixtures

Run A: rules R1 on X
Run B: rules R2 on X

Normalize -> match cases -> compare TP/FP/FN/latency
~~~

This is a **paired evaluation** because every fixture is measured under both rule versions. Changing source, engine, exclusions, or builds simultaneously destroys isolation.

### 4.2. Per-Case Outcome Classification

| Ground-Truth Case | R1 | R2 | Meaning |
| --- | --- | --- | --- |
| TP-A: known vulnerable SQL | Detect | Detect | TP retained |
| TP-B: vulnerable SQL | Miss | Detect | New TP detected |
| TP-C: vulnerable SQL | Detect | Miss | **Lost TP / regression** |
| FP-D: safely parameterized SQL | Alert | No alert | FP removed |
| FP-E: safe code | No alert | Alert | New FP |

Total TPs rising by 1 while losing **critical TP-C** can still be an unacceptable regression. Review **risk weights and root causes** rather than mechanically adding/subtracting aggregates.

### 4.3. Fixed Cohort — Holding Assets Constant Across Periods

~~~text
Comparable core cohort =
  assets with valid baseline runs
  ∩ assets with valid candidate runs
  ∩ same required scanner scope/capabilities
~~~

If 5 new services enter scanning after R2, keep them in a separate **newly covered** bucket. Never fold them into the paired core and credit the detector for the extra alerts.

### 4.4. Matched Cohort When Freezing Is Impossible

In live CI, match groups by language/framework, repo size, business criticality, exposure, PR volume, developer team, scan mode, and tool version. This reduces confounding yet cannot eliminate unobserved variables. State conclusions as **associations under observed conditions** rather than claiming strict causality.

### 4.5. Shadow Evaluation — Not Replacing Required Gates Yet

~~~text
On same PR SHA:
  required old rule R1 -> normal CI decision
  shadow new rule R2 -> artifacts/diagnostics only
  compare both results under controlled normalization

No automatic:
  mute R1 findings
  weaken release rules
  expose sensitive findings to public PR
~~~

Shadow mode cuts rollout risk, provided artifacts carry separate version tags to **avoid double-counting alerts**. When running on untrusted PRs, enforce safe token/permission models.

### 4.6. A/A Testing Measurement Stability

Prior to A/B testing R1–R2, run R1 **twice** on identical source/fixtures/configs. If outputs differ due to nondeterminism, timeouts, caching, parsers, random ordering, or unstable fingerprints, fix **measurement reliability** before interpreting subtle deltas.

### 4.7. Policy Changes Should Replay Historical Data

When editing PR block thresholds:

1. Collect normalized findings/technical verdicts for the same PR cohort.
2. Evaluate **old decision rule** and **candidate rule** on identical inputs.
3. Compare block/allow/review outcomes.
4. Review every disagreement, especially **confirmed critical issues newly allowed**.
5. Run negative controls: scanner failure, expired waiver, stale report.
6. Promote to required gate only after approval.

Comparing last month's vs this month's block rate **does not isolate policy effects** because PR and finding mixes change.

## 5. Choosing Meaningful Denominators and Before–After Windows

### 5.1. Varying PR Counts Distort Raw Alert Counts

Last week had 10 PRs; this week had 200 PRs. Raw alerts jumping 5× can still accompany **lower alerts per PR**. Report **counts, rates, and exposure opportunities** together rather than picking whichever looks nicest.

### 5.2. Common Denominators

| KPI | Numerator | Denominator | Limitation |
| --- | --- | --- | --- |
| Raw alert density | Unique candidates | KLOC of source actually scanned | Code mix and generated code |
| TP yield / assessment | Verified TPs | Valid comparable runs | Review selection bias |
| Alert load / PR | New in-scope candidates | Validly scanned comparable PRs | PR size/churn variance |
| FP share | Reviewed FPs | Reviewed TP + reviewed FP | Excludes unknowns; sampling bias |
| Valid assessment rate | Valid completed obligations | Required obligations due | Does not prove code safe |
| Correct block rate | Correct blocks | Labeled must-block cases | Needs policy ground truth |
| DAST route coverage | Valid role-route-method cases | Planned authorized cases | Does not measure bug discovery |
| Fix verification rate | Verified remediations | Confirmed issues due for retest | Misses unknown unfound bugs |

**KLOC** (thousand lines of code) is skewed by generated/vendor files; specify counting rules. Source files, lines of code, and application endpoints are **distinct units**—never sum them into one denominator.

### 5.3. Example Where Count Rises While Density Drops

~~~text
Before:
  40 alerts / 200 evaluated KLOC = 0.20 alerts/KLOC
After:
  55 alerts / 400 evaluated KLOC = 0.1375 alerts/KLOC
~~~

The falling rate does not prove R2 improved; the extra 200 KLOC could be generated code or sink-free modules. Check **same-cohort paired results** and module/sink mixes.

### 5.4. One Run Is Not a Uniform Unit

A 15-second Semgrep changed-file check differs from a 35-minute full CodeQL build, and a ZAP public baseline differs from authenticated role testing. Never divide `alerts / all scans` to claim precision or effectiveness. Stratify by **tool/mode/language/revision/source scope** and quality.

### 5.5. Report Both Valid Assessments and Failed Attempts

Maintain two layers:

~~~text
Detection effectiveness:
  comparable valid assessments
  reviewed cases and known fixtures

Operational reliability:
  all required obligations and attempts
  including FAILED, SKIPPED, CANCELLED, PARTIAL
~~~

Exclude failed scans from precision denominators, yet **never erase failures from operational dashboards**. Reporting only valid runs could show 10/10 valid while 90 jobs silently skipped.

### 5.6. Lock Observation Windows Upfront

For example, fix **4 weeks before, 4 weeks after**, or a minimum case count by design. Record effective dates, stabilization, release cycles, maintenance, and exclusions. Never adjust windows after seeing outcomes; exclusions must follow **pre-registered rules**.

### 5.7. Policy Denominators Follow Decision Opportunities

A PR gate operates per PR; a full scan due obligation operates per service/interval; a finding SLA evaluates **confirmed cases with due dates**. Never divide `blocked PRs / all tool alerts` as a decision accuracy rate.

## 6. Ground Truth, TP/FP/FN, and Precision/Recall

### 6.1. Labels to Separate

| Label | Meaning | Evidence Source |
| --- | --- | --- |
| **True Positive (TP)** | Scanner flagged a genuinely vulnerable in-scope case | Reviewer + vulnerable fixture/code/behavior |
| **False Positive (FP)** | Scanner alerted yet verified case violates no policy | Reviewer + safe context/negative fixture |
| **False Negative (FN)** | Vulnerable benchmark case missed by scanner | Known-positive ground truth + valid run |
| **True Negative (TN)** | Safe benchmark case tested and unflagged | Known-negative fixture |
| **Unknown** | Insufficient evidence for verdict | Needs investigation |
| **Not evaluated** | Invalid scan or case uncovered | Coverage/quality gap |

Never call **Not evaluated = TN**, and never assume every raw alert = TP. A CodeQL run missing module extraction cannot mark bugs in that module as detector FNs; first and foremost it is an **assessment coverage failure**.

### 6.2. Precision Formula

\[
\text{Precision}=\frac{TP}{TP+FP}.
\]

This measures precision inside the **methodically labeled alert sample**, not “% tool accuracy system-wide” when only High alerts got reviewed. If only High alerts are triaged, label it **precision of the reviewed subset** and note selection bias.

### 6.3. Recall Formula

\[
\text{Recall}=\frac{TP}{TP+FN}.
\]

Recall can only be estimated against a **known-vulnerable population** or controlled ground-truth design. In live repos where total bugs are unknown, never divide `TP / all alerts` as recall. Never announce “CodeQL recall 99%” solely from the alerts it happened to find.

### 6.4. F1 and Trade-Offs

\[
F_1=2\cdot\frac{Precision\cdot Recall}{Precision+Recall}.
\]

F1 summarizes precision and recall on meaningful labeled samples. It **does not reflect the business impact** of a lost critical TP and never replaces security guardrails. Track **weighted risk / critical-case retention** separately rather than optimizing F1 blindly.

### 6.5. Complete Numerical Example

Suppose a fixture set contains **30 vulnerable cases and 70 safe cases**, all pre-labeled. Normalized results yield:

| Confusion Outcome | R1 | R2 |
| --- | ---: | ---: |
| TP | 18 | 24 |
| FN | 12 | 6 |
| FP | 14 | 18 |
| TN | 56 | 52 |
| Total labeled cases | 100 | 100 |

For R1:

\[
Precision_{R1}=\frac{18}{18+14}=56.25\%.
\]

\[
Recall_{R1}=\frac{18}{30}=60\%.
\]

For R2:

\[
Precision_{R2}=\frac{24}{24+18}\approx57.14\%.
\]

\[
Recall_{R2}=\frac{24}{30}=80\%.
\]

R2 lifts recall by **20 percentage points** while FPs rise from 14 to 18. Never call the 6 newly caught TPs 6 newly introduced bugs: this is a **same-source fixture replay**, meaning those vulnerable cases already existed and the detector now catches them.

### 6.6. Never Evaluate Detectors Only on Trivial Fixtures

Benchmarks require:

- Positive fixtures reflecting real code patterns/framework versions.
- Negative fixtures including sanitizers/validators/authz guards.
- FP-prone variants: safe wrappers, prepared statements, trusted constants.
- FN-prone variants: interprocedural call chains, polymorphism, generated routes.
- Cases beyond samples written by the rule author.
- **Holdout fixtures** for final checks to prevent overfitting.

A rule scoring 100% on 5 author-picked samples **does not represent the entire application**.

### 6.7. Losing One Critical TP Can Still Be Unacceptable

Suppose R2 catches 6 new TPs yet drops a confirmed critical SQL injection that R1 caught. Even though overall recall climbed, the security rule owner must assess the **lost-case regression**—holding, rolling back, or fixing the query first. **Averages must never mask severity/criticality guardrails.**

### 6.8. Distinguishing FP Rate and FP Share

On benchmarks with TNs:

\[
\text{False Positive Rate}=\frac{FP}{FP+TN}.
\]

Meanwhile `FP/(TP+FP)` is **false-discovery proportion** within reviewed alerts, not population-wide FPR over safe code. Never use the terms interchangeably, especially when negative cases lack representative sampling.

### 6.9. Review Sampling Can Introduce Bias

Triaging only High alerts prevents directly generalizing FP rates to all alerts. Use **stratified sampling** by severity/language/service/rule and report confidence intervals when sample sizes and statistics warrant; with small samples, report **descriptive estimates** with explicit limits.

### 6.10. DAST Has Its Own Ground Truth

With ZAP:

- Missing security header alerts depend on actual responses, contexts, and policies.
- Authenticated scans must use valid test users and reach handlers.
- BOLA requires A/B role/object tests; browser spiders do not prove authorization.
- Captured HTTP traffic can replay through passive rules if the ZAP/add-on/version supports the workflow; never assume every passive result replays identically.
- Active tests run strictly on staging/fixtures covered by ROE.

Never measure ZAP recall on a suite containing only HTTP response headers and conclude it evaluates business logic.

## 7. Assessment Records: Provenance and Validity

### 7.1. Required Fields Before Plotting Trends

~~~yaml
# Internal measurement schema, not native Semgrep/CodeQL/ZAP.
assessment:
  id: "ASSESS-042"
  tool: "semgrep"
  engine_version: "pinned-engine-R5"
  rule_revision: "ruleset-R2"
  policy_revision: "policy-P3"
  source_commit: "commit-sha-placeholder"
  build_artifact: "image-digest-if-applicable"
  target_environment: "source-only"
  assessment_type: "SAST_FULL"
  planned_scope:
    files: 200
    query_ids: ["RULE-01", "RULE-02"]
  observed_coverage:
    evaluated_files: 200
    rules_loaded: 2
    quality: "COMPLETE"
  execution:
    process: "COMPLETED"
    parser_errors: 0
    report_integrity: "VALID"
  results:
    raw_candidates: 14
    unique_cases: 9
    triage_status: "PARTIAL"
  evidence_ref: "restricted/assessments/042"
~~~

Without `rule_revision`, you cannot segment time series accurately at policy boundaries. Without `source_commit` and coverage, you cannot tell whether alerts fell from code fixes or scanning the wrong source.

### 7.2. Additional CodeQL Provenance

For CodeQL, also store:

- CLI/Action version and language/build mode.
- Database creation and **actual extracted modules**.
- Query pack name/revision and model dependencies.
- Query execution errors, warnings, and timeouts.
- SARIF `runs[]`, `tool.driver.rules`, `results[]`, plus schema/consumer assumptions.
- Source path/line mappings and run commit.
- Upload status **separate from** analysis status.

A SARIF with `results: []` while the payments module lacked extraction is incomparable in a full-repo trend.

### 7.3. Additional ZAP Provenance

- Approved staging host/ROE and image/deployment digest.
- ZAP core/add-on/browser/driver versions.
- Context includes/excludes, auth method, and test user/role.
- Planned vs HTTP-observed routes/methods.
- Handler reachability and 401/302/429/WAF conditions.
- Passive/active job types, rule revisions, and report quality.
- Request budget, stop reason, and cleanup outcome.

**Never store credentials, cookies, bearer tokens, or real PII** inside trend-analysis dashboards.

### 7.4. CI Failures Must Never Become Zero Findings

Cases:

| Status | Usable as a Zero-Result Observation? |
| --- | --- |
| Valid scan, required scope, 0 results | Yes, within evaluated scope |
| Semgrep ruleset failed to load | **No** |
| CodeQL extraction missing required module | **No for full scope** |
| ZAP hit login only, required API unreached | **No for protected scope** |
| Scanner timed out before finishing | **No**; retain partial evidence separately |
| SARIF upload failed while local analysis valid | Yes for local analysis while logging ingestion failure; never treat empty UI as zero |
| Required job skipped | **No** |

A tool error flattened into `[]` by a parser creates **false improvement** on charts. Reject or surface the gap openly.

### 7.5. Compare Only Observations of Equivalent Quality

Run R1 covered 100% of rules and source; Run R2 covered 65% of files. Never compare raw totals as equivalents. Options:

1. Restore coverage and rerun R2.
2. Compare the **intersection scope** covered by both, while reporting missing coverage separately.
3. Halt decisions if the missing portion holds critical components.

Never clean up charts by **deleting hard-to-scan modules** without logging coverage loss.

### 7.6. Raw Artifacts and Access Control

SARIF/JSON/HTTP History can expose source snippets, URLs, test data, and auth headers. Use restricted artifact storage, redaction, and retention policies. Dashboards should reference **immutable evidence IDs** rather than pasting raw secrets into PR comments.

## 8. Normalizing and Matching Findings Before Trending

### 8.1. Raw Alerts, Occurrences, and Root Causes

One SQL injection root cause can produce:

- Multiple locations calling the same unsafe helper across endpoints.
- Two alert IDs from Semgrep and CodeQL.
- Repeated sightings across 20 PRs.
- Fresh fingerprints from shifted line numbers.
- High alerts after policy remapping where previously they were Medium.

Summing **every raw event** bloats dashboards without reflecting unique root causes. Maintain two metrics: **raw observations** and **normalized unique cases**.

### 8.2. Matching Keys Need More Than File + Line

~~~yaml
# Internal finding normalization schema.
finding:
  canonical_id: "CASE-SQL-042"
  detector:
    tool: "codeql"
    original_rule_id: "java/example-sql-query"
    rule_revision: "Q2"
  affected_component: "payment-service"
  source_location:
    path: "src/main/java/example/PaymentRepository.java"
    start_line: 80
  semantic_identity:
    source_kind: "request-parameter"
    sink_kind: "sql-execution"
    call_path: "controller-to-repository"
    vulnerable_fixture_id: "PAY-SQL-A"
  observation_id: "RUN-043-RESULT-2"
  technical_verdict: "CONFIRMED"
~~~

`canonical_id` requires review/correlation by source/sink/path and ownership. **Never rely solely on path+line**, since adding an import shifts line numbers; nor merge every SQL alert in one file if their sinks differ.

### 8.3. Matched/Moved/New/Lost Matrix

| Status | Condition | Metric to Report |
| --- | --- | --- |
| **Retained** | Same semantic case in R1 and R2 | Stable detection |
| **Newly detected** | Ground truth on source X, caught only by R2 | Candidate detector improvement |
| **Lost** | Confirmed case caught by R1, missed by R2 | Regression candidate |
| **Resolved FP** | Safe case flagged by R1, silent in R2 | Precision improvement |
| **Introduced FP** | Safe case flagged by R2, silent in R1 | Review burden |
| **Moved/renamed** | Same root cause yet line/rule/fingerprint changed | Do not count as newly introduced bug |
| **Uncomparable** | Missing coverage/query/tool behavior | Quality gap; do not compute delta |

A newly detected case lacking a verdict stays **`NEW_UNTRIAGED`**, never auto-TP.

### 8.4. Normalization Must Preserve Severity/Rule Provenance

Retain:

~~~text
originalRuleId, originalSeverity, originalMessage
normalizedCanonicalId, policyPriority, technicalVerdict
firstObservedAt, currentObservedAt
sourceCommit, rulePackRevision, scanScope
~~~

When policy promotes High→Critical, **`originalSeverity`** explains the shift. Analysts seeing only mapped severity cannot separate mapping changes from detector shifts.

### 8.5. Distinguishing Source Fixes from Disappeared Findings

A case absent in R2 can result from:

1. Genuine code fix.
2. Rule logic changed and stopped matching.
3. Scanner failed to load rule.
4. Source/module excluded.
5. Same root cause shifted fingerprint/line.
6. Report ingestion failed.
7. ZAP failed auth or never reached the URL.

Before setting **`FIXED_VERIFIED`**, run source/handler tests and same-scope regressions. On identical fixed source X, if R1 detects and R2 misses, that is **lost detection**, never “code fixed.”

### 8.6. Deduplicating Between Semgrep and CodeQL

If Semgrep and CodeQL both flag unsafe SQL construction:

~~~text
Semgrep observation: SEM-RUN-1-17
CodeQL observation: QL-RUN-2-04
Canonical finding: CASE-SQL-042 (one root cause)
~~~

This **does not** mean both tools catch the same bugs everywhere. Use two charts: per-detector results and canonical risk cases. Keep per-tool provenance and avoid double-counting root causes in remediation backlogs.

### 8.7. Never Call Duplicates False Positives

Two alerts on one TP are **duplicate observations**, not FPs. Define alert-level vs case-level precision upfront. If R2 deduplicates better, raw alerts fall while **TP detector capability stays constant**.

## 9. Comparing Semgrep Rule Changes

### 9.1. Variables Held Constant in Paired Tests

- Semgrep CLI/engine mode/version.
- Same source revision and selected languages.
- Same planned files (no ignore changes outside the test).
- Same rules except R1 vs R2 under evaluation.
- Same repo config, dependency context, and parser behavior.
- Comparable runner resource limits.
- Same positive/negative fixtures and triage methodology.

If the change strictly **adds a rule**, report `new rule coverage` rather than advertising whole-ruleset precision without re-evaluating existing rules.

### 9.2. Example of a Clean Rule Change

Suppose R1 flags direct Java string concatenation into SQL execution, while R2 adds sanitizer/dataflow handling. On fixtures:

~~~java
// Synthetic vulnerable fixture: unsafe string concatenation.
String sql = "SELECT id FROM orders WHERE id = '" + idFromRequest + "'";
Statement statement = connection.createStatement();
statement.executeQuery(sql);

// Synthetic safe negative fixture: parameterized query.
PreparedStatement safe = connection.prepareStatement(
    "SELECT id FROM orders WHERE id = ?");
safe.setString(1, idFromRequest);
safe.executeQuery();
~~~

This example illustrates **educational ground truth** only. You do not need to exploit a real database to verify the scanner. R2 must detect the vulnerable case and stay silent on the safe prepared statement, per the expected contract.

### 9.3. Fixture Matrix Should Cover Variants

| Fixture | Ground Truth | What to Observe |
| --- | --- | --- |
| SQL-01 direct concat | Vulnerable | TP retained/new |
| SQL-02 helper method concat | Vulnerable | Dataflow reachability |
| SQL-03 prepared statement | Safe | FP avoidance |
| SQL-04 constant SQL only | Safe | FP avoidance |
| SQL-05 wrapped untrusted input | Vulnerable | Sanitizer/source model |
| SQL-06 validated whitelist for fixed field | Depends on exact contract | Reviewer-approved expectation |
| SQL-07 generated source | Depends on scanner scope | Coverage labels |
| SQL-08 same sink moved lines | Same case | Fingerprint stability |

A rule passing SQL-01 yet failing SQL-02/05 must not claim “comprehensive SQLi coverage.”

### 9.4. Semgrep Results Must Separate Engine and Rulepack

Upgrading `semgrep-version 1.x→1.y` (hypothetical) and `ruleset R1→R2` together shifts both parser and taint semantics. Run a **factorial/simple replay** if resources allow:

| Run | Engine | Rule | Goal |
| --- | --- | --- | --- |
| A | E1 | R1 | Baseline |
| B | E1 | R2 | Rule effect |
| C | E2 | R1 | Engine effect |
| D | E2 | R2 | Combined effect |

Never assume every engine supports every rule syntax; mark unsupported pairs **`NOT_COMPARABLE`**.

### 9.5. Never Tune Rules Simply by Suppressing “Noisy” Findings

Suppressions cut review load yet can hide critical sinks. Every `ignore` requires:

- Reason, owner, scope, and expiry/review trigger.
- Negative fixture proving the safe case.
- Positive control ensuring no wider vulnerable path is suppressed.
- Separate raw pre-suppression and displayed counts.

Rising suppressions paired with falling TP discovery warrants investigation, not praise for precision.

### 9.6. PR Latency and Review Workload

Compare:

~~~text
p50/p95 Semgrep execution on paired fixture PRs
New raw candidates per PR
Reviewed FP per 100 comparable PRs
Confirmed TP per 100 comparable PRs
Triage minutes per confirmed TP
Previously confirmed TP lost count
~~~

If R2 boosts recall yet pushes PR p95 past SLO, tune scheduling/engines/scope while keeping **required critical checks**. Never weaken security policy to hit speed scores.

## 10. Comparing CodeQL Query Packs, Models, and SARIF

### 10.1. Three Distinct CodeQL Data Layers

1. **Database extraction:** did source/JDK/build/languages/modules enter the code database?
2. **Query analysis:** did approved query suites and source/sink/sanitizer/guard models run cleanly?
3. **SARIF/consumer:** were findings/locations/codeFlows exported, ingested, and rendered accurately?

A bare `CodeQL alert count` chart missing these three layers misleads readers.

### 10.2. Example of Missing Results Due to Omitted Module

~~~text
Before (Q1):
  commit: X
  extracted modules: api, domain, payments
  queries: all required
  valid source findings: 12

After (Q2):
  commit: X
  extracted modules: api, domain
  queries: all required
  visible findings: 4
~~~

Never say “Q2 reduced vulnerabilities by 8” when the `payments` module was missing. Q2 output is **`PARTIAL ASSESSMENT`**; fix extraction or compare the intersection scope alongside the explicit coverage gap.

### 10.3. Query/Model Updates on the Same Database

When versions permit, analyze the **same compatible code database** with Q1 and Q2 sequentially, recording:

- Database ID, source revision, and extraction completeness.
- CLI version and query pack dependencies.
- Query suite names/revisions.
- Per-query diagnostic errors/timeouts.
- Original SARIF rule IDs/locations/codeFlows.

If a query pack requires a different database schema/version, build compatible databases and **verify equivalence**. Never force mismatched runs just to generate numbers.

### 10.4. SARIF Can Contain Multiple Runs and Results

A SARIF file can contain multiple `runs[]`, each carrying tools/rules/results. Normalizers must:

- Parse the exact SARIF version/expected schema.
- Avoid reading only `runs[0]` and dropping the rest when plans emit multiple runs.
- Preserve original query IDs and file/line mappings.
- Verify results belong to the current commit/source tree.
- Separate analysis results from upload/host ingestion.
- Never turn parse/upload errors into zero findings.

Never equate **valid SARIF** with a **complete code database**. Data integrity and scan coverage are two separate checks.

### 10.5. CodeQL Dataflow Edits Can Improve or Regress

Example sanitizer model update:

~~~text
Q1:
  12 TP, 9 FP on labeled benchmark
Q2:
  15 TP, 4 FP
  but 1 old critical TP no longer detected
~~~

Keep an **`old-critical-case lost`** list and let reviewers enforce policy guardrails. A model mistakenly treated as a sanitizer can sanitize real tainted flows—verify with positive fixtures.

### 10.6. CodeQL Metrics to Include

| Metric | Meaning |
| --- | --- |
| Expected vs extracted modules | Scope validity |
| Successful required queries | Analysis completeness |
| New/retained/lost canonical cases | Detector change |
| Verified TP/FP on labeled set | Precision/recall estimate |
| Analysis CPU/time/memory | Operating cost |
| SARIF integrity and ingestion | Delivery quality |
| Findings linked to fix revisions | Remediation evidence |

Zero findings from a query can be valid; zero because a query **failed to run** or a module **was not extracted** is invalid for trends.

### 10.7. Do Not Infer Runtime Testing from CodeQL

CodeQL is **SAST**; it does not prove REST handlers are reachable in deployment or runtime AuthZ holds. Cross-reference with ZAP only after mapping `source→image→deployed revision` and using a shared issue taxonomy; still report **source coverage** and **runtime coverage** separately.

## 11. Comparing ZAP Results When Changing Rules or Scope

### 11.1. ZAP Requires Controlling Input Traffic

Changing a ZAP passive rule while simultaneously changing Spider/AJAX Browser traversal introduces confounding. To measure rule effectiveness, prefer **identical request/response fixtures** or **controlled staging replays** where ZAP/version supports them. When exact replay is unavailable, note limitations and compare matched routes/roles.

### 11.2. One Scan Has Two “Totals”

~~~text
Number of unique HTTP requests/route-role cases observed
Number of alerts raised on observed traffic
~~~

If an authenticated browser hits 20 new APIs, rising alerts may reflect **coverage expansion**, not worse passive rules. Report **alerts by route/role cohort** separately from **previously unreachable paths**.

### 11.3. Scope/Context/User Are Measurement Variables

| Variable | Before | After | Consequence |
| --- | --- | --- | --- |
| User | Anonymous | Customer-A fixture | Protected APIs may surface |
| Route scope | Public HTML | Public + authorized API | Denominator expanded |
| Browser | Traditional Spider | AJAX/scripted browser | More JS-generated requests |
| Passive rules | Default subset | Reviewed expanded set | New alert classes |
| Active scan | Not approved | Separately approved staging | Different risk/traffic; do not mix |
| Backend deployment | R8 | R9 | Product behavior shifted |

More ZAP alerts after a change do not prove **new vulnerabilities**; earlier runs may simply never have reached those APIs.

### 11.4. Positive Baseline for Authenticated Traffic

To compare route `GET /api/v1/orders`:

- Target matches staging artifact.
- Customer-A fixture authenticated.
- Profile endpoint returns identity A.
- Orders request reached the app handler with valid fixture data.
- ZAP History/passive scan holds the real response.
- No SSO login HTML, WAF challenges, or 429s.

If baseline fails, **do not count the route as evaluated**. Requests blocked before the handler corrupt denominators.

### 11.5. HTTP Status vs Authorization

A `403` returned by a WAF when B attempts to read A's object is **insufficient** to prove application-level BOLA protection. You need valid identity B, existing object A, authorized fixtures, and handler/policy evidence. Spider/passive rules never replace negative authorization tests.

### 11.6. Separate Passive vs Active Trends

Passive scanning analyzes observed traffic. Active scanning sends probe payloads inside approved scope with side-effect risk. Never compare **active findings after** against **passive-only findings before** and credit rule packs for the jump.

Active scanning requires ROE, test data, request budgets, and stop/cleanup rules. **Never deepen active scanning just to inflate sample size** without authorization.

### 11.7. Appropriate ZAP Metrics

- Valid route/method/role coverage, not just Site Tree URL count.
- Passive rule execution/progress and newly detected header/cookie alerts.
- Confirmed vulnerability rate **within reviewer-evidenced sets**.
- Authentication baseline success and missing context counts.
- Rate-limited/timeout/WAF/out-of-scope stop events.
- DAST request volume, duration, and server impact.
- Response fingerprint/target build drift.

A run showing 0 alerts that hit only `/login` must report **`COVERAGE_GAP`**, not `DAST_CLEAN`.

## 12. Comparing CI/CD Security Policy Changes

### 12.1. Policy Is a Decision Engine, Not a Detector

A CI gate consumes:

~~~text
Inputs:
  validated scanner assessments
  confirmed findings and severity/priority
  coverage requirements
  risk acceptance and waiver state
  source/build/deployment provenance

Decision:
  ALLOW / BLOCK / REVIEW / INCOMPLETE
~~~

When changing thresholds or waiver rules, the detector stays untouched. Measure **decision quality** instead of alert counts.

### 12.2. Before–After Threshold Example

| PR Case | Ground-Truth Policy | Old Gate P1 | New Gate P2 |
| --- | --- | --- | --- |
| Confirmed Critical issue | Must block | Block | Block |
| Confirmed High issue, policy says block | Must block | Block | **Allow — wrong** |
| Verified FP only | Allow | Block | Allow |
| CodeQL extraction failed | Block/review quality | Block | **Allow — wrong** |
| Valid clean scans in approved scope | Allow | Allow | Allow |
| Waiver expired | Block/review | Block | Block |

P2 cut false blocks on FPs, yet **falsely allowed** a High bug and a scanner failure: unacceptable if policy mandates blocking. A **higher green PR rate** is insufficient for approval.

### 12.3. Gate Confusion Matrix

Label each PR's ground truth:

- **Must-block** per approved security/quality policy.
- **Allowed** after valid evaluation.
- **Review-required** per workflow.

If binarizing to Block vs Allow, define upfront how Review/Incomplete map—never fold Review into Allow just to boost accuracy. Count **false allows** and **false blocks** separately, with a hard guardrail on confirmed criticals.

### 12.4. Safe Weighted Replay

~~~yaml
# Policy comparison fixture, not native CI config.
decision_test:
  pr_id: "PR-FIXTURE-07"
  source_sha: "fixture-sha"
  assessment_quality: "COMPLETE"
  confirmed_findings:
    - {id: "SEC-HIGH-01", priority: "HIGH", disposition: "OPEN"}
  old_decision: "BLOCK"
  proposed_decision: "ALLOW"
  expected_by_approved_policy: "BLOCK"
  verdict: "POLICY_REGRESSION_FALSE_ALLOW"
~~~

You do not need to scan production to catch logic errors like this. Use **labeled synthetic findings** and an offline policy evaluator.

### 12.5. Measure Triage SLAs and Ownership Before–After Too

If a policy routes ownership straight to service teams, expect drops in:

- Time-to-first-triage.
- Time to technical verdict.
- Duplicates / misrouted tickets.
- Time to fix verification.

Always monitor PR/alert volume, severity mix, and analyst capacity. A lower median achieved by **suppressing hard cases** is not genuine improvement.

### 12.6. Waivers Must Not Be Used to Shrink Block Counts

Broadening auto-waiver policies drops block rates, yet:

- Waivers require independent approvers, scope, expiry, and controls.
- Scanner outage waivers differ from accepted vulnerability risks.
- Expired waivers must revert to review/block per policy.
- Confirmed TPs remain in the backlog, never converted to FPs.

Dashboards should separate **allowed after valid clean assessment** from **allowed under approved risk acceptance / assessment waiver**, never merging both into “clean”.

### 12.7. Limits When Comparing PR Throughput

If weekly PR volume rises after a policy shift, sprint cycles, staffing, or automation may be responsible. Never credit the gate alone without **matched cohorts/covariates**. Verify policy correctness via replay first, then monitor throughput time series.

## 13. Time-Series Analysis and Uncertainty

### 13.1. Two Totals Are Insufficient

~~~text
Before month: 120 alerts
After month:   80 alerts
Unsupported claim: "Security improved by 33%."
~~~

Raw alert change is `(80−120)/120 = −33.3%`, **not** a drop in vulnerabilities. It could reflect fewer PRs, disabled rules, excluded sources, or genuine fixes.

### 13.2. Keep Time Buckets Consistent

Each week report **valid PR scans, unique comparable alerts, reviewed TP/FP/Unknown, source/route coverage, tool failures, PR/release volume, rule/policy revisions, and reviewer capacity**. Never compare a 2-day partial week against a full 7-day week without flagging incomplete windows.

### 13.3. Hypothetical Trend Table

| Week | Rule | Valid PR Scans | Unique Alerts | Alerts/100 Valid Scans | Tool Failures |
| --- | --- | ---: | ---: | ---: | ---: |
| W−4 | R1 | 50 | 25 | 50.0 | 0 |
| W−3 | R1 | 60 | 27 | 45.0 | 1 |
| W−2 | R1 | 40 | 24 | 60.0 | 0 |
| W−1 | R1 | 50 | 24 | 48.0 | 0 |
| W+1 | R2 | 80 | 32 | 40.0 | 0 |
| W+2 | R2 | 90 | 36 | 40.0 | 2 |
| W+3 | R2 | 70 | 35 | 50.0 | 0 |
| W+4 | R2 | 80 | 40 | 50.0 | 0 |

Before: **100 unique alerts / 200 valid scans = 50 alerts/100 scans**. After: **143 / 320 = 44.6875 alerts/100 scans**. You can state only that **the rate fell in this simulated dataset**—not that R2 improved or real bugs dropped.

### 13.4. Tool Failures Must Still Appear on Dashboards

W+2 had two scanner failures excluded from the valid denominator. They still belong in **operational reliability**. If a failure was a mandatory scan on a security-sensitive PR, CI policy may need to block/review rather than treating it as a zero-alert run.

### 13.5. Interrupted Time Series Conceptually

With enough pre/post points, one can model:

\[
Y_t=\beta_0+\beta_1 t+\beta_2 I_{\mathrm{post},t}
 +\beta_3 (t-t_0)_+ + \varepsilon_t,
\]

where `Y_t` is the pre-defined metric rate, `β_1` is baseline trend, `β_2` is the level shift at cutoff, and `β_3` is the slope change. Check **autocorrelation, seasonality, concurrent interventions, and sample size**; four points per side are too few for strong conclusions.

### 13.6. Difference-in-Differences with a Control Cohort

When one service group adopts R2 while a comparable group stays on R1:

\[
\Delta_{\mathrm{DiD}} =
(Y_{\mathrm{treated,after}}-Y_{\mathrm{treated,before}})
-
(Y_{\mathrm{control,after}}-Y_{\mathrm{control,before}}).
\]

Verify **parallel-trends assumptions**, shared dependencies, spillover, and composition shifts. Never claim causality from DiD if the control group experienced R2 spillover or concurrent changes.

### 13.7. Uncertainty and Small Samples

A rule catching 2 TPs out of 3 reviewed alerts cannot claim “66.7% precision with certainty.” Report:

- Counts of TP/FP/FN/Unknown and sampling method.
- Cohort size, observation window, and tool errors.
- Absolute percentage-point change and relative change.
- Confidence intervals when methods/samples fit; otherwise cautious descriptive notes.
- Lost critical cases even when aggregates improved.

**P-values do not override risk guardrails**: a lost confirmed critical TP demands review regardless of sample size.

### 13.8. Paired Binary Cases and McNemar's Test (Advanced)

On identical ground-truth cases, count `b` = R1 miss / R2 detect and `c` = R1 detect / R2 miss. McNemar's test fits **paired binary outcomes** when assumptions hold; for small discordant counts use exact variants. Whatever the test, reviewers must inspect **every critical case inside `c`** rather than trusting p-values alone.

### 13.9. Severity Remapping Shifts Charts Without Changing Detectors

A policy moving Medium→High spikes High-alert counts with zero new canonical bugs. Keep **original tool severity, policy priority, and unique case counts** distinct.

## 14. Measurement Biases and Statistical Traps

### 14.1. Simpson's Paradox

Aggregate precision can climb while every service's precision falls, if post-policy low-FP groups grow as a share of total volume. Report **by service/language/rule family/tier** alongside paired cohorts. Use weighted aggregates only with pre-locked, justified weights.

### 14.2. Survivorship Bias

Counting only succeeding pipelines omits huge repos, CodeQL extraction failures, or authenticated ZAP scans that stalled before reaching APIs. Pair detector panels with **quality-failure panels** and overdue obligations.

### 14.3. Triage Selection Bias

Reviewing only High alerts yields precision solely for the **reviewed High sample**. Use stratified random sampling across severity/service/rule to estimate wider precision; show Unknown counts and sampling methods.

### 14.4. Regression to the Mean

Changing rules right after an anomalous alert spike makes the next week drop naturally. Evaluate across multi-week buckets, baseline trends, and event windows rather than comparing one peak against one trough.

### 14.5. Seasonality and Releases

Release freezes, sprint rhythms, staffing shifts, upstream dependencies, build caches, and deploy frequency affect raw alerts, scan latency, and triage. Annotate **release/deploy/PR volumes** to contextualize swings.

### 14.6. Pre-Agreed Burn-In

New policies can cause alert spikes while owners adapt. You may define a **burn-in** period prior to steady-state KPIs, yet confirmed critical findings spotted during burn-in must still be handled per policy rather than exempted.

### 14.7. Goodhart's Law

When “few alerts” becomes the KPI, teams suppress; when “many scans” becomes the KPI, teams run empty scans; when “fast PRs” becomes the KPI, teams drop deep SAST. Enforce **counterbalances**: valid coverage, retained TPs, scanner errors, overdue counts, triage time, and verified remediation.

### 14.8. Holdout Leakage

If rule authors tune against the whole benchmark, high scores reflect overfitting. Keep holdouts separated alongside variants and independent reviewer labels. Track tuning rounds for honest evidence.

### 14.9. Concurrent Rule Updates and Code Fixes

Rules update Tuesday and source patches land Thursday: weekly charts conflate both effects. Store **per-run `effective-at`, rule revisions, source commits, and deployment identities**; use paired replay for rule effects and fix regressions for product effects.

### 14.10. Feature Flags and Runtime Drift

An SPA route behind a feature flag turned off in R1 and on in R2 lets ZAP see a brand-new API. That is a **coverage/product-state change** before it is a detector effect. Never mark R1 as a false negative when the route was unreachable under authorized scope without checking conditions.

## 15. KPIs Measuring Rule and Policy Effectiveness

### 15.1. Detection Quality

| KPI | Definition | Condition |
| --- | --- | --- |
| TP retention | Known R1 TPs still caught by R2 | Same source/scope |
| Newly detected verified TP | Known vulnerable cases newly caught by R2 | Reviewers/fixtures |
| Introduced FP | Safe cases newly flagged only by R2 | Ground-truth negatives |
| Precision | TP/(TP+FP) | Reviewed sample |
| Recall | TP/(TP+FN) | Known-vulnerable benchmark |
| Critical-case regression | Confirmed high-impact TPs lost | Separate guardrail |
| Rule completion | Mandatory rules executed | Diagnostics/versions |
| Alert churn | Added/removed/moved cases | Canonical matching |

### 15.2. Assessment Quality

| KPI | Unit | Meaning |
| --- | --- | --- |
| Valid assessment rate | Valid/required obligations | Scanner reliability |
| Query execution completeness | Required queries executed/expected | CodeQL/rules health |
| Module extraction | Actual/planned modules | CodeQL database coverage |
| Handler coverage | Evaluated/planned method-role routes | ZAP runtime coverage |
| Ingestion delivery | Received/valid reports needing upload | Host feedback quality |
| Source provenance mismatch | Count of wrong SHA/deployment | Result relevance |
| Scope drift | Modules/routes/rules added/removed | Comparability |

### 15.3. Operational Outcome

| KPI | Meaning | Watch Alongside |
| --- | --- | --- |
| PR feedback p50/p95 | Developer latency | Same scan scope |
| Scanner compute cost | Runner CPU-minutes | Coverage/quality |
| Alerts per comparable PR | Triage volume | Severity/TP mix |
| Time to triage | Review throughput | Unknown backlog |
| Time to verified fix | Remediation performance | Same artifact/controls |
| Wrong gate decision count | False allows/blocks | Labeled policy cases |
| Waiver age | Governance debt | Approvals/expiries |
| DAST safe stops | ROE protection | Never disable stops to polish metrics |

### 15.4. Interpret CPU-Minutes per TP Carefully

Cost per verified TP is informative yet fluctuates wildly when TP counts are tiny or zero. **Zero TPs can mean a clean product in scope, or insufficient scanner coverage.** Never drop critical checks just to make ROI ratios look nicer.

### 15.5. Closed Issue Counts Have Multiple Meanings

~~~text
FIXED_VERIFIED: genuine remediation checked on correct artifact
REVIEWED_FP: safe finding, evidence/owner present
ACCEPTED_RISK: real issue, authorized exception with expiry
MERGED_DUPLICATE: same root cause, case remains tracked
UNKNOWN: still pending investigation
~~~

Never report “100 findings fixed” if 80 were suppressed or marked FP. Separate dispositions from technical verdicts.

### 15.6. Stratifying Severity and Criticality

A rule adding 100 low-impact positives while losing 1 confirmed critical TP must not auto-approve. Report **lost/retained TPs by severity, service criticality, exposure, and exceptions**, never aggregate F1 alone.

### 15.7. Scorecard for a Single Rule Change

~~~yaml
# Example internal scorecard.
comparison:
  baseline: "Semgrep R1"
  candidate: "Semgrep R2"
  cohort: "100 labeled fixtures"
  stable_source_and_engine: true
  tp_before: 18
  tp_after: 24
  fp_before: 14
  fp_after: 18
  recall_before: "60%"
  recall_after: "80%"
  new_fp: "review effort required"
  lost_critical_tp: "separate mandatory guardrail"
  production_process_result: "NOT_YET_EVALUATED"
  decision: "REVIEW_GUARDRAILS_BEFORE_ROLLOUT"
~~~

Correct arithmetic is **insufficient** if sample bias, lost TPs, or PR latency went unreviewed.

## 16. Dashboards That Explain Trends

### 16.1. Do Not Collapse into a Single “Security Score”

~~~text
Header: rule/policy change ID and effective date

Panel A — Comparability:
  cohort, source/engine/rule versions and coverage

Panel B — Detection:
  TP/FP/FN/Unknown, new/retained/lost, severity

Panel C — CI/Ops:
  PR p95, scanner failures, triage workload and cost

Panel D — Policy:
  false allow/block, waiver/acceptance, gate decisions

Panel E — Actual risk:
  confirmed open issues, verified fixes and scope gaps
~~~

Never turn overall status green just because alert counts dropped while **Panel A coverage fails**. Display **`NOT_EVALUATED`** for missing evidence rather than filling 0.

### 16.2. Timeline Annotations

| Milestone | Event | Impact |
| --- | --- | --- |
| T0 | Semgrep R2 shadow enabled | Candidate rule observations |
| T1 | Java module excluded | Comparability gap |
| T2 | CodeQL Q4 query pack deployed | New detection rules |
| T3 | Staging API R9 deployed | Runtime product changed |
| T4 | CI gate threshold changed | Decision semantics changed |
| T5 | Incident triggers targeted scans | Workload/cadence changed |

T0–T5 are synthetic milestones, not real events. Real reports require UTC timestamps plus source and rule revisions per run.

### 16.3. Every Chart Needs a Data Dictionary

~~~text
Metric title: Reviewed false-positive share in Java SQL alerts
Numerator: reviewed FP
Denominator: reviewed FP + reviewed TP
Unit: percent per weekly bucket
Included: comparable valid Semgrep Java assessments
Excluded: unreviewed, partial/failed assessments
Known bias: reviewed subset may be selective
Version: rule and normalizer revisions recorded
~~~

Without denominators and exclusion notes, charts prompt bad decisions—especially when policies shift.

### 16.4. Keep Unknown Findings Visible on the Same Screen

If R2 emits 200 untriaged alerts, precision across 15 reviewed alerts does not reflect the whole set. Show **Unknown count, age, and severity mix**. A TP/FP-only dashboard hides backlogs and breeds false confidence.

### 16.5. Always Trace Back from Any Chart Point

Trend lines must link to **assessment IDs, normalized case IDs, rule/query revisions, source/deployment identities, coverage diagnostics, and reviewer labels**. Never paste secrets/PII into dashboards; use restricted raw evidence references and redaction.

## 17. Reviewing and Rolling Out New Rules/Policies

### 17.1. Change Requests Must State Expected Impact

~~~yaml
# Internal governance example.
change_request:
  id: "SEC-RULE-2026-18"
  proposer: "detection-engineering"
  affected_tools: ["semgrep"]
  affected_rules: ["sql-sink-rule"]
  baseline_revision: "R1"
  candidate_revision: "R2"
  reason: "detect missed unsafe SQL flows"
  change_scope: "Java service repositories"
  comparator: "paired fixed-source benchmark"
  approval_required: "appsec-rule-owner"
  prerequisites:
    - "valid comparable scans"
    - "critical TP retention"
    - "FP/latency budget"
    - "safe CI permissions"
  staged_rollout: ["fixture", "shadow", "limited", "general"]
  rollback_ref: "reviewed R1 config"
~~~

Never let untrusted PRs alter required rulepacks or security gates and self-approve.

### 17.2. Four-Stage Gate for R2

1. **Fixtures:** syntax/query compile, positive/negative tests; source unchanged.
2. **Shadow:** run R1 and R2 on the same PR SHA without replacing existing release gates.
3. **Limited rollout:** a subset of repositories with reviewed owners/capabilities.
4. **General rollout:** once guardrails and live operations pass, keeping a rollback plan ready.

Every stage enforces **stop criteria**—never ship merely because a target date arrived while critical regressions remain unfixed.

### 17.3. Illustrative Acceptance Criteria

| Condition | Criterion |
| --- | --- |
| Previously confirmed critical TPs | Zero lost |
| Rule/query execution | Required cases executed cleanly |
| New TPs | Verified by reviewers, not raw count |
| FP burden | Within approved review budget |
| Performance | PR p95 within defined SLO |
| Scope | Planned modules/routes not silently shrunk |
| Report ingestion | Feedback delivered per contract |
| Governance | Approver, revision, rollback, and audit complete |

Exact thresholds must be **set upfront per organizational goals** rather than treating examples as mandatory OWASP or CodeQL standards.

### 17.4. When Rollback Is Required

Trigger review/rollback when:

- A previously detected critical TP is missed by the new rule.
- Required query/rule execution fails.
- The new rule blows past the FP budget and clogs triage.
- Scope drifted outside the change request.
- A false-allow gate lets a confirmed blocking issue pass.
- SARIF/normalizers drop evidence or ingest improperly.
- CI token permissions changed uncontrollably.
- DAST automation triggers out-of-scope traffic or side effects.

Rollback **never means deleting newly caught findings**: preserve evidence and triage real cases. You may temporarily revert gates to R1 while tuning R2, yet newly exposed security risks still need remediation.

### 17.5. Exceptions for Early Rollout

If policy allows staged exceptions, require **risk owner, scope, expiry, compensating controls, and recovery criteria**. Never use waivers to mark findings FP or bypass confirmed criticals. Track **`approved exception`** separately from **`valid clean`**.

### 17.6. Do Not Silently Raise Thresholds on Alert Increases

If R2 raises alerts, raising thresholds twofold without triage is wrong. Instead:

- Identify new TPs/FPs and rule families.
- Tune routing/ownership/deduplication.
- Assess review capacity.
- If changing gate thresholds, run a separate **policy replay**.
- Track the impact of both interventions separately.

### 17.7. Version and Document Rule Changes

Every rule/query release should record:

~~~text
revision and date
change rationale and affected sources/sinks
fixture tests and lost-case checks
expected new detections and FP risks
source/build/language support matrix
rollout decision, owner and rollback reference
~~~

No tokens or live production customer data are needed to keep clean audits.

## 18. Measurement Quality in CI/CD: Blocking False Improvements

### 18.1. Multiple Points Where Pipelines Can Fabricate “0 Alerts”

~~~mermaid
flowchart TD
    A["Source/build/runtime input"] --> B["Semgrep / CodeQL / ZAP"]
    B --> C{"Required scan actually valid?"}
    C -->|No| D["ASSESSMENT_QUALITY_GAP"]
    C -->|Yes| E["Raw report + diagnostics"]
    E --> F{"Schema, provenance and coverage valid?"}
    F -->|No| D
    F -->|Yes| G["Normalize and canonical match"]
    G --> H["Triage and ground-truth evidence"]
    H --> I["Time series / comparative scorecard"]
    I --> J{"Policy & regression guardrails"}
    J --> K["Approve / hold / rollback / review"]
    D --> L["Retry/fix/review; retain valid partial signals"]
~~~

Never plot `scanner failed`, `query disabled`, or `ZAP login only` as a zero-result data point. When a raw report holds a valid finding while another module missed coverage, **keep both the finding and the quality gap**.

### 18.2. Quality Gate and Security Gate Are Two Distinct Layers

**Quality gate** asks: right source? did tools/rules/queries complete? right coverage? did the report parse?

**Security gate** asks: are there **policy-violating confirmed issues**, urgent unknowns, or exceptions/risk acceptances requiring action?

Example:

~~~yaml
# Internal result schema.
assessment_summary:
  run_id: "RUN-APPSEC-045"
  source_sha: "correct-source-placeholder"
  rule_revision: "R2"
  execution: "COMPLETED"
  coverage: "PARTIAL"
  quality_reasons:
    - "PAYMENTS_MODULE_NOT_EXTRACTED"
  confirmed_findings:
    - "SEC-APP-042"
  security_reasons:
    - "CONFIRMED_UNFIXED_SQL_INJECTION"
  comparison_eligible_for_full_scope: false
  decision: "BLOCK_QUALITY_AND_SECURITY"
~~~

Never return early on the first reason and drop the rest. Each gate needs explicit evidence, owners, and a decision contract.

### 18.3. Valid Analysis Yet Broken Delivery

CodeQL may run validly and emit valid SARIF while GitHub code scanning upload fails due to permissions/plan/API:

~~~text
Analysis validity: PASS
Local SARIF integrity: PASS
Code scanning ingestion: FAIL
PR feedback requirement: NOT SATISFIED if mandatory
Detector trend inclusion: possible using local valid artifact
Operational delivery trend: failed, must remain visible
~~~

Never erase findings just because the UI shows empty. Sound analysis **does not guarantee** CI/feedback integration succeeded.

### 18.4. Pin Rule Revisions Alongside Policy Revisions

~~~text
Run A:
  Semgrep rules R1
  policy P1
  detector outcomes counted as R1
  gate outcomes evaluated as P1

Run B:
  Semgrep rules R2
  policy P1
  detector difference isolates R2 (if scope/source same)

Run C:
  Semgrep rules R2
  policy P2
  gate difference may be due P2
~~~

When both rule and policy change, isolate each dimension so **block-rate drops** are not misattributed to rule quality.

### 18.5. Separating Stale Reports from Fresh Reports

A CI collector might fall back to reading `last-successful-report.json` when the current scan fails. Alert counts repeat identically, making charts look falsely “stable.” Validators must verify **run ID, current source SHA, tool config revision, generation timestamp, and artifact integrity**, not mere file existence.

### 18.6. DAST Impacts the Environment Under Test

For ZAP before–after comparisons:

- Target only authorized staging fixtures.
- Hold target build/role/scope steady when testing passive rules.
- Log rate limits, 5xx responses, WAF hits, logins, and abort reasons.
- Never exceed ROE traffic limits just to grow sample sizes.
- Never switch crawling from public to authenticated and call it “rule performance.”
- Active scans require separate approval and stop/rollback triggers.

**Staging/production safety can be a hard guardrail**, never waived to make numbers look cleaner.

### 18.7. Never Fabricate Data When Ground Truth Is Missing

Unreviewed items stay `NEEDS_INVESTIGATION`. Unscanned modules stay `NOT_EVALUATED`. Tool failures stay `FAILED`. Dashboards lacking values must render **`N/A + reason`** rather than imputing zeros into totals.

### 18.8. Protecting Policy-as-Code

An untrusted-branch PR could alter Semgrep rules, CodeQL query selection, ZAP contexts, severity thresholds, or normalizers. Enforce:

- Protected policy repos/branches and required reviewers.
- Independent validation checks running trusted versions.
- Least-privilege CI tokens and fork trust boundaries.
- Test cases for false allow, missing report, and schema errors.
- Audited change history and rollbacks.

**Comparisons are trustworthy only when the measurement system itself cannot be tampered with to hit KPIs.**

## 19. 12-Step Runbook for Comparing a Rule or Policy Change

### Step 1 — Define the Change Request

Log which rule/query/policy changes, why, owner, affected scope, before/after versions, and approvers. A “reduce false positives” request must specify **positive controls that must not be lost**.

### Step 2 — Choose Objectives and Metrics

Write **primary**, **secondary**, **guardrails**, and decision criteria upfront. Fix the unit of analysis: fixture case, canonical finding, PR, or completed assessment. Never make raw alert reduction the sole objective.

### Step 3 — Freeze Baseline/Candidate Metadata

~~~text
Source SHA / deployed digest:
Scanner engine/version:
Rule/query version:
Policy revision:
Required files/modules/routes/roles:
Fixture/ground-truth labels:
Normalizer version:
Available runner resources:
Evaluation owner/date:
~~~

If everything cannot be frozen, record what shifted and **never claim an isolated causal effect**.

### Step 4 — Verify A/A Reliability

Run R1 twice on identical inputs to expose nondeterminism, cache drift, query timeouts, or parsing/normalization mismatches. Fix unreliable measurements before testing R2.

### Step 5 — Prepare Positive/Negative Fixtures

Each rule family needs:

- Known vulnerable cases.
- Known safe cases.
- Edge cases and realistic source patterns.
- Independent holdout cases where feasible.
- Reviewer/label provenance.

For policy gates, prepare **labeled PR/assessment states** (confirmed blocker, FP, missing scan, expired waiver, valid clean).

### Step 6 — Run Paired R1/R2 or Offline Policy Replay

Hold source, planned scope, and engine constant where applicable. Separate result directories/artifact IDs and prevent R2 from replacing required gates during the **shadow phase**.

### Step 7 — Validate Assessment Quality

Semgrep: rules loaded and files evaluated. CodeQL: database extraction, query execution, SARIF. ZAP: authorized staging, roles, handlers, passive completion. Record failed/partial runs **separately**, never as zeros.

### Step 8 — Normalize and Match Cases

Assign canonical IDs across source/sink/route/role/root cause while retaining original tool IDs/locations and revisions. Classify **retained/newly detected/lost/FP resolved/FP introduced/moved/uncomparable**.

### Step 9 — Triage and Compute Metrics

Reviewers adjudicate TP/FP/Unknown. Compute precision/recall **strictly on ground-truth benchmarks** with explicit denominators. Measure execution cost, PR latency, and triage burden over comparable scope.

### Step 10 — Inspect Time Series and Confounders

Account for PR counts, releases, source churn, query/scope drift, holidays/maintenance, team capacity, incidents, and feature flags. With a solid comparator cohort, analyze trends with explicit caveats; avoid unconditional causal claims.

### Step 11 — Review Guardrails and Decide

~~~text
PASS:
  primary goal achieved
  source/coverage/comparability valid
  no unacceptable lost critical TP
  FP/performance budget within approved threshold
  policy false allow guardrail passes

HOLD / TUNE:
  inconclusive sample, excessive FP, integration gaps

ROLLBACK:
  lost critical detection, false allow, unsafe DAST or major quality regression
~~~

Approved exceptions require an authorized approver and expiry. Never “swap metrics” after seeing a failure to force approval.

### Step 12 — Staged Rollout, Ongoing Monitoring, and Audit Archival

Archive change records, baseline/candidate artifacts, labeled cases, scorecards, owner approvals, `effective-at`, rollout cohorts, and rollback references. Post-rollout, monitor **live CI PR latency, triage, alerts, coverage, and confirmed fixes**, without equating lab precision to production security.

### 19.1. How Does the Runbook Apply to Policy-Only Changes?

Follow the same steps, replacing paired detector scans with **offline gate decision replays**; ground truth sits at **must block/allow/review**. Primary metrics are false allow/block and correct decision rates. You may replay R1/R2 findings from the same source, keeping detector inputs constant to isolate policy.

### 19.2. How Does the Runbook Apply to ZAP Rule-Only Changes?

Hold target/responding fixtures, proxy traffic, and ZAP tool/add-on versions constant where possible, swapping only the passive rule. If live crawling is required, keep the exact authorized staging build, roles, route inventory, and stop conditions while disclosing uncontrolled differences.

## 20. Case Study: Semgrep R2 Catches More TPs Yet Raises FPs and Loses Two Old TPs

### 20.1. Simulated Context

A Java/Spring team maintains orders and payments repos. Semgrep rule R1 matches SQL construction patterns; candidate R2 expands dataflow/sanitizer handling. Simultaneously, the team wants to tune CI policy to cut PR blocks from raw alerts.

To prevent confounding, AppSec **does not change rule and gate at the same time**. Design:

1. **Paired rule evaluation** R1 vs R2 on fixed source/fixtures.
2. **Independent gate policy replay** P1 vs P2 on fixed labeled PR cases.
3. **Operational observation** post staged rollout with full scope/version logging.

### 20.2. Ground-Truth Dataset

~~~yaml
# Simulated dataset, not production data.
benchmark:
  id: "JAVA-SQL-100"
  code_revision: "fixed-source-X"
  labeled_vulnerable_cases: 30
  labeled_safe_cases: 70
  total: 100
  tool_engine: "fixed-semgrep-engine-version"
  rule_versions: ["R1", "R2"]
  scope: "same evaluated Java source fixtures"
  reviewers: ["appsec-reviewer-A", "appsec-reviewer-B"]
~~~

**Never use scanner output itself as vulnerable labels**; fixtures carry expected behaviors and independent reviewer code-path checks.

### 20.3. Measured Confusion Matrices

| Case Outcome | R1 | R2 |
| --- | ---: | ---: |
| True Positive | 18 | 24 |
| False Negative | 12 | 6 |
| False Positive | 14 | 18 |
| True Negative | 56 | 52 |
| **Total** | **100** | **100** |

Check `TP+FN=30`, `FP+TN=70` for both R1 and R2. This is the **exact same population** with zero source/deployment drift.

### 20.4. Decomposing Matched Cases

Suppose canonical matching reveals:

| Group | Cases | Reading |
| --- | ---: | --- |
| Known TP retained | 16 | Caught by both R1 and R2 |
| Known TP lost | **2** | Caught by R1, missed by R2 |
| Known TP newly caught | 8 | Missed by R1, caught by R2 |
| Known FP retained | 11 | Falsely flagged by both |
| Known FP resolved | 3 | Flagged only by R1 |
| Known FP introduced | 7 | Flagged only by R2 |

Reconcile: R1 TP = 16+2 = 18, R2 TP = 16+8 = 24; R1 FP = 11+3 = 14, R2 FP = 11+7 = 18. Two lost TPs **are not hidden** by eight newly caught TPs.

### 20.5. Calculating Precision, Recall, and F1

\[
Precision_{R1}=\frac{18}{32}=56.25\%,
\qquad
Recall_{R1}=\frac{18}{30}=60\%.
\]

\[
Precision_{R2}=\frac{24}{42}\approx57.14\%,
\qquad
Recall_{R2}=\frac{24}{30}=80\%.
\]

\[
F1_{R1}=\frac{2\cdot18}{2\cdot18+14+12}
=\frac{36}{62}\approx58.06\%.
\]

\[
F1_{R2}=\frac{2\cdot24}{2\cdot24+18+6}
=\frac{48}{72}\approx66.67\%.
\]

Numerical takeaway: R2 improves recall by **20 percentage points**, precision by ~**0.89 percentage points**, and F1 by ~**8.60 percentage points** on the benchmark. Yet **FPs rise from 14 to 18** and **two prior TPs are lost**.

### 20.6. Reviewing Both Lost TPs by Criticality

Suppose one lost case is a high-impact SQL injection in a payment handler, and the other lives in an internal test helper. Decisions must not rest solely on higher F1:

- For the payment handler, the **critical TP retention guardrail fails** ⇒ do not promote R2 as the required replacement rule.
- For the internal helper, inspect ground truth, fixture, source/sink model, and scope.
- Consider **keeping R1 + running R2 in shadow** to keep catching the 8 new TPs while fixing the lost-case model.
- Whenever R2 uncovers genuine new TPs, preserve/open evidenced remediation tickets; **detector rollback must never delete those findings**.

Alternatively, add an **approved compensating query** or refine R2 to retain old positives, then retest the entire fixture suite.

### 20.7. Comparing Latency and Review Cost

Example numbers:

~~~text
R1:
  32 alerted labeled cases
  p95 fixture scan duration: 2.1 min
  reviewer burden: 14 FP candidates

R2:
  42 alerted labeled cases
  p95 fixture scan duration: 3.4 min
  reviewer burden: 18 FP candidates
~~~

Timings are hypothetical, not a Semgrep benchmark. If the PR SLO is 3 minutes here, **R2 p95 3.4 minutes** needs optimization/schedule review before rollout. Never strip validation just to meet an SLO.

### 20.8. Policy Gate Replay Separate from Rule Changes

Across **20 PR fixture cases** labeled by the security owner:

~~~text
Ground truth:
  must-block: 5
  allow: 15

Old policy P1:
  correctly blocks: 5/5
  incorrectly blocks allowed cases: 2
  false allows: 0
  total blocked: 7

Candidate P2:
  correctly blocks: 4/5
  incorrectly blocks allowed cases: 0
  false allows: 1
  total blocked: 4
~~~

Policy P2 drops false blocks from 2 to 0, yet **lets one must-block slip through**. Block rate dropping from `7/20 = 35%` to `4/20 = 20%` is **not a security improvement**. If the false-allow guardrail requires zero, **P2 fails**.

### 20.9. Operational Observation After Shadow

R2 runs in shadow mode on the same PR source SHA alongside P1 as required gate. Hypothetical dashboard:

| What to Monitor | R1 Required | R2 Shadow | Interpretation |
| --- | --- | --- | --- |
| Coverage of intended PR files | Valid | Valid | Comparable |
| Engine/query validity | Valid | Valid | No tool failure |
| New TP candidates | Baseline | 8 on benchmark | Needs reviewer |
| Lost TP cases | 0 relative to self | 2 | Guardrail fail |
| PR p95 | 2.1 min | 3.4 min | Performance regression |
| Existing release gate | P1 | Unchanged | No silent weakening |

Shadow outputs need **separate rule versions and artifact IDs**. Never upload duplicate results into the same check and inflate scanner report counts.

### 20.10. Case Study Conclusion

~~~yaml
# Safe decision template.
evaluation_result:
  id: "RULE-EVAL-042"
  primary_recall_improved: true
  new_verified_tp_cases: 8
  lost_previously_detected_tp_cases: 2
  introduced_fp_cases: 7
  fixed_source_comparable: true
  critical_tp_retention_guardrail: "FAIL"
  pr_performance_guardrail: "NEEDS_OPTIMIZATION"
  gate_policy_replay:
    new_false_allow: 1
    outcome: "REJECT_AS_PROPOSED"
  rule_decision: "HOLD_REQUIRED_ROLLOUT; RETAIN_R1; TUNE_R2"
  policy_decision: "REJECT_P2_UNTIL_FALSE_ALLOW_FIXED"
  findings: "PRESERVE_AND_TRIAGE_ALL_VERIFIED_NEW_TP"
~~~

This illustrates a **detector showing genuine improvement that still fails promotion criteria**. Report the exact trade-offs instead of binary “R2 is better” or “R2 is worse” summaries across conflicting dimensions.

### 20.11. When Is It Ready for Rollout?

After tuning R2:

1. Rerun positive/negative/holdout fixtures on identical source.
2. Confirm **zero lost high-impact TPs**.
3. FPs/latency stay within approved budgets.
4. CI policy replay emits zero false allows on blocking cases.
5. Warnings/unknowns have owners and review plans.
6. Approver logs change revision, rollout date, and rollback procedure.
7. Monitor live CI operational metrics post limited rollout.

**Never ship R1→R2 and P1→P2 simultaneously** if you need clear root-cause attribution. If operational constraints force both at once, state the **multi-intervention limitation**.

## 21. 12-Step PoC: Auditable Rule and Policy Comparison

This PoC uses **synthetic repositories, fixtures, and a CI test environment**. Run ZAP only under **approved isolated staging and ROE**; active scanning is unnecessary to finish the PoC.

### Step 1 — Scope and Prohibitions

~~~yaml
# Internal, not native Semgrep/CodeQL/ZAP config.
poc:
  name: "before-after-security-rule-and-policy-evaluation"
  target_source: "synthetic-java-repository"
  runtime: "approved isolated staging if authorized"
  detectors: ["semgrep", "codeql", "zap-passive-optional"]
  policies: ["gate-P1", "gate-P2"]
  prohibited:
    - "production active scanning without explicit ROE"
    - "real customer data/accounts/tokens"
    - "mutating actions outside test fixtures"
  deliverables:
    - "evaluation charter"
    - "source and scope manifests"
    - "R1 and R2 raw reports"
    - "normalized matched-case matrix"
    - "policy replay outcomes"
    - "scorecard and rollback decision"
~~~

Without ROE, mark `ZAP_RUNTIME_NOT_EVALUATED` and still complete the offline SAST/policy sections; **never self-expand permissions**.

### Step 2 — Freeze Source and Ground-Truth Labels

Create fixture repo X containing **30 known vulnerable cases and 70 known safe cases**, spanning direct/helper SQL flows, prepared statements, sanitizer/validation variants, and shifted-line fingerprints. Labels must be designed and reviewed independently of R1/R2.

### Step 3 — Pin Environment

Record Semgrep engine/ruleset, CodeQL CLI/query pack/build mode, Java modules, normalizer version, CI runner, and source commit; if ZAP is authorized, also log staging image digest, add-ons, browser, role/context, and ROE.

### Step 4 — Run A/A Baseline

Run R1 **twice** on source X with identical settings. Compare canonical outputs and diagnostics. Fix parser, cache, timeout, or fingerprint-drift issues before evaluating R2.

### Step 5 — Run Paired R1 and R2

~~~text
RUN-A: source X, engine E1, rules R1, config C1
RUN-B: source X, engine E1, rules R2, config C1

Validate: expected source scope, loaded rules,
          completed analysis, reports and provenance.
~~~

Never convert rule-load failures into empty findings. Archive original outputs under separate run IDs.

### Step 6 — Measure CodeQL Q1/Q2 on Java Source

With fixtures `api`, `domain`, `payments`:

1. Extract databases at identical source commits.
2. Verify all expected modules appear.
3. Analyze with compatible approved queries Q1/Q2.
4. Archive query diagnostics and SARIF.
5. Fault injection: omit `payments`; expect `COVERAGE_PARTIAL` and block full-comparison pass.

SARIF `results: []` is invalid for full-scope claims when a module is missing.

### Step 7 — ZAP Passive Rule A/B if Authorized

Use test staging R8 with identical routes/roles/HTTP fixture responses; swap only passive rulesets where ZAP version supports replay or controlled retest. Never run active scans outside ROE. Test expired sessions and WAF soft errors; expect **`not evaluated`**, not secure.

### Step 8 — Normalize and Match Cases

| Case | Ground Truth | R1 | R2 | Classification |
| --- | --- | --- | --- | --- |
| SQL-01 | Vulnerable | Detect | Detect | Retained TP |
| SQL-02 | Vulnerable | Miss | Detect | Newly caught TP |
| SQL-03 | Vulnerable | Detect | Miss | Lost TP |
| SQL-04 | Safe | Alert | No alert | Resolved FP |
| SQL-05 | Safe | No alert | Alert | Introduced FP |

Retain original rule IDs/locations, normalize root causes, and handle line moves without counting moved locations as new bugs.

### Step 9 — Compute Metrics and Guardrails

~~~text
TP / FP / FN / TN
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
Newly caught, retained, lost TP per severity
Introduced and resolved FP
PR execution p50/p95, memory and triage cost
Source/query/route quality + actual coverage
~~~

Never divide `TP/(TP+Unknown)` as precision or count unknowns as negatives; on real repos lacking total bug counts, never publish real-world recall.

### Step 10 — Replay Policy on 20 PR Cases

~~~text
Known must-block: 5
Known allowed after valid assessment: 15

Evaluate gate P1 on all 20
Evaluate gate P2 on exactly same inputs
Review all decision disagreements
Block candidate policy if it falsely allows must-block cases
~~~

Include skipped-scanner, malformed-SARIF, wrong-SHA, and expired-waiver cases to test **assessment-quality false allows**, not only confirmed findings.

### Step 11 — Observe Shadow Rollout

Run R2 in shadow mode on **matching PR SHAs** while R1 stays the required gate. Monitor valid PR scan counts, alerts per comparable PR, reviewed TP/FP/Unknown, lost cases, PR p95, ingestion failures, and reviewer backlogs. Log `effective-at`/rule version per run.

### Step 12 — Decide and Prepare Rollback

~~~text
Evaluation ID, owner and approval:
Change type and rule/policy revisions:
Comparator and source/fixture provenance:
Tool/query/normalizer versions:
Matched-case counts and reviewed labels:
Precision/recall/critical TP retention:
Execution and triage budget:
Gate false allow/false block:
Quality failures and source/DAST coverage:
ROE and safe-stop status when relevant:
Decision: APPROVE / HOLD / TUNE / REJECT / ROLLBACK
Rollback reference, owners and follow-up:
~~~

This PoC verifies the **measurement workflow and guardrails**, without guaranteeing identical precision/recall across every production app.

### 21.1. Fault Injection Matrix

| Test | Synthetic Fault | Expected |
| --- | --- | --- |
| Q01 | R2 ruleset fails to load | Invalid, not zero alerts |
| Q02 | CodeQL misses `payments` module | Full-scope comparison invalid |
| Q03 | Multi-run SARIF, parser reads `run 0` only | Parser test fails |
| Q04 | Source SHA differs across runs | Comparability gap |
| Q05 | Severity mapping changed | Separate policy trend |
| Q06 | Suppression hides known critical TP | Retention guardrail fails |
| Q07 | Finding line moved | Canonical case retained |
| Q08 | ZAP browser hits login only | Protected role not evaluated |
| Q09 | WAF 403 replaces handler response | Handler evidence missing |
| Q10 | PR gate allows required scanner skip | False-allow regression |
| Q11 | R2 causes FP flood | Review-workload guardrail fails |
| Q12 | Expired waiver still allowed | Policy regression |
| Q13 | Raw report upload 403 | Ingestion gap; findings retained |
| Q14 | A/A R1 unstable | Measurement reliability failed |

Inject faults strictly inside **fixtures/test CI**, never disrupting production or touching systems outside ROE.

## 22. Scenario Exercises A–Z with Guided Answers

All scenarios are synthetic. Identify: **(1) what actually changed; (2) what comparison is fair; (3) which metrics/guardrails to check; (4) which conclusions are valid**.

### Scenario A — Semgrep Alerts Double

R1 had 40 alerts, R2 had 80 on the same repo without checking source SHAs.

**Hint:** Do not claim 40 new bugs. Pin source SHA, engine, and file scope; normalize case IDs and review TP/FP/Unknown before attributing rule effects.

### Scenario B — New TP Pre-Existed in Source

R2 spots a SQL injection on commit X; R1 missed it on the same commit X.

**Hint:** **`NEWLY_DETECTED_TP`** in paired replay, **not a newly introduced bug**. Verify source→sink, schedule remediation, and log the detection gain.

### Scenario C — One Confirmed Critical TP Vanishes

R2 finds 10 new TPs yet misses a confirmed critical case that R1 caught.

**Hint:** Critical TP retention guardrail fails. Hold/roll back R2 as a required rule, keep the new findings, tune sanitizer/source models, and retest; higher aggregate recall never excuses regressions.

### Scenario D — Raw Alerts Drop After Repo-Wide Ignore

A PR adds an ignore pattern for `src/**`, dropping alerts from 50 to 2.

**Hint:** Scope/coverage shrinkage, not remediation. Reject the false improvement, assert required files scanned, enforce protected reviews, and rerun.

### Scenario E — CodeQL Misses `payments` Module

SARIF emits `results: []`; baseline extracted 3 modules, candidate extracted 2.

**Hint:** **`EXTRACTION_PARTIAL`**. Do not compare full-scope totals or call it zero clean. Fix build/extraction or compare the intersection scope with an explicit gap.

### Scenario F — Query Pack Upgraded

CodeQL Q2 adds 12 alerts with zero source changes; the suite added 5 new rules.

**Hint:** Separate new query coverage from existing query matches; version query packs, triage cases, and distinguish newly detected from existing canonical cases. Never call them “12 newly introduced bugs.”

### Scenario G — SARIF Parser Reads First Run Only

Baseline SARIF held 1 `runs[]`; R2 held 3 runs while the parser read only `runs[0]`.

**Hint:** Report-normalization defect. Parse all required runs backed by schema tests; trends from the broken parser are invalid rather than showing R2 lost detection.

### Scenario H — ZAP Moves from Anonymous to Authenticated

Public baseline hit 10 routes; authenticated run A hits 50 routes.

**Hint:** Scope/identity coverage expansion; never credit passive rules for 40 new routes. Compare the public intersection separately and report newly covered protected routes with principal/handler evidence.

### Scenario I — ZAP Sees 200 Login HTML

Protected API returns 200 login HTML after session expiry; dashboard marks the route evaluated.

**Hint:** Invalid auth baseline: **`NOT_EVALUATED_FOR_PROTECTED_SCOPE`**. Verify Content-Type, fixture identity, and handler reachability, and reset per ROE.

### Scenario J — WAF 403 Counted as AuthZ Pass

User B requests A's object; edge WAF blocks before the backend.

**Hint:** Proves nothing about app AuthZ. Require owned fixtures, valid identity B, existing object A, and handler decision evidence—never bypass WAF without authorization.

### Scenario K — PR Gate Block Rate Drops

After a policy edit, block rate drops from 20% to 5%; devs are happy while unknowns climb.

**Hint:** Measure correct/false blocks and false allows on labeled cases; audit severity mappings, suppressions, missing scans, and unknown backlogs. Lower block rates do not prove better security.

### Scenario L — New False-Positive Suppression

Rule R2 emits fewer alerts because policy suppresses every `safe-helper` call, including one bypassable path.

**Hint:** Test positive/negative fixtures for the helper/guard while keeping raw pre-suppression results. If suppression hides a TP, security regression fails; never celebrate lower FPs unverified.

### Scenario M — Result Fingerprint Shifts

A new Java import shifts lines down 20 lines; the scanner flags a “new” finding despite unchanged source–sink flow.

**Hint:** Canonical matching via semantic root cause/path/sink rather than line numbers. Classify as **`MOVED`**, avoiding duplicate issues/remediation.

### Scenario N — Two Tools Flag the Same Bug

Semgrep and CodeQL both report unsafe SQL in one helper.

**Hint:** Likely **two observations of one canonical root cause**, not necessarily two bugs. Keep per-tool TP evidence and one remediation case once confirmed.

### Scenario O — Alerts/PR Drops as PR Volume Grows

Before: 100 alerts across 100 PRs; after: 150 across 300 PRs.

**Hint:** Raw alerts up 50%, rate down from 1.0 to 0.5 alerts/PR. Do not infer safer code yet; inspect scope, diffs, severity, TP/FP, and cohorts.

### Scenario P — Only High Alerts Sampled

R2 emits 1,000 alerts; team reviews 20 Highs and reports 95% precision.

**Hint:** Precision holds only for the **reviewed High subset**; 980 remain unknown. Disclose sampling strata and confidence without extrapolating.

### Scenario Q — A/A Produces Differing Outputs

R1 runs twice on identical code, emitting 30 findings once and 24 the next time.

**Hint:** Measurement reliability failed. Debug engine/cache/timeout/fingerprint/normalizer/source identity before comparing R1–R2.

### Scenario R — Source Changes Between Scans

R1 ran on commit A; R2 ran on commit B where SQLi was patched.

**Hint:** Fails to isolate rule effect. Replay R1/R2 on matching commit A or B, and track fix verification separately on artifact B.

### Scenario S — Severity Remapping Inflates Highs

Rule logic stayed identical, while policy promoted 20 Medium alerts to High.

**Hint:** Original tool detections stayed unchanged; priority distribution shifted. Track detector-case trends separately from policy-mapped severity trends.

### Scenario T — SAST Evaluates Changed Files Only

R1 was full CodeQL; R2 scanned only narrow paths, dropping alerts 70%.

**Hint:** Incomparable to full scope. Rerun full scope, or compare intersection + missing critical modules without claiming higher precision.

### Scenario U — Scanner Outage Parsed into Empty Report

Semgrep fails to load rules, a wrapper runs `continue-on-error`, and the collector emits `[]`.

**Hint:** Assessment-quality failure, not zero findings. Gate blocks/reviews per policy, reports outage and last-valid freshness, and allows bounded retries post-fix.

### Scenario V — PR p95 Jumps After Rule Edit

R1 p95 was 2 min, R2 is 7 min; benchmark TPs increased.

**Hint:** Detection improved alongside a performance regression. Review PR SLOs, queue capacity, scheduling, or staged rollouts without dropping required critical rules just for speed.

### Scenario W — Treating Disappeared Finding as Verified Fix

A finding disappears after a CodeQL query model changes, with no code edits.

**Hint:** Never mark **`FIXED_VERIFIED`**. Run same-source R1/R2 for query regressions, then ship a code fix + regression tests on the right artifact.

### Scenario X — Cherry-Picking the Prettiest Week

A team compares a 100-alert peak week against a 30-alert quiet week, omitting six intervening weeks.

**Hint:** Selection bias / regression to the mean. Use pre-registered windows, plot all time buckets, and show PR/release volumes and outliers transparently.

### Scenario Y — Expired Policy Waiver Still Allows

A new candidate gate treats all waivers as accepted regardless of expiry.

**Hint:** False-allow policy regression. Replay offline with an expired-waiver fixture; enforce approvals/scope/expiry, keeping scanner outage waivers distinct from risk acceptances.

### Scenario Z — Team Wants to Scan Production for Sample Volume

Staging ZAP has few HTTP fixtures; the team proposes active-scanning production for more trend samples.

**Hint:** Never scan outside ROE. Build synthetic staging fixtures / authorized recorded traffic and state sample limits; **measurement validity never justifies exceeding authorization or risking side effects**.

## 23. Checklist for Before–After Trend Evaluation

### 23.1. Defining the Change

- [ ] Change request, owner, rationale, and approver exist.
- [ ] Identified whether **rule/query/model, tool engine, policy, scope, or source code** changed.
- [ ] Baseline/candidate revisions and `effective-at` UTC recorded.
- [ ] Evaluation charter written before viewing results.
- [ ] Primary/secondary/guardrail metrics explicitly defined.
- [ ] Pre-defined `PASS`/`HOLD`/`ROLLBACK` criteria locked.
- [ ] Rollback reference and staged rollout plan exist.
- [ ] Concurrent changes avoided—or multi-intervention limits disclosed.

### 23.2. Samples and Ground Truth

- [ ] Identical source/deployment used when isolating rule-only effects.
- [ ] Paired cohorts share identical required scanner scope.
- [ ] Positive/negative fixtures mirror real frameworks/codepaths.
- [ ] Ground truth verified by reviewers/behavior, never self-declared by scanners.
- [ ] Holdout cases maintained to guard against overfitting to author fixtures.
- [ ] Designated critical cases enforce TP retention guardrails.
- [ ] A/A baseline reliability check passed.
- [ ] DAST cases stay strictly inside authorized targets/ROE.
- [ ] Sample sizes, sampling methods, and unknown labels published.
- [ ] `NOT_EVALUATED` never treated as TN or zero findings.

### 23.3. Semgrep and CodeQL

- [ ] Semgrep engine/mode and ruleset version pinned/recorded.
- [ ] Semgrep actually evaluated files and ignore changes verified.
- [ ] Rule syntax/parser errors never silently ignored.
- [ ] CodeQL source SHA, build mode, and JDK recorded.
- [ ] CodeQL database extraction checks expected vs actual modules.
- [ ] Mandatory queries/packs executed completely and diagnostics inspected.
- [ ] CodeQL source/sink/sanitizer model edits have regression fixtures.
- [ ] SARIF version, runs, rules, results, and locations parsed accurately.
- [ ] Empty reports count as valid zero only when scope/query execution passed.
- [ ] SARIF upload/ingestion outcomes separated from analysis outcomes.
- [ ] Scanner failures or disabled queries never interpreted as fixed findings.

### 23.4. ZAP and Runtime

- [ ] DAST targets only authorized staging/hosts within ROE.
- [ ] ZAP core/add-on/browser/driver versions recorded.
- [ ] Passive and active scan modes separated.
- [ ] Scope/host/route/method and role/context hold comparable baselines.
- [ ] Authorized test accounts have passing positive auth baselines.
- [ ] Application handler reachability verified when required.
- [ ] 200 login HTML, 302 auth redirects, WAF 403s, and 429s excluded from evaluated routes.
- [ ] Browser/SPA route coverage distinguished from backend HTTP operations.
- [ ] Active DAST never enabled solely to boost sample counts.
- [ ] Request budgets, stop conditions, cleanup, and zero prod secrets enforced.
- [ ] New route coverage reported separately from detector-effect matched cohorts.

### 23.5. Normalization and Triage

- [ ] Original tool rule IDs and severities preserved.
- [ ] Canonical case identity tracks root cause/source/sink/route.
- [ ] Line shifts never counted as newly introduced vulnerabilities.
- [ ] Cross-tool duplicates never inflate remediation backlogs.
- [ ] Retained/new/lost/FP-resolved/FP-introduced/uncomparable fully classified.
- [ ] TP/FP/FN/TN computed strictly on labeled benchmarks.
- [ ] Unknown/unreviewed counts and ages always shown.
- [ ] Precision/recall show accurate denominators and sampling caveats.
- [ ] Reviewed FP share never called population-wide false-positive rate.
- [ ] Fix verification uses matching artifact/fixture/rules and regressions.
- [ ] Severity mapping edits reported separately from detector changes.

### 23.6. CI Policy, Gates, and Rollout

- [ ] Gates P1/P2 replayed offline against identical labeled PR cases.
- [ ] False allows/blocks and review-required verdicts counted separately.
- [ ] Failed/skipped/partial scans never turn into silent allows.
- [ ] Expired waivers tested as mandatory negative controls.
- [ ] Accepted risks kept distinct from scanner outage waivers.
- [ ] Security gates separated from assessment quality gates.
- [ ] Lost critical TPs trigger HOLD/rollback even if aggregates rose.
- [ ] Shadow R2 never masks R1 results or required gates.
- [ ] PR p50/p95, reviewer load, and compute costs fit guardrails.
- [ ] Ruleset/threshold/suppression edits require protected approvals.
- [ ] Rollbacks preserve genuine newly detected findings for triage.
- [ ] Reports and CI comments redacted and ACL-restricted.

### 23.7. Trends, Dashboards, and Governance

- [ ] Before/after windows and burn-in locked upfront.
- [ ] Dashboards provide metric dictionaries, numerators, denominators, and time units.
- [ ] Both counts and rates shown rather than cherry-picking metrics.
- [ ] Service/language/rule-family cohorts stratified.
- [ ] PR/release/churn/feature-flag/maintenance/incident events annotated.
- [ ] Scanner failures, stale reports, and missing coverage visible on charts.
- [ ] Cohort sizes, uncertainty, and sampling caveats disclosed.
- [ ] Causality never claimed when confounders remain uncontrolled.
- [ ] Lower block rates or low alert counts never used as security quality scores.
- [ ] Owners assigned for unknowns and incomplete cases.
- [ ] Every plotted point links back to raw run IDs and revisions.
- [ ] Final verdicts record explicit `APPROVE`/`HOLD`/`REJECT`/`ROLLBACK` with rationale.

## 24. References and Limitations to Verify

The links below allow implementers to **verify real version/feature behavior**, not assert that every example or command in this lesson ran. This lesson did not execute Semgrep, CodeQL, ZAP, Java builds, or data-analysis scripts.

1. [Semgrep Documentation](https://semgrep.dev/docs/) — rule syntax, scanning modes, configuration, findings, and integrations.
2. [Semgrep Rules](https://semgrep.dev/docs/writing-rules/overview/) — sources, patterns, and version-specific rule authoring/testing.
3. [Semgrep CI/CD](https://semgrep.dev/docs/semgrep-ci/overview/) — setup, modes, CI behavior, and limitations.
4. [CodeQL Documentation](https://codeql.github.com/docs/) — databases, queries, models, query writing, and results.
5. [CodeQL CLI Manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — CLI commands and flags by version.
6. [CodeQL Queries](https://codeql.github.com/docs/writing-codeql-queries/about-codeql-queries/) — understanding rules/queries and sources/sinks.
7. [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — SARIF ingestion, alert management, branch/PR mapping per host/plan.
8. [OASIS SARIF 2.1.0 Specification](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — schema for runs, rules, results, locations, and fingerprints.
9. [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — ZAP modes, reports, proxy, and scanning concepts.
10. [OWASP ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plan jobs and add-on constraints.
11. [OWASP ZAP Passive Scanner](https://www.zaproxy.org/docs/desktop/addons/passive-scan-rules/) — passive rules and version-specific coverage.
12. [OWASP ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — packaged scan behavior and CI usage.
13. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — runtime, session, and authorization testing.
14. [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — verifying source findings and root causes.
15. [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — control requirements and business authorization ground truth.
16. [OWASP SAMM](https://owaspsamm.org/) — verification, governance, and maturity programs.
17. [NIST SSDF SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — secure development, verification, and remediation.
18. [FIRST CVSS](https://www.first.org/cvss/) — technical severity scoring, not synonymous with criticality or raw alert counts.
19. [GitHub Actions Documentation](https://docs.github.com/en/actions) — workflow triggers, permissions, required checks, and CI outcomes.
20. [GitLab CI/CD Documentation](https://docs.gitlab.com/ci/) — pipeline configs/artifacts, permissions, and environment-dependent reporting.
21. [Jenkins Pipeline](https://www.jenkins.io/doc/book/pipeline/) — pipeline stages, failure handling, and artifact provenance.
22. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/) — empirical statistics, sampling, estimation, and caveats.

### 24.1. Assumptions Never to Make by Default

- Every **Semgrep engine/mode** supports identical rule/taint semantics, JSON schemas, or license features.
- Every **CodeQL** environment has identical languages, build modes, query packs, or SARIF ingestion.
- **ZAP passive replay** works identically across every add-on/version or runner browser.
- **Source code scanning** equals **runtime deployed API coverage**.
- **TP/FP review samples** always represent all unreviewed alerts.
- **Two shifting time series** prove causality when confounders remain.
- **A green CI status** proves rules, queries, coverage, and reports were valid.
- **Fewer alerts** means the application has fewer real vulnerabilities.

In live deployments, back each condition with evidence marked **`SUPPORTED` / `NOT_SUPPORTED` / `NOT_TESTED` / `CONDITIONALLY_SUPPORTED`** on the tested version/environment.

### 24.2. Privacy and Testing Authorization

SARIF/JSON reports, ZAP HTTP history, Java source snippets, and PR annotations can expose tokens/PII. Store redacted logs/evidence in ACL- and retention-controlled storage. Negative authentication/authorization tests require owner-approved test identities and data fixtures—never live user accounts. Trend comparison is **never a justification** to scan outside ROE.

## 25. Key Takeaways

**Comparing trends before and after rule or policy changes means evaluating a shift in the measurement and decision system—not subtracting two alert totals.** Start from the **change request, baseline/candidate revisions, fixed source/fixtures or comparable cohorts, scope/denominators, `effective-at` timestamps, ground truth, and guardrails**. With **Semgrep**, separate rules, engines, and exclusions; with **CodeQL**, inspect database extraction, query packs, and SARIF; with **ZAP**, control staging targets, roles, traffic, passive/active modes, and ROE. Normalize **canonical cases**, separating **newly detected, lost TPs, resolved/introduced FPs, duplicates, unknowns, and not evaluated**. Compute **precision/recall strictly on labeled benchmarks**, read **counts alongside rates** with matching denominators and windows, and surface **tool failures, coverage gaps, ingestion issues, PR latency, triage backlogs, and policy false allows**. A rule lifting recall is not ready for rollout if it drops critical TPs; a gate allowing more PRs degrades security if it passes confirmed blockers. **Never turn scanner failures into zero results, never treat missing alerts as fixes, and never cite fewer alerts as proof of a safer app.** Sound conclusions state **what improved, what regressed, what remains unknown, which evidence supports it, and who owns `APPROVE`, `HOLD`, `TUNE`, or `ROLLBACK`**.
