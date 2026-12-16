# Testing a Labeled Corpus Before Changing Project-Wide Thresholds

A Java development team receives too many warnings from a static analysis tool. Someone proposes raising the **confidence threshold** from `0.60` to `0.80` to reduce notifications in IDEs and CI. After the change, the dashboard shows only a few dozen findings instead of hundreds. However, fewer warnings **do not prove detection quality improved**: at the same time, real bugs scoring below the new threshold may have vanished too.

The responsible way to decide is testing the change on a **labeled evaluation set**: each case includes data, context, an adjudicated label, and evidence indicating whether a real defect exists. Then measure **true positives, false positives, false negatives, precision, recall**, and relevant operational metrics across candidate thresholds—broken down especially by **rule family and risk level**.

This lesson belongs to the **False Positives and Negatives** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The goal is helping you validate warning-filtering policies with **evidence**, instead of tweaking a project-wide parameter merely to make dashboards look "greener." Concepts apply to Java source and bytecode static analysis—including CFGs, data flow, abstract interpretation, taint, nullness, resource ownership—and IDE, build, and CI workflows.

> **Principle:** Before making a warning **stop appearing**, know whether it is a **verified false positive**, a **real bug with accepted risk**, or a **real bug about to be missed due to threshold changes**. Those three cases are not equivalent.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **confidence scores**, **severity**, **reporting thresholds**, **rule enablement**, and **scan scope**.
2. Design a labeled corpus containing real bugs, false positives, undetermined cases, and unflagged samples.
3. Compute by hand the confusion matrix `TP/FP/FN/TN`, precision, recall, specificity, and F1 across multiple thresholds.
4. Spot why evaluating on **displayed findings alone** undercounts false negatives.
5. Evaluate security, nullness, resource, and code-quality rule groups separately without being misled by project averages.
6. Avoid **data leakage**, sampling bias, mislabeling, shifting rulesets/classpaths, and incomplete runs.
7. Propose controlled testing, rollout, monitoring, and rollback plans across IDEs, builds, and CI.

## 1. Identify Precisely Which "Threshold" You Want to Change

Not every static analyzer outputs a numeric confidence score. Some tools report only **priority levels**, **severity**, **confidence categories**, **ranks**, **rule IDs**, or detection statuses. Converting discrete levels into numeric scores is an extra design step that must be documented explicitly.

| Concept | Question | Equivalent to Real-Bug Probability? |
|---|---|---|
| **Confidence / rank** | How strongly does the tool trust the finding's evidence? | **Not by default**; usually a heuristic signal or ranking |
| **Severity / impact** | If true, how severe are the expected consequences? | No; a severe bug can still carry low confidence |
| **Threshold** | Which findings are displayed or fail a gate? | No; that is a filtering policy |
| **Rule enable/disable** | Does the analyzer execute that rule? | No; disabling rules can eliminate detection outright |
| **Include/exclude scope** | Which files, classes, and methods are inspected? | No; missing scope leaves evidence gaps |
| **Baseline / suppression** | Which findings are accepted or hidden? | No; may leave code behavior and underlying analysis unchanged |

In this lesson's illustrative examples, suppose a pipeline **genuinely produces a score** `s∈[0,1]` and decides whether to display via:

\[
\operatorname{alert}_{T}(c)=
\begin{cases}
1 & s(c)\ge T,\\
0 & s(c)<T.
\end{cases}
\]

`T` is the candidate threshold, `c` is an evaluable unit, and `s(c)` is the system's verified output score. Here the convention is **higher score means higher alert priority**.

**Do not apply this convention universally across all tools.** Some tools rank *lower numbers as higher confidence*, some expose no numeric threshold, or their "priority" setting actually controls severity. Before evaluating, verify the contract of the **exact tool, version, and rule**.

### 1.1. Thresholds Do Not Change the Java Program

Suppose the source still contains:

```java
static int length(String value) {
    return value.length();
}
```

Raising the display threshold does not make `value` non-null. It can only **hide warnings** about paths calling `length(null)`. Fixing the bug requires changing code or true API contracts, whereas a threshold only tunes **signal-receiving policy**.

## 2. The Unit of Evaluation Must Be Clear: Finding, Defect Site, or Path?

If one real bug is flagged by three rules or three traces, do we have **three findings** or **one bug**? If one warning repeats across call sites, which sample serves as the labeling unit?

You can choose:

- **Finding instance:** one alert at a specific location/rule/trace.
- **Logical defect:** one root bug referenced by multiple findings.
- **(Rule, code location, build):** one result at a specific code point in one build.
- **(Analysis target, rule):** one detection opportunity on an evaluated method/class/sink.

No single unit fits every problem; yet all `TP/FP/FN/TN` counts must stay consistent.

### 2.1. Risk of Double Counting

```text
Raw findings:
  R-NULL at Service.java:42  -> bug B1
  R-NULL at Service.java:45  -> bug B1
  R-NULL at Service.java:48  -> bug B1
```

If all three stem from one root bug, counting `TP=3` at finding level may be valid **when evaluating alert quality**. Yet reporting "caught three bugs" mixes units. When the goal is reducing **remediation effort**, also report **logical defects** and duplicate counts.

### 2.2. Store Stable Identifiers

A sample record should include:

```text
case_id
rule_id
logical_issue_id
project/module/source_set
commit + method/class + logical location
trace or evidence reference
score or tool ranking
gold_label + reason
labeling_status
tool/ruleset/classpath provenance
```

Do not rely solely on line numbers as unique IDs: refactors shift lines even when the bug stays identical. Combine **symbols, rules, source/sink traces, and fingerprints** when supported.

## 3. What Is a Labeled Corpus?

A **labeled corpus** (*adjudicated sample*) is a list of cases adjudicated independently of the alert decision of the threshold under test.

In a simple binary framing:

- `Y=1`: real defect matching the **rule definition** within inspected scope.
- `Y=0`: no such defect along considered execution paths, backed by sufficient evidence to conclude.
- `Y=?`: insufficient evidence; never force into `0` merely to inflate precision.

**Labels require a prior definition.** For a `NullPointerException` rule, "real defect" means a **feasible path** dereferencing a null receiver under modeled assumptions and entry points. For resource leaks, define **ownership** and exit paths. For taint, define **sources/sinks/sanitizers** and security policy.

### 3.1. Three Label Categories to Track During Review

| Label | Criterion | Example |
|---|---|---|
| **CONFIRMED_BUG** | Witness/test, feasible-path proof, or sufficiently strong expert evidence | Nullable parameter reaches dereference |
| **CONFIRMED_NOT_BUG** | Guard/contract/path rules out the hazardous state | On all paths to sink, local is checked non-null |
| **UNDETERMINED** | Missing call graph, runtime assumptions, owner, tests, or models | Reflection picks an unresolved implementation |

Never assign `CONFIRMED_NOT_BUG` solely because "current tests didn't reproduce it." For security flaws, failing to find an exploit input **does not prove** a taint path infeasible.

### 3.2. Minimum Evidence for Each Label

- Source/bytecode and commit of the case.
- Rule specification and property to prove.
- Trace, path conditions, CFG, method summaries, and alias assumptions where relevant.
- Empirical tests, code review, and API contracts as appropriate.
- Labeler, reviewer, timestamp, and any disagreement level.
- Final verdict with auditable rationale.

Every labeled case must remain **re-readable** when tools or rules upgrade. Provenance-free labels easily turn into "false truths" after code evolves.

## 4. Classifying False Positives and False Negatives by Rule Semantics

Example Java analysis ruleset:

| Rule Group | Real Defect (Positive Label) | Common Causes of False Warnings |
|---|---|---|
| **Nullness** | Feasible `null` dereference path exists | Lost guard across joins; confusing fields with locals; missing summaries |
| **Taint/SQL injection** | Untrusted input alters SQL structure at sink | Unrecognized prepared statements or contract-compliant validators |
| **Resource leak** | Owner leaves scope without proper release/transfer | Unrecognized close via alias/wrapper or ownership transfer |
| **Index bounds** | Path with `index<0` or `index>=array.length` | Interval domain drops `index=length-1` |
| **Unchecked return** | Caller discards result required by contract | API returns value only optionally; primary side effect is valid |
| **Architecture rule** | Class/module dependency violates approved rule | Overly broad package pattern or outdated rule |

**Do not lump all rules into one generic "bug" label without preserving rule IDs.** Raising a threshold for style rules carries very different risk than altering thresholds for security rules handling external inputs.

### 4.1. False Positive Is Not "Low-Severity Bug"

- **False positive:** the warning claims an issue where no violation of the defined property actually exists.
- **Low-severity true positive:** a real issue exists, yet consequences are minor.
- **Accepted risk:** an issue may be real, yet the team accepts it per policy.
- **Suppressed finding:** a hidden warning; unknown whether true or false without review.

If every "unimportant" warning is labeled false positive, the corpus distorts precision and drives unreliable threshold decisions.

## 5. How to Sample Without Picking Only Annoying Warnings

A common mistake is collecting 50 "most complained-about" warnings and labeling them. That helps study noise sources, yet **does not represent** the project's full analysis output.

### 5.1. Groups That Should Be Included

1. **High-score findings:** check whether false positives appear even among top-confidence alerts.
2. **Findings near current threshold:** vital for predicting impact when shifting `T`.
3. **Findings near proposed threshold:** where display decisions flip.
4. **Low-score findings:** may hold real bugs that higher thresholds would hide.
5. **Unflagged yet risky code:** needed to measure end-to-end missed defects.
6. **High-risk rules:** auth, SQL injection, command/path injection, secrets, resources/transactions.
7. **Different modules:** gateway, billing, core libraries, tests, generated code per policy.
8. **Different versions or code styles:** newer/older Java, source vs. bytecode, reflection, DI, multi-module.

Document whether sampling is **random**, **stratified**, or **purposive** for hard cases. All three have uses, yet when reporting **project-wide estimates**, account for selection probabilities and apply appropriate weights.

### 5.2. Sampling Only Displayed Findings Cannot Measure Full Recall

Suppose the current threshold is `0.60`. Pulling data from reports already filtered at `T=0.60` **hides** all candidates scoring `0.59`, `0.40`, or bugs for which the analyzer generated no candidate at all.

Reviewing 100 displayed warnings lets you estimate precision **within that displayed set**. Yet you cannot state end-to-end analyzer recall without examining real bugs **that were never warned about**.

**To measure FNs**, you need a source of positive samples **independent of filtered reports**: manual audits of unflagged targets, verified bug corpora, historical defect logs, controlled mutation/seeded bugs, or cross-analysis with another method. Each source has its own biases and limits.

## 6. Designing a Compact yet Auditable Corpus

Illustrative schema:

```yaml
# Illustrative evaluation dataset entry, not a real tool configuration.
caseId: FP-NPE-014
ruleId: NULL_DEREFERENCE
module: gateway
commit: abc123
method: com.example.auth.AuthHandler.handle
score: 0.82
goldLabel: CONFIRMED_NOT_BUG
evidence:
  - "Guard x != null dominates dereference for the same local value."
  - "No reassignment or unknown call between guard and dereference."
reviewedBy:
  - reviewerA
  - reviewerB
labelVersion: 1
```

Real corpora should use **stable identifiers and sanitized data**; never place sensitive payloads, real tokens, or customer records into shared traces.

### 6.1. Labeling Workflow

1. Write a clear **rubric** per rule family.
2. Have two reviewers inspect evidence independently on critical cases without seeing each other's labels first.
3. Record **disagreements** and rationales; do not force majority votes when answers remain uncertain.
4. Have senior reviewers adjudicate sensitive cases or mark `UNDETERMINED`.
5. Re-verify a sample subset when upgrading tools, changing API contracts, or altering classpaths.
6. **Freeze the benchmark snapshot** used to compare thresholds; track any label edits with history.

Do not force every case into bug or non-bug immediately. A large `UNDETERMINED` bucket signals **evidence quality is insufficient** to justify a project-wide threshold change.

## 7. Confusion Matrix: Shared Language for Threshold Impact

Suppose true labels are verified and a threshold `T` is applied. Using standard notation:

| | **Bug exists** (`Y=1`) | **No bug exists** (`Y=0`) |
|---|---:|---:|
| **Alert displayed** (`s≥T`) | **TP** (*true positive*) | **FP** (*false positive*) |
| **Alert hidden** (`s<T`) | **FN** (*false negative*) | **TN** (*true negative*) |

Distinguish **threshold-filter FNs on scored cases** from **end-to-end analyzer FNs**. Real bugs missed **at detection time** receive no score for thresholds to filter; those FNs appear only with independent test suites.

### 7.1. Formulas

**Precision** — among emitted alerts, how many are real bugs:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}.
\]

**Recall / True Positive Rate (TPR)** — among real bugs in the evaluation set, how many are alerted:

\[
\mathrm{Recall}=\frac{TP}{TP+FN}.
\]

**False Positive Rate (FPR)** — fraction of non-bug cases erroneously alerted:

\[
\mathrm{FPR}=\frac{FP}{FP+TN}.
\]

**Specificity / True Negative Rate (TNR):**

\[
\mathrm{Specificity}=\frac{TN}{TN+FP}=1-\mathrm{FPR}.
\]

**F1** — harmonic mean of precision and recall:

\[
F_1=\frac{2TP}{2TP+FP+FN}
=\frac{2PR}{P+R},
\]

where `P` and `R` are precision and recall when denominators are valid.

When a denominator is 0, record **undefined / N/A per policy**, never 100%. For instance, zero emitted alerts leaves precision undefined, not "perfect precision."

### 7.2. Both Perspectives Are Required

- **Precision** reflects reviewer noise; directly tied to triage effort.
- **Recall** reflects ability not to miss real bugs; especially vital for security rules.

Optimizing precision alone yields the extreme "emit zero alerts," dropping triage workload to zero while driving recall to zero.

## 8. Illustrative 20-Case Labeled Dataset

To work through the math by hand, suppose 20 evaluation units are independently labeled. Each has a score in `[0,1]`; this is **synthetic teaching data**, not measurements from Error Prone, SpotBugs, PMD, or any specific tool.

| ID | Rule Group | Gold Label | Score | Summary Evidence |
|---|---|---|---:|---|
| P01 | Nullness | Bug | 0.96 | Null dereference from input |
| P02 | Taint | Bug | 0.92 | External input concatenated into SQL |
| P03 | Resource | Bug | 0.89 | Owner exits while still open |
| P04 | Nullness | Bug | 0.84 | Unguarded nullable return |
| P05 | Taint | Bug | 0.76 | Source flows through field to sink |
| P06 | Resource | Bug | 0.72 | Exception path skips close |
| P07 | Nullness | Bug | 0.63 | Field nulled through alias |
| P08 | Taint | Bug | 0.42 | Flow through dynamic callback |
| N09 | Nullness | Not bug | 0.91 | Non-null guard dominates read |
| N10 | Nullness | Not bug | 0.82 | Two receivers do not alias |
| N11 | Taint | Not bug | 0.78 | Prepared statement binds value |
| N12 | Resource | Not bug | 0.69 | Ownership transferred to caller |
| N13 | Nullness | Not bug | 0.58 | Spurious path at join |
| N14 | Taint | Not bug | 0.54 | Contract-compliant validator |
| N15 | Resource | Not bug | 0.48 | Closed via owned wrapper |
| N16 | Nullness | Not bug | 0.39 | Guarded local snapshot |
| N17 | Taint | Not bug | 0.32 | Sink does not accept syntax |
| N18 | Resource | Not bug | 0.25 | Borrowed resource need not close in callee |
| N19 | Nullness | Not bug | 0.18 | Infeasible error branch |
| N20 | Taint | Not bug | 0.10 | Trusted constant literal |

This synthetic corpus holds **8 real bugs** and **12 non-bugs**. The `8/20` ratio **is not a production bug prevalence rate**; it reflects an example set designed to teach the calculations.

### 8.1. At Threshold `T=0.60`

Rule: display when `score≥0.60`.

- **TP = 7:** P01–P07; P08 at `0.42` is omitted.
- **FN = 1:** P08.
- **FP = 4:** N09, N10, N11, N12.
- **TN = 8:** N13–N20.

Compute:

\[
\begin{aligned}
\mathrm{Precision}&=\frac{7}{7+4}=\frac7{11}\approx63.64\%,\\
\mathrm{Recall}&=\frac{7}{7+1}=\frac78=87.50\%,\\
\mathrm{FPR}&=\frac4{4+8}=\frac4{12}\approx33.33\%,\\
F_1&=\frac{14}{14+4+1}=\frac{14}{19}\approx73.68\%.
\end{aligned}
\]

**Interpretation:** 11 alerts are shown, 4 of which are false positives per labels; meanwhile **one real bug** in the corpus goes unalerted.

### 8.2. At Threshold `T=0.80`

- **TP = 4:** P01–P04.
- **FN = 4:** P05–P08.
- **FP = 2:** N09, N10.
- **TN = 10:** N11–N20.

Then:

\[
\begin{aligned}
\mathrm{Precision}&=\frac4{4+2}\approx66.67\%,\\
\mathrm{Recall}&=\frac4{4+4}=50.00\%,\\
\mathrm{FPR}&=\frac2{2+10}\approx16.67\%,\\
F_1&=\frac8{8+2+4}\approx57.14\%.
\end{aligned}
\]

**Core takeaway:** raising the threshold from `0.60` to `0.80` eliminates **2 false positives**, yet causes **3 additional real bugs to disappear from alerts**. Precision edges up by only **3.03 percentage points**, while recall drops **37.5 percentage points**.

Do not call this an overall improvement merely because displayed alerts fell from **11 to 6**.

## 9. Comparing Multiple Thresholds on the Same Corpus

Additional threshold table:

| Threshold | TP | FP | FN | TN | Precision | Recall | F1 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `0.50` | 7 | 6 | 1 | 6 | 53.85% | 87.50% | 66.67% |
| `0.60` | 7 | 4 | 1 | 8 | 63.64% | 87.50% | 73.68% |
| `0.70` | 6 | 3 | 2 | 9 | 66.67% | 75.00% | 70.59% |
| `0.80` | 4 | 2 | 4 | 10 | 66.67% | 50.00% | 57.14% |

Note **this is not an empirical production curve**. The 20-case set was built to illustrate how noise reduction typically trades off real-bug detection.

### 9.1. F1 Is Not the Only Objective

The threshold maximizing F1 on a small set is not automatically the one to deploy. Other considerations:

- **Cost of an FN** on auth/taint rules can vastly outweigh reviewing extra FPs.
- Each rule family has a different **base rate** and score calibration.
- Policy may require a **minimum recall floor** before optimizing triage time.
- Severity and legal/operational obligations may forbid **filtering critical rules with global thresholds**.
- Small or unrepresentative samples make optimal points highly noisy.

Optimizing a project-wide F1 number can inadvertently favor frequent, low-importance rules over rare critical ones.

## 10. Inspecting by Rule: Project Averages Can Hide Risk

Examine the **taint** group alone in the corpus:

```text
Positive taint cases:
    P02 score 0.92
    P05 score 0.76
    P08 score 0.42
```

At `0.60`, two of three real bugs alert: **taint recall = 2/3 ≈ 66.67%**.

At `0.80`, only P02 alerts: **taint recall = 1/3 ≈ 33.33%**.

If P05/P08 carry external input to dangerous sinks, raising the threshold to "eliminate 2 global false positives" can be the wrong call. For policy design:

- Critical security rules may require **separate thresholds** or mandatory review modes.
- Style or dead-code rules can accept different prioritization.
- Certain rules need **summary, entry-point, or alias/call-graph** improvements rather than threshold tweaks.
- When samples per rule are tiny, never draw sweeping conclusions from rounded percentages.

### 10.1. Stratified Reporting

A useful report should break down by:

| Stratification Dimension | Why Needed? |
|---|---|
| `rule_id` or rule group | Separates taint, nullness, resource, style |
| Severity/impact | Prevents averages from hiding severe bugs |
| Module | Gateway differs from billing and test utilities |
| Source vs. bytecode | Analyses rely on different premises/classpaths |
| Confidence bucket | Shows where real bugs distribute across scores |
| New vs. baseline | Separates legacy debt from new findings |
| Entry point/critical sink | Directly impacts threat model |
| Tool/version | Upgrades can shift score distributions |

If aggregate metrics rise while critical security recall drops noticeably, conclusions must **highlight the trade-off**, rather than announcing "better precision."

## 11. Candidate Filtering vs. End-to-End Detection

A pipeline often has these stages:

```text
[Source/class inventory]
          |
          v
[Parser / CFG / call graph]
          |
          v
[Rule engine generates candidates]
          |
          v
[Candidate score/rank]
          |
          v
[Threshold T]
          |
          v
[Suppression / baseline]
          |
          v
[Report / IDE / CI]
```

If a bug is dropped right at the **call graph** due to unmodeled reflection, the threshold step never sees it. If a file is excluded, no candidate exists. If the analyzer times out, "0 findings" cannot serve as a negative label.

### 11.1. Two Types of FN to Separate

1. **Threshold-induced FN:** analyzer generated a scored candidate, yet its score fell below the threshold.
2. **Detector/scope-induced FN:** rule generated no candidate, failed to run, lacked models, or skipped the buggy file.

The 20-case matrix measures the first type when every case has a score. Measuring **full pipeline recall** requires independently collected real defects and checking whether they were missed **before scoring**.

### 11.2. How to Collect Unflagged Cases

- Randomly audit scanned methods/entry points that produced no findings.
- Check sites with nullable returns, resource acquisitions, or security sinks using independent queries/rules.
- Use historical verified defect corpora, including previously missed bugs.
- Use controlled fault injection or mutation in a sandbox to test whether the tool catches seeded bugs.
- Cross-check with another analyzer, manual security review, or dynamic testing where appropriate.

**Seeded bugs do not automatically represent production bugs.** Deliberate `x=null; x.length();` is simpler than multi-hop reflection taint. Report **recall on adjudicated corpora**, **recall on injected bugs**, and **actual coverage** separately.

## 12. Precision Depends on Real-Bug Prevalence in the Population

Even when TPR and FPR stay constant, observed precision shifts with the true-defect rate (*prevalence / base rate*).

Let `π=P(Y=1)` be the proportion of positives in the population; then:

\[
\operatorname{Precision}
=\frac{\mathrm{TPR}\cdot \pi}
       {\mathrm{TPR}\cdot \pi+\mathrm{FPR}\cdot(1-\pi)}.
\]

Illustrative example with `TPR=0.80`, `FPR=0.10`:

- If `π=0.10`: precision ≈ `0.08/(0.08+0.09)=47.06%`.
- If `π=0.01`: precision ≈ `0.008/(0.008+0.099)=7.48%`.

This explains why precision measured on a corpus **deliberately packed with real bugs** can look much higher than in production code where most lines lack that defect type.

### 12.1. Stratified Sampling Requires Stating Weights

If you select exactly 100 positives and 100 negatives for review convenience, precision computed directly on the sample **does not represent production prevalence** unless the population happens to be balanced.

Apply inverse-probability weights or estimate prevalence from an independent sampling frame. Lacking that data, state:

> "Precision on **this sample** is X%; no unbiased project-wide estimate is available yet."

Stating scope honestly beats presenting an impressive yet unfounded number.

## 13. High Scores Are Not Automatically Calibrated Probabilities

A score of `0.90` may be:

- A heuristic rule ranking.
- Output from a machine-learning model.
- A priority level mapped to a number.
- Supporting ratio from a path proof.
- An internal parameter never calibrated as a probability.

**Never assume** 100 findings scoring `0.90` contain roughly 90 real bugs.

If a tool genuinely claims scores are probabilities—or the team uses scores for risk decisions—check **calibration**: among findings near `0.8`, is the observed defect rate near 80%? Reliability diagrams, calibration curves, or Brier scores apply when data and assumptions permit.

### 13.1. Ranking Quality and Thresholds Are Distinct Issues

A system may rank real bugs above false ones relatively well (*ranking quality*), yet absolute scores shift across tool versions. Then threshold `0.80` in version A does not mean the same as `0.80` in version B.

To evaluate ranking on large corpora, examine **precision–recall curves** and **PR-AUC**; to pick a policy, still inspect **specific thresholds, triage load, and FN risk**. With low base rates, high ROC-AUC does not guarantee high operational precision.

## 14. Avoiding Data Leakage and "Tuning Thresholds to Pass the Test"

If you try 30 thresholds on a small dataset and publish only the threshold giving the highest F1 **on that same dataset**, metrics become optimistic via *overfitting to evaluation data*.

A sound design:

1. **Development set:** inspect rules, fix labeling errors, propose candidate thresholds.
2. **Validation set:** select options according to policy guardrails.
3. **Holdout/test set:** evaluate the near-final choice **once** to estimate out-of-sample generalization.
4. **Production monitoring:** detect distribution drift or missed defects after rollout.

ML models are not required for leakage to happen. **Optimizing a threshold on the same sample used to claim independent validation** is also data-driven overfitting.

### 14.1. Split by Logical Bug, Project, or Time

Two findings on different lines yet sharing one root bug can land in training and holdout splits. Random line-level splitting leaks closely correlated facts into testing.

Splitting strategies to consider:

- By `logical_issue_id` or near-clone groups.
- By module/project when testing generalization to new codebases.
- By commit/time to simulate future code.
- By rule family when testing transfer to new rule types (only if justified).

Splits must match deployment goals. If the threshold applies within **the same project**, time-based holdouts help; if applied across **many services**, include samples across multiple services.

## 15. Small Sample Sizes and Uncertainty: Do Not Overstate Percentages

"Recall jumped from 66.7% to 75%" can reflect **a single case** in a small positive group. With 3 taint bugs, catching or missing one shifts the percentage by **33.3 percentage points**.

### 15.1. Report Counts Alongside Percentages

Present:

```text
Taint recall: 2/3 (66.7%), limited sample.
Resource recall: 2/2 (100%), limited sample.
```

rather than merely:

```text
Taint recall = 66.7%
Resource recall = 100%
```

Saying "100%" on **2 positive samples** does not prove the rule cannot miss real bugs.

### 15.2. Confidence Intervals and Applicability

For sufficiently large independent random samples, **Wilson intervals** or suitable methods express uncertainty around precision/recall. Yet if the corpus was chosen purposively from historical bugs or noisy tickets, standard binomial intervals **cannot cure sampling bias**.

Prioritize **transparent sampling**, **raw counts**, and **label evidence**. Printing three decimal places does not make 20 cases representative of thousands of findings.

## 16. Java Illustration: Evaluating Thresholds on Labeled Data

The Java 17 example below illustrates **the calculation**, not a real static analyzer's API. `Example` represents simulated cases with gold labels; scores must not be read as calibrated probabilities without verification.

```java
import java.util.List;
import java.util.Locale;

public final class ThresholdEvaluation {
    private ThresholdEvaluation() {}

    record Example(String id, String rule, boolean realBug, double score) {}

    record Metrics(int tp, int fp, int fn, int tn) {
        double precision() {
            return tp + fp == 0 ? Double.NaN : (double) tp / (tp + fp);
        }

        double recall() {
            return tp + fn == 0 ? Double.NaN : (double) tp / (tp + fn);
        }

        double f1() {
            int denominator = 2 * tp + fp + fn;
            return denominator == 0
                    ? Double.NaN
                    : (double) (2 * tp) / denominator;
        }
    }

    static Metrics evaluate(List<Example> examples, double threshold) {
        if (!Double.isFinite(threshold) || threshold < 0 || threshold > 1) {
            throw new IllegalArgumentException("Threshold must be in [0,1]");
        }

        int tp = 0, fp = 0, fn = 0, tn = 0;

        for (Example c : examples) {
            boolean predictedAlert = c.score() >= threshold;
            if (predictedAlert && c.realBug()) {
                tp++;
            } else if (predictedAlert) {
                fp++;
            } else if (c.realBug()) {
                fn++;
            } else {
                tn++;
            }
        }
        return new Metrics(tp, fp, fn, tn);
    }

    public static void main(String[] args) {
        List<Example> cases = List.of(
            new Example("P01", "NULL", true,  0.96),
            new Example("P02", "TAINT", true, 0.92),
            new Example("P03", "RESOURCE", true, 0.89),
            new Example("P04", "NULL", true, 0.84),
            new Example("P05", "TAINT", true, 0.76),
            new Example("P06", "RESOURCE", true, 0.72),
            new Example("P07", "NULL", true, 0.63),
            new Example("P08", "TAINT", true, 0.42),
            new Example("N09", "NULL", false, 0.91),
            new Example("N10", "NULL", false, 0.82),
            new Example("N11", "TAINT", false, 0.78),
            new Example("N12", "RESOURCE", false, 0.69),
            new Example("N13", "NULL", false, 0.58),
            new Example("N14", "TAINT", false, 0.54),
            new Example("N15", "RESOURCE", false, 0.48),
            new Example("N16", "NULL", false, 0.39),
            new Example("N17", "TAINT", false, 0.32),
            new Example("N18", "RESOURCE", false, 0.25),
            new Example("N19", "NULL", false, 0.18),
            new Example("N20", "TAINT", false, 0.10)
        );

        for (double threshold : List.of(0.50, 0.60, 0.70, 0.80)) {
            Metrics m = evaluate(cases, threshold);
            System.out.printf(
                Locale.ROOT,
                "T=%.2f TP=%d FP=%d FN=%d TN=%d P=%.2f R=%.2f F1=%.2f%n",
                threshold, m.tp(), m.fp(), m.fn(), m.tn(),
                m.precision(), m.recall(), m.f1()
            );
        }
    }
}
```

Expected output, rounded to two decimal places:

```text
T=0.50 TP=7 FP=6 FN=1 TN=6 P=0.54 R=0.88 F1=0.67
T=0.60 TP=7 FP=4 FN=1 TN=8 P=0.64 R=0.88 F1=0.74
T=0.70 TP=6 FP=3 FN=2 TN=9 P=0.67 R=0.75 F1=0.71
T=0.80 TP=4 FP=2 FN=4 TN=10 P=0.67 R=0.50 F1=0.57
```

Illustrative commands if saved in `ThresholdEvaluation.java` using JDK 17 or newer:

```bash
javac ThresholdEvaluation.java
java ThresholdEvaluation
```

**Do not run these commands on a real project just to claim the analyzer is right.** This is only an independent calculation over labeled data illustrating threshold-selection logic. In production, load scores, labels, and rule IDs from a **provenance-tracked dataset**, rather than hardcoding examples.

### 16.1. How to Extend the Evaluation Script

Before real project use, add:

- Data validation: valid scores, unique case IDs, explicit labels.
- Checking `UNDETERMINED` and excluding it from labeled stats.
- Stratification **by rule/severity/module**, not overall totals alone.
- Sampling weights if estimating population metrics.
- Case-by-case diffs between old and candidate configurations.
- Separate tracking for **bugs lacking candidate scores** to measure end-to-end recall.
- Provenance, completion, and evidence-retrieval checks.

No ML library is needed to complicate the code: the core is **quality labels and accurate metric definitions**.

## 17. Practical Java Examples: True Bugs, False Warnings, and Insufficient Evidence

A good corpus needs **semantic reasons** behind every label, not merely marking developer reactions.

### 17.1. Nullness True Positive: Concrete Witness

```java
static int length(String input) {
    String copy = input;
    return copy.length();
}
```

Calling `length(null)` sets `copy` to null and dereferencing throws NPE. If a rule warns of possible NPE at `copy.length()`, it is a **TP** for detecting null paths in an API accepting null input.

Labeling evidence includes the **witness input `null`**, trace `input → copy → length`, and parameter contract. If the contract mandates non-null yet callers violate it, decide whether the rule checks **callee safety**, **caller contract**, or both before labeling.

### 17.2. Nullness False Positive: Strong Local Guard

```java
static int safeLength(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

On every path reaching `text.length()`, local `text` is never reassigned after the guard and stays non-null. If the rule still reports NPE at that dereference, this is a **false positive candidate provable** from CFG and local values.

Never apply this conclusion mechanically to a **mutable field** re-read via a getter: the field could be mutated inside callbacks or other threads; "checked once" does not guarantee subsequent reads.

### 17.3. Resource False Positive: Ownership Transfer

```java
static java.io.InputStream openForCaller(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}
```

If the API contract states the **caller owns and must close the returned stream**, omitting `close()` inside the factory is **valid ownership transfer**, not automatically a resource leak. A checker unaware of transfer can warn falsely.

The label must include the **ownership contract**, return paths, and open-resource state. If the contract is unclear, mark `UNDETERMINED` instead of guessing.

### 17.4. Taint True Positive: External Input into SQL String

```java
static java.sql.ResultSet unsafe(
        java.sql.Connection connection, String external)
        throws java.sql.SQLException {

    String query = "SELECT id FROM users WHERE name = '" + external + "'";
    java.sql.Statement statement = connection.createStatement();
    return statement.executeQuery(query);
}
```

This is an **unsafe illustrative pattern**, and resource ownership of `Statement/ResultSet` is also unhandled. If `external` comes from an untrusted source, it can alter SQL syntax; an accurate taint rule reports a **TP** at the query sink.

Do not use this in production. To fix, use parameterized queries:

```java
static int countByName(
        java.sql.Connection connection, String external)
        throws java.sql.SQLException {

    String query = "SELECT id FROM users WHERE name = ?";
    int count = 0;

    try (java.sql.PreparedStatement statement =
            connection.prepareStatement(query)) {
        statement.setString(1, external);

        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                count++;
            }
        }
    }
    return count;
}
```

An analyzer that fails to distinguish `PreparedStatement.setString` from SQL string concatenation can report a **false positive** on the fixed example. Still, the conclusion must inspect the **exact sink, statement text, and parameter binding**.

### 17.5. "Unknown" Case: Unresolved Dynamic Callee

```java
interface Transformer {
    String transform(String input);
}

static String process(Transformer transformer, String external) {
    return transformer.transform(external);
}
```

Given only the interface with unknown implementations, you cannot conclude `transform` definitely sanitizes input or definitely passes input to a sink. Safety/defect labels depend on **implementations, call graph, and contracts**. That is why corpora need `UNDETERMINED` and recorded environment assumptions.

## 18. Comparing Two Thresholds on the Same Tool Version

To isolate the impact **of the threshold** from code or analyzer changes, hold constant:

1. **Commit/source and compiled bytecode artifacts**.
2. **Analyzer version, plugin versions, and ruleset**.
3. **JDK/compiler, classpath, source sets, and entry points**.
4. **Includes/excludes, timeouts, heap/config, and model summaries**.
5. **Baselines/suppressions and logical-issue grouping**.
6. **Labeled corpus version and label definitions**.

Then apply `T_old` and `T_candidate` to **the exact same case set** or run two controlled configurations, comparing displayed findings per case ID.

If you upgrade the analyzer version and alter the threshold at the same time, a disappearing finding **cannot be attributed solely** to the threshold: algorithm or call-graph changes could be responsible.

### 18.1. Building a Decision-Change Table

```text
case_id | gold_label | old_alert | new_alert | action
------------------------------------------------------
P05     | BUG        | true      | false     | LOST_TRUE_POSITIVE
P06     | BUG        | true      | false     | LOST_TRUE_POSITIVE
P07     | BUG        | true      | false     | LOST_TRUE_POSITIVE
N11     | NOT_BUG    | true      | false     | REMOVED_FALSE_POSITIVE
N12     | NOT_BUG    | true      | false     | REMOVED_FALSE_POSITIVE
```

This table shows reviewers **the exact affected findings**, rather than merely "warnings down 45%."

### 18.2. Incomplete Runs Must Not Count as Negative

If a rule timed out or a file was excluded in the new run:

```text
case_id = P05
old = alert
new = no finding
analysis_status = TIMED_OUT
```

Never automatically assign `new_alert=false` as a threshold-filtered negative. The proper status is **insufficient result to compare**, and the quality gate must record incomplete execution.

## 19. Cost-Driven Policy Selection Without Blind Trade-Offs

A team might model hypothetical loss:

\[
L(T)=C_{\mathrm{FP}}\cdot FP(T)+C_{\mathrm{FN}}\cdot FN(T),
\]

where `C_FP` is average cost of investigating one FP and `C_FN` is cost of missing one real bug. This formula **merely illustrates the decision**, not replacing real risk assessment.

### 19.1. Example Calculation

From the 20-case table:

- `T=0.60`: `FP=4, FN=1`.
- `T=0.80`: `FP=2, FN=4`.

Assuming `C_FP=1` and `C_FN=10` (symbolic cost units):

\[
\begin{aligned}
L(0.60)&=4\cdot1+1\cdot10=14,\\
L(0.80)&=2\cdot1+4\cdot10=42.
\end{aligned}
\]

Under these assumptions, `T=0.80` performs worse despite fewer alerts.

**There is no single `C_FN` across an entire project.** SQL injection on an admin endpoint, a resource leak in an internal batch job, and a style warning have vastly different impacts. Real cost models must stratify by **rule/severity/attack surface** and document estimation methods.

### 19.2. Guardrail Constraints Before Optimizing

Instead of optimizing one average metric, policy can mandate:

- **Zero added FNs** on verified critical security rule samples.
- Recall on a key holdout set must meet an approved **minimum floor**, with uncertainty reported.
- Triage volume must fit within the review team's budget.
- Zero regression in **execution coverage** or source/bytecode scope.
- Important `UNDETERMINED` findings must still be routed for review rather than auto-hidden.

These constraints separate "reducing noise" from "reducing risk visibility."

## 20. You Do Not Always Need a Project-Wide Threshold Change: Safer Noise-Reduction Options

If the main problem is a few overly conservative rules, raising a global threshold is a blunt tool. Address **root causes** first:

| FP Cause | Actions to Try First |
|---|---|
| Guard lost across branches | Enable controlled path sensitivity; improve rule/model |
| Missing annotations/contracts | Add valid `@Nullable`/`@NonNull`, ownership, or summaries |
| Overly broad alias merging | Improve points-to/field sensitivity on target rules |
| Reflection/DI missing models | Provide entry points, classpath, or supported configs |
| Recurring historical finding group | Baseline with owner and review deadline, without hiding new findings |
| Style rule ill-suited to project | Adjust configuration **for that specific rule** per coding standards |
| Duplicate warnings for one bug | Deduplicate/group by logical issue, rather than dropping all signals |
| CI should block only severe bugs | Separate **display**, **triage**, and **merge gates** by policy |

Adding annotations or suppressions solely to lower alert counts can make the model unsound. Verify **actual code contracts** before feeding assumptions to the analyzer.

### 20.1. Configuration Layers Should Stay Independent

- **Detector scope:** which files/methods/rules actually run.
- **Detection threshold:** determines candidates or findings.
- **Presentation threshold:** which findings display in IDE/reports.
- **Gate threshold:** which findings block builds/merges/releases.
- **Suppression/baseline:** reviewed exceptions.

In some tools, these layers overlap or carry different names; verify exact behavior. Regardless, **hiding at presentation** differs from **skipping rule execution**. If you only want less IDE clutter, never accidentally disable CI security checks.

## 21. Validation Workflow Before Rolling Out Project-Wide Changes

A validation plan can be structured as follows.

### Phase A — Lock Goals and Non-Negotiable Guardrails

1. State the problem with numbers: "triage takes X hours/week," "Y FPs from rule Z."
2. Identify exact parameter `T` and its semantics.
3. Mark rules **forbidden from losing recall** under policy.
4. Lock evaluation units, success metrics, and `UNKNOWN` handling.
5. Separate mandatory quality gates from IDE presentation hints.

### Phase B — Build and Adjudicate the Labeled Corpus

1. Sample across rules/severities/modules/score buckets.
2. Include **unflagged** targets and verified defects to capture FN data.
3. Review independently, resolve disagreements, and store evidence.
4. Document sampling bias and under-sampled regions.
5. Separate validation and holdout sets; avoid reusing holdouts across endless tweaks.

### Phase C — Offline Evaluation

1. Run or collect scores from **one complete analysis run** on exact inputs.
2. Test a fixed set of candidate thresholds.
3. Build confusion matrices overall and **for each critical group**.
4. List every **lost true positive**, especially high-impact findings.
5. Check uncertainty, cost, alert volume, and triage load.
6. Verify the choice once on holdout and report inconclusive cases.

### Phase D — Controlled Rollout

1. Enable **shadow mode**: the candidate threshold writes a secondary report without altering the official gate.
2. Diff actual findings between old and candidate policies on the same commit.
3. Sample newly hidden findings and high-noise modules for review.
4. Check CPU, timeouts, skipped units, report provenance, and data integrity.
5. Halt rollout if guardrails fail or serious regressions appear.
6. Roll out broadly only with formal approval and a clear **rollback path**.

### Phase E — Post-Rollout Monitoring

- Monitor warning rates, reviewed counts, and precision of newly verified samples.
- Audit production bugs or manually found bugs missed by the analyzer.
- Monitor per rule/severity, avoiding project-wide averages alone.
- Alert when **tool/ruleset/classpath changes** shift score distributions.
- Periodically re-evaluate the corpus and assumptions; never assume thresholds stay valid forever.

## 22. Quality Gate for Threshold Changes

A threshold change should be reviewed as a **change to defect-detection capability**, not merely a UI tweak.

### 22.1. Three Core Outcomes

| Status | Conditions |
|---|---|
| **PASS** | Valid corpus and provenance; complete analysis; metrics and risk guardrails satisfy policy; approved |
| **REJECT/FAIL** | Candidate threshold drops critical true positives, breaches FN limits, or violates policy |
| **INCOMPLETE/UNKNOWN** | Missing labels, missing FN sampling, rule timeouts, skipped files, incomparable scores, mismatched report versions |

A 20-case example set is **insufficient** to approve a threshold change across all rules in millions of Java lines. It can suffice to **demonstrate clear trade-offs**, especially when raising thresholds drops confirmed real bugs.

### 22.2. Illustrative Gate Pseudocode

```text
function evaluateThresholdChange(oldRun, candidateRun, corpus, policy):
    if not sameCommitAndInputs(oldRun, candidateRun):
        return INCOMPLETE("Non-comparable runs")

    if not bothRunsCompleteForRequiredRules:
        return INCOMPLETE("Timeout, skip or missing rule execution")

    if not labelsAndEvidenceValid(corpus):
        return INCOMPLETE("Unadjudicated or invalid corpus")

    oldMetrics = confusionMatrix(corpus, oldRun)
    newMetrics = confusionMatrix(corpus, candidateRun)

    lostTruePositives = confirmedBugCasesWhere(
        oldRun.alert == true && candidateRun.alert == false
    )

    if anyCritical(lostTruePositives):
        return REJECT("Critical true positive would disappear")

    if violatesPerRuleRecallOrCostConstraints(newMetrics, policy):
        return REJECT("Threshold violates approved guardrails")

    if not enoughRepresentativeEvidence(newMetrics, policy):
        return INCOMPLETE("Sample size or FN evidence insufficient")

    return PASS("Validated threshold candidate for declared scope")
```

This is **design pseudocode**, not an API of any specific Java analyzer. If a tool changes the **candidate set** based on threshold, you cannot merely filter one fixed score file: run each config separately and evaluate **end-to-end** with full scope.

## 23. Real-World Pitfalls and How to Spot Them

### 23.1. Changing Score Threshold While Also Disabling Rules

```text
Before:
    taintRule = enabled
    threshold = 0.60

After:
    taintRule = disabled
    threshold = 0.80
```

This **is not an isolated threshold experiment**. Any FN/FP comparison must record rule changes; keep rule enablement fixed during threshold trials.

### 23.2. Counting Hidden Warnings Without Counting Lost Bugs

```text
Reported warnings: 500 -> 200
Review time:        30h -> 12h
```

That is an operational signal, yet incomplete. You need to know how many of the 300 hidden warnings are `CONFIRMED_BUG`, especially in security rules or critical data-handling paths.

### 23.3. One Reviewer Self-Confirming All Labels

Once someone favors `0.80`, they may subconsciously judge warnings below `0.80` as "unimportant." Use independent review, clear rubrics, and disagreement resolution.

### 23.4. Merging `UNDETERMINED` into Negatives

If 30 trace-lacking cases are marked "false positive" because they haven't reproduced, precision is skewed and rewards hiding alerts. **Unknown is neither TN nor FP** until sufficient evidence confirms it.

### 23.5. Corpus Drawn Only from Small Test Code

A small collection of toy snippets misses callbacks, Spring DI, reflection, concurrency, generated classes, and JNI in production. Include samples from real architectures, classpaths, and builds.

### 23.6. Failing to Verify Reports and Scope After Changes

If a threshold changes properly yet the analyzer task hits `NO-SOURCE`, parser errors, or excludes module `gateway`, zero findings mean nothing. Verify **expected units, analyzed units, rule status, version, and commit**.

### 23.7. Applying One Threshold Across All Severities

High/low scores reflect a signal; severity reflects impact if true. Never let a low confidence score automatically drop high-impact findings when policy requires reviewer inspection.

### 23.8. Iterating on the Holdout Until Numbers Look Good

Repeatedly adjusting thresholds after inspecting holdout bugs means the holdout **is no longer independent**. Refresh the evaluation set or treat it as validation, and report statistical caveats.

## 24. Practice Exercises

### Exercise 1 — Computing the Confusion Matrix

A corpus has `12` real bugs and `18` non-bugs. At threshold `T`, the tool flags `9` real bugs and `6` non-bugs. Compute `TP, FP, FN, TN`.

### Exercise 2 — Precision and Recall

Using Exercise 1's results, compute precision, recall, FPR, and F1. What happens to recall if raising the threshold drops three more real bugs, assuming no new bugs are detected?

### Exercise 3 — Raising Threshold from `0.60` to `0.80`

On the lesson's 20-case corpus, how many FPs vanish and how many TPs are lost? Why can you not declare "quality improved" solely from fewer warnings?

### Exercise 4 — Spotting Risk in One Rule Group

In the corpus, at `T=0.80`, what is taint recall? Propose a more cautious decision than applying `0.80` project-wide.

### Exercise 5 — Missing Candidate

A real bug passes through reflection, so the analyzer emits no finding and assigns no score. Does it appear as an FN in calculations based solely on the 20 `score+label` rows? How should evaluation design change?

### Exercise 6 — Unclear Label

A resource leak finding triggers on a method returning `InputStream`, where it is unclear whether caller or callee owns the stream. Can you immediately mark `CONFIRMED_NOT_BUG`? What evidence is needed?

### Exercise 7 — Sampling Bias

A corpus picks 50 real bugs and 50 false positives from developer-submitted complaint tickets. Can `75%` precision computed on that corpus be interpreted as production precision? Why or why not?

### Exercise 8 — Data Leakage

One root bug occurs at two near-identical call sites. One finding goes into the development set, the other into the holdout. What risk arises and how should you split?

### Exercise 9 — Score vs. Severity

A command injection warning has confidence `0.45` yet critical impact, whereas a naming warning has confidence `0.99` and low impact. How should triage prioritize them? Why not rely solely on one score threshold?

### Exercise 10 — Lost Due to Scope Config

After raising the threshold, the tool reports 0 findings in module `gateway`; logs show the task was `SKIPPED`. Can you conclude sub-threshold warnings were filtered accurately? What should the gate outcome be?

### Exercise 11 — Applying the Cost Formula

Given `C_FP=1`, `C_FN=10`, and data `T=0.60` having `FP=4,FN=1`; `T=0.80` having `FP=2,FN=4`. Compute the illustrative cost of each threshold and identify the lower-cost option under those assumptions.

### Exercise 12 — Designing an Evaluation Plan

You are tasked with reducing warnings in a Java monorepo with Spring, Gradle, and several heavy taint rules. List five required types of evidence to collect before proposing a project-wide threshold change.

### Exercise 13 — Suppression vs. Bug Fix

A finding disappears after adding a suppression annotation without changing code. Can you label it `RESOLVED_BUG` or count it as a TN in the corpus? What must be recorded?

### Exercise 14 — Rollout Policy

A small holdout shows precision edged up slightly, yet one confirmed SQL injection bug no longer alerts at the new threshold. Under a policy "do not lose critical TPs," is the decision `PASS`, `REJECT`, or `INCOMPLETE`? What if the two scans also differed in classpath?

### Suggested Answers

- **Exercise 1:** `TP=9`; `FP=6`; `FN=12-9=3`; `TN=18-6=12`.
- **Exercise 2:** Precision `9/15=60%`; recall `9/12=75%`; FPR `6/18≈33.33%`; F1 `18/(18+6+3)=18/27≈66.67%`. Losing 3 more TPs drops recall to `6/12=50%`.
- **Exercise 3:** Eliminates `2 FPs` (N11, N12) yet loses `3 TPs` (P05–P07); lower finding counts do not prove lower risk.
- **Exercise 4:** Taint recall `1/3≈33.33%`. Consider per-rule thresholds, keeping critical findings for review, improving summaries/models, and gathering more samples before deciding.
- **Exercise 5:** No. That is a pre-scoring end-to-end FN. You need an independent bug corpus, checks on cases producing no candidates, and pipeline-wide recall measurement.
- **Exercise 6:** No. Verify the ownership/transfer contract, exceptional paths, closing via callers/aliases/wrappers, and what scope the tool analyzed.
- **Exercise 7:** No. Self-submitted tickets bias toward annoying/prominent warnings; selection bias, prevalence shift, and missing unflagged bugs also invalidate direct extrapolation.
- **Exercise 8:** Leakage because both samples share information from the same bug. Split by logical issue/group, project, or time according to your deployment goal.
- **Exercise 9:** Triage high-risk warnings per policy despite low scores, while naming can be handled at style level. Impact and confidence are separate dimensions.
- **Exercise 10:** No. A skipped task provides no completion evidence. Gate status is `INCOMPLETE`; fix scope before comparing threshold results.
- **Exercise 11:** `L(0.60)=4+10=14`, `L(0.80)=2+40=42`. Under the assumed costs, `0.60` incurs lower loss.
- **Exercise 12:** Evidenced labeled corpus, unflagged/real-bug samples for FNs, stratification by rule/severity/module, analyzer/commit/classpath provenance, completion manifests, multi-threshold confusion matrices, holdout, and rollback policy.
- **Exercise 13:** No. Record `SUPPRESSED` with rationale, approver, and contract; suppression does not prove the bug is gone.
- **Exercise 14:** If comparison data is valid and a critical bug is confirmed lost, `REJECT` per policy. If mismatched classpaths invalidate the comparison, `INCOMPLETE` until equivalent runs are re-established.

## 25. Pre-Change Checklist for Project-Wide Thresholds

- [ ] Verified **what the threshold parameter actually means** for the exact tool/version; not confused with severity, confidence, or rule enablement.
- [ ] Corpus has a **clear unit of evaluation** and logical bug IDs to avoid double counting.
- [ ] Each label has a **rubric and evidence**; `UNDETERMINED` is reported separately.
- [ ] Samples represent **rules, severities, modules, score buckets, and code patterns**.
- [ ] Included checks for **unflagged bugs**, not merely reviewing displayed findings.
- [ ] Separated **threshold FNs** from **detector/scope/model FNs**.
- [ ] Reported `TP/FP/FN/TN`, precision, recall, FPR, F1, and **sample counts**.
- [ ] Produced a **lost true positives** table showing exact cases hidden by the change.
- [ ] Critical security rules and key entry points evaluated **separately**, not masked by averages.
- [ ] Scores not interpreted as probabilities without calibration checks.
- [ ] Checked **prevalence, sampling bias, data leakage, and uncertainty**.
- [ ] Both scans share **commit, JDK, artifacts, classpath, ruleset, tool version, scope**, or differences are controlled.
- [ ] Zero `SKIPPED`, `TIMED_OUT`, parse errors, missing dependencies, or stale reports affecting required rules.
- [ ] Compared both **finding count** and **finding quality**; not optimizing toward zero alerts alone.
- [ ] Tried **per-rule tuning, model fixes, grouping, and governed baselines** before altering global thresholds.
- [ ] Established **shadow run, rollback, post-rollout monitoring**, and change approvers.
- [ ] Quality gate supports **PASS/REJECT/INCOMPLETE**, never turning missing data into PASS.

## 26. Summary

**Alert thresholds are signal-management decisions, not fixes for bugs in code.** Raising thresholds can cut false positives yet also drop true positives, especially on hard rules such as taint, interprocedural nullness, or resource analysis.

To change thresholds reliably, start with an **independent, evidenced, labeled corpus stratified by risk groups**. Compute confusion matrices, compare precision/recall across thresholds, inspect the exact **real bugs that will stop alerting**, and measure false negatives across the **entire detection pipeline**, not merely the score filter. When sample sizes are small or purposively chosen, never extrapolate raw percentages into project-wide guarantees.

For Java, evaluation validity also depends on **CFG, data flow, points-to/aliasing, call graphs, contracts, source/bytecode, classpath, and completion status**. Before rolling out across IDEs, builds, or CI, compare thresholds on identical inputs and tools/rulesets, validate on holdouts, test in shadow mode, and prepare rollbacks. **Success is not "fewer warnings," but "verifiably reduced noise while preserving real-bug detection under approved policy."**
