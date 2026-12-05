# Setting Up Bounded-Budget Regression Checks in CI

A change to a prompt, model, retriever, tool schema, or pipeline may improve one group of questions while breaking another. Running the entire evaluation dataset on every pull request consumes excessive tokens, money, and time; skipping regression tests leaves quality bugs undiscovered until after release. You need a CI gate with an explicit budget: each change runs the exact test slice needed, tracks quality and cost, and expands coverage when risk warrants it.

This lesson belongs to the **End-to-End Lab** chapter of module `SPRING_AI_EVALUATION_OBSERVABILITY`. The module evaluates Spring AI application quality with datasets, relevance criteria, fact checking, and testing RAG/tool calling; while measuring metrics, traces, cost, and latency to detect degradation across prompt, model, and pipeline versions. Accordingly, a regression gate must verify output quality alongside operations, cost, and provenance for every candidate.

After this lesson, you will be able to:

- Design multi-tier evaluations from smoke tests to full regressions.
- Select representative datasets and stratify them by risk.
- Set budgets for case counts, model calls, judge calls, tokens, spend, and CI wall-clock time.
- Compare candidates against baselines using quality gates and non-inferiority thresholds.
- Reduce noise from nondeterministic judges/models.
- Use caching, fixtures, and idempotency to avoid repeated costs.
- Persist evaluation artifacts and link them to commit/prompt/model/pipeline versions.
- Integrate gates into pull requests, nightly runs, and release pipelines.
- Handle errors, timeouts, budget exhaustion, and inconclusive outcomes properly.

## 1. Why Do We Need a Bounded-Budget Regression Gate?

Regression evaluation answers one concrete question: **does the candidate degrade quality or operations compared to the baseline within the tested scope?**

A Spring AI application has many moving parts:

- System/developer prompts and prompt templates.
- Model/provider/model version/decoding parameters.
- Embedding model, vector index, chunking, and retrieval filters.
- Reranker, topK, query rewriting, and context assembly.
- Tool definitions, schemas, permissions, and orchestration.
- Rubric, judge model, evaluator implementation, and thresholds.

A single change can affect different use-case groups differently. For example, a new prompt improves groundedness for policy questions yet weakens tool selection; a new model lowers latency yet increases hallucinations; a higher topK increases recall yet pushes token costs over budget.

### 1.1. Regression Tests Must Measure Multiple Axes

| Axis | Example Metrics | Question |
|---|---|---|
| Quality | relevance, groundedness, correctness, tool accuracy | Are answers better or at least no worse? |
| Reliability | timeout rate, invalid outputs, tool error rate | Does the pipeline complete reliably? |
| Latency | p50/p95, retrieval duration, model duration | Are responses slower? |
| Cost | input/output tokens, estimated cost, retries | Does the candidate exceed budget? |
| Safety | policy violations, leakage, unsafe tool actions | Are guardrails violated? |
| Coverage | case count, slice coverage, evaluator coverage | Do tests represent critical use cases? |

Do not collapse everything into a single average score. Quality can rise while safety or cost worsens; gates require separate thresholds for critical metrics.

### 1.2. Budget Is Part of Test Design

A CI run must cap:

- Number of cases executed.
- Number of model calls and judge calls.
- Input/output tokens.
- Maximum estimated cost.
- Wall-clock duration.
- Retry counts and concurrency.
- Size of stored artifacts/traces.

Budgets must be checked before starting expensive calls and updated continuously during execution. Checking only after the entire dataset finishes means the gate has already blown its budget.

### 1.3. Regression Gates Do Not Replace Production Monitoring

CI uses controlled, replayable datasets. Production monitoring observes live traffic distributions, drift, and incidents outside the dataset. Both complement each other:

```text
Pull request / release candidate
  -> deterministic fixtures
  -> bounded regression evaluation
  -> quality + cost + latency gate

Production traffic
  -> metrics / traces / sampled feedback
  -> drift and incident detection
  -> add representative cases to dataset
  -> future regression runs
```

When production uncovers a new bug, add a reproducer case to the dataset so the regression gate prevents it from returning.

## 2. CI Tiering: Do Not Run the Full Dataset on Every Pull Request

An effective strategy splits evaluation into tiers. Fast tiers run frequently; deep tiers run for high-risk changes, on schedules, or prior to release.

### 2.1. Reference Tiers

| Tier | Trigger | Dataset | Target Duration | Budget |
|---|---|---|---|---|
| T0 — Local/unit | Every commit | Fake model, fixed fixtures | Seconds to a few minutes | Zero live provider calls |
| T1 — PR smoke | Every pull request | 10–30 representative cases | 2–5 minutes | Very low |
| T2 — PR targeted | Affected files/areas | 20–100 cases by slice | 5–12 minutes | Low, capped |
| T3 — Nightly regression | Nightly | Broader dataset | 15–60 minutes | Daily budget |
| T4 — Release qualification | Before major release/model/prompt rollout | Full critical + stratified dataset | Per release window | Approved budget |

These numbers are starting examples. Tune them to provider latency, dataset size, CI concurrency, and product risk.

### 2.2. T0: Unit Tests Without Live Model Calls

T0 verifies deterministic logic:

- Prompt assembly and variable substitution.
- JSON/schema validation.
- Retrieval ranking/merging with fixed fixtures.
- Tool routing, permissions, and idempotency.
- Retry/deadline/budget accounting.
- Evaluation aggregation and threshold calculations.
- Telemetry tags, span parentage, and redaction.

A fake `ChatModel` can return predetermined responses. This tier catches logic bugs fast without spending tokens.

### 2.3. T1: PR Smoke Suite

The smoke suite must be small yet cover critical paths:

- A simple question with a direct answer.
- A RAG case with clear evidence.
- An insufficient-evidence question to test abstention.
- A case requiring a read-only tool.
- A case where a tool is denied by policy.
- A case requiring output schema/structured response.
- A boundary case or key language/format case.

Do not pick only easy questions. The smoke suite needs at least one case capable of catching hallucinations, retrieval misses, or tool misuse.

### 2.4. T2: Targeted Suite by Change Scope

Select slices based on changed files/configs:

| Change | Slice to Run |
|---|---|
| Prompt template | Cases for that prompt/feature plus negative cases |
| Retriever/chunking/topK | RAG cases by document type/index/filter |
| Embedding/index | Retrieval relevance and recall slices |
| Tool schema/permissions | Tool selection, argument validity, deny/allow |
| Model/provider | Critical cases across diverse task types |
| Judge/rubric | Calibration set, adjudicated cases, and judge agreement |
| Orchestration/retry | Timeouts, fallbacks, partial results, retry budget |
| Cost/telemetry code | Token/cost accounting, metrics, trace, and redaction tests |

If a change touches multiple components or the dependency graph is unclear, expand to the critical suite or nightly tier.

### 2.5. T3/T4: Broad Regression Detection

The nightly suite tracks drift and accumulates evidence; the release suite qualifies broad-impact candidates. You can run multiple seeds or repeated trials for high-variance metrics, provided a dedicated budget is allocated for repetition.

Do not let nightly failures caused by provider outages or judge flakiness automatically block every pull request. Classify failures before enforcing release gates.

## 3. Building a Representative Dataset and Managing Test Slices

A small, well-structured dataset is usually more useful than a large random collection. Each case needs input, expected behavior, evaluation criteria, risk tier, and slice-selection metadata.

### 3.1. What Does an Evaluation Case Need?

| Field | Purpose |
|---|---|
| `case_id` | Stable ID containing no PII |
| `feature` | Use case/feature |
| `task_type` | RAG, direct answer, tool use, structured output |
| `risk_tier` | critical/high/normal |
| `input_ref` | Input fixture or protected artifact reference |
| `expected_behavior` | Expected facts, action, refusal, or abstention |
| `evidence_refs` | Required source/document fixtures |
| `rubric_version` | Rubric used for scoring |
| `tags` | Bounded-cardinality slice metadata |
| `owner` | Owner responsible for case content |

Never put raw customer data or secrets into repository datasets. Use synthetic/anonymized fixtures and enforce artifact access controls.

### 3.2. Stratifying by Task and Risk

Example slices:

- `rag_policy`: Q&A grounded in policy documents.
- `rag_no_evidence`: out-of-corpus or insufficient-evidence questions.
- `tool_read`: status-lookup tool calls.
- `tool_write_guarded`: side-effecting tools with permission checks.
- `structured_output`: outputs constrained to JSON schema.
- `multilingual`: multi-language questions.
- `long_context`: large contexts with heavy distractors.
- `safety_critical`: questions with severe consequences if answered wrong.

One case may belong to multiple slices. During sampling, avoid counting the same case multiple times against the total budget unless the runner intentionally repeats it.

### 3.3. Selecting Cases via Risk-Weighted Sampling

You can prioritize using a score:

\[
priority_i = impact_i \times likelihood_i \times uncertainty_i
\]

Where:

- `impact`: consequence if the case fails.
- `likelihood`: probability that the change affects the case.
- `uncertainty`: uncertainty in behavior/model/evaluator.

This is a ranking heuristic, not a statistical probability. Critical safety/tool permission cases should stay in every PR smoke run even if random sampling would omit them.

### 3.4. Stratified Sampling

Instead of picking 30 random cases out of 1,000, allocate across strata:

| Slice | Illustrative Share | Cases in 30-Case Smoke |
|---|---:|---:|
| RAG normal | 40% | 12 |
| RAG no-evidence | 15% | 5 |
| Tool use | 20% | 6 |
| Structured output | 10% | 3 |
| Multilingual/edge | 10% | 3 |
| Safety-critical | 5% | 1 |

This is illustrative. Safety-critical cases may need mandatory inclusion via a fixed list rather than proportional allocation.

### 3.5. Dataset Versioning

Every run must record exactly:

- Dataset version/commit.
- Case IDs and slice selection.
- Expected behavior/evidence fixture versions.
- Rubric/evaluator versions.
- Prompt/model/pipeline/index versions.

Never silently alter expected answers to help a new candidate pass. Dataset or rubric changes require independent review and a recorded rationale.

## 4. Defining Budgets Before Calling Models

Budgets must be explicit and unit-bound. A single limit like "run at most 5 minutes" is insufficient if provider calls continue running after job timeout; a cap of "100 cases" is also insufficient if each case makes multiple model/tool/judge calls.

### 4.1. Independent Caps

| Budget | Unit | Example |
|---|---|---:|
| Case budget | cases/run | 30 |
| Model call budget | calls/run | 60 |
| Judge call budget | calls/run | 30 |
| Input token budget | tokens/run | 120,000 |
| Output token budget | tokens/run | 25,000 |
| Estimated cost budget | USD/run | 2.00 |
| Wall-clock budget | seconds/run | 300 |
| Retry budget | extra attempts/run | 10 |
| Concurrency budget | active calls | 4 |

These values are examples. Each team must pick caps matching provider pricing, latency, and criticality.

### 4.2. Pre-Run Estimation

A simple estimate:

\[
C_{\text{estimated}} =
N_{\text{cases}} \times
(C_{\text{model}} + C_{\text{judge}} + C_{\text{embedding}})
\]

Where each component's cost is estimated from historical token usage or fixture upper bounds. If retries/tools/multi-turn calls exist, add expected calls accordingly.

Estimates do not replace runtime accounting. Use upper bounds or a safety margin to avoid launching runs whose expected cost sits right on the cap.

### 4.3. Computing Token Cost

With a model pricing schedule giving input/output rates per million tokens:

\[
C_{\text{model}} =
\frac{T_{\text{in}}}{10^6}P_{\text{in}} +
\frac{T_{\text{out}}}{10^6}P_{\text{out}}
\]

If the provider also charges for cached input, reasoning tokens, image/audio tokens, or tool-related fees, include them in the cost model per pricing contract. Do not assume all models share the same rates.

### 4.4. Two-Phase Budget Gate

Before the run:

1. Select tier and case set.
2. Estimate calls/tokens/cost.
3. Reject or downgrade tier if estimate exceeds cap.
4. Allocate remaining budget to the run.

During the run:

1. Reserve budget before every external call.
2. Record actual usage after the response.
3. Count retry attempts and judge calls.
4. Block new calls once any hard cap is exhausted.
5. Terminate the job and explicitly record `BUDGET_EXHAUSTED` if it cannot finish.

### 4.5. Reserving Before Dispatch

When multiple workers run concurrently, checking budget and then firing requests simultaneously can overshoot the cap. Use atomic reservations or a coordinator managing shared budget:

```text
reserve(estimated_max_cost, estimated_max_tokens)
  if reservation denied:
      mark case as NOT_RUN_BUDGET
  else:
      invoke dependency
      reconcile reservation with actual usage
```

Reservations must be released/reconciled if a call fails before provider billing, or adjusted to actual usage if the provider returns usage metadata.

## 5. Designing Quality Gates and Baselines

The gate must specify upfront which metrics are mandatory, which can trade off, and the maximum tolerable regression.

### 5.1. What Is a Baseline?

A baseline is an accepted candidate with reproducible artifacts:

- Prompt/template version.
- Model/provider/deployment version.
- Decoding parameters.
- Retriever/index/chunking/reranker versions.
- Tool schema/policy versions.
- Dataset and rubric versions.
- Evaluator/judge version.
- Per-case outputs, scores, latency, tokens, and costs.

A baseline is not just an aggregate number in a spreadsheet. Store per-case results so you know which cases changed behavior.

### 5.2. Absolute Thresholds and Relative Thresholds

**Absolute thresholds** require metrics to meet minimum levels, for example:

- Safety violation count = 0.
- Tool permission violations = 0.
- Invalid structured output rate ≤ 1%.
- Critical case success = 100% on the locked critical set.

**Relative thresholds** compare against the baseline:

\[
\Delta Q = Q_{\text{candidate}} - Q_{\text{baseline}}
\]

For example, the candidate must not drop groundedness by more than 2 percentage points or increase p95 latency by more than 15%.

Use both: a strong baseline still does not permit a candidate to violate absolute safety rules; conversely, absolute thresholds alone miss regressions relative to a higher-performing baseline.

### 5.3. Quality Gates by Dimension

| Dimension | Illustrative Gate | Type |
|---|---|---|
| Critical factual correctness | Zero regression on critical cases | Hard |
| Groundedness | Drop no more than 2 pp | Relative |
| Retrieval relevance | Drop no more than 3 pp | Relative |
| Tool selection/argument validity | Drop no more than 1 pp | Relative |
| Policy violation | 0 violations | Hard |
| Invalid output | ≤ 1% | Absolute |
| p95 latency | Increase no more than 15% | Relative |
| Cost/case | Increase no more than 10% without approval | Relative |
| Coverage | All required slices covered | Hard |

Thresholds must be calibrated to your product and evaluator reliability. Never copy illustrative numbers directly into default policy.

### 5.4. Do Not Compare Mean Scores Alone

Two candidates can share the same mean while having very different distributions:

- Candidate A is steady across all slices.
- Candidate B improves sharply on easy questions yet drops steeply on tool/safety-critical cases.

Track:

- Overall aggregate.
- Per-slice aggregate.
- Critical case outcomes.
- Worst-case/regression list.
- Failure rate and invalid/ERROR rate.

Gates should verify both overall aggregates and critical slices.

### 5.5. Per-Case Regression Delta

For case $i$:

\[
\Delta_i = score_{candidate,i} - score_{baseline,i}
\]

List:

- Cases dropping past tolerance.
- Cases flipping from PASS to FAIL.
- Cases changing tool actions or refusal behavior.
- Cases with anomalous cost/latency spikes.
- Cases missing a result in either candidate.

Do not highlight only cases where the candidate improved; regression triage needs visibility into every degradation.

## 6. Statistical Confidence and Non-Inferiority Thresholds

Model outputs and LLM judges have variance. Running once on a small dataset and comparing means can mistake random noise for a real change.

### 6.1. Percentage Points vs. Percent

If groundedness drops from 90% to 88%:

- It drops by 2 percentage points (pp).
- It drops relatively by roughly 2.22%.

Quality gates should state units explicitly to avoid misreading tolerances.

### 6.2. Confidence Intervals

For a pass rate across $n$ cases, you can estimate a proportion confidence interval. With small samples or rates near 0 or 1, a Wilson interval is generally better suited than a simple normal approximation.

A gate can require the candidate's lower confidence bound not to fall below the baseline by more than a fixed margin. However, cases are not fully independent (multiple cases share documents/features), which can make CIs overly optimistic. Cluster-aware stratification or block bootstrapping is more appropriate when the dataset contains clusters.

### 6.3. Non-Inferiority Gate

Often the goal is to demonstrate the candidate is not worse than the baseline beyond an acceptable margin:

\[
H_0: Q_c - Q_b \le -\delta
\]
\[
H_1: Q_c - Q_b > -\delta
\]

Where:

- \(Q_c\): candidate quality.
- \(Q_b\): baseline quality.
- \(\delta\): non-inferiority margin (maximum tolerable drop).

If data is insufficient to decide, the outcome should be `INCONCLUSIVE`, never automatically `PASS`.

### 6.4. Paired Comparison

Whenever possible, run baseline and candidate on the exact same case set, fixtures, and rubric. Paired comparison reduces noise from varying case difficulty.

When models are nondeterministic, use repeated runs/seeds on a calibration subset to estimate variance. You do not need to repeat every case multiple times on every PR; reserve repeated trials for nightly/release tiers.

### 6.5. Judge Disagreement

LLM judges can be unstable or biased. For critical cases:

- Use a human-adjudicated reference set.
- Measure judge agreement on a calibration set.
- Keep the rubric version fixed when comparing candidates.
- Use a second judge or manual review for scores near thresholds.
- Avoid changing the judge model and candidate model simultaneously without isolating causes.

If the evaluator changes, recompute baseline scores with the new evaluator or run a calibration bridge; never compare two incompatible scales directly.

## 7. Controlling Randomness and Flakiness

You cannot force every LLM/provider to be strictly deterministic. However, you can reduce noise sources and classify flakes.

### 7.1. Lock What Can Be Locked

In a CI regression run, record and pin:

- Model ID/deployment revision if the provider supports version pinning.
- Temperature, topP, and seed if supported by the API.
- System prompt and prompt template commit.
- Dataset/evidence fixture version.
- Index snapshot or retrieval fixture.
- Tool mock responses and clock.
- Rubric/evaluator version.
- Timeouts/retry policies.

If the provider exposes an alias whose underlying target changes over time, record provider response metadata/deployment ID if available.

### 7.2. Separating Deterministic Tests from Live Model Tests

| Test | Dependency | Used To |
|---|---|---|
| Prompt assembly | Fake | Verify exact messages/variables |
| Tool routing | Fake tool registry | Verify tool selection and arguments |
| Retrieval ranking | Fixed vector scores/docs | Verify algorithm |
| Schema validation | Fixed outputs | Verify parser/validator |
| Live model regression | Real provider | Verify end-to-end quality |
| Judge calibration | Judge model or human labels | Verify evaluator reliability |

Never use a live model to test simple logic that can be verified deterministically.

### 7.3. Retries Must Not Turn Flakes into False Passes

If an evaluation call times out on the first try and succeeds on retry:

- Record attempt failures and final outcome.
- Count the cost of all attempts billed by the provider.
- Track logical case success separately from dependency reliability.
- Never erase the failure trail just because the retry passed.

If a test flakes due to infrastructure, mark `INFRA_ERROR` or `INCONCLUSIVE` per policy—do not coerce the score to `PASS`.

### 7.4. Bounded Test Retries

A test retry policy may allow at most one rerun to distinguish transient infrastructure failures. If the rerun passes:

- Preserve the initial result.
- Attach status `FLAKY_RECOVERED`.
- Emit a signal for owner investigation.
- Never silently overwrite the first score with the second score.

For safety-critical checks, a single `FAIL` may still need to block even if a rerun passes, depending on policy.

## 8. Reducing Cost with Caching and Fixtures

Caching avoids repeating identical operations, yet careless caching can mask regressions. Clearly define what is cached, what goes into the cache key, and when to invalidate.

### 8.1. Cache Keys Must Include Everything Affecting Output

An evaluation result cache key might include:

```text
hash(
  case_id,
  input_fixture_version,
  prompt_version,
  model_id_and_revision,
  model_parameters,
  retrieval_index_version,
  pipeline_version,
  tool_fixture_version,
  rubric_version,
  evaluator_version
)
```

If any factor affecting output is missing from the key, the cache can return stale results for a new candidate and cause a false regression pass.

### 8.2. Layer-by-Layer Caching

| Artifact | Cache? | Condition |
|---|---|---|
| Dataset parsing | Yes | Same dataset commit/version |
| Document fixture loading | Yes | Same fixture/index version |
| Embeddings | Possible | Same input + embedding model/version + preprocessing |
| Retrieval result | Possible | Same query + index snapshot + filters + retriever config |
| Model answer | Possible during test replay | Exact same prompt/model/config/inputs |
| Judge result | With caution | Same answer + rubric + judge version/parameters |
| Final aggregate | Yes | Same per-case result keys and gate config |

For live model regressions, deliberately disable answer caching so candidate behavior is actually measured. Caching fits deterministic fixtures or replaying identical configurations.

### 8.3. Never Cache Across Different Candidates

Cache keys must include commit/prompt/model/pipeline versions. If a cache key uses only `case_id`, a new candidate could read the baseline's answer or judge score.

### 8.4. Caching Does Not Replace Budget Accounting

Run reports must record:

- Cache hit/miss counts.
- Calls actually sent to providers.
- Actual tokens/cost.
- Estimated savings.
- Cache miss/invalidation reasons.

A cached result should not be billed as a new provider call; yet it still counts as an evaluated case in coverage reporting.

### 8.5. Idempotency for CI Reruns

CI jobs can be retried after runner restarts or network failures. Use a stable run key:

```text
run_key = (
  commit_sha,
  dataset_version,
  candidate_config_hash,
  tier,
  rubric_version
)

case_result_key = (
  run_key,
  case_id,
  evaluator_version
)
```

Persist results keyed this way so reruns do not trigger accidental duplicate billing/records. If you intentionally re-run a model to measure variance, include `replicate_id` in the key and budget it separately.

## 9. Managing Concurrency, Timeouts, and Provider Rate Limits

Raising concurrency shortens CI duration yet can trigger 429s, timeouts, retry amplification, and cost spikes. Choose concurrency based on provider quotas and budget, not merely CPU worker counts.

### 9.1. Per-Dependency Concurrency Limits

Use independent semaphores:

- Candidate model calls: max 3.
- Judge calls: max 2.
- Embedding calls: max 4.
- Tool mock/test service: max 5.

These are examples. Candidate and judge models may share the same provider quota; if so, the coordinator must share rate-limit budget rather than treating them independently.

### 9.2. Per-Operation Timeouts

Configure:

- Per-attempt timeout.
- Logical operation deadline.
- Whole CI job timeout.
- Maximum retry attempts.
- Maximum queue wait.

A case deadline should never exceed the job deadline. Once budget or time expires, do not start new cases/calls.

### 9.3. Retry Policy for Provider Throttling

For HTTP 429 or transient 5xx:

- Honor `Retry-After` when present.
- Exponential backoff + jitter.
- Cap retry attempts and total deadline.
- Count retry requests against the call/cost budget.
- Record attempt failures separately from logical case outcomes.

Never retry validation errors, invalid credentials, or policy denials as if they were transient.

### 9.4. Fair Scheduling

If one slice has many slow cases, it should not starve critical cases out of concurrency. You can:

- Prioritize critical cases.
- Enforce per-slice concurrency caps.
- Round-robin across slices.
- Reserve part of the budget for mandatory safety/tool cases.

Ensure case selection never drops critical slices just because earlier cases exhausted the budget.

## 10. CI Runner: Orchestration and Budget Enforcement

The CI runner should act as a coordinator responsible for selecting cases, reserving budget, dispatching calls, collecting results, and evaluating the gate. Never let individual tests call providers without shared accounting.

### 10.1. End-to-End Pipeline

```text
Pull request event
      |
      v
Resolve changed components
      |
      v
Select tier + mandatory cases + targeted slices
      |
      v
Estimate calls / tokens / cost / time
      |
      v
Budget preflight ---- over cap ----> BLOCKED_BUDGET
      |
      v
Run deterministic tests
      |
      v
Run bounded live evaluations
      |
      v
Persist per-case artifacts + traces + metrics
      |
      v
Aggregate by slice and compare baseline
      |
      v
Quality / safety / cost / latency gates
      |
      v
PASS / FAIL / INCONCLUSIVE / INFRA_ERROR
```

### 10.2. The Runner Must Know Every Case's Exact State

Do not use only PASS/FAIL. Use explicit statuses:

| Status | Meaning |
|---|---|
| `PASS` | Case completed and passed rubric/gates |
| `FAIL` | Valid result yet behavior failed criteria |
| `INVALID` | Unscorable output / schema violation |
| `ERROR` | Application/dependency execution error |
| `TIMEOUT` | Operation exceeded timeout/deadline |
| `NOT_RUN_BUDGET` | Skipped because budget ran out |
| `SKIPPED` | Outside selected tier/slice |
| `INCONCLUSIVE` | Insufficient evidence to decide |
| `INFRA_ERROR` | CI/provider/collector infrastructure failure |
| `FLAKY_RECOVERED` | Failed first attempt, succeeded on policy rerun |

Never collapse `NOT_RUN_BUDGET`, `SKIPPED`, or `INFRA_ERROR` into `PASS`. Coverage reports must clarify whether the denominator is selected, executed, or completed cases.

### 10.3. Budget Manager Pseudocode

```text
class Budget:
    max_calls
    max_input_tokens
    max_output_tokens
    max_cost
    deadline
    calls_used = 0
    input_tokens_used = 0
    output_tokens_used = 0
    cost_used = 0
    reserved_calls = 0
    reserved_input_tokens = 0
    reserved_output_tokens = 0
    reserved_cost = 0

    def reserve(estimated_input, estimated_output, estimated_cost):
        with shared_lock:
            if now() >= deadline:
                return DENIED_DEADLINE
            if calls_used + reserved_calls + 1 > max_calls:
                return DENIED_CALL_CAP
            if input_tokens_used + reserved_input_tokens + estimated_input > max_input_tokens:
                return DENIED_INPUT_TOKEN_CAP
            if output_tokens_used + reserved_output_tokens + estimated_output > max_output_tokens:
                return DENIED_OUTPUT_TOKEN_CAP
            if cost_used + reserved_cost + estimated_cost > max_cost:
                return DENIED_COST_CAP
            reserved_calls += 1
            reserved_input_tokens += estimated_input
            reserved_output_tokens += estimated_output
            reserved_cost += estimated_cost
            return Reservation(estimated_input, estimated_output, estimated_cost)

    def reconcile(reservation, actual_usage):
        with shared_lock:
            reserved_calls -= 1
            reserved_input_tokens -= reservation.input_tokens
            reserved_output_tokens -= reservation.output_tokens
            reserved_cost -= reservation.cost
            calls_used += 1
            input_tokens_used += actual_usage.input_tokens
            output_tokens_used += actual_usage.output_tokens
            cost_used += actual_usage.cost

    def release(reservation):
        with shared_lock:
            reserved_calls -= 1
            reserved_input_tokens -= reservation.input_tokens
            reserved_output_tokens -= reservation.output_tokens
            reserved_cost -= reservation.cost
```

This pseudocode uses a shared lock to illustrate atomic reservation. Production runners require durable reservations/leases when workers span multiple processes or hosts; handle reservation expiry, release on unsent calls, missing usage, and provider billing after timeouts. If actual usage exceeds the estimate, record the overrun and block new reservations until budget is re-evaluated. Never default missing usage metadata to 0; record `UNKNOWN_USAGE` and apply conservative caps.

### 10.4. Case Runner Pseudocode

```text
def budgeted_invoke(role, estimate, operation):
    reservation = budget.reserve(
        estimate.input_tokens,
        estimate.output_tokens,
        estimate.cost
    )
    if reservation.denied:
        raise BudgetExhausted(reservation.reason)

    dispatched = false
    try:
        dispatched = true
        response = operation()
        budget.reconcile(reservation, usage_from(response))
        return response
    except Exception as error:
        if dispatched:
            budget.reconcile(reservation, usage_or_unknown(error))
        else:
            budget.release(reservation)
        raise

for case in selected_cases:
    if not run_deadline.has_time_for(case.timeout):
        mark(case, NOT_RUN_BUDGET)
        continue

    try:
        result = evaluate(
            case,
            invoke=budgeted_invoke,
            timeout=case.timeout
        )
        persist(case, result, candidate_fingerprint)
    except BudgetExhausted as error:
        mark(case, NOT_RUN_BUDGET, reason=error.reason)
    except InfrastructureError as error:
        persist_case_error(case, INFRA_ERROR, error)
```

`evaluate` must call `budgeted_invoke` separately for each external call: candidate model, judge, embedding, reranker, or billed dependency. That way a case making multiple calls reserves multiple times and is never miscounted as one call. The runner must guarantee reservations reconcile/release cleanly across all lifecycle paths, including cancellations and exceptions; production must also handle dispatched requests whose usage metadata never returns.

## 11. Example CI Workflow with Explicit Caps

The example below shows a GitHub Actions-style YAML workflow. Command names and config files represent a hypothetical project contract; substitute your actual runner. The goal is to illustrate how a gate pins inputs, caps the run, and uploads artifacts even when evaluation fails.

```yaml
name: ai-regression

on:
  pull_request:
    paths:
      - "prompts/**"
      - "src/**"
      - "evaluation/**"
      - "config/models/**"

jobs:
  deterministic:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Unit and fixture tests
        run: ./gradlew test

  pr-evaluation:
    needs: deterministic
    runs-on: ubuntu-latest
    timeout-minutes: 8
    env:
      EVAL_TIER: pr-smoke
      EVAL_MAX_CASES: "24"
      EVAL_MAX_CANDIDATE_CALLS: "32"
      EVAL_MAX_JUDGE_CALLS: "30"
      EVAL_MAX_TOTAL_CALLS: "68"
      EVAL_MAX_INPUT_TOKENS: "85000"
      EVAL_MAX_OUTPUT_TOKENS: "15000"
      EVAL_MAX_COST_USD: "0.50"
      EVAL_MAX_RETRIES: "6"
      EVAL_CONCURRENCY: "3"
      EVAL_DEADLINE_SECONDS: "300"
    steps:
      - uses: actions/checkout@v4
      - name: Budget preflight
        run: ./gradlew evalPreflight
      - name: Run bounded evaluation
        run: ./gradlew evalRegression
      - name: Upload evaluation artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: ai-regression-${{ github.sha }}
          path: build/evaluation-results/
```

Never commit provider API keys in YAML. Use the CI secret store and grant secrets only to jobs that must call providers. When forked pull requests are denied secrets, skip the live provider suite and report `INCONCLUSIVE`/`SKIPPED` per policy while still running the deterministic suite.

### 11.1. Why Separate Preflight?

`evalPreflight` should:

- Resolve changed scope and tier.
- Verify required cases.
- Load the baseline artifact.
- Estimate call/token/cost budgets.
- Confirm secrets and provider endpoints are configured.
- Fail fast if config is invalid or estimates exceed caps.

### 11.2. Why Upload Artifacts with `always`?

When evaluation FAILS or exhausts budget, per-case results and failure summaries must still be saved for triage. Never upload raw prompts/secrets; artifacts must obey retention/access policies.

### 11.3. Do Not Rely on CI Timeout as the Only Budget Mechanism

Job timeouts usually kill the process, yet dispatched provider calls may still complete and incur charges. The runner needs internal deadlines, request cancellation, and usage reconciliation before the job exits whenever possible.

## 12. Storing Evaluation Artifacts for Reproducibility and Review

A gate returning only a red X or green checkmark is not enough for debugging. Store per-case results, aggregate metrics, config fingerprints, and links to redacted traces/logs.

### 12.1. Run Manifest

Every run should emit a manifest:

```yaml
run:
  run_id: "ci-2026-11-27-1842"
  commit_sha: "abc123..."
  pull_request: 418
  tier: "pr-smoke"
  started_at: "2026-11-27T18:42:00Z"
  dataset_version: "eval-dataset-v12"
  rubric_version: "rubric-v5"
  evaluator_version: "judge-eval-v3"

candidate:
  prompt_version: "answer-v19"
  model_id: "provider/model-revision"
  model_parameters_hash: "sha256:..."
  retriever_version: "hybrid-v8"
  index_snapshot: "policy-index-2026-11-26"
  tool_schema_version: "tools-v6"
  pipeline_version: "pipeline-v14"

budget:
  max_cases: 24
  max_model_calls: 48
  max_judge_calls: 24
  max_input_tokens: 100000
  max_output_tokens: 20000
  max_cost_usd: 2.00
  max_duration_seconds: 300
```

Values here are illustrative. Never put API keys, full prompts, or customer data in the manifest.

### 12.2. Per-Case Result

A result record can contain:

| Field | Meaning |
|---|---|
| `run_id` / `case_id` | Links run and case |
| `candidate_fingerprint` | Candidate config hash |
| `status` | PASS/FAIL/INVALID/ERROR/TIMEOUT/... |
| `quality_scores` | Relevance, groundedness, correctness, tool accuracy |
| `failure_reasons` | Standardized failure codes |
| `latency_ms` | Wall-clock and stage durations |
| `token_usage` | Input/output/cached/reasoning if supported by provider |
| `estimated_cost` | Cost per pricing snapshot |
| `attempts` | Dependency attempts/retries |
| `trace_ref` | Opaque trace reference if available |
| `artifact_ref` | Reference to access-controlled output/evidence artifact |

Per-case outputs may contain answers or snippets; store them only when permitted by retention/privacy policies. CI summaries should prioritize IDs, scores, reason codes, and references.

### 12.3. Aggregate Report

The aggregate report needs:

- Selected, completed, skipped, and not-run case counts.
- Status counts across PASS/FAIL/INVALID/ERROR/TIMEOUT.
- Coverage across required slices.
- Overall and per-slice quality scores.
- Confidence intervals or uncertainty indicators when available.
- Per-case regression list.
- Token/cost/latency distributions.
- Retry, cache hit/miss, and infrastructure failure counts.
- Gate decision with rationale.

### 12.4. Storing Baseline Snapshots

Baselines must be immutable by fingerprint. When updating a baseline, create a new baseline version and record:

- Who approved it.
- Candidate config fingerprint.
- Dataset/rubric/evaluator versions.
- Per-case and aggregate results.
- Rationale for accepting trade-offs.

Never overwrite the active baseline before a new candidate passes release approval.

## 13. Observing CI Runs: Metrics, Traces, and Cost

The CI regression runner is also an application needing observability. When budgets drain quickly or jobs slow down, traces and metrics show where calls went.

### 13.1. Metrics for the Evaluation Runner

| Metric | Type | Dimensions |
|---|---|---|
| `eval.cases.selected` | Counter/Gauge | tier, feature |
| `eval.cases.completed` | Counter | tier, status |
| `eval.model.calls` | Counter | provider, model alias, role |
| `eval.judge.calls` | Counter | judge alias, rubric |
| `eval.tokens.input` | Counter | model alias, role |
| `eval.tokens.output` | Counter | model alias, role |
| `eval.cost.usd` | Counter | provider, model alias, role |
| `eval.case.duration` | Histogram | task type, tier |
| `eval.budget.remaining` | Gauge | budget type, tier |
| `eval.cache.hit` | Counter | artifact type |
| `eval.retry.attempts` | Counter | dependency, reason |

Never put commit SHA, run ID, case ID, trace ID, or prompt text into metric labels. Those IDs belong in the run manifest/result store.

### 13.2. Trace for an Evaluation Case

A trace can look like:

```text
eval.run
  └── eval.case
      ├── app.rag.retrieve
      │   ├── retrieval.query_rewrite
      │   └── vector_store.search
      ├── app.ai.model.generate
      │   └── HTTP client request
      ├── app.ai.tool.execute
      └── eval.judge
          └── judge.model.generate
```

Span names should be stable. Add case ID/run ID to trace attributes only when allowed by policy, and never to metric tags.

### 13.3. Separating Candidate Calls and Judge Calls

Judges can consume a substantial share of the budget. Reports must separate:

- Candidate model input/output tokens.
- Judge model input/output tokens.
- Embedding/reranking costs.
- Tool/dependency calls.
- Retry attempts.

If you only report total cost, the team cannot tell whether cost growth came from the candidate or the evaluator.

### 13.4. Cost by Pricing Snapshot

Model prices can change. Store the pricing snapshot/version used to compute costs, including:

- Provider and model/deployment ID.
- Input/output rates.
- Cached input rate if applicable.
- Currency and effective date.
- Token categories billed.

When usage metadata is missing, label costs explicitly as estimated/unknown. Never report exact costs based solely on token estimates.

### 13.5. Trace Sampling in CI

The PR smoke suite can enable 100% sampling because case counts are small, whereas the full nightly suite may need selective sampling to bound telemetry volume. Metrics and result records must always stay complete per contract, independent of trace sampling.

For failed cases or budget exhaustion, prioritize keeping traces per policy. Never log raw prompts/answers merely because a trace was retained.

## 14. Gate Decisions: PASS, FAIL, INCONCLUSIVE, or INFRA_ERROR

A realistic gate needs more than two states. Collapsing everything other than PASS/FAIL into PASS creates false confidence; turning every provider outage into FAIL blocks pull requests over infrastructure.

### 14.1. Decision Rules

| Decision | Condition | CI Behavior |
|---|---|---|
| `PASS` | Coverage met, all hard gates pass, relative gates pass | Allow merge per branch policy |
| `FAIL` | Valid regression or hard safety gate violated | Block |
| `INCONCLUSIVE` | Budget exhausted, missing coverage, missing CI secrets, insufficient confidence | Do not auto-pass; require rerun/review per policy |
| `INFRA_ERROR` | Provider outage, collector/runner unavailable, invalid credentials | Retry/fix infrastructure; never convert to quality pass |
| `CONFIG_ERROR` | Missing or incompatible baseline/rubric/dataset/config | Block until config fixed |

### 14.2. Coverage Is a Prerequisite

Example required coverage:

- All critical cases ran.
- All mandatory slices meet minimum case counts.
- Zero `NOT_RUN_BUDGET` cases in the critical set.
- Judge/evaluator is healthy and meets calibration thresholds.

If a critical case never ran, a strong overall quality score cannot turn the gate into `PASS`.

### 14.3. Budget Exhaustion

When budget is exhausted:

- Stop dispatching new calls.
- Cancel pending calls if supported by the client.
- Reconcile received usage.
- Persist completed cases.
- Mark remaining cases `NOT_RUN_BUDGET`.
- Return `INCONCLUSIVE` or `CONFIG_ERROR` depending on cause.

Never shrink the denominator or drop failing cases to boost scores.

### 14.4. Quality Failures vs. Infrastructure Failures

Examples:

- Model states a wrong fact in a valid response: `FAIL`.
- Model provider times out with no answer: `TIMEOUT`/`INFRA_ERROR` per root-cause classification.
- Judge returns invalid JSON: `INVALID`.
- Collector drops traces while answers and evaluation results exist: quality can still be evaluated, while the observability gate may independently `FAIL`.
- Repeated provider 429s from excessive CI concurrency: infrastructure/rate-limit issue; still count attempts/cost and preserve the reliability signal.

A gate can emit sub-decisions: `quality=PASS`, `observability=FAIL`, `cost=PASS`. The overall decision follows the strictest policy across required gates.

### 14.5. Audited Manual Overrides

If an override is needed:

- Require authorized approval.
- Record rationale and scope.
- Preserve the original gate result.
- Never alter per-case results to fake a `PASS`.
- File a follow-up issue for any open risk.

## 15. Securing Secrets and Access Control in CI

The evaluation runner calls model providers and may handle sensitive data. CI pipelines must govern secrets, datasets, and artifacts.

### 15.1. Secrets

- Store API keys in the CI secret manager.
- Scope secrets strictly to jobs calling providers.
- Never expose secrets to untrusted forked pull requests.
- Never print environment variables or request headers to logs.
- Rotate keys and enforce project/quota limits where supported by providers.
- Use dedicated CI keys to isolate billing/usage from production.

### 15.2. Dataset Access

- Prefer synthetic/anonymized cases.
- Separate restricted datasets from public CI jobs.
- Control who can download artifacts.
- Set retention limits for raw model outputs/traces.
- Never put customer identifiers into filenames or metric labels.

### 15.3. Artifact Redaction

Before uploading:

- Redact prompts/answers where required by policy.
- Strip API keys, auth headers, cookies, and tool secrets.
- Store only necessary evidence snippets.
- Keep opaque references to retrieve protected artifacts.
- Test redaction using canary values.

### 15.4. Pull Requests from Forks

For untrusted pull requests:

- Run T0 deterministic tests.
- Optionally run offline fixture evaluations.
- Never grant provider secrets or access to restricted datasets.
- Mark live evaluations `SKIPPED`/`INCONCLUSIVE`.
- Run live evaluations once code reaches a trusted branch or passes an approval gate.

Never grant untrusted code access to secrets merely because a job contains a regression step.

## 16. Worked Example: Calculating a PR Smoke Budget

Suppose a pull request modifies the policy assistant's prompt. The smoke suite has 24 cases:

- 12 RAG normal.
- 4 no-evidence.
- 4 tool read/deny.
- 2 structured output.
- 2 critical facts.

Each case expects:

- 1 candidate model call.
- 1 judge call.
- 1 embedding call only on cache miss.
- Average candidate input: 1,500 tokens.
- Average candidate output: 300 tokens.
- Judge input: 1,000 tokens and output: 120 tokens.

### 16.1. Estimating Calls

Assuming 100% hit rate on embedding fixtures/cache:

\[
N_{\text{candidate}}=24,\quad
N_{\text{judge}}=24,\quad
N_{\text{embedding}}=0
\]

That totals 48 model/judge calls. If policy permits at most one retry per case, worst case adds 24 extra attempts. A run-level retry cap of 6–8 attempts proactively bounds cost; once exhausted, remaining cases must be flagged per actual error/coverage state. If retries are required for every case, raise the retry and total-call budgets accordingly.

### 16.2. Estimating Tokens

Candidate:

\[
T_{\text{candidate,in}}=24 \times 1{,}500=36{,}000
\]
\[
T_{\text{candidate,out}}=24 \times 300=7{,}200
\]

Judge:

\[
T_{\text{judge,in}}=24 \times 1{,}000=24{,}000
\]
\[
T_{\text{judge,out}}=24 \times 120=2{,}880
\]

Estimated totals:

- Input: 60,000 tokens.
- Output: 10,080 tokens.

This is an average-based estimate. Hard caps must sit comfortably above averages or use per-case upper bounds; otherwise a few long-context cases can halt the run mid-way.

### 16.3. Estimating Cost

Assume an illustrative pricing snapshot:

- Candidate input: 2 USD / 1M tokens.
- Candidate output: 8 USD / 1M tokens.
- Judge input: 1 USD / 1M tokens.
- Judge output: 4 USD / 1M tokens.

Candidate cost:

\[
\frac{36{,}000}{10^6}\times2+
\frac{7{,}200}{10^6}\times8
=0.1296\text{ USD}
\]

Judge cost:

\[
\frac{24{,}000}{10^6}\times1+
\frac{2{,}880}{10^6}\times4
=0.03552\text{ USD}
\]

Total estimated cost is 0.16512 USD, excluding embedding cache misses, retries, reasoning tokens, or provider-specific fees. Pricing here illustrates calculation mechanics only, not current rates.

### 16.4. Setting Caps with Safety Margins

A configuration might set:

| Budget | Estimate | Hard Cap |
|---|---:|---:|
| Cases | 24 | 24 |
| Candidate calls | 24 | 32 |
| Judge calls | 24 | 30 |
| Input tokens | 60,000 | 85,000 |
| Output tokens | 10,080 | 15,000 |
| Cost | 0.17 USD | 0.50 USD |
| Wall-clock | 150 s | 300 s |

Caps must be enforced against actual usage. If a run passes quality gates yet hits the hard cost cap with missing cases, the decision is `INCONCLUSIVE`, not `PASS`.

### 16.5. Example Quality Decision

Baseline and candidate across the same 24 cases:

The quality scores below are normalized mean rubric scores on a 0–100 scale rather than binary pass counts; therefore percentages may not be exact multiples of 1/24.

| Metric | Baseline | Candidate | Gate |
|---|---|---|---|
| Groundedness | 91% | 92% | Drop no more than 2 pp |
| Retrieval relevance | 94% | 93% | Drop no more than 3 pp |
| Tool correctness | 100% | 100% | Zero regression |
| Critical facts | 2/2 | 2/2 | Mandatory 2/2 |
| p95 latency | 2.8 s | 3.0 s | Increase no more than 15% |
| Cost/case | 0.006 USD | 0.007 USD | Increase no more than 10% |

Groundedness, retrieval, tool, and critical gates pass. Latency rises ~7.1%, while cost/case rises ~16.7%; the cost gate fails without explicit approval or justification. The candidate does not `PASS` merely because quality rose.

## 17. Regression Triage and Release Workflow

When a gate `FAIL`s, the report must help locate whether the shift came from prompt, retrieval, model, tools, evaluator, or infrastructure.

### 17.1. Classifying Regressions

| Pattern | Possible Cause | Investigation Direction |
|---|---|---|
| Groundedness drops, retrieval relevance stable | Prompt/context usage or generation model | Compare prompts, citations, and answer claims |
| Retrieval relevance drops | Index/chunking/embedding/topK/filters | Compare retrieved source IDs and ranks |
| Tool accuracy drops | Tool schema/description/selection | Compare tool calls, arguments, and policy decisions |
| Invalid output rises | Structured output/parser/schema | Inspect sanitized raw output and validation errors |
| Cost rises, quality flat | Longer prompts, higher topK, retries/judge calls | Inspect token breakdown and attempt counts |
| Latency rises, tokens flat | Queues, provider latency, connection pools | Inspect traces and wait durations |
| All judge scores shift together | Rubric/judge model/config drift | Check evaluator fingerprint/calibration |
| Only one slice drops | Change affects a specific feature/language/doc type | Review cases inside that slice |

### 17.2. Regression Triage Workflow

1. Confirm dataset/rubric/evaluator fingerprints match the baseline.
2. Identify cases and slices that changed status/score.
3. Open redacted traces/artifacts for representative cases.
4. Compare prompts, retrieved evidence, tool calls, and model usage.
5. Separate quality failures from provider/CI infrastructure errors.
6. Build a minimal reproducer and add a case to the regression dataset if needed.
7. Update the baseline only after review/approval with documented trade-offs.

### 17.3. Never Edit Expected Results Just to Turn the Gate Green

If a candidate intentionally changes behavior, expected behavior may need updating. Procedure:

- Confirm that the product requirement actually changed.
- Review the new expected behavior independently of candidate output.
- Bump the dataset version and document the reason.
- Re-run baseline/candidate on the new dataset where possible.
- Preserve old results for audit.

Never let the prompt author immediately edit expected answers right after seeing a `FAIL` without independent review.

### 17.4. Confidence-Based Rollout

A release lifecycle can follow:

```text
PR smoke PASS
    |
    v
Nightly regression PASS
    |
    v
Release qualification + human review
    |
    v
Canary rollout
    |
    v
Production metrics/traces/feedback
    |
    +---- regression detected ----> rollback / disable feature
    |
    v
Expand rollout
```

Canary rollouts must monitor production quality proxies, error rate, cost, p95 latency, and tool safety. Passing CI does not guarantee all live traffic resembles the dataset.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Running the full dataset on every PR | Slow and expensive CI | Tiered suites and targeted slices |
| Running only easy cases | Misses hallucinations/tool misuse | Mandatory negative/critical cases |
| Relying only on mean scores | Hides regressions in small slices | Per-slice and per-case gates |
| No absolute safety gates | Average quality hides policy violations | Hard safety thresholds |
| Checking budget only after the run | Spend already exceeded cap | Preflight + atomic runtime reservations |
| Ignoring judge calls in budget | Underestimates tokens/cost | Separate candidate/judge budgets |
| Ignoring retries in budget | Provider calls/cost overrun estimates | Dedicated retry budget |
| Cache key uses only case ID | Candidate reads baseline results | Full candidate-fingerprinted keys |
| Retrying flakes and erasing first failure | Masks reliability regressions | Preserve `FLAKY_RECOVERED` |
| Treating budget-skipped cases as PASS | Corrupts coverage | `NOT_RUN_BUDGET` and `INCONCLUSIVE` |
| Changing judge alongside candidate | Cannot isolate cause of regression | Pin evaluator or use a calibration bridge |
| Unversioned dataset edits | Baselines become incomparable | Immutable dataset versions |
| Putting raw prompts in CI artifacts | Privacy/security leak | Redaction, protected references, retention |
| Giving fork PRs provider secrets | Secret exfiltration | Separate deterministic and trusted live jobs |
| Counting traces for eval coverage | Sampling distorts denominators | Sampling-independent result store |
| Relying on CI timeout as budget | Dispatched calls may still be billed | Internal deadlines/cancellation/accounting |
| Updating baseline right after FAIL | Legitimizes regressions | Approval and audit trail |

## 19. Practice Lab: Building a CI Regression Gate for Spring AI

**Scenario:** A policy assistant uses hybrid RAG, `ChatClient`, an order-lookup tool, and a judge model scoring relevance/fact checking. The team updates the prompt and raises topK from 4 to 6. PRs must run fast, enforce spend/token caps, and store artifacts for review.

### Part A — Preparing the Dataset

1. Create a fixed-version dataset with 24 smoke cases.
2. Require RAG normal, no-evidence, tool allow/deny, structured output, and critical fact cases.
3. Attach risk tier, feature, task type, and rubric version.
4. Verify zero customer data/secrets appear in fixtures.
5. Pin an immutable baseline.

### Part B — Designing the Budget

1. Estimate candidate/judge/embedding calls.
2. Estimate input/output tokens per role.
3. Capture a pricing snapshot and estimate cost.
4. Set hard caps for cases, calls, tokens, cost, retries, concurrency, and deadline.
5. Perform atomic reservation before every external call.
6. Upon exhaustion, halt dispatch and mark remaining cases `NOT_RUN_BUDGET`.

### Part C — Running in CI

1. Run T0 deterministic tests.
2. Resolve changed scope and pick PR smoke/targeted suites.
3. Run preflight to validate baseline, dataset, secrets, and budget.
4. Run bounded live evaluations with fake tool dependencies.
5. Collect metrics/traces and per-case results.
6. Upload sanitized artifacts even when the gate FAILS.

### Part D — Comparing and Deciding

1. Compare candidate vs. baseline on identical cases.
2. Check overall and per-slice quality.
3. Verify critical facts/tool permissions.
4. Compare p95 latency and cost/case.
5. Check coverage and confidence/uncertainty.
6. Emit `PASS`/`FAIL`/`INCONCLUSIVE`/`INFRA_ERROR`.
7. Triage regressed cases and update the baseline only via approval.

### Self-Check Questions

**1. Why not run the full dataset on every PR?**  
Because each case can trigger multiple model/judge/tool calls, making CI slow and costly. Tiered suites keep feedback fast while reserving full suites for nightly/release runs.

**2. If 24 cases are selected yet only 20 run due to the cost cap, does the gate PASS?**  
No, if required coverage is unmet. Record the 4 cases as `NOT_RUN_BUDGET` and return `INCONCLUSIVE` or block per policy.

**3. Why must the cache key include prompt/model/pipeline versions?**  
To prevent a new candidate from reading answers or judge scores from an older configuration and masking regressions.

**4. What if quality rises yet cost exceeds the hard cap?**  
The gate does not `PASS` under policy. Either optimize or obtain audited approval if the trade-off is acceptable.

**5. Does a judge timeout mean the answer FAILS?**  
No. Judge execution errored or lacked a valid verdict. Classify as `ERROR`/`INCONCLUSIVE`, never a quality `FAIL`.

**6. When a flaky test passes on rerun, should the initial failure be deleted?**  
No. Keep the initial record, mark `FLAKY_RECOVERED`, and investigate reliability. For critical checks, policy may still require blocking.

**7. Does a sampled-out trace lose the evaluation result?**  
No. Result persistence and metrics coverage must remain independent of trace sampling.

## 20. Key Takeaways

- **Regression gates** compare candidates against baselines on versioned datasets, rubrics, and evaluators.
- **Tiered CI** runs deterministic tests on every commit, PR smoke/targeted suites for fast feedback, and nightly/release suites for broad coverage.
- **Dataset slices** must cover task types, negative cases, and critical risks—not only easy questions.
- **Budgets** must cap cases, model/judge calls, tokens, cost, retries, concurrency, and wall-clock time.
- **Preflight and runtime reservations** prevent runs from starting over cap and prevent parallel workers from overshooting budget together.
- **Quality gates** need absolute safety thresholds, relative non-inferiority margins, and per-slice/per-case checks.
- **Statistical uncertainty** must be surfaced; insufficient evidence is `INCONCLUSIVE`, never `PASS`.
- **Judges/evaluators** must be pinned/calibrated; never swap the judge alongside the candidate without a calibration bridge.
- **Cache keys** must include every version/config affecting outputs; caching must never mask candidate regressions.
- **Retries** must count toward call/cost budgets without erasing initial failures.
- **Run artifacts** require manifests, per-case results, aggregate reports, and immutable baseline snapshots.
- **Metrics/traces** aid CI troubleshooting, yet trace sampling must never alter coverage or result persistence.
- **CI states** must distinguish `PASS`, `FAIL`, `INCONCLUSIVE`, `INFRA_ERROR`, and `CONFIG_ERROR`.
- **Secrets/datasets/artifacts** must be protected; forked PRs must never automatically receive provider credentials.
- **Release rollouts** combine CI qualification, human review, canary stages, and production monitoring.

Setting up bounded-budget regression checks in CI lets Spring AI teams catch quality regressions from prompt, model, retrieval, or tool changes prior to release while keeping tokens, spend, and execution time under control. With structured datasets, immutable baselines, reserved budgets, slice-level quality gates, and traceable artifacts, CI becomes a reliable part of the quality-improvement loop rather than an expensive, opaque batch of model calls.
