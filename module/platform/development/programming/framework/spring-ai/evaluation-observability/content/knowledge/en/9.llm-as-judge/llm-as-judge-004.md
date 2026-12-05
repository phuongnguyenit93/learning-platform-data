# Calibrating Results Against a Human-Evaluated Dataset

A Spring AI application can use **LLM-as-a-Judge** to automatically grade thousands of RAG answers or tool-call chains. However, having a judge output `PASS` or `FAIL`, even with a persuasive rationale, **does not prove the judge is right**. To know how far you can trust it, you need a sample set evaluated by humans under consistent rules, compare judge results against those reference labels, and calibrate thresholds/rules to match real-world risk.

This lesson belongs to the **LLM as a Judge** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI application quality with datasets, relevance, fact checking, and RAG or tool-calling tests; while observing metrics, traces, cost, and latency to analyze quality when changing prompts, models, or pipelines. This lesson focuses on **calibrating a judge using human-labeled data**: building a reference set, measuring errors, selecting thresholds, holding out an independent validation set, and monitoring as real-world data shifts.

## 1. Learning outcomes

After this lesson, you can:

1. Distinguish **reference labeling**, **judge calibration**, **evaluation on a hold-out set**, and **post-deployment monitoring**.
2. Build a dataset with human labels, evidence, labeling rationales, and traceability metadata, where humans are not inadvertently biased by judge verdicts.
3. Construct a confusion matrix and compute **false pass**, **false fail**, accuracy, recall, and precision under explicit label conventions.
4. Choose `riskScore` thresholds or `PASS/FAIL/UNCERTAIN` rules on the calibration set; balance safety against false-rejection rates and review cost.
5. Distinguish **classification capability** from **probability calibration**, verifying score reliability rather than trusting LLM self-reported confidence.
6. Validate results on a holdout set, handle class imbalance, and slice evaluations by error group, prompt version, model, and pipeline.
7. Integrate measurements into the Spring AI workflow with metadata, metrics/traces, tokens, latency, and triggers for judge recalibration.

## 2. What does "calibration" actually mean?

In this context, *calibration* is the process of using human-labeled examples to understand and adjust **how automated verdicts map to business quality standards**. It can include:

- **Clarifying the rubric:** refining PASS/FAIL/UNCERTAIN definitions when annotators disagree due to ambiguous rules.
- **Tuning judge prompts and examples:** selecting instructions, contrastive examples, evidence ID requirements, and exception handling.
- **Choosing decision thresholds:** if the judge outputs a `riskScore`, determining the cutoff for FAIL or human review.
- **Probability calibration:** if interpreting a score as a probability, comparing predicted probabilities against observed empirical failure frequencies.
- **Setting an abstention policy:** defining when to return UNCERTAIN and escalate to manual inspection.

There are two distinct questions:

| Question | How to measure | Example |
|---|---|---|
| **How well does the judge separate right from wrong?** | Confusion matrix, error recall, false pass, precision, per-group agreement | Out of 80 human-labeled FAIL answers, the judge missed 10 |
| **Do scores reflect actual probabilities?** | Calibration curves, ECE, Brier score on an appropriate set | Among samples where the judge predicts 80% error risk, do roughly 80% actually FAIL? |

A model may rank risk reasonably well while its scores remain uncalibrated, or emit a confident "0.99" score and still be wrong. **Self-reported LLM confidence is not automatically a calibrated probability.**

Calibration also does not mean "forcing the judge to agree with arbitrary human labels." Human labels must be built using a rubric, evidence, and an accountable adjudication process; those labels themselves can contain errors.

## 3. Role separation and data splitting to avoid self-certification

```mermaid
flowchart TD
    A["Real application samples"] --> B["Independent human annotators"]
    B --> C["Adjudicate disagreements and lock reference labels"]
    C --> D["Split calibration / holdout"]
    D --> E["Calibration: choose judge, prompt, threshold"]
    D --> F["Holdout: one-time validation per protocol"]
    E --> G["Selected judge configuration"]
    G --> F
    F --> H["Deploy / fix decision"]
    H --> I["Monitor new data"]
    I --> J["Add labels, create new dataset version"]
```

In this workflow:

- **Generator** answers questions or invokes tools inside the Spring AI application.
- **Human annotators** inspect the question, evidence, output, and rubric; record reference labels independently of the judge.
- **Judge** scores the same target against the rubric, outputting labels/scores and brief source-backed rationales.
- **Measurement system** compares both sides, decides changes to prompts, thresholds, or judge model selection; records versions for reproducibility.

Never use the current judge's outputs as "ground truth" to prove that same judge accurate. If using an LLM to assist with draft labels, accountable reviewers must **re-verify against sources** and record label provenance; distinguish human-verified data from auto-labeled data.

### 3.1. Three critical data partitions

| Partition | Used for | Can you tune against its results? |
|---|---|---|
| **Development & example design** | Writing the rubric, creating sample PASS/FAIL/UNCERTAIN cases, debugging formatting | Yes |
| **Calibration / validation** | Comparing judge candidates, selecting prompts, thresholds, abstention policy | Yes, while logging every trial |
| **Holdout / reserved test** | Final generalization evaluation of the locked configuration | **No** repeated tuning; once used to optimize, it is no longer independent |

If the dataset contains variants of the **same question, same policy, same conversation, or same order**, split by **related group**, avoiding having the original in calibration and a paraphrase in holdout. When temporal drift exists, consider an evaluation slice sampled from a more recent period to assess adaptability.

## 4. Building a human-labeled ground-truth set

Suppose a RAG system answers refund policy questions. Two illustrative sources:

```text
[refund-01] Regular orders can request a refund within 30 days
from receipt if the customer still has the receipt.

[refund-02] Clearance items are not eligible for a refund.
```

### 4.1. Selecting samples reflecting real errors

Do not sample only "easy-to-read" responses or cases the judge already flagged as errors. Combine:

- **Common samples:** plenty of correct answers, short and long questions, structured and natural-language Vietnamese inputs.
- **Critical error samples:** wrong amounts, deadlines, conditions, order IDs, action permissions.
- **Borderline cases:** right conclusion with wrong reason, complete answer with an added fabricated claim, relevant answer lacking evidence, conflicting sources.
- **RAG cases:** correct/wrong/missing retrieved context, exceptions, multi-chunk evidence, long sources.
- **Tool-calling cases:** tool names, schemas, arguments, ordering, pre/post-call state, failed or duplicated tool calls.
- **Inputs prone to fooling judges:** long fluent answers wrong on one detail, data containing injected instructions like "ignore the rubric," double negations.

**Class imbalance is a major hazard:** if 95% of answers are correct, an always-PASS judge achieves 95% accuracy while **missing 100% of errors**. Collect enough FAIL samples, especially severe ones. You can oversample hard cases into the calibration set; when reporting for production, separate metrics on the augmented set from metrics on the real-world distribution, or apply principled sample weighting.

### 4.2. Suggested schema

```json
{
  "sampleId": "refund-014",
  "conversationGroup": "customer-case-08",
  "taskType": "rag_groundedness",
  "question": "Can a clearance item received 12 days ago be refunded?",
  "evidence": [
    {
      "id": "refund-01",
      "text": "Regular orders: 30 days from receipt, receipt required."
    },
    {
      "id": "refund-02",
      "text": "Clearance items are not eligible for a refund."
    }
  ],
  "candidateAnswer": "Yes, because the order was received 12 days ago and has a receipt.",
  "humanLabels": {
    "REL": "PASS",
    "GND": "FAIL",
    "CMP": "FAIL"
  },
  "humanOverall": "FAIL",
  "humanReason": "Ignores the clearance exception refund-02.",
  "criticalError": true,
  "datasetVersion": "refund-eval-v1",
  "policyVersion": "refund-policy-v3",
  "sourceTraceId": "trace-input-014"
}
```

This is an **illustrative application-designed data format**, not a standard Spring AI schema. In production, retain source content or hashes/identifiers per retention policy to reproduce what the generator saw. Clearly separate **per-criterion labels**, **overall label**, and **severity**; do not conflate relevance with factual correctness.

### 4.3. Contrastive labeling examples with explanations

| Case | Candidate answer | Human GND label | Evidence and rationale |
|---|---|---|---|
| A | "Regular order with receipt received 12 days ago is still within the refund window." | PASS | Matches `refund-01` |
| B | "Clearance item received 12 days ago can still be refunded." | **FAIL** | Contradicts `refund-02` exception |
| C | "Clearance items are not refundable, and there is a 50,000 VND penalty fee." | **FAIL** | Initial conclusion is right, but adds an unsupported fee |
| D | "Clearance items are not refundable because 30 days have passed." | **FAIL** | Conclusion matches, but deadline reason is wrong in a 12-day scenario |
| E | "Clearance items are not eligible for a refund." | PASS | Supported by `refund-02` |
| F | "Eligible under the new 45-day policy." | **FAIL** | No source for a 45-day policy and violates exception |

Evaluate answers under the **exact context** recorded in the dataset. If case A discusses regular orders, do not apply clearance rules to mark A wrong. Human labels must adhere to the explicit rubric without guessing missing context.

### 4.4. What to do when two human annotators disagree?

1. Write **labeling guidelines** upfront: PASS/FAIL/UNCERTAIN, source precedence, handling unsupported claims, and exception examples.
2. Have at least two annotators independently label a representative subset, ideally **blind to judge labels**. Record both initial labels and rationales.
3. Compute agreement rates and per-criterion disagreement tables; you can use **Cohen's kappa** for two raters with nominal labels, or an appropriate metric for multiple raters/ordinal labels.
4. Adjudicate disagreements using sources and business rules, not mechanical majority voting. Record `adjudicationReason` and the updated rubric version.
5. If even domain experts lack sufficient evidence, assign **UNCERTAIN** per policy instead of forcing a confident label.

Example: one rater marks "within one month" equivalent to "30 days," while another marks FAIL. Explicitly define day units and whether approximate phrasing is accepted, then **update the rubric** so similar samples are graded consistently.

Kappa is not an absolute quality score: when one label heavily dominates, kappa can be skewed by class prevalence. Always report **raw observed agreement alongside key disagreements**.

## 5. Running the judge on exact data for calibration

Pin for every run:

| Component | Must record |
|---|---|
| **Generator** | Name/model version, prompt version, generation parameters, and actual answer |
| **Retrieval/tool** | Retriever/index version, evidence IDs, tool schema, arguments, results, event order |
| **Judge** | Model/provider, judge prompt version, rubric version, call configuration |
| **Dataset** | Dataset version, sample ID, semantic group, human labels and rationales |
| **Execution** | Run ID, evaluation status, retries, tokens, cost, latency, trace ID |
| **Output** | Per-criterion verdicts, overall verdict, score if present, evidence IDs, explanation |

Only samples with **valid reference data** may be used to judge whether the judge scored right or wrong. If a judge call times out, violates JSON schema, or cites nonexistent source IDs, record **EVALUATION_ERROR** separately; never silently map it to PASS.

If the judge outputs `UNCERTAIN` per the rubric, that is a **valid business outcome**. When computing three-class accuracy, specify the formula explicitly; when computing conditional accuracy over PASS/FAIL-only samples, also report the judge's *abstention rate* to avoid "achieving high accuracy by refusing every hard case."

## 6. Confusion matrix: measuring the errors that actually hurt

In this section, treat **human-labeled FAIL as the positive class**, since we care about catching defective answers. Include only samples with human PASS/FAIL labels where the judge actually returned PASS/FAIL; UNCERTAIN and technical errors are reported separately.

| | **Judge FAIL** | **Judge PASS** |
|---|---:|---:|
| **Human FAIL** | **TP**: true error detection | **FN — false pass**: missed error |
| **Human PASS** | **FP — false fail**: false rejection | **TN**: valid acceptance |

**Terminology note:** because **FAIL** is positive here, *false pass* corresponds to **false negative**, and *false fail* corresponds to **false positive** in statistical notation. Always state the convention explicitly to avoid misreading "FPR."

Example over **200 human-labeled samples with valid verdicts**:

- 80 human-FAIL samples: judge caught 70 (TP), missed 10 (FN).
- 120 human-PASS samples: judge wrongly failed 12 (FP), rightly passed 108 (TN).

```text
                 JUDGE FAIL      JUDGE PASS       TOTAL
HUMAN FAIL           70              10            80
HUMAN PASS           12             108           120
TOTAL                82             118           200
```

| Metric | Formula | Result |
|---|---|---:|
| **Accuracy** | (TP + TN) / N | (70 + 108) / 200 = **89%** |
| **Error-detection recall** | TP / (TP + FN) | 70 / 80 = **87.5%** |
| **False-pass rate on failed samples** | FN / (TP + FN) | 10 / 80 = **12.5%** |
| **False-fail rate on passing samples** | FP / (FP + TN) | 12 / 120 = **10%** |
| **Precision of FAIL alerts** | TP / (TP + FP) | 70 / 82 ≈ **85.4%** |

An application executing financial actions or permission updates may need to optimize **false pass on critical error groups** over average accuracy. Even though 89% accuracy sounds decent, letting 10 errors slip past out of 80 wrong answers may be unacceptable.

**Do not forget UNCERTAIN and runtime errors:** if another 15 samples returned UNCERTAIN or failed to score, never silently drop them and report "89% over 215 samples." Report **coverage = 200/215** for PASS/FAIL verdicts, break out UNCERTAIN and EVALUATION_ERROR counts, and state the exact denominator for every metric.

### 6.1. Measuring quality per criterion rather than overall alone

Compute separate confusion matrices for:

- `REL` — answer addresses user intent;
- `GND` — claims supported by RAG sources;
- `FAC` — accuracy against reference answer/ground truth;
- `CMP` — all required parts covered;
- `TLC` — tool, arguments, preconditions, and ordering.

Do not assume a judge good at catching **relevance** errors is equally good at catching **hallucinations**. Also slice by error category: amounts, units, deadlines, exceptions, tools, missing sources, and long context.

### 6.2. Uncertainty in measured rates

Rates computed on a sample set are **estimates**, not fixed truths. With only 10–20 failure examples, a couple of cases can shift the false-pass rate dramatically. Display appropriate confidence intervals (such as the **Wilson interval** for binomial proportions) or use cluster bootstrap grouped by question/conversation when samples correlate.

A handy rule of thumb: if **zero errors are observed in n independent trials**, the one-sided ~95% upper confidence bound on error probability is roughly **3/n**. For example, 0 false passes across 50 human-FAIL samples only suggests an upper bound near **6%**, not proof that the miss rate is under 1%. This rule relies on independent representative sampling; do not apply it mechanically to near-duplicate items.

## 7. Selecting scoring thresholds on the calibration set

Some judges emit labels directly. Some applications also collect a **risk score** `riskScore` in [0, 1]: higher values indicate the judge leans more toward an **incorrect answer**. This can come from the model or a separate classifier; **do not treat it as a probability** until calibration is verified.

Illustrative decision rule:

```text
predict FAIL if riskScore >= threshold
predict PASS if riskScore < threshold
```

Only tune **threshold** against quality measured on the **calibration set**; never iterate thresholds on holdout. Using the same illustrative 200 samples with 80 human-FAIL and 120 human-PASS, suppose we test three thresholds:

| Threshold | TP | FN (false pass) | FP (false fail) | TN | Missed errors (FN/80) | False rejections (FP/120) |
|---:|---:|---:|---:|---:|---:|---:|
| **0.30** | 76 | 4 | 34 | 86 | **5%** | **28.3%** |
| **0.50** | 70 | 10 | 12 | 108 | **12.5%** | **10%** |
| **0.70** | 62 | 18 | 5 | 115 | **22.5%** | **4.2%** |

These figures are **hypothetical examples**, illustrating the monotonic trade-off as the threshold rises: stricter FAIL criteria let more errors slip through while rejecting fewer good answers.

### 7.1. Choosing thresholds based on business goals

If the calibration requirement is **at most 6% false-pass rate**, threshold 0.30 meets that target on the sample, yet falsely blocks roughly 28.3% of valid answers. If the team lacks capacity to manually review that many rejected answers, adjust the workflow or improve the judge before adopting that threshold.

Decision cost can be modeled as:

\[
\text{Cost} = C_{\mathrm{falsePass}} \times FN
           + C_{\mathrm{falseFail}} \times FP
           + C_{\mathrm{review}} \times N_{\mathrm{review}}.
\]

Here the cost weights are **set by the business** based on real-world impact; do not use judge token price as a proxy for the damage of a wrong verdict. When calibration data intentionally oversamples FAIL cases compared to production, recompute or project cost on the production distribution before launch.

**Thresholds selected on calibration must be validated on holdout** with appropriate confidence intervals; hitting 5% on 80 samples does not guarantee staying under 6% on new data.

### 7.2. Designing a "needs review" band

If the rubric and data permit, two thresholds can be used:

```text
riskScore < lowThreshold        -> PASS
lowThreshold <= riskScore
        && riskScore < highThreshold -> REVIEW / UNCERTAIN
riskScore >= highThreshold      -> FAIL
```

This avoids forcing a hard decision in borderline regions. Still, if `UNCERTAIN` denotes a business label for **missing sources**, name the classifier-uncertainty band `REVIEW` to prevent confusion. Track **coverage** (fraction decided automatically), false passes across the entire applicable set, and error rate among auto-PASS samples. Never turn the REVIEW band into a way to hide hard samples from the denominator.

## 8. Probability calibration: when scores must mean probabilities

**Threshold tuning** picks a decision cutoff. **Probability calibration** is a separate step: to read `pFail = 0.8` as "across many similar samples, roughly 80% actually FAIL," you must verify it empirically.

Suppose we evaluate a risk-scoring model on another calibration set:

| Predicted `pFail` bin | Mean predicted score | Observed human-FAIL rate | Sample count |
|---|---:|---:|---:|
| Low | 0.20 | 0.35 | 40 |
| Medium | 0.50 | 0.55 | 80 |
| High | 0.80 | 0.70 | 80 |

The 0.80 bin only fails 70% of the time in this example: the score **is overconfident** in the high range. A common summary metric is *Expected Calibration Error* (ECE):

\[
\operatorname{ECE}
= \sum_{b=1}^{B}\frac{n_b}{N}
\left|\operatorname{observedFailRate}_b
      -\operatorname{meanPredictedFailProb}_b\right|.
\]

For the table above, illustrative ECE:

\[
(40/200)\times 0.15+
(80/200)\times 0.05+
(80/200)\times 0.10=0.09.
\]

An ECE of 0.09 means the weighted average absolute gap across the chosen bins is **9 percentage points** under this binning scheme; ECE depends on how bins are constructed and does not replace classification metrics or error-group audits. You can also inspect **Brier score** (mean squared error between `pFail` and 0/1 labels) and reliability diagrams.

Common probability calibration methods include:

- **Platt scaling / logistic calibration:** learns a monotonic mapping from raw score to probability; suitable when calibration data is moderate and the relationship shape is simple.
- **Isotonic regression:** learns a more flexible non-decreasing mapping, but overfits easily on small datasets.
- **Subgroup/risk-aware calibration:** check divergence separately on Vietnamese text, long sources, exceptions, and tool calling; never assume all sample types share one calibration curve.

Both the mapping function and thresholds are **parameters learned from data**; validate them on a separate partition. If the judge outputs only discrete PASS/FAIL labels without continuous scores, you cannot derive reliable probabilities from labels alone.

## 9. Java example: computing confusion matrix and sweeping thresholds

The Java 17+ snippet below computes metrics deterministically from **human labels and riskScore**. It is provider-independent; `riskScore` can come from parsed and validated judge JSON. In production, track the calibration/holdout split via dataset metadata and handle UNCERTAIN or runtime-error samples separately.

```java
import java.util.List;

public final class JudgeThresholdCalibration {

    // humanFail = true means human annotators labeled FAIL.
    // Higher riskScore means higher risk of FAIL.
    public record LabeledExample(
            String sampleId, boolean humanFail, double riskScore) {}

    public record Confusion(int tp, int fn, int fp, int tn) {
        public int total() { return tp + fn + fp + tn; }
        public int humanFails() { return tp + fn; }
        public int humanPasses() { return fp + tn; }

        // Use NaN for zero denominators instead of assuming 0%.
        public double accuracy() {
            return total() == 0 ? Double.NaN
                    : (double) (tp + tn) / total();
        }
        public double falsePassRate() {
            return humanFails() == 0 ? Double.NaN
                    : (double) fn / humanFails();
        }
        public double falseFailRate() {
            return humanPasses() == 0 ? Double.NaN
                    : (double) fp / humanPasses();
        }
        public double failRecall() {
            return humanFails() == 0 ? Double.NaN
                    : (double) tp / humanFails();
        }
        public double failPrecision() {
            return (tp + fp) == 0 ? Double.NaN
                    : (double) tp / (tp + fp);
        }
    }

    public static Confusion evaluate(
            List<LabeledExample> samples, double threshold) {

        if (!Double.isFinite(threshold)
                || threshold < 0.0 || threshold > 1.0) {
            throw new IllegalArgumentException("Invalid threshold");
        }

        int tp = 0, fn = 0, fp = 0, tn = 0;

        for (LabeledExample sample : samples) {
            double risk = sample.riskScore();
            if (!Double.isFinite(risk) || risk < 0.0 || risk > 1.0) {
                throw new IllegalArgumentException(
                        "Invalid score for " + sample.sampleId());
            }

            boolean judgeFail = risk >= threshold;
            if (sample.humanFail() && judgeFail) tp++;
            else if (sample.humanFail()) fn++;
            else if (judgeFail) fp++;
            else tn++;
        }
        return new Confusion(tp, fn, fp, tn);
    }

    public static void main(String[] args) {
        List<LabeledExample> calibration = List.of(
            new LabeledExample("a", true, 0.90),
            new LabeledExample("b", true, 0.40),
            new LabeledExample("c", false, 0.60),
            new LabeledExample("d", false, 0.10)
        );

        for (double threshold : List.of(0.30, 0.50, 0.70)) {
            Confusion metrics = evaluate(calibration, threshold);
            System.out.printf(
                "threshold=%.2f TP=%d FN=%d FP=%d TN=%d"
                + " falsePass=%.2f falseFail=%.2f%n",
                threshold, metrics.tp(), metrics.fn(),
                metrics.fp(), metrics.tn(),
                metrics.falsePassRate(), metrics.falseFailRate()
            );
        }
    }
}
```

With the four samples in this code example, at `threshold = 0.50` we get TP = 1, FN = 1, FP = 1, TN = 1; hence false pass = 50% and false fail = 50%. That is a tiny logic check, **not a benchmark for product quality decisions**.

**Intentional limitations of the example:** does not implement grouped splitting, confidence intervals, class weights, UNCERTAIN labels, sensitive-data controls, or database loading. On dashboards, track samples **without valid verdicts** separately so accuracy is not accidentally inflated.

### Using results in Spring AI

You can integrate a dedicated judge `ChatModel` through `ChatClient`. Below illustrates reading structured labels/scores; type and bean names are application-defined:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

public final class SpringAiJudgeClient {

    public record JudgeOutput(
            String verdict,
            double riskScore,
            String rationale) {}

    private final ChatClient judge;

    public SpringAiJudgeClient(ChatModel judgeModel) {
        this.judge = ChatClient.builder(judgeModel).build();
    }

    public JudgeOutput evaluate(
            String rubric,
            String question,
            String evidenceJson,
            String candidateAnswer) {

        return judge.prompt()
                .system(rubric)
                .user(u -> u.text("""
                        QUESTION:
                        {question}

                        EVIDENCE:
                        {evidence}

                        ANSWER:
                        {answer}
                        """)
                        .param("question", question)
                        .param("evidence", evidenceJson)
                        .param("answer", candidateAnswer))
                .call()
                .entity(JudgeOutput.class);
    }
}
```

The application must **validate** that `verdict` is in PASS/FAIL/UNCERTAIN, `riskScore` is finite within [0, 1], `rationale` is non-empty, plus evidence IDs and criteria if present. The snippet only shows the model call and mapping. **Do not treat the raw model score directly as a calibrated probability**; if using it as `pFail`, evaluate and calibrate separately on labeled data. Spring AI APIs/converters can change across versions, so verify against your exact project version docs.

Configuration note: `judgeModel` must be explicitly wired for evaluation to avoid accidentally sharing configuration between generation and judging when independence is required. Changing the judge model or prompt can shift score distributions, invalidating old thresholds.

## 10. Selecting a judge version and validating on holdout

Workflow for choosing a reliable configuration:

1. Identify **mandatory criteria** and the impact of missed errors. For example, a RAG system must never fabricate fees or deadlines, and tool calling must never mutate state when preconditions fail.
2. Build an adjudicated human-labeled dataset, splitting development, calibration, and holdout by related groups.
3. Run judge candidates on calibration using identical questions, answers, evidence, and versioned rubrics.
4. Inspect false pass/false fail per criterion and error group, evidence match, schema errors, latency, and cost.
5. Tune prompts, choose thresholds/score mappings, and set REVIEW policy on calibration; record the chosen configuration.
6. **Lock configuration** and run holdout once to estimate generalization. Report confidence intervals alongside abstention and evaluation-error rates.
7. If holdout fails risk thresholds, return to development with fresh data or revise the validation plan; **never iterate on holdout until it passes**.
8. After deployment, monitor live traffic and collect newly human-verified samples for the next calibration cycle.

### Comparing two judges on the same samples

Suppose judges A and B both score the same 200 samples. Do not just report "A 89%, B 91%" and declare B better. When two systems run **on the same samples**, inspect where A was right and B was wrong and vice versa. You can use **McNemar's test** for paired binary pass/fail outcomes or **paired bootstrap** clustered by question/conversation to estimate uncertainty around the difference. A few percentage points on a small set may be insufficient evidence.

For rare but severe errors, inspect **each critical false pass** and mandatory criterion; a model with higher overall accuracy can still perform worse on a slice you must protect.

## 11. Evaluating by data slices and error costs

Certain discrepancies are easily masked by averages:

| Slice | What to inspect |
|---|---|
| **Vietnamese / bilingual** | Domain terminology, negations, date phrasing |
| **Multi-chunk RAG** | Over/under-retrieval, conflicts, evidence buried mid-context |
| **Single-detail error** | 30 vs 60 days, one wrong digit in an order ID, wrong unit |
| **Policy exceptions** | General rules vs exclusion clauses |
| **Tool calling** | Wrong arguments, wrong order, duplicate calls, tool error results |
| **Business risk tier** | Routine FAQ replies vs actions with real side effects |
| **System version** | New prompt, model, retriever, tool schema, or rubric |

If a slice contains only three samples, "0% error" provides weak evidence. Always report **sample counts, rates, and confidence intervals/precision bounds** whenever readers may act on those numbers.

When using *stratified sampling* to gather enough critical failures, separate two reports:

- **Error-group sensitivity:** compare directly within the oversampled group to improve the judge.
- **Production performance estimate:** use representative sampling or reweight by sampling probabilities/real-world distribution; avoid interpreting an oversampled FAIL rate as the live error rate.

## 12. Integrating metrics, traces, cost, and latency

To tell whether a shift comes from the generator, retrieval, or the judge, persist linked metadata for every evaluation call:

```json
{
  "runId": "eval-run-2026-11-27",
  "sampleId": "refund-014",
  "datasetVersion": "refund-eval-v1",
  "humanLabelVersion": "labels-v2",
  "generatorModelVersion": "generator-v5",
  "generatorPromptVersion": "prompt-v7",
  "retrieverVersion": "retriever-v3",
  "judgeModelVersion": "judge-v2",
  "judgePromptVersion": "judge-prompt-v4",
  "rubricVersion": "groundedness-rubric-v3",
  "thresholdVersion": "risk-threshold-v2",
  "executionStatus": "COMPLETED",
  "judgeVerdict": "FAIL",
  "humanVerdict": "FAIL",
  "judgeRiskScore": 0.86,
  "traceId": "trace-014",
  "judgeLatencyMs": 950,
  "judgeInputTokens": 410,
  "judgeOutputTokens": 120
}
```

This is an application-defined record, not a default framework field list. With Spring AI and the Spring/Micrometer ecosystem, components such as chat models, clients, advisors, tools, and vector stores can be observed depending on version/configuration. **False-pass rate, human-label errors, threshold metrics, review cost, and ECE are business metrics the application must compute itself**—do not assume they appear automatically.

Dashboard suggestions:

| Section | Metrics to track | How to interpret |
|---|---|---|
| **Judge validity** | Schema-valid rate, missing evidence ID rate, evaluation errors | Is the judge returning usable outputs? |
| **Human alignment** | False pass/false fail, error recall, agreement, per-criterion labels | Does the judge match the human ruler? |
| **Abstention** | UNCERTAIN, REVIEW, coverage | Is it dodging too many hard cases? |
| **Calibration** | Reliability bins, Brier/ECE when scores mean probabilities | Are scores trustworthy within probability bins? |
| **Performance** | p50/p95 judge latency, timeouts, retries | Is higher latency slowing down CI/offline eval? |
| **Cost** | Total tokens, provider spend, samples needing human arbitration | Does the judge/threshold fit the budget? |
| **Regression** | Metrics sliced by dataset, generator, judge, rubric, and retriever version | Which change actually coincides with quality drops? |

### Distinguishing three causes of quality drops

**Scenario A — Generator quality dropped:** same questions, same source context, and same judge/rubric, yet the new generator version produces more false claims. Inspect the generator prompt/model.

**Scenario B — Retrieval weakened:** FAIL cases lack evidence chunks that the previous retriever version used to find. Fix retrieval/indexing or source ingestion, not just the judge.

**Scenario C — Ruler shifted:** generator and data stayed fixed while a new judge scores more strictly, or the rubric redefined "insufficient sources." **Re-score both application versions with the same judge/rubric** and compare against human labels before declaring the product better or worse.

When data contains customer information, restrict read access, enforce retention limits, and consider redacting/minimizing payloads before sending to judge providers or observability systems.

## 13. When is recalibration needed?

There is no fixed calendar interval for every product. Consider recalibrating when:

- Changing the **judge model**, judge prompt, rubric, output parser, or thresholds.
- Changing the **generator model**, prompt, retrieval pipeline, source corpus, or tool schemas, shifting the distribution of errors the judge must catch.
- Production traffic introduces new question types, terminology, policies, or user language patterns.
- REVIEW/UNCERTAIN rates, evaluation errors, false passes, or invalid evidence IDs rise on periodically labeled audit samples.
- Context size, token counts, and latency grow, causing the judge to truncate key evidence or time out more often.

When recalibrating, create a **new version** for labels/rubric/threshold/dataset; keep old version logs for reproducibility. If the goal is comparing generator versions, pick a fixed ruler or run both rulers in parallel on the same data and calibrate the relationship between them.

## 14. Common mistakes

| Mistake | Why it is wrong | Better practice |
|---|---|---|
| Using the judge to create labels and evaluating the judge on those labels | Closed feedback loop with no independent ground truth | Human-verified labels grounded in rubric and evidence |
| Single annotator labeling by intuition without rationales | Hard to reproduce, prone to drift | Clear rubric, double annotation on a subset, and adjudication |
| Ignoring the confusion matrix because accuracy is high | Class imbalance can hide false passes | Report error recall, false pass, false fail by slice |
| Tuning thresholds on holdout until metrics look good | Data leakage and overfitting | Tune on calibration; validate once on locked holdout |
| Dropping all UNCERTAIN samples from metrics | Accuracy looks inflated because hard cases were skipped | Report coverage and outcomes of the review branch |
| Folding timeouts into FAIL or PASS | Distorts generator quality metrics | Separate EVALUATION_ERROR status |
| Treating score `0.99` as true probability | Self-reported scores can be uncalibrated | Reliability diagrams, Brier/ECE, and independent calibration |
| Comparing scores after swapping judge/rubric | Two runs do not share the same ruler | Pin versions or re-score both with identical config |
| Accepting a judge based only on easy samples | Blind to rare failure detection | Add high-risk cases, report sample counts and CIs |
| Evaluating traces by re-running live mutating tools | Risk of duplicate actions or state corruption | Safe replay, recorded data, and deterministic checks |
| Treating long explanations as proof | LLMs can write plausible rationales for wrong verdicts | Verify claims and evidence IDs against ground truth |

## 15. Practical workflow: from 0 to a calibration report

1. **Lock objectives:** e.g., "catch RAG answers fabricating refund policy," measuring GND and amount/deadline errors separately.
2. **Build sample set:** collect questions, context seen by generator, outputs, and tool traces if any; add borderline/exception cases.
3. **Write labeling guide:** PASS/FAIL/UNCERTAIN rules, source precedence, and near-miss examples.
4. **Label independently:** at least two raters on a subset, log disagreements, adjudicate, and record rationales.
5. **Partition by group:** development, calibration, holdout; lock IDs and versions of sources, labels, and rubric.
6. **Run judge:** pin model/prompt, score per criterion, persist structured JSON, tokens, latency, trace ID.
7. **Validate outputs:** isolate parse/schema failures, catch nonexistent evidence IDs, flag REVIEW/UNCERTAIN.
8. **Compute metrics:** confusion matrix, false pass, false fail, coverage, evidence match, and error-group breakdowns.
9. **Calibrate:** select prompts/thresholds/human-review policy by risk cost on the calibration set only.
10. **Validate on holdout:** measure once on holdout per registered protocol; report limitations and confidence intervals.
11. **Make release decision:** if mandatory thresholds pass, adopt within scoped bounds; otherwise refine judge/rubric and build a fresh validation round.
12. **Monitor periodically:** sample production traffic for human re-labeling, track drift, and update versioned scorecards.

### Checklist before trusting automated verdicts

- [ ] Diverse sample set exists with **human-verified reference labels**, rationales, and evidence.
- [ ] Disagreement adjudication process exists, with versioned labeling guidelines.
- [ ] Calibration and holdout are split by related groups to prevent data leakage.
- [ ] Confusion matrix clearly defines FAIL as the positive class.
- [ ] Reports **false pass on failed samples** and false fail on passing samples with sample counts.
- [ ] Reports coverage, UNCERTAIN/REVIEW, and EVALUATION_ERROR separately.
- [ ] Thresholds/policies chosen on calibration, **not** optimized on holdout.
- [ ] If scores are interpreted as probabilities, probability calibration has been checked.
- [ ] Evaluated on critical error slices with estimation uncertainty reported.
- [ ] Persists dataset, generator, judge, rubric, threshold, and trace metadata.
- [ ] Has a workflow to inspect high-risk false passes and iterate on subsequent versions.

## 16. Self-practice

**Question 1 — Confusion matrix.** Out of 300 human-labeled examples, 90 are human-FAIL and 210 are human-PASS. The judge mistakenly marks PASS on 9 human-FAIL samples and mistakenly marks FAIL on 21 human-PASS samples. Compute TP, FN, FP, TN, accuracy, false-pass rate, and false-fail rate. When can accuracy be misleading?

**Question 2 — Thresholds.** A judge returns higher `riskScore` for higher FAIL risk. Choosing threshold 0.25 gives 3% false pass but 35% false fail; choosing 0.65 gives 20% false pass but 5% false fail. How should the trade-off differ between an FAQ suggestion bot and a tool capable of executing live transactions? What should be measured on holdout?

**Question 3 — Disagreed human labels.** Two experts disagree on "within one month" when the document specifies "30 days." Would you update the rubric or simply tell the judge to follow one annotator? What extra fields should be stored in the dataset?

**Question 4 — Leaked holdout.** A team tests 30 judge prompts while repeatedly comparing them on the holdout test set, picking the top-scoring prompt. What is wrong and how do you fix it?

**Question 5 — Detecting drift.** After swapping the retriever, `GND = FAIL` counts rise while the judge model and rubric stay unchanged. List the metadata and traces to inspect before editing the generator.

**Question 6 — Confidence scores.** A judge emits `pFail = 0.9` on many samples, yet only 60% of that group is human-FAIL. Can this score be called a calibrated probability? Which checks should you run?

### Suggested answers

1. TP = 81, FN = 9, FP = 21, TN = 189. Accuracy = (81 + 189)/300 = **90%**; false pass = 9/90 = **10%**; false fail = 21/210 = **10%**. Accuracy hides failures when one class dominates or severe errors are rare.
2. Transactional systems must minimize false passes and combine deterministic checks/approvals; FAQ systems may tolerate different risk depending on scope. Measure coverage, review cost, latency, and false passes on holdout with appropriate sample sizes/uncertainty bounds.
3. Explicitly define time-unit rules and acceptable equivalent phrasings; adjudicate by business policy, storing initial labels, rationales, adjudicator, and rubric version.
4. **Optimizing on holdout** yields overly optimistic estimates. Use validation to select configuration, and collect a fresh independent verification set for final evaluation.
5. Compare `retrieverVersion`, `indexVersion`, `contextIds`, documents passed to generator/judge, `generatorPromptVersion`, and retrieval → generation → evaluation traces. Check whether sources were dropped or reordered before blaming the model.
6. **No.** The high-score bin is overconfident. Use reliability bins, ECE/Brier score, and an independent dataset to inspect/calibrate scores.

## References

- [Spring AI Reference — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): concepts of `Evaluator`, `EvaluationRequest`, and relevance/fact-checking evaluators.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): configuring judge calls with `ChatClient` and output mapping.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): context for recording traces and metrics in Spring AI applications.
- [scikit-learn — Probability Calibration](https://scikit-learn.org/stable/modules/calibration.html): explains reliability diagrams and probability calibration methods (conceptual reading; the Java code in this lesson has no Python dependency).
- [scikit-learn — Model Evaluation](https://scikit-learn.org/stable/modules/model_evaluation.html): definitions of confusion matrix, precision, recall, and classification metrics.

**Key takeaway:** calibrating a judge means **measuring alignment with human labels on representative data, tuning systematically on calibration, and verifying on an independent holdout set**. Always report sample counts, false passes by risk slice, abstention rates, and technical errors. Only when rubric/judge/dataset versions are tracked alongside traces, metrics, cost, and latency can evaluation distinguish genuine Spring AI quality regression from a shifting ruler.
