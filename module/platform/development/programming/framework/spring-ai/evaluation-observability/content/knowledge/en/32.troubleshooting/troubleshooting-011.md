# Strong Overall Score While One Scenario Subgroup Degrades

Dashboards may show overall PASS rate climbing from 88% to 93%, while refund-policy questions, complex Vietnamese queries, or tool lookups in edge states are answered worse. Looking only at a single aggregate number allows regressions in critical subgroups to be hidden by large numbers of improving easy cases.

This is a common failure mode when evaluating Spring AI applications: aggregate metrics do not uniformly represent every task type, difficulty level, language, document source, or tool path. Causes can come from shifts in data distribution, a bug isolated to one pipeline, evaluator drift, uneven coverage, or score aggregation logic.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality with datasets, relevance criteria, fact checking, and RAG/tool-calling tests; while observing metrics, traces, cost, and latency across prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Spot situations with a strong aggregate score yet a subgroup regression.
2. Distinguish genuine regressions from shifts in case mix, sample size, or evaluation coverage.
3. Segment by task type, difficulty, locale, criterion, retrieval source, and tool family.
4. Detect Simpson's paradox and compute standardized rates against a fixed reference mix.
5. Inspect evaluator drift, rubric versions, and differences across `PASS`, `FAIL`, `INCONCLUSIVE`, and `SKIPPED`.
6. Use PromQL and result-store queries to drill down.
7. Combine metrics, traces, evaluation evidence, and business outcomes to isolate root causes.
8. Identify business-meaningful regressions and prioritize by severity and sample confidence.
9. Set up subgroup alerts and release gates without letting cardinality grow unchecked.
10. Propose corrective actions and verify them on the exact same dataset/cohort.

## 2. Recognizing Symptoms

Typical pattern:

- Overall PASS rate rises.
- Overall mean score rises.
- One group of cases shows critical failures or sharp score drops.
- Certain task types show higher latency/cost.
- Evaluator coverage may vary across groups.

Example:

| Metric | Baseline | Candidate | Observation |
| --- | ---: | ---: | --- |
| Overall PASS rate | 88% | 93% | Looks better |
| Policy refund PASS | 94% | 76% | Major regression |
| General FAQ PASS | 91% | 97% | Improved |
| Order lookup PASS | 89% | 90% | Roughly steady |
| Evaluator coverage | 99% | 92% | Candidate misses more results |
| p95 tool latency | 420 ms | 780 ms | Tool path slower |

These numbers are illustrative. You cannot conclude root cause from this table alone. Check denominators, case mix, evaluator versions, coverage, and evidence for each subgroup.

### 2.1. Warning Signs

Investigate a subgroup regression whenever any of these appear:

- Overall PASS rises while one task type drops past tolerance.
- Mean score rises while the share of scores below a critical threshold increases.
- Critical cases `FAIL` even though the aggregate SLO is still met.
- The candidate has a higher share of easy cases than baseline.
- One locale, document family, or tool family shows rising error rates.
- One subgroup has higher evaluator timeout/skip rates than others.
- Business success drops even while technical success rises.

### 2.2. Do Not Stop at the Summary Dashboard

Summary dashboards are detection signals. They cannot tell you:

- Which subgroup degraded.
- Which release introduced the regression.
- Whether model quality or the evaluator changed.
- Whether sample size is insufficient.
- Whether the impact hurts business outcomes.

Move from aggregate views to segmented views and case-level evidence.

## 3. General Investigation Workflow

Investigate in order to avoid misattribution:

~~~mermaid
flowchart TD
    A["Aggregate score looks healthy"] --> B["Validate telemetry and denominator"]
    B --> C["Compare case mix and coverage"]
    C --> D["Slice by bounded segments"]
    D --> E["Check subgroup sample size and uncertainty"]
    E --> F["Verify dataset, rubric and evaluator versions"]
    F --> G["Inspect failed cases, traces and business evidence"]
    G --> H["Identify failing pipeline stage"]
    H --> I["Apply targeted fix"]
    I --> J["Re-run same cohort and regression suite"]
    J --> K["Release gate by aggregate + subgroup + critical cases"]
~~~

Each step needs evidence. If telemetry is missing or denominators are untrustworthy, stop interpreting quality scores until data integrity is fixed.

## 4. Step 1 — Verify Metrics and Denominators

First confirm aggregate and subgroup metrics are computed under identical definitions.

### 4.1. Checking Verdict Taxonomy

An evaluation result can be:

- `PASS`: criterion satisfies the rubric.
- `FAIL`: criterion does not satisfy the rubric.
- `INCONCLUSIVE`: evaluator lacks sufficient evidence to decide.
- `NOT_APPLICABLE`: criterion does not apply to the case.
- `SKIPPED`: criterion was selected yet not executed/graded.
- `ERROR`/`TIMEOUT`: evaluator attempt failed technically.

Never fold evaluator `ERROR`/`TIMEOUT` into quality `FAIL`. Never omit `SKIPPED` or `INCONCLUSIVE` from reports without reporting coverage.

### 4.2. Defining PASS Rate

For criteria with binary verdicts:

\[
\text{PASS rate}
=\frac{\text{PASS}}{\text{PASS}+\text{FAIL}}
\]

This is the rate over decided binary outcomes. It does not expose how many cases went ungraded.

### 4.3. Defining Evaluation Coverage

A useful coverage metric:

\[
\text{Coverage}
=\frac{\text{PASS}+\text{FAIL}+\text{INCONCLUSIVE}}
{\text{Selected applicable case-criteria}}
\]

`NOT_APPLICABLE` must be filtered out during eligibility selection before building selected applicable case-criteria. `SKIPPED` does not count as evaluated. If your pipeline has additional statuses, document them explicitly in the metric contract.

### 4.4. Checking Numerators/Denominators per Segment

For each subgroup, record at least:

- Selected case-criteria.
- `PASS`.
- `FAIL`.
- `INCONCLUSIVE`.
- `SKIPPED`.
- Evaluator timeout/error.
- Coverage.
- PASS rate over decided cases.

Never compare the PASS rate of a group with 20 decided cases directly against a group with 2,000 cases while ignoring uncertainty.

## 5. Step 2 — Check Case Mix and Simpson's Paradox

An aggregate rate is a weighted average by each group's case count. If group weights shift, the aggregate can improve even while a subgroup drops.

### 5.1. Simpson's Paradox Example

Suppose a dataset has two groups:

| Group | Baseline PASS | Baseline Total | Baseline Rate | Candidate PASS | Candidate Total | Candidate Rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Common questions | 90 | 100 | 90% | 864 | 900 | 96% |
| Complex scenarios | 80 | 100 | 80% | 60 | 100 | 60% |
| **Total** | **170** | **200** | **85%** | **924** | **1,000** | **92.4%** |

The aggregate climbed from 85% to 92.4%, yet complex scenarios dropped from 80% to 60%. The candidate has a far larger share of common questions, so the easy group masked the regression.

### 5.2. Comparing Under Equal Weights

Using the baseline mix as reference (50% common, 50% complex):

\[
\text{Baseline standardized}=0.5(90\%)+0.5(80\%)=85\%
\]

\[
\text{Candidate standardized}=0.5(96\%)+0.5(60\%)=78\%
\]

Under identical weights, the candidate dropped by 7 percentage points. This answers the question: "if both releases handled the exact same scenario mix, how would they compare?"

### 5.3. Distinguishing Three Figures

Reports should place side-by-side:

1. Observed aggregate rate: rate under each release's actual traffic/dataset distribution.
2. Segment rates: individual rates per subgroup.
3. Standardized rate: composite rate using a fixed reference mix.

Observed aggregate reflects real workload. Standardized rates enable fair comparison when mixes differ. Never substitute one figure for the others.

### 5.4. Choosing Reference Weights

A reference mix can be:

- An approved baseline dataset.
- A fixed benchmark.
- Target product task-type proportions.
- A standardized distribution agreed upon by product/data owners.

Never alter reference weights between reports when tracking long-term trends. Record the weighting scheme version in every report.

### 5.5. Never Take an Unweighted Average of Subgroup Rates Arbitrarily

A simple unweighted mean of subgroup rates only makes sense when every subgroup is intentionally weighted equally. If the goal is reflecting traffic, use denominator-weighted averages. If the goal is comparing releases on a fixed mix, use published reference weights.

## 6. Step 3 — Pick Meaningful, Low-Cardinality Segments

Segment to isolate root causes, without turning every attribute into a metric label.

### 6.1. Commonly Useful Segmentation Dimensions

| Dimension | Bounded Value Examples | Investigation Question |
| --- | --- | --- |
| `task_type` | `policy`, `order_lookup`, `refund`, `general_chat` | Which pipeline degraded? |
| `difficulty` | `simple`, `medium`, `complex` | Are hard cases affected? |
| `locale` | `vi`, `en`, `other` | Is there a language-specific regression? |
| `criterion` | `relevance`, `groundedness`, `fact_check` | Which quality aspect dropped? |
| `retrieval_source` | `policy_kb`, `faq_kb`, `none` | Which knowledge source has issues? |
| `tool_family` | `order`, `refund`, `account`, `none` | Which tool path is failing? |
| `release_channel` | `stable`, `canary` | Does candidate differ from stable? |
| `answer_mode` | `grounded`, `abstain`, `handoff` | Which behavior shifted? |

Taxonomies must be allowlisted and owned. Collapse rare values into `other` where appropriate.

### 6.2. Dimensions That Must Not Be Metric Labels

Do not use:

- `case_id`, `run_id`, `trace_id`.
- `user_id`, `conversation_id`, arbitrary tenant IDs.
- Raw queries, prompts, answers, or document text.
- Order IDs, URLs, citation URLs.
- Exception messages or arbitrary tool arguments.
- Unbounded per-commit model/prompt versions.

Store those in an evaluation store, warehouse, or scrubbed trace attributes. The metric backend keeps only bounded taxonomies.

### 6.3. Estimate Cardinality Before Adding Labels

Potential series grow as the product of label combinations. For instance, 5 task types × 3 difficulties × 3 locales × 6 criteria × 4 verdicts already produces 1,080 combinations per metric family before multiplying by instances and histogram buckets.

Add a dimension only when it answers a clear operational question. Use batch analysis inside the result store for finer dimensions rather than pushing everything into Prometheus.

## 7. Step 4 — Check Sample Size and Uncertainty

A low subgroup rate can reflect a true regression or simply a tiny sample.

### 7.1. Always Report Counts Alongside Rates

Example:

- Group A: 19/20 PASS = 95%.
- Group B: 180/200 PASS = 90%.

A 5 percentage-point gap is insufficient to declare Group A better without examining uncertainty. Reports need numerators, denominators, and suitable intervals.

### 7.2. Wilson Confidence Interval

For binary proportions, the Wilson interval is usually more stable than normal approximations when samples are small or rates sit near 0 or 1. Given \(\hat p=x/n\), standard quantile \(z\), and sample size \(n\):

\[
\text{Center}=
\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}}
\]

\[
\text{Half-width}=
\frac{z}{1+\frac{z^2}{n}}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}
\]

The interval is Center ± Half-width. Pick confidence level and method before comparing; when testing many subgroups simultaneously, account for multiple comparisons.

If multiple cases come from the same conversation/task or are paired between baseline and candidate, simple binomial independence assumptions may not hold. Use paired analysis or bootstrap by independent unit (e.g., task/conversation) and document the method in the report.

### 7.3. Practical Significance and Statistical Uncertainty

A statistically significant gap is not automatically product-significant. Conversely, a large regression on critical cases must not be ignored just because the sample is small.

Define:

- Minimum sample size for automated decisions.
- Regression tolerance per criterion.
- Critical case policy.
- Confidence interval or bootstrap method.
- When results are `INCONCLUSIVE` and need more data.

### 7.4. Do Not Stop at p-Values

Report effect sizes (percentage-point differences or score differences), intervals, and case counts. On small benchmark datasets, reading every changed case is often more informative than relying on p-values alone.

## 8. Step 5 — Verify Evaluator and Rubric

A subgroup regression can stem from an evaluator that changed or behaves unevenly.

### 8.1. Inspect Version Lineage

Compare baseline vs. candidate:

- Dataset version/checksum.
- Rubric version.
- Judge model/version.
- Judge prompt version.
- Evaluator implementation version.
- Scoring thresholds.
- Sampling policy.
- Parsing/schema validation version.

If the judge model changed at the same time as the answer model, score drops cannot yet be blamed on the application.

### 8.2. Check Evaluator Coverage per Subgroup

An evaluator may time out more often on long outputs, specific locales, or large tool traces. Counting only cases with verdicts can make hard groups look artificially better because difficult cases drop out of the denominator.

Compare coverage and timeout/error rates across identical subgroups. If coverage diverges sharply, mark quality results as unreliable.

### 8.3. Calibration Sample

Take a stratified human-labeled sample:

- Consistently `PASS` cases.
- Consistently `FAIL` cases.
- Cases whose verdict recently flipped.
- Critical cases.
- Cases stratified by locale/difficulty/task type.

Run both old and new evaluators on the same sample. Compare agreement, false pass, false fail, and inconclusive rates per subgroup.

### 8.4. Rubric Ambiguity

If two evaluators interpret a criterion differently, inspect the rubric:

- Is required evidence clearly defined?
- Are positive/negative examples included?
- Are partial-answer rules explicit?
- Does it distinguish missing evidence from contradiction?
- Does it state clearly when abstain/handoff is the expected behavior?

Never modify a rubric mid-comparison. Create a new rubric version and rerun both baseline and candidate.

## 9. Step 6 — Segment with PromQL

Prometheus fits bounded dimensions tracked continuously. Before relying on queries, verify metric exposition has the exact label keys and meter semantics.

### 9.1. PASS Rate by Task Type and Difficulty

Assuming the metric has bounded labels `task_type`, `difficulty`, and `criterion`:

~~~promql
sum by (task_type, difficulty, criterion) (
  increase(app_ai_eval_criterion_completed_total{verdict="pass"}[1h])
)
/
sum by (task_type, difficulty, criterion) (
  increase(app_ai_eval_criterion_completed_total{verdict=~"pass|fail"}[1h])
)
~~~

This query returns hourly rates per subgroup. If a subgroup has zero decided cases, the result is No Data; never convert it to 100%.

If the query yields 100% while the result store contains `FAIL`s, that is a telemetry/mapping regression. Inspect raw exposition, verdict label mapping, and reconcile Counters against committed case-criterion records; high coverage does not automatically prove every verdict was exported accurately.

### 9.2. Coverage by Subgroup

Assuming the runner increments Counter `app.ai.eval.criterion.selected` for each selected applicable case-criterion:

~~~promql
sum by (task_type, difficulty, criterion) (
  increase(app_ai_eval_criterion_completed_total{
    verdict=~"pass|fail|inconclusive"
  }[1h])
)
/
sum by (task_type, difficulty, criterion) (
  increase(app_ai_eval_criterion_selected_total[1h])
)
~~~

Coverage here divides criteria with valid evaluator outcomes by selected applicable criteria. `SKIPPED` and evaluator `ERROR`/`TIMEOUT` are excluded from the numerator; track them separately to explain gaps.

### 9.3. Inconclusive Rate

~~~promql
sum by (task_type, difficulty, criterion) (
  increase(app_ai_eval_criterion_completed_total{
    verdict="inconclusive"
  }[1h])
)
/
sum by (task_type, difficulty, criterion) (
  increase(app_ai_eval_criterion_completed_total{
    verdict=~"pass|fail|inconclusive"
  }[1h])
)
~~~

If `inconclusive` climbs specifically for one locale or long-output group, check evaluator timeouts, evidence extraction, and rubrics.

### 9.4. Mean Score by Subgroup

~~~promql
sum by (task_type, difficulty, criterion) (
  increase(app_ai_eval_score_sum[1h])
)
/
sum by (task_type, difficulty, criterion) (
  increase(app_ai_eval_score_count[1h])
)
~~~

Record only valid scores in the `DistributionSummary`. Mean must accompany score count, verdict rates, and coverage. Never use mean to replace PASS rate.

### 9.5. Tool Error Rate by Tool Family

~~~promql
sum by (tool_family, task_type) (
  rate(app_ai_tool_execution_total{outcome=~"timeout|error"}[15m])
)
/
sum by (tool_family, task_type) (
  rate(app_ai_tool_execution_total[15m])
)
~~~

If tool errors climb for `refund` while `order_lookup` remains stable, investigate the refund service, schema/policy, or permission paths. This query works only if the meter carries both labels.

### 9.6. Checking Sample Counts per Subgroup

~~~promql
sum by (task_type, difficulty, criterion) (
  increase(app_ai_eval_criterion_completed_total{
    verdict=~"pass|fail"
  }[24h])
)
~~~

Use this query to show denominators. Dashboards should display counts next to rates and flag subgroups below minimum sample size.

### 9.7. Limits of PromQL When Analyzing Case Mix

PromQL excels at time series and bounded labels. Reference-weight standardization, bootstrap confidence intervals, case-level diffs, and multi-version metadata joins usually belong in an SQL/analytics warehouse or evaluation result store.

Never add case ID, run ID, or prompt hash as labels just to run an analytical query.

## 10. Deep Analysis in the Evaluation Result Store

The result store keeps each case-criterion outcome alongside lineage, enabling fine-grained dimensional analysis without blowing up metric cardinality.

### 10.1. Minimal Schema

A results table may include:

| Column | Meaning |
| --- | --- |
| `run_id` | Evaluation run reference |
| `release` | `stable`/`candidate` or release cohort |
| `case_id` | Synthetic/opaque case key |
| `task_type` | Task category |
| `difficulty` | `simple`/`medium`/`complex` |
| `locale` | `vi`/`en`/`other` |
| `criterion` | `relevance`/`groundedness`/`fact_check`/... |
| `verdict` | `PASS`/`FAIL`/`INCONCLUSIVE`/`SKIPPED` |
| `score` | Score if applicable |
| `rubric_version` | Rubric version |
| `evaluator_version` | Evaluator version |
| `dataset_version` | Dataset version |
| `trace_ref` | Scrubbed trace reference |

Case-level identifiers here serve joins/diagnostics in an access-controlled store; never copy them into metric labels.

### 10.2. Computing Subgroup Rates and Coverage

Illustrative SQL for an `evaluation_case_results` table:

~~~sql
SELECT
    release,
    task_type,
    difficulty,
    criterion,
    SUM(CASE WHEN verdict = 'PASS' THEN 1 ELSE 0 END) AS pass_count,
    SUM(CASE WHEN verdict = 'FAIL' THEN 1 ELSE 0 END) AS fail_count,
    SUM(CASE WHEN verdict = 'INCONCLUSIVE' THEN 1 ELSE 0 END) AS inconclusive_count,
    SUM(CASE WHEN verdict = 'SKIPPED' THEN 1 ELSE 0 END) AS skipped_count,
    SUM(CASE WHEN verdict IN ('PASS', 'FAIL') THEN 1 ELSE 0 END) AS decided_count,
    SUM(CASE WHEN verdict IN ('PASS', 'FAIL', 'INCONCLUSIVE') THEN 1 ELSE 0 END)
        AS evaluated_count,
    1.0 * SUM(CASE WHEN verdict = 'PASS' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN verdict IN ('PASS', 'FAIL') THEN 1 ELSE 0 END), 0)
        AS pass_rate
FROM evaluation_case_results
WHERE dataset_version = 'support-eval-v3'
  AND rubric_version = 'rubric-v2'
GROUP BY release, task_type, difficulty, criterion
ORDER BY task_type, difficulty, criterion, release;
~~~

This query assumes each row represents one selected applicable case-criterion with a terminal status, including `SKIPPED`. If the schema stores evaluator attempts separately, aggregate attempts first before joining to final criterion results to avoid counting a case multiple times.

### 10.3. Standardizing Against the Baseline Mix

When candidate and baseline have differing case mixes, compute reference weights from baseline and apply them to both releases:

~~~sql
WITH subgroup AS (
    SELECT
        release,
        task_type,
        difficulty,
        criterion,
        SUM(CASE WHEN verdict = 'PASS' THEN 1 ELSE 0 END) AS pass_count,
        SUM(CASE WHEN verdict IN ('PASS', 'FAIL') THEN 1 ELSE 0 END) AS decided_count
    FROM evaluation_case_results
    WHERE dataset_version = 'support-eval-v3'
      AND rubric_version = 'rubric-v2'
    GROUP BY release, task_type, difficulty, criterion
),
rates AS (
    SELECT
        release,
        task_type,
        difficulty,
        criterion,
        1.0 * pass_count / NULLIF(decided_count, 0) AS pass_rate,
        decided_count
    FROM subgroup
),
reference_weights AS (
    SELECT
        task_type,
        difficulty,
        criterion,
        1.0 * decided_count
            / SUM(decided_count) OVER (PARTITION BY criterion) AS weight
    FROM subgroup
    WHERE release = 'baseline'
      AND decided_count > 0
),
release_list AS (
    SELECT 'baseline' AS release
    UNION ALL
    SELECT 'candidate' AS release
)
SELECT
    l.release,
    w.criterion,
    CASE
        WHEN COUNT(r.pass_rate) <> COUNT(w.weight) THEN NULL
        ELSE SUM(w.weight * r.pass_rate)
    END AS standardized_pass_rate,
    COUNT(r.pass_rate) AS covered_strata,
    COUNT(w.weight) AS expected_strata
FROM release_list l
CROSS JOIN reference_weights w
LEFT JOIN rates r
  ON r.release = l.release
 AND r.task_type = w.task_type
 AND r.difficulty = w.difficulty
 AND r.criterion = w.criterion
GROUP BY l.release, w.criterion;
~~~

This is reference SQL for databases supporting window functions. Before using results:

- Verify all strata exist in both releases.
- The query returns `NULL` if the candidate lacks a stratum or has a `NULL` `pass_rate`; `covered_strata`/`expected_strata` indicate coverage completeness.
- If any subgroup rate is `NULL` or `decided_count` is 0, flag the standardized result as incomplete.
- This query standardizes per criterion independently. Do not sum scores/pass rates across distinct criteria when rubrics, scales, or importance differ; if a composite KPI is needed, define explicit criterion weights approved by the product owner.
- Candidate-only strata do not belong to the baseline reference set and are excluded from the standardized rate; report them separately and agree on new reference weights if including them in comparisons.

If the candidate misses a subgroup, reports must show the coverage gap instead of displaying an apparently complete standardized rate.

### 10.4. Separating Criterion and Task-Level Outcomes

One task may have multiple criteria. Never treat case-criterion row count as logical task count. To analyze business success, use a task-level table or aggregate a task verdict under a defined rule—for example, all mandatory criteria must `PASS` for a quality-qualified task.

## 11. Step 7 — Drill Down into Failed Cases and Traces

Once you know which subgroup dropped, pick representative and critical cases to inspect.

### 11.1. Strategic Case Selection

Prioritize:

1. Cases that newly flipped `PASS` → `FAIL`.
2. Critical cases with major business impact.
3. Cases with sharp score drops.
4. Evaluator `INCONCLUSIVE`/timeout cases.
5. Latency/cost outlier cases.
6. Consistently `PASS` cases as controls.

Do not read only the worst cases; controls help separate systemic bugs from input-specific traits.

### 11.2. Trace Timeline

For each case, inspect the chain:

~~~text
request accepted
  -> task classified
  -> retrieval query
  -> documents ranked
  -> context assembled
  -> model generation
  -> tool selection (if applicable)
  -> tool execution
  -> final answer
  -> evaluator execution
  -> business verification
~~~

Record duration, status, and trace/span reference at each step. Identify the first stage differing from baseline.

### 11.3. Checking Retrieval Regressions

For a RAG subgroup:

- Did query normalization change?
- Did metadata filters accidentally exclude documents?
- Did embedding model/index/chunking versions change?
- Did `topK` or the reranker change?
- Did document freshness/ACLs differ?
- Do retrieved chunks contain the needed facts?
- Did context assembly truncate evidence?

Cross-check retrieval ground truth and traces rather than reading only the final answer.

### 11.4. Checking Generation/Evaluator

If retrieved context is accurate yet the answer fails:

- Did prompts/system instructions change?
- Did context ordering or token truncation change?
- Did model version/parameters/provider routing change?
- Did output schemas/parsers drop fields?
- Were tool results fed back into the conversation properly?
- Is the judge rubric/prompt biased on this locale/format?

### 11.5. Checking Tool Paths

For a tool subgroup:

- Did the model pick the wrong tool or wrong arguments?
- Did the schema change required/optional fields?
- Did authorization/policy decisions validly reject calls?
- Did tool timeouts/retries rise?
- Did the tool return `ACCEPTED`/`PENDING` vs. committed?
- Did the business verifier query the source of truth at the right point?

Tool HTTP success does not guarantee business task success.

### 11.6. Privacy When Storing Evidence

Trace/evaluation records may contain prompts, answers, arguments, and retrieved content. Store only necessary evidence, redact sensitive data, enforce retention/access limits, and use opaque references. Never paste raw traces into unauthorized tickets or reports.

## 12. Matrix of Symptoms and Possible Causes

Use this matrix to pick where to investigate first. Entries are hypotheses that must be verified with evidence.

| Subgroup Symptom | Possible Cause | Evidence to Inspect |
| --- | --- | --- |
| Relevance drops in one locale | Query normalization, tokenizer, embedding, or locale prompt | Query, retrieved docs, embedding/index version |
| Groundedness drops in policy cases | Context missing facts, truncation, source document changed | Retrieval trace, context refs, claim evidence |
| Fact-check `FAIL` rises in refunds | Stale policy corpus or wrong tool/policy mapping | Ground truth, document version, business rules |
| Tool selection drops in one task type | Overlapping tool descriptions/schemas or routing prompt shift | Model tool proposals, schemas, selection evaluator |
| Tool timeouts rise in one family | Specific dependency, connection pool, retry storm | Tool spans, dependency metrics, timeout logs |
| `INCONCLUSIVE` rises on long outputs | Judge timeout, token limit, parser/evidence truncation | Evaluator duration, token usage, raw statuses |
| PASS rate rises while coverage drops | Hard cases skipped or evaluator failed to run | Selected/completed/skipped counts |
| Overall rate rises while subgroup drops | Case mix shifted / Simpson's paradox | Segment counts and standardized rates |
| Mean score steady while critical `FAIL` rises | Mean masks tail/critical cases | Score distribution, critical-case list |
| Business success drops while quality `PASS` holds | Tool/business verification, user workflow, or delayed outcome | Business events, source-of-truth state, task traces |

### 12.1. Locating the First Divergent Stage

Compare baseline and candidate on the exact same case:

1. Input/task classification.
2. Retrieval result set/ranking.
3. Context assembly.
4. Model output/tool proposal.
5. Tool execution.
6. Final answer.
7. Evaluator verdict.
8. Business verification.

The earliest differing stage is usually the best place to investigate. If every application stage matches while verdicts differ, inspect the evaluator/rubric first.

### 12.2. Separating Correlation from Root Cause

A subgroup showing high latency and low PASS rate does not prove latency caused lower quality. Latency may be a side effect of retries, verbose output, or a failing dependency. Use trace timelines and controlled changes to test hypotheses.

## 13. Prioritizing Regressions by Impact

Not all subgroup regressions carry equal risk.

### 13.1. Severity Matrix

| Level | Characteristics | Action |
| --- | --- | --- |
| Critical | Wrong business action, data leak, policy breach, or critical case `FAIL` | Stop rollout/rollback and fix immediately |
| High | Important subgroup drops past tolerance, affecting many tasks | Pause rollout, investigate within release window |
| Medium | Bounded regression with fallback and no guardrail breach | Schedule corrective work, increase monitoring |
| Low | Small gap, low sample size, or insufficient evidence | Monitor, collect more samples, avoid premature conclusions |

### 13.2. Weigh Both Impact and Confidence

Prioritize based on:

- Business impact when a case fails.
- Subgroup traffic/volume share.
- Magnitude of regression (percentage points/score).
- Confidence interval and sample size.
- Criterion criticality.
- Availability of a safe fallback/handoff.
- Reproducibility with a fixture.

A rare bug that could issue unauthorized refunds still demands Critical priority even when subgroup sample size is small.

### 13.3. Never Let Aggregate Pass Offset Critical Failures

Define a dedicated critical-case suite. One critical `FAIL` can block a release even when overall PASS rate beats target. Never use weighted averages to mask policy violations or business safety gate failures.

## 14. Choosing Corrective Actions by Root Cause

Once the earliest divergent stage is identified, fix that exact component while holding other variables steady to verify.

| Root Cause | Corrective Action | Verification |
| --- | --- | --- |
| Case mix shifted | Report observed + standardized rates; pin benchmark mix | Recompute with reference weights |
| Dataset/ground truth defect | Review labels/documents, version dataset | Rerun baseline and candidate with updated dataset |
| Retrieval regression | Fix chunking/filters/`topK`/reranker/index | Recall@k, MRR, context relevance |
| Locale regression | Normalize queries, inspect language-specific retrieval/prompts | Golden cases per locale |
| Prompt regression | Fix instructions, evidence ordering, abstention rules | Same dataset + critical cases |
| Model/provider change | Pin versions, canary, compare outputs/usage | Stratified quality, latency, cost |
| Tool selection/schema | Fix tool descriptions/schemas/policy routing | Tool selection/argument tests |
| Dependency/tool latency | Fix pools/timeouts/retries/circuit breakers | Tool p95/errors and business success |
| Evaluator drift | Calibrate judge, fix rubric/evaluator | Human-labeled agreement set |
| Low evaluator coverage | Fix queues/concurrency/quotas/timeouts | Coverage and evaluator error rates |
| Wrong business verification | Fix source-of-truth contract/idempotency | Business event integration tests |

### 14.1. Avoid Changing Multiple Variables Simultaneously

If you change prompt, model, retriever, and rubric at the same time, post-fix results cannot tell you which change helped. Split into small experiments or explicitly document multi-variable changes and attribution limits.

### 14.2. Preserve Regression Fixtures

Every case that exposed a regression should enter the regression suite after:

- Ground truth is reviewed.
- No customer data remains.
- Expected behavior is explicit.
- Criterion/rubric version is recorded.
- An owner is assigned to update when policies change.

Never add a case with wrong ground truth into the suite just to lock current output.

## 15. Subgroup Alerts and Release Gates

Subgroup alerts work well when taxonomies are stable, volumes are sufficient, and owners are clear.

### 15.1. Creating Recording Rules

Example:

~~~yaml
groups:
  - name: spring-ai-subgroup-quality
    interval: 5m
    rules:
      - record: app_ai_eval:pass_rate_6h
        expr: |
          sum by (task_type, difficulty, criterion) (
            increase(app_ai_eval_criterion_completed_total{verdict="pass"}[6h])
          )
          /
          sum by (task_type, difficulty, criterion) (
            increase(app_ai_eval_criterion_completed_total{verdict=~"pass|fail"}[6h])
          )
      - record: app_ai_eval:decided_cases_6h
        expr: |
          sum by (task_type, difficulty, criterion) (
            increase(app_ai_eval_criterion_completed_total{verdict=~"pass|fail"}[6h])
          )
~~~

Rules must be verified with `promtool` and scrape fixtures. Label names must match metric exposition.

### 15.2. Alerting When a Subgroup Drops Relative to Baseline

Assuming baseline is published as a Gauge with matching label dimensions:

~~~promql
app_ai_eval:pass_rate_6h
  < on (task_type, difficulty, criterion)
  (app_ai_eval:baseline_pass_rate - 0.05)
and on (task_type, difficulty, criterion)
  app_ai_eval:decided_cases_6h >= 30
~~~

Illustrative condition: PASS rate is at least 5 percentage points below baseline with at least 30 decided case-criteria. Choose thresholds based on risk, baseline maturity, and sample size; do not treat 30 as a universal standard.

The baseline Gauge must come from an approved run sharing the same rubric/evaluator contract and reference cohort. When the baseline version updates, update the Gauge cleanly and note the version in release reports.

### 15.3. Separate Coverage Alerts

Alert when subgroup coverage drops below threshold or evaluator errors rise. If PASS rate rises while coverage drops, fire an evaluator/coverage alert rather than sending a quality-improved notification.

### 15.4. Offline Evaluation Should Use Release Gates

For batch datasets, evaluate gates once all selected cases reach terminal states:

- Overall thresholds.
- Subgroup thresholds.
- Critical case assertions.
- Minimum sample/coverage.
- Evaluator availability.
- Cost/latency guardrails.

Never use short-window rate alerts to judge a batch run that executes once daily.

### 15.5. Limiting Alert Noise

- Alert only on subgroups with clear owners and concrete actions.
- Enforce minimum sample sizes and duration/batch consistency.
- Collapse rare dimensions into `other`.
- Never alert per case ID.
- Suppress alerts when evaluator coverage is low or datasets are immature.
- Link to reports/trace search instead of embedding raw content in alerts.

## 16. End-to-End Investigation Example

A candidate prompt is rolled out to improve a policy assistant. The summary dashboard shows overall PASS rate rose, yet feedback from the support team reports complex refund questions often omit conditions.

### 16.1. Initial Observations

| Metric | Baseline | Candidate |
| --- | ---: | ---: |
| Overall PASS | 85% (170/200) | 92.4% (924/1,000) |
| General/simple | 90% (90/100) | 96% (864/900) |
| Complex/refund | 80% (80/100) | 60% (60/100) |
| Complex coverage | 100% | 100% |
| Judge error rate | 1% | 1% |

Coverage and evaluator availability on the complex group are steady, so evaluator shortages do not explain the regression. Candidate case mix skews heavily toward the general/simple group.

### 16.2. Standardizing the Mix

Using 50/50 baseline weights:

- Baseline standardized PASS = 85%.
- Candidate standardized PASS = 78%.

Observed aggregate rose 7.4 pp, yet standardized rate dropped 7 pp. The candidate cannot be considered a uniform improvement.

### 16.3. Drilling Down

Select 10 refund cases that flipped `PASS` → `FAIL` and 5 consistently `PASS` cases. Traces show:

- Retrieval still returns the right policy document.
- Context contains timeframe conditions and transaction types.
- The candidate prompt prioritized brevity and repeatedly omitted exceptions.
- The fact checker flagged claims missing required conditions.

The root-cause hypothesis is that a summarization prompt instruction stripped mandatory conditions from refund answers.

### 16.4. Fixing and Verifying

1. Add a rule requiring all conditions/exceptions from evidence to be stated.
2. Keep model, retriever, dataset, and rubric fixed.
3. Rerun the full dataset and critical refund cases.
4. Inspect subgroup rates, score distributions, and groundedness.
5. Verify latency/cost stay within guardrails.
6. Open rollout only when aggregate, subgroup, and critical cases all pass.

This example illustrates the root-cause workflow; figures and trace behavior do not represent a specific live system.

## 17. Incident Closure Checklist

### 17.1. Data Integrity

- [ ] Dataset version/checksum matches baseline or changes are documented.
- [ ] Rubric/evaluator versions are recorded.
- [ ] `PASS`/`FAIL`/`INCONCLUSIVE`/`SKIPPED` are separated.
- [ ] Numerators, denominators, and coverage are stored.
- [ ] Case mix is compared.
- [ ] Reference weights are versioned.

### 17.2. Diagnosis

- [ ] Subgroup regression is identified.
- [ ] Sample size/uncertainty is assessed.
- [ ] Evaluator calibration is verified.
- [ ] Case-level diffs are inspected.
- [ ] Traces identify the earliest divergent stage.
- [ ] Business source of truth is verified if task outcomes are involved.

### 17.3. Remediation

- [ ] Root cause is backed by evidence.
- [ ] Corrective action alters only necessary variables.
- [ ] Regression fixtures are added after review.
- [ ] Same dataset/cohort is rerun.
- [ ] Aggregate + subgroup + critical gates pass.
- [ ] Cost/latency/safety guardrails remain unbreached.

### 17.4. Incident Report

Incident closure reports should document:

- Symptoms and start timestamp.
- Affected task types/criteria/locales.
- Observed and standardized rates.
- Coverage, sample sizes, and uncertainty.
- Root cause and evidence references.
- Corrective changes and versions.
- Rerun results.
- Release decision and follow-up owner.

## 18. Practice Exercise

**Scenario:** A new release shows overall PASS rate rising from 89% to 94%. When segmented, complex Vietnamese RAG drops from 91% to 68%, while general chat climbs from 90% to 98%. Evaluator timeouts spike specifically in Vietnamese RAG; retrieval p95 rises by 40%.

### Part A — Verify Numbers

1. Compute coverage per subgroup.
2. Check `PASS`/`FAIL`/`INCONCLUSIVE`/`SKIPPED` counts.
3. Compare baseline vs. candidate case mix.
4. Compute standardized rate using baseline weights.
5. Assess sample sizes and uncertainty.

### Part B — Locate Root Cause

1. Inspect evaluator timeouts by locale/difficulty.
2. Inspect retrieval queries, document recall, and index version.
3. Inspect traces of `PASS` → `FAIL` cases and control cases.
4. Determine whether higher retrieval latency is a cause or an effect.
5. Check whether the judge prompt/rubric changed.

### Part C — Propose Actions

1. Pick a verifiable corrective action.
2. Define subgroup release gates.
3. Identify critical cases required to block release.
4. Choose metrics/alerts to monitor post-rollout.
5. Write rerun and rollback criteria.

### Self-Check Questions

- Why can overall PASS rate rise while a subgroup drops?
- How does Simpson's paradox occur when case mix changes?
- When should you use observed rates vs. standardized rates?
- Why should you avoid blindly averaging all subgroups without weights?
- Why must coverage be segmented the same way as PASS rate?
- When must a small sample still block a release?
- Why must evaluator versions stay pinned during comparisons?
- Which dimensions make suitable metric labels?
- When should you move from PromQL to result-store/SQL analytics?
- How do traces help pinpoint the earliest divergent stage?
- Why must critical failures never be offset by aggregate scores?
- Which conditions must be met before reopening rollout?

## 19. Key Takeaways

1. **A strong aggregate does not prove every group is healthy.** Always slice by appropriate task type, difficulty, locale, and criterion.
2. **Case mix can invert conclusions.** Show observed rates, subgroup rates, and standardized rates side by side.
3. **Denominators and coverage are mandatory.** A high PASS rate with low coverage can be a false green.
4. **Never merge evaluator errors into quality `FAIL`.** Track evaluator availability separately.
5. **Report counts alongside uncertainty.** Percentages without numerators/denominators mislead easily.
6. **Keep label taxonomies bounded.** Case/run/user/trace IDs belong in result stores or traces.
7. **Use PromQL for trends and SQL/result stores for deep breakdowns.** Never blow up cardinality to substitute for analytics.
8. **Drill down via traces and evidence.** Locate the first stage differing from baseline rather than guessing from correlation.
9. **Critical cases need their own gate.** Aggregates must never compensate for severe safety/business failures.
10. **Fix the right cause and rerun the exact same cohort.** Hold unrelated variables constant.
11. **Subgroup alerts need sample size, owners, and actions.** Avoid noise from rare groups.
12. **Release decisions must weigh aggregate, subgroups, coverage, and guardrails.**

## References

- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): signal-based alerting and service reliability.
- [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): vector matching and selectors.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and histogram functions.
- [Prometheus — Instrumentation Practices](https://prometheus.io/docs/practices/instrumentation/): metric design and cardinality.
- [Micrometer Reference — Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html): score distributions.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): latency measurements.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): traces for `ChatClient`, models, and tools.
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): trace/span context and attributes.
- [NIST/SEMATECH e-Handbook — Confidence Intervals for Proportions](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm): confidence intervals for proportions.

**Note:** Thresholds, metric names, and queries in this lesson are examples that must be adapted to your actual rubrics, taxonomies, registries, and versions. Never conclude a regression before verifying data completeness, evaluator lineage, and business impact.
