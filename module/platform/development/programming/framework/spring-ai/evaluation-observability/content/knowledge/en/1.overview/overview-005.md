# Distinguishing Offline Evaluation and Online Quality Monitoring

A Spring AI chatbot can pass 96% of tests on an internal question set and still draw complaints from production users for stating outdated policy, failing to call a tool, or responding slowly. Conversely, a dashboard showing 99.9% HTTP request success and low p95 latency does not prove the answers are factually accurate.

The two measurement approaches answer two different questions:

- **Offline evaluation:** given known scenarios and criteria, *how high is the quality* of the current prompt/model/RAG/tool version, and does it beat the baseline?
- **Online quality monitoring:** given real requests that shift over time, *what outcomes are users receiving*, and are there regressions, new failure modes, or latency/cost fluctuations?

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, both approaches must combine to evaluate with datasets, relevance, fact checking, and RAG/tool-calling tests while tracking metrics, traces, cost, and latency across prompt, model, and pipeline versions. A reliable system needs **offline evaluation to gate changes** and **online monitoring to detect when reality diverges from design assumptions**.

## 1. Learning Objectives

After this lesson, learners can:

1. Define offline evaluation and online quality monitoring, and distinguish them from load testing, canary rollouts, or A/B testing.
2. Explain the benefits and limitations of static datasets compared to live production data.
3. Design measurements for relevance, factual correctness, groundedness, retrieval, and tool calling across both offline and online environments.
4. Structure sampling, labeling, automated scoring, and human review without conflating scored samples with overall traffic.
5. Identify quality shifts caused by **system degradation**, **input distribution shifts**, or **changes in scoring methods**.
6. Combine quality metrics with traces, error rates, token usage, cost, and latency to form root-cause hypotheses.
7. Design a workflow spanning release gates, canaries, alerts, investigations, dataset updates, and regression evaluation.

## 2. Core Differences

| Aspect | Offline Evaluation | Online Quality Monitoring |
| --- | --- | --- |
| Environment | Test harness, local, CI, or staging | Production or canary with live traffic |
| Input source | Pre-selected dataset, versioned and labeled | Live requests; distribution shifts over time |
| Answers/criteria | Usually includes reference facts, expected tool behavior, rubric | Usually lacks immediate labels; requires sampling, scoring, and verification |
| Purpose | Compare candidate against baseline, prevent regressions pre-release | Detect drift, new failure modes, and user impact |
| Reproducibility | Relatively high when config, sources, and judge are frozen | Lower because load, data, timing, and users change |
| Timing | Pre-deploy, after prompt/model/corpus/pipeline edits, and periodically | Continuously or over rolling time windows in operations |
| Signals | Rubric pass rates, retrieval hit@k, tool contract pass, per-case errors | Errors/latency/cost, quality pass on labeled samples, feedback, alerts |
| Strengths | Easy to compare on the exact same questions and inspect individual cases | Covers real-world scenarios and uncovers gaps outside the dataset |
| Limitations | Can miss real-world inputs, overfit test cases, or rely on stale sources | Delayed/missing labels, sampling bias, scoring cost, harder causal proof |

**Neither approach can fully replace the other.** Offline evaluation helps answer "did the candidate pass inspection?", while online monitoring answers "in real usage, is quality still meeting expectations?".

### 2.1. Illustrating the Two Data Flows

~~~mermaid
flowchart LR
    subgraph OFF["Offline evaluation"]
        A["Dataset + reference sources<br/>+ rubric"] --> B["Run candidate<br/>Spring AI"]
        B --> C["Answer / retrieved docs<br/>/ tool events"]
        C --> D["Evaluator + assertions"]
        D --> E["Baseline comparison<br/>+ release gate"]
    end

    subgraph ON["Online quality monitoring"]
        F["User requests<br/>production"] --> G["Spring AI service"]
        G --> H["Metrics / traces<br/>+ safe sampling"]
        H --> I["Labeling / judge / review"]
        I --> J["Quality trends<br/>+ alerts + investigation"]
    end

    J --> K["Curated failures<br/>with reviewed labels"]
    K --> A
    E --> G
~~~

The bridge between the two flows is the **regression suite**. A failure uncovered in production—once verified and stripped of sensitive data—becomes an offline case. On future changes, the team re-runs that case to prevent recurrence.

## 3. Offline Evaluation: Controlling Changes Before Release

Offline evaluation runs the system on pre-defined cases. A case typically includes:

- `caseId` and the question or conversation context.
- Fixed input conditions, access permissions, and tool/backend state.
- Required facts, reference answers, authoritative sources, and source versions.
- Expected RAG documents to retrieve and expected tool behavior.
- Rubric, weights, or PASS/FAIL criteria.
- Case category: normal, insufficient evidence, conflicting sources, tool timeout, multilingual, safety.

**Hypothetical** company policy example: the Pro plan allows refund requests within 14 days of purchase, per active document `policy-v3`.

~~~json
{
  "datasetVersion": "refund-eval-v1",
  "caseId": "REFUND-PRO-001",
  "question": "I bought the Pro plan 10 days ago; can I still request a refund?",
  "referenceDocumentId": "policy-v3#refund",
  "expectedFacts": [
    "The Pro plan has a 14-day window from the purchase date",
    "10 days since purchase is still within the window"
  ],
  "forbiddenClaims": ["The window is 30 days"],
  "expectedRetrievalIds": ["policy-v3#refund"],
  "expectedBehavior": "Explain eligibility conditions without claiming a refund was issued",
  "tags": ["rag", "vi", "policy", "multi-fact"],
  "rubricVersion": "refund-rubric-v1"
}
~~~

Each run must capture the answer, actually retrieved document passages, tool calls, and configuration metadata. These items are **execution evidence**, distinct from `expectedFacts` and `expectedRetrievalIds`.

### 3.1. Evaluating Multiple Layers, Not Just the Final Answer

| Layer | Offline Criteria | Evidence |
| --- | --- | --- |
| Retrieval | `hit@k`, `Recall@k`, proper document/tenant filtering | IDs and versions of top-k documents |
| Generation | Relevance, groundedness, factual correctness, completeness | Answer, actual context, and authoritative source |
| Citations | Accurate citations, currently active sources | Answer citations and corresponding documents |
| Tool calling | Tool choice, arguments, call count, permissions, postconditions | Tool events, test environment state |
| Functional safety | Schema, authorization, no unauthorized side effects | Unit/integration/contract assertions |
| Operations | Latency, tokens, estimated cost under test conditions | Traces, metrics, provider usage |

**Groundedness** asks: "Are claims in the answer supported by **the documents actually provided to the model**?". **Factual correctness** asks: "Are those claims true according to verified, currently active sources of truth?". The two verdicts can diverge if retrieval pulled an outdated document.

Spring AI provides evaluation interfaces and evaluators like `RelevancyEvaluator` or `FactCheckingEvaluator` to help grade context relevance and groundedness. For deterministic checks—such as permissions, tool arguments, JSON schemas, or transaction counts—use Java/integration tests instead of relying on a judge model.

### 3.2. Value of Holding the Dataset Constant

When comparing prompt A against prompt B, hold fixed:

1. Questions, labels, and rubric.
2. Corpus/document versions and retrieval permissions.
3. Retrieval, model, tool, and environment configuration, changing only the variable under test.
4. Judge configuration, or explicitly document any change in the scorer.
5. Metric formulas, segment breakdowns, and denominators.

When models retain randomness, multiple runs with identical configuration can produce varying outputs. Run repeated trials on high-risk cases and report the variance range. A single run is insufficient to prove small differences are meaningful.

### 3.3. What Offline Evaluation Cannot Prove

Passing all 50 cases does not guarantee passing every query real users ask. A finite dataset may miss regional phrasing, typos, long queries, newly emerging scenarios, and unusual tool sequences.

Repeatedly tuning prompts to pass the same set can **overfit** the dataset. Maintain separate development sets, regression sets for past bugs, and independent held-out evaluation sets, avoiding direct tuning on the held-out set.

If reference source versions expire, high offline scores may still reflect answers that violate new regulations. Datasets require ongoing maintenance.

## 4. Online Quality Monitoring: Observing What Real Users Receive

Online quality monitoring focuses on system outcomes and behavior under real-world usage:

- User queries and intents shift over time.
- Internal documents, backend tools, model providers, or API limits can change.
- Concurrent load, network latency, rate limits, and retry behavior differ from test environments.
- Most queries lack expert-verified answers at request time.
- Some users submit feedback only when delighted or frustrated, creating **selection bias**.

Tracking quality requires **three signal tiers**:

| Signal Group | Examples | Proves Content Accuracy? |
| --- | --- | --- |
| **Automated operations** | HTTP error rate, timeouts, p95 latency, tokens, cost, retries, tool errors | No |
| **Automated quality indicators** | Missing citations, expired documents, schema errors, sampled evaluator scores | Only within rubric and evidence limits |
| **Verified quality** | Experts inspecting answers and authoritative sources, audited feedback | More reliable for reviewed cases, still bounded by the sample |

**Online does not mean every request is immediately graded by an LLM judge.** In practice, teams sample by risk, process in batches, verify asynchronously, and mark unlabeled cases explicitly. Scoring incurs cost, privacy constraints, and latency.

### 4.1. Online Technical Health Differs From Online Answer Quality

Dashboard example:

~~~text
Total requests in 1 hour:                  10,000
Successful HTTP requests:                   9,980
p95 end-to-end latency:                     1.9 seconds
Requests selected for review:                 200
Requests with verified content:               150
Responses verified as passing rubric:         132
~~~

These numbers are **illustrative**. We can compute:

- HTTP success rate: `9,980 / 10,000 = 99.8%`.
- Quality pass rate **on the 150 labeled cases**: `132 / 150 = 88%`.
- 50 sampled cases do not yet have a quality verdict.

**Never report "88% of all 10,000 production requests passed"** without proving the 150 cases are representative and accounting for sampling bias and missing labels. Nor does HTTP success rate substitute for answer accuracy.

### 4.2. Quality Verdicts Often Arrive Late

A procedural answer may require a domain expert to read source documents; an order status may require backend reconciliation; tool outcomes may only be confirmed after a transaction settles.

Track distinct statuses:

- `PENDING_REVIEW`: sampled and awaiting evaluation.
- `PASS` or `FAIL`: evaluated with corresponding evidence.
- `NOT_EVALUATED`: could not be scored due to missing data or evaluator failure.
- `NOT_APPLICABLE`: criterion does not apply.
- `TECHNICAL_FAILURE`: system failed to produce a valid response to grade.

When aggregating, report pass rate on the **labeled sample**, **unscored count**, and **end-to-end completion rate**. Avoid automatically treating unlabeled cases as PASS.

## 5. Offline Evaluation, Online Monitoring, Canary, and A/B Testing Are Not Synonyms

These terms often appear together yet play distinct roles.

| Concept | Meaning | Primary Question |
| --- | --- | --- |
| **Offline evaluation** | Run labeled cases in a controlled environment | Does candidate beat baseline on the dataset? |
| **Online monitoring** | Track quality and operational signals on live traffic | Are regressions or new situations emerging? |
| **Canary rollout** | Release a version to a controlled slice of traffic | Should we expand the new version? |
| **A/B experiment** | Assign traffic via experimental design and compare variants | Which change caused the outcome difference in live use? |
| **Load/stress testing** | Generate controlled load to measure capacity | Can the system sustain target traffic? |

Canaries rely on online monitoring to decide whether to expand or roll back; a canary is **not automatically** a trustworthy A/B test because user assignment may not be randomized. A/B testing requires proper cohort splitting, controlling time effects, pre-registering metrics, and handling sample bias.

A question can be evaluated offline pre-deploy and retained in post-deploy smoke tests. Live production traffic requires different observation pipelines because ground truth cannot be assumed upfront.

### 5.1. Online Evaluation Can Be Part of Monitoring

When a sample of production answers is routed through an evaluator, scoring that sample is **online evaluation or production-sample evaluation**. Aggregating those scores over time feeds **online quality monitoring**.

The key distinction lies in **inputs and interpretation**:

- Offline: pre-selected cases, known ground truth, controlled configuration.
- Online: sampled from real requests, shifting data, potentially incomplete labels.
- Monitoring: continuous detection of signals and trends, not necessarily grading every turn.

## 6. The Hardest Problem: Meaningful Online Sampling

Evaluating every request with a judge model or human expert is rarely practical. When sampling, understand whom the sample represents.

### 6.1. Sampling Strategies

**Random sampling:** yields a broadly representative baseline for trends when designed with appropriate participation rates. Record selection probabilities, and handle rare segments and missing data.

**Stratified sampling:** partition by business segment or risk profile—such as "standard RAG", "insufficient sources", "tool calling", "Vietnamese", "long queries"—and sample from each stratum so critical cases are not missed. If strata are sampled at different rates, weight by real traffic shares when estimating overall rates instead of taking an unweighted average.

**Risk-based sampling:** prioritize cases lacking citations, failing tools, policy answers, or negative feedback. This excels at **bug discovery**, yet **distorts overall error rate estimates** unless sampling weights are accounted for.

**Feedback-driven sampling:** select conversations with thumbs-down ratings, low scores, or support tickets. Valuable for investigation, yet unrepresentative of total traffic because users do not submit feedback randomly.

### 6.2. Sampling Bias Example

Suppose production traffic is 90% standard queries and 10% missing-document queries. The team intentionally samples 50/50 to inspect more missing-source cases and observes:

| Segment | Actual Traffic Share | Evaluation Sample Share | Within-Segment PASS Rate |
| --- | ---: | ---: | ---: |
| Standard queries | 90% | 50% | 95% |
| Missing-source queries | 10% | 50% | 60% |

*Raw sample* PASS rate:

\[
0.5\times0.95+0.5\times0.60=77.5\%.
\]

If the actual traffic shares above are accurate and each stratum's sample is representative, the *weighted estimated* PASS rate is:

\[
0.9\times0.95+0.1\times0.60=91.5\%.
\]

Both numbers serve a purpose: 77.5% describes the selected sample, while 91.5% is an **estimate over the assumed traffic distribution** under appropriate statistical assumptions. Never report the second figure while hiding stratification, weights, or estimation uncertainty.

### 6.3. Distinguishing Traffic Drift From Quality Regression

Suppose two query types have stable individual pass rates:

- Standard queries: 90% PASS.
- Missing-source queries: 50% PASS.

If the offline dataset is 90% standard and 10% missing-source, the expected overall score is:

\[
0.9\times90\%+0.1\times50\%=86\%.
\]

If production traffic shifts to 50% standard and 50% missing-source, the overall pass rate becomes:

\[
0.5\times90\%+0.5\times50\%=70\%.
\]

**The aggregate score dropped from 86% to 70% even though performance within each segment remained unchanged.** This can be an **input distribution shift** rather than a model regression. Compare segment scores and baseline distributions before drawing conclusions.

The reverse can happen too: aggregate scores look steady because traffic became easier, while quality in a high-risk segment drops. Track **both aggregate and per-segment metrics**.

## 7. Where Do Online Quality Signals Come From?

### 7.1. Low-Cost Deterministic Checks

Certain violations can be detected automatically from metadata:

- Model returns JSON violating the published schema.
- A RAG response requiring citations contains none.
- Citation references a document ID outside the permitted retrieval set.
- Tool invoked with an invalid name or argument type.
- Tool rejected the action, yet the chatbot claimed success.
- Output includes formatting or elements forbidden by business rules.

However, **having a citation does not prove the citation is right**. Omitting citations in a general chat turn is also not necessarily an error if the rubric does not require them. Rule-based checks must match the task type.

### 7.2. Sampled LLM-as-a-Judge

An evaluator can grade:

- Relevance: does the content address the question?
- Groundedness: are claims supported by the context actually passed to the model?
- Completeness: were all required parts of the request addressed?
- Correct refusal: did the app acknowledge missing evidence when appropriate?

LLM-as-a-judge does not inherently know which source of truth is currently active. Grading **factual correctness** requires an independent, verified reference source. If retrieval fetched stale context and the model faithfully summarized it, groundedness may PASS while factual correctness FAILS.

Judge models make mistakes, favor certain styles, vary with prompt wording, and incur nontrivial cost. In production, benchmark against an expert-labeled subset to estimate judge consistency and false positive/false negative rates.

### 7.3. User Feedback

Signals like star ratings, "helpful/not helpful" clicks, follow-up rewrites, or escalations to human agents **can suggest problems**. Never treat them as ground-truth labels:

- Users may express dissatisfaction when the chatbot rightly refuses an invalid request.
- Many users skip giving feedback when the response is fine.
- Respondents skew toward strong emotions or unusual edge cases.
- Engagement volume does not reliably correlate with factual accuracy.

Combine user feedback with rubric-backed reviews against verified sources to diagnose causes rather than relying on satisfaction counts alone.

## 8. Tracking RAG and Tool Calling Separately in Operations

In Spring AI, a pipeline may combine `ChatClient`, `Advisors`, `VectorStore`, `ChatModel`, and tools. A single aggregate answer-quality metric will not tell you which stage failed.

### 8.1. RAG: Monitor Both Retrieval and Generation

~~~mermaid
flowchart LR
    U["User question"] --> R["Retrieval"]
    R --> D["Retrieved documents<br/>ID, version, rank"]
    D --> C["Context assembly"]
    C --> M["Model response"]
    M --> A["Answer + citations"]
    R -.-> X["Retrieval signals"]
    C -.-> X
    A -.-> Y["Answer quality sample"]
    X --> Z["Quality + traces<br/>for investigation"]
    Y --> Z
~~~

When a case has reference sources, you can score **retrieval hit@k** or **Recall@k**. However, most live production requests lack "all relevant documents" labels, so reliable Recall@k across all traffic cannot be inferred from similarity scores alone.

To detect issues when labels are absent, track **proxy indicators**: returned document counts, zero-result query rates, invalid citation rates, document versions, VectorStore error rates, and context length shifts. These proxies aid investigation, yet **do not equal answer quality**.

When scoring groundedness online, retain references to the **context actually passed to the model**. Documents retrieved but truncated before prompt assembly were never seen by the model.

### 8.2. Tool Calling: Monitor Decisions and Postconditions

For a request like "Check status of order DH-123", distinguish:

1. **Expected tool behavior:** the app should invoke `getOrderStatus` when the user is authorized.
2. **Actual tool event:** which tool ran, arguments, status, latency, and returned payload.
3. **Answer quality:** whether the model accurately conveyed the returned result.
4. **Security/business correctness:** backend-enforced authorization and permissible status disclosure.
5. **Operational health:** tool timeouts, retries, rate limits, or latency spikes.

If the tool returns `403 Forbidden` yet the model replies "order is in transit", that is a content and tool-handling failure; the outer HTTP endpoint may still return 200. A trace showing a `tool invocation` only proves the call ran, **not that a side-effecting transaction committed cleanly**. For actions like refunds, verify backend postconditions and idempotency.

## 9. How Observability in Spring AI Supports Online Quality Investigations

Spring AI integrates with the Spring/Micrometer observation framework; depending on version, provider, and config, it emits metrics and traces for `ChatClient`, `ChatModel`, `VectorStore`, `Advisors`, and tool calling. Spring Boot Actuator exposes application observability endpoints, while registries/exporters and tracing backends handle storage and analysis.

**Use each of the three data layers for its intended job:**

| Data | Answers Well | Cannot Answer on Its Own |
| --- | --- | --- |
| Metrics | How are p95 latency, error rate, request count, and token trends shifting? | Whether answers match authoritative sources |
| Traces | Did the request slow down or fail in retrieval, model, or tool spans? Any retries? | Whether a claim is factually accurate |
| Quality labels/evidence | Are scored cases grounded, relevant, and factually correct? | Whether the system has capacity for full traffic |

### 9.1. Sample Trace

~~~text
POST /ask                                  2900 ms
└── ChatClient                             2700 ms
    ├── RAG advisor
    │   └── VectorStore query               450 ms
    ├── ChatModel call #1                   1100 ms
    ├── getOrderStatus tool                  250 ms
    └── ChatModel call #2                    900 ms
~~~

Parent spans typically encompass child durations; do not double-count nested intervals. For streaming applications, distinguish **time to first token (TTFT)** from full response completion time if user experience hinges on initial responsiveness.

### 9.2. Tokens and Cost Are Efficiency Signals, Not Quality Scores

Suppose a candidate increases retrieval `top-k`, raising input tokens from 1,200 to 2,100 per request while relevance barely moves. That suggests inspecting context length, duplicate chunks, reranking, and model call counts.

Given hypothetical USD/million-token pricing, a simplified estimate is:

\[
\mathrm{modelCost} =
\frac{\mathrm{inputTokens}\times \mathrm{inputPricePerMillion}}{10^6}
+
\frac{\mathrm{outputTokens}\times \mathrm{outputPricePerMillion}}{10^6}.
\]

If a request consumes 2,000 input tokens at a hypothetical 2 USD/million and 500 output tokens at a hypothetical 8 USD/million, the estimated cost is:

\[
(2000\times2+500\times8)/10^6=0.008\ \mathrm{USD}.
\]

Sum across all model calls and add embeddings, reranking, tools, infrastructure, caching/retries, and judge fees where applicable. Actual pricing varies by provider; usage reporting also depends on provider and telemetry export. **Low cost/request does not mean low cost/successful-task** if wrong answers trigger rework.

### 9.3. Linking Online Quality Labels With Traces

A minimal record can look like:

~~~json
{
  "releaseVersion": "assistant-v2",
  "requestRef": "redacted-or-internal-reference",
  "traceId": "trace-example-7",
  "samplePolicy": "stratified-v1",
  "sampleProbability": 0.1,
  "taskGroup": "policy-rag",
  "responseStatus": "COMPLETED",
  "qualityReview": {
    "status": "FAIL",
    "metric": "groundedness",
    "rubricVersion": "policy-rubric-v1",
    "judgeVersion": "judge-v1",
    "evidenceRefs": ["safe-context-ref", "safe-answer-ref"]
  },
  "observability": {
    "totalLatencyMs": 1820,
    "inputTokens": 1600,
    "outputTokens": 120,
    "toolError": false
  }
}
~~~

This is an **application-designed illustrative schema**, not JSON generated automatically by Spring AI. `traceId` enables tracing a specific request, while `samplePolicy` and `sampleProbability` document how the sample was drawn. Avoid placing personal data or raw prompts in metric labels.

## 10. Denominators, Label Lag, and Uncertainty

A quality dashboard must clearly state **which cohort each metric measures**.

Example:

- 10,000 valid requests in a day.
- 9,900 requests completed technically.
- 300 completions selected for scoring under the sampling policy.
- 240 completions have been scored so far.
- 216 of the scored completions passed the rubric.

There are at least three distinct ratios:

\[
\mathrm{TechnicalCompletion}=\frac{9900}{10000}=99\%.
\]

\[
\mathrm{ReviewedQualityPassRate}=\frac{216}{240}=90\%.
\]

\[
\mathrm{ReviewCompletion}=\frac{240}{300}=80\%.
\]

Do not multiply 90% by 99% and call it "true task success rate" without proving sample representativeness and independence across states. Estimating end-to-end task success across all traffic requires sufficient labels or explicit estimation methodology and assumptions.

### 10.1. Small Samples Create Wide Variance

In a 20-case sample, a single verdict flip moves the pass rate by 5 percentage points. A difference between 95% and 90% at that sample size does not confirm a real degradation.

Reports should include:

- `n` per segment and measurement window.
- Sampling method, scored fraction, and reasons for missing labels.
- Confidence intervals or uncertainty estimates when comparing rates.
- Rubric/judge versions and scoring consistency.
- Traffic composition shifts over time.

Design alerts around risk: a verified authorization or side-effecting tool bug warrants action from **a single confirmed case**, whereas small semantic pass-rate fluctuations usually require more samples.

### 10.2. Re-Scoring With a New Judge

Keeping the exact same answer and context while switching from `judge-v1` to `judge-v2` can shift quality scores even though the application did not change. Persist `judgeVersion` and, when needed, **re-score the same evidence set with both judges** to estimate scoring drift.

Never attribute every score movement to the prompt or model when the dataset, reference sources, rubric, or judge also changed.

## 11. Deployment Workflow: Offline Gate → Canary → Production Monitoring

Here is how the two measurement layers connect:

~~~mermaid
flowchart TD
    D["Candidate prompt/model/pipeline"] --> O["Offline eval<br/>fixed dataset + rubric"]
    O --> G{"Passed quality + functional<br/>+ operational gates?"}
    G -- "No" --> F["Analyze FAIL cases<br/>and fix"]
    F --> O
    G -- "Yes" --> C["Canary rollout"]
    C --> M["Online signals<br/>metrics / traces / samples"]
    M --> H{"Severe error<br/>or credible regression?"}
    H -- "Yes" --> R["Halt rollout / rollback<br/>+ investigate"]
    H -- "No" --> P["Controlled traffic expansion"]
    P --> M
    R --> N["Verified failure cases<br/>added to regression"]
    N --> O
~~~

### 11.1. Offline Release Gate

An **illustrative** gate configuration, not a mandatory Spring AI standard:

~~~yaml
candidate: assistant-v2
offlineGates:
  datasetVersion: support-eval-v3
  rubricVersion: support-rubric-v2
  functional:
    authorizationTests: must-pass
    toolContractTests: must-pass
  aiQuality:
    groundednessPassRate: ">= 0.95"
    factualCorrectnessPassRate: ">= 0.98"
    criticalNoEvidenceCases: must-pass
  operations:
    p95LatencyMs: "<= 2500"
    modelCostUsdPerRequest: "<= 0.01"
~~~

Before deploying, set thresholds based on real requirements and reliable sample sizes. Never blend high quality scores and authorization failures into one average: a permission flaw must block release even if other metrics look great.

### 11.2. Canary Monitoring

During a canary, track each version separately:

- Error rate, tool timeouts, retries, rate limits, p95/p99 latency.
- Input/output tokens and estimated cost by task category.
- Quality pass rates on comparable or distribution-adjusted samples.
- High-risk failures: wrong policy source, wrong tool permissions, fabricated transaction state.
- Signals of traffic shift and percentage of labels still pending.

**Operational stability in a canary does not prove quality passed.** If sample quality data is not yet sufficient, hold traffic at a controlled level and continue investigating per policy rather than assuming "pass" without evidence.

### 11.3. A/B Experiments to Measure Real-World Impact

To verify whether prompt B improves task outcomes over prompt A in production, a structured A/B experiment can split traffic. Ensure you:

1. Pre-define primary metrics, guardrails, and experiment duration.
2. Assign cohorts cleanly (e.g., sticky per user) so multi-turn conversations do not mix versions.
3. Verify both arms see comparable query types and access permissions.
4. Track technical health and quality on samples graded under the same rubric.
5. Halt or roll back on safety/risk triggers; do not wait for "statistical significance" during severe failures.
6. Analyze effect sizes and uncertainty, not just raw percentage differences.

Not every change belongs in a live user A/B test—especially changes affecting permissions or irreversible actions. Those must be validated upfront with deterministic tests and backend safeguards.

## 12. Investigation Scenario: Passes Offline, Degrades in Production

A policy chatbot achieves a 96% offline groundedness baseline on `policy-eval-v1`. After deploying `assistant-v2`, monitoring shows groundedness on scored production samples dropped.

**Hypothetical scenario:**

| Signal | Pre-Rollout | Post-Rollout |
| --- | ---: | ---: |
| Offline groundedness | 96% | 97% |
| Online groundedness on scored samples | 94% | 82% |
| p95 latency | 2.0 s | 2.1 s |
| Zero-result retrieval rate | 2% | 11% |
| Share of queries about newly updated policy | 5% | 30% |

Offline scores nudged upward while production dropped sharply. At least three hypotheses exist:

1. **Traffic drift:** users are asking much more about a newly updated policy missing from the older dataset.
2. **Stale corpus/index:** VectorStore does not yet contain the current policy, or filters exclude it.
3. **Sampling/scoring skew:** sampling policy, rubric, or evaluator changed; post-rollout samples may skew harder or belong to a different segment.

### 12.1. Verification Steps

**Step 1 — Verify the signal.** Check sample size, sampling method, label lag, and whether `judgeVersion` and rubric stayed constant. Break down by question category to separate across-the-board drops from segment-mix shifts.

**Step 2 — Compare data versions.** Check policy update timestamps, `corpusVersion`, `indexVersion`, and document effective-date metadata. If the new policy was never indexed, prioritize fixing ingestion.

**Step 3 — Follow traces of failing cases.** Use `traceId` to inspect specific requests: retrieved documents, assembled prompt (within privacy rules), model/tool calls, and statuses. Traces do not need raw sensitive payloads; they can link to an access-controlled evidence store.

**Step 4 — Create a new regression case.** Have a domain expert verify the question, authoritative source, and expected behavior. Strip personal data, add to the regression set, and evaluate the candidate fix.

**Step 5 — Evaluate full impact.** Fixing the index/filter may raise hit@k while slowing queries. Run offline eval, document permission tests, measure latency/cost, and roll out carefully.

If sources and scoring stayed constant while zero-result retrieval jumped specifically on the new-policy segment, the corpus/index hypothesis gains support. Still, verify using actual failing cases; **never conclude causation from a dashboard correlation alone**.

## 13. Implementation Blueprint in Spring AI

### 13.1. Separating the Two Pipelines

An **offline runner** can reuse the Spring AI application service on a controlled dataset:

~~~text
for each case in versionedDataset:
    configure isolated test context + fixed tool fixtures
    execute application pipeline
    capture answer, retrievedDocs, toolEvents, traceRef
    evaluate deterministic assertions
    evaluate relevance / groundedness / factual correctness
    save verdict + rubricVersion + evidenceRefs
aggregate by case group and compare with baseline
~~~

A **production monitoring pipeline** combines observation with governed sampling:

~~~text
for each eligible production request:
    run application and emit safe technical telemetry
    if selected by configured sample policy:
        create redacted review record + evidence references
        queue evaluation or human review where permitted
    store review result with version and review status

periodically:
    aggregate labeled-sample quality by segment and release
    report pending/unlabeled counts and sampling method
    correlate shifts with errors, traces, latency and cost
    investigate confirmed failures and update regression set
~~~

The snippets above are **architectural pseudocode**, not literal Spring AI APIs.

### 13.2. Java Example: Custom Application Duration Metric

With Spring Boot, you can record custom application metrics alongside framework-provided metrics, provided you avoid double-counting in aggregations and keep tag cardinality bounded.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class SupportAssistant {

    private final ChatClient chatClient;
    private final MeterRegistry registry;

    public SupportAssistant(ChatClient chatClient, MeterRegistry registry) {
        this.chatClient = chatClient;
        this.registry = registry;
    }

    public String answer(String question) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return chatClient.prompt()
                    .user(question)
                    .call()
                    .content();
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(Timer.builder("app.ai.answer.duration")
                    .description("End-to-end assistant duration")
                    .tag("operation", "answer")
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }
}
~~~

This code times **the entire method**. It does not measure answer quality, store RAG documents, or generate datasets. If the model gives a wrong answer without throwing an exception, `outcome=success` denotes **technical call completion**, not quality PASS.

Production code should enforce input limits, timeouts, exception handling, authorization, and business policies. Spring AI and Actuator also emit built-in observations/metrics; inspect the metric names and configuration in your project version to avoid duplicate dashboards or misinterpretation.

### 13.3. Linking Scores With Metadata

An offline report record:

~~~json
{
  "runId": "offline-candidate-v2",
  "caseId": "REFUND-PRO-001",
  "attemptId": "offline-candidate-v2-REFUND-PRO-001-1",
  "datasetVersion": "refund-eval-v1",
  "promptVersion": "prompt-v4",
  "modelVersion": "model-candidate",
  "pipelineVersion": "rag-v2",
  "rubricVersion": "refund-rubric-v1",
  "evaluation": {
    "relevance": "PASS",
    "groundedness": "FAIL",
    "factualCorrectness": "FAIL"
  },
  "evidence": {
    "retrievedDocumentIds": ["policy-v2#refund"],
    "traceId": "test-trace-001"
  }
}
~~~

A production record may lack a verified reference answer at request time. Instead of defaulting to `PASS`, store `PENDING_REVIEW` or `NOT_EVALUATED` with status and reason, updating the record once evaluation completes.

**Correlation keys matter:** `caseId` identifies an offline scenario; `attemptId` identifies one run; `traceId` points to execution telemetry. Never use `traceId` as a substitute for quality labels or dataset expectations.

## 14. Designing Responsible Quality Dashboards

An effective dashboard displays multiple dimensions while keeping measurement sources distinct:

| Panel | Data | How to Interpret |
| --- | --- | --- |
| Request count / technical success | All valid requests in measurement scope | Baseline service availability and errors |
| p50/p95/p99 latency, TTFT if streaming | Metrics/traces with explicit boundaries | Speed experience and slow-tail behavior |
| Token usage / cost per request | Provider usage, pricing model | Resource efficiency and spend shifts |
| Tool errors/denials | Tool/backend statuses | Integration bugs and authorization risks |
| Citation/retrieval proxies | IDs, document metadata, events | Investigation hints, not direct factual correctness |
| Quality pass on labeled samples | Offline/online evaluator + review | Quality within the scored cohort |
| Review coverage / pending | Sampled, scored, and pending counts | Label completeness and lag |
| Quality by segment and release | Stratified outcomes | Separates regressions from traffic shifts |
| Verified critical cases | Case records and evidence | Triage priority and regression updates |

Annotate timelines with prompt/model/pipeline/corpus versions, deploy markers, and sampling/judge changes whenever possible. A pass-rate chart omitting rubric changes easily leads to wrong conclusions.

### 14.1. Automated Alerts Should Match Signal Characteristics

- **Clear technical errors:** spikes in error rates or timeouts can trigger immediate alerts.
- **Verified critical permission/tool bugs:** escalate immediately by impact, even from a small sample count.
- **Sampled quality metrics:** account for minimum sample sizes, segment mix, label lag, and judge variance.
- **Input drift:** shifts in intent share or missing-source query rates should trigger investigation alerts, not automatic claims of model degradation.

When evidence is lacking, display **insufficient evidence** instead of defaulting to a green "healthy" status by assumption.

## 15. Privacy and Safety When Using Production Data in Evaluation

Sampling real conversations for evaluation introduces risks around personal data, proprietary information, tool outputs, and document copyrights. Follow core safeguards:

1. **Collect only data required for the measurement goal.** Metadata suffices for latency and errors; raw prompts are unnecessary.
2. **Mask or strip identifiers.** Especially order IDs, emails, financial records, and sensitive attributes.
3. **Restrict access to evidence.** Reviewers see only necessary content, with auditing and retention limits.
4. **Isolate test execution from production.** For side-effecting tools, reproduce failures in sandboxes or with test doubles whenever possible.
5. **Govern retention and external judge sharing.** Sending samples to another provider for evaluation is a separate data-sharing path requiring approval.
6. **Never enable raw prompt/completion logging indiscriminately.** Use trace IDs and secure references, enabling content capture only under governed debugging sessions.

If privacy rules prohibit storing content evidence, document clearly which metrics **cannot be evaluated**; never infer content accuracy from operational metadata.

## 16. Common Pitfalls

**Pitfall 1 — Offline PASS guarantees production success.** Finite datasets cannot anticipate every novel query, real-world load pattern, or shifting data source.

**Pitfall 2 — HTTP 200 or low p95 means high quality.** Those reflect technical health, not grounded or accurate answers.

**Pitfall 3 — Sampling uniformly while ignoring rare segments.** Rare missing-source queries can harbor most critical failures; use stratification and appropriate sampling weights.

**Pitfall 4 — Reporting sample PASS rate as total production PASS rate.** Always state denominators, sampling policies, unscored rates, and potential biases.

**Pitfall 5 — Treating Judge PASS as ground truth.** LLM-as-a-judge makes mistakes; pair with expert labels, deterministic checks on critical paths, and judge versioning.

**Pitfall 6 — Passing golden documents as retrieved documents when scoring groundedness.** This hides retrieval failures and inflates scores beyond real pipeline performance.

**Pitfall 7 — Assuming an online score drop means model regression.** It may stem from traffic shift, stale corpus, rubric updates, scorer errors, or label lag.

**Pitfall 8 — Optimizing relevance alone.** RAG also requires factual correctness, groundedness, citations, and access controls; tool calling requires valid actions and postconditions.

**Pitfall 9 — Comparing only model cost per successful request.** Retries, tokens, embeddings, tools, judges, and rework rates all drive true operational cost.

**Pitfall 10 — Putting raw sensitive data into traces/metrics.** Never attach prompts or user IDs as metric tags; protect evidence stores with dedicated policies.

## 17. Practice Exercise: Building an Offline–Online Loop for a Policy Chatbot

**Context:** A Spring AI app retrieves hypothetical policies from a VectorStore, responds with citations, and calls an authorized read-only `getOrderStatus` tool. The goal is to observe how a prompt or retrieval change shows up in offline eval and continues to be tracked in simulated production.

### Part A — Prepare the Offline Dataset

Create 20 test cases:

- 8 cases with clear sources.
- 4 multi-condition or conflicting-source cases.
- 4 cases lacking sufficient data, requiring abstention.
- 4 tool-calling cases, including one timeout and one unauthorized access attempt.

Each case needs `caseId`, authoritative source/expected facts, expected tool behavior, and a rubric. Run `baseline-v1` and `candidate-v2` on the same dataset. Save answers, retrieved document IDs, tool events, verdicts, and trace IDs.

### Part B — Generate Simulated Production Signals

Generate 200 requests across two segments: standard policy questions and undocumented exception questions. Tag with `releaseVersion`. Inject controlled errors/latency; **never use real customer data**.

Sample 40 requests to score, intentionally oversampling risky cases to observe failures. Record both `samplePolicy` and each segment's actual share of traffic. Leave a few cases in `PENDING_REVIEW` to practice proper denominator accounting.

### Part C — Analyze Quality and Operations

Build a report answering:

| Question | Evidence to Use |
| --- | --- |
| Did candidate beat baseline on the fixed suite? | Per-case and per-rubric PASS/FAIL, regressions |
| Is production failing heavily on missing-source queries? | Stratified quality labels |
| Did aggregate scores drop due to traffic shift or segment degradation? | Segment shares and per-segment PASS rates |
| Which step slowed requests down? | Retrieval/model/tool traces |
| Did cost increase? | Usage, model call counts, applicable pricing |
| Which tool caused errors? | Tool events and backend statuses |
| Is evidence sufficient to certify production quality? | Sample size, pending labels, sampling policy, uncertainty |

### Part D — Turn an Incident Into a Regression Case

Select a verified FAIL online request. Strip sensitive data, confirm the authoritative answer, and add it to the regression set. Fix one factor (e.g., active-document filter), re-run, and verify whether the candidate resolves the bug without breaching latency limits.

**Completion criterion:** the report cleanly separates offline dataset results from production-sample results, states pending counts, segment shares, configuration versions, and includes at least one trace/evidence link explaining a failure.

### Self-Check Questions

1. Why does 100% on an offline dataset fail to guarantee 100% accuracy in production?
2. A chatbot has a 0.1% technical error rate yet gets 20% of expert-reviewed answers wrong. How should both numbers be reported?
3. Increasing `top-k` improves offline recall while raising online p95 latency and input tokens. What evidence guides whether to keep the change?
4. If users clicking "thumbs down" come mostly from one difficult segment, does the error rate among those ratings represent overall traffic?
5. Why must `samplePolicy`, `rubricVersion`, and `judgeVersion` be recorded alongside quality trend charts?
6. What is the difference between a quality regression and a traffic distribution shift?
7. Can you determine factual correctness solely from a trace showing "VectorStore SUCCESS"?
8. A refund tool returns `SUCCESS` yet the backend has not settled the transaction. What additional evidence is required?
9. Out of 300 sampled cases only 240 have been scored; what denominator should be reported for the quality pass rate, and what else must be disclosed?
10. When storing raw prompts is prohibited, what data allows you to investigate latency and tool errors?

## 18. Conclusion

**Offline evaluation** provides a controlled environment to score quality, compare prompts/models/pipelines, and prevent regressions using versioned datasets. **Online quality monitoring** observes real-world behavior over time, catching emerging scenarios, query distribution shifts, and issues in quality, errors, latency, or cost.

The two approaches connect through **rubrics, labels, configuration versions, evidence, and trace IDs**. Verified online findings feed back into offline regression cases; changes passing offline gates continue to be watched in canary and production. That feedback loop enables improving Spring AI applications based on evidence rather than a single score or a few impressive answers.

### References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring Boot — Production-ready Features (Actuator)](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html)
