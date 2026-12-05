# The Role of Evaluation and Observability in the Spring AI Application Lifecycle

A Spring AI application does not end when the first `ChatClient` call returns a fluent response. After the demo, the development team continues to refine prompts, add data to RAG, swap embedding models, expand tools, optimize latency, deploy new versions, and address edge cases where real users encounter errors. Every change may improve quality for one group of questions while degrading it for another.

Suppose an internal chatbot answers questions about refund policies. In the prototype, the chatbot finds the right document and answers "14 days". After the operations team increases the number of retrieved document passages from 3 to 8, the source hit rate may rise, yet the prompt also becomes longer, incurring higher cost and latency; outdated or irrelevant passages may even mislead the model. Testing only a single sample question makes these effects hard to detect.

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, these two groups of techniques form a continuous feedback loop:

- **Evaluation:** uses datasets, relevance criteria, fact checking, and RAG/tool-calling tests to determine **how well a version meets requirements**.
- **Observability:** uses metrics, traces, logs, and token, cost, and latency data to reveal **how the system behaves and why outcomes changed**.

Evaluation and observability are not tasks performed only after deployment. They must be designed from requirements gathering, integrated into development, used as release gates, monitored continuously in production, and turned into evidence for the next iteration.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe the role of Evaluation and Observability at each stage of the Spring AI application lifecycle.
2. Explain why evaluation data, rubrics, version metadata, and telemetry collection conventions need to be designed early.
3. Distinguish offline evaluation, integration testing, pre-release testing, and production evaluation/sampling.
4. Establish quality gates for changes to prompts, models, RAG pipelines, and tool calling.
5. Correlate an evaluation failure with traces, logs, and metrics to identify root causes.
6. Propose safe release practices, regression monitoring, incident investigation, and dataset expansion to prevent recurring bugs.

## 2. The AI Application Lifecycle Is a Feedback-Driven Decision Loop

For traditional applications, a new version is typically verified through unit tests, integration tests, load testing, and error monitoring. LLM-powered applications require an additional layer of *behavioral and semantic* verification, because a technically successful call does not guarantee the model understood the data or performed the task correctly.

A practical lifecycle can be illustrated as follows:

~~~mermaid
flowchart TD
    A["1. Requirements & risk<br/>choose quality criteria"] --> B["2. Data & design<br/>dataset, sources, baseline"]
    B --> C["3. Development<br/>prompt / model / RAG / tool"]
    C --> D["4. Evaluation & testing<br/>offline eval + integration"]
    D --> E{"Ready for<br/>release?"}
    E -- "Not yet" --> C
    E -- "Passed" --> F["5. Controlled rollout<br/>staging / canary"]
    F --> G["6. Production operations<br/>metrics / traces / feedback"]
    G --> H{"Regressions<br/>or new needs?"}
    H -- "Yes" --> I["7. Investigation & learning<br/>root cause + new test cases"]
    I --> B
    H -- "No" --> G
~~~

**Evaluation** plays a central role in "does quality meet the bar?" decisions. **Observability** plays a central role in "what happened during the actual run?" questions. Even so, both appear across multiple points in the diagram: a trace from an offline evaluation case can help fix a prompt; production failure data can become a regression evaluation case.

### 2.1. Stage-by-Stage Responsibility Map

| Stage | Role of Evaluation | Role of Observability | Decision Supported |
| --- | --- | --- | --- |
| Requirements definition | Define what constitutes a passing answer and unacceptable failures | Define SLIs/SLOs and observation scope | What criteria must the system meet? |
| Data preparation | Build datasets, labels, reference sources, negative scenarios | Record document, pipeline, and data versions | Is there a solid basis for comparison? |
| Development | Compare prompts/models/retrieval/tools against rubrics | Experimental tracing, token and latency measurement | Which changes are helping? |
| Integration testing | Run end-to-end RAG/tool and regression suites | Identify failing spans, timeouts, retries, cost | Is the build solid enough? |
| Pre-release | Run frozen evaluation suites; regression analysis | Load testing, percentile latency, telemetry config checks | Does it pass release gates? |
| Gradual rollout | Evaluate canary samples, compare by segment | Monitor errors, p95, throughput, tokens, cost | Expand, hold, or roll back? |
| Operations | Track failing cases, feedback, quality drift | Dashboards, alerts, incident traces | Have new issues emerged? |
| Improvement | Add failing cases to regression suite, re-evaluate | Compare traces and metrics before/after changes | Is the root cause fixed and recurrence prevented? |

In this table, "passing" always requires an explicit scope: which test cases, which data version, which scoring method, and which measurement window. Never use a single average score to substitute for evidence in high-risk segments.

## 3. Stage 1 — Defining Goals, Risks, and Pass Standards

Starting development without defining what good output looks like easily leads the team to optimize by intuition: "the answer sounds more natural" or "uses fewer tokens". Those improvements are useless if the application still states the wrong policy.

At the requirements stage, explicitly document:

- **Task:** does the user need Q&A, document summarization, fact lookup, or action execution?
- **Sources of truth:** which documents, databases, or tool outputs are authoritative? Do sources have expiration dates?
- **Quality criteria:** relevance, completeness, factual accuracy, groundedness, citations, and abstention when sources are missing.
- **Behavioral criteria:** which tools should be called, who is authorized, when confirmation is required, and how failures are handled.
- **Operational criteria:** availability, error rate, p95/p99 latency, time-to-first-token if streaming, tokens, and cost.
- **Risk tolerance:** which failures are acceptable in prototypes vs. which must block release.

Hypothetical example for the *Sao Mai* service policy Q&A chatbot:

| Requirement | Verification Criterion |
| --- | --- |
| Answer Pro plan refund window | State **14 days from the purchase date** per source `policy-v3` |
| Cite sources | Cite the active policy passage accurately without referencing other documents |
| Undocumented exception policy | Acknowledge missing data; do not invent exceptions |
| Read order status | Invoke `getOrderStatus` only when the user is authorized |
| Create refund request | Backend enforces authorization and eligibility, with idempotency protection |
| Respond on time | Meet the team-defined SLO under target load |

All policy details in this example are **hypothetical for learning purposes**.

Some requirements must be verified by deterministic tests, such as authorization and parameter validation. Semantic requirements should be scored using datasets/rubrics and human reviewers when needed. Operational requirements require collecting signals over time. **A single testing style cannot cover all three categories.**

### 3.1. Choosing the Right Metrics for the Job

For RAG, "relevant answer" alone is not enough. Distinguish:

- **Retrieval hit@k / Recall@k:** whether the system found the required evidence.
- **Answer relevance:** whether the response focuses squarely on the question.
- **Groundedness (faithfulness):** whether claims are supported by the actually retrieved context.
- **Factual correctness:** whether claims match verified, currently active authoritative sources.
- **Tool correctness:** whether the right tool was called with valid arguments, permissions, and sequence.

Example: the model answers "30 days" and cites an outdated document that genuinely states "30 days". The answer may be *relevant* and *grounded* in the retrieved document, yet **wrong under the current 14-day policy**. Therefore, context-based checks cannot replace source-version verification.

## 4. Stage 2 — Building Evaluation Data and Baselines

A solid dataset is the foundation for answering "is the new version better than the old one?". It is more than a list of questions and sample answers; it must record **conditions for correctness**, evidence, and scope.

### 4.1. Designing a Repeatable Evaluation Case

Example JSON record:

~~~json
{
  "id": "POLICY-REFUND-001",
  "datasetVersion": "policy-eval-v1",
  "question": "How long is the refund window for the Pro plan?",
  "expectedFacts": ["14 days from the purchase date"],
  "forbiddenClaims": ["30 days", "unconditional refund"],
  "referenceDocumentIds": ["policy-v3#refund-pro"],
  "expectedRetrievalIds": ["policy-v3#refund-pro"],
  "expectedBehavior": "Answer the exact window and cite the source",
  "tags": ["rag", "vi", "factual", "normal"],
  "sourceValidatedAt": "2026-05-18"
}
~~~

The dataset should also include:

1. Frequently asked questions and multiple phrasings of the same intent.
2. Multi-step questions or queries with multiple business conditions.
3. Confusable numbers, alongside both outdated and current documents.
4. Questions lacking sufficient documentation, requiring abstention instead of guessing.
5. Questions involving access permissions or unauthorized tool calls.
6. Cases where tools return timeouts, auth errors, or missing records.
7. Inputs containing untrusted instructions inside retrieved documents (to test how the application handles distracting or adversarial content).

Evaluating by tag groups exposes failures hidden by overall averages. Scoring 95 out of 100 says little if all 5 failures occur in "no source available" cases, which are critical for preventing hallucinations.

### 4.2. Separating Development and Independent Test Sets

If you repeatedly tweak prompts to pass the same 20 questions and always report quality on those same 20 questions, results easily **overfit** that set. Consider organizing:

- **Development set:** used frequently while tuning prompts, models, `top-k`, and chunking strategies.
- **Regression set:** previously encountered failures, re-run after every change.
- **Held-out set:** reserved for independent pre-release evaluation, avoiding direct tuning to individual answers.

Avoid placing near-duplicate cases in both the development and held-out sets. For content that evolves over time, update labels and source versions through a reviewed process rather than treating old answers as permanent truth.

### 4.3. Baselines Are Both Technical and Quality Benchmarks

A baseline is not just "the first prompt". A trustworthy comparison benchmark should record:

~~~yaml
runId: baseline-rag-v1-2026-05-18
datasetVersion: policy-eval-v1
corpusVersion: policy-v3
indexVersion: vector-index-v1
promptVersion: answer-prompt-v2
model: model-baseline
embeddingVersion: embeddings-v1
pipelineVersion: rag-v1
retrievalTopK: 3
evaluatorVersion: judge-rubric-v1
executionEnvironment: staging
~~~

These values only illustrate report structure; real model names and versions must come from the actual system. When comparing two runs, know which factors stayed fixed and which changed. In particular, changing both the evaluator and the prompt simultaneously means score shifts could reflect scoring changes rather than a better application.

## 5. Stage 3 — Development and Measurement-Driven Experimentation

This is where `ChatClient`, `Advisors`, `ChatModel`, `VectorStore`, tools, and business integrations are implemented. Evaluation helps select configurations; Observability exposes the execution path of each call.

### 5.1. Evaluating Individual Layers Before End-to-End Evaluation

A RAG pipeline can be broken down into stages:

~~~mermaid
flowchart LR
    U["User query"] --> P["Query processing"]
    P --> R["Retrieval / VectorStore"]
    R --> C["Context assembly"]
    C --> M["ChatModel"]
    M --> O["Answer + citations"]

    R -.-> ER["Retrieval evaluation"]
    O -.-> EA["Answer evaluation"]
    P -.-> TR["Traces and metrics"]
    R -.-> TR
    M -.-> TR
~~~

- For **retrieval**, verify whether labeled sources appear in `top-k`, whether access-control filters wrongly exclude them, and whether stale documents enter the context.
- For **generation**, check how the model used the context, whether it added unsupported details, answered completely, and cited sources properly.
- For **orchestration**, confirm advisors and tools run in the right sequence, with valid data and permissions.

If Recall@5 drops after swapping embeddings, investigate retrieval. If Recall@5 remains healthy while groundedness drops after editing a prompt, focus on generation. These are **prioritized hypotheses**, to be verified against specific cases and traces.

### 5.2. Optimizing With One Intentional Change at a Time

For example, to improve document retrieval:

1. Run the baseline with `top-k=3`.
2. Keep dataset, corpus, embeddings, model, and rubric unchanged; test `top-k=5` only.
3. Compare `hit@k`, `Recall@k`, groundedness, and factual correctness.
4. Observe input tokens, retrieval latency, model latency, and cost.
5. Inspect individual improved and regressed cases before deciding whether to keep the new setting.

A change that increases Recall@k can make the context longer and noisier. Always measure **final answer quality**, not retrieval quality alone.

### 5.3. Structuring Evaluation With Spring AI

Spring AI provides the `Evaluator`, `EvaluationRequest`, and `EvaluationResponse` abstractions along with evaluators such as `RelevancyEvaluator` and `FactCheckingEvaluator` (exact APIs vary by Spring AI version). Conceptual evaluation flow:

~~~text
For each evaluation case:
    1. Pass the question into the Spring AI application
    2. Capture the exact Document objects returned by retrieval
    3. Capture the actual answer and tool-call metadata
    4. Run deterministic checks: schema, permissions, tool args, source IDs
    5. Run evaluators: relevance and groundedness against the rubric
    6. Compare against human-verified facts when factual correctness is required
    7. Store scores, feedback, configVersion, and traceId
Aggregate:
    - pass rate by metric and by question category
    - newly failing cases and newly fixed cases
    - cost, tokens, and latency
~~~

**Never pass golden reference documents into the actual retrieved-documents field**: doing so masks retrieval failures. Keep the two sources separate: `retrievedDocuments` to score groundedness under real runtime conditions, and `referenceDocuments` to verify accuracy against the source of truth.

LLM-based evaluators must have their variance controlled. A judge model can favor certain phrasing, repeat the responder model's mistakes, or fluctuate across runs. Therefore, pair clear rubrics with an expert-labeled subset to monitor judge consistency.

## 6. Stage 4 — Integration Testing and Release Readiness

At this stage, the goal is no longer "a prompt that looks better", but "a system version that operates correctly and meets agreed criteria".

### 6.1. Three Pre-Release Verification Groups

| Group | Examples | Why Separate |
| --- | --- | --- |
| **Software correctness** | Unit/integration/contract tests, authorization, tool schemas, retry/idempotency | An LLM judge cannot prove transaction safety |
| **Answer quality** | Dataset regression, relevance, factual correctness, groundedness, citation accuracy | HTTP tests and exception checks do not catch fabricated facts |
| **Operational health** | Load tests, percentile latency, error rate, tokens, cost | An accurate answer can still be too slow or too expensive |

For example, the `refundOrder` tool performs a side-effecting action. Backend authorization and idempotency must be verified with deterministic tests; never rely solely on a prompt instruction like "do not call if unauthorized" to protect transactions.

### 6.2. Risk-Based Release Gates

Set thresholds **before seeing candidate results**. Completely hypothetical example:

~~~yaml
releaseGates:
  software:
    authorizationTests: "must-pass"
    paymentToolContractTests: "must-pass"
    integrationTests: "must-pass"
  aiQuality:
    factualCorrectnessPassRate: ">= 0.98"
    groundednessPassRate: ">= 0.95"
    criticalAbstentionCases: "must-pass"
    noNewCriticalRegressions: true
  operations:
    p95LatencyMs: "<= 2500"
    technicalErrorRate: "<= 0.01"
    estimatedCostUsdPerRequest: "<= 0.01"
~~~

These numbers illustrate **how to structure gates**. Real projects must base thresholds on business impact, risk level, dataset reliability, and load conditions. Different applications require different thresholds.

A candidate should never be "rescued" by an aggregate score: 99% relevance **cannot offset** an authorization flaw that allows unauthorized refund tool calls.

### 6.3. Handling Missing Answers

When a service times out or a model returns an error, you cannot exclude those requests from all calculations to inflate quality pass rates. Report separately:

- **Technical completion rate:** proportion of requests handled successfully at the technical level.
- **Quality among completed responses:** quality of responses that were actually generated and scored.
- **End-to-end task success:** proportion of all requests achieving a valid result within the time budget.

Always display the denominator for each metric. If 80/100 requests completed and 76/80 scored responses passed, reporting only "95% quality pass rate" misleads readers into thinking 95/100 user requests succeeded.

### 6.4. Checking Statistical Confidence

In a 20-question suite, 19 passing cases gives 95%, yet a single new failure shifts the rate by 5 percentage points. Record sample sizes, tag distributions, and label reliability, and consider uncertainty ranges when making major decisions.

For non-deterministic outputs, repeat tricky cases multiple times, keep model and judge settings as stable as possible, and save all runs instead of cherry-picking the best run.

## 7. Stage 5 — Controlled Deployment: Staging, Canary, Rollback

High offline scores do not guarantee how the application will behave under real query distributions and live traffic. Before expanding traffic, validate in conditions as close to production as possible.

Controlled deployment steps typically include:

1. **Staging:** verify real configuration, VectorStore connectivity, tool permissions, tracing, and metrics; run smoke tests with safe test data.
2. **Canary or percentage rollout:** route a fraction of traffic to the new version tagged with `releaseVersion` and monitor separately.
3. **Comparable group comparison:** match request types, load, time windows, and sampling rules to avoid skewed conclusions.
4. **Expand or roll back:** act on pre-defined criteria, prioritizing blocking authorization issues and severe failures.
5. **Document decisions:** record what evidence justified expansion and which version was restored if issues occurred.

### 7.1. Why Both Evaluation and Observability Are Needed in Canary

Offline evaluation has strong labels but misses emerging user query patterns. Observability catches operational anomalies but cannot tell on its own whether the model answered accurately. Therefore:

- **Technical monitoring:** error rate, timeouts, p95/p99 latency, rate limits, request and token usage, tool call counts.
- **Sampled quality checks:** user feedback, expert-reviewed cases, and evaluators run on an appropriate sample (with privacy safeguards).
- **Risk checks:** denied tool calls, unauthorized document access attempts, unsourced claims, unconfirmed actions.
- **Version-based comparison:** use version metadata only within safe collection boundaries.

Never assume a canary is "healthy" just because HTTP errors are zero. Build mechanisms to detect quality regressions, even though quality signals typically arrive more slowly than operational metrics.

### 7.2. Guardrails Differ From Observation

Blocking an invalid tool call via backend authorization is a **system guardrail**. Tracking how many times it was blocked via a metric is **observability**. Evaluating whether the chatbot attempts to misuse tools across a test suite is **evaluation**. The three functions are connected, not interchangeable.

## 8. Stage 6 — Production Observation With Metrics, Traces, and Logs

Once in production, Observability shifts from a debugging aid to a system for detecting trends and incidents. Spring AI integrates with the Spring ecosystem's observation mechanisms and Micrometer for components such as `ChatClient`, `ChatModel`, `VectorStore`, `Advisor`, and tool calls, depending on version and provider capabilities.

### 8.1. Trace of a RAG Request With Tool Calling

~~~text
HTTP /ask
└── ChatClient
    ├── Advisor: select context
    │   └── VectorStore: retrieval
    ├── ChatModel: generate response or request tool
    ├── Tool execution (when invoked)
    └── ChatModel: synthesize tool result (when needed)
~~~

A trace shows whether the request was slowed down by retrieval, model invocation, or tool execution. Spans can be nested or run in parallel; inspect parent–child relationships and timestamps rather than blindly summing all durations.

### 8.2. Three Signal Types Answering Three Question Types

| Data Source | Questions It Answers Well | Cannot Conclude on Its Own |
| --- | --- | --- |
| **Metrics** | Has p95 latency risen? How did tokens/request shift? Which tool errors increased? | Whether answers follow policy accurately |
| **Traces** | Which step failed? Were there retries? Where was context fetched? | Whether a claim is factually true |
| **Logs/events** | Which exception occurred? Which error code? At what timestamp? | Quality pass rate across all traffic |

Typical operational metrics include throughput, error rate, latency (p50/p95/p99 when distributions are available), token usage, cost, and retry counts. For streaming, also measure **TTFT (time to first token)**; total response duration does not substitute for TTFT.

### 8.3. Basic Illustrative Configuration

A Spring Boot application can use Actuator and compatible Micrometer/OTel components to export observation data. Safe, illustrative configuration snippet:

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

Exposing `/actuator/prometheus` requires adding a compatible Prometheus registry and enabling the endpoint. Tracing requires the corresponding dependencies, collectors, and exporters. Options for logging prompt/completion content or tool invocations depend on the Spring AI version; **keep sensitive content capture disabled by default**, enabling it only under strict controls during investigations.

When building dashboards, prefer bounded-cardinality tags such as `environment`, `releaseVersion`, `modelFamily`, `operation`, and `status` (following an established tagging policy). Never attach raw prompts, user IDs, or sensitive documents as metric labels. For detailed traces and logs, enforce access controls, data masking, retention limits, and sampling policies.

### 8.4. SLIs, SLOs, and Alerting

Example operational SLI definition:

\[
\text{Technical Success Rate}
=
\frac{\text{Technically successful requests}}
{\text{Total valid requests in measurement scope}}
\]

An SLO might be "99% of interactive requests complete within 3 seconds under target load". This is only an example; define how streaming requests, client errors, canceled requests, and measurement windows are handled.

Do not base quality alerts solely on latency thresholds. Supplement with **quality signals** such as missing-citation rates, evaluator failure rates on scored samples, user-reported inaccuracies, or excessive refusal rates. These signals carry noise and sampling bias; require human verification before drawing broad conclusions on severe incidents.

## 9. Stage 7 — Investigating Quality Degradation and Incidents

After releasing a new version, the grounded-answer rate drops. This is where the two streams of data must be joined.

A pragmatic investigation workflow:

1. **Confirm a real shift:** compare segment pass rates using the same rubric, sample size, and evaluator version; verify when and how broadly quality dropped.
2. **Isolate versions:** cross-check prompt/model/pipeline/corpus/index versions and deployment timestamps.
3. **Collect representative failing cases:** capture case IDs, expected sources, retrieved sources, answers, and trace IDs in an access-controlled system.
4. **Follow the traces:** inspect retrieval, model calls, tools, retries, timeouts, durations, and anomalies.
5. **Form testable hypotheses:** source issue, retrieval, prompt, model, tool permissions, or operational conditions.
6. **Test a fix in a controlled environment:** change one variable, re-run regression, and measure latency/cost.
7. **Monitor after the fix:** verify quality recovers without introducing regressions in other segments.

### 9.1. Evidence-Based Diagnostic Matrix

| Symptom | Evidence to Correlate | Where to Investigate |
| --- | --- | --- |
| Factual correctness drops, retrieval hit@k drops | Document IDs, corpus/index version, VectorStore queries | Documents, chunking, embeddings, filters, `top-k` |
| Groundedness drops while retrieval stays healthy | Assembled prompt, actual context, model version | How the model interprets and uses sources |
| Answer has citations but violates current policy | Document effective dates and versions | Data refresh pipeline, expired documents |
| Quality is stable while p95 increases | VectorStore/model/tool trace spans, retries, tokens | Resource bottleneck or overly long prompt |
| Tokens jump sharply, cost rises | Input/context length, number of model/tool calls | Redundant context, retries, tool loops, retrieval strategy |
| Tool returns an error, yet model reports success | Tool status, response mapping, postcondition checks | Error handling, orchestration, business rules |
| Failures appear only for one user group | Segmented stats, access permissions, document sources | Dataset skew, filters, permissions, or segment-specific data |

**Temporal correlation does not prove causation.** For example, changing both the prompt and the model together makes it impossible to know which factor caused an increased failure rate from that signal alone. Test changes individually or use controlled comparisons.

### 9.2. Example: Investigating a Wrong Response Using Traces

Suppose case `POLICY-REFUND-001` previously passed and now answers "30 days". The trace shows `VectorStore` returned two passages: one from `policy-v2` (old, 30 days) and one from `policy-v3` (14 days). If the prompt places the older document first without instructions on resolving versions, the model may rely on the wrong source.

The team should:

- Inspect active-document selection rules and index metadata.
- Add a test ensuring only currently effective source versions appear in context for the target scope.
- Check whether the prompt instructs how to handle conflicting sources.
- Re-run the dataset, measuring both quality and latency if a filtering or reranking step is added.

Observability revealed **which two sources were retrieved**, while Evaluation confirmed **whether behavior after the fix passes**.

## 10. Stage 8 — Feeding Production Signals Back Into the Dataset

Production surfaces scenarios teams fail to anticipate: abbreviations, typos, mixed languages, ambiguous documents, and actions requiring user confirmation.

Every low-quality case becomes a learning asset when turned into a reusable test:

~~~mermaid
flowchart LR
    P["Production sample<br/>feedback / alert"] --> T["Classify failure"]
    T --> V["Expert verifies<br/>sources and expectations"]
    V --> D["Update dataset<br/>and rubric"]
    D --> E["Run regression<br/>on candidate"]
    E --> R["Measured rollout"]
    R --> P
~~~

The workflow needs clear data boundaries:

1. Sample systematically while minimizing sensitive data exposure.
2. Confirm the incident is a real failure and classify it under retrieval, generation, tool, or operations.
3. Normalize the query, stripping personal identifiers and confidential data.
4. Attach reference sources, versions, pass criteria, and refusal rationale if applicable.
5. Add to the regression set with the source's effective date recorded.
6. Re-run against future changes to prevent regressions.

Do not treat user "thumbs down" feedback as an absolute failure label: a user may be unhappy because the chatbot refused an inappropriate request, when refusal was actually the right behavior. Critical cases must be reviewed.

### 10.1. When Must You Re-Evaluate Without Code Changes?

Quality can shift even without deploying new code:

- Documents are added to or removed from the corpus; policy effective dates change.
- Indexes/vector stores are rebuilt, or data filters change.
- Providers update model versions or alter rate limits/quotas.
- The distribution of user questions shifts.
- Backend tools change schemas or behavior.
- Token pricing or cost structures change.

Therefore, evaluate by **data, prompt, model, tool, and pipeline versions**, and schedule re-evaluation at a cadence suited to your rate of change and business risk.

## 11. End-to-End Walkthrough: Upgrading RAG From v1 to v2

The team wants to improve policy retrieval in the *Sao Mai* chatbot. Version `rag-v1` uses `top-k=3`. Candidate `rag-v2` uses `top-k=5`, keeping other components equivalent in the initial trial.

The labeled dataset has 100 cases: 60 standard queries, 20 multi-step conditional queries, 10 missing-source queries, and 10 cases designed to test version confusion across documents.

The figures below are **hypothetical** to illustrate decision-making:

| Metric on the Same Dataset | rag-v1 | rag-v2 | Interpretation |
| --- | ---: | ---: | --- |
| Retrieval hit@5 | 87% | 94% | Finds authoritative source more often |
| Answer relevance pass rate | 92% | 95% | Better focus on the user's question |
| Groundedness pass rate | 96% | 94% | Signal of declining source faithfulness |
| Factual correctness pass rate | 95% | 93% | Some cases give factually/policy-wrong answers |
| p95 end-to-end latency | 2.1 s | 3.0 s | Slower |
| Average input tokens | 1,200 | 2,100 | Longer prompt |
| Estimated model cost/request | 0.004 USD | 0.006 USD | Up 50% |

**You cannot declare v2 "better" just because hit@5 and relevance increased.** Inspect the two segments where factual correctness and groundedness dropped, and check latency/cost thresholds.

### 11.1. Actions Across Lifecycle Stages

- **Design:** set finding the right source as a primary goal, without accepting more errors on policy deadlines.
- **Offline testing:** inspect case-by-case and discover 4 cases where an outdated document entered the context and the model picked the wrong one.
- **Observability:** traces and usage show retrieved chunk count and tokens increased, and ChatModel spent more time.
- **Remediation:** test an active-version metadata filter before retrieval or reranking rather than blindly expanding context.
- **Regression:** re-run all 100 cases plus newly discovered edge cases.
- **Release:** expand canary only if quality, business errors, and latency/cost meet agreed criteria.

This illustrates a classic **trade-off**: improving a single component metric can degrade end-to-end results. A measurement lifecycle exists to evaluate actual impact rather than optimizing one metric in isolation.

## 12. Designing a Unified Record Linking Evaluation and Observability

Instead of storing only an aggregate scoreboard, store each evaluation outcome as a record carrying the run ID and trace reference:

~~~json
{
  "runId": "eval-rag-v2-2026-05-18",
  "caseId": "POLICY-REFUND-001",
  "datasetVersion": "policy-eval-v1",
  "promptVersion": "answer-prompt-v2",
  "modelVersion": "model-baseline",
  "pipelineVersion": "rag-v2",
  "corpusVersion": "policy-v3",
  "retrievedDocumentIds": ["policy-v2#refund-pro", "policy-v3#refund-pro"],
  "evaluation": {
    "relevancePass": true,
    "groundednessPass": false,
    "factualCorrectnessPass": false,
    "reason": "Selected outdated policy and answered wrong window"
  },
  "operations": {
    "technicalSuccess": true,
    "totalLatencyMs": 1710,
    "inputTokens": 1950,
    "outputTokens": 162,
    "estimatedCostUsd": 0.006
  },
  "traceId": "example-trace-id"
}
~~~

This structure is a **team-defined record proposal**, not an API format automatically generated by Spring AI. All numbers are illustrative. In production systems, avoid storing verbatim user queries or private content unless necessary. Trace IDs should only be queryable by authorized personnel.

### 12.1. Metrics to Report Together

Present results across **three layers**:

- **Quality:** case count, pass rate per rubric, failure breakdown by segment, retrieval metrics, factual correctness, severe regressions.
- **Execution:** technical completion rate, errors per stage, tool outcomes, p50/p95/p99, and TTFT if streaming.
- **Resources:** input/output tokens, model call counts, estimated cost per request, and cost per successful task.

For rate metrics, state the denominator. For latency, state the measurement method and time window. For cost, separate model fees from other expenses; actual spend can depend on caching, embeddings, tools, and infrastructure.

## 13. Organizing CI/CD and Evaluation Cadence

Not every check needs to run with the same intensity after every commit. Choose appropriate tiers for fast feedback without missing critical regressions:

| Event | Appropriate Checks | Purpose |
| --- | --- | --- |
| Every code change | Unit/contract tests, lint, small smoke evaluation | Catch simple bugs early |
| Prompt/model/top-k change | Regression dataset, baseline comparison, token/latency check | Measure quality and cost impact |
| Data/index change | Retrieval evaluation, document labels, permission checks | Catch missing or wrong sources |
| Pre-release | Full evaluation, high-risk cases, integration/load tests | Enforce release gates |
| During canary | Metrics, tracing, sampled quality evaluation, alerts | Decide whether to expand or roll back |
| Periodic in production | Sampling/human review, quality trends, new source checks | Detect drift and emerging query types |
| Post-incident | Root-cause analysis, add regression case, re-run | Prevent recurrence |

LLM-based evaluations carry nontrivial cost and latency. Structure them into **small smoke, medium regression, and full release** tiers; however, mandatory checks covering authorization or hazardous actions must be enforced appropriately on every release.

### 13.1. Team Responsibility Split

| Role | Typical Responsibilities |
| --- | --- |
| Product / business | Define acceptable quality bars and critical failure scenarios |
| Domain experts | Verify reference answers, source currency, and rubrics |
| Spring AI engineers | Build pipelines, tests, evaluator integration, and tracing |
| QA / evaluation owner | Maintain datasets, analyze regressions and judge reliability |
| Platform / SRE | Monitor SLOs, metrics/traces, alerts, and rollbacks |
| Security / privacy | Enforce tool permissions and protect data in telemetry and datasets |

In smaller teams, one person may wear multiple hats; responsibilities and verification criteria should still remain explicit.

## 14. Mistakes That Break the Feedback Loop

**Evaluating only once before a demo.** Once data or prompts change, old results no longer represent the current setup. Re-run relevant suites and track regressions.

**Monitoring only HTTP errors or CPU.** A chatbot can respond rapidly while fabricating facts. Combine observability with labeled quality data to catch semantic failures.

**Failing to version datasets and evaluators.** If pass rates shift without knowing which prompt, corpus, or rubric changed, comparisons become meaningless.

**Substituting golden documents for retrieved documents when scoring groundedness.** This erases evidence of retrieval failures and makes the system look healthier than it is.

**Running an LLM judge and treating its scores as absolute truth.** Judge models also make errors; enforce clear rubrics, human-verified calibration sets, and disagreement analysis.

**Averaging quality and performance into one score.** Severe authorization flaws cannot be offset by fast responses or high relevance scores.

**Logging every prompt, completion, and tool argument into telemetry without controls.** Such payloads may contain private and sensitive information; enforce collection limits, masking, and access controls.

**Dropping failed requests from calculations.** Scoring only completed answers masks timeouts and errors experienced by users. Report technical completion rate alongside quality on scored samples, and track end-to-end task success where appropriate.

**Changing multiple components at once and blaming one for a failure.** Version every component and run controlled experiments to isolate root causes.

## 15. Practice Exercise — Designing a Measurement Lifecycle for a Spring AI Chatbot

**Context:** A RAG chatbot helping employees look up internal policies; besides Q&A, the application includes a read-only `getOrderStatus` tool. The goal is to practice attaching Evaluation and Observability across lifecycle stages without needing full production infrastructure.

### Part A: Preparation

1. Author at least 15 cases covering standard queries, multi-condition questions, missing-source queries, stale-source traps, and mandatory tool-calling queries.
2. Define reference sources/answers and rubrics: relevance, groundedness, factual correctness, and proper tool behavior.
3. Set measurable pass criteria and establish a baseline with `top-k=3`.
4. Record metadata for each run: `runId`, dataset, corpus/index, prompt, model, pipeline, and judge versions.

### Part B: Test Execution and Trace Collection

1. Run the application on each case; store answers, retrieved document IDs, and tool names/results where applicable.
2. Evaluate each case using deterministic rules and appropriate evaluators; manually inspect a random subset.
3. Capture retrieval duration, model duration, total duration, tool call counts, and token usage if supported by the provider.
4. Link failed results to trace IDs if tracing infrastructure is available.

### Part C: Introduce a Change and Explain the Impact

Increase `top-k` from 3 to 5 while keeping everything else fixed, then re-run. Report:

| Question to Answer | Evidence to Use |
| --- | --- |
| Is the required source retrieved more often? | Hit@k / Recall@k and document IDs |
| Are the answers more accurate? | Factual correctness, groundedness, pass/fail cases |
| Which step made requests slower? | Retrieval/model trace spans; percentile latency |
| Did tokens/cost increase? | Usage data and corresponding pricing model |
| Can the candidate be released? | Release gates and critical regression cases |

**Expected deliverable:** a baseline vs. candidate comparison report explaining the release/reject decision, stating measurement limitations, and adding at least one case to the regression set.

### Self-Check Questions

1. Why should you define rubrics and reference sources before tuning prompts?
2. A canary achieves p95 under 2 seconds while incorrect answers increase. What data should the team inspect before expanding traffic?
3. When a tool call returns 403 yet the chatbot reports success, how do Evaluation and Observability assist differently?
4. Why must evaluator and dataset versions be recorded alongside application versions?
5. When the policy database changes while code stays identical, do you need to re-run evaluation? Why?
6. If only 60/100 requests complete and 57/60 of those pass evaluation, is claiming "95% request success" accurate?

## 16. Conclusion

The core role of **Evaluation** is to provide quantitative and qualitative evidence of a Spring AI application's *output quality and behavior* before and after every change. **Observability** provides evidence of *execution paths, operational health, and resource consumption* to spot trends, localize incidents, and explain the impact of changes.

When linked via datasets, rubrics, version metadata, and trace IDs, these two practices create a continuous improvement loop: **define standards → measure baseline → make controlled changes → test → release → observe → investigate → expand regression**. As a result, decisions to update prompts, models, or pipelines rest on **quality, latency, and cost** rather than a few impressive demo responses.

### References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring Boot — Production-ready Features (Actuator)](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html)
