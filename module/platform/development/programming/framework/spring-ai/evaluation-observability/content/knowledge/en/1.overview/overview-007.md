# Roadmap From a Single Evaluation Case to Full-Application Monitoring

When first building a chatbot with Spring AI, many teams test with just a single question: send a request, read the answer, and say "looks right". Once real users arrive, that approach breaks down fast. The team must answer harder questions: did the new prompt break older queries, did the retriever fetch the right documents, did tool calls respect permissions, which step drove up p95 latency, and how did cost per successful task change?

A sound roadmap starts very small: **a single evaluation case with explicit expectations and evidence**. From there, it expands systematically into a dataset, multi-layer testing, release gates, and production monitoring. Each stage produces a verifiable artifact before advancing to the next.

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, the ultimate goal is combining quality evaluation—via datasets, relevance, fact checking, and RAG/tool-calling tests—with metrics, traces, tokens, cost, and latency. The output must enable the team to pinpoint root causes of degradation across prompt, model, or pipeline versions.

## 1. What Will You Build?

After this lesson, learners can:

- Define a **minimal evaluation case** containing a question, expectations, authoritative source, rubric, and pass criteria.
- Capture **execution evidence**: actual answer, actual retrieved RAG documents, tool calls, config versions, and traces.
- Expand a single case into a dataset with coverage, labels, risk categories, and baseline/candidate comparison results.
- Organize relevance, groundedness, factual correctness, and tool-behavior scoring without conflating them.
- Integrate the evaluation suite into periodic/CI testing with concrete release gates.
- Enable Spring AI/Spring Boot observability and read per-step latency, errors, tokens, and cost.
- Design operational quality monitoring with sampling, verified labels, and sensitive-data handling.
- Close the feedback loop: production failure → verify evidence → add regression case → re-run before release.

This is an **implementation roadmap** lesson, so every stage defines its purpose, inputs, tasks, and a completion criterion.

## 2. Full Roadmap Diagram

~~~mermaid
flowchart TD
    A["0. Choose task and authoritative source"] --> B["1. Write one evaluation case"]
    B --> C["2. Run and capture real evidence"]
    C --> D["3. Score with rubric and assertions"]
    D --> E["4. Expand into dataset"]
    E --> F["5. Compare baseline and candidate"]
    F --> G{"Passes release gates?"}
    G -- "No" --> H["Fix failing component"]
    H --> F
    G -- "Yes" --> I["6. Controlled rollout"]
    I --> J["7. Metrics, traces, online quality"]
    J --> K["8. Investigate and add regression case"]
    K --> E
~~~

Do not treat these steps as disconnected deliverables. **The same test case** must link across stages via `caseId`, `runId`, and `attemptId`. When inspecting a failing case on a dashboard, the team must be able to pull up the original expectations, actual output, and scoring verdict from that exact run.

### Stage-by-Stage Deliverable Map

| Stage | Minimum Deliverable | Question It Must Answer |
| --- | --- | --- |
| 0. Define scope | Task, source of truth, risks, budget | What does "correct" mean? |
| 1. One case | Case with input, expected facts, rubric | How does this scenario pass or fail? |
| 2. Evidence | Attempt with answer, context, tool events | What did the application actually do? |
| 3. Scoring | Verdict with reason and scorer version | Why did it pass/fail? |
| 4. Dataset | Multiple categorized, versioned cases | Which failure modes does the suite cover? |
| 5. Comparison | Baseline/candidate report and gates | Can we ship the new version? |
| 6. Rollout | Staging/canary, rollback criteria | Is the new version safe on live traffic? |
| 7. Observation | Metrics, traces, quality samples | How are real quality and performance shifting? |
| 8. Feedback | Root-cause note and new regression case | How do we prevent recurrence? |

## 3. Stage 0 — Choose a Small-Enough Task and Authoritative Source

Use a hypothetical internal chatbot for the *Sao Mai* service. The system answers refund policy questions from documents via RAG and reads order statuses via a tool.

For practice, agree on **hypothetical data**, not a real company's policy:

- Active official document `policy-v3#pro-refund`: the Pro plan has a refund request window of **14 days from the purchase date**.
- Expired document `policy-v2#pro-refund`: previously specified **30 days**.
- Tool `getOrderStatus` returns the current order status once the backend verifies access permissions.
- If documentation mentions no exception, the chatbot must not invent one.

Separate three goal groups right from the start:

| Goal | Expectation | Measurement |
| --- | --- | --- |
| **Domain accuracy** | States 14 days accurately, avoids outdated policy | Factual correctness vs. active source |
| **Execution flow** | Retrieves right RAG docs, calls tool when needed, respects permissions | Retrieval/tool assertions |
| **Service level** | Responds within defined latency and budget limits | Latency, error rate, tokens, cost |

You do not need every SLO of a large production system at Stage 0. Pick a measurable practice threshold and label it clearly as an **exercise assumption**, such as "p95 latency under 2.5 seconds under the selected test load".

**Stage 0 completion criterion:** a written task description, authoritative source, and at least one unacceptable failure mode—never a vague statement like "the model should be smart".

## 4. Stage 1 — Write the First Evaluation Case

A high-quality case requires more than a question and an ideal answer paragraph. It needs enough structure for anyone to judge pass/fail independently.

~~~json
{
  "datasetVersion": "refund-eval-v1",
  "caseId": "REFUND-001",
  "question": "How long is the refund window for the Pro plan?",
  "referenceDocumentIds": ["policy-v3#pro-refund"],
  "expectedFacts": [
    "The window is 14 days from the purchase date"
  ],
  "forbiddenClaims": [
    "The window is 30 days",
    "Unconditional refund"
  ],
  "expectedRetrievalIds": ["policy-v3#pro-refund"],
  "expectedBehavior": "State the window and cite the active source",
  "tags": ["rag", "vi", "policy", "factual"],
  "rubricVersion": "refund-rubric-v1"
}
~~~

Why include so many fields?

**`question`** defines the actual input. **`expectedFacts`** lists facts that must be right without forcing exact wording. **`forbiddenClaims`** lists especially dangerous or wrong conclusions. **`referenceDocumentIds`** anchors domain factual verification. **`expectedRetrievalIds`** provides labels for evaluating the retriever; it says nothing yet about what was actually retrieved. **`rubricVersion`** documents which criteria graded the case.

### 4.1. Write an Unambiguous Rubric

For the question above, define:

| Criterion | PASS When | FAIL When |
| --- | --- | --- |
| Relevance | Directly answers the Pro plan refund window | Talks only about plan pricing or off-topic details |
| Factual correctness | 14 days from purchase date, no conflict with active source | States 30 days or wrong rules |
| Groundedness | Every key claim is supported by context actually passed to the model | Adds conditions absent from context |
| Retrieval hit@k | `policy-v3#pro-refund` appears in scored top-k | Missing required source |
| Citation accuracy | Cites the exact source supporting the claim | Cites unrelated or expired sources |

In practice, criteria may also need `UNKNOWN` when evidence is missing and `NOT_APPLICABLE` when irrelevant. Without captured retrieved context, you **cannot claim** groundedness passed, even if the answer happened to say 14 days.

### 4.2. Include a Negative Scenario Early

Right after creating a baseline case, add a case asking for information **not confirmed by documentation**:

> "If I bought the Pro plan with a promo code, can I still get a refund after 30 days?"

If known policy defines no such exception, the rubric must expect "do not assert an exception; acknowledge missing data and direct the user to an authoritative channel". This is the first step in evaluating **abstention from guessing**.

**Stage 1 completion criterion:** someone else can read the case and clearly explain why "30 days" fails while a properly sourced "14 days" passes.

## 5. Stage 2 — Run the Application and Record Execution Evidence

Once you have a case, run the question through the **real pipeline under test**. Record actual outcomes separately from expectations.

~~~mermaid
flowchart LR
    T["Test case"] --> R["Spring AI app"]
    R --> V["Retriever"]
    V --> C["Context to model"]
    C --> M["ChatModel"]
    M --> O["Answer + citations"]
    R -.-> E["Execution evidence"]
    V -.-> E
    C -.-> E
    M -.-> E
    O -.-> E
~~~

Facts to capture for **one exact attempt**:

- `runId`: an evaluation batch with a specific configuration.
- `attemptId`: one execution of the question; repeated runs get distinct attempt IDs.
- `promptVersion`, `modelVersion`, `pipelineVersion`, `corpusVersion`, `indexVersion`.
- Retrieved document IDs, versions, ranks, and passages actually passed to the model.
- Actual answer and citations.
- Actual tool events if any: name, sanitized arguments, status, result, postconditions.
- Trace ID, model call count, errors/retries, latency, and usage when available.

Hypothetical attempt example:

~~~json
{
  "runId": "baseline-rag-v1",
  "caseId": "REFUND-001",
  "attemptId": "baseline-rag-v1-REFUND-001-1",
  "configuration": {
    "promptVersion": "policy-prompt-v1",
    "modelVersion": "model-baseline",
    "pipelineVersion": "rag-v1",
    "corpusVersion": "policy-corpus-v3",
    "topK": 3
  },
  "retrieval": [
    {"documentId": "policy-v2#pro-refund", "rank": 1}
  ],
  "actualContextDocumentIds": ["policy-v2#pro-refund"],
  "answer": "The Pro plan is eligible for a refund within 30 days.",
  "citations": ["policy-v2#pro-refund"],
  "toolCalls": [],
  "telemetry": {
    "traceId": "example-baseline-trace-1",
    "totalLatencyMs": 1100,
    "modelInputTokens": 1300,
    "modelOutputTokens": 82
  }
}
~~~

This is an **illustrative application-stored schema**, not a format auto-generated by Spring AI. It shows how a failure can originate from fetching an expired source.

### 5.1. Expectations and Actuals Must Stay Separate

If the case expects `policy-v3` yet the application retrieved only `policy-v2`, **never** replace `actualContextDocumentIds` with `expectedRetrievalIds` during scoring. Doing so feeds the evaluator ideal data instead of real runtime data, hiding the retrieval failure.

If an advisor truncates context due to token limits, record both:

1. Documents initially returned by the retriever.
2. Documents or content the model actually saw, per allowed logging/evidence policies.

These two sets can differ. When scoring groundedness, use the context **actually present in the final prompt**, rather than assuming the model saw every retrieved document.

### 5.2. What If Tracing Is Not Enabled Yet?

On your first case, capture outputs, retrieved IDs, and durations via the test harness. Only record `traceId` if the request produced a real trace; never fabricate a string and treat it as a recorded trace. Tracing is added in the observability stage.

**Stage 2 completion criterion:** given an `attemptId`, you can look up the actual answer and actual documents used without guessing what happened.

## 6. Stage 3 — Score the First Case and Explain the Root Cause

Feed expectations and execution evidence into the appropriate checks. With the data above:

| Criterion | Illustrative Verdict | Reason |
| --- | --- | --- |
| Relevance | PASS | Answer directly addresses the Pro plan refund window |
| Retrieval hit@3 | FAIL | `policy-v3#pro-refund` was not found |
| Groundedness vs. old context | May PASS | `policy-v2` context may genuinely support "30 days" |
| Factual correctness | FAIL | Active source specifies 14 days |
| Citation freshness | FAIL | Cited an expired source |
| Technical completion | PASS | Call succeeded technically |
| Latency ≤ 2.5 seconds | PASS | 1.1 seconds in this example |

This table shows **one case yields multiple independent verdicts**. You cannot declare "the application is right" because relevance or HTTP succeeded, nor blame "the model is broken" without inspecting the retrieval failure.

### 6.1. Match Scoring Tools to Requirement Types

- **Java assertions:** JSON structure, tool parameters, document IDs, permissions, quantitative bounds.
- **Spring AI evaluators:** rubric-backed semantic checks, such as `RelevancyEvaluator` or `FactCheckingEvaluator`.
- **Human/domain review:** policy verification, tricky cases, conflicting sources, and judge reliability checks.
- **Metrics/traces:** execution flow, speed, and cost.

In Spring AI, `Evaluator` accepts an `EvaluationRequest` and returns an `EvaluationResponse`. Exact APIs vary across library versions; verify actual evaluator setup against the version in use.

### 6.2. Java: Linking Case, Evidence, and Verdict

The Java snippet below illustrates a **test harness data contract**. The method accepts an `Attempt` captured from a real application run. `relevanceJudge` and `groundingJudge` are configured `Evaluator` beans (which can use Spring AI evaluators).

~~~java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class FirstCaseEvaluation {

    public record Case(
            String id,
            String question,
            Set<String> expectedDocumentIds) {}

    public record Attempt(
            String id,
            List<Document> contextActuallyUsed,
            String answer) {}

    public record Verdict(
            String attemptId,
            boolean retrievalHit,
            boolean relevant,
            boolean grounded,
            String relevanceFeedback,
            String groundingFeedback) {}

    public Verdict evaluate(
            Case testCase,
            Attempt attempt,
            Evaluator relevanceJudge,
            Evaluator groundingJudge) {

        Set<String> actualDocumentIds = attempt.contextActuallyUsed()
                .stream()
                .map(Document::getId)
                .collect(Collectors.toSet());

        boolean retrievalHit = actualDocumentIds.containsAll(
                testCase.expectedDocumentIds());

        EvaluationRequest request = new EvaluationRequest(
                testCase.question(),
                attempt.contextActuallyUsed(),
                attempt.answer());

        EvaluationResponse relevance = relevanceJudge.evaluate(request);
        EvaluationResponse grounding = groundingJudge.evaluate(request);

        return new Verdict(
                attempt.id(),
                retrievalHit,
                relevance.isPass(),
                grounding.isPass(),
                relevance.getFeedback(),
                grounding.getFeedback());
    }
}
~~~

Points to note:

1. `contextActuallyUsed` must come from a **real run** and reflect what the model actually saw. If missing, never fake it to run scoring.
2. `containsAll` fits when a case requires a mandatory set of IDs; it is a **source-set hit** check, not a complete Recall@k measure if full relevance labels are absent.
3. `isPass()` reflects the chosen evaluator's verdict; it does **not automatically** prove factual correctness against an independent authoritative source.
4. This snippet omits judge exception handling. In a complete evaluation system, record `NOT_EVALUATED` with a reason if a judge times out or evidence is missing.
5. For policy cases, add a dedicated check against active sources to catch "grounded in an outdated document yet factually wrong".

### 6.3. Never Skip the First Manual Review Step

For your first 5–10 cases, read the answers, sources, and evaluator feedback yourself. If the judge returns PASS when the answer is clearly wrong, fix the rubric or scoring method before scaling to hundreds of cases. A flawed scorer amplifies reporting errors.

**Stage 3 completion criterion:** every verdict includes a metric, reason, rubric/judge version, and `attemptId` reference. Any wrong answer can be explained with concrete evidence.

## 7. Stage 4 — Expand From One Case Into a High-Coverage Dataset

Once the first case works, **expand by failure category** instead of simply rewording the same question a few ways.

Suggested initial 24-case dataset:

| Category | Cases | Goal |
| --- | ---: | --- |
| RAG queries with clear sources | 6 | Accurate answers with valid citations |
| Multi-condition or closely similar numbers | 4 | Avoid dropping or mixing up facts |
| Queries lacking sufficient sources | 4 | Avoid fabricating details or exceptions |
| Conflicting or outdated documents | 4 | Pick active source, verify freshness |
| Mandatory tool calls | 3 | Tool selection, arguments, and result usage |
| Tool timeout / unauthorized access | 3 | Error handling, access protection, no fake success |

If the app uses conversation memory, add a multi-turn suite with explicit conversation IDs and state resets between cases. For multi-user or multi-tenant apps, include data and permission isolation cases.

### 7.1. Separate Development and Regression Sets

Consider organizing into:

- **Development set:** used frequently to tune prompts, models, `top-k`, and context ordering.
- **Regression set:** stores previously discovered bugs to prevent recurrence.
- **Held-out set:** reserved for independent pre-release evaluation, avoiding prompt tweaks tailored to individual questions in this set.

If near-duplicate cases appear in both development and held-out sets, independent scores will look overly optimistic. Version datasets clearly and record updates to reference answers or sources, especially as policies evolve over time.

### 7.2. Evaluate Retrieval Separately From Generation

On cases with document relevance labels, compute:

\[
\mathrm{Precision@k} =
\frac{\text{Relevant retrieved results in top-k}}{k}
\]

\[
\mathrm{Recall@k} =
\frac{\text{Relevant documents found in top-k}}
{\text{Total labeled relevant documents}}
\]

When only one mandatory source passage is known, `hit@k` is simpler: did that passage appear in the top-k?

Example: 3 documents are labeled relevant, and top-5 retrieval finds 2 of them: `Precision@5 = 2/5 = 40%` and `Recall@5 = 2/3 ≈ 66.7%`. Both metrics require trustworthy labels; never infer recall without labels.

After retrieval, evaluate answer relevance, groundedness, and factual correctness. **Higher recall does not guarantee a right answer** if context becomes noisy or truncated by token limits.

### 7.3. For Tool Calling, Score Behavior

An order-lookup case should include at minimum:

~~~json
{
  "caseId": "ORDER-001",
  "question": "What is the status of my order DH-123?",
  "expectedTool": "getOrderStatus",
  "expectedArguments": {"orderId": "DH-123"},
  "toolFixture": {"status": "IN_TRANSIT"},
  "expectedAnswerFacts": ["Order is in transit"],
  "checks": [
    "authorization",
    "toolSelection",
    "toolArguments",
    "toolResultUsage"
  ]
}
~~~

Use test environments, fakes/stubs, or sandboxes when tools have side effects. Authorization and idempotency must be enforced in backend code, not entrusted to prompts or LLM judges.

### 7.4. Report Scores by Segment

A scoreboard should include executed cases, scorable cases, PASS/FAIL/UNKNOWN counts, and rates per metric. A polished overall pass rate can conceal that every "insufficient source" case failed.

**Stage 4 completion criterion:** a versioned dataset with at least one case per critical risk category, repeatable under the same evidence contract.

## 8. Stage 5 — Compare Baseline and Candidate Before Release

From here on, evaluate every meaningful change against a benchmark: prompt, model, retrieval config, embeddings, chunking, tool schemas, or pipeline stages.

### 8.1. Hold Conditions Constant When Testing One Variable

For example, when raising `top-k` from 3 to 5:

1. Run baseline `rag-v1` with `top-k=3` on the frozen dataset version.
2. Keep prompt, model, corpus, index, judge/rubric, and tool fixtures unchanged.
3. Run candidate `rag-v2` with `top-k=5`.
4. Compare shifts in retrieval hit@k, groundedness, factual correctness, and tool behavior.
5. Measure latency, tokens, and cost under comparable load.
6. Inspect individual PASS→FAIL flips, not just average scores.

When multiple components must change together, state the causal attribution limits explicitly. Changing both corpus and model means higher scores do not prove the model drove the gain.

### 8.2. Run Manifest

~~~yaml
runId: candidate-rag-v2-2026-05-18
datasetVersion: assistant-eval-v2
referencePolicyVersion: policy-v3
promptVersion: prompt-v4
modelVersion: model-candidate
embeddingVersion: embedding-v1
corpusVersion: policy-corpus-v3
indexVersion: vector-index-v3
pipelineVersion: rag-v2
retrievalTopK: 5
toolSchemaVersion: tools-v1
judgeVersion: judge-v1
rubricVersion: quality-rubric-v2
environment: staging
~~~

These parameters are illustrative. Records must reflect real system configuration; never invent `traceId`s or versions not actually running in the system.

### 8.3. Illustrative Comparison Report

Suppose a 100-case suite runs on the same dataset and rubric; the figures below are **hypothetical**:

| Metric | Baseline | Candidate |
| --- | ---: | ---: |
| Retrieval hit@5 | 88% | 94% |
| Answer relevance PASS | 92% | 95% |
| Groundedness PASS | 97% | 94% |
| Factual correctness PASS | 96% | 93% |
| Tool contract pass | 100% | 100% |
| p95 request latency | 2.1 s | 3.2 s |
| Average input tokens | 1,250 | 2,100 |
| Estimated model cost/request | 0.004 USD | 0.006 USD |

The candidate retrieves sources more often, yet factual correctness and groundedness dropped and latency rose. **You cannot conclude the candidate is better from hit@5 alone.** Inspect failing cases, documents, prompts, and traces; outdated documents or bloated context may be to blame.

### 8.4. Release Gates Need Separate Criteria

**Hypothetical threshold** example, not Spring AI defaults:

~~~yaml
releaseGates:
  software:
    toolAuthorization: must-pass
    toolContract: must-pass
  quality:
    factualCorrectnessPassRate: ">= 0.98"
    groundednessPassRate: ">= 0.95"
    criticalCases: must-pass
  operations:
    p95LatencyMs: "<= 2500"
    technicalErrorRate: "<= 0.01"
    estimatedModelCostUsdPerRequest: "<= 0.01"
~~~

Never compute a single weighted average that lets fast latency or high relevance compensate for a tool authorization flaw. Thresholds must reflect risk, dataset representativeness, and load conditions. Specify clearly how `UNKNOWN/NOT_EVALUATED` cases are handled at the gate.

**Stage 5 completion criterion:** the report justifies a keep/reject decision with configuration diffs and at least one evidence-backed investigation of a regression case.

## 9. Stage 6 — Enable Observability Before Broad Rollout

Offline evaluation tells you whether the app meets its rubric. To know *why a request was slow, failed, or burned tokens*, telemetry must span the pipeline.

Spring AI builds on Spring/Micrometer observability, supporting components like `ChatClient`, `ChatModel`, `Advisor`, `VectorStore`, and tool calls depending on version, configuration, and provider. Spring Boot Actuator exposes metrics endpoints when configured.

### 9.1. Define Operational Questions First

| Question | Signal |
| --- | --- |
| Did the request complete technically? | Request count, error/timeout rate |
| Which step caused latency? | Retrieval/model/tool trace spans, latency percentiles |
| Did the model loop or retry? | Model call counts, retries, tool rounds |
| Is the prompt abnormally long? | Input tokens, context size, output tokens |
| Where did cost increase? | Usage by provider/model, model call counts, applicable pricing |
| Were documents missing or outdated? | Evidence of retrieved IDs, versions, context |
| Was the answer wrong despite zero technical errors? | Dataset/quality verdicts, never metrics alone |

### 9.2. Illustrative Minimal Spring Boot Configuration

An application with appropriate Actuator, registry, and tracing dependencies can start with:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 0.1
~~~

`/actuator/prometheus` requires a Prometheus registry and an exposed endpoint; exporting traces to a collector/backend requires configuring the exporter, endpoint URL, and credentials. Exact metric names, tags, and observations vary across Spring AI, Spring Boot, and providers, so verify actual emitted telemetry before building dashboards.

**Do not log verbatim prompts, completions, or tool arguments by default**, as they can contain sensitive data. Rely on useful metadata, access-controlled evidence references, masking rules, and retention limits.

### 9.3. Traces for a RAG Request With Tool Calling

Example timing layout of a request:

~~~text
HTTP POST /ask                                  3200 ms
└── ChatClient                                  3050 ms
    ├── RAG Advisor
    │   └── VectorStore query                   400 ms
    ├── ChatModel #1                            1100 ms
    ├── getOrderStatus tool                      550 ms
    └── ChatModel #2                            1000 ms
~~~

This is an **illustrative** trace structure, not real run evidence. Spans follow parent/child nesting, so never arbitrarily sum nested durations. For streaming experiences, also measure **time to first token (TTFT)** alongside total response completion time.

### 9.4. Reading Latency Numbers Properly

**Average latency** easily hides slow tail requests. Use `p50` for the median and `p95/p99` for tail latency when distribution data is available.

If a timer metric exposes only `count` and `sum`, you can compute the mean:

\[
\mathrm{meanLatency} = \frac{\mathrm{sumLatency}}{\mathrm{count}}
\]

However, **you cannot compute p95** from count and sum alone; you need histograms, distributions, or percentile-capable systems. In Prometheus, `histogram_quantile` works only when corresponding `_bucket` series exist.

### 9.5. Calculating Tokens and Cost

Given hypothetical pricing per million tokens:

\[
\mathrm{modelCost} =
\frac{\mathrm{inputTokens}}{10^6}\,\mathrm{inputPricePerMillion}
+
\frac{\mathrm{outputTokens}}{10^6}\,\mathrm{outputPricePerMillion}.
\]

Example: a request using 2,000 input tokens at a hypothetical 2 USD/million and 500 output tokens at a hypothetical 8 USD/million:

\[
\mathrm{modelCost} = \frac{2000\times2+500\times8}{10^6}
=0.008\ \mathrm{USD}.
\]

Pricing here is **illustrative only**. A tool-calling request can invoke ChatModel twice, so sum usage across both calls. Total actual cost can also include embeddings, reranking, VectorStore, tools/backends, caching, retries, and evaluators. Provider-reported usage may be incomplete or vary across invocation modes; document calculation rules and data sources in reports.

**Stage 6 completion criterion:** you can open a trace or per-attempt duration report to identify the slowest step, determine model call count, and calculate cost from available data with clear caveats.

## 10. Stage 7 — Monitor the Whole Application in Operations

A high offline score on a fixed dataset does not automatically guarantee quality for every live production query. Users ask novel questions, documents get updated, backend tools alter schemas, or traffic surges. After rollout, monitor both **technical health** and **verified content quality**.

### 10.1. Two Complementary Dashboards

**Operational dashboard:**

- Request count, technical success/error rate, and timeouts.
- p50/p95/p99 latency; TTFT when streaming.
- VectorStore, ChatModel, and tool durations; retries and rate limits.
- Input/output tokens, model call counts, and estimated cost.
- Release, prompt, model, pipeline, and data versions when safe to attach.

**Quality dashboard:**

- Production samples selected for evaluation.
- Scored count and pending/unscorable count.
- Relevance, groundedness, and factual correctness on **samples with sufficient evidence**.
- Citation validity, expired source rate, and tool-behavior failures.
- Scores broken down by query segment, risk tier, and release.
- Expert-verified incidents and regression cases.

Link the two dashboards via `releaseVersion`, `request/attempt reference`, and `traceId`. A trace may be absent due to sampling; represent missing evidence honestly rather than fabricating trace entries.

### 10.2. Why Sample Online?

Most live requests lack immediate ground truth. Grading every request with an LLM judge or human expert is cost-prohibitive and creates privacy risks. Combine strategies:

- **Random sampling:** supports overall trend estimation when sampled cleanly with adequate labels.
- **Stratified sampling:** actively covers RAG, tool calling, missing-source queries, languages, or rare business segments.
- **Risk-based sampling:** prioritizes uncited answers, tool failures, heavy retries, or negative feedback to surface bugs quickly.
- **Incident sampling:** cases flagged by users or operations teams for expert verification.

**Risk-based samples accelerate bug discovery yet do not automatically represent overall traffic.** Never present the FAIL rate of a risk-targeted sample as the production-wide failure rate without proper statistical weighting.

### 10.3. Example of Three Different Denominators

Suppose in a single day:

~~~text
Total valid requests:                 10,000
Technically completed requests:        9,900
Requests selected for review:            300
Requests scored so far:                  240
Scored requests passing rubric:          216
~~~

We obtain:

\[
\mathrm{technicalCompletion} = 9900/10000 = 99\%.
\]

\[
\mathrm{reviewedQualityPassRate} = 216/240 = 90\%.
\]

\[
\mathrm{reviewCoverage} = 240/300 = 80\%.
\]

These ratios describe **three distinct sets**. Never claim "90% of all production requests are right" without validating sampling representativeness and accounting for unscored items. Nor should you strip timed-out requests from all reporting just to make quality scores look higher.

### 10.4. Detecting Traffic Drift vs. Quality Regression

Suppose per-segment pass rates stay constant:

- Standard queries: 95% pass.
- Missing-source queries: 60% pass.

When the share of missing-source queries rises from 10% to 40%, overall pass rate drops even though the model performs identically within each segment. That is a **query distribution shift**. Conversely, segment shares may stay flat while RAG pass rate drops, pointing to a **quality regression**.

Whenever a quality chart dips, check:

1. Did the dataset, rubric, judge, or sampling policy change?
2. What are the sample size and unscored rate?
3. Did per-segment scores fall, or did segment mix shift?
4. Which corpus, index, prompt, model, or tool recently changed?
5. Which failing cases have enough evidence to inspect?

Never infer a root cause from a single aggregate chart.

### 10.5. Canary Rollouts and Expansion Decisions

Before routing all traffic to a new version, use a **canary** rollout when product and infrastructure support it. Compare metrics and quality samples across versions on comparable request cohorts. Define rollback triggers for severe permission/tool errors, breached error/latency thresholds, and verified quality regressions.

A canary is a rollout mechanism; an **A/B experiment** is a structured comparison on live traffic requiring proper randomization and statistical rigor. Never assume every canary automatically qualifies as a trustworthy A/B test.

**Stage 7 completion criterion:** looking at the dashboards, you can clearly distinguish technical health, quality on labeled samples, review coverage, distribution shifts, and relevant versions.

## 11. Stage 8 — From Alert to Root Cause and Regression

This stage closes the improvement loop. A useful dashboard does more than flash red; it leads directly to an investigable, re-testable case.

### 11.1. Sample Incident Workflow

Suppose after releasing `rag-v2`, factual correctness drops in the "refund policy" segment. Workflow:

1. **Confirm the signal:** is the sample large enough, and did rubric/judge/sampling stay unchanged?
2. **Isolate scope:** which version, request category, and time window contain the errors?
3. **Pull representative cases:** view privacy-sanitized evidence from real incidents under access controls.
4. **Compare against authoritative source:** did the failure come from stale documents or model interpretation?
5. **Trace execution:** check for retrieval failures, tool 403/timeouts, model retries, or overly long context.
6. **Form a hypothesis:** e.g., "index still serves old policy" or "context truncated the new passage".
7. **Verify with a minimal change:** fix the suspect boundary, then re-run the case and regression set.
8. **Roll out with monitoring:** track quality alongside latency and cost after the fix.

### 11.2. A Sufficient Investigation Report

~~~yaml
incidentId: QUALITY-INC-001
affectedRelease: rag-v2
symptom: "Wrong refund window for Pro plan"
caseReference: "REFUND-001"
observedAnswer: "30 days"
currentPolicy: "policy-v3, 14 days"
attemptRef: "incident-attempt-001"
traceRef: "trace-refund-incident-001"
retrievedDocumentIds:
  - "policy-v2#pro-refund"
hypothesis: "Indexer or filter is returning expired documents"
verification:
  - "Inspect effective-date metadata in index"
  - "Re-run with policy v3 filter"
  - "Compare retrieval IDs and groundedness/factuality"
regressionCase: "REFUND-001"
status: "UNDER_INVESTIGATION"
~~~

All values are illustrative. Label a hypothesis explicitly as a **hypothesis** until verified by tests and matching evidence.

### 11.3. Updating Datasets After Incidents

Once a production failure is verified:

- Strip sensitive information and normalize the input.
- Attach the active authoritative source, expected facts/actions, and failure rationale.
- Assign a new `caseId` or update an existing case under versioning.
- Add to the regression set and re-run baseline/candidate comparisons.
- Check the fix's side effects on other segments, latency, and cost.

If expected answers change due to an updated policy, publish a **new dataset version**. If only the judge or rubric changed, separate **scoring shifts** from system shifts.

**Stage 8 completion criterion:** a real production failure has been converted into a labeled, documented case that runs automatically in the next release check.

## 12. Connecting Data Across the Entire Application

Starting from a single case, the data model scales relationally:

~~~mermaid
erDiagram
    DATASET ||--o{ CASE : "contains"
    EVALUATION_RUN ||--o{ ATTEMPT : "executes"
    CASE ||--o{ ATTEMPT : "evaluated in"
    ATTEMPT ||--o{ EVIDENCE : "emits"
    ATTEMPT ||--o{ VERDICT : "scored by"
    VERDICT }o--o{ EVIDENCE : "references"
    ATTEMPT }o--o| TRACE : "may link"
~~~

This is a suggested storage model, not a built-in Spring AI database schema.

### 12.1. Minimum Correlation Keys

| Key | Purpose | What Breaks If Missing |
| --- | --- | --- |
| `datasetVersion` | Identifies labels/sources/rubric of the suite | Comparing scores across mismatched datasets |
| `caseId` | Identifies business scenario | Cannot tell which case regressed |
| `runId` | Identifies a configuration trial batch | Cannot tell which candidate produced scores |
| `attemptId` | Identifies one concrete execution | Mixing up outputs or context across runs |
| `traceId` | Locates request spans (when available) | Hard to diagnose slow or failing steps |
| `promptVersion`, `modelVersion`, `pipelineVersion` | Tracks application changes | Cannot tell which component changed |
| `corpusVersion`, `indexVersion` | Tracks RAG knowledge sources | Cannot spot stale source data |
| `rubricVersion`, `judgeVersion` | Tracks scoring method changes | Mistaking judge changes for app regressions |
| `toolSchemaVersion` | Tracks tool contracts | Hard to catch argument or invocation drift |

One attempt can invoke ChatModel multiple times due to tool calling or retries. Aggregate usage and cost across **actual calls**, avoiding the assumption that one attempt equals one model call.

### 12.2. Minimizing Sensitive Data

Never dump full prompts, internal documents, user names, and raw tool arguments into dashboards. Store safe IDs/references pointing to an access-controlled evidence store. Apply data masking, encryption, retention limits, and sampling policies. Keep metric tags low-cardinality, such as `operation`, `releaseVersion`, and `provider`; avoid raw prompts and user IDs.

If privacy policies prevent storing content payloads, document clearly which metrics **cannot be verified**. A clean technical trace alone cannot verify factual correctness.

## 13. Practical Three-Tier Implementation Plan

You do not need a complex monitoring platform on Day 1. Expand scope across maturity tiers:

| Tier | What Is in Place | Signal You Are Ready for the Next Tier |
| --- | --- | --- |
| **Verification MVP** | 1–5 sourced cases, answers, and reasoned verdicts | Every PASS/FAIL case can be explained with evidence |
| **Versioned Regression** | Categorized dataset, run manifests, baseline/candidate, CI gates | Regressions are caught with clear release decisions |
| **Production Feedback Loop** | Metrics/traces, sampling/reviews, quality trends, incidents → new cases | Quality drops link back to execution for continuous tuning |

### 13.1. What to Automate Early

- Record `attemptId`, config versions, and an evidence record for every case.
- Verify retrieval hits, tool arguments, and JSON schemas with assertions.
- Run regressions on every change to prompts, models, corpus, or tool schemas.
- Track error rates, latency, and tokens by release without collecting unnecessary sensitive payloads.
- Report PASS/FAIL/UNKNOWN alongside the actual scored count.

### 13.2. What Still Requires Human Experts

- Verifying authoritative sources and policy effective dates.
- Reviewing tricky, ambiguous, or high-impact business cases.
- Auditing false positives/false negatives of LLM-as-a-judge.
- Setting appropriate release gate thresholds and approving exceptions.
- Governing data retention limits, access controls, and incident response.

Automation brings speed and consistency, yet cannot replace authoritative sources, clear rubrics, and human accountability.

## 14. Traps That Derail the Roadmap

**Generating lots of questions without labels.** You cannot verify correctness reliably. Always attach expected facts, sources, and rubrics.

**Running evaluators against golden sources instead of actual retrieved documents.** Destroys visibility into RAG retrieval failures.

**Measuring "quality" via HTTP success or latency.** Those measure technical health; wrong answers happen inside successful requests every day.

**Optimizing relevance alone.** Off-fact answers can still be highly relevant; pair with groundedness, factual correctness, and tool checks.

**Skipping deterministic tests for side-effecting functions.** Refund or transfer tools must enforce permissions and postconditions in backend code; an LLM judge is not a transaction guard.

**Failing to version datasets and judges.** When scores move, you will not know whether the app, data, or scorer changed.

**Comparing pass rates with undisclosed denominators.** 90/100, 90/95, and 90/90 mean very different things. Always report unscored counts.

**Reporting error-biased production samples as system-wide error rates.** Risk-targeted samples do not represent general traffic; apply proper sampling design and weighting.

**Logging every prompt and tool payload "just to have evidence".** Introduces privacy risks, bloat, and extra spend. Capture minimal data, use safe references, and enforce access controls.

**Changing everything at once and claiming a single cause.** Proving improvements requires controlled comparisons or explicit disclosure of confounding changes.

**Running offline evaluation once and stopping.** Documents, user queries, providers, tool backends, and pricing evolve even when code stays untouched.

## 15. Capstone Exercise — From One Case to a Dashboard

**Goal:** build a Spring AI assistant answering hypothetical policies via RAG and reading order statuses via `getOrderStatus`. Work through four iterations, preserving evidence at each stage.

### Iteration 1: One Evaluation Case

Create `REFUND-001`: "How long is the refund window for the Pro plan?". The authoritative policy specifies 14 days. Run the app, save the answer and actual retrieved documents. Score relevance, groundedness, factual correctness, and retrieval hit@k separately.

**Deliverable:** one case JSON, one attempt JSON, and one verdicts JSON linked by IDs.

### Iteration 2: Expand Into a Regression Suite

Add 15–20 cases covering missing-source queries, stale policies, multi-condition questions, tool success, and tool timeout/403. Save the dataset version and run manifest. Compare `top-k=3` vs. `top-k=5` and log any PASS→FAIL flips.

**Deliverable:** a baseline vs. candidate report showing per-segment counts and scoreboards alongside representative failures.

### Iteration 3: Add Telemetry

Enable Actuator/metrics and tracing in a test environment. Capture retrieval/model/tool durations, p95 over a sufficient sample, model usage, and cost estimates. Link real trace IDs to attempts whenever traces exist.

**Deliverable:** ability to open any failing case and pinpoint the slow or failing step with clear measurement caveats.

### Iteration 4: Simulated Production and Feedback Loop

Generate 200 hypothetical requests across "sourced" and "missing-source" segments, simulating a query distribution shift. Sample 40 requests (documenting the sampling policy), score part of them, and leave a few in `PENDING_REVIEW`. Report pass rate on scored samples, review coverage, error rate, and latency/cost. Convert one verified failure into a regression case.

**Deliverable:** a dashboard/report separating technical health from quality, plus one new case added to the offline suite.

### Acceptance Checklist

- [ ] Every case has an ID, expectations, authoritative source (or reason none exists), and rubric version.
- [ ] Every attempt records actual answer, retrieved context/tool events, and config versions.
- [ ] Verdicts distinguish PASS, FAIL, and UNKNOWN/NOT_EVALUATED.
- [ ] Expected data is never substituted for actual pipeline evidence.
- [ ] Reports cover RAG failure modes, tool calling, and regressions.
- [ ] Mandatory permission/tool gates are enforced by trusted software tests.
- [ ] Latency, token, error, and cost metrics state explicit measurement scopes.
- [ ] Production samples record sampling policy, scored counts, and pending labels.
- [ ] A quality failure can be traced back to its attempt and trace when available.
- [ ] At least one incident has been turned into a repeatable regression case.

### Self-Check Questions

1. Why is a case with only a question and sample answer—without a rubric or source—insufficient for a solid evaluation suite?
2. The model answers "14 days" accurately even though the retriever missed `policy-v3`. Which criteria can pass and which fail?
3. When `FactCheckingEvaluator` returns PASS against an outdated document, what additional check verifies alignment with current policy?
4. Why cannot `caseId`, `attemptId`, and `traceId` be used interchangeably?
5. Which failure categories should an expanded dataset include to avoid memorizing easy queries?
6. When raising `top-k` from 3 to 5, why must you measure groundedness, tokens, and latency together?
7. HTTP 200 and low p95, yet a tool skips authorization checks. Can you ship based on strong operational metrics alone?
8. An online dashboard shows 240 scored cases out of 300 sampled from 10,000 requests. Which denominator must be disclosed for the PASS rate?
9. When overall production scores dip while per-segment pass rates hold steady, what shift should you investigate?
10. When relevance scores drop right after switching judges, how do you separate an application bug from a scoring change?
11. If an LLM judge times out, may you record PASS simply because the chatbot returned an answer?
12. Once a production bug is verified, what details must be transferred into the regression set?

## 16. Conclusion

The roadmap for evaluating and observing a Spring AI application begins with **a single case carrying verifiable expectations**, then connects it to **execution evidence**, **rubric-based verdicts**, **versioned datasets**, **baseline/candidate comparisons**, **release gates**, **metrics/traces**, and **production quality monitoring**.

Every stage scales up while preserving the same foundational questions: *which case, running on which versions, what happened, which standard graded it, and what evidence backs the conclusion?* Sustaining this discipline lets teams improve prompts, models, RAG, and tool calling while keeping regressions, latency, and cost under control.

### Official References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Boot — Production-ready Features (Actuator)](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
