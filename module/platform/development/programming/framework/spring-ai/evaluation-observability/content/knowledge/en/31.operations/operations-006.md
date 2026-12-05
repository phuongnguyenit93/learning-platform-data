# Rolling Out Instrumentation or Rubric Changes by Version

## 1. Why Version Changes to Measurement and Scoring?

A Spring AI application can change multiple components concurrently: the answer-generation model, prompts, retrieval pipeline, instrumentation, metric schemas, and the rubric evaluators use to score. If everything changes together without version tracking, dashboards may show quality rising or falling while operations cannot tell whether the shift came from the model, prompt, data, or measurement itself.

For instance, a new release adds attributes distinguishing cached input tokens from uncached input tokens. If a dashboard sums both into total input tokens without checking semantics, usage numbers get double-counted. Or a new rubric raises the weight on fact checking and lowers relevance; aggregate scores shift even though answers and the judge model stayed identical. Storing only the final score makes it impossible to reconstruct why scores moved.

The lesson **“Rolling Out Instrumentation or Rubric Changes by Version”** belongs to the **Operations** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and RAG/tool-calling tests; while tracking metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

The objective is to design traceable versioning, evolve telemetry schemas backward-compatibly, test new rubrics on the same data, roll out via canary/shadow patterns, compare proper cohorts, and roll back without losing history.

## 2. Do Not Use One Single Version for Every Change

An application release can bundle many configurations and components. Separate the version axes:

| Version Axis | Represents | Example |
| --- | --- | --- |
| Application version | Service build/deployment | `2.8.1` |
| Instrumentation version | Observation/span creation and metadata mapping logic | `otel-map-3` |
| Telemetry schema version | Field names, types, units, and semantics | `telemetry-v2` |
| Sampling policy version | Trace/evaluation sample selection rules | `sample-prod-4` |
| Prompt version | Generation template and system instructions | `answer-prompt-12` |
| Rubric version | Criteria, weights, thresholds, and scoring guide | `rag-rubric-5` |
| Judge profile/version | Judge provider, model, options, and config | `judge-small-2026-11` |
| Dataset version | Test cases and expected labels | `rag-golden-2026-11-02` |
| Retrieval/pipeline version | Chunking, embedding, reranker, and top-k | `retrieval-7` |
| Normalization version | How usage, scores, and outputs are normalized | `normalize-2` |

These versions evolve independently. A deploy might bump the application version while keeping the rubric fixed; or deploy a new rubric via config without changing code. Bundling everything under one release string hinders impact analysis and independent rollback.

### Version vs. Revision

- **Version** is a meaningful identifier for a contract or behavior set.
- **Revision** is a specific edit of a configuration or artifact.
- **Hash/checksum** verifies exact content integrity, though it does not replace a human-readable version.

For example, `rag-rubric-5` is the business version; the rubric file's SHA-256 is the checksum proving the file content did not change. Seeing the same version with different checksums signals a bad release or version reuse.

## 3. Minimum Version Set to Persist on Every Evaluation Result

Each verdict must carry enough metadata to answer: which answer was scored, under which rubric, which prompt, which judge, and which context/dataset?

A record may store:

- application version and environment;
- instrumentation/telemetry schema version;
- generation provider, model profile, and actual model ID if available;
- generation prompt version;
- retrieval/pipeline version;
- evaluator name and evaluator implementation version;
- rubric version, rubric checksum, and threshold set;
- judge provider/model/profile and relevant options;
- dataset version or evaluation cohort;
- normalization/scoring version;
- sample policy version and reason the job was selected;
- started/completed timestamps and evaluation status.

Not every field belongs in Prometheus labels. Version fields can act as low-cardinality dimensions when value sets are bounded, whereas job IDs, request IDs, prompt text, document IDs, and unique checksums belong in the result store or access-controlled traces/logs.

### Version Manifest

Example manifest for an evaluation run:

```json
{
  "applicationVersion": "2.8.1",
  "environment": "staging",
  "instrumentationVersion": "otel-map-3",
  "telemetrySchemaVersion": "telemetry-v2",
  "samplingPolicyVersion": "sample-staging-2",
  "generation": {
    "provider": "provider-a",
    "modelProfile": "generation-stable",
    "promptVersion": "answer-prompt-12"
  },
  "retrievalPipelineVersion": "retrieval-7",
  "evaluation": {
    "evaluator": "fact_checking",
    "evaluatorVersion": "spring-ai-adapter-2",
    "rubricVersion": "rag-rubric-5",
    "rubricChecksum": "sha256:example",
    "judgeProfile": "judge-small-2026-11"
  },
  "datasetVersion": "rag-golden-2026-11-02",
  "normalizationVersion": "normalize-2"
}
```

Manifest values are illustrative. In real storage, compute checksums from published artifacts; never store placeholder strings.

## 4. Distinguishing Instrumentation Changes from Rubric Changes

These two changes serve different purposes:

| Change | Examples | What Must Be Proven |
| --- | --- | --- |
| Instrumentation | Add span attributes, fix usage mapping, change metric unit | Measurements are accurate, schema compatible, overhead acceptable |
| Rubric | Add citation criterion, adjust weights, tune threshold | Scores reflect business criteria without unintended regressions |
| Evaluator prompt | Revise judge instructions or output format | Judge interprets rubric accurately, results stay stable |
| Judge model | Switch provider/model | Agreement and drift measured against benchmark |
| Scoring normalization | Change raw score to aggregate score conversion | Old/new results remain comparable under the right formula |

Instrumentation should never silently alter evaluation scores. Rubrics should never silently alter telemetry metric meanings. If a release touches both, maintain manifests for each part to aid investigation.

## 5. Versioning Metric and Trace Schemas

A metric has at least these essential properties:

- name;
- data type (counter, gauge, histogram);
- unit;
- label/tag set;
- measurement semantics;
- aggregation timing and scope.

Never change metric semantics in place while keeping the same name. For example, if `app.ai.tokens` previously measured input + output, and a new release records only input tokens, legacy dashboards will misinterpret the series even though it still exists.

### Compatibility Rules for Changes

| Change | Handling |
| --- | --- |
| Add optional span attribute | Can add to current schema; consumers must tolerate missing field |
| Add new metric | Use a new name, document unit/semantics |
| Change unit | Create a new metric or versioned name; never switch units silently |
| Change counter to gauge | Create a new metric because semantics differ |
| Change label set | Assess cardinality and query compatibility |
| Rename attribute | Dual-write during transition period if needed |
| Remove field | Deprecate, measure consumer usage before removing |
| Change span name meaning | Use a new operation name or planned version migration |

For trace attributes, optional fields can be added while keeping old field meanings intact. For metrics, changing labels creates new time series and breaks existing queries with partial results. Update dashboards and alerts alongside a migration plan.

### Resource Attributes and Service Version

Resource attributes like `service.name`, `service.version`, and `deployment.environment.name` distinguish instances and releases. These are resource-level metadata, not an invitation to turn every request-specific value into a metric tag.

Do not use `request.id`, `trace.id`, prompt hashes, or document IDs as metric labels; cardinality will grow with request count.

## 6. Adding New Fields Using Expand-and-Contract

When schemas have widespread consumers, avoid changing producers and consumers simultaneously without a transition window.

A safe workflow:

1. **Expand:** updated consumers accept both old and new fields.
2. Deploy consumers capable of reading old/new schemas.
3. Deploy producers emitting the new field; if needed, emit the old field as well during dual-write.
4. Verify the adoption rate of the new field and reconcile values.
5. Update dashboards, alerts, queries, and export contracts.
6. Stop emitting the old field once consumers have migrated.
7. **Contract:** remove the old field in a later release after confirming zero remaining consumer dependencies.

For example, renaming `gen_ai.input.tokens` to a new internal field `app.ai.usage.input_tokens` should not immediately break dashboards reading the old series. Maintain mapping or dual-publishing during the planned window.

For OpenTelemetry semantic conventions, prefer names and semantics matching your chosen convention version. Never invent names that look like standard conventions while carrying different meanings.

## 7. Versioning Rubrics as Immutable Artifacts

A rubric is an evaluation contract. A rubric may contain:

- name and version;
- evaluation objective;
- criteria and definitions;
- scoring scale;
- weights;
- pass/fail threshold;
- policy for missing context;
- judge instructions;
- positive/negative examples;
- checksum and effective date.

Never edit a published rubric's contents while keeping the same version. If weights or thresholds change, create a new version. Even for typo fixes that do not alter semantics, record a revision/changelog and checksum so the exact evaluated content remains provable.

### Example Versioned Rubric

```yaml
rubric:
  id: rag-answer-quality
  version: 5
  effectiveFrom: "2026-11-27"
  scoreRange:
    min: 0
    max: 1
  criteria:
    - id: relevance
      weight: 0.35
      description: "Answer directly addresses the question"
    - id: groundedness
      weight: 0.40
      description: "Claims are supported by context"
    - id: citation
      weight: 0.15
      description: "Citations match source documents"
    - id: completeness
      weight: 0.10
      description: "No essential information omitted"
  passThreshold: 0.80
  missingContextPolicy: insufficient_evidence
```

This is an illustrative application schema, not a default Spring AI configuration. The application must validate weights, score ranges, thresholds, and criterion IDs before use.

## 8. Separating Raw Criterion Scores and Aggregate Scores

Storing only a total score obscures which criterion changed under a new rubric. Persist per-criterion raw scores alongside the aggregate score and scoring version.

Example:

```json
{
  "rubricVersion": "rag-rubric-5",
  "scores": {
    "relevance": 0.90,
    "groundedness": 0.80,
    "citation": 0.60,
    "completeness": 1.00
  },
  "weights": {
    "relevance": 0.35,
    "groundedness": 0.40,
    "citation": 0.15,
    "completeness": 0.10
  },
  "aggregateScore": 0.825,
  "passThreshold": 0.80,
  "passed": true,
  "scoringVersion": "weighted-mean-1"
}
```

The aggregate score in the example is computed as:

```text
0.90 × 0.35
+ 0.80 × 0.40
+ 0.60 × 0.15
+ 1.00 × 0.10
= 0.825
```

If a rubric adds criteria, adjusts weights, or shifts thresholds, old and new aggregate scores cannot be compared directly without accounting for the formula. Keeping raw criterion scores enables recomputing aggregates under another scoring version when underlying data suffices.

If a new rubric introduces a criterion never measured in older results, do not backfill it with 0 or 1. Re-run the judge against the original artifact or mark the criterion unavailable.

## 9. Versioning Judge Prompts and Judge Models

A rubric may remain unchanged while the judge prompt or judge model changes. Both also affect verdicts.

Persist:

- prompt template version and checksum;
- judge model profile;
- actual provider/model ID if returned in responses;
- model options such as temperature, max output tokens, and response format;
- evaluator implementation version;
- timeout/retry policy if it affects outcomes;
- structured output/parser version.

Model alias names can point to newer model snapshots over time. If the provider does not return an immutable model ID, store the configured alias, provider, timestamp, and application-managed deployment revision; never claim an alias is an immutable snapshot.

Changing the judge model requires its own benchmark. Never bundle a judge model change with a rubric change and attribute all score differences to the rubric.

## 10. Datasets and Context Snapshots Must Also Be Versioned

A new rubric can appear better solely because the dataset changed or retrieval returned different context. For fair comparison, version:

- dataset case sets;
- expected labels and human adjudications;
- document corpus/index snapshots;
- embedding model/version;
- chunking strategy;
- retrieval top-k, filters, and reranker;
- context snapshots or immutable references to the context used.

When evaluating previously generated answers, use the actual context supplied to the model. Re-running retrieval against a new index constitutes a pipeline experiment, no longer a pure rubric comparison.

Dataset versions should be immutable. If expected answers or human review labels are corrected, create a new version and record a changelog.

## 11. Persisting Evaluation Results with Provenance

Result records should be immutable once completed; re-runs create a new record linked to the previous run. Illustrative PostgreSQL SQL schema:

```sql
CREATE TABLE evaluation_result (
    evaluation_id UUID PRIMARY KEY,
    logical_request_id VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    status VARCHAR(32) NOT NULL,

    application_version VARCHAR(64) NOT NULL,
    instrumentation_version VARCHAR(64),
    telemetry_schema_version VARCHAR(64),

    generation_model_profile VARCHAR(128),
    generation_model_id VARCHAR(128),
    generation_prompt_version VARCHAR(64),
    retrieval_pipeline_version VARCHAR(64),

    evaluator_name VARCHAR(64) NOT NULL,
    evaluator_version VARCHAR(64),
    rubric_version VARCHAR(64) NOT NULL,
    rubric_checksum VARCHAR(96),
    judge_model_profile VARCHAR(128),
    judge_model_id VARCHAR(128),

    dataset_version VARCHAR(128),
    normalization_version VARCHAR(64),
    scoring_version VARCHAR(64),

    aggregate_score NUMERIC(8, 5),
    passed BOOLEAN,
    result_payload JSONB
);
```

This is a reference schema; add indexes, retention, access policies, and migrations matching actual workloads. Do not store raw prompts/contexts inside `result_payload` without explicit purpose, access controls, and retention rules. Store references to securely managed artifacts instead.

### Never Overwrite Old Results

When running rubric v5 on an answer already scored under v4:

- preserve the v4 evaluation record untouched;
- insert a new evaluation record for v5;
- link both records via `logical_request_id` or a parent evaluation ID;
- explicitly record the run reason: shadow, canary, replay, or production;
- never overwrite the old verdict with the new verdict.

This enables comparing the exact same answer under both rubrics without losing history.

## 12. Schema Compatibility for the Result Store

When adding version fields, apply expand-and-contract:

- add nullable columns or defaults with clear semantics;
- deploy readers tolerating null/legacy rows;
- deploy writers populating the new version;
- backfill only when values can be determined reliably;
- never guess historical versions from application versions without proof;
- after the compatibility window, tighten constraints and drop legacy read paths.

Never stamp `rubric_version=latest` on old records; `latest` shifts over time and obscures which rubric actually executed.

If a historical field cannot be recovered, keep `UNKNOWN` or null with provenance rather than fabricating a version.

## 13. Shadow Evaluation: Scoring in Parallel Without Impacting Users

Shadow evaluation runs a candidate rubric/judge on the same answer and context, persisting the new verdict solely for comparison. Shadow results never drive responses or business actions.

```mermaid
flowchart TD
    R["Generation answer + context"] --> P["Evaluation dispatcher"]
    P --> O["Current rubric v4"]
    P --> N["Candidate rubric v5 (shadow)"]
    O --> S["Serving quality record"]
    N --> H["Shadow result store"]
    S --> C["Paired comparison"]
    H --> C
    C --> D["Human review / release decision"]
```

Advantages:

- identical inputs eliminate differences from traffic populations;
- new rubrics can be tested on authorized live traffic;
- serving decisions remain unaffected;
- judge latency and cost can be measured prior to rollout.

The downside is increased judge calls and cost. Cap sampling, concurrency, and retention. If the candidate rubric uses a different model, record both rubric version and judge profile to isolate effects.

## 14. Canary Rollout: Gradually Increasing Adoption of a New Rubric

After shadowing, roll out via canary:

1. 1% of evaluation jobs use the new rubric.
2. Compare pass rates, criterion scores, error rates, and judge latency.
3. Ramp to 5%, 10%, 25% if no regressions appear.
4. Expand across environments, model profiles, or use cases.
5. Shift to 100% after passing release gates with a verified rollback plan.

These percentages are examples. Choose sample sizes based on score variance and minimum detectable effect. At low traffic, 1% may yield too few samples to draw conclusions.

Using a stable hash of `logical_request_id` keeps a request in the same cohort across retries. However, when comparing old vs. new rubrics, paired shadow evaluation on identical inputs is usually more informative than splitting two independent request groups.

## 15. Comparing Paired Evaluation vs. Cohort Evaluation

Two comparison modes answer different questions:

| Approach | Question | Risk |
| --- | --- | --- |
| Paired evaluation | On the exact same answer/context, how do rubrics or judges differ? | Extra judge calls; potential judge order/bias effects |
| Cohort evaluation | Does traffic group A/B differ in quality? | Cohorts may differ in difficulty, language, or use case |
| Golden dataset replay | On a fixed test set, does the new release regress? | Dataset may not reflect live traffic |
| Human adjudication | Which judge aligns closer with human judgment? | Time-consuming, requires consistent guidelines |

For rubric changes, paired evaluation is usually the right first step: hold answer/context/dataset constant and vary one variable under test. For generation prompt/model changes, run the entire pipeline since outputs differ; use the same input set for comparison.

Never compare raw pass rates of two cohorts with differing distributions without stratifying by use case, language, model, and difficulty.

## 16. Validating a New Rubric via Human Calibration

LLM-as-a-judge is not ground truth. A new rubric can make the judge agree more with the revised prompt while drifting away from domain experts.

A calibration workflow:

1. Select a representative sample plus hard/edge cases.
2. Collect human labels or adjudications following written guidelines.
3. Run both old and new rubrics on the same sample.
4. Measure agreement between judge and humans.
5. Inspect confusion matrices, false passes, and false fails.
6. Break down by criterion, language, use case, and context length.
7. Check stability via repeated runs on a subset if judge outputs vary.
8. Record decisions and acceptance thresholds before rollout.

Metrics can include accuracy, precision, recall, F1, Cohen’s kappa, or Krippendorff’s alpha depending on label type and rater count. For continuous scores, examine correlation and calibration error; never rely on a single metric alone.

## 17. Decoupling Rubric Version from Scoring Implementation

The rubric defines criteria/weights/thresholds. The scoring implementation converts raw criterion scores into an aggregate score/pass-fail verdict. Both can change independently.

Example:

- rubric v5: relevance 0.35, groundedness 0.40, citation 0.15, completeness 0.10;
- scoring v1: weighted mean;
- scoring v2: if a mandatory criterion is missing, verdict becomes insufficient evidence rather than averaging.

If scoring code changes while the rubric stays fixed, record a new `scoring_version`. If the rubric changes while the scoring algorithm stays fixed, still bump `rubric_version`.

Never overwrite historical scores when scoring code changes. Create new derived scores from raw criterion scores, recording `derived_from_evaluation_id` and `scoring_version`.

## 18. Deploying a New Instrumentation Version

An instrumentation release should progress through these steps:

1. Finalize the metric/span contract and semantics.
2. Bump the schema version if meaning or contract changes.
3. Check cardinality and payload sizes.
4. Add consumer/dashboard support before producers emit new fields.
5. Run contract tests on span/metric fixtures.
6. Deploy a canary instance.
7. Compare metric counts, units, missingness, and exporter errors.
8. Dual-publish old/new metrics if renames require a transition window.
9. Verify dashboards/alerts read the right series.
10. Expand rollout.
11. Deprecate old fields per published schedule.
12. Remove legacy code once no consumers depend on it.

### Never Change Units in Place

Suppose an old metric recorded milliseconds while the new build emits seconds under the exact same name. Dashboards can be off by 1,000× without throwing any schema error. Create a new metric with explicit units, dual-write, and migrate queries on a planned schedule.

## 19. Deploying a New Rubric Version

A rubric rollout can follow these phases:

| Phase | Activities | Exit Criteria |
| --- | --- | --- |
| Draft | Define criteria, score range, weights, thresholds | Spec review completed |
| Offline validation | Golden dataset, human labels, calibration | No regressions beyond thresholds |
| Shadow | Score in parallel on identical output/context | Sufficient paired sample collected |
| Canary | Subset of evaluation jobs use new rubric | Metrics stable, cost/latency within budget |
| General availability | Switch default | Release gate passed |
| Deprecation | Phase out legacy rubric | Zero new jobs depend on it |
| Archive | Preserve spec, prompt, checksum, benchmarks | Historical traceability intact |

If a rubric drives business-impacting decisions, rollout requires domain-owner sign-off. Never promote a default solely because mean score rose; inspect false passes/false fails and critical case slices.

## 20. How Should Dashboards and Metrics Be Versioned?

Slice analysis along bounded dimensions:

- application version;
- instrumentation version;
- telemetry schema version;
- rubric version;
- judge model profile;
- prompt version;
- retrieval pipeline version;
- dataset/cohort;
- evaluator type;
- environment.

Store these dimensions in the result store and trace resource/span attributes. For Prometheus, use only labels with controlled value sets. Never use checksums, job IDs, trace IDs, request IDs, or dataset case IDs as labels.

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `app.ai.evaluation.completed` | Completed evaluation count |
| `app.ai.evaluation.failed` | Failed evaluation count |
| `app.ai.evaluation.score` | Score distribution |
| `app.ai.evaluation.pass` | Pass/fail counts |
| `app.ai.evaluation.duration` | Judge/evaluator duration |
| `app.ai.evaluation.cost` | Cost by currency/workload |
| `app.ai.instrumentation.missing_usage` | Operations unexpectedly missing usage |
| `app.ai.telemetry.schema_mismatch` | Events failing schema validation |

Metric names are illustrative application conventions, not built-in Spring AI meters. Define units, types, labels, and aggregations before registering.

## 21. Release Gates: Deciding Whether to Continue Rollout

A release gate may evaluate:

- metric/span schema contract compatibility;
- missing usage rate does not rise unexpectedly;
- exporter failure/drop rates remain within budget;
- new rubric clears thresholds on the golden dataset;
- false pass rate does not exceed allowed limits;
- human agreement does not regress;
- judge latency/cost remain within budget;
- no critical cohort regresses;
- result provenance is complete and queryable;
- rollback has been rehearsed or can execute safely.

Never use overall pass rate as the sole gate. A rubric can raise pass rates simply by grading leniently while losing the ability to catch hallucinations.

### Example Policy

```yaml
releaseGate:
  instrumentation:
    schemaContract: required
    maxDroppedSpanRate: 0.001
    maxMissingUsageIncrease: 0.02
  evaluation:
    datasetVersion: rag-golden-2026-11-02
    minHumanAgreement: 0.85
    maxFalsePassIncrease: 0.01
    maxJudgeCostIncrease: 0.15
  rollout:
    canaryPercent: 5
    requireShadowComparison: true
    rollbackOnCriticalRegression: true
```

This is an illustrative policy. Thresholds must be derived from your baseline and product risk tolerance; never treat sample numbers as universal defaults.

## 22. Rolling Back Instrumentation and Rubrics

Instrumentation rollback:

- route traffic back to the prior release/schema;
- keep dashboards able to query both old and new series during transition;
- never delete historical metrics/results;
- if dual-write stopped, check whether consumers still require the new series;
- never invert semantics of a new metric to mimic an old metric.

Rubric rollback:

- revert the default evaluation policy to the previous rubric version;
- retain results already scored under the new rubric with their version tags;
- never rewrite new verdicts into old verdicts;
- handle in-flight jobs per explicit policy: let started versions finish or cancel and re-enqueue under the reverted version;
- record rollback reason and cohort scope.

Rolling back application code does not require immediately rolling back the database schema. Use expand-and-contract so old and new code read the schema concurrently during transition. Avoid destructive migrations while result records still need provenance.

## 23. Playbook: Investigating Sudden Shifts in Scores or Telemetry

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Scores drop after deploy | Prompt, model, retrieval, or rubric changed | Version manifest and paired replay |
| Pass rate spikes unexpectedly | Threshold lowered or lenient judge prompt | Rubric checksum, scoring version |
| Token usage shifts | Instrumentation mapping/unit changed | Schema version and raw provider metadata |
| Metrics disappear | Rename/tag/schema incompatibility | Registry, exporter, and dashboard queries |
| Trace volume spikes | Sampling policy or span count changed | Sampling policy version |
| Judge cost spikes | Sample rate, context length, retries, or model changed | Judge profile, usage, and evaluation counts |
| Cohort scores diverge | Population mix shifted | Stratify by use case/language/model |
| Historical results untraceable | Missing version fields | Result schema and release manifest |
| Dual-run disagreement high | Rubric semantics or judge variance | Criterion-level comparison and human review |

Procedure:

1. Pinpoint when the shift started.
2. Compare application/instrumentation/rubric/prompt/model/dataset versions.
3. Inspect raw metadata and schema contracts.
4. Replay on identical fixtures.
5. Separate paired results from cohort results.
6. Measure criterion-level scores and human agreement.
7. Check cost, latency, missingness, and drops.
8. Roll back only the component causing the regression.
9. Log incident/change records and update release gates.

## 24. Hands-On Exercises

1. **Version axes:** a deploy changes the prompt and metric mapping without changing the judge model. Which versions should increment?
2. **Metric schema:** why must milliseconds never be switched to seconds under the same metric name?
3. **Expand-and-contract:** design a migration adding `rubric_version` to the result store while still reading legacy rows.
4. **Rubric immutability:** citation weight changes from 0.10 to 0.20. Why is a new version required?
5. **Paired evaluation:** describe how to run rubric v4 and v5 on the exact same answer/context.
6. **Cohort bias:** v5 pass rate is higher than v4, yet v5 received easier questions. How do you investigate?
7. **Judge drift:** the rubric didn't change, yet the provider's model alias points to a newer snapshot. What must be recorded?
8. **Dataset version:** expected labels change after human review. Why not mutate the old dataset version?
9. **Scoring:** the rubric stores raw criterion scores, while the aggregate algorithm changes. Which version is needed?
10. **Instrumentation canary:** deploy a new metric to 5% of instances. Which signals should you compare?
11. **Cardinality:** why should checksums, request IDs, and case IDs not become Prometheus labels?
12. **Release gate:** design a gate for a new rubric that risks raising false passes.
13. **Rollback:** several jobs are running rubric v5 when you decide to roll back to v4. How do you handle in-flight jobs?
14. **Human calibration:** pick suitable agreement metrics for pass/fail labels and continuous scores.
15. **Provenance:** list the minimum metadata needed to reproduce an evaluation result six months later.

## References

- [Spring AI 2.1.0 – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): model observations, GenAI metrics/traces, attributes, and cardinality.
- [OpenTelemetry – Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): telemetry naming, attributes, and semantic conventions.
- [OpenTelemetry – Resource SDK](https://opentelemetry.io/docs/specs/otel/resource/sdk/): resource attributes tied to service/process/deployment.
- [Prometheus – Metric and Label Naming](https://prometheus.io/docs/practices/naming/): metric names, units, and labels.
- [Spring Boot – Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registries, meters, and exporters.
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): managing configuration by profile and environment.

> **Implementation Note:** Version IDs, manifests, rubric schemas, SQL tables, `app.ai.*` metrics, and release gates in this lesson are illustrative application designs, not default Spring AI schemas. Finalize your project's contracts and version policies, test consumer/producer compatibility, keep artifacts immutable, and run paired replays before switching defaults. This article is an implementation guide and does not represent rollout or benchmark results on a live system.
