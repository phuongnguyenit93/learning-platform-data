# Evaluating Quality Against Verified Sample Suites Instead of Alert Counts

A security dashboard reports that Semgrep produced 230 alerts this week compared to 410 alerts last week. Did detection effectiveness improve? Not necessarily. The team may have fixed 180 real bugs; or they may have disabled two critical rules, excluded an entire source directory, or switched to scanning an incomplete build missing modules. Conversely, rising alert counts can also be good news if the scanner just caught previously missed vulnerabilities.

**Alert count is not a direct measure of detection quality.** To evaluate a scanner, rule, query pack, or combined SAST/DAST workflow, you need a **verified sample suite** (*validated benchmark/golden set*) with independent labels and evidence: which cases truly have weaknesses, which are safe, which conditions must hold, and whether the scanner succeeded or erred within that exact scope.

This lesson belongs to the **Effectiveness Metrics** chapter of module **DEVSECOPS_SAST_DAST**. The module guides learners in distinguishing SAST and DAST, reading and verifying vulnerabilities, and combining **Semgrep, CodeQL, and OWASP ZAP** with CI/CD. This lesson focuses on designing **reproducible detection-quality measurements**, rather than rewarding or penalizing teams by total alerts, report length, or dashboard colors.

> **Safety Scope:** All code and HTTP samples in this lesson use repositories, accounts, synthetic data, and authorized lab/staging environments. Snippets containing deliberately vulnerable code belong strictly inside isolated test fixtures and **must never be deployed to production applications**. Never run active DAST outside authorized targets/methods/roles, never put live tokens/cookies into a corpus, and never use customer data as ground truth without authorization.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Explain why total alerts, total “closed” findings, or green job rates **are insufficient** to measure scanner capability.
2. Build a **validated corpus** containing both vulnerable and non-vulnerable cases with provenance, labels, evidence, reviewers, versions, and scope.
3. Distinguish **ground-truth label**, **scanner prediction**, **adjudication state**, and **scan validity**.
4. Construct a **TP, FP, FN, TN** matrix, compute precision, recall, specificity, false-positive rate, and F1, and explain denominators.
5. Interpret outcomes when positives are rare, samples are small, duplicates exist, or alerts fail to map to a defined case.
6. Design oracles for SAST samples: source→sink, sanitizers, parameter binding, framework semantics, and reachability.
7. Design oracles for DAST samples: matching target build, auth/session, role/tenant, fixtures, sink reachability, HTTP responses, and postflight health.
8. Compare two versions of a Semgrep ruleset, CodeQL query pack, or ZAP test plan **on the exact same sample suite and execution conditions**.
9. Evaluate detectors by vulnerability class, language, framework, risk level, and triage cost without hiding skew behind a single average.
10. Integrate regression benchmarks and quality gates into CI/CD using **VALID, PARTIAL, INVALID, and INCOMPLETE** states rather than turning missing evidence into 0 alerts.

## 2. Why Is Counting Alerts Misleading?

### 2.1. An Alert Is a Tool Observation, Not Truth

An **alert** typically contains a rule/query/check ID, code location or HTTP request, message, tool-inferred severity/confidence, and partial evidence. It can be:

- **True positive (TP):** tool validly detected a verified positive case.
- **False positive (FP):** tool flagged a negative case according to the verified oracle.
- **Duplicate:** multiple alerts pointing to the same root cause/case.
- **Needs review/unknown:** insufficient evidence to conclude yet.
- **Not evaluated:** alert outside corpus scope or from an invalid run; never force into FP.

A “High” security label assigned by a tool does not prove exploitability. A confirmed vulnerability may still go undetected by the tool (FN). Quality measurement must separate **independently verified truth** from **detector output**.

### 2.2. Four Scenarios for the Same Alert Count Change

| Dashboard Change | Could Be Good | Could Be Bad or Unknown |
| --- | --- | --- |
| 100 → 20 alerts | 80 real bugs fixed and verified | Disabled ruleset, dropped module, shrunk coverage |
| 20 → 100 alerts | New query uncovered critical weaknesses | Noisy new rule, 80 duplicates |
| 0 alerts after a build | No detections across valid checks | Scanner crashed, missing auth, scanned login page |
| 100 findings “closed” | Effective fixes, verification, triage | Bulk closed via groundless suppressions |

**You cannot rank Scanner A vs Scanner B from total alerts alone** without knowing ground truth, scope, inputs, scan status, rulepacks, duplicates, and triage practices.

### 2.3. Counting Alerts vs Measuring Detectors Serve Different Purposes

Alert totals remain useful for **forecasting triage load**, storage sizing, and spotting anomalies. However, they should never be the **sole quality KPI**. Distinguish:

- **Volume:** how many raw alerts were emitted?
- **Detection quality:** what are TP/FP/FN on a verified corpus?
- **Coverage/validity:** which samples were genuinely analyzed/reached validly?
- **Operational utility:** how long do developers spend verifying and fixing?
- **Risk reduction:** were critical bugs fixed and verified on the exact build?

Optimizing one axis can hurt another: deleting rules lowers volume and triage effort while raising FNs; raising sensitivity boosts recall while increasing FPs.

### 2.4. Distinguishing “No Alert” from “Not Tested”

```mermaid
flowchart TD
    A["Scanner returns 0 alerts"] --> B{"Valid source/build, scope and run?"}
    B -->|"No / unclear"| C["INCOMPLETE — do not count as TN"]
    B -->|"Yes"| D{"Does case have verified ground-truth label?"}
    D -->|"No"| E["UNLABELED — needs adjudication"]
    D -->|"Yes"| F{"Ground truth positive or negative?"}
    F -->|"Positive"| G["FN on that case"]
    F -->|"Negative"| H["TN on that case"]
```

A request blocked at login or a Java module omitted from CodeQL extraction must record **`COVERAGE_INCOMPLETE`**; never promote them to **true negatives** simply because the report came back empty.

## 3. Defining a “Case” for Consistent Measurement

### 3.1. Pick the Evaluation Unit Before Computing Metrics

The *evaluation unit* must be defined **before comparing outcomes**. Examples:

| Check Type | A Case Can Be | Pitfall |
|---|---|---|
| Semgrep/CodeQL source rule | One root cause/callsite at a commit, rule hypothesis, and code context | One bug emits multiple locations |
| CodeQL taint analysis | One source→sink path/hypothesis at a fixed code revision | Many paths share one root cause |
| SQL injection DAST | Method + route + field + fixture + sink + test environment | 200 HTML login counted as tested |
| BOLA/IDOR | Route + object fixture + actor role/tenant + access invariant | 403 from broken auth treated as proper guard |
| XSS DAST | Input source + output/DOM context + render state + test oracle | Reflected string ≠ execution |
| API security regression | Operation + version + principal + workflow state + expected behavior | Counting one path drops methods from denominator |

Evaluating **by root cause** helps avoid duplicate inflation. Evaluating **by path** fits technical questions such as taint traversal, though it can inflate positive counts if one bug has dozens of paths. State the unit explicitly and compare metrics only when units match.

### 3.2. Two Mandatory Label Layers

1. **Ground truth:** whether the case is positively or negatively evidenced, pinned per version.
2. **Prediction:** whether the scanner detected that case under the defined matching rules.

For positive cases, ground truth is never simply “Semgrep flagged it once.” For negative cases, ground truth is never “ZAP did not alert.” Using tool output as its own oracle makes measurement **circular** and completely blind to FNs.

### 3.3. Recommended Label Statuses

| Label | Meaning | Enters Binary Matrix? |
| --- | --- | --- |
| **CONFIRMED_POSITIVE** | Security hypothesis holds in context, evidenced | Yes, positive class |
| **CONFIRMED_NEGATIVE** | Specific hypothesis refuted by code/runtime oracle | Yes, negative class |
| **UNRESOLVED** | Reviewers disagree or context missing | No; needs resolution |
| **NOT_APPLICABLE** | Case inapplicable to asset/hypothesis, with reason | Usually separated |
| **COVERAGE_INCOMPLETE** | Source/runtime not validly checked | No; record gap |
| **RETIRED** | Case no longer representative or fixture obsolete | Excluded from current benchmark |

Never equate **`CONFIRMED_NEGATIVE`** with “no vulnerabilities of any kind exist in this file/endpoint.” A negative label refutes only the **specific hypothesis and conditions** documented in the case.

### 3.4. Sample Record for a Case

```yaml
schema_version: "security-golden-case-v1"
case_id: "SQL-JAVA-014"
kind: "SAST"
repository: "sample-orders-lab"
source_revision: "<immutable-commit>"
language: "java"
framework: "spring-jdbc"
weakness_family: "sql-injection"
evaluation_unit: "root-cause-callsite"
subject_ref: "src/main/java/lab/OrderRepository.java"
hypothesis: "Untrusted keyword is concatenated into SQL statement text"
ground_truth: "CONFIRMED_POSITIVE"
oracle_ref: "REVIEW-014"
fixture_ref: "LAB-014"
reviewers: ["reviewer-a", "reviewer-b"]
adjudicated_at: "<actual-date>"
policy_version: "evaluation-policy-v1"
exclusions: []
```

This is an **illustrative internal schema**, not a native Semgrep/CodeQL/ZAP format. Paths and refs must actually exist and be verified in a real corpus; never fill in fake review evidence and treat a case as adjudicated.

### 3.5. Never Mix “Could Not Run” with Negative Cases

If a fixture is missing, ZAP may return 404 before hitting the sink; if CodeQL extraction skips a file, no result path emerges. In both situations, the case **was not properly tested**. Track separately:

```text
case_id = SQL-JAVA-014
ground_truth = CONFIRMED_POSITIVE
scan_status = ANALYSIS_INCOMPLETE
prediction = NOT_EVALUATED
confusion_matrix_contribution = NONE
```

Once the scan is repaired and runs validly, if it still misses the positive case, **then** count one FN. Separating validity prevents “rewarding” a scanner when it never actually saw the code or request.

## 4. Building a Trustworthy Verified Sample Suite

### 4.1. Sources of Positive Cases

Positive samples can come from:

- Fixed vulnerabilities backed by **regression tests** reproducing the root cause.
- Safe learning fixtures containing deliberately weak code and explicit oracles.
- Findings verified by two reviewers with code/dataflow/runtime evidence.
- Real incidents **anonymized and rebuilt in a lab** per policy.
- Re-vetted public benchmarks, since their labels and architectures often diverge from modern stacks.

Never place proprietary source code, secrets, or live user HTTP data into widely shared sample suites. A positive case does not require an exploit payload usable outside the lab; keep source/sink evidence, expected behavior, and assertions inside isolated environments.

### 4.2. Negative Cases Cannot Be Skipped

A suite containing only vulnerabilities measures recall, **not false-alarm avoidance**. Include negative examples where rules commonly trip:

- Fixed SQL templates passing values through proper **parameter binding**.
- Untrusted data output-encoded for the **right HTML/JS/URL context**.
- Data passing through a sanitizer matching the sink without subsequent re-decoding.
- APIs enforcing object-level authorization on the backend for the right tenant/owner.
- Validated input that never touches the sink assumed by the rule.
- Source/sink paths unreachable in the target build, when proven.
- Generated/test/mock code classified under explicit scope rules.

Negative samples should be realistic, including **hard negatives**: syntactically similar to vulnerabilities yet protected by a provable barrier. Never turn “the tool ignored the file” into a negative case.

### 4.3. Choosing a Representative Set, Not Just Easy Cases

A balanced corpus considers:

| Stratification Axis | Examples |
| --- | --- |
| Weakness | SQL injection, XSS, command injection, path traversal, BOLA, SSRF |
| Language/framework | Java/Spring, JavaScript/Node, Python/in-scope frameworks |
| Source/sink shape | Intra-function, inter-function, async, wrappers, framework APIs |
| Control | Validated binding, output encoding, allowlists, authz guards |
| Complexity | Direct calls, helper indirection, generated code, aliasing/dataflow |
| Runtime | Anonymous, authenticated, role/tenant, workflow state, API version |
| Severity/impact | High-impact routes and ordinary input paths |
| History | Fixed regressions, new rules, past FPs, investigated FNs |

Corpus positive/negative ratios need not mirror production at every stage, yet you must document the **sampling scheme**, because precision on an artificially balanced suite does not equal precision in live alert streams where real-bug prevalence differs.

### 4.4. Four Especially Useful Fixture Types

| Fixture | Purpose | Required Control Pair |
| --- | --- | --- |
| **Minimal positive** | Prove detector catches core pattern | Minimal negative with same API/context |
| **Hard negative** | Catch false alarms around wrappers/barriers | Positive variant differing only by barrier |
| **Regression positive** | Retain detection of a previously missed flaw | Fixed version of the same root cause |
| **Integration/DAST scenario** | Check route/auth/data/response oracle end-to-end | Invalid-auth or missing-fixture control to test gate |

**Do not merely edit code and compare raw alert totals before/after.** You need stable case identities and ground-truth hypotheses to know whether the detector truly improved or merely changed output formatting.

### 4.5. Separating Development Sets and Holdout Sets

To avoid “teaching to the test”:

1. Use a **development corpus** open to the team for writing/debugging Semgrep rules and CodeQL queries.
2. Maintain a **holdout corpus** with restricted access, never used directly to tune individual rules.
3. When adding cases from new incidents or false negatives, log **history** and effective dates.
4. Report scores on development and holdout sets **separately**, alongside sample sizes.
5. After many tuning iterations, the holdout can “leak” through indirect feedback; add fresh cases and review the evaluation process.

Never put real secrets into the holdout to make it “hard to guess.” Fixture difficulty must come from **security semantics**, not data exposure risk.

## 5. Label Verification Workflow (Adjudication)

### 5.1. An Independent Reviewer Must Be Able to Reproduce the Reasoning

For a sample to count as **validated**, its record needs:

1. **Hypothesis:** what specific weakness is suspected? E.g., “input `keyword` enters SQL statement text without binding.”
2. **Context:** commit/build, framework/driver version, code path, or route/role/fixture.
3. **Evidence:** source→sink path, guard/encoding, unit/integration assertions, sanitized request/response.
4. **Oracle:** what expectation confirms or refutes the hypothesis?
5. **Review:** who checked it, when, under which policy/contract?
6. **Resolution:** POSITIVE, NEGATIVE, or UNRESOLVED; confidence and caveats.
7. **Reproducibility:** can another engineer rerun it using authorized fixtures?

A note saying “looks fine” or “scanner says SQL injection” is **insufficient** for a golden label.

### 5.2. Two Independent Reviewers and Resolving Disagreements

For critical or subtle cases:

- Reviewer A inspects code/flow and records a verdict **before viewing the scanner prediction** whenever feasible.
- Reviewer B verifies from an independent angle: framework semantics, test fixtures, runtime oracles, or threat model.
- On disagreement, record both conclusions and evidence separately, setting **`UNRESOLVED`** for an adjudicator/owner.
- Never substitute majority vote or tool severity for evidence.
- When changing a label after investigation, **version the label** and log the reason; never silently overwrite history.

Inter-reviewer agreement metrics help gauge corpus difficulty, yet **agreement is not ground truth by itself**: two reviewers sharing a misconception about an API can still agree incorrectly.

### 5.3. Verifying a Positive SAST Case

An illustrative SQL injection path requires:

```text
Source: request parameter keyword
  → transform: concatenated into SQL string
  → sink: JDBC executeQuery(sql)
  → missing barrier: SQL value not bound as parameter
  → reachable: relevant controller/service path in target revision
```

Reviewers must verify:

- Is the source genuinely untrusted at the boundary?
- Does data actually enter **SQL statement syntax** or only act as a bind value?
- Does an allowlist, parameterization, or framework behavior block the hypothesis?
- Which wrapper/driver overload is invoked in the exact version?
- Is the path reachable under the target build and feature flags?
- Could an enum/constant be mistaken for user input?

A CodeQL taint path is strong technical evidence yet still needs **semantic and reachability checks**. Never automatically treat every path as proven exploitability.

### 5.4. Verifying a Negative SAST Case

Example:

```java
// Lab fixture: safe value binding.
String sql = "SELECT id FROM catalog WHERE name = ?";
return jdbcTemplate.query(sql, rowMapper, inputName);
```

If a rule flags SQL injection merely seeing `inputName` enter a query call, the reviewer checks the library overload and binding behavior. With a **fixed statement template + properly typed bind parameter**, the hypothesis “input constructs SQL text” is refuted at that callsite. That **does not prove the file is immune to all vulnerability classes**.

### 5.5. Verifying Positive/Negative DAST Cases

An API authorization case should specify:

```text
Environment: isolated staging, immutable image digest D1
Fixture: ORDER-A belongs to Alice in tenant A
Positive control:
  Alice → GET /api/orders/ORDER-A → expected 200 JSON owner=A
Negative control:
  Bob (tenant B) → same object → expected no A data
Scan prerequisite:
  Both subjects verified via auth canary
```

If Bob receives tenant-A data without authorization, the BOLA hypothesis has positive evidence. If Bob is denied per contract after both auth canaries pass, that specific hypothesis is refuted for that scenario. If Bob gets redirected to login, **never call it a verified negative**; setup broke or the session expired.

### 5.6. Failed Oracles Temporarily Prevent Scoring

A ground-truth label from code review may remain valid even if the current DAST run failed to reach the sink due to:

- expired session;
- unseeded fixture;
- 415 from wrong `Content-Type`;
- 422 from missing required field;
- gateway still running an old image;
- WAF/rate limiting blocking traffic;
- browser bypassing the proxy.

In those cases, mark **`NOT_EVALUATED`/`INVALID_RUN`**. Do not count scanner silence as FN in valid-scope detector scoring; still surface low coverage and operational causes. If measuring **end-to-end pipeline effectiveness**, track **misses due to pipeline invalidity** as a separate metric rather than folding them into the detector matrix.

### 5.7. Evidence Must Have a Lifecycle

Yesterday's label can turn wrong today if:

- code refactored;
- framework/driver changed semantics;
- route changed role/tenant rules;
- fixture contract shifted;
- scanner rule/query pack changed its hypothesis;
- test environment changed SSO/WAF policy.

Preserve **label history**, source/digest, review triggers, and `RETIRED`/`REQUIRES_READJUDICATION` states. Never score this year's scan against labels from a vanished source revision without confirming equivalence.

## 6. From Sample Suite to Confusion Matrix

### 6.1. Defining TP, FP, FN, TN

For each eligible case with a verified binary label:

| | Ground Truth: Weakness Present | Ground Truth: Weakness Absent for This Hypothesis |
| --- | --- | --- |
| **Scanner detection matches case** | **TP** | **FP** |
| **Scanner does not detect case** | **FN** | **TN** |

Notes:

- **`UNRESOLVED`**, **`RETIRED`**, **`NOT_APPLICABLE`**, and **`INVALID`/`NOT_TESTED`** cases do not enter the four cells.
- Raw alerts outside the corpus go to separate triage; never default them to FP.
- One case with three alerts sharing the same root cause usually counts as **one TP** at case level.
- An empty report from a scanner crash never turns all negative cases into TNs.

### 6.2. Hand-Calculable Example

Given a validated benchmark of **100 cases**:

- 20 confirmed positives.
- 80 confirmed negatives.
- Scanner validly detects 14 positives.
- Misses 6 positives.
- Falsely alerts on 10 negatives.
- Stays silent on 70 negatives.

| Count | Value | Sanity Check |
| --- | ---: | --- |
| TP | 14 | Correctly detected positive cases |
| FN | 6 | Missed positive cases |
| FP | 10 | Alerted on negative cases |
| TN | 70 | Silent on negative cases |
| Total positives | 20 | TP + FN |
| Total negatives | 80 | FP + TN |
| Total cases | 100 | TP + FP + FN + TN |
| Predicted positives | 24 | TP + FP |

With **24 predictions/alerts matched one-to-one onto cases**, the scanner does not score 100% precision just because the report had 24 findings; 10 were refuted by the oracle. Meanwhile, 6 real vulnerabilities **emitted zero alerts**.

### 6.3. Precision: Among Reported Cases, How Many Are Real?

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

In our example:

\[
\mathrm{Precision}=\frac{14}{14+10}=\frac{14}{24}\approx58.33\%.
\]

Interpretation: among **case-level predictions in the labeled corpus**, roughly 58.33% are true positives. **Never** translate this into “58% of production alerts are real” when the corpus positive/negative mix differs from live traffic or many alerts remain unadjudicated.

### 6.4. Recall / Sensitivity: Among Real Cases, How Many Were Caught?

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

Example:

\[
\mathrm{Recall}=\frac{14}{14+6}=70\%.
\]

Interpretation: the detector caught 14/20 verified positive cases under valid test conditions. Recall cannot be inferred from alert counts because FNs **leave no alert to count**.

### 6.5. Specificity and False-Positive Rate

\[
\mathrm{Specificity}=\frac{TN}{TN+FP},\qquad
\mathrm{FPR}=\frac{FP}{FP+TN}=1-\mathrm{Specificity}.
\]

In our example:

\[
\mathrm{Specificity}=\frac{70}{80}=87.5\%,\qquad
\mathrm{FPR}=\frac{10}{80}=12.5\%.
\]

A 12.5% FPR on corpus negatives can generate heavy noise across a codebase with thousands of safe patterns. Operational impact also depends on **how often those patterns occur** and deduplication/triage workflows.

### 6.6. F1-Score Balances Precision and Recall

\[
F_1=\frac{2\,PR}{P+R}=\frac{2TP}{2TP+FP+FN}.
\]

Example:

\[
F_1=\frac{28}{28+10+6}=\frac{28}{44}\approx63.64\%.
\]

F1 is handy when needing one summary between precision and recall, yet **never replaces analyzing severe FNs, class imbalance, or quality gates**. Two detectors with identical F1 can exhibit completely different FP/FN distributions.

### 6.7. Accuracy Easily Hides Rare-Positive Problems

\[
\mathrm{Accuracy}=\frac{TP+TN}{TP+FP+FN+TN}.
\]

Example:

\[
\mathrm{Accuracy}=\frac{14+70}{100}=84\%.
\]

If a corpus has 990 negatives and 10 positives, a detector that **always says “no vulnerabilities”** scores 99% accuracy yet **0% recall**. Therefore accuracy is almost never adequate as a standalone KPI for rare-weakness detection.

### 6.8. What If a Denominator Is Zero?

- Zero positive predictions: `TP+FP=0`, precision is **undefined** under the standard formula.
- Corpus lacks positive cases: `TP+FN=0`, recall is **undefined**.
- Corpus lacks negative cases: `TN+FP=0`, FPR/specificity is **undefined**.

In reports, record **N/A (zero denominator)** and the reason; if an implementation picks a convention like `precision=0` on zero predictions, document it explicitly to prevent bad comparisons. Never treat N/A as 100% good.

### 6.9. Advanced Formula: F-Beta for Different Risk Needs

\[
F_\beta=(1+\beta^2)\frac{PR}{\beta^2P+R}.
\]

With `β>1`, recall receives higher weight than precision; with `β<1`, precision weighs more. Pick `β` **before running the experiment** based on risk appetite and miss-vs-triage costs; never tweak `β` after seeing scores to let a preferred tool win.

In security, an FN on an authentication boundary can matter far more than multiple minor FPs. Still, F-beta remains an average, so maintain **dedicated hard gates** for critical cases.

## 7. Example Comparing Scanner A, B, and C

### 7.1. Same 100 Cases, Same Labels, Same Conditions

Holding 20 positives and 80 negatives fixed, all runs **VALID**:

| Metric | Scanner A | Scanner B | Scanner C |
| --- | ---: | ---: | ---: |
| TP | 14 | 17 | 3 |
| FN | 6 | 3 | 17 |
| FP | 10 | 5 | 0 |
| TN | 70 | 75 | 80 |
| Raw case-level positive predictions | 24 | 22 | 3 |
| Precision | 58.33% | 77.27% | 100% |
| Recall | 70.00% | 85.00% | 15.00% |
| FPR | 12.50% | 6.25% | 0.00% |
| F1 | 63.64% | 80.95% | 26.09% |

Scanner B emits **fewer predictions than A** yet catches more real bugs with fewer false alarms. Scanner C emits the **fewest**, achieving perfect precision on three predictions while missing 17/20 positives. **You cannot award C the prize for “low noise” if the goal is catching critical weaknesses.**

### 7.2. Conditional Comparison

To claim B outperforms A, require:

- exact same corpus version, same 100 cases and labels;
- same evaluation unit and rule-to-case matching policy;
- matching source/build/fixtures and recorded tool versions;
- zero undisclosed `INVALID`/`NOT_TESTED` cases;
- identical handling of duplicates, suppressions, and out-of-scope alerts;
- differences reconciled **case by case** to see which FPs/FNs shifted.

If B skipped 10 cases while the table still filled TNs for them, every number is worthless. **Coverage validity is an input prerequisite of the metric**, not a decorative footnote.

### 7.3. Paired Comparison Gives More Insight Than One Ratio

On the same corpus, tabulate:

```text
A right, B right: both detect/refute the same case properly
A wrong, B right: B fixes one of A's errors
A right, B wrong: B regresses on a case A got right
A wrong, B wrong: error persists in both
```

Count these pairs by **case ID**, especially among high-impact positives. A higher overall metric that drops detection of a critical auth flaw can still be a policy-blocking regression.

### 7.4. Alert Counts Can Shift Solely Due to Deduplication

If A emits 24 positive predictions backed by 60 raw records because one root cause spans multiple taint paths, whereas B emits 22 predictions and 22 records, **raw alert volume** differs sharply from **case-level detection**. Dashboards must display:

- raw alerts;
- unique finding groups / root causes;
- matched corpus cases;
- unknown / out-of-corpus alerts;
- reviewer decisions.

Otherwise, a formatting or deduplication change can be mistaken for a detector capability change.

## 8. Statistics and Inference Limits from a Corpus

### 8.1. Small Corpora Have High Uncertainty

A detector catching 9/10 positives shows 90% observed recall, yet missing just one more case drops recall to 80%. With 900/1,000 positives, one case moves the needle far less. Always publish **`n` (sample size)** alongside percentages.

To judge statistical significance of improvements, apply **appropriate confidence intervals** (e.g., Wilson intervals for proportions or case-level bootstrap for paired differences) and check sampling assumptions. Never declare a “2% jump significant” from bare percentages without knowing sample sizes and correlation.

### 8.2. Class Imbalance and Prevalence Shift

An intentionally balanced 50-positive/50-negative corpus aids rule debugging, yet production may contain very few real weaknesses across tens of thousands of callsites. When prevalence shifts, **production precision can shift dramatically** even at identical sensitivity/specificity.

Under a simple binary model:

\[
P(\mathrm{vuln}\mid\mathrm{alert})
=\frac{\mathrm{TPR}\,\pi}
{\mathrm{TPR}\,\pi+\mathrm{FPR}(1-\pi)},
\]

where `π` is the true prevalence of weaknesses in the target population. The formula assumes corpus TPR/FPR reflect that population; in reality **dataset shift** exists, so interpret carefully.

Never advertise precision from a curated corpus as “the probability any production alert is real” without studying representativeness and prevalence.

### 8.3. Stratification: Do Not Let Large Groups Hide Small Ones

Suppose a SQL injection rule achieves very high recall in Java yet misses nearly everything in a niche Python framework. Pooling the whole corpus into micro recall hides that weak slice.

Report:

- **Micro metrics:** sum TP/FP/FN/TN across compatible slices, then compute rates.
- **Macro metrics:** compute rates per slice and average across slices, stating how zero-denominator slices are handled.
- **Per-group metrics:** by weakness, language, framework, role, source/sink path, severity, and dataset slice.

Macro metrics spotlight small groups yet swing widely on small counts. Display both **counts and confidence/uncertainty**.

### 8.4. Risk Weighting Helps, Without Replacing Raw Counts

Teams may assign higher weights to missed authz, secret exposure, or sensitive-data injection cases. However:

1. Define weights from a risk model **prior to measurement**.
2. Use explainable criteria (impact, likelihood, asset).
3. Preserve **raw TP/FP/FN/TN and unweighted metrics**.
4. Present weighted metrics as a complementary lens without hiding misses.
5. Enforce hard gates on critical cases if policy demands.

Weights are not “objective truth” and must never be tuned to make a rulepack look better in reports.

### 8.5. Review-Queue Precision Suffers from Selection Bias

Triaging only the 20 easiest alerts out of 500 yields 18 TP/20, unrepresentative of the full queue. You must:

- document the sampling method;
- prefer **random or stratified sampling** for population estimates;
- keep `UNKNOWN` status on unreviewed alerts;
- if reviewing only high severity, name the metric **precision@reviewed-high-severity**, never overall precision;
- never default unresolved items to false positive or true positive.

Measuring FN requires **independent positive cases**; you cannot find FNs solely by reading scanner alerts.

## 9. Matching Alerts to Cases and Deduplicating Properly

### 9.1. Publish an Explicit Matching Policy

SAST line numbers shift during refactors; CodeQL emits multiple taint paths; ZAP emits multiple alerts across URL/query variants. Matching solely by **file + line** or **literal URL** misclassifies TP/FP/FN.

A root-cause matching policy can evaluate:

1. Repository/source commit or environment/deployment digest.
2. Rule/check family and **hypothesis**, not just message text.
3. Source/sink/callsite or HTTP method / normalized route / input field.
4. Role/tenant/fixture/workflow state when the security invariant is context-dependent.
5. Same root cause vs independent root causes?
6. Is evidence sufficient to attribute the alert to the right case?

Never let an automated matcher resolve ambiguous cases without flagging **`AMBIGUOUS_MATCH`/`REVIEW_REQUIRED`**.

### 9.2. One-to-Many and Many-to-One

| Relationship | Example | Case-Level Handling |
| --- | --- | --- |
| 1 case → many alerts | One SQL concat flagged by multiple rules/paths | One positive case detected; track duplicate count |
| Many cases → 1 alert | One message aggregates multiple sinks | Assign only clearly evidenced cases; note limits |
| 1 alert → outside corpus | New rule flags file outside benchmark | `UNMATCHED`/`OUT_OF_CORPUS`, triage separately |
| Positive case → 0 alerts | Real injection sample missed by detector | FN **if scan valid and case reachable** |
| Negative case → 1 alert | Safe JDBC bind call flagged | FP per ground-truth hypothesis |
| Invalid run | Missing module/fixture/auth | `NOT_EVALUATED`, omit from confusion matrix |

An alert list can be huge, yet detected positive cases can never exceed **valid positive cases** in the benchmark. Counting raw alerts as TPs inflates recall.

### 9.3. Path Changes Do Not Alter Case Essence

A stable case ID should reference **semantics and source revision**; file/line positions are locating evidence, not the sole identifier. When code refactors:

- reconcile root cause/logic against the old case;
- confirm the hypothesis still holds;
- publish a versioned source mapping update;
- if semantics changed, **retire the old case / open a new one** rather than forcing a match.

Never loosen “fuzzy matching” so wide that an unrelated alert in the same file counts as a TP.

### 9.4. Rule Attribution Differs from Finding-Level Quality

One SQL injection can be caught by Semgrep rule A and CodeQL query B. When reporting **per tool**, each gets credit for detecting the case independently. When evaluating the **combined pipeline**, the shared root cause counts as **one detection**, never two vulnerabilities.

Also measure:

- Per-tool detection independently.
- Union detection (caught by at least one tool).
- Unique catches by Tool A only vs Tool B only.
- Duplicate overhead when one root cause emits multiple alerts.
- Triage cost of duplicate alerts.

Union recall is generally at least as high as any single tool's recall **on the same valid cases**, yet union precision and triage cost can shift; measure rather than assuming.

### 9.5. Manual Reconciliation Workflow for One Case

```text
Golden case SQL-JAVA-014:
  ground truth: POSITIVE
  source commit: C1
  expected sink: JDBC executeQuery

Semgrep candidate:
  file A:line 62, rule SQL-CONCAT
  code-flow evidence matches source→sink
  adjudicated match: YES → TP

CodeQL candidates:
  path 1 and path 2 reach same SQL concat
  adjudicated match: YES → one TP case, two raw alerts

ZAP:
  endpoint not reachable due auth setup failure
  verdict: NOT_EVALUATED, not FN
```

Recording it this way avoids both double counting and drawing false conclusions from a tool layer whose preconditions failed.

## 10. Evaluating Semgrep Against a Source Sample Suite

### 10.1. Corpus Structure for a Rule Family

Suppose you are evaluating a Java/Spring SQL injection rule. The suite can include:

| Case | Ground Truth | Characteristics |
| --- | --- | --- |
| SQL-01 | POSITIVE | Direct concatenation of request parameter into statement text |
| SQL-02 | POSITIVE | Input concatenated through helper method |
| SQL-03 | POSITIVE | Wrapper holding dynamic SQL text |
| SQL-04 | NEGATIVE | Constant SQL template with JDBC bound values |
| SQL-05 | NEGATIVE | Identifier drawn from a closed allowlist |
| SQL-06 | NEGATIVE | Data used solely as bind value post-transform |
| SQL-07 | UNRESOLVED | Framework wrapper lacking full source/dependency context |

Only SQL-01 through SQL-06 enter the confusion matrix when the scan actually processes all files/rules; SQL-07 awaits review. This small set tests **rule logic regression**, insufficient for production performance claims.

### 10.2. Illustrative Positive and Negative Source Fixtures

In a fixture repository **strictly for learning**:

```java
// Positive fixture: untrusted value becomes part of SQL text.
String unsafeSql = "SELECT id FROM catalog WHERE name = '"
        + requestName + "'";
statement.executeQuery(unsafeSql);

// Negative fixture: fixed SQL text, input bound via JDBC.
String safeSql = "SELECT id FROM catalog WHERE name = ?";
preparedStatement = connection.prepareStatement(safeSql);
preparedStatement.setString(1, requestName);
preparedStatement.executeQuery();
```

Oracle: in the positive fixture, input enters SQL syntax; in the negative fixture, input passes as a bind value at `?`. A rule firing on both achieves recall on the positive yet incurs an FP on the negative. Verify exact **API semantics** and never run the unsafe code outside the lab.

### 10.3. Running on Fixed Source and Ruleset

Illustrative CLI invocation (paths must exist locally):

```bash
semgrep scan \
  --config ./benchmark/semgrep-rules \
  --json \
  --output semgrep-run.json \
  ./benchmark/java
```

Options, engines, and behavior vary by version. The essential step is not merely getting a JSON file, but persisting:

- Semgrep engine/version and rulepack digest.
- Source commit/corpus version and analyzed file list.
- Parser errors, skipped files, and exclude configs.
- Raw output and process exit status.
- Suppressed findings and exception metadata if used.
- `alert → golden case` mappings with rationales.

If rules fail to load or an entire directory is skipped, record **`SCAN_INVALID`** rather than generating TNs across all negatives.

### 10.4. How Suppressions Distort Measurements

An inline `nosemgrep` can hide a finding during normal scans. When evaluating **rule detector quality**, use a controlled test lane observing **raw detections pre-suppression and post-suppression**, per tool/version capabilities. Looking only post-suppression can trick you into thinking a rule lost FPs or gained FNs when it was actually alert filtering.

Separate two KPIs:

- **Detector performance:** which patterns does the rule recognize in the corpus?
- **Production workflow performance:** after exceptions/triage, how many alerts are actionable and what risk remains?

Never bypass suppression governance or run raw unfiltered blocks into production. Lab corpora can strip inline exceptions to isolate pure rule behavior.

### 10.5. Regression Checks When Editing a Rule

Every rule change should pass:

1. At least one positive sample previously missed.
2. One or more hard negatives previously falsely flagged.
3. Existing regression corpus.
4. Identical source/engine/rulepack versions across runs (except the rule under test).
5. Before/after case-level TP/FP/FN/TN comparison table.
6. List of new regressions and reviewer decisions.

A rule that “fixed false positives” by turning 3 high-impact positives into FNs must never auto-PASS just because alert volume dropped.

## 11. Evaluating CodeQL and Taint/Dataflow Findings

### 11.1. CodeQL Requires Checking Extraction Before Measuring Recall

CodeQL analyzes dataflow across functions and dependencies per query/model support. For compiled languages such as Java, **database extraction/build integration** governs which source roots and modules enter analysis. An empty SARIF report does not indicate zero findings if the database extracted only 40% of benchmark modules.

Preflight must capture:

- Matching CodeQL CLI/query pack version/digest.
- Database source revision and language.
- Extraction logs, build commands/modes, missing modules.
- Query execution success and report integrity.
- Expected source roots vs actual analyzed files.
- Time/memory limits and query errors/partial results.

If extraction is incomplete, mark **`EXTRACTION_INCOMPLETE`** and exclude skipped cases from detector TN/FN counts.

### 11.2. From Taint Paths to Case-Level Matches

A CodeQL query can emit 5 paths from an input to one SQL sink. When evaluating at **root-cause level**:

```text
Case SQL-02:
  input source: search keyword
  sink: JDBC statement.executeQuery
  root cause: SQL text concatenation
  CodeQL paths: 5
  Valid matched positives: 1 case
  Duplicate/path observations: 5
```

If the goal is **path recall**, define units as verified paths, publish the distinction, and never mix path-level scores with root-cause-level F1.

### 11.3. Query Changes and Modeling Improvements

Adding a model for a Spring wrapper can:

- increase TPs across multi-hop taint paths;
- introduce new FPs if the wrapper is modeled too broadly;
- raise path counts for the same root cause;
- increase runtime/memory;
- shift query IDs, messages, or confidence.

Run against the same validated corpus, inspect per-case deltas and performance costs. Never cite “+30 findings” as proof the new query improved.

### 11.4. False Positives Around Barriers

Suppose a CodeQL query traces a path from a request string to a JDBC call. Reviewers must distinguish:

```text
Source → SQL statement string concatenation → execution: likely positive
Source → SQL bind value (constant statement template): negative for SQLI hypothesis
Source → validated identifier allowlist → SQL identifier: needs allowlist semantics
Source → wrapper/ORM abstraction: inspect actual implementation/version
```

Never assign a negative label solely because a **helper's name sounds like “sanitize”**; confirm it protects the exact sink context.

### 11.5. When to Combine Semgrep and CodeQL?

A concise Semgrep rule catches syntactic patterns rapidly at low cost, while CodeQL traces deeper multi-hop dataflows where queries/models support them. Compare using:

- TP overlap and unique TPs;
- unique FPs and duplicates;
- FNs by family, not just totals;
- runtime / resource usage;
- false-positive triage cost;
- code contexts one tool fails to model.

Never declare one tool “stronger” than another from a single number on a tiny corpus. **Choose by weakness, stack, model, feedback latency, and miss risk.**

## 12. Evaluating ZAP on a Conditional DAST Sample Suite

### 12.1. Runtime Benchmarks Must Verify the Environment

An HTTP DAST suite is not just a list of URLs. Each case needs:

```text
Case ID
Target environment + immutable build/image digest
Scheme/host/port + HTTP method + normalized route + API version
Input field/body schema and expected valid baseline
Test principal/role/tenant and session state
Synthetic fixture ID + workflow state
Security hypothesis and safe oracle
Approved scan type, allowed methods and stop conditions
Expected detector observation/matching policy
```

For example, two requests to the same `GET /api/orders/{id}` as Alice and Bob are **two distinct test conditions**. If ZAP fails to log in, protected cases **cannot be validly evaluated**.

### 12.2. DAST Preflight to Safeguard the Denominator

Before each run or case group:

1. Verify target image digest, rollout/gateway, and environment ID.
2. Health/readiness and downstream dependencies PASS.
3. Fixtures seeded and readable via the app.
4. Auth canary returns expected subject, role, tenant, and response schema.
5. Valid baseline request to the route traverses the right business path.
6. Scope permits the specific host/method/action.
7. ZAP scanner/profile/rules/add-ons/report destination valid.
8. Rate/concurrency/time budgets, postflight/cleanup, and testing authorization present.

A 302→200 HTML login response is not a positive baseline. A 404 due to an unseeded fixture is not a TN for injection or authorization.

### 12.3. Reachability Is a Separate Measurement Variable

```mermaid
flowchart TD
    A["Defined DAST test case"] --> B{"Valid target, auth, and fixture?"}
    B -->|"No"| C["INVALID_PRECONDITION"]
    B -->|"Yes"| D{"Request reached intended code path/sink?"}
    D -->|"No/unclear"| E["REACHABILITY_INCOMPLETE"]
    D -->|"Yes"| F{"Oracle / scanner check ran validly?"}
    F -->|"No"| G["ANALYSIS_INCOMPLETE"]
    F -->|"Yes"| H{"Ground-truth positive or negative?"}
    H -->|"Positive"| I["TP if detected; FN if missed"]
    H -->|"Negative"| J["FP if detected; TN if silent"]
```

Request volume does not prove reachability: WAFs, rate limits, CSRF checks, workflow states, schema validation, and auth can reject requests **before the sink**. Authorized app traces, test canaries, or safe instrumentation can confirm reachability rather than trusting status codes alone.

### 12.4. Passive vs Active Checks Must Stay Separate

ZAP **passive scanning** inspects already-observed HTTP messages; it does not send attack payloads to every endpoint. ZAP **active scanning** generates requests to probe hypotheses, risking load or state changes. Therefore:

- Passive benchmarks measure checks on specific input traffic.
- Active benchmarks require explicit scope/approval, fixtures, stop policies, and fixed active profiles.
- Never active-test an injection case when authorization covers passive only.
- If active checks did not run, mark **`NOT_TESTED`**, not FN for the active detector.
- If an active scan returns 0 alerts while the auth canary failed, mark **`INVALID`**.

Never treat an endpoint appearing in the Sites tree as evidence that every parameter and injection sink was probed.

### 12.5. Positive/Negative Controls for Authorization

Assume fixture `ORDER-A` belongs to Alice/A and `ORDER-B` belongs to Bob/B:

| Test | Expected Business/Security Oracle | Meaning |
| --- | --- | --- |
| Alice reads `ORDER-A` | 200 JSON matching owner/tenant | Positive setup control |
| Bob reads `ORDER-B` | 200 JSON matching owner/tenant | Bob auth/setup control |
| Bob reads `ORDER-A` | Zero tenant-A data leaked | Negative authorization control |
| Bob with expired session reads `ORDER-A` | 401/redirect per contract | Auth-state test; **does not replace** BOLA control |
| Alice reads `ORDER-UNKNOWN` | 404 per contract | Missing-fixture control; does not replace BOLA control |

If an endpoint intentionally returns 404 to conceal existence, 404 can be the right denial for Bob—provided **you proved `ORDER-A` exists and Alice can read it** first.

### 12.6. Report Validity Alongside Detector Metrics

A DAST run has 50 planned cases, yet only 30 satisfy preconditions (10 positives, 20 negatives). Compute TP/FP/FN/TN **on the 30 valid cases** once checks complete, while reporting:

```text
Planned cases: 50
Valid and evaluated: 30
Invalid/missing preconditions: 20
Valid-case coverage: 60%
Detector metrics: computed only on 30 valid cases
Unmeasured risk: 20 cases (list reason codes)
```

Displaying only “precision=90%, recall=90%” while hiding 20 missing cases encourages cutting coverage to polish scores. **Never let coverage gaps inflate detector scores.**

## 13. Designing a Before–After Comparison Experiment

### 13.1. Lock the Research Question Before Running

A rule-improvement proposal might state:

> “Does updating CodeQL's JDBC wrapper model improve recall on inter-procedural SQL string concatenation without significantly increasing FPs on hard negatives?”

This pins **weakness, stack, case unit, comparison conditions, and trade-off**. It beats “how do we lower alerts this week?” because it targets detection quality.

### 13.2. Register the Evaluation Plan Upfront

Before viewing new results, record:

```yaml
experiment_id: "EVAL-JDBC-WRAPPER-01"
question: "Does wrapper modeling improve SQLI case recall?"
evaluation_unit: "root-cause-callsite"
corpus_version: "golden-java-sqli-v4"
golden_labels_ref: "<restricted-validated-label-store>"
tool_a: "old-querypack-or-rule-version"
tool_b: "candidate-querypack-or-rule-version"
source_revision: "<pinned-corpus-revision>"
primary_metrics: ["recall", "precision"]
secondary_metrics: ["fpr", "runtime", "duplicate_alerts", "triage_time"]
required_slices: ["direct-call", "wrapper", "multi-hop", "hard-negative"]
critical_regression_policy: "No new FN on designated critical cases"
matching_policy_ref: "match-policy-v2"
invalid_run_policy: "Report INCOMPLETE, do not impute TN"
approver: "<authorized-reviewer>"
```

This is an **illustrative schema**. Bracketed values must point to real references in practice. Pre-registering prevents picking metrics or denominators after seeing which tool won.

### 13.3. Controlled Execution Workflow

1. Freeze the corpus snapshot and label decisions.
2. Freeze source commit, test environment, or build digest.
3. Pin engine/tool version and old/new rulepacks; vary only the subject under study when possible.
4. Run the validation corpus for both A and B with full logs.
5. Verify **run validity**, source coverage, and missing cases.
6. Apply identical case-matching policies and duplicate handling.
7. Compute per-case TP/FP/FN/TN, metrics, and slice breakdowns.
8. List **case regressions** where B erred on what A got right.
9. Measure runtime/resource/triage workloads.
10. Have reviewers evaluate new FPs/FNs before changing quality gates.
11. Store raw reports and the experiment manifest.
12. Roll out gradually while monitoring drift on live repos.

Changing source code, corpus, ruleset, and build simultaneously prevents attributing deltas to one cause. When concurrent changes are unavoidable, state **confounding variables** and avoid overclaiming causality.

### 13.4. Per-Case Diffs Matter More Than Totals

Illustrative diff table:

| Case | Ground Truth | Rule A | Rule B | Action |
| --- | --- | --- | --- | --- |
| SQL-01 | Positive | TP | TP | Retain |
| SQL-02 | Positive | FN | TP | Verified improvement |
| SQL-03 | Positive, critical | TP | FN | **BLOCK regression** |
| SQL-04 | Negative | FP | TN | FP improvement |
| SQL-05 | Negative | TN | FP | Investigate rule change |
| SQL-06 | Negative | TN | TN | Unchanged |

Rule B may score a higher overall F1 yet still be rejected if SQL-03 is a designated critical canary. Averages never override an approved **no-regression constraint**.

### 13.5. Did the Baseline Shift Because of the Tool or Inputs?

If a rule emits more alerts on the same day, ask:

- Did source/corpus add modules or generated code?
- Did the engine parser update and start reading additional files?
- Did rulepacks/query packs change?
- Were ignores/suppressions added or removed?
- Did CodeQL build/extraction differ?
- Did DAST roles/tenants, fixtures, and auth change?
- Did target deployment match the image digest?
- Did response bodies/WAF/rate limits shift?

A *coverage* change can lift measured recall without the detector's algorithm improving. Attribute gains to the **right failure/improvement layer** to pick the right action.

## 14. Integrating Validated Benchmarks into CI/CD

### 14.1. Two Lanes for Two Purposes

- **Fast regression lane:** runs a small, stable corpus after rule/query/config edits or on PRs to catch regressions quickly at low cost.
- **Broader evaluation lane:** runs diverse corpora, hard negatives, authenticated DAST labs, and performance checks on schedule or post-release to monitor representativeness and drift.

You do not need to run the entire active DAST corpus on every PR if cost/risk is high. Still, **required high-impact regression cases** and gate validity must follow release policy—never skip them automatically because a job ran slow.

### 14.2. Dependency Graph

```mermaid
flowchart TD
    A["Freeze corpus/labels + source revision"] --> B["Validate schemas + labels + duplicates"]
    B --> C["Run Semgrep + record coverage"]
    B --> D["Build/extract CodeQL + validate modules"]
    B --> E["Deploy isolated DAST fixture"]
    E --> F["Health + build + auth + fixture preflight"]
    F --> G{"DAST valid?"}
    G -->|"No"| H["INCOMPLETE; no active test"]
    G -->|"Yes"| I["Run approved ZAP test suite"]
    C --> J["Match predictions to golden cases"]
    D --> J
    I --> J
    H --> K["Aggregate diagnostics + cleanup"]
    J --> K
    K --> L["Compute metrics + per-case regressions"]
    L --> M["Trusted quality gate"]
    M --> N["PASS/WARN/BLOCK/INCOMPLETE"]
```

Adapt the graph per workflow. **Preserve source/build/ruleset/label identities and DAST preconditions**; never evaluate metrics against a raw report from a different commit just by grabbing “latest file”.

### 14.3. Output Contract per Step

| Job | Required Output | Errors That Must Be Distinguished |
| --- | --- | --- |
| Corpus validation | Case IDs, labels, evidence refs, schema version | `DUPLICATE_ID`, `UNRESOLVED_LABEL` |
| Semgrep | Raw JSON, run status, parsed files/rules | `PARSE_ERROR`, `EXCLUDED_TARGET` |
| CodeQL | Database/extraction status, SARIF, query summary | `EXTRACTION_INCOMPLETE` |
| ZAP preflight | Digest/health/auth/fixture/scope | `WRONG_BUILD`, `AUTH_FAILURE` |
| ZAP checks | Raw reports, matched routes, coverage, stop reason | `TIMEOUT`, `PARTIAL`, `OUT_OF_SCOPE` |
| Matcher | `alert→case` mapping, unmatched/ambiguous alerts | `MATCHER_ERROR` |
| Metrics | TP/FP/FN/TN, denominators, per-slice scores | `INVALID_DENOMINATOR` |
| Policy gate | Decision, reasons, approvals, provenance | `MISSING_EVIDENCE`, `UNTRUSTED_OUTPUT` |

A script failing to parse raw scanner output must never emit an empty alert list. It must produce **`EVIDENCE_INCOMPLETE`**, preserving prior findings for triage.

### 14.4. Policy Gate Pseudocode

```text
if source_identity_mismatch or corpus_version_mismatch:
    decision = INCOMPLETE

else if required_scanner_invalid or required_cases_not_evaluated:
    decision = INCOMPLETE

else if scope_violation_detected:
    decision = BLOCK

else if new_false_negative_on_critical_case:
    decision = BLOCK

else if precision_or_recall_below_approved_threshold:
    decision = BLOCK_OR_REVIEW

else if significant_noise_or_runtime_regression:
    decision = WARN_OR_REVIEW

else:
    decision = PASS_WITH_MEASURED_SCOPE

publish all reason codes, counts, and evidence references
```

This is **internal pseudocode**. In real implementations, scope violations must not be hidden by an earlier `INCOMPLETE` branch; collect **all violations** under defined precedence so `PASS` never overrides `BLOCK`. Owners must lock thresholds **prior** to experiments, never after seeing scores.

### 14.5. Illustrative Quality Gates

| Condition | Possible Action | Rationale |
| --- | --- | --- |
| Missing corpus schema/labels | `INCOMPLETE` | No valid ground truth |
| Semgrep/CodeQL missed required module | `INCOMPLETE` | Cannot count TN |
| DAST auth/fixture failed | `INCOMPLETE` | Did not reach target |
| New FN on verified critical case | `BLOCK` | High-risk detection regression |
| FPs jump in hard-negative suite | `REVIEW`/`WARN` or `BLOCK` per policy | Higher noise needing triage |
| F1 improved yet coverage fell | `INCOMPLETE`/`BLOCK` | Never reward dropping samples |
| Rule slows CI several-fold | `PERFORMANCE_REVIEW` | Operational utility degraded |
| Approved risk exception | Separate decision with expiry | Never mark bug as FP |

Exact numeric thresholds depend on risk models and operational budgets; the table shows **decision patterns**. Never apply one threshold across all weaknesses and severities.

### 14.6. Run Validity Gates the Metrics

A sound report has two layers:

```text
VALIDITY:
  corpus validated: yes
  scanner executed: yes
  source/build identity: matched
  required cases evaluated: 100/100

QUALITY (on 100 eligible cases):
  TP=17, FP=5, FN=3, TN=75
  Precision=77.27%, Recall=85.00%, F1=80.95%

POLICY:
  critical regressions: 0
  decision: PASS in this benchmark scope
```

If required cases evaluated drop to 90/100, **VALIDITY fails**; diagnostic scores on the 90 cases may be computed internally, yet never published as whole-corpus results.

### 14.7. Rule Edits Must Pass the Corpus Before Rollout

When modifying Semgrep/CodeQL:

1. Code/rule lint/parse.
2. Direct unit fixtures.
3. Full validated corpus and holdout per policy.
4. Per-case diff + review of any new regressions/FNs.
5. Shadow rollout where supported and authorized.
6. Owner policy gate.
7. Post-rollout noise/coverage monitoring and rollback readiness.

Changing rules just to cut alerts without a regression corpus can inadvertently **blind the scanner**. Stable detection quality needs testing just like application unit tests.

## 15. Measuring Operational Effectiveness Alongside Detector Quality

### 15.1. High Precision Alone Does Not Guarantee Effective Workflows

A scanner with high corpus precision and recall that runs too slowly, spawns duplicates, or lacks readable evidence makes developers struggle to act. Conversely, a blazingly fast rule missing severe bugs cannot serve as a release gate.

Track at least three KPI groups:

1. **Detection:** recall, precision, FPR, F1, and critical-case regressions.
2. **Operational:** latency/resources, triage effort, duplicate overhead, flakiness rate.
3. **Risk response:** confirmed findings fixed/verified, time-to-remediation, outstanding accepted risks.

**Never merge these groups into one score** that overrides hard gate constraints.

### 15.2. Time to Actionable Finding

Example:

```text
Scan start: 09:00
Scanner finishes: 09:08
Raw report ingestion: 09:10
Reviewer recognizes true positive: 09:35
Developer receives actionable finding: 09:40
```

**Time to actionable finding = 40 minutes** from scan start in this example, not the 8-minute scan runtime. When rules omit source/sink traces or flood FPs, human processing dominates total latency.

Define timestamps and subjects **before building dashboards**: median, p95, by severity, repo, and workflow. Never count untriaged cases as actionable findings.

### 15.3. Triage Workload and Duplicate Overhead

Useful report fields:

| Metric | Suggested Definition | Pitfall |
| --- | --- | --- |
| Raw alert count | Total alerts from run | Measures volume, not accuracy |
| Unique root-cause groups | Deduplicated finding groups | Bad matching over-merges |
| Reviewed alerts | Alerts evaluated by authorized reviewers | Review selection bias |
| Median review time | Minutes per triaged case | Omits unclosed hard cases |
| Duplicate overhead | Raw alerts / unique root-cause groups, valid denominator | Not a false-positive rate |
| Actionable TP per engineer-hour | Verified TPs / triage effort | Sensitive to case mix |
| Unresolved backlog age | Age of unadjudicated cases | Not identical to risk exposure |
| Fix verification latency | Patch to verified fix on right build | Do not confuse with ticket close time |

If a tool drops from 100 raw alerts to 30 via deduplication while **TP/FN stay unchanged**, that is a real operational win—not a recall improvement. Name improvements accurately.

### 15.4. Scan Speed and Cost

Record:

- wall-clock runtime, queue wait, and CPU/memory;
- cost per CI run or corpus case;
- CodeQL build/extraction duration;
- Semgrep parse/ruleset latency;
- ZAP auth/fixture preflight and network/request volume;
- p95/p99 scan duration and timeout rate;
- reproducibility on identical commits/corpora.

A scanner boosting recall by 2 percentage points at 20× runtime requires weighing **added detection risk value against cost**, beyond one F1 delta. Still, do not drop critical checks merely because a small benchmark was resource-heavy.

### 15.5. Flaky Evaluations Destabilize Metrics

Suppose a DAST case passes sometimes and fails other times due to seeding races or session timeouts. Dropping failed runs from multi-run averages inflates recall.

Also track:

- fraction of runs **`VALID`**;
- fraction of cases passing preconditions;
- outcome consistency across repeated runs;
- auth/fixture/gateway flakiness;
- scanner crash/timeout rate.

**Never take mean F1 over green runs only** as pipeline reliability; retain scheduled-run denominators and invalidity reasons.

### 15.6. Prioritizing Findings by Risk Can Be Measured Separately

In live review queues, you can track:

- **`precision@k`:** among the top `k` prioritized findings, how many are TP?
- **critical-case recall:** among labeled critical positive cases, how many were found?
- **time-to-first confirmed high-impact finding** on a measured run.
- **exposure window:** how long confirmed risks remained unfixed or unaccepted under authority.

Ranking metrics require **pre-registering ordering/`k`**, duplicate rules, and sample disclosures. `Precision@10` does not replace overall precision/recall and must never hide 100 unreviewed alerts.

## 16. Designing an Auditable Quality Dashboard

### 16.1. Layout Should Start with Validity

A minimal dashboard:

```text
SECURITY TOOL QUALITY — evaluated corpus version v4

Run and provenance
  Source commit / artifact digest / scanner & ruleset versions
  Corpus snapshot, reviewer labels, matching policy
  Run status and valid-case coverage

Detection quality
  TP / FP / FN / TN (raw counts + denominator)
  Precision / recall / F1 / FPR
  Per weakness/framework/role/severity slices
  Critical new FNs and per-case regressions

Operations
  Raw alerts, unique groups, duplicates
  Median triage time and unresolved backlog
  Runtime, cost, crash/timeout rate

Decision
  PASS / WARN / BLOCK / INCOMPLETE
  Reasons, owner, approved exceptions, next review
```

Never put a giant “Alerts down 62%” tile without **recall, missing cases, and ruleset coverage**. When data is unverified, explicitly show **`N/A`, `UNKNOWN`, `INCOMPLETE`**.

### 16.2. Illustrative Comparison Scorecard

| Result | Old Rulepack | Candidate Rulepack | Notes |
| --- | ---: | ---: | --- |
| Corpus version | v4 | v4 | Identical snapshot |
| Valid cases | 100/100 | 100/100 | Mandatory |
| TP | 14 | 17 | +3 true detections |
| FN | 6 | 3 | Fewer misses |
| FP | 10 | 5 | Fewer false alarms |
| TN | 70 | 75 | Improved negatives |
| Precision | 58.33% | 77.27% | Up on corpus |
| Recall | 70.00% | 85.00% | Up on corpus |
| F1 | 63.64% | 80.95% | Up on corpus |
| Critical regression cases | 0 | 0 | Per hypothetical policy |
| Quality gate | BASELINE | PASS_CANDIDATE | Pending holdout/approval |

Do not cite this table as proof a real rulepack hits these numbers: it is **synthetic data for learning presentation and checking formulas**. Real dashboards attach raw refs and run manifests rather than copying numbers from lessons.

### 16.3. Writing Accurate Result Summaries

> “Across 100 verified cases of corpus v4, both runs were valid and used the same matching policy. The candidate lifted recall from 70% to 85%, cut FPs from 10 to 5, and introduced zero new FNs in the designated critical slice. Results prove improvement only **within this corpus scope**; holdout verification and production noise monitoring are still required prior to broad rollout.”

Never write:

> “The new scanner is 100% better because alerts dropped by 2.”

The second statement ignores ground truth, context, denominators, uncertainty, and risk.

### 16.4. Protecting Data and Scorecard Integrity

Golden corpora and raw reports may contain:

- unreleased source code, internal paths, business logic;
- request headers/cookies/SSO tokens;
- synthetic fixtures resembling real data;
- sensitive finding/weakness locations.

Keep **raw evidence restricted**, redact shared reports, and enforce role-based links. Ground-truth label edits require reviewer/approval and audit history; never let developers flip POSITIVE labels to NEGATIVE inside the same PR to turn quality gates green.

### 16.5. Questions a Dashboard Must Answer

Before trusting conclusions:

1. Do the runs share the same source/corpus/version/scope?
2. Were all mandatory cases analyzed/reached validly?
3. How many labels remain unresolved or lack sufficient evidence?
4. Are hard negatives and critical positive cases included?
5. Were alerts matched one-to-one or deduplicated fairly?
6. Across which weaknesses or frameworks did recall/FPR change?
7. Were any new FNs introduced on critical cases?
8. Was the improvement in detector logic, coverage, or workflow?
9. How did triage time and cost shift?
10. Who reviewed, approved, and owns re-measurement?

If these cannot be answered, the dashboard is merely an **operations monitor**, not quality evidence.

## 17. Corpus Governance and Preventing Label Drift

### 17.1. A Corpus Is a Versioned Engineering Artifact

A healthy corpus maintains ownership, changelogs, and continuous checks:

```text
corpus/
  manifest and schema version
  case records (positive, negative, unresolved)
  fixture/source refs and deployment snapshots
  oracle/test references
  reviewer decisions and audit history
  matching policy version
  deprecation/supersession references
```

This layout is a conceptual model, **not a requirement to create real directories in this STEP 4 exercise**. In production, references can live in private repositories or access-controlled evidence stores.

### 17.2. Triggers Requiring Re-Adjudication

| Change | Risk | Action |
| --- | --- | --- |
| Java/Spring wrapper or JDBC version changes | Sanitizer/binding semantics may shift | Review source→sink and integration oracle |
| CodeQL query/model changes | Paths/rules may shift | Rerun corpus, inspect case diffs |
| Semgrep engine/parser/rules change | Match semantics/coverage shift | Golden regression + parse coverage |
| ZAP add-on/auth workflow changes | Reachability/check types shift | Lab preflight + target coverage |
| API contract/role/tenant changes | BOLA oracle shifts | Update fixtures and versioned labels |
| Build/gateway/SSO changes | DAST hits wrong app/identity | Verify deployment/auth canaries |
| New incident/fix regression | Corpus lacked a real class | Add new case and hard negative |
| Case fails to reproduce | Ground truth may be stale | `REQUIRES_READJUDICATION`; stop scoring |

**Never auto-label a case negative** simply because it stops triggering after refactoring; it may have been fixed, dropped from scope, or broken in test setup. Verify first.

### 17.3. Reviewer Conflicts and Label Leakage

If a rule author holds rights to edit labels, matching policies, and quality gates simultaneously, they may inadvertently optimize for scores rather than real detection. Better governance:

- code owners supply fixtures/contracts;
- independent security reviewers verify hypotheses;
- corpus owners approve label updates;
- trusted CI evaluators compute metrics from approved labels;
- holdout access is tightly controlled;
- every label edit passes PR/review/audit and increments version.

Heavy process is unnecessary for trivial micro-fixtures, yet **critical and disputed cases** warrant risk-commensurate review.

### 17.4. Production Drift and Feedback Loops

Even strong corpora cannot cover every repo, framework version, or new route. Gather controlled feedback:

1. Triage production-like alerts using transparent, authorized sampling.
2. Record proven false positives with hard-negative fixtures.
3. Investigate missed real vulnerabilities and add positive regression fixtures.
4. Keep sanitized examples without real credentials.
5. Bump corpus versions, labels, and matching policies.
6. Run baseline alongside candidate to spot regressions.

Never use unresolved findings as ground truth, and never label pentest-discovered bugs missed by a tool as FNs if the tool **was neither designed nor authorized** to test that class. Define detector scope first.

### 17.5. Avoid Building a Corpus of Only “Clean/Easy” Samples

A suite of trivial examples like direct SQL string concatenation can score 100% recall while the scanner misses multi-hop wrappers, async flows, templating, and real business authorization. On every review cycle, ask:

- Are the languages/frameworks running in production well represented?
- Are hard negatives and false-negative regressions included?
- Are critical codepaths/roles covered, not only guest routes?
- Are challenging cases included with solid, verifiable labels?
- Are there excessive duplicates of one root cause?
- Is there sampling bias from only picking bugs scanners already find?
- Are new rule/query-pack/scanner versions covered?

Expand corpora driven by **threat models, incidents, and authorized production telemetry**, not just where adding samples is easy.

## 18. End-to-End Scenario: Upgrading a Rule and Verifying True Quality

### 18.1. Context

A hypothetical team manages a Java/Spring service using:

- **Semgrep**: scoped rules for SQL injection, path traversal, and hardcoded secrets.
- **CodeQL**: source dataflow queries on a properly built database.
- **ZAP**: runtime checks across an API subset on isolated staging with auth/fixtures.
- **Golden corpus v4**: 100 adjudicated cases (20 positives, 80 negatives) with matching policy.

Goal: improve rule/model detection on SQL wrappers without inflating hard-negative FPs. The same commit and corpus stay pinned across both source runs.

### 18.2. Baseline A vs Candidate B

| Status | A | B |
| --- | --- | --- |
| Corpus snapshot | v4 | v4 |
| Source revision | C-fixture | C-fixture |
| Extraction/file coverage | VALID | VALID |
| TP/FN | 14 / 6 | 17 / 3 |
| FP/TN | 10 / 70 | 5 / 75 |
| Critical case new FN | 0 | 0 |
| Precision | 58.33% | 77.27% |
| Recall | 70.00% | 85.00% |
| F1 | 63.64% | 80.95% |

The team can state **B outperformed A on corpus v4** under those assumptions. They must not claim “B protects 85% of the entire system” or “B improved because alerts dropped by 2,” as the corpus covers only defined cases.

### 18.3. DAST for a Critical Runtime Case

A CodeQL finding on object-level authorization in a Spring Controller needs runtime verification. The team prepares:

```text
Target build: image digest D-TEST
Environment: isolated staging, checked replica/gateway digest
User Alice: customer in tenant A
User Bob: customer in tenant B
Fixture ORDER-A belongs to Alice

P1: Alice GET ORDER-A → 200 JSON correct owner
P2: Bob auth canary → 200 JSON subject Bob, tenant B
N1: Bob GET ORDER-A → no tenant-A order data
```

If P1/P2 pass and N1 leaks data, the positive case is verified; if N1 is denied per contract, it confirms a negative outcome for that **specific authorization hypothesis**. If N1 hits login because Bob's token expired, mark **`NOT_EVALUATED`**, not TN. Report this separately from static analyzer outputs.

### 18.4. An Unexpected Error Distorting the Dashboard

During the candidate ZAP run, test login gets redirected to SSO and ends on 200 HTML. The tool emits zero alerts; the old pipeline auto-reports:

```text
ZAP errors = 0
ZAP alerts = 0
Overall risk = low
```

The updated dashboard must report:

```text
ZAP execution = COMPLETED
Target identity = MATCHED
Authentication validity = FAILED
Protected route coverage = INCOMPLETE
Confusion-matrix contribution = NONE
Release gate = INCOMPLETE pending auth/setup fix
```

A **low-alert run missing preconditions** must never be compared on F1/recall against valid runs. Once test identities are fixed, rerun and tie new results to the matching build/fixture/version.

### 18.5. Handling Two Findings Sharing a Root Cause

CodeQL flags three paths to the same JDBC sink, while Semgrep flags one pattern for the same root cause. On the combined platform:

```text
Raw alerts: 4
Distinct detector outputs: Semgrep 1, CodeQL 3
Unique logical root cause: 1
Golden cases detected by combined system: 1
```

When grading each tool individually, both get detected credit for the case; when counting vulnerabilities to fix, there is **one root cause** here. Separating layers avoids rewarding tools for duplicate noise.

### 18.6. Substantiated Review Conclusion

A rollout decision for rulepack B can read:

> “Approve pilot rollout of rulepack B on authorized Java/Spring repos: v4 corpus valid 100/100, recall and precision improved, zero critical regressions in the designated set; continue shadow monitoring and noise review under live workloads. One DAST authorization case was not evaluated due to an auth failure, so that run cannot support claims of reduced runtime risk.”

This conclusion captures **both measured gains and remaining boundaries**—essential when briefing security owners, engineering leads, or release managers.

## 19. Lab: Computing Metrics from CSV with Valid and Invalid Samples

### 19.1. Purpose

This lab uses a synthetic-only CSV to practice:

1. Excluding `INVALID`/`UNRESOLVED` rows from the confusion matrix.
2. Computing case-level TP/FP/FN/TN.
3. Reporting **coverage denominator** and metric denominator.
4. Avoiding division by zero and surfacing undefined metrics.
5. Comparing tools/versions after normalizing schemas and matching policies.

No live Semgrep, CodeQL, or ZAP run is needed for this calculation exercise; the focus is scoring **already-matched outputs against ground truth**.

### 19.2. Synthetic CSV Data

The CSV below contains eight cases, including one ineligible and one unresolved:

```csv
case_id,ground_truth,eligible,predicted
S01,POSITIVE,true,true
S02,POSITIVE,true,true
S03,POSITIVE,true,false
S04,NEGATIVE,true,true
S05,NEGATIVE,true,false
S06,NEGATIVE,true,false
S07,POSITIVE,false,false
S08,UNRESOLVED,true,true
```

In a learner-managed lab workspace, save this as `cases.csv`. `eligible=false` means the run did not satisfy metric preconditions for that case—**not that the case is safe**; S08 requires adjudication prior to scoring.

### 19.3. Manual Calculation First

| Case | Label | Eligible | Prediction | Verdict |
| --- | --- | --- | --- | --- |
| S01 | Positive | Yes | Alert | TP |
| S02 | Positive | Yes | Alert | TP |
| S03 | Positive | Yes | No alert | FN |
| S04 | Negative | Yes | Alert | FP |
| S05 | Negative | Yes | No alert | TN |
| S06 | Negative | Yes | No alert | TN |
| S07 | Positive | No | No alert | NOT_EVALUATED |
| S08 | Unresolved | Yes | Alert | UNRESOLVED |

Results:

```text
Planned cases: 8
Eligible + adjudicated cases: 6
Excluded from confusion matrix: 2
TP=2, FP=1, FN=1, TN=2
Precision=2/3 ≈ 66.67%
Recall=2/3 ≈ 66.67%
Specificity=2/3 ≈ 66.67%
F1=4/(4+1+1) ≈ 66.67%
Labeled-and-valid coverage=6/8 = 75%
```

**Never interpret 75% here as “75% of the application is secure.”** It is simply the share of CSV cases that were eligible and labeled for scoring.

### 19.4. Stdlib Python Script to Cross-Check Results

This snippet is **sample code for learners to run in their own lab**; it was not executed while authoring this lesson. It accepts a user-supplied CSV path and rejects bad schemas or duplicate IDs.

```python
#!/usr/bin/env python3
"""Evaluate already matched case-level scanner predictions."""
import csv
import sys

REQUIRED = {"case_id", "ground_truth", "eligible", "predicted"}


def ratio(numerator, denominator):
    return None if denominator == 0 else numerator / denominator


def percent(value):
    return "N/A" if value is None else f"{100 * value:.2f}%"


def parse_boolean(value, field, case_id):
    if value == "true":
        return True
    if value == "false":
        return False
    raise ValueError(f"{case_id}: {field} must be true or false")


def evaluate(path):
    counts = {"TP": 0, "FP": 0, "FN": 0, "TN": 0}
    skipped = {"INELIGIBLE": 0, "UNRESOLVED": 0}
    seen = set()
    planned = 0

    with open(path, encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or set(reader.fieldnames) != REQUIRED:
            raise ValueError(f"CSV columns must be {sorted(REQUIRED)}")

        for row in reader:
            planned += 1
            case_id = row["case_id"].strip()
            if not case_id or case_id in seen:
                raise ValueError(f"Empty or duplicate case_id: {case_id!r}")
            seen.add(case_id)

            label = row["ground_truth"].strip()
            if label not in {"POSITIVE", "NEGATIVE", "UNRESOLVED"}:
                raise ValueError(f"{case_id}: invalid ground_truth")

            eligible = parse_boolean(row["eligible"].strip(), "eligible", case_id)
            predicted = parse_boolean(row["predicted"].strip(), "predicted", case_id)

            if not eligible:
                skipped["INELIGIBLE"] += 1
                continue
            if label == "UNRESOLVED":
                skipped["UNRESOLVED"] += 1
                continue

            if label == "POSITIVE":
                counts["TP" if predicted else "FN"] += 1
            else:
                counts["FP" if predicted else "TN"] += 1

    tp, fp, fn, tn = (counts[k] for k in ("TP", "FP", "FN", "TN"))
    valid = tp + fp + fn + tn
    precision = ratio(tp, tp + fp)
    recall = ratio(tp, tp + fn)
    specificity = ratio(tn, tn + fp)
    f1 = ratio(2 * tp, 2 * tp + fp + fn)

    print(f"Planned={planned}, valid_and_labeled={valid}, skipped={skipped}")
    print(f"TP={tp}, FP={fp}, FN={fn}, TN={tn}")
    print(f"Eligible labeled coverage={percent(ratio(valid, planned))}")
    print(f"Precision={percent(precision)}, Recall={percent(recall)}")
    print(f"Specificity={percent(specificity)}, F1={percent(f1)}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python evaluate.py cases.csv")
    try:
        evaluate(sys.argv[1])
    except (OSError, ValueError) as error:
        sys.exit(f"EVALUATION_INVALID: {error}")
```

**Script limitations:** assumes each row is already **one accurately matched case** with prediction, `eligible` was verified externally, and ignores raw Semgrep/SARIF/ZAP reports, duplicates, and confidence intervals. Never drop this directly into production CI and trust `eligible=true` declared by a PR; use trusted scan validators/matchers and a reviewed ground-truth store.

### 19.5. Optional Local Run with Python

```bash
# Run in a lab workspace containing the two files created by the learner.
python evaluate.py cases.csv
```

Expected output matches Section 19.3. On duplicate IDs, invalid booleans, or missing columns, the script exits with `EVALUATION_INVALID` rather than printing bogus metrics.

### 19.6. Three Extra Validator Test Cases

1. Flip S07 from `eligible=false` to `eligible=true` while `predicted=false`: TP stays 2, FN rises to 2—demonstrating why validity must be verified genuinely.
2. Flip S08 from `UNRESOLVED` to `NEGATIVE` **after obtaining an oracle/reviewer**: S08 becomes FP, never flipping labels arbitrarily just to hit a target score.
3. Delete S01 and rerun: planned/valid denominators shift; compared to baseline, that is a **corpus change**, not a detector improvement.

### 19.7. Scaling the Lab to a Real SAST/DAST Sample Suite

Inside an authorized lab repo:

- build **safe/unsafe pairs** of source fixtures for Semgrep/CodeQL;
- add test-only routes with synthetic data, auth canaries, and clear oracles for ZAP;
- attach run manifests tying commit/build/engine/ruleset/scan plan;
- archive raw results in restricted storage;
- run reviewed matchers to generate **case-level predictions**;
- execute the evaluator on labeled cases with passing preconditions;
- reconcile FPs/FNs and untested cases prior to policy PASS.

**Never deploy deliberately vulnerable fixtures onto shared systems or internet-facing ingress without authorization.** Vulnerable fixtures belong exclusively inside resettable sandboxes.

## 20. Scenario Exercises with Answers

All questions use synthetic data and authorized corpora. Answers must specify **ground truth, scan validity, prediction, metric, or decision**; never force unverified cases into TP/FP/FN/TN.

### Exercise 1 — Alerts Drop After Disabling a Rule

Semgrep report drops from 500 alerts to 50. Config diff reveals the team disabled the Java SQL injection rule.

**Answer:** Zero evidence the scanner improved; likely introduced **FN/coverage gaps**. Rerun the validated SQLi positive/negative corpus, check recall/FPR and critical cases, and log rule exclusion change with reviewer/approval. Never use “alerts dropped 90%” as a quality KPI.

### Exercise 2 — 12 True Findings and 8 False Findings

On a labeled corpus, a scanner emits 20 case-level predictions: 12 TP and 8 FP. Compute precision.

**Answer:** Precision = `12/(12+8) =` **60%**. Recall cannot be computed without total ground-truth positives/FNs. Never infer the scanner catches 60% of all bugs.

### Exercise 3 — Missing 4 Out of 20 Positives

A detector catches 16/20 valid positive cases with 4 FNs. Recall?

**Answer:** `16/(16+4) =` **80%**. Precision requires FPs. If those four missed because the run was invalid, **never count them as FNs** in the detector-quality matrix; mark incomplete and rerun.

### Exercise 4 — Positive Samples Only

A golden set holds 25 positive cases and zero negatives. Scanner catches 23.

**Answer:** Recall = `23/25 = 92%`. No denominator exists for FPR/specificity, and precision lacks trustworthy grounding without testing negative predictions on safe samples. Add hard negatives.

### Exercise 5 — Scanner Emits Nothing on 1,000 Negatives

The corpus holds 1,000 negatives only; the detector emits 0 alerts. Team claims 100% recall.

**Answer:** **Recall is undefined** because zero positive cases exist; FPR = `0/1,000 = 0%` on validly evaluated negatives. Add positives to measure detection power.

### Exercise 6 — High Accuracy While Catching Zero Bugs

The corpus has 990 negatives and 10 positives. The scanner always outputs “safe.”

**Answer:** Accuracy = `990/1000 =` **99%**, recall = `0/10 =` **0%**. This illustrates why accuracy must not stand alone on rare-vulnerability tasks.

### Exercise 7 — One Bug Spawns 15 CodeQL Paths

CodeQL generates 15 alerts from 15 taint paths reaching the same verified SQL concat root cause.

**Answer:** If the evaluation unit is **root cause**, count **one TP** and 15 raw path observations (duplicate overhead), not 15 TPs. Path-level metrics require path-level ground truth and distinct matching rules.

### Exercise 8 — Alert Outside the Sample Suite

Semgrep flags a new pattern in a file outside the corpus with no reviewer evidence yet.

**Answer:** **`UNMATCHED`/`OUT_OF_CORPUS`/`NEEDS_REVIEW`**, never auto-FP. Triage it and, if verified, add it to a new corpus version; never mutate denominators mid-comparison.

### Exercise 9 — CodeQL Misses a Critical Module

CodeQL SARIF is empty, yet the database extracted only 2/3 Java modules. A positive fixture lives in the missing module.

**Answer:** **`EXTRACTION_INCOMPLETE`**, case **`NOT_EVALUATED`**, neither FN nor TN for the detector. Fix extraction/build integration, verify module coverage, and rerun.

### Exercise 10 — ZAP Receives Login HTML

ZAP scans an auth-required endpoint, follows a redirect, and receives 200 login HTML. Report shows 0 alerts.

**Answer:** **`AUTH_COVERAGE_INCOMPLETE`**. Inspect redirect chain, Content-Type, subject/role/tenant, and fixtures. Never use status 200 or 0 alerts to count TNs.

### Exercise 11 — Bob Gets 403 Yet Alice Gets 404

Goal: test BOLA on `ORDER-A`. Bob gets 403, while Alice's positive control gets 404 because `ORDER-A` was not seeded.

**Answer:** **`FIXTURE_INVALID`**; Bob's 403 proves nothing about authorization. Seed synthetic data, verify Alice reads her object and Bob authenticates to his tenant, then retest.

### Exercise 12 — 100% Precision Yet 10% Recall

Scanner C on a valid corpus flags only two cases, both TP, while missing 18 positive cases.

**Answer:** Precision = `2/(2+0) =` **100%**, recall = `2/(2+18) =` **10%**. Low false positives do not excuse missing 90% of positives. Evaluate against risk appetite and critical-FN gates.

### Exercise 13 — Two Versions Tested on Different Corpora

Rulepack A ran on v3 (100 cases), B ran on v4 (140 cases). B has more TPs.

**Answer:** Cannot conclude B is better from raw TP counts. Re-evaluate A and B **on the exact same corpus snapshot/labels/matching policy**, or analyze the paired subset with explicit caveats. Document corpus changes and composition.

### Exercise 14 — Reviewers Disagree

Two reviewers disagree (`POSITIVE` vs `NEGATIVE`) on a wrapper case. The rule author pushes for `NEGATIVE` to reduce FPs.

**Answer:** Keep **`UNRESOLVED`** and exclude from confusion matrix. Gather framework API/driver evidence, engage an independent adjudicator, and version labels. Never let rule authors override labels for gates.

### Exercise 15 — F1 Rises Yet a New Critical FN Appears

Rulepack B boosts F1 from 70% to 80% yet misses a designated critical command-injection case.

**Answer:** Apply the agreed **critical regression policy**. If policy forbids new critical FNs, **`BLOCK`/`REVIEW`** despite higher F1. Record case ID and root cause; never let aggregate scores mask severe risk.

### Exercise 16 — Triaging Top 10 Alerts, All 10 True

A team reviews the 10 highest-severity alerts out of 1,000 raw alerts and reports “precision = 100%.”

**Answer:** Report only **`observed precision@10` on the prioritized reviewed subset**, unrepresentative of the whole queue. Use random/stratified sampling or planned review coverage while showing 990 unresolved/unknown items.

### Exercise 17 — DAST Run Has 70/100 Valid Targets

Out of 100 planned test cases, 70 had valid auth/fixtures/scope; 30 never reached the intended business path. Recall on the 70 cases was 90%.

**Answer:** Report **valid-case coverage = 70%** and **recall = 90% strictly on the 70 validly evaluated cases** (given enough positives). Never call it 90% recall across all 100 cases or grant release PASS if the 30 missing are required.

### Exercise 18 — Patch Cuts Alerts Yet Slows Triage

A new rule reduces duplicate alerts from 100 to 20, yet each finding lacks code-flow traces, tripling reviewer verification time.

**Answer:** Track **raw alerts/unique groups**, TP/FP/FN, median/p95 triage time, and time to actionable finding. Lower noise counts can still degrade operational utility. Never rely on alert count alone.

### Exercise 19 — Holdout Tuned 30 Times

A team repeatedly inspects holdout failures and tunes queries until hitting 100% on the holdout.

**Answer:** High risk of **overfitting / data leakage**. The holdout is no longer independent; add fresh cases, restrict feedback loops, and test against unseen representative fixtures. Never claim 100% accuracy beyond scope.

### Exercise 20 — Designing a Scorecard for a Real Change

Pick a rule/query/DAST case in an authorized lab and fill in:

```text
Experiment ID, hypothesis and owner:
Tool(s), engine/version, rule/query/scan-plan digest:
Corpus snapshot/version and sampling design:
Evaluation unit (case/root cause/path/operation):
Positive and negative ground-truth case references:
Reviewers, oracle and label-change history:
Source commit/build digest, deploy/fixture/auth preconditions:
Valid cases / planned cases / reasons for invalid:
Alert-to-case matching and duplicate policy:
TP, FP, FN, TN and explicit denominators:
Precision, recall, specificity/FPR, F1:
Per weakness/framework/role/critical slice:
Case regressions and previously missed positives:
Raw report references and restricted storage:
Runtime, memory, duplicate and triage workload:
Quality gate, reason codes, approvals:
Next review, monitoring and rollback criteria:
```

**Pass criterion:** Another reviewer can recompute every metric from the **verified sample suite and raw evidence**, see which cases were not validly evaluated, and arrive at the same conclusion on scope, trade-offs, and rollout. Alert counts must never replace ground truth.

## 21. Checklist for Verified Sample-Suite Evaluation

### A. Measurement Questions and Scope

- [ ] Clearly stated whether measuring **detector quality**, workflow utility, or risk reduction?
- [ ] Defined case-level, root-cause-level, path-level, or operation-level unit?
- [ ] Defined in-scope weaknesses, languages, frameworks, roles, and tenants?
- [ ] Separated source rules, taint analysis, and HTTP DAST checks?
- [ ] Recorded detector limits without labeling `NOT_APPLICABLE` as FN?
- [ ] Selected primary metrics and risk-driven thresholds **before** viewing results?
- [ ] Locked which cases require a **no-new-critical-FN hard gate**?

### B. Golden Corpus and Ground Truth

- [ ] Corpus includes both confirmed positives and confirmed negatives?
- [ ] Includes hard negatives resembling positives and previously missed regressions?
- [ ] Has stable version/case IDs and source/build/fixture refs?
- [ ] Labels verified by source/sink or runtime oracles independent of scanners?
- [ ] Reviewer, evidence, date, and approvals recorded per risk tier?
- [ ] Disagreements held `UNRESOLVED` until adjudicated?
- [ ] Label history and retirement/supersession rules exist for context shifts?
- [ ] Zero real credentials/PII in widely shared corpora?
- [ ] Development and holdout splits maintained when tuning risks overfitting?
- [ ] Sampling scheme and representativeness described?

### C. Scanner and Environment Validity

- [ ] Semgrep ruleset/engine and path includes/excludes versioned?
- [ ] Parser/target files processed without silently skipped modules?
- [ ] CodeQL extraction/database includes expected modules/source roots?
- [ ] Query packs, analysis statuses, and SARIF/raw reports valid?
- [ ] Source commits match across compared versions?
- [ ] DAST targets the right image digest, deployment, gateway, and authorized env?
- [ ] App readiness/health/DB/fixture states passed preflight?
- [ ] Auth canary verified exact subject/role/tenant?
- [ ] HTTP baseline verified status, Content-Type, schema, and response body?
- [ ] 302→200 HTML login never mistaken for API success?
- [ ] ZAP passive/active profiles match permissions, scope, and rate/stop policies?
- [ ] `NOT_EVALUATED`/`INVALID` cases recorded outside the confusion matrix?

### D. Mapping and Metrics

- [ ] Alert matching policy based on hypothesis/root cause, not line numbers alone?
- [ ] Duplicates and out-of-corpus alerts accounted for?
- [ ] Unmatched alerts not automatically counted as FP?
- [ ] One root cause not counted as multiple TPs at case level?
- [ ] Each eligible labeled case placed into exactly one of TP/FP/FN/TN?
- [ ] Verified `TP+FN` equals total positives and `FP+TN` equals total negatives?
- [ ] Raw TP/FP/FN/TN and validly evaluated case counts reported?
- [ ] Precision, recall, specificity, FPR, and F1 use exact denominators?
- [ ] Zero denominators display `N/A` rather than defaulting to 100%?
- [ ] Sliced by weakness/framework/role/critical tier?
- [ ] Sample size, uncertainty, and distribution shift disclosed?
- [ ] Corpus precision not presented as universal production precision?
- [ ] Detector FNs separated from pipeline coverage gaps?

### E. Before–After Comparison and Regression Control

- [ ] Identical corpus snapshot, labels, matching policy, and case units?
- [ ] Identical source/build/fixtures/scan validity, or confounders explained?
- [ ] Per-case paired diff showing improvements and regressions?
- [ ] Newly missed critical positives flagged?
- [ ] Hard-negative FP shifts inspected, not just total TPs?
- [ ] Runtime, memory, and duplicate overhead compared?
- [ ] Changed suppressions/exclusions audited?
- [ ] Holdout or fresh corpus protects against overfitting?
- [ ] Raw evidence preserved so others can recompute metrics?
- [ ] Thresholds/denominators never changed after seeing scores?

### F. CI/CD Quality Gate

- [ ] Corpus schema/labels checked by a trusted validator?
- [ ] Invalid scans never emit empty clean reports or count as TNs?
- [ ] Missing required cases mark runs `INCOMPLETE` per policy?
- [ ] Job timeouts/cancellations carry explicit reasons with partial findings kept?
- [ ] ZAP never active-tests unauthorized hosts/methods?
- [ ] Runner, parser, or ingestion errors separated from “0 alerts”?
- [ ] Final gate accounts for upstream `FAILED`/`SKIPPED`/`CANCELLED` jobs?
- [ ] Critical FNs and scope violations never masked by a good F1?
- [ ] Approved exceptions have owners, approvers, expiries, and audit trails?
- [ ] Untrusted PRs blocked from editing labels/policies to bypass releases?
- [ ] Raw reports stored restricted; summaries redacted?
- [ ] Dashboards include run ID, source/corpus/scanner versions, and evidence refs?

### G. Operational Effectiveness and Maintenance

- [ ] Time-to-actionable-finding, triage workload, and duplicates tracked?
- [ ] Planned-vs-valid coverage and multi-run flakiness tracked?
- [ ] p95 scan duration, timeouts, and CI compute cost monitored?
- [ ] Owners assigned for FP rule tuning and FN regressions?
- [ ] Corpus updated after incidents, framework upgrades, and scanner changes?
- [ ] Stale/`UNRESOLVED` labels never auto-validated?
- [ ] Rollback mechanism ready for rules/querypacks regressing critical cases?
- [ ] Conclusion explicitly states **what was tested, what went untested, and confidence level**?

## 22. Conclusion

**Evaluating quality against verified sample suites instead of alert counts** transforms SAST/DAST from “turning on tools and counting alerts” into an auditable engineering verification practice. The prerequisite is **independent ground truth**: positive and negative cases verified via source/sink semantics, framework rules, business contracts, or runtime oracles, paired with source/build context, fixtures, reviewers, and evidence.

On validly evaluated cases, compute **TP, FP, FN, TN** and interpret precision, recall, specificity, FPR, and F1 using proper denominators. Always report **actual case counts, run statuses, excluded items, and corpus representativeness**. If CodeQL extraction missed a module, Semgrep skipped source files, or ZAP reached only the login page, record **`INCOMPLETE`/`NOT_EVALUATED`**—never reward a scanner for staying silent on surfaces it never actually checked.

Comparing Semgrep rules, CodeQL queries, and ZAP test plans requires the **same corpus, same matching policy, explicit input/provenance, and equivalent run conditions**. Inspect per-case regressions—especially critical FNs—alongside triage cost and CI/CD latency. A dashboard looking pretty because alerts fell could be real progress, or it could be lost detection power; only **verified sample suites and execution evidence** distinguish the two.

Finally, manage the validated corpus as a versioned engineering asset: reviewed labels, holdouts, hard negatives, regression cases, and stack-upgrade reviews. When quality gates **fail-closed on validity** and report untested scope honestly, DevSecOps teams gain solid footing to sharpen detectors, cut false alarms, catch previously missed bugs, and make trustworthy release decisions.
