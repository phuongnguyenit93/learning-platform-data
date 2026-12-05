# Troubleshooting: Evaluation Results Fluctuating When Code and Dataset Remain Unchanged

## 1. Why Does the Same Evaluation Produce Different Results?

An evaluation run can score 0.86 in the morning and 0.79 in the afternoon even though the team touched neither code nor dataset. This is not necessarily a bug in the scoring pipeline. An AI application has many components that can change outcomes while files and commits stay identical:

- The chat model has sampling, serving backends, or model revisions that change.
- The evaluator uses another LLM to grade answers, and the evaluator itself can fluctuate.
- The retriever queries a vector index that is being updated, uses approximate nearest-neighbor search, or applies filters depending on runtime data.
- Tools fetch state from databases, external APIs, system clocks, or services whose data changes.
- Conversation memory, caches, feature flags, or environment configs alter the effective input.
- Retries, timeouts, rate limits, concurrency, and streaming route some requests down different execution paths.
- The evaluation harness shares mutable state, runs in parallel, or uses an uncontrolled random seed.
- Aggregate scores shift because completed case counts, denominators, subgroup mixes, or attempt aggregation rules differ.

Therefore, "code and dataset did not change" does not prove two runs used the exact same request, context, model revision, evaluator, runtime configuration, and execution path.

**Diagnostic goal:** identify which part of the result is fluctuating—retrieval, model output, evaluator verdict, tool result, runtime execution, or aggregation—then isolate the variance source using snapshots and repeated trials.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality with datasets, relevance criteria, fact checking, and RAG/tool-calling tests; while tracking metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Distinguish stochastic variation, evaluator variance, data drift, runtime drift, and measurement error.
- Inspect effective inputs rather than checking only the dataset file.
- Record a reproducibility envelope for each evaluation run.
- Use repeated trials to measure within-case variance.
- Separate generator variance from LLM judge variance.
- Distinguish attempt-level results from unique-case results.
- Interpret confidence intervals and avoid drawing conclusions from small samples.
- Use Spring AI `ChatModel`/`ChatClient` options to control supported parameters.
- Pin retrieval context, tool results, memory, and clocks when isolating the model.
- Monitor retries, timeouts, provider revisions, retrieval fingerprints, and evaluator disagreement.
- Design a runbook to determine root cause and decide between rerun, hold, or incident.

## 2. Distinguishing Random Fluctuation from Systematic Degradation

Not every score delta is a regression. Classify the phenomenon before modifying the pipeline.

| Variance Type | Sign | Example |
| --- | --- | --- |
| Model stochasticity | Same prompt/context yet different raw responses across attempts | Wording, point ordering, or tool proposal changes |
| Provider/backend drift | Same model alias yet output distribution shifts over time | Provider rolls out a serving revision or hardware path |
| Evaluator variance | Identical raw response yet judge verdict/score changes | LLM judge outputs PASS on one run and FAIL on another |
| Retrieval variance | Same query yet different document IDs/ranks | ANN search, index update, filter, or query embedding changes |
| External-state variance | Tool outputs differ | Order status, inventory, exchange rate, or policy effective date changes |
| Runtime variance | Fails only under concurrency/load or in one environment | Timeouts, retries, race conditions, shared memory |
| Dataset/aggregation variance | Per-case results are stable yet overall score changes | Denominator, coverage, or subgroup distribution differs |
| Measurement noise | Small delta with overlapping confidence intervals | Low sample size or high-variance metric |

### 2.1. Stochasticity Does Not Equal a Bug

A model may produce several differently phrased answers that all satisfy the rubric. If responses vary in phrasing while claims, evidence, and task outcomes stay accurate, exact-string comparison reports false regressions.

Conversely, a model may output nearly identical sentences while flipping a critical number or condition. In that case, evaluate by claims and dimensions rather than text similarity alone.

### 2.2. Variance vs. Drift

- **Variance (fluctuation):** results vary across attempts without a consistent directional trend over time.
- **Drift:** the result distribution shifts systematically across model revisions, provider rollouts, corpus versions, traffic cohorts, or time.
- **Regression:** a change that pushes quality or operational behavior outside defined acceptance criteria.
- **Measurement error:** a flawed measurement or denominator causing scores not to reflect real behavior.

Do not conclude drift from two data points. You need enough runs, metadata, and the same measurement contract to separate noise from systematic change.

## 3. Map of Variance Sources

A useful approach is walking from input to verdict and checking each boundary.

~~~mermaid
flowchart TD
    A["Evaluation case"] --> B["Input / prompt rendering"]
    B --> C["Retrieval / context assembly"]
    C --> D["Chat model"]
    D --> E["Tool execution / memory"]
    E --> F["Final response"]
    F --> G["Evaluator / judge"]
    G --> H["Per-case verdict"]
    H --> I["Run aggregation"]
    I --> J["Reported score"]
    B -. "config / shared state" .-> X["Runtime & test harness"]
    C -. "index / filters / ANN" .-> X
    D -. "provider / sampling / backend" .-> X
    E -. "external data / clock / retries" .-> X
    G -. "judge model / rubric" .-> X
    H -. "coverage / denominator" .-> X
~~~

| Boundary | Snapshot or Fingerprint to Compare |
| --- | --- |
| Input | Rendered messages, locale, history, variable values |
| Prompt | Template hash, prompt version, output schema |
| Retrieval | Query vector version, document IDs, ranks, scores, filters |
| Context | Exact ordered context content/hash, truncation, and token count |
| Model | Provider, requested/reported model, revision, endpoint, options |
| Tool/memory | Arguments, fixture results, authorization, memory snapshot |
| Evaluator | Judge model/revision, prompt, rubric, thresholds |
| Aggregation | Completed cases, skipped/failed cases, denominator, weighting |
| Runtime | App build, dependencies, config, concurrency, retries, clock |

## 4. First Verify That Effective Inputs Match

The dataset file is not always the full model input. A case may also assemble:

- System prompt rendered from a template.
- Conversation history or memory summary.
- Retrieved documents fetched from a vector store.
- User/tenant metadata filters.
- Tool definitions and tool outputs.
- Current date/time or locale.
- Feature flags, tenant settings, or runtime prompt variables.

If any of these components change, the two runs are no longer the same experiment.

### 4.1. Comparing the Rendered Request

Store a hash of rendered messages after applying templates and advisors. The hash should be computed over an ordered canonical representation including role, content, tool schemas, and relevant metadata.

Do not hash only the raw dataset row. Two runs with the exact same row but different advisor order, memory, retrieval context, or tool schemas produce different requests.

### 4.2. Comparing Context in Order

For RAG, record:

- Rewritten query.
- Document/chunk IDs and source versions.
- Ranks and scores.
- Metadata filters.
- Order in which chunks enter the prompt.
- Content hash of each chunk.
- Token count before/after truncation.
- Context window budget and truncation policy.

Identical document IDs in a different order or truncated differently can still cause the model to answer differently.

### 4.3. Using Two Replay Modes

- **Frozen replay:** reuses the exact context, tool results, and prompt snapshot to isolate generation/evaluator behavior.
- **Live pipeline replay:** reruns retrieval, tools, and memory as in production to inspect full-pipeline variance.

Run frozen replay first to determine whether the model/evaluator fluctuates. Then run live replay to inspect data/runtime components.

## 5. Model/Provider Is the First Variance Source to Check

### 5.1. Low Temperature Does Not Guarantee Determinism

Temperature adjusts sampling behavior. A low value usually concentrates output, yet does not guarantee identical responses across every call.

Beyond temperature, outputs can also be affected by:

- `top-p`, `top-k`, or provider-specific sampling options.
- `seed`, if supported by the provider/model.
- Model aliases pointing to different backend revisions.
- Quantization, serving implementation, and hardware.
- Reasoning effort or hidden provider settings.
- Tool choice and parallel tool calling.
- Stop sequences, output token limits, and response formats.
- Provider-side retries, routing, and safety layers.

Holding temperature fixed is a control measure, not proof of absolute reproducibility.

### 5.2. Model Aliases Are Not Immutable Revisions

A model name like `latest`, a family alias, or a deployment endpoint may point to different implementations over time. Record all of:

- Requested model name.
- Response-reported model name if present.
- Provider deployment/version if provided.
- Endpoint/region.
- Provider request ID.
- Timestamp and rate-limit metadata.
- Spring AI/provider SDK version.

If a provider does not expose immutable revisions, document that limitation explicitly. Never claim byte-for-byte response reproducibility when the serving backend changed without a revision reference.

### 5.3. Retries Can Change Which Response Gets Graded

One logical evaluation request can span multiple HTTP/model attempts. If the first attempt timed out after the provider processed it, the client may retry and receive a different response. Distinguish:

- Logical case/run.
- Application invocation.
- Provider request attempt.
- Retry attempt.
- Final response passed to the evaluator.

Never silently overwrite the first response with a retry response. Store attempt metadata and the policy selecting the final result.

## 6. Controlling Generation Options in Spring AI

Spring AI provides portable `ChatOptions` alongside provider-specific options. Not all providers support the same parameters.

For example, with an OpenAI Chat Model, you can pin model, temperature, and seed for an experiment:

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.ai.chat.model.ChatResponse;

public class ReproducibleGeneration {

    private final ChatModel chatModel;

    public ReproducibleGeneration(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String generate(String userText) {
        OpenAiChatOptions options = OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.0)
                .seed(42)
                .maxTokens(500)
                .build();

        ChatResponse response = chatModel.call(
                new Prompt(userText, options));

        return response.getResult().getOutput().getText();
    }
}
~~~

This example targets an OpenAI-compatible Spring AI integration and a model supporting these options. OpenAI's `seed` is documented as beta/best-effort; it does not guarantee identical responses if the backend or serving implementation changes. Do not treat `seed` as a portable guarantee across every `ChatModel`.

Some reasoning models do not support `temperature`. Check the specific model's capabilities rather than sending identical option sets to every provider.

### 6.1. Pin All Relevant Options

In the experiment manifest, record:

- Model and deployment revision.
- `temperature`, `top-p`, `top-k` if applicable.
- `seed` if supported.
- Appropriate `maxTokens` or `maxCompletionTokens`.
- Stop sequences.
- Frequency/presence penalties.
- Response format/schema.
- Tool choice and parallel tool settings.
- Reasoning effort if supported by the provider.
- Streaming/non-streaming mode.

Do not alter `temperature` and `top-p` simultaneously without understanding their interaction. When changing options, create a new experiment and document which dimension is under test.

### 6.2. Compare Requested Model vs. Actual Model

If the provider returns a model ID in response metadata, store it alongside the result. When the requested model stays constant while the actual model changes, classify it as provider/model serving drift and compare cohorts separately.

## 7. Evaluators Can Fluctuate Too

A common mistake is repeating generation while using an unpinned LLM judge on every pass. When scores change, the team cannot tell whether candidate responses changed or the judge changed.

Spring AI `Evaluator` takes an `EvaluationRequest` containing user text, context data, and response content. `RelevancyEvaluator` and `FactCheckingEvaluator` can invoke models to produce verdicts. Because an evaluator is itself a model call, it has its own sampling, backend drift, retries, and provider failures.

### 7.1. Isolating Generator and Judge

Run two experiments:

1. **Generator variance:** fix inputs/context, run multiple generation attempts, save raw responses; then grade those responses using a pinned judge process.
2. **Judge variance:** pick a fixed set of raw responses, send the exact same response/context multiple times to the judge, and measure consistency.

If raw responses stay stable while judge verdicts change, investigate the evaluator. If raw responses vary while the judge stays consistent on identical inputs, investigate the generator.

### 7.2. Pinning the Evaluator

Record:

- Judge provider/model/revision.
- Judge prompt/template hash.
- Rubric version.
- Thresholds and output parser version.
- Context snapshot and response snapshot.
- Retry/timeout policy.
- Evaluator request ID and result.

Never run a new evaluator version on the candidate while grading the baseline with the old judge. If you need to upgrade the judge, run a dedicated calibration experiment against human-reviewed labels.

### 7.3. Checking Judge Agreement

Curate a calibration set verified by independent human reviewers. Compare judge-human agreement, false passes, false fails, and disagreement by task family.

For critical factual/safety cases, never take a majority vote over multiple runs of one LLM judge and treat that as ground truth. Require verifiable evidence and human adjudication per policy.

### 7.4. Spring AI Evaluator Request

An evaluation request should keep the exact same query, context, and response when measuring judge variance:

~~~java
EvaluationRequest request = new EvaluationRequest(
        testCase.userText(),
        testCase.pinnedContext(),
        capturedResponse);

EvaluationResponse verdict = evaluator.evaluate(request);
~~~

`testCase.pinnedContext()` must provide `List<Content>` (or `List<Document>` matching your Spring AI API). Save the verdict alongside the evaluator fingerprint and response hash so you can trace exactly which artifact the judge graded.

## 8. Retrieval and Vector Search Can Cause Fluctuation

Even when query text stays identical, retrieval results can differ because:

- The vector index is being updated while evaluation runs.
- Approximate nearest-neighbor search exhibits algorithmic or concurrency non-determinism.
- Query embedding model/config changed.
- Embedding vectors or metadata were backfilled.
- Similarity threshold/`topK`/filters changed.
- Rerankers exhibit sampling or model revision changes.
- Document status/effective dates changed.
- Search consistency or replica lag differs.

### 8.1. Recording a Retrieval Fingerprint

Compute a fingerprint over the ordered result list, such as a hash of:

- Document/chunk IDs.
- Source versions.
- Ranks.
- Scores normalized/rounded per policy.
- Filter expressions/versions.
- Index snapshot/version.
- Query embedding model/version.

If the fingerprint changes, investigate retrieval before concluding a generation regression.

### 8.2. Separating Vector Search from RAG Generation

Run separately:

- Query embedding snapshot.
- Vector search on a frozen index.
- Retrieval result comparison.
- Context assembly.
- Generation on pinned context.

If vector search differs while frozen-context generation stays stable, the variance source lies in retrieval/index. If retrieval stays stable while generation fluctuates, look at model/provider.

### 8.3. Do Not Use a Live Index as an Immutable Test Fixture

An evaluation dataset may keep queries fixed while the vector store continues mutating. For benchmarks requiring reproducibility, use a versioned collection/index or store retrieved context snapshots. Live retrieval tests are still valuable, yet must be reported as a separate experiment.

## 9. Tools, Memory, and External Data

Tool outputs can vary over time even when model and prompt stay identical.

| Source | Why It Changes | How to Pin in Replay |
| --- | --- | --- |
| Order/inventory API | Updated business state | Fixture keyed by record version/time |
| Search/web API | Changing content and ranking | Snapshot response or archived fixture |
| Clock/date | Different current timestamp | Inject fixed `Clock` |
| Random service | Fresh random values | Seeded generator or fixture |
| Database query | New transactions or replica lag | Snapshot/transaction fixture |
| Memory | Updated conversation history | Versioned memory snapshot |
| Feature flag | Different cohort/config | Pin flag values in manifest |
| Authorization | Different principal/role/tenant | Fixed test identity and permission fixture |

### 9.1. Never Call Side-Effecting Tools in Repeated Evaluation

If the model can invoke payments, emails, order updates, or destructive actions, use a fake tool or sandbox. Every attempt must have isolated state. Never replay the same case repeatedly against real production tools.

### 9.2. Fixed Clock

Some prompts or tools depend on "today," "in the last 24 hours," or effective dates. In tests, inject a fixed `Clock` instead of calling `Instant.now()` throughout code. Record timezone and locale to avoid identical timestamps rendering different dates.

### 9.3. Resetting Memory and Cache

Each case needs its own session/conversation ID or controlled memory state reset. Cache keys must include all versions affecting output—such as prompt, model, corpus, and authorization scope. If caching is kept across attempts, record cache hits/misses to explain repeated or differing responses.

## 10. Runtime, Concurrency, and Test Harness

An evaluation suite can look stable when run serially yet fluctuate when run in parallel.

Common sources:

- Shared mutable lists/maps inside tool fixtures.
- Shared conversation IDs or memory stores.
- Test ordering dependencies on cache or database state.
- Concurrent writes to the vector store.
- `ThreadLocal` observation/security context not propagated.
- Race conditions in async callbacks.
- Rate limits when multiple workers hit the same provider.
- Timeouts/backoff causing attempts to complete out of order.
- Tests mutating static clock/random state without resetting.

### 10.1. Test Serial Before Parallel

Run a suite in three modes:

1. One case, one worker.
2. Multiple cases sequentially.
3. Multiple cases in parallel at production-like concurrency.

If only mode 3 fluctuates, prioritize investigating shared state, rate limits, queueing, connection pools, and context propagation.

### 10.2. Isolating Fixture State Per Attempt

Each attempt should have:

- Its own tool fixture scope.
- Its own conversation/memory scope.
- Its own idempotency key or one scoped to the logical case.
- Its own database transaction/test namespace.
- Its own trace context.
- Explicit cleanup after completion.

Never let two attempts mutate the same fixture object.

### 10.3. Distinguishing Retries from Repeated Trials

- **Retry:** recovering an execution that failed due to a transient error; not an independent sample of model behavior.
- **Repeated trial:** intentionally re-running the same case to measure stochasticity.
- **Replay:** reproducing a past execution using a saved snapshot.

Never mix retries and repeated trials into the same denominator. If retries only run for failed attempts, attempt-level pass rates become biased.

## 11. Reproducibility Envelope

Each run should record an envelope sufficient to explain inputs and the execution environment.

| Group | Suggested Fields |
| --- | --- |
| Identity | Run ID, case ID/version, attempt ID |
| Dataset | Dataset version, content hash, split |
| Application | Build/commit, dependency lock, Spring Boot/Spring AI versions |
| Prompt | Template version/hash, rendered message hash |
| Model | Provider, requested/actual model, revision, endpoint/region |
| Options | Temperature, top-p/top-k, seed, token limits, response format |
| Retrieval | Query embedding version, index version, ordered result fingerprint |
| Context | Document/chunk versions, content hashes, order, token count |
| Tools | Schema version, arguments hash, fixture/result version |
| Memory | Conversation ID scope, memory snapshot version |
| Evaluator | Judge model/revision, prompt/rubric/parser/threshold versions |
| Runtime | Environment, feature flags, locale, timezone, clock |
| Execution | Concurrency, retry count, timeout, cache hit/miss |
| Observability | Trace/span IDs, provider request IDs, timestamps |
| Result | Raw response reference/hash, verdict, score, outcome |

You do not need to store raw content inside metrics or logs. Use secure immutable snapshot references, content hashes, and retention/access policies. For sensitive data, redaction must preserve the structure required for reproduction.

### 11.1. Reproducibility Levels

| Level | Capability |
| --- | --- |
| L0 — Aggregate only | Only overall score exists; insufficient for investigation |
| L1 — Case identified | Knows which cases fluctuate, lacks execution inputs |
| L2 — Request snapshot | Has rendered input/context and versions |
| L3 — Full execution envelope | Has model/provider, evaluator, tools, runtime, and traces |
| L4 — Controlled replay | Can replay frozen inputs/tools/index in a pinned environment |

Even L4 does not guarantee byte-identical output from a hosted model if the provider does not maintain an immutable backend and deterministic execution.

## 12. Step-by-Step Investigation Workflow

~~~mermaid
flowchart TD
    A["Score changed; code and dataset appear unchanged"] --> B["Compare run manifests and coverage"]
    B --> C{"Same rendered request and context?"}
    C -->|No| D["Inspect prompt, memory, retrieval, filters, runtime"]
    C -->|Yes| E{"Same raw model response?"}
    E -->|No| F["Inspect model revision, sampling, provider, retries"]
    E -->|Yes| G{"Same evaluator verdict?"}
    G -->|No| H["Inspect judge model, rubric, parser and threshold"]
    G -->|Yes| I{"Same per-case results?"}
    I -->|No| J["Inspect tools, external state, concurrency and attempts"]
    I -->|Yes| K["Inspect denominator, weighting and aggregation"]
    D --> L["Create isolated replay"]
    F --> L
    H --> L
    J --> L
    K --> M["Recompute from immutable result store"]
    L --> N["Repeat controlled trials"]
    N --> O["Classify variance vs drift vs regression"]
    M --> O
~~~

### 12.1. Step 1 — Check Coverage and Denominators

Compare:

- Expected case count.
- Completed unique cases.
- Skipped cases.
- Candidate execution failures.
- Evaluator errors/inconclusive results.
- Retry attempts.
- Duplicate result rows.
- Weighting by task family.

If only 90/100 cases completed in run A vs. 100/100 in run B, the score can shift even if no individual case changed. Never silently exclude failures from denominators; define an explicit policy.

### 12.2. Step 2 — Compare Rendered Inputs and Retrieval

Compare prompt hashes, context hashes, ordered document IDs, memory snapshots, tool definitions, and feature flags. If they differ, do not investigate model sampling yet.

### 12.3. Step 3 — Compare Raw Generations

If inputs match while responses differ, inspect provider revisions, model options, seeds, response metadata, retries, endpoints, and timestamps.

### 12.4. Step 4 — Compare Evaluators

If response hashes match while scores differ, run the same response multiple times through a pinned judge. Check evaluator prompt, rubric, parsing, thresholds, and judge availability.

### 12.5. Step 5 — Compare Aggregation

If per-case terminal results match while overall scores differ, recompute from the immutable result store. Check denominators, weighting, duplicate attempts, missing strata, and rounding.

## 13. Designing Repeated Trials Properly

Repeated trials measure how much a single case fluctuates. They do not replace increasing the number of representative cases.

A basic protocol:

1. Select a dataset snapshot and critical cases.
2. Pin rendered inputs, context, tools, and evaluator.
3. Choose the trial count before inspecting results.
4. Record each attempt as a separate row.
5. Randomize case/variant order when comparing baseline vs. candidate.
6. Separate infrastructure retries from intentional repeated trials.
7. Compute within-case variance and run-level metrics.
8. Report confidence intervals and coverage.
9. Stop according to the pre-defined protocol—never stop early as soon as scores look good.

If the goal is reproducing one specific attempt, keep seed and options fixed. If the goal is estimating sampling variance, vary seeds across trials or omit seed per provider capabilities; document the seed policy in the run manifest. Never reuse one identical seed across all trials and interpret the result as natural sampling variance.

### 13.1. Do Not Give Easy Cases Larger Weight

If case A ran 20 attempts and case B ran 2 attempts, pooling all attempts weights case A ten times heavier. When the target metric is average per-case quality, compute each case's pass probability first, then aggregate across cases/strata.

Report separately:

- Attempt-level success rate.
- Unique-case coverage.
- Mean per-case pass probability.
- Within-case score variance.
- Between-case variance.

### 13.2. Paired Trials

When comparing baseline and candidate, run both on the exact same cases. Randomize order per case to reduce order effects. If each variant runs multiple attempts, pair by case and trial block; never treat all attempts as independent cases.

### 13.3. Choosing Trial Counts

Trial counts depend on variance, desired precision, cost, and criticality. Start with a pilot to estimate variance, then finalize the sampling plan. High-risk critical cases may need more attempts or deterministic fixtures; never apply one arbitrary count across all tasks.

## 14. Statistics for Reading Fluctuating Results

### 14.1. Per-Case Pass Rate

For a case with \(n\) repeated trials and \(x\) passes:

\[
\hat{p} = \frac{x}{n}
\]

For example, 8/10 passing attempts estimates a pass probability of 0.8. This does not mean the case is "80% true" in a ground-truth sense; it describes pass frequency under the active execution/evaluator protocol.

For proportions and small samples, use Wilson confidence intervals rather than reporting point estimates alone. For continuous scores, report mean, standard deviation, median, and interquartile range.

### 14.2. Paired Score Delta

For each case, compute:

\[
d_i = score_{candidate,i} - score_{baseline,i}
\]

Report mean/median delta and confidence intervals. Paired bootstrap over case IDs fits comparisons of two variants sharing the same case set. When multiple attempts exist per case, bootstrap by case first and then sample attempts within each case to avoid assuming every attempt is independent.

### 14.3. Distinguishing Within-Case vs. Between-Case Variance

- **Within-case variance:** same case, same input, output/verdict fluctuates.
- **Between-case variance:** cases vary in difficulty or ambiguity.
- **Between-run variance:** run-level differences such as provider load, index snapshot, or runtime state.
- **Judge variance:** same response yet evaluator verdict changes.

Never collapse these sources into one single standard deviation when trying to isolate root cause.

### 14.4. Statistical Significance Does Not Replace Practical Significance

A tiny delta can be statistically significant on a huge sample while remaining irrelevant to business quality. Conversely, a critical subgroup regression can matter even with a small sample and wide confidence intervals.

Define up front:
- Minimum practical effect.
- Confidence level.
- Non-inferiority margin if applicable.
- Critical hard gates.
- Sample/coverage requirements.
- Multiple-comparison policy when checking many subgroups.

If sample size is insufficient, conclude `INCONCLUSIVE` instead of `PASS`.

## 15. Reading Denominators and Run Aggregation Properly

An evaluation pipeline should distinguish levels:

| Level | Meaning |
| --- | --- |
| Case | A unique scenario in a dataset version |
| Trial | One intentional execution of a case |
| Attempt | One invocation, potentially including retries |
| Candidate result | Output of the model/pipeline |
| Evaluation result | Verdict/score of the evaluator |
| Run summary | Aggregate under a run protocol |

For example, a case has 3 trials and the second trial required 2 provider attempts due to a timeout. There are 3 trials, 4 provider attempts, and at most 3 final candidate results. Never count 4 attempts as 4 independent test cases.

### 15.1. Defining Denominators

- Candidate success rate: successful final candidate executions / logical candidate executions.
- Evaluation coverage: cases with a terminal evaluation result / eligible unique cases.
- Case pass rate: unique cases passing per aggregation rule / unique cases with valid results.
- Judge error rate: evaluator infrastructure/parse failures / judge invocations.
- Retry rate: retry attempts / initial invocations.

If the evaluator hits `ERROR` or `INCONCLUSIVE`, never convert that into a candidate quality `FAIL`. Keep evaluator health separate from candidate quality.

### 15.2. Never Average Runs with Differing Coverage Without Normalization

If run A misses a low-scoring subgroup, overall scores can rise artificially. Compare on the common case set or apply fixed reference weights while reporting coverage per stratum.

## 16. How Spring AI Observability Aids Investigation

Spring AI provides observations/metrics/traces for `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`. These help pinpoint latency, request options, token usage, advisor execution, and vector operations at exact boundaries.

Useful details inside traces:

- Requested/response model.
- Temperature, `top-k`/`top-p`, and token limits.
- Finish reason and response ID if returned by the provider.
- Input/output token usage.
- Advisor names/order.
- Vector operation type, `topK`, and similarity threshold.
- Tool names and execution observations.

Prompts/completions and vector search responses are not exported by default because they can contain sensitive data. Enable content logging only in debug scopes with proper access control, redaction, and retention.

### 16.1. Combining Traces with the Reproducibility Envelope

Traces show the execution path; envelopes reproduce the request. Store trace/span references in the run result store rather than putting Trace IDs into metric labels.

### 16.2. Inspecting Model and HTTP Layers

One logical model call can generate multiple HTTP attempts. Compare model observations with HTTP spans to spot retries, timeouts, or backend/network errors. If a model call shows high latency without matching HTTP duration, inspect queueing, serialization, or application-side processing.

## 17. Metrics for Evaluation Variance

The following are custom application metrics; names are not Spring AI defaults.

| Metric | Type | Meaning |
| --- | --- | --- |
| `ai_eval_attempts_total` | Counter | Attempts by stage/outcome |
| `ai_eval_cases_terminal_total` | Counter | Unique case terminal results by run outcome |
| `ai_eval_cases_inconclusive_total` | Counter | Unique cases ending `INCONCLUSIVE` per run |
| `ai_eval_trials_total` | Counter | Intentional repeated trials |
| `ai_eval_judge_invocations_total` | Counter | Evaluator invocation count |
| `ai_eval_judge_errors_total` | Counter | Evaluator provider/parser errors |
| `ai_eval_provider_retries_total` | Counter | Retries at provider/client layer |
| `ai_eval_retrieval_fingerprint_changes_total` | Counter | Retrieval result fingerprint changes |
| `ai_eval_score` | Histogram | Score distribution |
| `ai_eval_attempt_duration_seconds` | Histogram | Attempt duration |
| `ai_eval_case_pass_probability` | Gauge | Pass probability computed from result store |
| `ai_eval_coverage_ratio` | Gauge | Share of unique cases with terminal results |
| `ai_eval_run_score_stddev` | Gauge | Score standard deviation across run/repeated trials |

Metric labels should be restricted to `stage`, `outcome`, `task_family`, `variant`, `environment`, and bounded model family/release cohorts. Never use case ID, user ID, prompt hash, trace ID, or raw query as labels.

### 17.1. Attempt Outcome Rate

~~~promql
sum by (stage, outcome) (
  rate(ai_eval_attempts_total[1h])
)
~~~

This is the distribution of attempt outcomes. It is not the unique-case pass rate because retries and repeated trials increase attempt counts.

### 17.2. Unique Case Pass Rate

~~~promql
sum by (variant, task_family) (
  rate(ai_eval_cases_terminal_total{outcome="PASS"}[1h])
)
/
sum by (variant, task_family) (
  rate(ai_eval_cases_terminal_total{outcome=~"PASS|FAIL"}[1h])
)
~~~

`ai_eval_cases_terminal_total` must increment exactly once per unique case terminal result in each run. This counter records only terminal `PASS`/`FAIL` used for the quality denominator; `INCONCLUSIVE` goes separately into `ai_eval_cases_inconclusive_total`. If a case is rerun within a run, only the final policy-selected aggregate enters this counter. Report coverage and `INCONCLUSIVE` alongside it; never hide them from dashboards.

### 17.3. Evaluator Error Rate

~~~promql
sum(rate(ai_eval_judge_errors_total[1h]))
/
sum(rate(ai_eval_judge_invocations_total[1h]))
~~~

This ratio measures judge health. Never merge evaluator errors into candidate quality failures.

### 17.4. p95 Attempt Duration

~~~promql
histogram_quantile(
  0.95,
  sum by (le, stage) (
    rate(ai_eval_attempt_duration_seconds_bucket[15m])
  )
)
~~~

### 17.5. Measuring Variance

Prometheus histograms are useful for watching score distributions, yet per-case/repeated-trial variance usually must be computed from the result store so grouping by logical case and run is preserved. Compute standard deviation, confidence intervals, and per-case pass probability in evaluation analytics; export bounded aggregate dimensions to metrics.

## 18. Designing the Evaluation Result Store

Keep attempt history append-only so retries and reruns can be investigated.

A logical schema might include:

~~~sql
CREATE TABLE evaluation_run (
    run_id              VARCHAR(80) PRIMARY KEY,
    dataset_version     VARCHAR(120) NOT NULL,
    pipeline_fingerprint VARCHAR(160) NOT NULL,
    evaluator_fingerprint VARCHAR(160) NOT NULL,
    started_at          TIMESTAMP NOT NULL,
    completed_at        TIMESTAMP,
    run_status          VARCHAR(24) NOT NULL
);

CREATE TABLE evaluation_attempt (
    attempt_id          VARCHAR(100) PRIMARY KEY,
    run_id              VARCHAR(80) NOT NULL,
    case_id             VARCHAR(120) NOT NULL,
    trial_no            INTEGER NOT NULL,
    provider_attempt_no INTEGER NOT NULL,
    stage               VARCHAR(32) NOT NULL,
    outcome             VARCHAR(24) NOT NULL,
    score               DOUBLE PRECISION,
    request_fingerprint VARCHAR(160),
    response_hash       VARCHAR(160),
    trace_ref           VARCHAR(160),
    started_at          TIMESTAMP NOT NULL,
    completed_at        TIMESTAMP
);

CREATE TABLE evaluation_case_result (
    run_id              VARCHAR(80) NOT NULL,
    case_id             VARCHAR(120) NOT NULL,
    terminal_outcome    VARCHAR(24) NOT NULL,
    pass_probability    DOUBLE PRECISION,
    score_mean          DOUBLE PRECISION,
    score_stddev        DOUBLE PRECISION,
    trial_count         INTEGER NOT NULL,
    PRIMARY KEY (run_id, case_id)
);
~~~

This is an illustrative schema. `evaluation_attempt` preserves every invocation/retry; `evaluation_case_result` stores one terminal aggregate per case per run. Foreign keys, indexes, JSON metadata, and partitioning can be added according to retention policies.

Do not store raw prompts or sensitive tool payloads in metric tables. Use secure snapshot references and appropriate access controls.

## 19. Java Example: Running Repeated Trials and Persisting Every Attempt

The following example runs sequentially to rule out shared state/concurrency first. It does not retry provider errors itself; retry policies should sit in a separate layer and be recorded separately.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.openai.OpenAiChatOptions;

public class RepeatedTrialRunner {

    private final ChatModel chatModel;
    private final AttemptRepository attemptRepository;

    public RepeatedTrialRunner(
            ChatModel chatModel,
            AttemptRepository attemptRepository) {
        this.chatModel = chatModel;
        this.attemptRepository = attemptRepository;
    }

    public List<TrialOutput> run(
            EvaluationCase testCase,
            int trialCount) {

        List<TrialOutput> outputs = new ArrayList<>();

        for (int trial = 1; trial <= trialCount; trial++) {
            Instant startedAt = Instant.now();

            try {
                OpenAiChatOptions options = OpenAiChatOptions.builder()
                        .model("gpt-4o-mini")
                        .temperature(0.0)
                        .seed(42 + trial)
                        .maxTokens(500)
                        .build();

                ChatResponse response = chatModel.call(
                        new Prompt(testCase.userText(), options));

                String text = response.getResult().getOutput().getText();

                TrialOutput output = TrialOutput.success(
                        testCase.caseId(),
                        trial,
                        text,
                        startedAt,
                        Instant.now());

                attemptRepository.append(output);
                outputs.add(output);
            }
            catch (RuntimeException ex) {
                TrialOutput failure = TrialOutput.error(
                        testCase.caseId(),
                        trial,
                        safeErrorCode(ex),
                        startedAt,
                        Instant.now());

                attemptRepository.append(failure);
                outputs.add(failure);
            }
        }

        return List.copyOf(outputs);
    }

    private String safeErrorCode(RuntimeException exception) {
        return exception.getClass().getSimpleName();
    }
}
~~~

`EvaluationCase`, `TrialOutput`, and `AttemptRepository` are application-owned types. In RAG evaluation, replace `testCase.userText()` with a request renderer taking exact pinned context. Do not let each trial query a live vector store if the goal is measuring generation variance.

In production, use an injected `Clock` instead of `Instant.now()` so time-dependent code is testable. The snippet uses system clock for illustration; fixed clocks belong in the test harness.

### 19.1. Aggregating Trials Per Case

Once attempts are recorded, compute pass probability or score distribution per case. Never count total attempts as total cases.

~~~java
public record CaseTrialSummary(
        String caseId,
        int trials,
        int passed,
        double passProbability) {

    public static CaseTrialSummary from(
            String caseId,
            int trials,
            int passed) {
        if (trials <= 0 || passed < 0 || passed > trials) {
            throw new IllegalArgumentException("Invalid trial counts");
        }

        return new CaseTrialSummary(
                caseId,
                trials,
                passed,
                (double) passed / trials);
    }
}
~~~

If evaluator `ERROR`/`INCONCLUSIVE` outcomes occur, store those states separately and define handling rules before computing `passProbability`. Never treat missing verdicts as `FAIL` or `PASS`.

## 20. Quick Diagnosis Matrix

| Observation | Primary Source to Check | Next Step |
| --- | --- | --- |
| Rendered request hash differs | Prompt rendering, history, memory, feature flags | Compare template variables and advisor chain |
| Retrieval fingerprint differs | Vector index, query embedding, filters, ANN | Replay frozen index/query |
| Context hash matches, raw response differs | Model/provider/sampling | Pin options, model revision, and repeat frozen request |
| Raw response matches, verdict differs | Evaluator/judge | Repeat judge on response snapshot |
| Tool output differs | External state, clock, database | Fixture tools and fixed clock |
| Fluctuates only when parallel | Shared state, rate limit, queueing | Serial replay and isolated fixtures |
| Attempt errors increase | Provider/network/timeout | Compare HTTP spans, retries, and rate-limit headers |
| Per-case outcomes match, overall score differs | Denominator/aggregation | Recompute from immutable result store |
| Only one subgroup fluctuates | Locale, task family, source type | Stratified analysis |
| Score shifts alongside provider response model | Provider/backend rollout | Split cohorts by actual model revision |
| Score changes after rubric update | Evaluator drift | Calibration set and judge-human agreement |

## 21. Runbook Remediation Flow

1. Record run IDs, dataset version, pipeline fingerprint, and score delta.
2. Check coverage, completed unique cases, skipped cases, and denominators.
3. Select the cases with the largest score swings plus critical cases.
4. Compare rendered request/context hashes.
5. Compare retrieval document IDs/ranks and tool fixture outputs.
6. If inputs match, compare model/provider metadata and raw responses.
7. If responses match, run repeated judge trials.
8. Run sequential frozen replay to eliminate concurrency and external state.
9. Run live replay to check retrieval/tool/runtime drift.
10. Compute per-case pass probability, score variance, and confidence intervals.
11. Classify as stochastic variation, systematic drift, infra failure, or measurement error.
12. Change only one source at a time.
13. Run the regression suite and human audit on affected cases.
14. Document root cause, evidence, remediation, and release decision.

### 21.1. When Should You Rerun?

Rerun when there is a specific cause such as provider timeout, evaluator infrastructure error, or incomplete coverage. Preserve old attempts and record the reason for rerunning.

Never rerun indefinitely until a pretty score appears. Trial counts, retry policies, stopping rules, and acceptance criteria must be set in advance.

### 21.2. When Must You Hold a Release?

Hold when:

- Critical cases fluctuate between `PASS` and `FAIL` without explanation.
- Judge disagreement rises beyond calibration tolerance.
- An unrecognized provider revision coincides with an output distribution shift.
- Retrieval/context snapshots cannot be verified.
- Coverage or sample size falls short of requirements.
- Aggregate score improves while a critical subgroup degrades.
- Evaluator/infra failures were miscounted as quality `PASS`.

## 22. Production Verification Checklist

| Scenario | Outcome to Verify |
| --- | --- |
| Rerun the same frozen request | Rendered input/context hashes match |
| Low temperature | Do not assume determinism by default |
| Seed configured | Document provider/model support and best-effort limits |
| Model alias unchanged | Check actual model/revision when available |
| Judge grades same response repeatedly | Judge variance and agreement metrics recorded |
| RAG uses live index | Retrieval fingerprint and index version recorded |
| Time-dependent tool | Clock/fixtures can be pinned |
| Shared memory | Each case/trial has isolated state |
| Parallel suite execution | Serial/parallel comparison detects races |
| Provider retries | Every provider attempt recorded separately |
| Evaluator timeout | Never converted into candidate quality `FAIL` |
| Coverage changes | Denominators and subgroup mix reported |
| Repeated trials | Attempt count not mistaken for unique-case count |
| Paired candidate/baseline run | Identical case set, randomized order, and pinned evaluator |
| Raw prompt/completion logging | Redaction, access control, and retention enforced |
| Critical result fluctuates | Hold and human review per policy |
| Run ends | Manifest, attempts, traces, and decision log persisted |

## 23. Practice Exercises

### Exercise 1. Classifying Variance Sources

Create a case with fixed user input while allowing model output, judge verdict, retrieval context, and tool results to vary. Design an experiment to isolate each source.

### Exercise 2. Frozen Request Replay

Save a rendered prompt and retrieved context snapshot. Run the model 10 times with fixed options. Report response hashes, scores, pass probability, and standard deviation.

### Exercise 3. Measuring Judge Variance

Select 20 fixed raw responses. Run the same `Evaluator` repeatedly and compare against human-reviewed labels. Compute agreement and disagreement by task family.

### Exercise 4. Separating Retrieval and Generation

Run live retrieval repeatedly to detect fingerprint changes. Then replay the exact pinned context through the model to measure generation variance.

### Exercise 5. Distinguishing Retries from Repeated Trials

Simulate a provider timeout with retry alongside 5 intentional repeated trials. Store attempt/trial numbers separately and compute exact denominators.

### Exercise 6. Serial vs. Parallel Verification

Run the same suite sequentially and in parallel. Use isolated tool fixture/memory scopes. Identify race conditions or rate-limit effects.

### Exercise 7. Computing Confidence Intervals

With 30 cases, run 5 trials per case. Compute per-case pass probability, aggregate across cases, and bootstrap confidence intervals using case-level resampling.

### Exercise 8. Investigating Fluctuating Aggregate Scores

Construct two runs with identical per-case results yet differing coverage or subgroup mixes. Recompute scores over the common case set and fixed reference weights.

### Exercise 9. Building a Runbook

Design a dashboard displaying attempts, unique cases, coverage, judge errors, retries, retrieval fingerprint changes, p95 latency, and score variance. Write hold/release gates.

## 24. Summary

Evaluation results can fluctuate even when code and dataset files are unchanged because real execution still depends on models/providers, evaluators, retrieval, tools, memory, runtime state, and aggregation logic.

- Verify rendered inputs, context, and pipeline fingerprints before investigating the model.
- Distinguish model stochasticity, provider drift, judge variance, retrieval variance, external-state variance, and measurement error.
- Pin model options where supported by the provider; low temperature or seeds do not guarantee absolute determinism.
- Separate generator variance from evaluator variance using frozen responses and repeated judge trials.
- Preserve retrieval snapshots, tool fixtures, memory state, and clocks for controlled replay.
- Run serially before in parallel to spot shared state, concurrency, and rate-limit effects.
- Store every trial/attempt append-only; distinguish retries, repeated trials, and unique cases.
- Compute pass probability per case and use confidence intervals; avoid treating repeated attempts as independent cases.
- Keep evaluator health, candidate quality, and coverage in separate denominators.
- Use Spring AI observations/traces to inspect `ChatClient`, `ChatModel`, advisors, and `VectorStore`.
- Conclude a regression only when evidence, sample size, and acceptance criteria hold; unclear states must be marked `INCONCLUSIVE`.

When a score shifts, the first question is not "did the model get worse?"—it is "did the two runs actually measure the same thing?" Reproducibility envelopes, frozen replays, and repeated trials answer that question with evidence instead of guesswork.

## References

- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `ChatModel`, `Prompt`, portable `ChatOptions`, and model-specific options.
- [Spring AI Reference — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): `temperature`, best-effort `seed`, request options, retries, and provider metadata.
- [Spring AI Reference — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations, metrics, and traces for `ChatClient`, `ChatModel`, advisors, `EmbeddingModel`, and `VectorStore`.
- [Prometheus Documentation — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): latency/score distributions and percentile aggregation.
- [OpenTelemetry Semantic Conventions — Generative AI](https://opentelemetry.io/docs/specs/semconv/gen-ai/): model request/response metadata and GenAI operation attributes.
