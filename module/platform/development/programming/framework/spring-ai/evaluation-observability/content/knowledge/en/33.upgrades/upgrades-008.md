# Preserving Comparability with Previous Experiment Results

## 1. Why Do Experiment Results Easily Lose Comparability?

A Spring AI application typically evolves across many axes: generation model, prompt, embedding model, chunking, retrieval top-k, reranker, tool schema, evaluator, judge model, rubric, and scoring logic. If each run records only a composite score or a single latency number, the development team will struggle to tell whether quality genuinely improved or regressed after an upgrade.

For example, a new prompt raises answer relevancy from 0.78 to 0.84. Yet the new run also used an easier dataset, a new judge model, and a rubric with a lowered threshold. The two numbers no longer measure the same thing. Concluding that the new prompt is better would have no basis.

The lesson **"Preserving Comparability with Previous Experiment Results"** belongs to the **Upgrades** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches how to evaluate Spring AI application quality using datasets, relevancy criteria, fact checking, and testing RAG or tool-calling flows; while tracking metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

The goal of this lesson is to establish a comparison contract across experiment runs, retain sufficient data and metadata for re-analysis, identify confounders, and make evidence-backed upgrade decisions.

## 2. Distinguishing Reproducibility and Comparability

These two concepts are related but not identical:

| Concept | Question | Key Condition |
| --- | --- | --- |
| **Reproducibility** | Can we re-run and recreate the prior result? | Artifacts, data, configuration, and environment are fully captured |
| **Comparability** | Can we compare two runs fairly? | Metric definitions, populations, measurement methods, and conditions are sufficiently aligned |
| **Traceability** | Can we explain where a result came from? | Complete provenance and version manifests |

You might be unable to reproduce the exact output of a hosted model because the provider changed an implementation or model alias. Even so, you can preserve comparability by recording model identity, request metadata, a fixed dataset, a fixed judge/rubric, and a paired experiment design.

Conversely, you might re-run the exact same script deterministically yet lose comparability with historical results if the dataset, rubric, or metric semantics changed.

## 3. Defining the Experiment Question Before Running

Every experiment must state a clear hypothesis and the variable under test:

- Does the new prompt raise groundedness without pushing latency over budget?
- Does the new model reduce false passes on questions requiring citations?
- Does the new retrieval top-k raise recall without pushing token cost over budget?
- Does the new instrumentation increase trace coverage without noticeably degrading API p95?
- Does the new evaluator/rubric achieve stronger agreement with human reviews?

Explicitly record:

1. **Treatment:** the factor being changed, e.g., prompt v12 to v13.
2. **Control:** the reference configuration, e.g., prompt v12.
3. **Primary metric:** the main metric used for the decision.
4. **Guardrail metrics:** latency, cost, error rate, false passes, or resource usage.
5. **Population:** dataset, cohort, language, tenant class, or operation.
6. **Decision rule:** minimum improvement required and maximum acceptable regression.

Never pick a metric after seeing the results simply because it favors the new version. Lock the primary metric and guardrails before running to curb cherry-picking.

## 4. Axes That Must Be Held Fixed or Recorded

To compare two runs, control the following factors:

| Axis | How to Preserve Comparability |
| --- | --- |
| Dataset | Same dataset version and case IDs |
| Expected labels | Keep labels/human adjudications unchanged or record a new version |
| Input | Same questions, metadata, and conversation history |
| Context | Use identical context snapshots when testing only judge/rubric |
| Generation model | Record provider, model ID/snapshot, and parameters |
| Prompt | Record version and checksum |
| Retrieval | Record embedding, index, chunking, filters, top-k, and reranker |
| Tool | Record tool schema, implementation, and dependency version |
| Evaluator | Record evaluator implementation and configuration |
| Rubric/judge | Record rubric, judge prompt, model, and scoring version |
| Sampling | Record sampling policy, seed, and case selection rationale |
| Runtime | Record JDK, app build, region, concurrency, and resource limits |
| Metrics | Keep units, aggregations, histogram buckets, and semantics aligned |

Not every experiment needs to freeze every axis. If the goal is testing the retrieval pipeline, retrieval is the treatment. However, axes outside the treatment must be held steady or measured so differences can be explained.

## 5. Using Immutable Datasets and Versioned Golden Sets

The golden dataset is a critical anchor across upgrades. Each version should carry:

- dataset ID and version;
- stable case IDs;
- inputs/questions;
- context/document snapshots or references;
- expected behavior/labels;
- category, language, and difficulty;
- human review status;
- created/updated timestamps;
- checksum or artifact digest.

Never modify a dataset version already referenced in historical reports. When fixing an expected answer, removing a bad case, or adding new cases, publish a new version and keep a changelog.

### Splitting Datasets by Purpose

| Subset | Purpose | Usage |
| --- | --- | --- |
| Golden regression | Cross-release comparison | Kept fixed long-term |
| Calibration | Calibrating judge/rubric | Has reliable human labels |
| Challenge set | Hard cases, edge cases, adversarial inputs | Tests failure modes |
| Fresh traffic sample | Reflects recent traffic | Measures drift; does not replace the golden set |
| Holdout | Independent verification | Never used to tune prompts/rubrics |

Continuously tuning prompts on the golden set risks overfitting. Maintain a separate holdout set with appropriate access controls.

## 6. Holding Context Fixed When Comparing Evaluators or Rubrics

When changing a judge prompt or rubric, isolating the evaluator's effect requires feeding the exact same answers and exact same contexts to both versions.

For example:

- Answer A was generated from prompt v12.
- Context snapshot C17 holds three retrieved documents.
- Rubric v4 and rubric v5 both score Answer A against context C17.
- The judge profile stays unchanged if you only want to measure the rubric.

If you re-run retrieval on a new index before scoring, both context and rubric changed. Results then reflect multiple simultaneous treatments.

Store an immutable context reference or securely managed snapshot. If raw content cannot be persisted, store document IDs/versions, chunk IDs, retrieval scores, and content checksums to verify the snapshot. Note that checksums prove content identity only when the original artifact can be retrieved.

## 7. Version Manifest for Each Experiment Run

Each run needs a manifest documenting the actual configuration executed. Example:

```yaml
experiment:
  id: rag-prompt-comparison-042
  runId: run-2026-11-27-a
  hypothesis: "Prompt v13 improves groundedness"
  treatment: "generation.prompt=v13"
  control: "generation.prompt=v12"
  dataset:
    id: rag-golden
    version: "2026-11-20"
    checksum: "sha256:example"
  generation:
    provider: provider-a
    modelProfile: generation-stable
    modelId: model-snapshot-17
    promptVersion: answer-v13
    temperature: 0
  retrieval:
    pipelineVersion: retrieval-v7
    indexSnapshot: index-2026-11-20
    topK: 5
  evaluation:
    evaluatorVersion: evaluator-v3
    rubricVersion: rag-rubric-v4
    judgeModelId: judge-snapshot-4
    scoringVersion: weighted-mean-v1
  runtime:
    applicationVersion: "2.8.1"
    jdk: "21"
    region: staging-a
    concurrency: 20
```

This is an illustrative application schema. Values must be captured from the actual runtime configuration, never filled in with intended values. If the provider does not return an immutable model ID, record the alias, provider, deployment revision, and timestamp; flag model identity as incompletely determined.

## 8. Storing Raw Results, Not Only Aggregate Scores

An experiment result should retain:

- run ID, experiment ID, case ID;
- request/trace correlation reference;
- input/context artifact reference;
- generated answer reference or secured payload;
- generation model/prompt/retrieval versions;
- evaluator/rubric/judge versions;
- raw criterion scores;
- aggregate score and scoring version;
- distinct verdict/status;
- latency, token usage, and cost;
- retry count, provider status, and error code;
- timestamp and runtime metadata.

Aggregate scores are derived data. If only the final score is stored, changing weights or scoring algorithms later makes recomputation impossible.

Do not store sensitive prompts, answers, or contexts in raw form without clear justification, access controls, and retention limits. You can store references to a managed artifact store alongside checksums and metadata sufficient for traceability.

## 9. Designing Paired Experiments to Reduce Variance

Whenever two configurations can run on the exact same inputs, paired comparison is usually stronger than splitting traffic into two separate groups.

For example, the same 500 cases run through:

- Control: prompt v12.
- Treatment: prompt v13.

Each case has two results linked by experiment ID and case ID. Compare the per-case differences:

```text
paired_difference_i = score_treatment_i - score_control_i

mean_paired_difference =
    sum(paired_difference_i) / number_of_pairs
```

Paired designs remove variation in difficulty across questions because each case acts as its own control.

Paired experiments fit changes to prompts, judges, rubrics, or pipelines on a fixed input set. For stochastic generation, pin the seed if the model supports it; otherwise, run multiple repeats per case and record replicate runs.

## 10. When Should You Use a Cohort/A-B Experiment?

It is not always possible to run two configurations on the exact same request. For live production traffic, split cohorts using stable hashing or feature flags.

Verify the two groups are balanced across:

- language;
- use case/operation;
- tenant tier;
- prompt length/context size;
- difficulty;
- traffic time window;
- model/provider;
- user/device/client mix if relevant.

If treatment receives shorter questions than control, pass rates may rise even when quality is unchanged. Use stratification or weighting to adjust for population mix; report both raw figures and adjusted metrics.

Never group cases by outcome after running. Cohort assignment must be predetermined and reproducible.

## 11. Judge Drift and Rubric Drift

When a judge model or rubric changes, scores can shift even when answers stay identical.

Distinguish:

- **Rubric drift:** criteria, weights, thresholds, or interpretations changed.
- **Judge drift:** model/provider snapshot or judge prompt changed.
- **Scoring drift:** normalization or score-aggregation code changed.
- **Dataset drift:** population or expected labels changed.
- **Input drift:** answers/context changed due to generation/retrieval.

### Bridge Set to Link Two Scales

When a judge/rubric change is unavoidable, build a bridge set of fixed answers/contexts scored by both the old and new systems. Compare:

- criterion-level scores;
- pass/fail disagreements;
- false passes/false fails against human labels;
- score distributions and calibration;
- results by language/use case/difficulty.

A bridge set estimates the offset between two scoring systems. It does not turn two semantically different rubrics into the exact same scale. If the new rubric adds citation or safety criteria, report the new criterion separately rather than forcing composite scores onto one scale.

## 12. Do Not Normalize Scores to Hide Semantic Changes

Normalization may be needed when judge models differ in leniency/strictness, yet you must disclose the method and preserve raw scores.

Possible approaches:

- calibration mapping on a human-labeled bridge set;
- z-score within a well-defined population;
- percentiles within the same cohort;
- separate reporting by rubric/criterion version.

Never compare z-scores from two different populations as if they shared one scale. Never apply per-run min-max scaling when runs have different distributions; doing so can erase real changes.

When rubric semantics change, report raw criterion scores and version-specific pass rates. Without a reliable calibration bridge, mark the score series as not directly comparable.

## 13. Comparing Telemetry Metrics Across Versions

Metrics also require a comparability contract:

- name and type (counter, gauge, histogram);
- unit;
- aggregation;
- histogram bucket boundaries;
- label dimensions;
- reset behavior;
- sampling semantics;
- scope (per request, per operation, per token).

For example, p95 latency from histograms with different buckets or different client-side timers may not be directly comparable. If an old metric timed the full request and a new metric times only the model call, identical names do not mean identical semantics.

When changing a metric contract:

1. Create a new metric or new schema version if meaning changed.
2. Dual-publish/dual-read during a transition period if needed.
3. Explicitly document units and aggregations.
4. Update dashboards/alerts.
5. Compare both series across an overlap window.
6. Retire the old series after confirming consumers have migrated.

Never change units in place or sum counters across resets without handling reset semantics.

## 14. Latency Must Be Compared Under Equivalent Load

Latency depends on concurrency, queueing, caching, network, provider region, and token counts. When comparing two models/prompts:

- hold concurrency and request mix comparable;
- separate cold starts from steady state;
- record cache hits/misses;
- record input/output token counts;
- record time-to-first-token and full response duration separately;
- measure p50/p95/p99;
- run in the same region/network path where possible;
- log provider throttling and retries;
- separate queue wait from service time.

Never compare p95 from a 10-concurrent-request run against a 200-concurrent-request run and blame the model for the difference.

For streaming, compare time-to-first-token and inter-token latency separately. Full completion duration can increase simply because treatment produces longer answers; normalizing by token count helps, provided you also report user-perceived end-to-end latency.

## 15. Cost and Token Usage Also Require Consistent Definitions

When comparing cost, record:

- provider/model ID and price schedule version;
- input/output token usage;
- cached input token semantics;
- embedding token/request usage;
- judge calls and retries;
- tool/API charges if any;
- currency and conversion timestamp;
- cost per request, cost per evaluated case, and cost per successful outcome.

Provider pricing can change over time. Reports should distinguish:
- **Observed spend:** actual spend per provider invoice/usage.
- **Estimated cost:** usage multiplied by a versioned price schedule.
- **Normalized cost:** cost mapped onto one reference price table to compare model efficiency.

Never overwrite historical prices when a provider updates pricing. Store the price schedule version so normalized cost can be recomputed.

## 16. Measuring Uncertainty, Not Just Averages

A small score difference may simply be sampling noise. Reports should include:

- case count and valid pair count;
- mean/median;
- standard deviation or IQR;
- confidence interval;
- pass/fail counts;
- missing/error/skipped counts;
- breakdowns across critical subgroups.

For paired scores, bootstrapping over case pairs estimates confidence intervals for mean/median paired differences. For paired pass/fail outcomes, McNemar's test can fit when study design and test assumptions hold. For two independent cohorts, choose methods matching independent data and actual distributions.

Never interpret a p-value as the probability that treatment is better. Report effect size, confidence intervals, and minimum practically meaningful improvement. When sample size is small, conclude insufficient evidence rather than claiming no difference exists.

## 17. Controlling Missing Data and Evaluator Errors

When an evaluator times out, a provider returns 429, or a parser fails, the result is not a score of 0.

Distinguish clearly:

| Status | Meaning | Handling in Aggregation |
| --- | --- | --- |
| PASS | Met criterion | Counted in valid sample |
| FAIL | Scored and failed | Counted in valid sample |
| ERROR | Could not score due to technical failure | Reported separately; never counted as FAIL |
| UNKNOWN | Insufficient evidence or unclear state | Reported separately |
| SKIPPED | Not selected/executed per policy | Reported in coverage |
| EXPIRED | Exceeded deadline | Reported separately |

Pass-rate reporting must state its denominator. For example, 90 PASS out of 100 scheduled jobs does not mean a 90% pass rate if 10 jobs never finished. You can report:
- completed verdict rate = (PASS + FAIL) / eligible jobs;
- pass rate = PASS / (PASS + FAIL);
- evaluation coverage = evaluated jobs / eligible jobs.

Keep these ratios separate so evaluator errors or backlogs are never hidden.

## 18. Comparing Multiple Criteria Instead of One Composite Score

One version might raise relevancy while lowering groundedness or raising cost. Comparison tables should show individual criteria:

| Dimension | Control | Treatment | Delta | Guardrail |
| --- | ---: | ---: | ---: | --- |
| Relevancy | 0.82 | 0.86 | +0.04 | No decrease |
| Groundedness | 0.88 | 0.87 | -0.01 | Max drop 0.02 |
| Citation correctness | 0.91 | 0.93 | +0.02 | No decrease |
| p95 latency | 1.2 s | 1.3 s | +0.1 s | Max increase 10% |
| Cost/case | $0.014 | $0.016 | +14.3% | Max increase 15% |

These numbers are illustrative. Record score definitions, sample counts, and confidence intervals. A single composite score can mask regressions in critical subsets; always inspect criterion-level and segment-level results.

## 19. Experiment Registry and Immutable History

Store experiment/run metadata in a registry or result store. Every run creates a new record; never overwrite prior results.

Reference SQL schema example:

```sql
CREATE TABLE experiment_run (
    run_id UUID PRIMARY KEY,
    experiment_id VARCHAR(128) NOT NULL,
    run_label VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    dataset_version VARCHAR(128) NOT NULL,
    dataset_checksum VARCHAR(96),
    application_version VARCHAR(64),
    prompt_version VARCHAR(64),
    model_id VARCHAR(128),
    retrieval_version VARCHAR(64),
    evaluator_version VARCHAR(64),
    rubric_version VARCHAR(64),
    judge_model_id VARCHAR(128),
    scoring_version VARCHAR(64),
    metric_schema_version VARCHAR(64),
    sampling_policy_version VARCHAR(64),
    environment VARCHAR(64),
    status VARCHAR(32) NOT NULL
);

CREATE TABLE experiment_case_result (
    run_id UUID NOT NULL REFERENCES experiment_run(run_id),
    case_id VARCHAR(128) NOT NULL,
    pair_key VARCHAR(128),
    result_status VARCHAR(32) NOT NULL,
    raw_scores JSONB,
    aggregate_score NUMERIC(10, 6),
    latency_ms BIGINT,
    input_tokens BIGINT,
    output_tokens BIGINT,
    estimated_cost NUMERIC(18, 8),
    trace_reference VARCHAR(256),
    PRIMARY KEY (run_id, case_id)
);
```

This schema is an example. You may split model/config manifests, artifacts, and metric observations into separate tables. Never place sensitive prompts/contexts into JSONB by default; store secured artifact references where needed.

## 20. Upgrade Workflow That Preserves Comparability

A practical workflow:

1. **Freeze baseline:** lock dataset, artifacts, rubric, judge, metric semantics, and control manifest.
2. **Define treatment:** state explicitly the variable being changed.
3. **Validate artifacts:** check checksums, schemas, dataset completeness, and config snapshots.
4. **Run control:** run the baseline in the same window or capture fixed outputs.
5. **Run treatment:** use the exact same input/pair keys while holding other factors steady.
6. **Re-evaluate bridge set:** if judge/rubric changed, re-score identical outputs with both old and new systems.
7. **Analyze:** paired/cohort analysis, confidence intervals, subgroups, and guardrails.
8. **Review missingness:** inspect ERROR/UNKNOWN/SKIPPED counts and coverage.
9. **Decide:** accept, reject, or inconclusive per the predefined decision rule.
10. **Archive:** persist manifests, raw results, reports, queries, and artifact checksums.

If a model provider changes behavior silently, mark the run with model-identity uncertainty. Do not discard that data; keep it with explicit comparability caveats documented.

## 21. Evidence-Based Upgrade Decisions

Decisions can be categorized as:

| Conclusion | When to Use |
| --- | --- |
| ACCEPT | Primary metric shows meaningful improvement and zero guardrails are violated |
| REJECT | Significant regression or guardrail violation |
| INCONCLUSIVE | Insufficient samples, wide confidence intervals, or comparability not met |
| NEEDS_CALIBRATION | New judge/rubric has not yet been bridged to baseline scale |
| NEEDS_MORE_DATA | A critical subgroup lacks sufficient coverage |

Do not force every experiment into accept/reject. Inconclusive is a valid outcome when evidence is insufficient.

When a treatment alters multiple components simultaneously, conclusions may speak only to the bundle as a whole. Determining which component drove the effect requires single-factor experiments or an appropriate factorial design.

## 22. Pre-Publication Comparison Checklist

- [ ] Experiment ID and clear hypothesis exist.
- [ ] Primary metric and guardrails were locked upfront.
- [ ] Dataset version/checksum is recorded.
- [ ] Control and treatment use identical input/pair keys where applicable.
- [ ] Prompt/model/retrieval/tool/evaluator/rubric versions are recorded.
- [ ] Judge drift is controlled or a calibration bridge ran.
- [ ] Metric names, units, histograms, and aggregations are compatible.
- [ ] Latency was measured under equivalent load and environment.
- [ ] Cost uses the same price schedule or reports observed/normalized separately.
- [ ] ERROR/UNKNOWN/SKIPPED are separated from PASS/FAIL.
- [ ] Sample size, confidence intervals, and effect sizes are reported.
- [ ] Critical subgroup breakdowns are included.
- [ ] Raw results and manifests are stored immutably.
- [ ] Comparability limitations are explicitly disclosed.

## 23. Practice Exercises

1. **Confounders:** prompt v13 scores higher than v12, yet dataset, judge, and rubric all changed. List the confounders.
2. **Paired design:** design a paired experiment for 300 RAG questions using identical context snapshots.
3. **Cohort design:** A/B traffic splits show different language mixes between groups. How do you stratify?
4. **Judge bridge:** design a bridge set for migrating from judge model A to B.
5. **Rubric change:** a new rubric adds a citation criterion. Why is the composite score no longer directly comparable?
6. **Metric schema:** histogram bucket boundaries changed. What happens to historical p95?
7. **Cost:** compare observed spend vs. normalized cost when a provider changes pricing.
8. **Missing data:** 100 jobs yield 70 PASS, 10 FAIL, 10 ERROR, and 10 PENDING. Compute pass rate and coverage with exact denominators.
9. **Confidence interval:** choose an uncertainty estimation method for paired score differences.
10. **Dataset drift:** a fresh traffic sample differs in distribution from the golden set. How should you report both sets of results?
11. **Latency:** two models differ in output token counts. How do you compare time-to-first-token and full duration?
12. **Experiment registry:** identify the minimum fields needed to trace a run six months later.
13. **Decision rule:** define ACCEPT/REJECT/INCONCLUSIVE rules for a new prompt.
14. **Multi-factor change:** design an experiment separating prompt effects from retrieval effects.
15. **Audit:** audit whether a legacy report has enough provenance to compare against the current release.

## References

- [Spring AI – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring AI – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): model observations, metrics, and traces.
- [OpenTelemetry – Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): telemetry semantics and schemas.
- [Prometheus – Metric and Label Naming](https://prometheus.io/docs/practices/naming/): metric types, units, naming, and labels.
- [Google SRE Workbook – Experimentation](https://sre.google/workbook/): methods for evaluating changes and measuring systems.
- [NIST – Statistical Methods](https://www.itl.nist.gov/div898/handbook/): variance analysis, experiment design, and confidence intervals.
- [PostgreSQL – JSON Types](https://www.postgresql.org/docs/current/datatype-json.html): storing structured metadata/result payloads.

> **Implementation note:** The experiment manifest, SQL schema, metric names, and decision categories in this lesson are reference application designs, not default Spring AI schemas. Capture metadata from actual runtime execution, keep artifacts immutable, verify metric semantics, and disclose limitations when a model provider does not guarantee fixed identity. This article is a comparability design guide, not benchmark results or statistical analysis of a live system.
