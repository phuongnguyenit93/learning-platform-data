# Distinguishing Quality Improvements from Latency or Cost Changes

> **Chapter:** Experiment Comparison
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality using datasets, relevance criteria, fact checking, and RAG or tool-calling tests; simultaneously measure metrics, traces, cost, and latency to pinpoint regressions across prompt, model, and pipeline versions.
>
> **Technology context:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. Numbers in this lesson are simulated examples for learning methodology, not benchmarks of a specific model/provider.

## 1. Why can't you look at only one number?

An evaluation run reports:

| Version | Quality pass rate | p95 latency | Cost / eligible case |
|---|---:|---:|---:|
| A — baseline | 92% | 1.2 s | 0.018 USD |
| B — candidate | 94% | 2.4 s | 0.033 USD |

Candidate B raises quality by 2 percentage points, yet p95 latency doubles and cost per case rises by roughly 83%. Looking only at quality could lead you to pick B and make the experience slower and far costlier. Looking only at cost could lead you to reject B even if the factuality gain is highly valuable for a critical workflow.

A Spring AI experiment must answer three distinct questions:

1. **Quality:** are answers accurate, relevant, grounded, safe, and using tools properly?
2. **Performance:** how long must users wait, what is tail latency, and how does the system handle load?
3. **Cost:** how much money and resource does one successful request/case consume?

These metrics are related, yet none replaces another. A quality score is not latency; token count is not cost; p95 is not an average; and an arbitrary weighted composite score cannot autonomously decide the right business trade-off.

### Learning outcomes

After this lesson, you can:

1. Separate quality, latency, throughput, reliability, and cost into distinct measurement axes.
2. Define measurement units and denominators for each metric.
3. Measure end-to-end latency and per-stage latency across a RAG/tool pipeline.
4. Compute cost per request, eligible case, completed case, and successful case.
5. Distinguish actual spend from normalized cost when rate cards change.
6. Identify the Pareto frontier and dominated options.
7. Design fair A/B tests with identical case sets, run blocks, concurrency, and workload.
8. Interpret quality/latency/cost alongside uncertainty, coverage, and critical failures.
9. Set quality floors, performance SLOs, cost budgets, and critical vetoes.
10. Use Java 21 to aggregate an efficiency report and enforce a release gate.

## 2. Separating measurement axes

| Axis | Question | Example metrics |
|---|---|---|
| Quality | Did the answer meet requirements? | Relevance, fact-check pass rate, groundedness, tool correctness |
| Latency | How quickly did the request finish? | p50, p95, p99, time-to-first-token |
| Throughput | How many requests can the system handle? | Requests/second, completed cases/minute |
| Reliability | Did the request complete and yield a verdict? | Availability, timeout rate, error rate, evaluation coverage |
| Cost | How much does serving the workload cost? | USD/request, USD/eligible case, tokens/case |
| Resource | How many system resources are consumed? | CPU, memory, connection pool, queue depth |

Do not collapse axes into a composite score before stating product requirements. For example:
- Quality must be at least 90%.
- p95 latency must stay under 2 seconds.
- Cost must stay under 0.025 USD/eligible case.
- Critical failures must be 0 per policy.
- Coverage must be at least 98%.

This is **constrained optimization**: first a candidate must satisfy mandatory constraints; then choose the most efficient option among candidates passing the gate.

## 3. Choosing measurement units and denominators before running

A cost or latency number is hard to interpret without knowing which unit it divides by.

| Unit | Definition |
|---|---|
| Model call | One call to ChatModel/EmbeddingModel |
| Tool call | One tool execution |
| Request | One request from entry to response under the chosen boundary |
| Case | One scenario in the evaluation dataset |
| Attempt | One execution of a case; a retry is a new attempt |
| Eligible case | Case eligible for a specific metric |
| Completed case | Case with a completed execution per definition |
| Evaluated case | Case with a valid PASS/FAIL verdict |
| Successful case | Case meeting the rubric's quality threshold |

For example, a single RAG case might trigger:
- 1 embedding call;
- 1 vector search;
- 1 generator call;
- 2 tool calls;
- 1 judge call;
- 1 generator retry.

Measuring only the first generator call's cost misrepresents the pipeline. Including offline judge cost while comparing against a baseline's production-only cost also breaks boundary consistency.

### Metric-specific denominators

- Quality pass rate: PASS / (PASS + FAIL).
- Evaluation coverage: (PASS + FAIL) / eligible cases.
- Timeout rate: timed-out requests / started requests.
- Cost per eligible case: total in-scope spend / eligible cases.
- Cost per completed case: total in-scope spend / completed cases.
- Cost per successful case: total in-scope spend / successful cases.
- p95 latency: percentile over requests with latency observations, paired with latency coverage and timeout policy.

Never share one denominator across all metrics. If usage or latency is missing, report completeness rather than treating missing values as zero.

## 4. Quality is more than a single pass rate

In Spring AI applications, quality has multiple facets:

| Component | Evaluation question |
|---|---|
| Relevance | Does the answer address the question? |
| Factuality | Are claims accurate per ground truth? |
| Groundedness | Are claims supported by retrieved evidence? |
| Citation correctness | Do citations point to the right supporting documents/passages? |
| Retrieval quality | Were relevant documents retrieved? |
| Tool correctness | Right tool, arguments, and side effects? |
| Abstention | Does it refuse/state missing facts when appropriate? |
| Safety/policy | Any data leaks or policy violations? |

Never let rising relevance offset falling fact checking. A fluent, on-topic answer with wrong policy conditions is still a regression. Critical failures must hold a separate hard veto.

When comparing efficiency, keep fixed:
- dataset revision and case IDs;
- metric eligibility;
- judge model/prompt/rubric;
- thresholds and severity policy;
- attempt/retry selection rule;
- context mode (frozen vs. live retrieval).

Changing the evaluator alongside the generator means pass-rate changes may come from the judge rather than answer quality.

## 5. Latency: measuring the right request boundary

**End-to-end latency** is the time from request start to when the response is considered complete for the user experience. Define start and end points explicitly.

For streaming:
- time-to-first-token (TTFT): request start to first token;
- time-to-last-token: request start to last token;
- inter-token latency: spacing between tokens/chunks;
- total response duration: time to complete the stream.

A response with low TTFT yet sluggish streaming still delivers a poor experience. For non-streaming UIs, TTFT is not a primary metric.

### Per-stage latency

~~~text
HTTP request
  ├── prompt construction / history
  ├── retrieval
  │     ├── embedding
  │     ├── vector search
  │     └── reranking
  ├── context assembly
  ├── generator call
  ├── tool loop (0..N calls)
  ├── post-processing
  └── response serialization
~~~

Never double-count parent and child spans. A parent duration already includes child spans executed sequentially inside it. If tool calls run in parallel, summed child durations can exceed wall-clock duration.

### Latency depends on workload

Record:
- request mix and prompt length;
- output token budget;
- retrieved chunk count and context size;
- tool call count;
- concurrency and arrival rate;
- cache state;
- warmup/cold starts;
- timeout/retry policy;
- provider/model revision and region if applicable.

Comparing two models on short prompts at low concurrency does not prove production performance on long prompts with tool loops.

## 6. Why is p95 more important than looking only at average?

Suppose 100 requests run:
- 95 requests complete in 0.8–1.2 seconds;
- 5 requests take 8–12 seconds.

The mean can still look acceptable, yet 5% of users endure very long waits. p95/p99 exposes tail latency.

| Statistic | Meaning |
|---|---|
| Mean | Total latency / request count; sensitive to outliers |
| Median / p50 | 50% of requests finish no slower than this |
| p90 | 90% of requests finish no slower than this |
| p95 | 95% of requests finish no slower than this |
| p99 | Deep tail; needs larger samples to stabilize |
| Max | Slowest request; sensitive to a single outlier |

Percentiles from small samples are very unstable. Report sample counts alongside percentiles and never draw conclusions from p99 on 20 requests.

### Histograms and aggregation

Histogram buckets allow aggregating latency across multiple instances. Summary quantiles are typically computed per-process and cannot simply be summed or averaged across instances. Place histogram buckets around SLOs, e.g., 250 ms, 500 ms, 1 s, 2 s, 4 s, 8 s.

In evaluation reports, retain raw request durations or histogram snapshots so percentiles can be recomputed. Do not store only p95 when tail investigation is needed.

## 7. Cost: include every component inside the boundary

The cost of an AI request can include:

1. Generator input tokens.
2. Generator output tokens.
3. Cached input tokens if billed differently by the provider.
4. Reasoning tokens if reported and billed separately.
5. Judge/evaluator model calls.
6. Embedding calls.
7. Reranker/provider fees if billed per request.
8. Tool/API fees.
9. Infrastructure cost if allocation is in scope.

Illustrative formula for a model call:

\[
C_{\mathrm{call}}=
\frac{T_{\mathrm{input}}}{10^6}P_{\mathrm{input}}
+\frac{T_{\mathrm{output}}}{10^6}P_{\mathrm{output}}.
\]

If cached/reasoning tokens carry separate rates, break them into separate terms matching the actual rate card. Never sum `total_tokens` alongside input/output tokens, as that double-counts.

### Pipeline cost

\[
C_{\mathrm{case}}=
\sum_{\mathrm{generator\ calls}} C
+\sum_{\mathrm{judge\ calls}} C
+\sum_{\mathrm{embedding\ calls}} C
+\sum_{\mathrm{tools}} C
+C_{\mathrm{other}}.
\]

If a case retries three times, all three attempts incur cost. When reporting actual cost, never count only the final attempt.

### Actual spend vs. normalized cost

- **Actual spend:** uses the rate card at execution time, reflecting real billing.
- **Normalized cost:** recomputes token/usage on a single common rate card to compare consumption across versions.

If a provider changes pricing between A and B, normalized cost separates usage changes from price changes. Reports should record rate-card revision and currency.

## 8. Cost per eligible, completed, and successful case

Suppose a batch has:
- total in-scope cost: 3.30 USD;
- 100 eligible cases;
- 96 completed cases;
- 94 successful cases.

Then:

\[
C_{\mathrm{eligible}}=3.30/100=0.033\ \mathrm{USD}.
\]

\[
C_{\mathrm{completed}}=3.30/96\approx0.0344\ \mathrm{USD}.
\]

\[
C_{\mathrm{successful}}=3.30/94\approx0.0351\ \mathrm{USD}.
\]

The three metrics answer different questions:
- Cost per eligible: spend required to process the assigned workload.
- Cost per completed: spend per completed execution.
- Cost per successful: spend to produce one outcome meeting requirements.

If a candidate skips hard cases, cost per completed can look better even though quality/coverage worsened. Always read cost alongside quality and coverage.

**Never use cost per successful as the sole metric.** When successful count is 0, the metric is undefined; when successful count is tiny, the ratio fluctuates wildly. Always report total spend, eligible count, coverage, and success count.

## 9. Pareto frontier: quality, latency, and cost

Option A **dominates** B if A has:
- quality no worse than B;
- latency no higher than B;
- cost no higher than B;
- and strictly better performance on at least one of the three axes.

A dominated option rarely warrants selection if all else is equal.

### Example with four options

| Variant | Quality pass rate | p95 latency | Cost / eligible case |
|---|---:|---:|---:|
| A | 92.0% | 1.2 s | $0.018 |
| B | 94.0% | 2.4 s | $0.033 |
| C | 91.5% | 0.9 s | $0.014 |
| D | 90.0% | 1.5 s | $0.020 |

- D is **dominated** by A: A has higher quality, lower latency, and lower cost.
- A, B, and C can lie on the Pareto frontier: B has the highest quality yet is slowest/costliest; C is fastest/cheapest yet has slightly lower quality.
- There is no single "best" option without knowing SLOs, budgets, and minimum quality requirements.

### Cost–latency plane illustration

~~~text
Cost
 ^
 |                         B (quality 94%)
 |                    *
 |
 |          A *
 |
 |     C *
 +--------------------------------> p95 latency
       0.9s  1.2s          2.4s

C is cheapest/fastest; B has highest quality.
A sits at a balanced middle ground.
~~~

This illustrates only the two cost–latency axes; quality is the third label. Real reports should use scatter plots or tables carrying quality labels and uncertainty.

## 10. Do not invent an arbitrary efficiency score

A formula like:

\[
Score=0.5\times Quality-0.3\times Latency-0.2\times Cost
\]

is meaningless if:
- quantities have different units;
- weights were not approved by domain owners;
- scaling/normalization shifts across datasets;
- critical failures can be offset by low cost;
- weights were tuned after viewing results.

If the business genuinely requires a utility score, you must:
1. normalize variables under a published definition;
2. fix weights upfront;
3. justify utility/penalties in business value terms;
4. enforce hard constraints for safety, minimum quality, SLOs, and budgets;
5. run sensitivity analysis as weights vary.

Usually, it is easier to audit **quality floor + latency SLO + cost budget + critical veto**, then compare the Pareto frontier among options passing the gate.

## 11. Decision example with quality floor, SLO, and budget

Suppose the approved policy specifies:

- minimum quality pass rate: 90%;
- maximum p95 latency: 2.0 seconds;
- maximum cost per eligible case: $0.025;
- minimum evaluation coverage: 98%;
- critical failures: 0.

Using the table from Section 9:

| Variant | Quality gate | Latency gate | Cost gate | Preliminary decision |
|---|---|---|---|---|
| A | Pass | Pass | Pass | Eligible |
| B | Pass | **Fail** | **Fail** | Reject on operational budget |
| C | Pass | Pass | Pass | Eligible |
| D | Pass | Pass | **Fail** | Reject on cost budget |

Both A and C clear the gate. C is cheaper and faster, though 0.5 pp lower in quality than A. C can be selected if confidence intervals/non-inferiority policy allow and slice/critical guardrails all pass.

B gains 2 pp in quality yet breaches both the latency and cost budgets. Never auto-promote merely because quality increased. If the business owner wants to accept that trade-off, update the SLO/budget **before making a new release decision**, recording rationale and rollout scope.

## 12. Distinguishing quality improvement from operational degradation

A candidate can fall into these situations:

| Quality | Latency/cost | Interpretation |
|---|---|---|
| Increases | Steady | Clear improvement if coverage/guardrails hold |
| Increases | Worsens | Trade-off; check SLO/budget and value of quality gain |
| Steady | Better | Efficiency improvement; check quality non-inferiority |
| Drops | Better | Not an overall improvement; consider only if regression stays within an approved margin |
| Drops | Worsens | Across-the-board regression |
| Unclear due to wide CI | Any | INCONCLUSIVE; gather more data or investigate |
| Missing verdicts/usage | Looks good | Measurement BLOCKED if completeness fails |

Quality improvements need evidence from the same rubric, same case set, and uncertainty analysis. Latency/cost improvements require identical workload and boundaries. Never infer root causes from two aggregate numbers alone.

## 13. Fair A/B experimental design

A design can use paired run blocks:

| Block | Order | Baseline | Candidate |
|---|---|---|---|
| 01 | A → B | Run A01 | Run B01 |
| 02 | B → A | Run A02 | Run B02 |
| 03 | Randomized | Run A03 | Run B03 |
| 04 | B → A | Run A04 | Run B04 |
| 05 | A → B | Run A05 | Run B05 |

Within each block:
- identical dataset revision and case IDs;
- identical case ordering or randomization policy;
- identical concurrency, arrival rate, and timeouts;
- identical warmup/cache policy;
- identical judge/rubric/thresholds;
- interleave A/B to mitigate time/provider confounding;
- retain attempts, retries, and provider metadata.

### Quality and performance may need two workload modes

1. **Quality evaluation mode:** low/controlled concurrency to minimize load-induced errors; frozen context can be used when comparing generators.
2. **Performance load mode:** production-representative concurrency and arrival rate measuring latency/throughput/errors/cost.

Do not use a concurrency-1 quality run to claim production p95. Do not use an overloaded stress test to judge model quality when errors stem solely from exceeding SLO load.

## 14. Separating serving cost from evaluation cost

In CI, a candidate may incur extra judge calls for scoring. Production does not necessarily run a judge on every request.

Report two separate boundaries:

| Cost scope | Components |
|---|---|
| Serving cost | Generator, online retrieval/embeddings, tool/API fees, allocated infrastructure |
| Evaluation cost | Judge LLM, human review, offline embeddings, dataset preparation |
| Experiment cost | Serving + evaluation + load generation and repeated attempts |

When comparing business unit economics, use serving cost per eligible request. When budgeting experiments, use experiment cost. Never add offline judge costs into production serving cost.

If production runs an online verifier/judge/advisor, that component belongs inside the serving boundary.

## 15. Analyzing cost drivers via token and call counts

A case can cost more due to:
- longer prompts;
- retrieval returning more chunks;
- more output tokens;
- longer tool loops;
- increased retries;
- multiple judge passes;
- re-embedding queries/documents;
- lower cache hit rates.

| Metric | Interpretation |
|---|---|
| Input tokens/case | Prompt, history, and context size |
| Output tokens/case | Answer length |
| Cached input tokens | Input portion cached per provider |
| Generator calls/case | Primary model invocations |
| Tool calls/case | Tool executions |
| Judge calls/case | Evaluation invocations |
| Retry rate | Spend from re-executions |
| Cost per eligible | Impact on total workload |
| Cost per successful | Efficiency in producing valid answers |

Never assume longer output means higher quality. Evaluate factuality, relevance, and user value alongside token usage.

## 16. Analyzing latency drivers via traces

Traces should answer:
- did requests wait on retrieval, model, tools, or queues?
- did tool calls execute sequentially or in parallel?
- did model time rise due to prompt/context size or provider latency?
- which retries inflated tail latency?
- was judge latency inside the user-facing request?
- how did cache hits/misses affect timing?

Illustrative trace tree:

~~~text
POST /assistant
  ├── prompt.prepare             8 ms
  ├── retrieval                  90 ms
  │     ├── embedding            25 ms
  │     └── vector.search        65 ms
  ├── chat.client              850 ms
  │     └── chat.model          820 ms
  ├── tool.execution           300 ms
  ├── chat.client              500 ms
  │     └── chat.model          480 ms
  └── response.serialize         5 ms
  Total wall-clock             ~1.75 s
~~~

Numbers are illustrative. When tool execution and model calls run concurrently, total wall-clock time does not equal the arithmetic sum of all spans. Read parent spans and timelines to understand concurrency.

## 17. Spring AI Observability and Micrometer

Spring AI integrates Observation/Tracing to instrument components such as ChatClient, ChatModel, EmbeddingModel, VectorStore, and tool execution depending on enabled instrumentation.

Common observation/metric conventions you may encounter depending on version and exporter:
- `spring.ai.chat.client`;
- `spring.ai.advisor`;
- `gen_ai.client.operation`;
- `gen_ai.client.token.usage`;
- `db.vector.client.operation`;
- `spring.ai.tool`.

Actual metric names may be normalized by exporters, given suffixes, or adjusted across versions. Inspect your application's actual `MeterRegistry`/OTel output rather than hardcoding unverified names.

### Custom low-cardinality metrics

You can add custom timers/counters:
- `app.ai.request.duration`;
- `app.ai.evaluation.duration`;
- `app.ai.evaluation.outcome`;
- `app.ai.cost.usd`;
- `app.ai.retry.count`.

Tags should use bounded value sets:
- `variant`: baseline/candidate;
- `role`: generator/judge/retriever/tool;
- `scenario`: rag/tool/no_context;
- `business_group`: policy/orders/support;
- `outcome`: pass/fail/error.

Never use `case_id`, `run_id`, raw prompts, user ID, or document ID as Prometheus labels because cardinality explodes and data may leak. Place identifiers in report stores or trace attributes under retention/access policies.

## 18. Caching, batching, and concurrency: efficiency changes can alter semantics

### Caching

Caching reduces latency and cost, yet check:
- does the cache key include tenant/security scope?
- could stale cached data cause RAG to serve outdated policies?
- do prompt/model/index revisions invalidate the cache?
- do differing hit rates between A and B skew the comparison?
- are warm and cold cache runs measured separately?

A fast cache hit returning stale evidence increases operational efficiency while degrading quality.

### Batching

Batching embeddings can reduce per-item overhead/cost yet increase wait latency while assembling batches. Measure throughput and p95 together.

### Concurrency

Raising concurrency boosts throughput up to a knee, after which queueing, rate limits, and tail latency spike. Load-test with representative arrival rates rather than merely adding threads.

### Parallel tool calls

Parallel execution cuts wall-clock time when tools are independent. However, verify ordering, shared state, rate limits, and side effects. Never parallelize mutating tools when workflow order matters.

## 19. Retries and timeouts can make metrics look artificially good

Retry policies affect quality, latency, cost, and reliability simultaneously.

Example:
- attempt 1 times out after 3 seconds;
- attempt 2 succeeds after 1 second;
- user-facing latency can be nearly 4 seconds;
- provider cost for both calls is still incurred.

Storing only the successful attempt understates latency and cost. Counting each retry as a separate case inflates the quality denominator.

Reports need:
- stable case ID;
- distinct attempt IDs;
- total wall-clock request time;
- total provider usage/cost across all attempts;
- retry reason;
- terminal outcome;
- final answer selection policy.

Timeouts require an explicit observation/censoring policy. Never drop timeouts from latency reports; when waiting stops at a deadline, record duration up to timeout along with the timeout count.

## 20. Uncertainty: do not conclude from a single run

A single run can hit unusual provider load. Use repeated run blocks and intervals for:
- quality pass rate/delta;
- p95 latency;
- cost per eligible case;
- error/timeout rates.

For case-paired A/B:
1. keep case IDs and A/B outcomes paired;
2. bootstrap case IDs to estimate quality-delta uncertainty;
3. if run blocks vary across time, resample run blocks at their own level or use a hierarchical bootstrap;
4. report block count, case count, coverage, and assumptions.

For latency:
- bootstrap request/case durations or run-level quantiles matching the sampling design;
- do not treat thousands of requests inside a single burst as independent if they share a provider incident;
- report distribution/histograms, sample counts, and timeout rates.

For cost:
- cost per case is typically right-skewed; report median, p90/p95, and mean/total spend;
- to compare cost deltas, bootstrap paired case costs on identical case IDs;
- normalized cost must use the exact same rate-card revision.

A narrow CI never fixes an unrepresentative workload or missing telemetry.

## 21. Java 21: aggregating quality, latency, and cost

The example below accepts **one pre-aggregated row per eligible case/arm**. The runner is responsible for:
- selecting an attempt under the registered retry policy;
- summing all attempt costs inside the request boundary;
- measuring end-to-end latency from request start to terminal state;
- validating case IDs and metric eligibility.

### File: EfficiencySummary.java

~~~java
package com.example.aiquality.efficiency;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.OptionalDouble;
import java.util.Set;

public final class EfficiencySummary {
    private EfficiencySummary() {}

    public enum Outcome {
        PASS, FAIL, GENERATION_ERROR, EVALUATION_ERROR, SKIPPED
    }

    public record CaseMeasurement(
            String caseId,
            Outcome outcome,
            Long endToEndLatencyMs,
            Double totalCostUsd,
            boolean criticalFailure) {

        public CaseMeasurement {
            if (caseId == null || caseId.isBlank()
                    || outcome == null
                    || (endToEndLatencyMs != null && endToEndLatencyMs < 0)
                    || (totalCostUsd != null
                        && (!Double.isFinite(totalCostUsd)
                            || totalCostUsd < 0.0))
                    || (criticalFailure && outcome != Outcome.FAIL)) {
                throw new IllegalArgumentException(
                    "Invalid CaseMeasurement");
            }
        }
    }

    public record Summary(
            int eligible,
            int observed,
            int evaluated,
            int passed,
            int failed,
            int generationErrors,
            int evaluationErrors,
            int skipped,
            int missing,
            int criticalCases,
            int costKnownCases,
            OptionalDouble qualityPassRate,
            OptionalDouble evaluationCoverage,
            OptionalDouble latencyCoverage,
            OptionalDouble p95LatencyMs,
            OptionalDouble totalCostUsd,
            OptionalDouble costCompleteness,
            OptionalDouble costPerEligibleUsd,
            OptionalDouble costPerCompletedUsd,
            OptionalDouble costPerSuccessfulUsd) {}

    public static Summary summarize(
            Set<String> expectedCaseIds,
            List<CaseMeasurement> measurements) {

        if (expectedCaseIds == null || expectedCaseIds.isEmpty()
                || expectedCaseIds.contains(null)
                || measurements == null) {
            throw new IllegalArgumentException(
                "Invalid expected cases/measurements");
        }

        Set<String> expected = Set.copyOf(expectedCaseIds);
        Set<String> seen = new HashSet<>();
        List<Long> latencies = new ArrayList<>();

        int pass = 0, fail = 0, genError = 0, evalError = 0, skipped = 0;
        int critical = 0, costKnown = 0;
        double totalCost = 0.0;

        for (CaseMeasurement row : measurements) {
            if (row == null || !expected.contains(row.caseId())
                    || !seen.add(row.caseId())) {
                throw new IllegalArgumentException(
                    "Case outside expected set or duplicated");
            }

            if (row.endToEndLatencyMs() != null) {
                latencies.add(row.endToEndLatencyMs());
            }
            switch (row.outcome()) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case GENERATION_ERROR -> genError++;
                case EVALUATION_ERROR -> evalError++;
                case SKIPPED -> skipped++;
            }

            if (row.criticalFailure()) critical++;

            if (row.totalCostUsd() != null) {
                totalCost += row.totalCostUsd();
                costKnown++;
            }
        }

        int eligible = expected.size();
        int observed = measurements.size();
        int evaluated = pass + fail;
        int completed = pass + fail + genError + evalError;
        int missing = eligible - observed;

        OptionalDouble quality = ratio(pass, evaluated);
        OptionalDouble coverage = ratio(evaluated, eligible);
        OptionalDouble latencyCoverage = ratio(latencies.size(), eligible);
        OptionalDouble completeness = ratio(costKnown, eligible);

        OptionalDouble p95 = latencies.isEmpty()
                ? OptionalDouble.empty()
                : OptionalDouble.of(nearestRank(latencies, 0.95));

        // Only publish total and unit costs when cost is known for every eligible case.
        boolean completeCost = costKnown == eligible && missing == 0;
        OptionalDouble total = completeCost
                ? OptionalDouble.of(totalCost)
                : OptionalDouble.empty();
        OptionalDouble perEligible = completeCost
                ? ratio(totalCost, eligible)
                : OptionalDouble.empty();
        OptionalDouble perCompleted = completeCost
                ? ratio(totalCost, completed)
                : OptionalDouble.empty();
        OptionalDouble perSuccessful = completeCost
                ? ratio(totalCost, pass)
                : OptionalDouble.empty();

        return new Summary(
            eligible, observed, evaluated, pass, fail,
            genError, evalError, skipped, missing, critical, costKnown,
            quality, coverage, latencyCoverage, p95,
            total, completeness, perEligible, perCompleted, perSuccessful);
    }

    private static long nearestRank(List<Long> values, double percentile) {
        List<Long> sorted = values.stream().sorted().toList();
        int index = (int) Math.ceil(percentile * sorted.size()) - 1;
        return sorted.get(Math.max(0, Math.min(index, sorted.size() - 1)));
    }

    private static OptionalDouble ratio(double numerator, double denominator) {
        return denominator == 0.0
                ? OptionalDouble.empty()
                : OptionalDouble.of(numerator / denominator);
    }
}
~~~

### How to read Summary

- **qualityPassRate:** PASS / (PASS + FAIL), without folding execution errors into FAIL.
- **evaluationCoverage:** valid verdicts / eligible.
- **latencyCoverage:** cases with duration / eligible; missing durations stay missing rather than becoming 0.
- **p95LatencyMs:** nearest-rank p95 over measured cases; read alongside latency coverage.
- **costCompleteness:** cases with cost / eligible.
- **totalCostUsd** and unit costs are populated only when cost is known for every eligible case with zero missing rows.
- **costPerCompletedUsd:** total cost divided by executions reaching a terminal outcome (PASS, FAIL, GENERATION_ERROR, or EVALUATION_ERROR); SKIPPED and missing are excluded from the denominator.
- **costPerSuccessfulUsd** is undefined when there are zero PASSes.
- **criticalCases** counts unique cases with critical failures, not total incidents.

This illustrates aggregation for one run/arm. In production, retain raw call-level usage and trace references so total cost calculations can be audited.

## 22. JUnit 5: testing quality/cost/latency separately

### File: EfficiencySummaryTest.java

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.example.aiquality.efficiency.EfficiencySummary;
import com.example.aiquality.efficiency.EfficiencySummary.*;

class EfficiencySummaryTest {

    @Test
    void reportsQualityLatencyAndCostAsSeparateDimensions() {
        var rows = List.of(
            new CaseMeasurement("c1", Outcome.PASS, 800, 0.02, false),
            new CaseMeasurement("c2", Outcome.PASS, 900, 0.03, false),
            new CaseMeasurement("c3", Outcome.FAIL, 1200, 0.04, false),
            new CaseMeasurement("c4", Outcome.PASS, 2400, 0.05, false));

        var report = EfficiencySummary.summarize(
            Set.of("c1", "c2", "c3", "c4"), rows);

        assertEquals(0.75,
                report.qualityPassRate().orElseThrow(), 0.000001);
        assertEquals(1.0,
                report.evaluationCoverage().orElseThrow(), 0.000001);
        assertEquals(2400.0,
                report.p95LatencyMs().orElseThrow(), 0.000001);
        assertEquals(0.14,
                report.totalCostUsd().orElseThrow(), 0.000001);
        assertEquals(0.035,
                report.costPerEligibleUsd().orElseThrow(), 0.000001);
        assertEquals(0.14 / 3.0,
                report.costPerSuccessfulUsd().orElseThrow(), 0.000001);
    }

    @Test
    void missingCasePreventsCompleteCostTotal() {
        var report = EfficiencySummary.summarize(
            Set.of("c1", "c2"),
            List.of(new CaseMeasurement(
                "c1", Outcome.PASS, 800, 0.02, false)));

        assertEquals(1, report.missing());
        assertEquals(0.5,
                report.latencyCoverage().orElseThrow(), 0.000001);
        assertTrue(report.totalCostUsd().isEmpty());
        assertTrue(report.costPerEligibleUsd().isEmpty());
    }

    @Test
    void missingLatencyReducesLatencyCoverageInsteadOfBecomingZero() {
        var report = EfficiencySummary.summarize(
            Set.of("c1", "c2"),
            List.of(
                new CaseMeasurement("c1", Outcome.PASS, 800L, 0.02, false),
                new CaseMeasurement("c2", Outcome.FAIL, null, 0.03, false)));

        assertEquals(0.5,
                report.latencyCoverage().orElseThrow(), 0.000001);
        assertEquals(800.0,
                report.p95LatencyMs().orElseThrow(), 0.000001);
    }

    @Test
    void noVerdictDoesNotBecomeQualityFail() {
        var report = EfficiencySummary.summarize(
            Set.of("c1", "c2"),
            List.of(
                new CaseMeasurement("c1", Outcome.PASS, 800, 0.02, false),
                new CaseMeasurement(
                    "c2", Outcome.GENERATION_ERROR, 2000, 0.03, false)));

        assertEquals(1, report.passed());
        assertEquals(0, report.failed());
        assertEquals(1, report.generationErrors());
        assertEquals(1.0,
                report.qualityPassRate().orElseThrow(), 0.000001);
        assertEquals(0.5,
                report.evaluationCoverage().orElseThrow(), 0.000001);
        assertEquals(0.025,
                report.costPerCompletedUsd().orElseThrow(), 0.000001);
    }

    @Test
    void criticalFailureIsCountedSeparately() {
        var report = EfficiencySummary.summarize(
            Set.of("c1", "c2"),
            List.of(
                new CaseMeasurement("c1", Outcome.PASS, 800, 0.02, false),
                new CaseMeasurement("c2", Outcome.FAIL, 900, 0.03, true)));

        assertEquals(1, report.criticalCases());
        assertEquals(0.5,
                report.qualityPassRate().orElseThrow(), 0.000001);
    }

    @Test
    void rejectsDuplicateOrUnexpectedCaseIds() {
        assertThrows(IllegalArgumentException.class, () ->
            EfficiencySummary.summarize(
                Set.of("c1"),
                List.of(
                    new CaseMeasurement("c1", Outcome.PASS, 800, 0.02, false),
                    new CaseMeasurement("c1", Outcome.FAIL, 900, 0.03, false))));
    }
}
~~~

This is **instructional code**, not compiled or run within the scope of writing this lesson. When adding to a project, set the proper package, add JUnit 5, and add tests for zero-cost, zero-successful-case, missing usage, and timeout policies.

## 23. Release gate for quality, latency, and cost

An illustrative policy:

~~~yaml
efficiency_gate:
  revision: "quality-latency-cost-v2"
  measurement:
    minimum_evaluation_coverage: 0.98
    minimum_latency_coverage: 0.99
    minimum_cost_completeness: 0.99
  quality:
    minimum_pass_rate: 0.90
    maximum_regression_vs_baseline_pp: 1.0
    critical_failure_max_unique_cases: 0
  performance:
    maximum_p95_latency_ms: 2000
    maximum_timeout_rate: 0.01
  cost:
    maximum_cost_per_eligible_case_usd: 0.025
    rate_card_revision: "provider-price-2026-11"
  decision:
    critical_failure_veto: true
    insufficient_measurement: "BLOCKED"
    insufficient_sample: "INCONCLUSIVE"
~~~

These thresholds are examples, not Spring AI defaults. Domain owners must pick quality floors, regression tolerances, SLOs, and budgets based on risk/traffic. Register the gate before viewing results.

### Decision precedence

1. Verified critical failure with veto → **REJECT**.
2. Dataset/manifest/coverage/usage completeness fails → **BLOCKED**.
3. Sample or uncertainty insufficient to conclude → **INCONCLUSIVE**.
4. Quality floor or maximum regression violated → **REJECT**.
5. p95/timeout/cost exceeds budget → **REJECT** or require trade-off approval per established process.
6. All conditions met → **PROMOTE**.

Never let low cost offset a critical failure. Never let low latency offset a fact-check regression beyond tolerance. If the business wants a different trade-off, update the policy and re-run the comparison under the new plan.

## 24. A/B report: presenting all three axes

Example report:

| Metric | A — baseline | B — candidate | Delta | Gate |
|---|---:|---:|---:|---|
| Quality pass rate | 92.0% | 94.0% | +2.0 pp | Floor 90% |
| Evaluation coverage | 100% | 100% | 0 pp | Min 98% |
| Critical cases | 0 | 0 | 0 | Must be 0 |
| p50 latency | 0.75 s | 1.30 s | +73% | Descriptive |
| p95 latency | 1.20 s | 2.40 s | +100% | Max 2.00 s |
| Cost / eligible case | $0.018 | $0.033 | +83% | Max $0.025 |
| Cost / successful case | $0.0196 | $0.0351 | +79% | Descriptive |

B improves quality yet breaches the p95 and cost gates. The appropriate conclusion is **REJECT under current policy**, or request business-owner approval of a revised policy if the quality gain outweighs added cost/latency.

### Conclusions must include uncertainty

Real reports also need:
- case count and run blocks;
- quality CI/paired delta CI;
- p95 sample count or bootstrap interval;
- timeout/error rates;
- cost completeness;
- normalized rate card;
- per-slice quality/latency/cost;
- critical case IDs and review outcomes.

Do not conclude a 2 pp quality increase is meaningful if CIs are wide or the judge has not been calibrated.

## 25. Checklist before concluding a trade-off

- [ ] Quality, latency, throughput, reliability, and cost are reported separately.
- [ ] Every metric has an explicit unit of analysis, boundary, and denominator.
- [ ] Quality uses identical dataset, eligibility, judge, and rubric.
- [ ] Critical failures hold a hard veto.
- [ ] Latency includes p50/p95/p99, sample counts, and timeout policy.
- [ ] Streaming includes TTFT/time-to-last-token where applicable.
- [ ] Latency stage breakdowns avoid double-counting parent/child spans.
- [ ] Workload, concurrency, cache, warmup, and arrival rate are controlled.
- [ ] Cost includes all calls/retries within the serving boundary.
- [ ] Judge/offline evaluation cost is separated from serving cost.
- [ ] Actual spend and normalized cost carry rate-card revisions.
- [ ] Cost per eligible/completed/successful are distinguished.
- [ ] Missing latency/usage is never defaulted to zero.
- [ ] A/B runs are interleaved or paired in run blocks where appropriate.
- [ ] Repeated runs are sufficient to observe variation.
- [ ] Quality deltas and performance/cost deltas carry uncertainty.
- [ ] Pareto-dominated options are identified.
- [ ] Quality floor, SLO, and budget are pre-registered.
- [ ] Per-slice guardrails are not masked by overall metrics.
- [ ] Decision of PROMOTE/REJECT/BLOCKED/INCONCLUSIVE states clear reasons.

## References

1. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): Observation, tracing, and token usage across Spring AI components.
2. [Spring AI — Evaluation](https://docs.spring.io/spring-ai/reference/api/testing.html): evaluators and evaluation requests.
3. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics, timers, and histograms.
4. [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histogram buckets, percentile histograms, and quantiles.
5. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): percentiles and histogram aggregation.
6. [OpenTelemetry — Semantic Conventions for GenAI](https://opentelemetry.io/docs/specs/semconv/gen-ai/): conventions for model calls and token usage.
7. [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): SLOs, latency, and reliability.
8. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting sensitive data in logs and telemetry.

> **Takeaway:** Quality, latency, and cost are three separate axes. Enforce quality floors and critical vetoes, measure latency from the real user experience, account for the full cost of every call and retry, and compare options under the same workload and boundary. A candidate is truly viable only when its trade-off satisfies pre-registered business requirements.
