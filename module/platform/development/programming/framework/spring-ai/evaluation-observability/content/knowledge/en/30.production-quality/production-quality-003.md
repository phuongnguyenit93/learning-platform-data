# Production Quality: Detecting Query Distribution and Quality Drift Over Time

## 1. Why Monitor Changes Over Time?

A Spring AI application can pass benchmarks at release time and still degrade gradually after entering production. Users start asking about new topics, language or phrasing changes, the RAG corpus is updated, downstream tools change contracts, the model provider switches revisions, or traffic shifts toward a different mix of tasks.

If you monitor only HTTP status and latency, the system may appear completely healthy while responses become less relevant or ungrounded. Conversely, a drop in evaluator scores does not necessarily mean the model worsened: the query distribution may have grown harder, the user cohort may have shifted, or a new retrieval index may be returning different context.

**Drift monitoring** tracks these shifts over time, identifies which layer changed, and checks whether the change coincides with a drop in quality.

This lesson belongs to the **Production Quality** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI applications using datasets, relevance criteria, fact checking, and RAG/tool calling tests; it also measures metrics, traces, cost, and latency to isolate root causes of regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Distinguish data drift, concept drift, prediction drift, retrieval drift, and quality drift.
- Build baselines by time window, cohort, and pipeline version.
- Track changes in intent, language, query length, embeddings, and retrieval context.
- Select statistical tests suited to numerical, categorical, and vector data.
- Distinguish statistically significant changes from product-meaningful changes.
- Track delayed quality labels from evaluators, human review, and user feedback.
- Use confidence intervals, EWMA, CUSUM, and change-point analysis to spot trends.
- Connect drift signals with Spring AI observations, metrics, traces, and evaluation datasets.
- Design alerts, triage workflows, canaries, and evidence-backed rollbacks.

## 2. What Is Drift? Not Every Change Is a Bug

Drift is a change over time in data distributions, the relationship between inputs and expected outcomes, or output behavior. You must identify **which quantity is changing** before choosing a detector.

### 2.1. Data Drift — Input Distribution Changes

Data drift occurs when the distribution of queries or input features shifts:

- The share of billing questions rises while onboarding questions drop.
- Users shift from English to Vietnamese.
- Queries become longer, with more conditions or more entities.
- The proportion of questions with attachments, tables, or code increases.
- New vocabulary and topics emerge.
- A new traffic channel brings in a different user cohort.

Data drift alone does not prove quality has dropped. The model might handle the new distribution well, or it might encounter tasks absent from your benchmarks.

### 2.2. Concept Drift — Relationship Between Input and Expected Outcome Changes

Concept drift occurs when the relationship between input features `X` and desired labels/outcomes `Y` changes:

\[
P_t(Y \mid X) \ne P_{t+1}(Y \mid X)
\]

For example: a refund policy changes, so the correct answer to the same question now depends on the policy version. A workflow that previously required tool A now requires additional verification via tool B.

Concept drift usually requires ground truth or adjudicated labels to confirm. Looking solely at input distributions is not enough to conclude concept drift.

### 2.3. Prediction Drift — Output Distribution Changes

Prediction drift is a shift in the distribution of responses or model behavior:

- Refusal rate increases.
- Tool-call rate rises or drops abnormally.
- Response length shifts sharply.
- Truncated finish-reason rate increases.
- Empty or schema-invalid output rate rises.
- Evaluator-assigned confidence or scores shift.

Prediction drift can be a reasonable response to new inputs, or it can stem from a model, prompt, or provider change.

### 2.4. Retrieval Drift — RAG Evidence Changes

In RAG, the same query can receive different context over time because:

- Documents are added, edited, or deleted in the corpus.
- The index is rebuilt with a different embedding model or chunking strategy.
- The retriever, `topK`, filters, or reranker are updated.
- Newer documents score higher than older documents.
- Access permissions or tenant filters change.

Retrieval drift can lower relevance or fact-check scores even when the model and prompt stay unchanged.

### 2.5. Quality Drift — Observed Quality Changes

Quality drift is a change in product-meaningful outcomes:

- Relevance pass rate declines.
- Fact-check pass rate declines.
- Human-reviewed defect rate rises.
- Tool task completion drops.
- Negative user feedback increases.
- Citation coverage or retrieval evidence sufficiency drops.

This is the signal closest to product goals, yet labels often arrive late, are incomplete, or carry selection bias.

### 2.6. Pipeline/Configuration Drift

An intentional change to a prompt, model, policy, retriever, or tool schema also changes distributions and metrics. This is not necessarily natural drift; it is a **configuration change** that must be recorded so its effects can be isolated.

### 2.7. Label Shift and Covariate Shift

Two common statistical terms describe data drift more precisely:

- **Covariate shift:** the input distribution \(P(X)\) changes while the target relationship \(P(Y\mid X)\) is assumed stable.
- **Label shift:** the label distribution \(P(Y)\) changes while the conditional input distribution \(P(X\mid Y)\) is assumed stable.

In AI applications, a shift in intent or task family proportions can resemble label shift when that taxonomy acts as the label assigned to inputs. Clearly specify which variable is the input feature and which is the label; do not use these two terms interchangeably for every kind of drift.

| Change Type | Tracked Quantity | Diagnostic Question |
| --- | --- | --- |
| Data drift | Distribution of queries/input features | How are user questions differing from before? |
| Concept drift | Relationship between input and ground truth | Have correctness criteria or business rules changed? |
| Prediction drift | Distribution of outputs/model behavior | How is the model answering or calling tools differently? |
| Retrieval drift | Context, sources, ranks, scores | Has the evidence injected into prompts changed? |
| Quality drift | Relevance, factuality, task success | Is actual quality degrading? |
| Configuration drift | Prompt/model/index/tool versions | Did a deployment change coincide with this shift? |

Do not collapse everything into a single metric named `drift`. Every detector must specify the feature, reference window, current window, cohort, and policy version.

## 3. Distinguishing Traffic Mix Shifts from Quality Degradation

Suppose last month's traffic consisted of 80% simple questions and 20% questions requiring RAG. This month the split shifted to 40% and 60%. If the RAG group has a lower relevance score, the overall score may drop even though quality inside each group did not change.

This is the **task mix shift** problem and can produce Simpson's paradox.

Illustrative example:

| Cohort | Last Month: Traffic Share | Last Month: Pass Rate | This Month: Traffic Share | This Month: Pass Rate |
| --- | ---: | ---: | ---: | ---: |
| Direct chat | 80% | 95% | 40% | 95% |
| RAG | 20% | 80% | 60% | 80% |
| Overall | 100% | 92% | 100% | 86% |

The overall pass rate fell from 92% to 86%, yet each cohort maintained identical quality. The change came purely from cohort weights.

Therefore, dashboards must show all three:

1. Traffic distribution across cohorts.
2. Quality score within each cohort.
3. Overall score adjusted for population mix when needed.

One comparison method holds cohort weights fixed to the baseline:

\[
Q_t^{standardized} = \sum_{g=1}^{G} w_g^{baseline} Q_{g,t}
\]

Where \(Q_{g,t}\) is the quality of cohort `g` at time `t` and \(w_g^{baseline}\) is the cohort share during the reference period. This is the task-mix-standardized score, separating traffic mix shifts from within-group changes.

Never look solely at the standardized score. Present both raw overall scores and per-cohort scores so you do not hide the fact that live traffic is shifting toward harder task groups.

## 4. Designing Baselines and Time Windows

A drift detector is only meaningful when you know which reference current data is being compared against.

### 4.1. Fixed Baseline

A fixed baseline is the distribution from a reference period, such as 14 days after a release was verified as stable.

Advantages:

- Easy long-term comparison.
- Detects cumulative drift.
- Keeps the evaluation benchmark consistent over months.

Limitations:

- Can become stale as the product and users evolve legitimately.
- Seasonality or campaigns can trigger recurring drift alerts.

### 4.2. Rolling Baseline

A rolling baseline is the most recent prior window, such as 7 or 28 days immediately preceding the current window.

Advantages:

- Closely tracks recent traffic.
- Spots short-term shifts.

Limitations:

- Can gradually absorb slow drift and treat a degraded state as normal.
- A prolonged incident can contaminate the baseline.

### 4.3. Dual Baseline

In production, you can use both simultaneously:

- A fixed release baseline to preserve a long-term anchor.
- A rolling baseline to spot recent fluctuations.
- An optional seasonal baseline to compare matching days of the week or seasons.

If current differs from rolling yet stays close to fixed, it may be a recent fluctuation. If current steadily diverges from both, investigate a long-term shift.

### 4.4. Choosing Windows by Traffic and Seasonality

Do not pick a window solely for convenience. Consider:

- Minimum volume required for statistical stability.
- Hourly, day-of-week, month-end, or seasonal cycles.
- How long labels take to arrive.
- Product pace of change.
- Ingestion latency and late-arriving events.

For example, a B2B product with low weekend traffic should not compare Monday against Sunday. Compare matching weekdays or use a longer rolling window.

### 4.5. Record Time Windows and Versions Explicitly

Each drift result should record:

- Reference window start/end.
- Current window start/end.
- Timezone and event-time definition.
- Ingestion watermark or completeness status.
- Prompt/model/retriever/index/tool versions.
- Detector name, parameters, and version.
- Cohort dimensions.
- Sample count and missing-data rate.

If the pipeline has late-arriving events, do not compare an incomplete current window against a complete baseline. Mark the result provisional or wait for the watermark before drawing conclusions.

## 5. Which Features Should You Monitor?

You do not need to store raw prompts to measure every shift. You can emit feature summaries at processing time using a versioned, privacy-reviewed schema.

### 5.1. Input/Query Features

Useful features:

| Feature | Example Representation | What It Detects |
| --- | --- | --- |
| Language | language code | Language mix shift |
| Intent/task family | bounded enum | Demand shift |
| Input length | token count or character bucket | Unusually long or short queries |
| Message count | turns in context | More complex conversations |
| Entity count | number of recognized entities | Multi-entity questions |
| Attachment type | enum: PDF, image, CSV, none | Modality shift |
| Code/table presence | boolean or bounded category | More code or tabular content |
| Query embedding | vector or secure reference | Topic/semantic distribution shift |
| OOD score | score from versioned detector | Inputs far from known distribution |

Never use raw prompts, person names, emails, or customer IDs as feature labels or metric dimensions.

### 5.2. RAG Features

Monitor:

- Retrieval result count.
- Effective `topK` and chunk count after filtering.
- Top-1 score, score distribution, and score gap.
- Empty retrieval rate.
- Document source/type and freshness buckets.
- Evidence rank distribution.
- Reranker score and version.
- Context token count.
- Proportion of answer claims with citations/evidence.
- Rate of missing sources or version mismatches.

Similarity scores are not relevance probabilities. Do not compare raw scores across two different embedding models or index versions without calibration.

### 5.3. Output/Runtime Features

You can track:

- Response token count and character length.
- Refusal/filtered rate.
- Finish reason category.
- JSON/schema validation outcomes.
- Tool-call rate and tool error rate.
- Retry count.
- Latency, TTFT, and stream duration.
- Input/output usage together with usage coverage status.
- Estimated cost by role.

These features detect behavioral shifts, though they do not replace content evaluation.

### 5.4. Quality Labels

Create separate outcome fields:

- Relevance pass/fail or score.
- Fact-check pass/fail/inconclusive.
- Groundedness/citation coverage.
- Tool task completion.
- Human reviewer verdict.
- User feedback reason.
- Business outcome, if available.

Store the evaluator model, rubric version, human review status, and label timestamp. Never merge evaluator outputs and user feedback into a single label.

## 6. Measuring Drift in Categorical Features

For categorical features like language, task family, attachment type, or finish reason, begin by comparing category proportions.

Example:

| Intent | Reference | Current | Delta |
| --- | ---: | ---: | ---: |
| BILLING | 35% | 52% | +17 pp |
| ACCOUNT | 30% | 22% | -8 pp |
| TECHNICAL | 25% | 18% | -7 pp |
| OTHER | 10% | 8% | -2 pp |

This describes the shift; it does not yet say whether the shift is harmful.

### 6.1. Chi-Square Test

The chi-square test of independence/homogeneity checks whether category distributions across two windows differ significantly.

\[
\chi^2 = \sum_i \frac{(O_i-E_i)^2}{E_i}
\]

Where \(O_i\) are observed counts and \(E_i\) are expected counts under the null hypothesis of an unchanged distribution; for comparing two windows, index `i` ranges over cells of the window × category contingency table.

Notes:

- Use counts, not rounded percentages.
- Check expected cell counts; very rare categories may need justified grouping or exact/Monte Carlo methods.
- If many requests come from the same user or session, observations may not be independent.
- At very high volume, even tiny differences can yield low p-values.

### 6.2. Population Stability Index (PSI)

PSI measures proportion shifts across bins or categories:

\[
PSI = \sum_i (P_i-Q_i)\ln\left(\frac{P_i}{Q_i}\right)
\]

Where `P` is the reference proportion and `Q` is the current proportion.

PSI is commonly used with binned numerical features or categories. Some teams use 0.1 and 0.25 as reference marks for minor/major shifts, but these are **not universal thresholds**. Calibrate against each feature, volume, baseline, and real-world impact.

If a bin has proportion 0, the log ratio becomes undefined. Use a clearly defined smoothing/pseudocount and record it in the detector configuration; never silently replace zero with an arbitrary number.

### 6.3. Jensen-Shannon Divergence

Jensen-Shannon divergence compares two probability distributions, is symmetric, and produces bounded values when using an appropriate log base:

\[
JSD(P,Q) =
\frac{1}{2}D_{KL}(P\|M) +
\frac{1}{2}D_{KL}(Q\|M)
\]

with \(M=(P+Q)/2\).

JSD is useful for comparing categorical distributions. Use the exact same taxonomy and handling for new/unknown categories between reference and current.

### 6.4. Do Not Report Only a p-Value or a Single Drift Score

Reports should include:

- Reference and current proportions.
- Absolute percentage-point delta.
- Relative change.
- Sample count.
- Drift score and test version.
- Confidence interval or uncertainty where appropriate.
- Associated business impact/cohort.

A category rising from 0.01% to 0.02% is a 100% relative increase but only a 0.01 percentage-point shift. Looking only at relative change triggers unnecessary alarms.

## 7. Measuring Drift in Numerical Features

For input length, context tokens, latency, retrieval score, or response length, several methods apply.

### 7.1. Kolmogorov-Smirnov Test

The KS test compares the empirical cumulative distribution functions of two continuous samples:

\[
D = \sup_x |F_{reference}(x)-F_{current}(x)|
\]

The larger `D`, the more the two empirical distributions differ. The KS test works well for continuous features with sufficient resolution; exercise caution with discrete data containing many ties, dependent observations, and very large sample sizes.

### 7.2. Wasserstein Distance

Wasserstein distance measures the cost of transforming one distribution into another. For one-dimensional distributions, it reflects the shift distance in the feature's native units.

Advantage: interpretable in original units. For example, Wasserstein distance on query length is expressed in tokens. However, you must normalize or set thresholds per feature; do not compare distances in milliseconds directly with token counts.

### 7.3. Quantile Shift

Comparing the median, P75, P90, and P99 is often intuitive for operations:

- Input query P90 increased from 60 to 110 tokens.
- Retrieval context P95 increased from 2,000 to 3,500 tokens.
- Latency P95 increased from 1.8s to 3.1s.
- Response length P50 dropped from 220 to 90 tokens.

Quantile shifts expose tail behavior that averages can hide.

### 7.4. Zero, Missing, and Outlier Rates

Track separately:

- Null/missing rate.
- Zero rate.
- Clipped/capped values.
- Invalid numeric values.
- Outlier rate per versioned rules.

Missingness itself can be drift. For instance, a new provider stops returning token usage; a drop in token counters may reflect a metadata coverage change rather than the model consuming fewer tokens.

## 8. Tracking Semantic Drift with Embeddings

Intent taxonomies may lag behind emerging topics. Embeddings represent queries semantically so query groups can be compared.

Several approaches:

1. **Centroid shift:** measure the distance between the mean reference vector and mean current vector.
2. **Cluster share:** hold clustering models/centroids fixed and measure the share of traffic falling into each cluster.
3. **Nearest-neighbor distance:** monitor distances to a reference set or known prototypes.
4. **MMD:** compare two vector distributions via kernel-based maximum mean discrepancy.
5. **Human topic review:** sample clusters or outliers to name emerging topics.

### 8.1. Keep the Embedding Space Stable

Never compare embeddings generated by two different embedding models as if they lived in the same coordinate space. Changing the embedding model, dimensions, normalization, or preprocessing can change drift scores solely due to representation changes.

To compare over time:

- Keep the same embedding model/version across a reference series.
- Record the model version and preprocessing version.
- When upgrading models, run shadow embeddings on a traffic slice or perform controlled baseline re-embedding.
- Establish a new baseline after verifying the new model representation.
- Never mix vectors from two different embedding spaces inside one detector.

### 8.2. Semantic Drift Does Not Equal Model Quality Drift

A new cluster may simply reflect a newly trending topic. Inspect redacted sample queries, identify the task family, and evaluate quality on that cohort. Only when the new semantic cluster shows low relevance or fact-check scores do you have evidence warranting priority investigation.

## 9. Retrieval Drift in RAG Pipelines

Retrieval can change even while input distributions hold steady. You should therefore test a representative fixed query set across each index/retriever version.

Suggested metrics:

| Metric | What It Detects |
| --- | --- |
| Retrieval count | Is the number of returned chunks dropping? |
| Empty retrieval rate | How many queries receive no context? |
| Top-1 score distribution | Is similarity shifting? |
| Top1-top2 score gap | Are top results well-separated? |
| Source distribution | Which document sources are rising/falling? |
| Document freshness | Is context stale or expired? |
| Recall@K on labeled set | Does the right evidence appear in top K? |
| Citation coverage | Are claims backed by sources? |
| Context length | Is the prompt receiving too little or too much context? |

### 9.1. Separate Corpus Changes from Retriever Changes

When retrieval scores drop, check sequentially:

1. Were documents added, edited, or deleted in the corpus?
2. Was the index rebuilt?
3. Did the embedding model or chunking change?
4. Did query rewriting change?
5. Did filters, tenant scope, `topK`, or the reranker change?
6. Did a tool or metadata source fail?

Record the corpus snapshot/version, index version, embedding model, retriever config, and reranker version. Recording only the retriever name makes reproducing old results very hard.

### 9.2. Replaying Fixed Queries

One way to isolate retrieval drift is running a fixed query set against both the reference index and the current index. Compare:

- Document/chunk IDs.
- Ranks and scores.
- Recall@K against ground-truth evidence.
- Context token counts.
- Empty retrieval rate.
- Latency.

This is a controlled replay evaluation; its results must be kept separate from production traffic mix metrics.

## 10. Measuring Quality Drift When Labels Arrive Late

Input drift can usually be computed as requests arrive. Quality labels arrive later:

- LLM judges run after the response.
- Human reviewers inspect hours or days later.
- User feedback exists only on a subset of traffic.
- Business outcomes are confirmed only after the workflow concludes.

Therefore, the current window requires **label completeness**. Comparing a fully labeled week against a recent day that has only 20% of its labels yields misleading conclusions.

### 10.1. Tracking Label Maturity

Store separate timestamps:

- Interaction completed time.
- Evaluator completed time.
- Human review time.
- User feedback received time.
- Business outcome time.

Compute the percentage of interactions labeled by age cohort, such as after 1 hour, 24 hours, and 7 days. Compare quality rates only at matching maturity horizons or adjust for censoring/delayed labels.

### 10.2. Wilson Confidence Interval for Pass Rates

Given `n` evaluated cases with `x` passing, the observed rate is \(\hat p=x/n\). The Wilson interval for confidence level `z` is:

\[
CI =
\frac{
\hat p+\frac{z^2}{2n}
\pm
z\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}
}{
1+\frac{z^2}{n}
}
\]

Confidence intervals prevent over-interpreting small samples. If you use stratified/risk samples with varying inclusion probabilities, use variance methods appropriate for the sampling design; do not apply the Wilson interval as if it were a simple random sample.

### 10.3. Keep Evaluator and Human Labels Separate

An LLM judge can shift across model or rubric versions. When an evaluator is upgraded, quality scores may shift because of the judge itself even if the answer model did not change.

Record the evaluator model, prompt/rubric version, and calibration status. For long-term comparisons, maintain a fixed human-reviewed calibration set to detect evaluator drift.

User feedback also carries selection bias. The negative rate among users who submitted feedback is not the defect rate across all traffic. Report feedback coverage, sampling design, and human adjudication.

## 11. Trend Monitoring and Change-Point Detection

A single snapshot comparing reference vs. current catches large shifts easily, yet can miss slow trends. Time-series detectors track gradual movement.

### 11.1. EWMA

Exponentially Weighted Moving Average smooths fluctuations:

\[
Z_t = \lambda X_t + (1-\lambda)Z_{t-1}
\]

Where `X_t` is the current value, `Z_t` is the EWMA, and `λ` lies in `(0, 1]`. Smaller `λ` yields a smoother trend line at the cost of slower reaction.

Use EWMA for pass rates, latency, or empty retrieval rates when the baseline is relatively stable. Choose `λ` and control limits using historical data rather than applying one default across all metrics.

### 11.2. CUSUM

CUSUM accumulates deviations from a target to detect small, persistent shifts:

\[
S_t = \max(0, S_{t-1} + X_t - \mu_0 - k)
\]

Where `μ0` is the baseline and `k` is the allowance/slack. Alert when `S_t` exceeds a calibrated threshold `h`.

If the metric is a defect rate or pass rate, use a variant suited to Bernoulli/binomial processes rather than mechanically applying a continuous-variable formula.

### 11.3. ADWIN — Adaptive Windowing

ADWIN maintains a variable-sized window of observations. The detector splits the window into sub-windows, compares their statistics, and drops the older sub-window once evidence of change emerges. This fits streams with unknown drift speeds without requiring a fixed window length for every regime.

ADWIN detects shifts only in the signal fed into it, usually a numeric value or aggregated outcome. If feeding relevance pass/fail, account for label delay and sample design; if feeding query length, the detector signals length shifts without concluding quality dropped. Confidence parameters and memory bounds must be calibrated on historical traffic.

### 11.4. Change-Point Detection

Change-point detectors locate the timestamp where a series' distribution or parameters changed. They help pinpoint shifts triggered after:

- A model/provider rollout.
- A prompt release.
- An index rebuild.
- A policy update.
- A traffic campaign.
- A business event.

A change point identifies *when* a shift occurred, not *why*. Cross-check against the deployment timeline and cohort metrics.

### 11.5. Many Detectors Produce Many False Alarms

If you monitor hundreds of features every hour, some detectors will trigger purely by chance. You must:

- Restrict tracking to product-meaningful features.
- Apply multiple-testing corrections or false discovery control.
- Combine statistical significance with effect size and sample count.
- Use persistence windows or hysteresis to avoid flapping alerts.
- Set severity by business impact and confidence.
- Corroborate an alert with related metrics before filing an incident.

## 12. Connecting Drift Monitoring to Spring AI

Spring AI Observability provides observations for `ChatClient`, `Advisor`, `ChatModel`, `EmbeddingModel`, and `VectorStore`. These observations tie together timing, provider/model metadata, and execution paths. However, Spring AI does not ship a complete drift detection system out of the box.

A practical pipeline can include:

~~~mermaid
flowchart TD
    APP["Spring AI application"] --> OBS["Micrometer observations / metrics"]
    APP --> FEATURES["Versioned feature envelope"]
    OBS --> TELEMETRY["OTel / metrics backend"]
    FEATURES --> STREAM["Event stream / feature store"]
    STREAM --> AGG["Window aggregation by cohort"]
    AGG --> DETECT["Drift and quality detectors"]
    DETECT --> ALERT["Dashboard / alert / incident"]
    DETECT --> REVIEW["Sample review / evaluator"]
    REVIEW --> DATASET["Versioned evaluation dataset"]
    DATASET --> REPLAY["Prompt / model / RAG replay"]
    REPLAY --> DECISION["Canary, rollback or accept"]
~~~

### 12.1. Metadata to Attach to Each Interaction

Create a feature envelope at the application layer, for example:

~~~java
public record InteractionFeatures(
        String interactionId,
        String taskFamily,
        String language,
        String provider,
        String modelFamily,
        String promptVersion,
        String retrieverVersion,
        String indexVersion,
        int inputTokenCount,
        int contextTokenCount,
        int outputTokenCount,
        boolean retrievalEmpty,
        boolean toolUsed,
        boolean toolFailed,
        String finishReasonCategory,
        String usageStatus) {
}
~~~

This example is an illustrative schema only. Values like `taskFamily` and `language` should be normalized to a bounded taxonomy; `interactionId` is solely for joining in the event store, never for metric labels.

Storing raw prompts is not required to track query length, language, or task family. Feature extraction must be versioned and evaluated for classification error; if the classifier changes, feature distributions can drift purely because the extractor changed.

### 12.2. Recording Metrics with Low-Cardinality Tags

You can use Micrometer to record feature distributions or outcome counters:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.DistributionSummary;

public final class InteractionMetrics {

    private final MeterRegistry registry;

    public InteractionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordInputLength(
            String taskFamily,
            String modelFamily,
            int tokenCount) {

        DistributionSummary.builder("ai.interaction.input.tokens")
                .tags(Tags.of(
                        "task_family", taskFamily,
                        "model_family", modelFamily))
                .register(registry)
                .record(tokenCount);
    }

    public void recordRetrievalOutcome(
            String taskFamily,
            boolean empty) {

        registry.counter(
                "ai.interaction.retrieval.empty",
                "task_family", taskFamily,
                "empty", Boolean.toString(empty))
                .increment();
    }
}
~~~

This is a Micrometer example; in production ensure label taxonomies are controlled and meters are reused efficiently. Never add prompts, user IDs, `interactionId`, document IDs, or arbitrary model aliases to tags.

`DistributionSummary`/`Timer` histograms must configure appropriate buckets if you want to calculate quantiles or histogram-based drift. Do not infer exact P95 from a summary that records only count and sum.

### 12.3. Tagging Telemetry with Versions

Useful dimensions:

- Provider and model family.
- Prompt family/version at a bounded granularity.
- Retriever/index version.
- Task family and language.
- Pipeline release or deployment cohort.
- Outcome status.

If versions change too frequently or take many values, do not place all of them in metric labels. Store granular versions in the event store and use dashboard filters or trace links to drill down.

## 13. Computing Drift Scores Off the Request Path

Do not run heavy distribution tests inline while serving user responses. Emit lightweight feature events during the request, then compute drift in a stream processor or scheduled batch job.

A detector job can execute:

1. Read complete reference/current windows.
2. Select the same feature schema and cohort definition.
3. Verify sample counts, missing rates, and event-time completeness.
4. Compute effect sizes and statistical tests.
5. Compute quality metrics on mature labels.
6. Correlate against the deployment/configuration timeline.
7. Store the drift result with the detector version.
8. Trigger alerts or create review cases based on severity.

### 13.1. Drift Result Schema

~~~json
{
  "detector": "intent-distribution-psi",
  "detectorVersion": "3",
  "feature": "task_family",
  "cohort": "RAG_QA",
  "referenceWindow": {
    "start": "2026-11-01T00:00:00Z",
    "end": "2026-11-14T00:00:00Z"
  },
  "currentWindow": {
    "start": "2026-11-15T00:00:00Z",
    "end": "2026-11-28T00:00:00Z"
  },
  "referenceCount": 18200,
  "currentCount": 19440,
  "driftScore": 0.18,
  "pValue": 0.002,
  "effectSize": 0.14,
  "status": "REVIEW",
  "policyVersion": "drift-policy-v5"
}
~~~

Numbers are illustrative only. Do not impose one global threshold across all features. Drift results should capture enough metadata for reviewers to reproduce the comparison and know which detector produced the score.

### 13.2. Never Let a Drift Detector Auto-Modify Models

A detector only produces signals. Never automatically swap prompts, retrievers, models, or thresholds just because a drift score crossed a limit. Production changes must pass proper evaluation, canarying, and rollback policies.

## 14. Prometheus Metrics and Alert Examples

The metrics below are application-defined or drift-pipeline-defined examples, not default Spring AI metric names:

| Metric | Meaning |
| --- | --- |
| ai_drift_feature_psi | PSI per feature/cohort/window |
| ai_drift_feature_jsd | Jensen-Shannon divergence |
| ai_drift_feature_ks_statistic | KS statistic for numerical features |
| ai_drift_feature_missing_ratio | Missing feature ratio |
| ai_quality_relevance_pass_ratio | Relevance pass ratio |
| ai_quality_factcheck_pass_ratio | Fact-check pass ratio |
| ai_quality_relevance_pass_total | Counter of relevance-passing evaluations |
| ai_quality_evaluated_total | Counter of evaluation cases with relevance results |
| ai_quality_inconclusive_ratio | Ratio of evaluations lacking sufficient evidence |
| ai_quality_label_coverage | Ratio of interactions with quality labels |
| ai_retrieval_empty_ratio | Ratio of retrievals returning empty context |
| ai_output_refusal_ratio | Refusal ratio |
| ai_tool_failure_ratio | Tool failure ratio |

Use only bounded-cardinality labels such as controlled feature name, task family, provider, model family, pipeline cohort, and detector version. Never use raw values or unique IDs.

### 14.1. Tracking PSI per Feature

~~~promql
max by (feature, task_family) (
  ai_drift_feature_psi
)
~~~

This is a precomputed drift score exported by the detector. Prometheus does not compute PSI directly from raw prompts or distributions.

### 14.2. Tracking Quality Pass Ratio

~~~promql
sum by (task_family, model_family) (
  rate(ai_quality_relevance_pass_total[1h])
)
/
sum by (task_family, model_family) (
  rate(ai_quality_evaluated_total[1h])
)
~~~

Compare only when labels share the same evaluator/rubric version and label maturity. If evaluation samples have unequal inclusion probabilities, compute weighted estimators in the analytics pipeline rather than treating raw counter ratios as population estimates.

### 14.3. Alerts Should Combine Drift and Quality

Conceptual rule example:

~~~yaml
groups:
  - name: ai-quality-drift
    rules:
      - alert: AIInputDistributionShift
        expr: ai_drift_feature_psi > 0.2
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Input distribution changed"
          description: "Review cohort, task mix and quality metrics."

      - alert: AIQualityRegression
        expr: ai_quality_relevance_pass_ratio < 0.85 and increase(ai_quality_evaluated_total[1h]) > 100
        for: 1h
        labels:
          severity: critical
        annotations:
          summary: "Relevance quality below guardrail"
          description: "Check mature labels, cohort mix and recent releases."
~~~

These thresholds only illustrate syntax. Calibrate them against baselines, minimum sample counts, cohorts, and business impact. An input shift should not automatically become a critical incident if quality remains stable.

## 15. Classifying Alerts by Impact

A response matrix prevents treating every drift alert identically:

| Input Drift | Quality Drift | Interpretation | Action |
| --- | --- | --- | --- |
| No | No | Distributions and quality are stable | Continue monitoring |
| Yes | No | Traffic shifted without quality drop | Review emerging topics; update dataset if needed |
| No | Yes | Quality dropped despite stable input mix | Investigate model, prompt, retrieval, tools, or evaluator |
| Yes | Yes | Inputs shifted and quality dropped | Prioritize new/shifted cohorts; run targeted evaluation |
| Retrieval drift | Fact-check dropped | Evidence changed or is missing | Replay retrieval; inspect corpus/index |
| Prediction drift | Quality stable | Behavior shifted without clear negative impact | Check output policy, cost, and user experience |
| Missingness drift | Token usage/quality missing data | Telemetry contract or pipeline changed | Inspect adapter, exporter, ingestion |

Also consult the deployment timeline. If quality dropped right after changing a prompt, model, or index, that forms a strong investigative hypothesis, which still must be verified via replay or canary.

## 16. Triage Workflow When Drift Is Detected

~~~mermaid
flowchart TD
    ALERT["Drift alert"] --> VALID{"Data complete and detector valid?"}
    VALID -->|No| DATA["Fix ingestion / schema / missingness"]
    VALID -->|Yes| COHORT["Identify affected cohorts"]
    COHORT --> CONFIG["Compare prompt/model/index/tool versions"]
    CONFIG --> QUALITY["Check mature quality labels"]
    QUALITY --> RETRIEVAL["Inspect retrieval and tool traces"]
    RETRIEVAL --> REPLAY["Replay representative cases"]
    REPLAY --> DECIDE{"Regression confirmed?"}
    DECIDE -->|No| BASELINE["Document benign shift / update reference by policy"]
    DECIDE -->|Yes| MITIGATE["Canary, rollback or fix"]
    MITIGATE --> VERIFY["Verify recovery on same cohorts"]
~~~

Practical steps:

1. **Inspect data:** event volume, late arrivals, missingness, feature schema, and timezone.
2. **Identify cohorts:** language, task family, pipeline, provider, model, and channel.
3. **Measure impact:** absolute delta, effect size, sample count, and confidence interval.
4. **Check quality labels:** matching evaluator/rubric version, matching maturity horizon, and proper sampling weights.
5. **Correlate changes:** prompt, model, retriever, index, corpus, tool schema, policy, and deployment.
6. **Open traces/evidence:** inspect retrieval ranks, tool errors, finish reasons, latency, and usage.
7. **Replay cases:** run representative cases on baseline and candidate versions.
8. **Mitigate:** roll back, disable feature, reroute, or update the pipeline once backed by evidence.
9. **Verify:** monitor the same cohorts and same metrics after mitigation.
10. **Update dataset:** add confirmed failure cases to the evaluation suite with provenance.

## 17. Canaries and Release Guardrails

When changing prompts, models, or indices, you can deploy a canary to a fraction of traffic. Canaries let you compare candidate and control over the exact same time period.

Design considerations:

- Split traffic by stable user/session or interaction unit.
- Keep cohort assignment consistent within a conversation.
- Use the same evaluator/rubric and label maturity.
- Compare within task family, language, and pipeline.
- Track relevance, fact-check, latency, cost, refusals, tool success, and retrieval coverage.
- Enforce minimum sample counts and guardrails before ramping traffic.
- Define clear rollback triggers and owners.

Do not let the canary candidate receive all hard tasks while the control receives easy tasks. If assignment is non-random, adjust accordingly or restrict conclusions.

### 17.1. Shadow Evaluation

Shadow mode runs the candidate model/prompt on a copy of inputs or selected traffic without returning the candidate response to users. Candidate outputs can be compared against production outputs via evaluators or human review.

Shadow mode incurs extra cost and requires data controls. Never execute side-effecting tools a second time just for shadowing; mock tool calls, replay safely, or observe only the plan.

### 17.2. Rollbacks Must Not Erase Evidence

When rolling back, preserve drift results, deployment versions, sample references, and reviewer notes. They help isolate the regression and prevent repeating the defect in future releases.

## 18. Protecting Data When Monitoring Distributions

Drift monitoring does not need to become a warehouse of raw prompts.

- Prefer feature summaries, bounded categories, aggregate counts, and controlled embeddings.
- Never use raw prompts, completions, user IDs, emails, document text, or tool arguments as metric labels.
- When semantic review is needed, sample sparingly and store evidence in a separate encrypted store with access control, auditing, and TTLs.
- Redact PII and secrets before surfacing evidence in review tools.
- Enforce tenant isolation when building cohorts and aggregates.
- Set separate retention policies for raw evidence, feature events, and aggregates.
- Version feature extractors; changing an extractor can create artificial drift.
- Never propagate sensitive data in trace baggage.
- Verify permission to use data for evaluation, analytics, and model improvement.

If embeddings could leak content or identify personal data in your product context, apply the same protections required for the source data. Embeddings are not automatically anonymized data.

## 19. Common Misinterpretations

| Symptom | Hasty Conclusion | Proper Check |
| --- | --- | --- |
| High PSI on task family | Model quality dropped | Check task mix and quality within each cohort |
| Very small p-value | Drift has huge impact | Check effect size and sample count |
| Overall relevance dropped | New model is worse | Standardize task mix and compare cohorts |
| Token usage dropped | Prompts became shorter | Check usage coverage, adapters, and missingness |
| Embedding centroid shifted | New topics emerged | Check embedding model/preprocessing version |
| Retrieval score dropped | Corpus is poor | Check embedding/index/query rewrite/reranker |
| Negative user feedback rate rose | Accuracy fell by the same amount | Check feedback coverage and self-selection bias |
| Judge score dropped | Generation quality declined | Check evaluator model/rubric calibration |
| Zero defects in sample | No bugs exist | Check sample size, inclusion probability, and confidence interval |
| Alert repeatedly flaps | Multiple incidents | Check seasonality, hysteresis, and minimum volume |
| Insufficient quality labels | Quality dropped | Wait for label maturity or mark provisional |
| Input drift with stable quality | Must roll back | Review new topics and continue monitoring |

## 20. Hands-On Exercises

### Exercise 1. Monitoring Task Mix

Create a feature envelope with language and task family. Compare distributions by day and by weekday. Compute PSI or JSD and explain which shifts are product-meaningful.

### Exercise 2. Separating Data Drift from Quality Drift

Create two cohorts: direct chat and RAG. Track input distributions and relevance pass rates separately. Simulate a task mix shift while keeping within-cohort pass rates constant; explain why the overall score drops.

### Exercise 3. Retrieval Drift

Run the same fixed query set against two index versions. Compare document IDs, ranks, scores, Recall@K, empty retrieval rate, and context token counts. Determine whether the change stems from the corpus or retriever config.

### Exercise 4. Semantic Drift

Generate embeddings using the exact same embedding model version for reference and current windows. Compare cluster shares and nearest-neighbor distances. Sample queries from a new cluster for reviewers to label the topic.

### Exercise 5. Delayed Quality Labels

Build a dashboard showing label coverage after 1 hour, 24 hours, and 7 days. Compare pass rates at identical maturity horizons. Never treat unlabeled cases as fail or pass.

### Exercise 6. EWMA/CUSUM

Simulate a relevance pass ratio series and inject a small persistent shift. Compare a raw threshold against EWMA or CUSUM; measure detection time and false alarms.

### Exercise 7. Model/Prompt Canary

Split traffic stably between control and candidate. Compare relevance, fact-check, latency, token usage, and tool success within the same cohort. Define minimum sample counts and rollback guardrails.

### Exercise 8. Drift Triage

Create one alert with high input PSI but stable quality, and another with declining quality while the input mix stays constant. Write triage notes, inspect traces/evidence, and propose different actions for the two cases.

## 21. Summary

Detecting changes in query distributions and quality over time requires multi-layer monitoring:

- Data drift indicates shifts in inputs and task mix.
- Concept drift indicates changes in the relationship between inputs and expected outcomes.
- Prediction drift indicates shifts in model behavior or output distributions.
- Retrieval drift indicates changes in RAG evidence.
- Quality drift indicates degradation in outcomes such as relevance, fact checking, or task success.
- Fixed, rolling, and seasonal baselines distinguish short-term, long-term, and cyclical shifts.
- Chi-square, PSI, JSD, KS, Wasserstein, and embedding-based methods fit different feature types; always inspect effect sizes and sample counts.
- Cohort analysis and task-mix-standardized quality scores prevent misinterpreting traffic mix shifts.
- Delayed labels require maturity tracking; evaluator and human labels must carry versions and provenance.
- EWMA, CUSUM, ADWIN, and change-point detection reveal trends, though false alarms must be controlled.
- Spring AI supplies observations/metrics/traces; drift detection and feature pipelines must be built by the application.
- Alerts should lead to evidence-based triage, replay, canarying, or rollback.

The objective of drift monitoring is to detect early when production conditions diverge from baseline, pinpoint affected cohorts, and verify quality with evidence. Combining feature distributions, RAG traces, evaluator outcomes, and deployment versions lets the team separate legitimate traffic shifts from real regressions.

## References

- [Spring AI 2.1.0 Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `ChatClient`, `ChatModel`, `EmbeddingModel`, `VectorStore` observations, metrics, and traces.
- [Evidently AI — Data Drift](https://docs.evidentlyai.com/metrics/explainer_drift): measuring data drift via feature distributions and selecting statistical methods.
- [Evidently AI — Data Drift Presets](https://docs.evidentlyai.com/metrics/preset_data_drift): drift reports, feature-level metrics, and threshold configuration.
- [River — ADWIN](https://riverml.xyz/latest/api/drift/ADWIN/): adaptive windowing for change detection in data streams.
- [SciPy — Kolmogorov-Smirnov two-sample test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ks_2samp.html): testing two empirical distributions.
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): metrics, aggregation, and time-series concepts.
