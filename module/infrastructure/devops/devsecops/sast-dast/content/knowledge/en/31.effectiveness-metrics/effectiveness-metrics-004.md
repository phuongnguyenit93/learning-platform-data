# Tracking False Positives, Known False Negatives, and Verification Cost

A Java/Spring and TypeScript pipeline running **Semgrep, CodeQL, and OWASP ZAP** returns 240 alerts in a week. The operations team announces “240 vulnerabilities detected” and ranks effectiveness by alert count. After engineers verify them, 60 alerts share the same root cause, 80 alerts fail the rule's claim, 70 alerts lack sufficient evidence, and only 30 observations point to distinct real vulnerabilities. Meanwhile, an authorization test between two accounts with the same role uncovers a **BOLA** flaw that none of the three scanners flagged. At the same time, reviewers spend hours tracing commits, logging into staging, and preparing test fixtures.

The issue is not whether a scanner is “good” or “bad,” but rather **units of measurement, ground-truth sources, coverage, and verification cost**. A credible report must separate **alert**, **observation**, **logical finding**, **true positive (TP)**, **false positive (FP)**, **known false negative (known FN)**, **inconclusive**, **not scanned**, **remediated**, and **fix verified**. Without these distinctions, false positive rates (FPR) or recall can look great while severe flaws slip through.

This lesson belongs to the **Effectiveness Metrics** chapter of module **DEVSECOPS_SAST_DAST**, supporting the goals of distinguishing **SAST** and **DAST**, reading/verifying vulnerabilities, and deploying **Semgrep, CodeQL, and OWASP ZAP in CI/CD**. The focus is **tracking false positives, known false negatives, and verification cost** to tune techniques, rules, people, and gates without turning metrics into an incentive to hide bugs.

> **Conventions:** User names, projects, paths, scan outputs, costs, numbers, and most rule IDs in this lesson are **synthetic data**. Commands/scripts are examples requiring adaptation to authorized versions and environments; no scans were executed during authoring. Test only on authorized repositories, staging targets, and datasets; never place tokens, cookies, confidential source, or PII into public spreadsheets/reports. For version/edition-dependent features of Semgrep, CodeQL, and ZAP, verify official documentation and actual capabilities before putting measurements into KPIs.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **alert instance, scanner observation, logical vulnerability/root cause** and explain why alert count is not vulnerability count.
2. Define **TP, FP, known FN, TN only within a finite ground-truth set**, **UNKNOWN**, **INCONCLUSIVE**, **NOT_RUN**, and **COVERAGE_GAP**.
3. Calculate **precision / positive predictive value (PPV)** on adjudicated findings while stating the sample/denominator.
4. Calculate **recall/sensitivity on a ground-truth test set** without inferring production miss rates lacking a universe and sampling method.
5. Distinguish **FPR = FP/(FP+TN)** from **false discovery proportion = FP/(TP+FP)**; never mislabel the PPV complement as FPR.
6. Track **known false negatives** from synthetic fixtures, authorized red-team findings, production escapes, manual reviews, and complementary tools.
7. Evaluate **coverage across files, languages, rules, entrypoints, source–sink paths, identities/tenants/roles, API routes, and scanner modes**.
8. Design a **triage taxonomy**, evidence ledger, and rule-level/tool-level metrics with provenance.
9. Measure **reviewer effort**, **cost per validated issue**, **cost of false positives**, plus reproduction, remediation, and retest costs.
10. Build dashboards/reports that alert when **FP rises, known FN rises, scanner coverage drops, or verification cost exceeds budget**.
11. Use metrics to improve custom models/rules, sampling, CI feedback, and policies **without suppressing bugs to beautify KPIs**.
12. Combine Semgrep/CodeQL/ZAP and API QA along risk paths, verifying before/after outcomes of a change.
13. Spot **selection bias, verification bias, duplicate inflation, survivor bias, class imbalance, and Simpson's paradox** in effectiveness reports.
14. Establish safe test suites, two-reviewer workflows, SLAs, and handling rules for insufficiently evidenced issues.

## 2. Units of Measurement: Alert, Observation, Logical Issue, and Root Cause

Before computing rates, agree on the **unit**. One scanner can emit the same alert across many URLs, code locations, rules, or runs; dashboards can turn one bug into many items.

| Unit | Example | Purpose | Trap |
|---|---|---|---|
| **Raw alert instance** | ZAP reports missing header on 15 URLs | Technical observation, measuring noise/report volume | 15 URLs do not automatically equal 15 vulnerabilities |
| **SAST observation** | Semgrep match at `OrderService.java:70` | Evidence of one rule/location/path | Two tools can spot the same root cause |
| **Logical finding** | One SQL injection from param `q` to raw SQL | Unit for triage and remediation | Requires explicit grouping rules |
| **Root cause** | `RawQueryBuilder` API allows SQL string concatenation | Groups instances fixable by one change | Do not merge distinct trust boundaries needing separate tests |
| **Vulnerable risk path** | HTTP→service→repository→SQL, specific caller and sink | Measures whether risky path is covered | Cannot infer full paths from file scan alone |
| **Test scenario** | User A accesses B's private document | Ground truth for one condition | Outcome still depends on identity/fixtures |
| **Scan run** | Tool + version + ruleset + commit + config | Provenance and trends | Re-scanning same commit creates no new bugs |
| **Security case** | Ticket with owner, severity, root cause, evidence | Tracking SLA and cost-to-fix | Do not equate tracker tickets with raw scanner alerts |

### 2.1. Why Not Sum Alerts Across Tools?

Suppose:

- Semgrep spots unsafe SQL string building at `OrderService.java:70`.
- CodeQL returns path `HTTP input → OrderService → JdbcTemplate`.
- ZAP sees an abnormal response on the staging endpoint with a test marker.
- SonarQube flags an issue at the JDBC call.

All four observations may belong to **one logical SQLi finding**. Counting 4 TPs at the alert level is not wrong if the table explicitly says “TP observations,” yet **they must not be called 4 independent vulnerabilities**. Keep two columns: observation count and confirmed logical root causes.

### 2.2. When Should Things Not Be Merged?

Two HTTP endpoints reaching the same sink yet having **different sources, caller permissions, or sanitization** can represent two risk paths with different verdicts. One endpoint has an owner guard while the other lacks it. Merging solely by file/line can let the unfixed path slip by. Grouping rules should record **source class + sink semantics + entrypoint + affected asset/tenant policy + root-cause relationship**.

### 2.3. Suggested Data Map

```mermaid
flowchart TD
    A["Raw tool runs\nSemgrep / CodeQL / ZAP"] --> B["Observations\nrule, path, URL, location"]
    B --> C["Normalize + deduplicate"]
    C --> D["Logical findings / risk paths"]
    D --> E["Manual adjudication\nTP / FP / UNKNOWN"]
    F["Verified known-vulnerable test scenarios"] --> G["Coverage + known FN register"]
    E --> H["Cost and effectiveness metrics"]
    G --> H
    H --> I["Rule/model tuning and CI policy"]
    I --> A
```

**Do not use observation counts as the denominator in place of verified findings.**

## 3. Defining TP, FP, FN, and Unknown Results

Given an **explicit detection hypothesis** (rule claim) and a **ground-truth universe**, the basic labels are:

| Ground Truth | Scanner Reports Issue | Scanner Reports No Issue |
|---|---|---|
| **Vulnerable per claim** | **TP**: true positive | **FN**: false negative |
| **Not vulnerable per claim** | **FP**: false positive | **TN**: true negative |

This is a simple confusion matrix; in real SAST/DAST systems, **you cannot easily enumerate every “non-vulnerable spot” in a repository**. Thus many rates require finite ground truth or reliable sampling. Without ground-truth labels, you only have unverified observations and **cannot properly count TNs or FNs**.

### 3.1. TP: True Detection of the *Claim*

For example, a CodeQL rule looks for untrusted data concatenated into raw SQL. If a callsite genuinely constructs SQL syntax from input along an executable path, and the reviewer has code/driver or sandbox test proof, the observation is a TP for that claim.

**Record:** verification level (source confirmed, runtime reproduced, or policy confirmed), tool/rule version, and unit of analysis. “TP under a structural rule flagging any raw SQL API use” differs from “TP under an exploitable injection claim”.

### 3.2. FP: Rule Makes a False Claim in the Specific Context

A scanner flagging SQLi when values are bound via a genuine prepared statement, or treating a logging method named `executeRaw` as a SQL sink, can be an FP under an injection claim. An FP does not imply every similar alert across the app is false.

**Do not mark FP merely because** an endpoint is internal, requires authentication, could not be exploited on one try, has `@Valid`, uses UUID IDs, ZAP missed it, or fixing it takes effort.

### 3.3. Known FN: Ground-Truth Vulnerable Yet Undetected

Example deliberately unsafe test fixture:

```java
// Deliberately unsafe synthetic fixture; not for production.
@GetMapping("/search")
List<Order> search(@RequestParam String q) {
    return service.search(q);
}

// Another file, unchanged in PR:
List<Order> search(String q) {
    String sql = "SELECT id FROM orders WHERE name = '" + q + "'";
    return jdbc.query(sql, orderMapper);
}
```

If the **risk path is proven** (unparameterized, valid request path) and the required CodeQL taint query ran on valid code/baseline yet emitted nothing, record a **known FN** for that specific case. If the scanner **did not run or failed to extract the file**, classify separately as `NOT_RUN`/`COVERAGE_GAP` or “missing-coverage FN” per taxonomy—do not mix it with a rule failing to recognize the path.

### 3.4. TN: Valid Only in a Finite Universe

A safe fixture using `PreparedStatement` properly that produces no alert can count as **TN within the labeled fixture suite**. However, “3 million unflagged lines of code” are **not 3 million TNs**. A “clean line” does not correspond to “one vulnerability detection opportunity” and renders FPR meaningless.

### 3.5. Four States Outside the Matrix

| State | When Used | Metrics Handling |
|---|---|---|
| `UNKNOWN` | No reviewer/ground truth yet | Never auto-convert to TP/FP |
| `INCONCLUSIVE` | Code/API/config lacks sufficient evidence | Track separately and escalate |
| `NOT_RUN` | Scanner/test did not execute | Never count as TN |
| `COVERAGE_GAP` | Tool missed file/route/identity or lacked parser/model | Never call “true negative” |
| `DUPLICATE_OBSERVATION` | Multiple alerts for one logical issue | Never count as multiple issues |
| `RISK_ACCEPTED` | Real vulnerability accepted per policy | Never turn into FP |
| `FIX_VERIFIED` | Patch backed by code/test/scan evidence | Never alter historical TP label |

**Rule:** Business disposition (“Accepted/Fixed”) and detection accuracy labels (“TP/FP”) are two separate axes. A fixed TP vulnerability remains a TP in historical scanner evaluations.

## 4. Precision, Recall, and FPR: Using the Right Denominators

Definitions on a labeled set:

\[
\mathrm{Precision} = \mathrm{PPV} = \frac{TP}{TP+FP}
\]

\[
\mathrm{Recall} = \mathrm{Sensitivity} = \frac{TP}{TP+FN}
\]

\[
\mathrm{FPR} = \frac{FP}{FP+TN}
\]

\[
\mathrm{FDR} = \frac{FP}{TP+FP} = 1-\mathrm{Precision}
\]

Rates are meaningful **only when denominator > 0**, the evaluation set has a consistent definition, and all TP/FP/FN/TN terms share the **same unit and ground-truth corpus**. False discovery rate (FDR) is not FPR, even though internal reports often loosely call “false alert share” FPR.

### 4.1. Example Computing PPV on Adjudicated Observations

Suppose in one week:

| Review Outcome | Observations |
|---|---:|
| TP | 45 |
| FP | 15 |
| UNKNOWN/INCONCLUSIVE | 30 |
| DUPLICATE | 20 |
| Total raw observations | 110 |

PPV **on the 60 observations labeled TP/FP**:

\[
\mathrm{PPV}_{reviewed}=\frac{45}{45+15}=75\%
\]

False discovery proportion on the same set = `15/60 = 25%`. Do not report `45/110 ≈ 41%` as PPV, because 30 unadjudicated and 20 duplicate alerts must be tracked separately; nor assume 75% represents all raw alerts if the team reviewed only severe-looking alerts.

### 4.2. Example Recall Within a Test Corpus Only

A suite of synthetic verified vulnerabilities has 20 scenarios. The scanner detects 16 and misses 4:

\[
\mathrm{Recall}_{fixtures}=\frac{16}{16+4}=80\%
\]

This is **fixture recall for those 20 specific scenarios**, not “the tool detects 80% of all production vulnerabilities.” If a scenario uses a language/engine unsupported by the tool, report in-scope and out-of-scope recall separately; never quietly drop hard scenarios to boost KPIs.

### 4.3. FPR Requires Meaningful TNs

In a fixture suite of 20 unsafe (16 TP, 4 FN) and 30 safe (6 FP, 24 TN):

\[
\mathrm{FPR}_{fixtures}=\frac{6}{6+24}=20\%
\]

\[
\mathrm{Precision}_{fixtures}=\frac{16}{16+6}\approx72.7\%
\]

Do not compute `FP/(TP+FP)` and label it `FPR`. In production SAST/DAST dashboards lacking a ground-truth negative universe, **prefer “FP share among adjudicated alerts”/PPV over FPR**, stating the data source explicitly.

### 4.4. When Denominators Are Zero or Evidence Is Insufficient

- No TP+FP adjudicated ⇒ PPV = **undefined / `NOT_ESTIMABLE`**, never default to 100%.
- Full set of true vulnerabilities unknown ⇒ production recall = **`NOT_ESTIMABLE`**.
- No labeled safe corpus ⇒ FPR = **`NOT_ESTIMABLE`**.
- Scan did not run ⇒ all detection metrics for the run = **`NOT_RUN`**, never turn 0 alerts / 0 reviews into 100%.

### 4.5. Accuracy and Class Imbalance

Accuracy on a benchmark is:

\[
\mathrm{Accuracy}=\frac{TP+TN}{TP+FP+TN+FN}
\]

If 999/1000 tests are safe, an analyzer that always outputs “no issues” scores 99.9% accuracy yet **0 recall** for vulnerabilities. Thus for security detection, prioritize recall by class/risk path, precision/verification effort, and coverage over standalone accuracy.

## 5. Ground Truth: What Evidence Is Enough to Label?

Ground truth is not an “unsafe” comment or the verdict of the scanner being evaluated. It requires **code/policy/fixture reality and independent reviewers**.

### 5.1. Ground-Truth Sources by Reliability

| Source | Strength | Risk |
|---|---|---|
| Synthetic known-vulnerable fixture + unsafe/safe pairs | Tests a specific capability reproducibly | May not reflect production complexity |
| Integration tests proving behavior | Close to runtime semantics | Coverage limited by inputs/identities |
| Expert source review with trace | Spots codepaths even if unreachable in lab | May lack deployment context |
| Verified vulnerability ticket and patch | Ties real root cause to remediation | Historical evidence may not reproduce |
| Authorized adversarial/pentest report | Finds unknown paths missed by tools | Carries selection/scope bias |
| Incident postmortem with root cause | Crucial for missed severe risks | Not representative of all bugs |
| Public benchmark/CWE test suite | Compares reproducible fixtures | Versions/languages/frameworks differ from prod |
| Scanner A agrees with Scanner B | Useful for prioritizing review | **Not ground truth by itself** |

### 5.2. Review Checklist Before Assigning TP or FP

1. What is the exact rule claim? Structural policy, taint SQLi, missing header, or BOLA?
2. Which tool, version, ruleset/threat model ran?
3. Is the source/entrypoint within the right trust boundary and reachable context?
4. Does the sink execute dangerous semantics or use parameter binding/guards?
5. Do branch/tenant/role variants affect the conclusion?
6. Is there a code wrapper/sanitizer that the tool failed to model properly?
7. For DAST, did target/auth/route/response/side effects match the fixture?
8. What evidence supports or refutes the claim, and can it reproduce in the lab?
9. Is there a second reviewer when impact is high or disagreement exists?
10. What scope does the conclusion cover, and which assumptions remain unverified?

### 5.3. Tiering Adjudication by Evidence Level

```yaml
evidenceLevelDefinitions:
  L0: "Raw scanner output; unreviewed"
  L1: "Code/location and rule claim examined"
  L2: "Independent source reasoning or synthetic tests support label"
  L3: "Authorized runtime reproduction/policy proof where applicable"
  L4: "Root cause patched and regression verified on comparable scans"
```

This is an **illustrative taxonomy**. L4 reflects remediation and **does not convert TP into TN** in historical detection metrics. For static weaknesses not needing runtime exploitation, L2 may suffice to verify a finding per policy; demanding L3 for every finding inflates cost unreasonably and introduces verification bias.

## 6. False Positives and False Negatives Belong to Different Failure Layers

An FP or FN can originate from **scope, extractor/parser, model, rule, runtime assumptions, or human review**. Improving scanners requires tracing to the right layer.

| Layer | False Positive Example | Known False Negative Example |
|---|---|---|
| **Target/scope** | Scanning sample/test module as if production | Real controller file never scanned |
| **Parser/extractor** | Call resolved to wrong method/overload | Generated handler absent from CodeQL DB |
| **Source modeling** | Server constant treated as remote input | Custom HTTP header/cookie wrapper unrecognized as source |
| **Sink modeling** | `executeRaw` logger treated as SQL sink | Custom SQL executor unrecognized as sink |
| **Propagation/summary** | Model propagates taint through unrelated helper | Library wrapper breaks taint path |
| **Sanitizer/guard** | Proper validator not understood | `trim()` mistakenly modeled as SQL sanitizer |
| **Control flow** | Impossible path still reported | Reflection/async path not followed |
| **Runtime/test fixture** | Staging proxy lacks header present in production | ZAP fails to log in / reach route |
| **Result filtering** | Duplicates inflate counts | Baseline/suppression hides new finding |
| **Human triage** | Reviewer confirms invalid finding | Reviewer marks untested real risk as FP |

**A table of “FP by rule” does not tell whether to fix a rule or pipeline coverage.** Record `rootCauseCategory` and link evidence to pinpoint action.

## 7. DAST and SAST Have Different Ground Truth

### 7.1. Semgrep/CodeQL SAST

SAST can find paths in code even before staging deployment. A TP under a **code-level rule claim** requires reviewing source–sink/guards/semantics; DAST failing to spot it **does not automatically refute SAST**. A known FN may be a proven vulnerable path missed because a rule lacked source/sink/custom-library modeling.

### 7.2. ZAP DAST

ZAP observes only the routes/requests/identities it actually sends and responses it receives. To assign FP/FN:

- **DAST TP:** HTTP behavior violates the policy/claim on the right target, with matching evidence and controls.
- **DAST FP:** Rule misinterprets response/config/policy (e.g., missing header inapplicable to that resource context).
- **DAST Known FN:** A verified vulnerable scenario in the running app that ZAP was expected to test yet did not report.
- **Coverage gap:** ZAP never reached the route, failed login, failed OpenAPI import, or scanned only the public homepage; **do not mix this** with the analyzer's ability to detect on observed requests.

### 7.3. BOLA Is a Classic Example

Users A and B share the `VIEWER` role, each owning private documents. Generic ZAP passive scanning does not know ownership policy; an API regression test A→B can catch BOLA where generic SAST/DAST rules lack it. Without an owner-policy rule, record a **capability gap** or known FN relative to the published evaluation scope; do not accuse generic ZAP of “missing” a rule it never claimed to support in a fair comparison.

## 8. Standard Triage Workflow: Reproducible Labeling

Reliable FP measurement requires an **evidence-backed adjudication workflow**. Ticket owners must not arbitrarily click “False positive” to clear backlogs.

### 8.1. Triage Lifecycle

```mermaid
flowchart TD
    A["Scanner observation"] --> B["Normalize / logical finding"]
    B --> C{"Duplicate?"}
    C -->|"Yes"| D["Link duplicate observation"]
    C -->|"No"| E["Read rule claim, path and context"]
    E --> F{"Evidence sufficient?"}
    F -->|"No"| G["UNKNOWN / INCONCLUSIVE"]
    F -->|"Yes"| H{"Claim supported?"}
    H -->|"Yes"| I["TP: valid finding"]
    H -->|"No"| J["FP: precise reason + reviewer"]
    I --> K["Remediate or govern risk acceptance"]
    J --> L["Model/rule tuning and fixtures"]
    G --> M["Gather missing source/runtime evidence"]
    K --> N["Comparable retest"]
    L --> N
    M --> E
```

### 8.2. Team Responsibilities

| Role | Duties | Misconception to Avoid |
|---|---|---|
| Rule/model owner | Define claims; fix rules/sources/sinks | Treating tool output as ground truth |
| Developer | Explain code, fix, write unit tests | Suppressing because fixing is hard |
| AppSec reviewer | Triage, review trust boundaries/impact | Marking TP/FP solely because another scanner agrees |
| CI/platform owner | Run provenance, scope, scan errors | Exit code 0 = full coverage |
| QA/API tester | Fixtures, roles, expected runtime behavior | 0 DAST alerts = BOLA protected |
| Risk owner | Risk acceptance with approval/expiry | Accepted = FP |
| Metrics owner | Sampling, denominators, quality audits | Changing weekly conventions silently |

### 8.3. Reason Codes for FPs and Other Outcomes

```yaml
triageReasonCodes:
  falsePositive:
    - SOURCE_TRUST_WRONG
    - SINK_SEMANTICS_WRONG
    - SANITIZER_NOT_MODELED
    - GUARD_NOT_MODELED
    - INFEASIBLE_PATH_VERIFIED
    - RULE_TOO_BROAD
    - ENVIRONMENT_CONTEXT_MISMATCH
  separateOutcomes:
    - DUPLICATE_OBSERVATION
    - UNVERIFIED_RISK
    - RISK_ACCEPTED_NOT_FP
    - COVERAGE_GAP
```

An alert duplicating another observation of the same TP **does not become an FP**. Keep the duplicate axis separate from the TP/FP evaluation of the claim.

### 8.4. When Are Two Reviewers Required?

High/Critical findings, cross-tenant cases, sanitizer models that could mask many paths, tool-vs-runtime conflicts, bulk FP closures, or rule changes making hundreds of alerts vanish should require a **second review** or security owner approval. Log reviewer disagreements and rationales; insufficient evidence must end in `INCONCLUSIVE` rather than defaulting to FP.

## 9. Findings Ledger: Provenance, Labels, and Cost

A record should connect **scanner observation → logical issue → adjudication → remediation**. Preserve historical detection outcomes after remediation finishes so metrics do not shift retroactively.

### 9.1. Key Data Fields

| Field | Purpose |
|---|---|
| `observationId`, `logicalFindingId` | Separate raw alerts and root causes |
| `scanner`/`version`, `ruleId`, `packDigest` | Detection provenance |
| `repository`, `commitSha`, `analysisId` | Exact source run |
| `language`, `mode`, `scope` | Parser/engine applicability |
| `location`, `sourceSink`, `endpointAlias` | Evidence / redacted path |
| `ruleClaim` / CWE / ASVS category | Question to verify |
| `triageStatus` (TP/FP/UNKNOWN) | Detection accuracy |
| `fpReason`, `confidence`, `evidenceLevel` | Explain label |
| `coverageStatus`, `missingEvidence` | Miss vs not-run |
| `remediationStatus`, `riskAcceptanceExpiry` | Manage risk separately |
| `reviewer`, `reviewStart`/`end`, `handsOnMinutes` | Human cost |
| `toolComputeCost`, `environmentCost` | Infra cost |
| `linkedTests`/`artifactRef`/`dataPolicy` | Audit and privacy |

### 9.2. Synthetic YAML Record

```yaml
findingEvaluation:
  exampleOnly: true
  observationId: semgrep-lab-001
  logicalFindingId: ORDERS-SQLI-001
  scanner: Semgrep
  scannerVersion: pinned
  ruleId: java/example/unsafe-sql
  rulepackDigest: reviewed
  sourceCommit: abc1234
  sourceLocation: "OrderService.java:70"
  ruleClaim: "HTTP input reaches raw SQL syntax"
  triageStatus: TP
  fpReason: null
  evidenceLevel: L2
  reviewer: appsec-reviewer-qa
  effortMinutes:
    readAndTrace: 7
    reproduceAndVerify: 12
    coordination: 4
    total: 23
  remediationStatus: OPEN
  relatedObservations:
    - codeql-lab-004
  evidenceRef: restricted-lab-case-882
```

**Not actual Semgrep output.** For real scanners, tool version/commit/rule must come from trusted scan artifacts. Never allow developers to edit `triageStatus: FP` inside a PR file to manipulate KPIs.

### 9.3. Two Distinct Axes

- **Detection history:** TP/FP/UNKNOWN for the measured rule/scan version.
- **Remediation lifecycle:** OPEN/IN_PROGRESS/FIX_VERIFIED/RISK_ACCEPTED/EXPIRED_EXCEPTION.

A SQLi TP fixed next week **remains a TP in last week's detection quality statistics**. Removing fixed TPs from the numerator artificially drops PPV whenever a team fixes fast.

## 10. Measuring False Positives When Not Everything Can Be Reviewed

If only High alerts are reviewed, PPV on that group does not represent Low/Medium alerts. **Selection bias** is a common source of error in effectiveness dashboards.

### 10.1. Population and Reviewed Sample

```text
Raw alerts in week:                   300
Deduplicated logical candidates:      120
Conclusively reviewed:                 70
  TP:                                   42
  FP:                                   28
UNKNOWN/INCONCLUSIVE:                  50
```

`PPV_reviewed = 42/70 = 60%`, `reviewed_coverage = 70/120 ≈ 58.3%`, `unresolved_share = 50/120 ≈ 41.7%`. Never report “60% of all findings are true” if the reviewed sample is biased.

### 10.2. Stratified Sampling

Slice by:

- Tool/rule family, language, and framework.
- Severity/confidence, asset criticality.
- Scanner mode (structural/taint/passive/active).
- New/legacy issues, public/private endpoints.
- Tool/engine/rulepack version.
- Authenticated vs anonymous scenarios.

Review **all policy-blocking findings**, while taking representative samples across remaining strata. To estimate the population, record the **sampling frame, selection probability**, and sample weights. Never let reviewers cherry-pick easy cases.

### 10.3. Weighted PPV Example

| Stratum | Total Unique Cases | Randomly Reviewed | Reviewed TP | Sample PPV |
|---|---:|---:|---:|---:|
| A, high risk | 40 | 20 | 18 | 90% |
| B, low risk | 160 | 40 | 16 | 40% |

Population-weighted estimate:

\[
\widehat{PPV} =
\frac{40(18/20)+160(16/40)}{200}
=\frac{36+64}{200}=50\%
\]

Raw pooled PPV across the `60` reviewed cases = `(18+16)/60 ≈ 56.7%`; it **is not the proper population estimate** when sampling fractions differ across strata. Small samples require confidence intervals/uncertainty and representativeness checks; never declare 50% as absolute ground truth.

### 10.4. Uncertainty

For proportions on finite samples, report numerators/denominators and confidence intervals when appropriate (e.g., Wilson intervals for Bernoulli trials or stratified bootstrap). PPV moving from 80% (8/10) to 90% (9/10) in one week does not prove the scanner improved—it may be sampling noise, reviewer variance, version drift, or population shift.

### 10.5. Track Backlog Alongside Precision

If teams verify only easy alerts and skip hard ones, PPV rises while the `UNKNOWN` backlog grows. Track:

- Age of open unadjudicated unique candidates.
- Unreviewed High/Critical findings past SLA.
- `sampleReviewed / population` per stratum.
- Reopened FPs and reviewer disagreements.
- Median/p95 time-to-first-review.
- `INCONCLUSIVE` cases awaiting environment/source evidence.

## 11. Known False Negatives: Discovering Them from Independent Sources

A **known FN** is a case **proven vulnerable** that a detector (within expected scope) failed to report. Most real FNs in production remain unknown; you cannot measure “all FNs” from scanner output alone.

### 11.1. Four Sources of FN Discovery

1. **Known-vulnerable synthetic fixtures** with unsafe/safe pairs.
2. **Independent manual security reviews or authorized penetration tests** verifying root causes.
3. **Runtime regression/API A/B assertions** catching behavior static/dynamic rules lacked.
4. **Verified incidents/production escapes** reconciled against source scan snapshots from when the issue existed.

Scanner A agreeing with Scanner B is only a review signal, **not independent ground truth**.

### 11.2. Classifying FN Root Causes for Targeted Fixes

| Code | Why Missed | Action |
|---|---|---|
| `FN_RULE_MISSED` | Pattern/query ran yet failed to match | Update rule + regression |
| `FN_SOURCE_MODEL_GAP` | Custom wrapper unrecognized as source | Add source model |
| `FN_SINK_MODEL_GAP` | Custom raw SQL/command sink unrecognized | Add sink model |
| `FN_FLOW_SUMMARY_GAP` | Dataflow broke across library | Add summary/interfile test |
| `FN_SANITIZER_OVERBROAD` | Wrong barrier/guard hid path | Fix sanitizer model |
| `FN_ENGINE_LIMIT` | Unsupported language/feature | Record capability gap and control |
| `FN_EXTRACTION_GAP` | Build/CodeQL DB missed method | Repair extraction |
| `FN_SCOPE_EXCLUSION` | Relevant file/rule not scanned | Fix input/ruleset policy |
| `FN_AUTH_GAP` | ZAP never logged in / reached route | Fix session/fixtures; mark coverage gap |
| `FN_REPORT_FILTER` | Finding hidden by baseline/suppression/UI | Fix ingestion/filters |
| `FN_HUMAN_TRIAGE` | Reviewer marked TP as FP | Reopen, train, second review |

When measuring **detector quality**, separate missed-on-covered-cases from **not-observed-because-not-scanned**. For the overall AppSec program, both matter, yet the remediation differs.

### 11.3. Synthetic Known-FN Record

```yaml
knownFalseNegative:
  exampleOnly: true
  caseId: FN-JAVA-TAINT-007
  family: sql-injection
  groundTruth: VERIFIED_VULNERABLE
  testedScanner: CodeQL
  queryPackVersion: pinned
  testedCommit: fixture-42
  requiredFilesExtracted: true
  expected: DETECT
  observed: NO_FINDING
  reason: FN_FLOW_SUMMARY_GAP
  owner: security-model-owner
  nextAction: "Model custom SQL builder and add positive test"
  regressionTest: cross-file-unsafe
  executionInThisLesson: NOT_RUN
```

### 11.4. Zero Known FNs Does Not Mean 100% Recall

If `knownFnCount=0` while `vulnerableFixturesTested=0`, detector capability is `NOT_ESTIMABLE`, not 100%. If 40 fixtures were tested and 5 missed, report **recall across those 40 fixtures**, without extrapolating directly to production recall.

### 11.5. When a Tool Lacks the Capability

Generic ZAP may not know BOLA owner/tenant policies; if the team does not ask ZAP to detect BOLA via rules, do not penalize detector quality outside its claim. Yet the **AppSec program still has a coverage gap** requiring targeted API tests. Report both accurately: detector scope and combined program protection.

## 12. Regression Fixtures: Unsafe, Safe, and Near-Miss

### 12.1. Java/Spring SQL Injection

```java
// Deliberately unsafe fixture:
String buildUnsafeQuery(String userInput) {
    return "SELECT id FROM orders WHERE name = '" + userInput + "'";
}

// Prepared/bound value, assuming JdbcTemplate overload semantics:
List<Long> safeQuery(JdbcTemplate jdbc, String userInput) {
    return jdbc.query(
        "SELECT id FROM orders WHERE name = ?",
        (rs, i) -> rs.getLong("id"),
        userInput
    );
}
```

`buildUnsafeQuery` merely builds a string; proving a vulnerability requires a fixture connecting **HTTP source, propagation, and an actual SQL sink**. Naming something `unsafe` is not ground truth by itself. Positive fixtures and safe negatives must be reviewed before scanning.

### 12.2. TypeScript DOM XSS

```typescript
// Unsafe if raw is untrusted:
function renderUnsafe(target: HTMLElement, raw: string) {
  target.innerHTML = raw;
}

// Safe for plain text output:
function renderText(target: HTMLElement, raw: string) {
  target.textContent = raw;
}
```

A structural rule matching `innerHTML` does not necessarily claim untrusted input exists. Taint rules require a real source; negative controls must test the exact **risk claim**.

### 12.3. API BOLA Positive Controls

```text
An (VIEWER, tenant Alpha) owns docA
Binh (VIEWER, tenant Alpha) owns docB
Chi (VIEWER, tenant Beta) owns docC

An → docA: ALLOW (positive control)
Binh → docB: ALLOW (positive control)
An → docB: DENY (horizontal negative)
An → docC: DENY (cross-tenant negative)
An → shared docB: ALLOW READ only if READ grant
```

If A→A or B→B returns 401/404, do not count A→B DENY as a policy PASS: flag `AUTH_NOT_VERIFIED`/`SEED_INVALID`.

### 12.4. Fixture Suite Manifest

```yaml
testCorpus:
  version: security-fixtures-v3
  cases:
    - id: java-crossfile-unsafe
      claim: HTTP_TO_RAW_SQL
      truth: VULNERABLE
      expected: DETECT
    - id: java-prepared-safe
      claim: HTTP_TO_RAW_SQL
      truth: SAFE_FOR_THIS_CLAIM
      expected: NO_DETECT
    - id: ts-innerhtml-unsafe
      claim: USER_INPUT_TO_HTML_SINK
      truth: VULNERABLE
      expected: DETECT
    - id: api-bola-same-role
      claim: CROSS_OWNER_PRIVATE_DOC_DENIED
      truth: EXPECT_DENY
      expected: POLICY_ASSERTION
```

This is **not a native test format** of Semgrep, CodeQL, or ZAP. Write version-appropriate adapters and keep ground truth in a protected source of truth; never run `test accept` or update expected outcomes from actuals when an analyzer misses a bug without investigating.

## 13. Coverage Is the Implicit Denominator of Every Detection Metric

A scanner that does not read a file or route cannot emit an alert; a `0 alerts` result may simply reflect **lack of observation**.

### 13.1. Coverage Matrix

| Dimension | SAST (Semgrep/CodeQL) | DAST (ZAP/API) | Evidence |
|---|---|---|---|
| Source/version | Repo, commit, branch | Deployed build SHA | Manifest/CI provenance |
| Language/files | Parsed/scanned/ignored/generated | Not directly applicable | Inventory, parser/extractor logs |
| Rules/queries | Active rule IDs, model packs, engine | ZAP passive/active rules/add-ons | Ruleset hash and mode |
| Risk paths | Controller→helper→sink, guard | Endpoint/operation/parameter | Path/route coverage plan |
| Authentication | Source code policy | Actual session/token/role | `/api/me`, positive controls |
| Tenant/owner | Code lookup/guard | A/B same-role tests | Allow/deny assertions |
| Runtime config | IaC/app config | Ingress headers, TLS, cookies | Response/config evidence |
| Completion | Query evaluation/report complete | Spider/passive/active jobs complete | Task status, timeout logs |
| Report ingestion | BQRS/SARIF server UI | JSON/HTML/HAR if allowed | Parsed artifact, timestamps |
| Safety-check coverage | Known unsafe/safe fixtures | Seeded API risk scenarios | Expected vs observed matrix |

### 13.2. File Count Is Insufficient for Dataflow

A CodeQL database containing 100/100 Java files yet lacking a **method call graph** due to misconfigured builds may fail to trace source→sink. Beyond file counts, use **smoke queries** checking types/methods, positive fixtures, and engine modes. Semgrep needs executed rules, skipped/parse errors, and language features; ZAP needs route, auth, and HTTP method coverage.

### 13.3. Do Not Reward a Disabled Scanner

```text
Run A:
  raw alerts 30
  required source files parsed 100/100
  required rules active 120/120
  unsafe positive scenarios 18/18 detected

Run B:
  raw alerts 0
  required source files parsed 60/100
  required rules active 50/120
  unsafe scenarios 2/18 executed

Wrong: false positives eliminated / tool improved.
Correct: INCONCLUSIVE_COVERAGE; not comparable to A.
```

### 13.4. Synthetic Tracking Manifest

```yaml
scanCoverage:
  exampleOnly: true
  sourceCommit: abc1234
  toolVersion: pinned
  requiredLanguages: [java, typescript]
  requiredFiles: 120
  scannedRequiredFiles: 120
  criticalParseErrors: 0
  requiredRulesEnabled: true
  expectedUnsafeFixtures: 15
  detectedUnsafeFixtures: 15
  expectedSafeFixtures: 8
  correctlyIgnoredSafeFixtures: 8
  protectedRoutesVisited: NOT_APPLICABLE_TO_SAST
  status: EXAMPLE_ONLY
```

Never hardcode `scannedRequiredFiles: 120` to PASS; values must come from a protected inventory and actual scanner output.

## 14. Reading Metrics by Tool/Rule/Service to Avoid Misleading Aggregates

### 14.1. Useful Slices

- `scanner × ruleId/ruleFamily`: e.g., Semgrep Java injection vs CodeQL Java taint.
- `language × framework`: Spring, JS/TS SPA, Python API.
- `repository × asset criticality`: payments/auth vs docs tooling.
- `new-code vs legacy` and cohort by detection date.
- `severity/confidence` per engine, without silently equating scales.
- `structural/taint/passive/active` alongside capability/version.
- `authenticated/anonymous` and production-like vs sandbox.
- `manual vs tool-assisted review` if publicly measured by process.

### 14.2. Reporting Raw and Unique Together

| Tool/Mode | Raw Obs | Unique Candidates | Adjudicated TP | Adjudicated FP | Unresolved | Reviewed PPV |
|---|---:|---:|---:|---:|---:|---:|
| Semgrep structural Java | 90 | 45 | 20 | 15 | 10 | 57.1% |
| CodeQL Java taint | 50 | 30 | 18 | 7 | 5 | 72.0% |
| ZAP passive staging | 100 | 55 | 9 | 21 | 25 | 30.0% |

Synthetic figures, where `20+15+10=45`, `18+7+5=30`, `9+21+25=55`. PPV is computed **over adjudicated TP+FP**, excluding unresolved; raw obs differ from unique due to deduplication.

**Do not rank CodeQL “better” than ZAP purely from 72% vs 30%**, since alert sets, detection targets, risk, environments, access levels, and sampling differ.

### 14.3. Simpson's Paradox and Mix Shifts

Overall PPV can drop when adding heuristic rules for new risk classes even if every rule family remains solid. Conversely, PPV rises when disabling noisy rules that also caught critical TPs. Monitor composition and required coverage rather than rewarding alert reduction.

### 14.4. A 100% Ratio on One Case Is Not Better Than 90/100

A rule with `1 TP/1 reviewed = 100%` has `n=1`; another with `90 TP/100 = 90%` delivers far higher detection yield. Always show numerators/denominators, confidence intervals where needed, and unreviewed cases.

## 15. Defining and Measuring Real “Verification Cost”

**Verification cost** is the effort required to decide whether an observation is true/false and confirm remediation—not just scanner runtime. Separate human, compute, and environment costs.

### 15.1. Cost Components

| Component | Work Example | Unit |
|---|---|---|
| **Triage intake** | Open issue, verify commit/rule/duplicates | Person-minutes |
| **Source review** | Read code, trace source→sink, guards | Person-minutes |
| **Reproduction** | Build fixture/test route, verify claim | Person-minutes + runtime |
| **Coordination** | Consult developer, security reviewer, QA | Person-minutes |
| **False-positive disposition** | Write reason/evidence, approve narrow suppression | Person-minutes |
| **Fix design/code** | Update API logic/query/authorization | Developer minutes, **separate from triage** |
| **Regression tests** | Unit/integration/API tests, CI reruns | Person-minutes + runner |
| **Retest/closure** | Compare scans, check status/behavior | Person-minutes |
| **Tool execution** | Runner CPU/VM/container time | Runner-minutes / compute cost |
| **QA infrastructure** | DB fixtures, staging namespace, IdP stub | Minutes / currency |
| **Governance/audit** | Exception owner/approval/SLA review | Person-minutes |
| **Opportunity cost** | PR wait, interruptions, context switching | Estimate separately; do not double-count |

### 15.2. Time-to-Triage Differs from Hands-On Minutes

- `time_to_first_touch`: calendar time from alert creation until someone starts checking.
- `reviewer_hands_on_minutes`: total actual effort.
- `time_to_adjudication`: calendar time from alert creation to TP/FP/INCONCLUSIVE label.
- `time_to_fix_verified`: calendar time until patch/regression verified.
- `queue_wait_minutes`: waiting on reviewers/environments/approvals.
- `scanner_runtime_minutes`: machine time running the scan.

A finding taking 3 days to triage yet only 20 minutes of reviewer work means **3 days latency**, **20 minutes effort**. Merging them obscures whether to add reviewer capacity or tune rules.

### 15.3. Activity-Based Costing: Unit Rates for Simulation Only

Suppose a week has 40 adjudicated unique findings: 12 TP, 28 FP. Averages:

- 12 TP × 40 min verification = 480 minutes.
- 28 FP × 18 min verification = 504 minutes.
- Total reviewer effort = 984 minutes = **16.4 hours**.
- At a hypothetical internal rate of **600,000 VND/hour**, verification costs **9,840,000 VND**.

Broken down:

\[
C_{\mathrm{TP-review}} = 8\text{ hours}\times600{,}000
=4{,}800{,}000 \ \mathrm{VND}
\]

\[
C_{\mathrm{FP-review}} = 8.4\text{ hours}\times600{,}000
=5{,}040{,}000 \ \mathrm{VND}
\]

\[
C_{\mathrm{review-per-TP}} =
\frac{9{,}840{,}000}{12}=820{,}000\ \mathrm{VND}
\]

**This is synthetic data** covering only reviewer cost on those 40 labeled cases; it **excludes** remediation, test environments, scanner infra, backlog, and risk severity value. Without a representative review sample, never extrapolate this per-TP cost across the whole company.

### 15.4. General Formula

\[
C_{\mathrm{verification}} =
\sum_i \left(t_{i,\mathrm{review}}\cdot r_{\mathrm{reviewer}} +
t_{i,\mathrm{developer}}\cdot r_{\mathrm{developer}} \right)
+ C_{\mathrm{test-env}} + C_{\mathrm{CI}}
\]

When comparing efficiency, state cost boundaries. **Do not double-count** developer fix effort inside “triage cost” if dashboards already track `remediationCost`. Apply consistent loaded rates/exchange rates and avoid logging sensitive salary figures.

### 15.5. FP Cost vs FN Impact

FPs waste reviewer time, erode trust, and delay releases. Yet **FNs can cause far greater damage** that is often hard to quantify precisely. Never invent arbitrary ROI figures like “each FN costs 100 million” without credible risk/impact data; use risk severity, exposure, estimated consequence ranges, and governance instead.

### 15.6. Pareto by Rule

Suppose 15 rules cause 80% of FP review time. Prioritize tuning **rules that consume heavy time while yielding few actionable TPs**, weighing security value and known FNs for each rule. Never disable a critical taint rule just because it takes effort; improve sanitizer models, scope, UI evidence, or triage playbooks first.

## 16. Triage Productivity: Going Faster Without Reckless FP Labels

A good verification workflow puts key context right inside the issue:

- Link to exact commit/line/branch, rule ID, and description.
- Source→sink/secondary locations and runtime route mapping.
- Confidence/mode, scanner/parser warnings, suppression history.
- Relevant API wrapper/sanitizer/authorization policy docs.
- Minimal safe repro/test fixture, never destructive payloads.
- Standard fix pattern or contextual coding guidelines.
- Outcome controls requiring **reason and reviewer**.
- Automatic linking of duplicate observations across tools.

### 16.1. Automate Clerical Work, Not Risk Adjudication

You can auto-populate source SHA, rule metadata, duplicate candidates, owner mappings, scan dates, and CI links. Yet auto-marking **FP** because “another scanner missed it” or “file is in a test folder” risks FNs. Every auto-disposition needs a narrow policy, fixtures, and audit—especially for security-critical patterns.

### 16.2. Triage Playbook by Rule Family

| Rule Family | Data That Cuts Effort | False-Positive Trap |
|---|---|---|
| SQL injection | Query builder semantics, driver binds, taint path | Confusing raw SQL and prepared values |
| SSRF | URL source, allowlist, redirects, DNS/egress policy | Checking hostname string only, missing redirects |
| DOM XSS | Source, HTML vs JS context, DOM sink | Confusing trusted markup and user input |
| File traversal | Canonical root, symlinks, filesystem permissions | Trusting `normalize` to prevent races |
| BOLA | Trusted principal/owner/tenant policy, A/B fixtures | Looking only for role-based `@PreAuthorize` |
| Cookie/security headers | Final ingress HTTP response, proxy config | Reading source while ignoring TLS termination |
| Weak crypto | Hash/cipher purpose, data sensitivity | Public checksums flagged as password hashing |

### 16.3. Comparing Cost Before and After

If adding a triage template drops median source review from 20 to 11 minutes while **adjudication disagreement spikes**, do not declare victory. Measure **quality**: reopened FPs, corrected labels, escaped known FNs, reviewer agreement, test reproduction, and impacted risk.

### 16.4. Check Whether Automation Increases Selection Bias

An ML triage assistant may prioritize “easy-to-confirm” alerts, lifting reviewed-sample PPV while letting hard cases age untouched. Monitor age and sampling coverage across all strata. AI suggestions are signals only—never record verdicts without a reviewer and evidence.

## 17. Break Verification Time Down by Outcome

| Outcome | Typical Work Required | Suggested Cost to Track |
|---|---|---|
| TP confirmed | Source trace + policy/runtime check | Reviewer effort to validate |
| FP confirmed | Check guard/sanitizer, write reason | Reviewer effort + rule tuning cost |
| Duplicate | Match root-cause identity | Dedup automation / reviewer minutes |
| UNKNOWN | Wait on code/docs/test fixtures | Queue time + investigation time |
| INCONCLUSIVE | Missing permissions/env/session | Environment setup/retry |
| Risk accepted | Owner/expiry/controls approval | Governance review |
| Fix verified | Code review + regression scans/API tests | Remediation verification separate |
| NOT_RUN / COVERAGE_GAP | Fix CI/config/build/scope | Pipeline recovery time |

### 17.1. Avoiding Double-Counting Effort

A developer and an AppSec reviewer pair-review a screen for 30 minutes: depending on the KPI, count **30 elapsed minutes** yet **60 person-minutes of effort**. Track both if optimizing capacity. If a scanner restarts 3 times, record compute retry cost; do not fold it into human review.

### 17.2. Distinguishing Costs to Guide Decisions

- Optimize scanner runtime if CI hits CPU bottlenecks.
- Optimize rule/message/path evidence if reviewer effort is high.
- Optimize authentication/seeding/readiness if DAST cannot test.
- Optimize duplicate grouping if raw alerts are high yet root causes are few.
- Optimize fixture regressions if every upgrade introduces FNs.
- Optimize review SLA/ownership if queue delay is high despite low effort.

## 18. Operational Metrics Paired with FP/FN

A balanced suite covers **detection quality, verification quality, scope, and operations**.

| Group | Metric | Meaning |
|---|---|---|
| Detection | `PPV_reviewed` | Precision within adjudicated set |
| Detection | `fixture_recall` | TP/(TP+FN) in known-vulnerable corpus |
| Detection | `known_FN_count_by_family` | Known misses needing fixes |
| Detection | `FP_share_by_rule` | Rule families driving noise |
| Coverage | `critical_files_parsed` | SAST source coverage |
| Coverage | `required_rules_enabled` | Security policy applicability |
| Coverage | `auth_and_route_coverage` | DAST actually reaching endpoints/identities |
| Verification | `adjudication_rate` | Concluded share of total unique candidates |
| Verification | `reviewer_hands_on_minutes` | Actual human effort |
| Verification | `review_cost_per_verified_TP` | Cost within published boundary |
| Verification | `UNKNOWN_age_p95` | Hard/evidence-lacking backlog |
| Remediation | `fix_verification_rate` | Fixed findings actually retested |
| Remediation | `time_to_fix_verified_p95` | Risk resolution latency |
| Operations | `scanner_error_rate` | Stability |
| Operations | `full_scan_freshness` | Avoiding stale reports |
| Operations | `CI_p95_latency` | Developer feedback |
| Governance | `exception_expired_count` | Accepted-risk governance |
| Governance | `reviewer_disagreement_rate` | Adjudication consistency |

### 18.1. Avoid a Single Composite Score

A “SAST effectiveness score 92/100” lacking definitions and weights can conceal critical FNs or zero coverage. Show metrics side by side; if using a composite score, publish weights and **mandatory guardrails**: any critical FN or coverage gap forbids a green score regardless of high PPV.

### 18.2. Define Data via Versioned Schemas

If the team changes deduplication (from alert-level to logical-issue-level), the PPV trend experiences a **break in series**. Record `metricDefinitionVersion` and backfill/restate history if needed. Never compare dashboards before and after a denominator change without annotating it.

## 19. Dashboard: Placing Quality, Coverage, and Cost Side by Side

An actionable dashboard must simultaneously display **detection effectiveness**, **unresolved volume**, **miss sources**, and **verification cost**.

### 19.1. Recommended Dashboard Structure

**Block 1 — Cohort Overview**

| Metric | Sample Value | Interpretation |
|---|---:|---|
| Raw observations | 240 | Input noise/workload, undeduplicated |
| Unique candidate findings | 90 | Logical triage volume |
| Adjudicated TP | 25 | Reviewed true findings |
| Adjudicated FP | 30 | Reviewed false findings |
| UNKNOWN/INCONCLUSIVE | 35 | Excluded from PPV numerator/denominator |
| PPV on adjudicated | 45.5% | `25/(25+30)`, sample-dependent |
| Known vulnerable fixture detections | 10/12 | 83.3% recall on that corpus |
| Critical source/rule coverage | 100/100 and 105/105 | SAST coverage passing |
| Required authenticated DAST routes | 8/10 | DAST coverage **failing** |

Data is **synthetic and constructed for internal consistency**: `25+30+35=90`; `240-90=150` is extra observations over unique candidates under this grouping—**never assume those 150 are false positives**. Takeaway: passing SAST coverage does not erase a DAST route gap; the overall gate must verify all required controls.

### 19.2. Useful Charts and Alerts

- **Line chart:** weekly `PPV_reviewed` with reviewed sample size and metric definition version.
- **Stacked bar:** TP/FP/UNKNOWN by tool × rule family, including duplicate classifications.
- **Heatmap:** known FNs/coverage gaps by CWE × language × rule × engine mode.
- **Histogram:** reviewer hands-on minutes by outcome, showing median/p95.
- **Scatter:** PPV (X-axis) vs reviewer cost per finding (Y-axis), marker size scaled by logical TP yield.
- **Control chart:** p95 time-to-triage and share of high-risk unresolved past SLA.
- **Coverage panel:** required Java files, QL packs, parser errors, ZAP protected routes, and positive fixtures.
- **Governance panel:** accepted risks with expiry and unfixed/unretired known FNs.

### 19.3. Never Paint Empty Data Green

`PPV=NOT_ESTIMABLE`, `fixtureCount=0`, `scanStatus=FAILED`, or `DAST_AUTH_NOT_VERIFIED` must explicitly display **insufficient evidence**, never 0% FP or 100% recall. For risk-critical checks, the overall verdict is `INCONCLUSIVE_COVERAGE` or `FAIL_POLICY` per rules.

### 19.4. Drilldowns Must Answer “Why”

One click from `FP rate high` should lead to:

1. Rule IDs and scanner version.
2. Related logical findings and duplicate mappings.
3. FP root causes such as source/sink/sanitizer.
4. Problematic code/API contexts.
5. Reviewer minutes/cost.
6. Available positive/negative fixtures.
7. Owner and proposed rule/model improvements.
8. Expected risk when altering rules.
9. Known FNs that rule changes could hide.

If a dashboard only prints “FP 23%” with no drilldown to concrete examples, turning metrics into improvements becomes difficult.

## 20. Computing Metrics from the Findings Ledger: Avoiding Join and Denominator Bugs

### 20.1. Normalized Data Model

```text
scan_runs
  run_id, tool, version, commit_sha, rulepack_digest, scope, completed

observations
  observation_id, run_id, rule_id, location, logical_finding_id

logical_findings
  logical_finding_id, first_seen_commit, risk_path, owner

adjudications
  logical_finding_id, adjudication_version, reviewer, label,
  decision_time, reason_code, evidence_ref

review_events
  event_id, logical_finding_id, reviewer, activity, minutes

known_vulnerable_scenarios
  case_id, claim, language, ground_truth, version, required

scenario_results
  case_id, scan_run_id, observed, coverage_status

risk_exceptions
  logical_finding_id, approver, reason, expiry, controls
```

**This table is a conceptual data contract**, not a database created by this article. If one observation spans multiple paths or one finding has many observations, linking tables may need many-to-many relations; avoid joins that multiply time/cost.

### 20.2. Illustrative SQL Query: PPV on Adjudicated Unique Cases

```sql
-- Illustration only; schema/version and label policy are internal.
-- latest_decision returns one currently valid label per logical finding.
SELECT
  COUNT(*) FILTER (WHERE label = 'TP') AS tp_count,
  COUNT(*) FILTER (WHERE label = 'FP') AS fp_count,
  COUNT(*) FILTER (WHERE label IN ('UNKNOWN', 'INCONCLUSIVE'))
    AS unresolved_count,
  CASE
    WHEN COUNT(*) FILTER (WHERE label IN ('TP', 'FP')) = 0
      THEN NULL
    ELSE
      COUNT(*) FILTER (WHERE label = 'TP')::numeric
      / COUNT(*) FILTER (WHERE label IN ('TP', 'FP'))
  END AS reviewed_ppv
FROM latest_decision
WHERE cohort_week = 'illustrative-week'
  AND measurement_unit = 'logical_finding';
```

Note that `FILTER` and `::numeric` syntax belong to SQL dialects such as PostgreSQL; not every SQL engine supports them verbatim. `latest_decision` and `cohort_week` are synthetic views/columns; real implementations must define cohorts by first-seen time and versioned adjudications.

### 20.3. Why Directly Joining Observations to `review_events` Is Wrong

One logical finding has 4 observations from 3 scanners and 5 review events. Directly joining the two tables produces **20 rows**, multiplying effort by 4 or 5. Compute:

1. Total effort by `logicalFindingId` in `review_events`.
2. Latest valid adjudication by `logicalFindingId`.
3. Observation counts separately, joining only aggregated results.
4. When attributing to rules, apply an attribution policy whose weights sum to 1 across shared costs—or report multi-attributed costs with a non-additive warning.

### 20.4. Query Checking Cost by Outcome

```sql
-- Assumes one row per review event, not joined to raw observations.
SELECT
  outcome_at_event,
  COUNT(*) AS review_events,
  SUM(minutes) AS reviewer_minutes
FROM review_events
WHERE cohort_week = 'illustrative-week'
GROUP BY outcome_at_event;
```

If an outcome changes during a later re-review, version it or consistently query the current label at a fixed snapshot. Never silently reclassify all historical effort from a case flipped FP→TP without documenting the rule.

## 21. Alerting Known FNs and FPs in CI/CD

A measurement program adds value only when metrics inform engineering decisions **proportionally**, without creating pressure to suppress bugs.

### 21.1. Gate Types

| Gate | Input | Fails When |
|---|---|---|
| **Execution gate** | Scanner exit, parser/extractor, report parsing | Job fails, incomplete, stale |
| **Coverage gate** | Required files/rules/routes/identities | Critical coverage missed |
| **Rule regression gate** | Known unsafe/safe fixtures | Unsafe positive missed or safe FP exceeds policy |
| **Risk gate** | Blocking/open TP candidates | Confirmed critical, unreviewed critical, or expired exception |
| **Adjudication SLA gate** | Review backlog | High-risk unresolved past policy SLA |
| **Cost guardrail** | Reviewer/runner cost | Exceeding SLO triggers review/tuning, never auto-disabling checks |
| **Governance gate** | Changes to rules/ignores/models | Lacks protected approval and regression tests |

High cost can trigger review/tuning, **never automatic deactivation of vulnerability classes** followed by passing releases.

### 21.2. Illustrative Verdict Logic

```javascript
function evaluateMeasurementAwareGate(run) {
  if (!run.sourceRevisionValid || !run.rulesetProvenanceValid) {
    return "INVALID_PROVENANCE";
  }
  if (!run.scannersComplete || !run.reportsParsed) {
    return "SCAN_FAILED";
  }
  if (!run.requiredFilesScanned || !run.requiredRulesEnabled ||
      !run.requiredRoutesAndIdentitiesCovered) {
    return "INCONCLUSIVE_COVERAGE";
  }
  if (!run.unsafeControlTestsPassed || !run.safeControlTestsPassed) {
    return "DETECTOR_REGRESSION";
  }
  if (run.unresolvedKnownCriticalFalseNegatives > 0) {
    return "FAIL_REQUIRED_DETECTION";
  }
  if (run.confirmedBlockingFindings > 0) {
    return "FAIL_SECURITY";
  }
  if (run.unreviewedBlockingFindings > 0) {
    return "REVIEW_REQUIRED";
  }
  if (run.expiredRiskAcceptances > 0) {
    return "FAIL_POLICY";
  }
  return "PASS_WITH_DECLARED_SCOPE";
}
```

This is **pseudocode**, not a Semgrep/CodeQL/ZAP function. It does not demand every low-severity FP be fixed before merge; policy must define required rules, blocking thresholds, and exceptions. Inputs must originate from protected CI/test evidence, not files authored in the PR.

### 21.3. Never Gate on Raw FP Rate Alone

If PPV drops because the team enabled a new detector for a risk family that previously had zero coverage, cutting the detector to restore PPV degrades security. When FPs climb, open an investigation ticket, rule tests, and owner task; gates should enforce **critical cases, required coverage, and known FNs**, while PPV/cost serve as **optimization signals** under review.

### 21.4. When Tools Disagree

For example, CodeQL flags a SQLi taint path while ZAP returns 0 alerts because API auth failed. Right conclusion: CodeQL candidate needs review, DAST is `AUTH_NOT_VERIFIED`; **never** automatically mark CodeQL as FP. Conversely, if ZAP catches a missing `Secure` cookie at ingress while Semgrep sees nothing in Spring source, the header may be configured outside the repo; SAST silence does not invalidate a runtime finding.

## 22. Case Study: 240 Dashboard Alerts Yield Only 25 Verified TPs

### 22.1. Synthetic Context

`lab-commerce` has a Java/Spring API, TypeScript SPA, and staging ZAP. One week's scanner outputs:

```yaml
labWeeklyMetrics:
  exampleOnly: true
  timeWindow: illustrative-week
  rawObservations: 240
  uniqueCandidates: 90
  adjudicated:
    truePositive: 25
    falsePositive: 30
    unresolved: 35
  fixtureCorpus:
    knownVulnerableScenarios: 12
    detected: 10
    knownMissed: 2
    safeScenarios: 20
    incorrectlyAlerted: 3
    correctlyIgnored: 17
  requiredSastCoverage:
    criticalFiles: "100/100"
    requiredRules: "105/105"
  requiredDastCoverage:
    authenticatedOperations: "8/10"
  result: INCONCLUSIVE_COVERAGE
```

**No real scan ran here.** Two known FN scenarios and two untested authenticated operations require investigation before claiming safety.

### 22.2. Valid Calculations

Production observed reviewed PPV:

\[
\frac{25}{25+30}\approx45.5\%
\]

Fixture recall:

\[
\frac{10}{10+2}\approx83.3\%
\]

Fixture FPR:

\[
\frac{3}{3+17}=15\%
\]

Fixture precision:

\[
\frac{10}{10+3}\approx76.9\%
\]

Never compare 45.5% reviewed PPV on live alerts against 76.9% fixture PPV and claim the tool “performed worse on production”: those are two different populations.

### 22.3. Hypothetical Reviewer Cost in the Case Study

Suppose:

- 25 TP cases × 35 min/case = 875 minutes.
- 30 FP cases × 14 min/case = 420 minutes.
- Total adjudicated = **1,295 minutes ≈ 21.58 hours**.
- At a synthetic **400,000 VND/hour**, reviewer cost ≈ **8,633,333 VND**.
- FP review cost alone = `420/60 × 400,000 = 2,800,000 VND`.
- Cost per verified TP (triage of reviewed cases only) ≈ `8,633,333 / 25 = 345,333 VND`.

Excludes 35 unresolved cases, tool compute, remediation, and QA infrastructure. Print this boundary right beside the figures so viewers do not imagine total AppSec cost is only 8.6 million VND.

### 22.4. Controlled Improvement Plan

1. Deduplicate 240 raw observations into 90 logical cases while preserving mappings.
2. Review the 35 unresolved cases by risk/age and sampling; never default them to FP.
3. Verify the 2 known FNs in CodeQL/Semgrep rule tests and assign root-cause categories.
4. Repair ZAP auth/seed/route coverage to reach 10/10 required operations.
5. Review top FP-producing rules and add safe negative fixtures.
6. Preserve high-value TP detection after rule tuning.
7. Track review effort and time-to-adjudication before/after.
8. Run comparable scanner versions/source/corpus for meaningful metric comparisons.
9. Report `INCONCLUSIVE_COVERAGE` until mandatory controls pass.
10. Never delete accepted vulnerabilities from historical TP metrics.

### 22.5. Expected Outcomes After Improvement

Claim **measurable improvement** only if:

- Required files/rules/route/role paths remain covered.
- Known unsafe cases continue to be detected.
- Safe fixtures show fewer FPs without raising FNs.
- PPV improves on comparable populations/sampling, with stated uncertainty.
- Reviewer time/cost decreases on the same case mix.
- Rule/engine versions and baseline provenance are recorded.
- Risk exceptions and unknown backlogs remain visible.

## 23. Measuring Effectiveness Over Time: Keeping Cohorts and Definitions Stable

### 23.1. Cohort by First-Seen vs Closure Date

When looking at findings “closed this week,” a team clearing a large backlog of old TPs can make `TP_week` jump even if the scanner found nothing new that week. To evaluate detection, choose **cohorts by detection time / scan run**. To evaluate remediation, choose **cohorts by verified fix date** or survival/age analysis; never merge the two axes.

### 23.2. When Rule/Tool Versions Change

A rule update causing 30 new alerts may be **newly detected existing issues**, not 30 code regressions. Conversely, a model upgrade causing 10 alerts to vanish may be a false-negative regression. Evaluate on a frozen corpus/positive controls and publish a rule/engine changelog rather than reading raw trends as if configurations stayed identical.

### 23.3. Review History and Reclassification

A case marked FP in week 1 is proven TP by QA in week 3. Maintain:

- Audit trail of old decision and new evidence.
- `decisionVersion` and `reclassifiedAt`.
- Reopen the logical issue and update owner/remediation.
- Update metrics via annotated restatement rather than silently rewriting history.
- Check whether other cases with the same reason code were falsely marked FP.

### 23.4. Detection Time and Fix Time

- `time_to_detect`: from vulnerability introduction to first valid scanner observation; introduction time is sometimes unknown.
- `time_to_first_review`: from observation to review start.
- `time_to_adjudication`: until TP/FP label.
- `time_to_remediate`: from validated TP to deployed patch.
- `time_to_fix_verify`: until complete verification evidence.
- `escape_time`: from deployment to discovery of an FN (if any).

Do not report mean-to-detect if the introducing commit is unknown; use time from release or mark `UNKNOWN_ORIGIN`.

## 24. Audit Questions to Safeguard Metric Integrity

An independent reviewer should be able to answer:

1. How many raw observations vs unique logical candidates exist?
2. Could current deduplication rules merge distinct risk paths?
3. Which cases have **evidenced** TP/FP labels, and who decided?
4. How many `UNKNOWN`/`INCONCLUSIVE` exist, and how old are they?
5. How were samples selected, and is there selection bias?
6. If FPR is reported, is there a real **TN universe** or is it only FP share?
7. Where does the known-FN register get its data—is ground truth independent?
8. Were any known FNs or coverage gaps erased because a scanner failed to run?
9. Are required files/rules/API routes excluded or unscanned?
10. Were scanner errors/parse warnings turned into 0 alerts by CI?
11. Are commands/engines/rulepacks/versions logged for reproducibility?
12. Is review effort measured in person-minutes or elapsed time?
13. Is there double counting from joining raw observations with review events?
14. What costs are included vs excluded in published cost per TP?
15. Were metric definitions/units changed without restating history?
16. Did rule tuning test unsafe/safe fixtures and check known-FN regressions?
17. Do accepted risks have owners, approvals, and expiries?
18. Are role/tenant positive controls complete in DAST API tests?
19. Are 0 ZAP alerts paired with authenticated coverage evidence?
20. Can the dashboard safely drill down to redacted issues/tests?

## 25. Causal Tool Improvements Guided by Metrics

### 25.1. Semgrep: False Positives from Pattern or Taint Config?

For structural rules, reviewers must know whether the rule claims **“dangerous API used”** or **“untrusted dataflow reaches API”**. `pattern: executeRaw(...)` may match a safe literal query—still a TP if policy demands reviewing all raw SQL usage, yet not a TP under a SQL injection claim.

When FPs are high:

1. Gather 10–20 representative FPs for the same rule ID across frameworks/method overloads.
2. Inspect source/sink declarations, metavariables, `pattern-inside`, `pattern-not`, and sanitizer semantics.
3. Propose a justified narrower rule version; never add `pattern-not` merely because an alert is inconvenient.
4. Add both a safe negative fixture **and** an unsafe positive fixture using the same API family.
5. Run rule tests per Semgrep syntax/version and scan a stable corpus.
6. Compare PPV, known FNs, and source/rule coverage before/after.
7. Record the rulepack digest change and rule owner.

Example valid goal: suppress FPs on `AuditGateway.executeRaw` when it is strictly a log writer, **without** missing the real SQL sink `RawSqlGateway.executeRaw` used in production.

### 25.2. CodeQL: Missed Due to Dataflow Model, Extraction, or Query?

When a verified SQLi path goes unreported:

- Check whether source/sink AST elements exist in the CodeQL database.
- Verify extractor/build/commit profile matched.
- Verify QL suite and models-as-data loaded and source/sink kinds align.
- Check local/global taint, `summaryModel`, `barrierModel`/guard semantics.
- Compare `.expected` and `.actual` in query tests.
- Inspect path-problem metadata, SARIF generation/upload, and suppression/branch filters.
- Confirm the query consumes model packs; custom queries hardcoding sources/sinks **do not automatically inherit** data-extension rows.
- If a limitation stems from language/edition, log the capability gap and compensating test rather than forcing the analyzer to claim support.

Notably, a `barrierModel` treating `String.trim()` as a SQL sanitizer may **drop fixture recall** while cutting alert volume; dashboards must flag that as a regression, not a false-positive reduction win.

### 25.3. OWASP ZAP: False Positives and Missing HTTP Coverage

For ZAP:

- Verify the final HTTP response from the real ingress; direct staging ports may differ from the production gateway.
- Confirm the scanner sent requests to the right API route/operation/method.
- Verify Context auth, session expiration, user/tenant identity, and positive controls.
- Distinguish **passive rules** reading existing traffic from **active scanners** sending probe payloads.
- Check OpenAPI/GraphQL imports, AJAX/browser navigation, excluded methods, and redirects.
- Inspect risk, confidence, redacted evidence snippets, and rule/add-on versions.
- Never treat GraphQL `HTTP 200` as a successful operation if the body contains `errors`.
- For BOLA/BOPLA/BFLA, use custom business-policy API tests rather than expecting generic ZAP to guess owner/tenant policies.

A ZAP alert about a missing `Secure` cookie on an internal test endpoint may be an FP relative to final-ingress policy, **or** a staging config gap needing repair. Decide only after checking HTTP evidence and deployment policy.

### 25.4. SonarQube: False Positive Review Differs from Security Hotspot Review

If SonarQube is used:

- A **Vulnerability** issue can be adjudicated FP when the rule claim fails.
- A **Security Hotspot** requires manual review and may be marked **Safe**; a Safe hotspot **is not equivalent to a false positive**.
- `Accepted` status is a governance/risk disposition, not an FP.
- `Fixed` in the UI may simply mean the finding stopped appearing; verify remediation with comparable coverage and code fixes.
- A Quality Gate covering only New Code does not prove legacy issues are resolved.
- Changing Quality Profiles/rulesets can drop FP counts without changing source code.

In multi-tool metrics, never add `Safe hotspot count` into vulnerability FP counts.

## 26. Controlled Before–After Rule Experiments

### 26.1. Never Change Detector, Population, and Reviewer Simultaneously

If rule R changes at the same time as a Semgrep engine upgrade, Java 17→21 migration, codebase refactor, and new reviewers, shifts in PPV cannot be attributed to the rule. To measure improvement:

- Hold a **frozen labeled corpus** with unsafe/safe/near-miss fixtures.
- Run rule versions R0 and R1 on the exact same corpus/tool version and source revision.
- Compare TP/FP/FN/TN using the **same unit of analysis**.
- Measure wall time and triage effort on a representative new sample during rollout.
- Monitor escaped risks and capability gaps post-deployment.
- Keep rollback ready if required detections disappear.
- Publish scope, uncertainty, and rulepack diffs.

### 26.2. A/B Rule Test Example, Synthetic Numbers

| Metric on Same Fixture Corpus | R0 | R1 |
|---|---:|---:|
| Unsafe cases (ground truth) | 25 | 25 |
| TP | 23 | 24 |
| FN | 2 | 1 |
| Safe cases | 40 | 40 |
| FP | 12 | 5 |
| TN | 28 | 35 |
| Recall | 92% | 96% |
| FPR | 30% | 12.5% |
| Precision | 65.7% | 82.8% |

Math: R0 precision `23/(23+12) ≈ 65.7%`; R1 precision `24/(24+5) ≈ 82.8%`; R1 FPR `5/(5+35) = 12.5%`. Across 65 corpus cases, this is **evidence of fixture improvement**, not proof of production performance; monitor tool applicability and post-rollout review samples.

### 26.3. Never Blindly “Accept Expected”

A rule change stops a positive fixture from alerting. Flipping expected test output to `NO_DETECT` makes the test green yet **turns a regression into the new baseline**. Before accepting changes, verify whether ground truth actually changed. If not, roll back the rule/model or log a known FN and compensating control.

### 26.4. Verifying Cost Impact

Suppose R1 reduces FPs on a comparable population; cost savings should be calculated as **avoided FPs × reviewer minutes per FP ± CI/runtime changes**, without assigning an arbitrary dollar number to “each missed vulnerability.” If R1 increases TPs and lowers FPs yet slows queries noticeably, consider splitting fast PR checks from mandatory deep runs or tuning the engine without sacrificing detection.

## 27. Post-Release Escapes and Miss Incidents

An **escaped vulnerability** is a real flaw discovered after a gate/release that prior controls missed or left unresolved. It is an important learning source, though **not a random sample of all FNs**.

### 27.1. Analyzing an Escape

Hypothetical example:

```text
Release R42 deployed.
Internal user An could fetch private document of Binh via GET /api/docs/{id}.
A/B authorization test was not part of release gate.
ZAP baseline reached /login, never an authenticated /api/docs route.
CodeQL had no custom business authorization query.
Semgrep ran valid rules but none asserted document ownership.

After discovery:
  Root cause: missing object ownership check.
  Detector claim gap: generic tool rules did not cover policy.
  DAST coverage gap: authenticated operation never visited.
  Program failure: mandatory A/B regression test absent.
```

**Do not mark all scanners as FN under the same definition**, as each tool publishes a different scope. For the **AppSec program**, this is an escape requiring coverage, rule, and test improvements.

### 27.2. Action-Oriented Root-Cause Review

- Restore the commit and build from when the vulnerability existed.
- Pull original scanner versions, rulepacks, and scan manifests.
- Verify the vulnerability with synthetic principals and data in a sandbox; never exploit production.
- Check whether scanners analyzed the right source/route/identity.
- Identify whether a rule path failed or capability/coverage was missing.
- Add a positive vulnerable scenario and negative safe fixture.
- Fix the code (trusted principal + owner/tenant/share grants) with integration/API regressions.
- Assign owner, timeline, and retro review.
- Update the known-FN register or program coverage gap; never erase historical findings.
- Rerun the exact corpus to confirm rule/model/test improvement.

### 27.3. Caution with Escape Metrics

You can track **verified escapes per release**, **time-to-discovery**, risk severity, and **share of escapes with regression tests added**. Yet falling escape counts may simply mean nobody looked or observation time was short, not fewer real bugs; compare at equal exposure, review intensity, and audit coverage.

### 27.4. Data Security When Auditing Escapes

Incident logs can hold payloads, tokens, private requests/responses, and user identities. Redact and apply least-privilege access. Metric dashboards need only aliases, risk families, impact, owners, statuses, and restricted evidence links—never put raw exploit traces into public reports.

## 28. Practical Exercises: Calculating Metrics and Verifying Conclusions

### Exercise 1 — Alerts Are Not Vulnerabilities

Semgrep 40 alerts, CodeQL 18 alerts, ZAP 22 alerts. Triage identifies 19 logical root causes.

**Task:** Explain why you must not report “80 vulnerabilities.” Design an observations→logical findings table that avoids merging two distinct paths into one group.

### Exercise 2 — Labeling by Claim

A structural rule forbidding all `executeRaw(...)` alerts on a SQL literal, while a SQLi taint rule stays silent.

**Question:** What is TP/FP under each **rule claim**? Why avoid comparing PPV without confirming identical detection claims?

### Exercise 3 — Distinguishing FDR and FPR

18 TP and 12 FP in reviewed alerts; on a safe test corpus there are 10 FP and 90 TN.

**Task:** Calculate `PPV = 18/30 = 60%`, `FDR = 12/30 = 40%`, and `FPR_fixtures = 10/100 = 10%`. Never call 40% FPR.

### Exercise 4 — No TN Universe

A 100,000-line repo has 5 FPs and 20 TPs. The team claims 99,995 lines are TNs.

**Task:** Explain why each line is not a negative test scenario; propose ground-truth safe fixtures.

### Exercise 5 — Recall on Known-Vulnerable Scenarios

Out of 50 verified vulnerable fixtures, the scanner detects 38; 5 cases never ran due to parser failure.

**Task:** Report 38 detected, 7 missed-on-covered if covered cases equal 45, 5 coverage gaps, and two separate ratios with distinct denominators; never silently present `38/45` as full-corpus recall. If the exact covered set is unconfirmed, the verdict must be `INCONCLUSIVE`.

### Exercise 6 — Selection Bias

The team adjudicates only 30/150 High-severity alerts and claims PPV = 90% across all alerts.

**Task:** Propose stratified sampling, report `PPV_high` separately, plus unresolved share and uncertainty.

### Exercise 7 — Weighted PPV

Stratum A has 20/40 reviewed, 18 TP; Stratum B has 40/160 reviewed, 16 TP.

**Task:** Calculate weighted PPV = 50% and explain why raw reviewed PPV ≈ 56.7% is not the population estimate.

### Exercise 8 — Unknown Is Not FP

A CodeQL warning requires inspecting a custom SQL builder whose dependency source is missing.

**Task:** Choose `UNKNOWN`/`INCONCLUSIVE`; list needed evidence, owner, and SLA. Should it be suppressed to lower dashboard FPs?

### Exercise 9 — Accepted Is Not False Positive

A verified high-risk SQLi receives a 14-day deferral from the risk owner.

**Task:** Store `triageStatus=TP`, `remediationStatus=RISK_ACCEPTED`, approver, expiry, and compensating controls; never flip TP→FP.

### Exercise 10 — Fixed Findings Remain Historical TPs

The scanner validly detects SQLi in release R1; the developer fixes it in R2.

**Task:** Explain why R1's historical PPV retains the TP, while remediation transitions to `FIX_VERIFIED` upon adequate retesting.

### Exercise 11 — Known FN Due to Wrapper

A CodeQL query misses taint flowing through `TextTransforms.normalize` lacking a source; an unsafe ground-truth fixture exists.

**Task:** Record `FN_FLOW_SUMMARY_GAP`, verify DB/QL pack/model loading before adding a summary, and require positive/negative tests.

### Exercise 12 — Known FN Because Scanner Skipped

A critical Java package was excluded by an ignore glob.

**Task:** Distinguish detector missed-on-covered-case from program coverage gap; write a gate preventing a 100% recall report.

### Exercise 13 — ZAP 0 Alerts Due to Unauthenticated Run

ZAP only requested `/login`; API/private documents went untouched.

**Task:** Pick `AUTH_NOT_VERIFIED`/`COVERAGE_GAP`, design positive controls A→A/B→B and a protected route inventory.

### Exercise 14 — BOLA Outside Generic Scanner Claims

An API A/B test proves A reads B's private document; ZAP baseline had 0 alerts.

**Task:** Record a program coverage gap and propose business authorization tests rather than grading generic ZAP rules as FNs when they never claimed owner policy enforcement.

### Exercise 15 — HTML vs SQL Sanitizer

A model treats `HtmlUtils.htmlEscape` as a SQL injection barrier, causing alerts to vanish.

**Task:** Flag a known FN from overbroad sanitizer if unsafe cases stop alerting, add a regression fixture, and roll back the model.

### Exercise 16 — False Positive from Staging Proxy

ZAP scans an internal service and flags a missing `Secure` cookie; the public ingress sets `Secure`.

**Task:** Verify the claim, target topology, final headers, and policy before deciding FP vs environment mismatch; keep redacted evidence.

### Exercise 17 — Reviewer Cost

A cohort has 12 TP × 40 min and 28 FP × 18 min at a synthetic reviewer rate of 600,000 VND/hour.

**Task:** Compute 16.4 hours and 9,840,000 VND, FP review 5,040,000 VND, and review cost per TP 820,000 VND. List excluded costs.

### Exercise 18 — Wait Time vs Effort

An issue is created Monday, reviewer starts Wednesday, works 25 minutes, and concludes Friday.

**Task:** Define time-to-first-review, time-to-adjudication, and reviewer hands-on effort; propose separate queue vs effort SLOs.

### Exercise 19 — Double Counting in SQL Joins

A logical finding has 3 scanner observations and 4 review events. An unaggregated join yields 12 rows.

**Task:** Design separate aggregation by `logicalFindingId` and show why `sum(minutes)` would be tripled.

### Exercise 20 — A/B Rule Tuning

Rule R1 cuts FPs from 12 to 4 yet raises FNs from 3 to 5 on the same corpus.

**Question:** Should it deploy because PPV is higher? Explain risk-weighted decisions, critical positive fixtures, and policy guardrails.

### Exercise 21 — Query `test accept`

A CodeQL upgrade causes a positive SQLi fixture to stop alerting; the test FAILS. A developer runs `codeql test accept` to update `.expected`.

**Task:** Explain why that masks a regression, and specify the workflow to repair the model/query and retest.

### Exercise 22 — CI Turns Green with Low Coverage

Run A has 20 alerts, critical files 100/100; Run B has 2 alerts, critical files 40/100 due to parser timeout.

**Task:** Select `INCONCLUSIVE_COVERAGE`, do not count FP reduction, and propose a coverage guardrail.

### Exercise 23 — Simpson's Paradox

PPV stays steady within each rule family, yet overall PPV drops after enabling several low-confidence heuristics.

**Task:** Build a decomposition by rule/version/population and distinguish model quality from distribution shift.

### Exercise 24 — Post-Release Escaped Vulnerability

An incident proves a missing tenant check; prior scans lacked BOLA rules and ZAP lacked authenticated fixtures.

**Task:** Write a postmortem covering root cause, capability gap, required tests, and CI actions without claiming the scanner failed on an unstated claim.

### Exercise 25 — Protecting Reports

SARIF/ZAP HTTP evidence holds internal URLs, bearer tokens, and document contents.

**Task:** Design redaction, least privilege, TTL, restricted artifact storage, and safe aggregate dashboards.

### Exercise 26 — Multi-Dimensional Dashboard

Design panels for PPV with reviewed denominator, fixture recall, known-FN register, UNKNOWN backlog, critical source/rule/route coverage, reviewer cost, time-to-adjudication, and accepted-risk expiry. If one required panel lacks data, can the overall gate turn green?

### Exercise 27 — Comparing Verification Costs

Option A cuts scanner runtime by 4 minutes yet adds 10 hours/week of reviewer verification; Option B adds 2 minutes of scanner runtime and cuts reviewer work by 8 hours.

**Task:** Define cost boundaries and convert runner/human costs consistently; never choose based on scanner duration alone.

### Exercise 28 — Capstone Case Study

Given a synthetic week with 240 raw observations, 90 unique candidates, 25 TP, 30 FP, 35 UNKNOWN, 10/12 DETECT on known-vulnerable fixtures, 3 FPs on 20 safe fixtures, and 8/10 authenticated routes.

**Task:** Calculate production reviewed PPV ≈ 45.5%, fixture recall ≈ 83.3%, fixture FPR = 15%, unresolved share ≈ 38.9%, and explain why the **overall verdict is `INCONCLUSIVE_COVERAGE`** despite complete SAST rules/files.

## 29. Checklist for Honest SAST/DAST Effectiveness Measurement

- [ ] Units of analysis agreed: raw alert, observation, logical finding, root cause, and test scenario.
- [ ] Raw alert count never called vulnerability count.
- [ ] Duplicate observations linked, never marked FP just for being duplicates.
- [ ] Distinct trust boundaries/sources/tenants not merged if requiring separate tests.
- [ ] Rule claim explicitly stated before assigning TP/FP.
- [ ] Ground truth sourced from code review/fixtures/runtime evidence independent of the scanner.
- [ ] Separate labels for TP/FP/UNKNOWN/INCONCLUSIVE/NOT_RUN/COVERAGE_GAP.
- [ ] Accepted risk or fixed status never replaces historical detection labels.
- [ ] PPV uses `TP/(TP+FP)` strictly on clearly defined adjudicated sets.
- [ ] `FDR = FP/(TP+FP)` never mislabeled as FPR.
- [ ] FPR computed only with a real TN corpus sharing unit and claim.
- [ ] Recall reported only on verified vulnerable corpora with matching scope.
- [ ] Production recall never claimed when unknown bugs lack a sampling method.
- [ ] Zero denominators marked `NOT_ESTIMABLE`, never defaulted to 100%.
- [ ] Accuracy never replaces precision/recall on class-imbalanced security data.
- [ ] Sample size, sampling frame, and confidence/uncertainty disclosed.
- [ ] Reviewed samples stratified by severity, tool, rule, language, and scope.
- [ ] `UNKNOWN`/`INCONCLUSIVE` backlogs track age and reviewer owners.
- [ ] Critical unreviewed findings have SLAs and escalations.
- [ ] Reopened/wrong FP labels carry audit trails and correction processes.
- [ ] Reviewer agreement/disagreement monitored when needed.
- [ ] Known FNs drawn from independent ground truth/fixtures/reviews/incidents.
- [ ] Known-FN register stores expected/observed outcomes and tool/rule/commit versions.
- [ ] `knownFnCount=0` when `testCorpus=0` never treated as 100% recall.
- [ ] Rule/model known FNs distinguished from missing-run coverage gaps.
- [ ] Root-cause categories track `FN_SOURCE`/`SINK`/`SUMMARY`/`BARRIER`/`EXTRACTION`.
- [ ] All required unsafe positive fixtures still detected.
- [ ] Safe negative fixtures not falsely flagged under the rule's claim.
- [ ] Near-miss fixtures test same-name APIs/overloads/safe patterns.
- [ ] Rule tuning uses an invariant before/after corpus and regression tests.
- [ ] Expected test results never updated to match scanner actuals without ground-truth review.
- [ ] Source SHA, branch, scanner version, rulepack digest, mode, and analysis ID stored.
- [ ] SAST critical files parsed and required rules/queries executed verified.
- [ ] CodeQL database confirmed at the right commit with relevant methods.
- [ ] Semgrep effective includes/excludes, modes, and parser errors recorded.
- [ ] ZAP target build, auth/session, and route/operation coverage verified.
- [ ] API object authorization includes positive A→A/B→B and negative A→B controls.
- [ ] Universal 401/403/404 never treated automatically as policy PASS.
- [ ] Scanner timeouts/parse/report errors never converted into zero vulnerabilities.
- [ ] Security Hotspot Safe never added into vulnerability FP counts.
- [ ] SonarQube Accepted and Fixed never equated with false positive / remediation proof.
- [ ] CI enforces critical requirements for known-FN regressions.
- [ ] Gates evaluate execution, coverage, positive fixtures, and blocking risk separately.
- [ ] Rising PPV never used to justify cutting required rule coverage.
- [ ] Historical TP labels preserved post-remediation.
- [ ] Accepted risks have owners, approvers, expiries, and controls.
- [ ] Effort separates time-to-review, hands-on minutes, queue wait, and compute cost.
- [ ] Review events aggregated prior to joining multiple observations.
- [ ] Cost per verified TP states what is included and excluded.
- [ ] FN costs not priced arbitrarily without impact evidence.
- [ ] Median/p95 review effort and backlog age reported instead of averages alone.
- [ ] Dashboard drills down to reason codes/fixtures under proper access controls.
- [ ] Trend charts annotate/restate when rule/version/dedup definitions change.
- [ ] Raw source traces, tokens, cookies, and PII redacted/stored restricted with TTL.
- [ ] Evidence/review owners auditable without leaking sensitive data.
- [ ] Postmortems and anti-regression tests created for verified escapes.
- [ ] “0 alerts” or “0 known FNs” never labeled “application is secure”.

## 30. Conclusion: Measure Decision Quality, Not Dashboard Cosmetics

Tracking **false positives** surfaces overly broad rules, broken models, and unnecessary review expense; tracking **known false negatives** reveals real gaps in taint models, extraction, parsing, scopes, and API authentication; tracking **verification cost** guides investments across scanner speed, rule evidence, fixtures, triage capacity, or CI workflows.

A solid SAST/DAST effectiveness measurement program rests on four pillars:

1. **Clear definitions:** Alert ≠ logical vulnerability; TP/FP depend on rule claims; FPR ≠ false discovery rate; recall holds only over ground-truth universes.
2. **Sufficient evidence:** Scanners match commit/ruleset, required sources/routes/identities are covered, positive/negative fixtures pass, and unresolved items stay visible.
3. **Contextual cost:** Person-minutes, queue delays, CI compute, test environments, and cost-to-fix are reported separately rather than letting runner-minutes hide triage burden.
4. **Actionable feedback loops:** Fix source/sink/sanitizer models, add known-FN regression tests, guard runtime API policies with ZAP and custom A/B tests, govern accepted risks, and strengthen CI gates.

In module **DEVSECOPS_SAST_DAST**, Semgrep and CodeQL provide **static** observations on source/dataflow while OWASP ZAP provides **dynamic** observations on routes/runtime behaviors; each brings strengths and blind spots. **“Not detected” does not mean “nonexistent”**—especially when a scanner never reached the file/endpoint or lacked the rule capability. The ultimate goal is **fewer escaped vulnerabilities, fewer noisy false alarms, and evidence-backed release decisions**, rather than chasing an FP percentage or a green dashboard.

## References

- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/) — requirements and controls defining application-level claims and ground truth.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — runtime behavior testing methodology and evidence.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — BOLA/BOPLA/BFLA and object/policy API authorization.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameter binding semantics supporting SQLi FP/FN review.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — HTML/JS contexts and safe sinks.
- [Semgrep Documentation](https://semgrep.dev/docs/) — structural/taint scanning, rule writing, rule testing, parser/CI behavior.
- [Semgrep Writing Rules](https://semgrep.dev/docs/writing-rules/overview) — tuning rules with positive/negative samples.
- [CodeQL Documentation](https://codeql.github.com/docs/) — queries, dataflow, query testing, Java/Spring library modeling.
- [CodeQL Dataflow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — sources, sinks, local/global flows, and taint.
- [GitHub Docs: Testing custom CodeQL queries](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/test-custom-queries) — `.qlref`, `.expected`, and `codeql test run`.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — alerts, risk/confidence, passive/active scans, Context/authentication, and API import.
- [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — repeatable scan plans, reports, and tests.
- [SonarQube Server Documentation](https://docs.sonarsource.com/sonarqube-server/) — issue statuses, Security Hotspots, Quality Profiles/Quality Gates, and new-code scope.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — testing, finding management, and remediation in the SDLC.
- [OASIS SARIF 2.1.0 Specification](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — reporting model for findings and code locations.
- [NIST SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — security controls, assessment/monitoring governance.
