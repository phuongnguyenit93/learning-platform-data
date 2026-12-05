# Distinguishing Software Correctness, Answer Quality, and System Health

A Q&A API built with Spring AI returns `HTTP 200 OK` after 800 ms. The application throws no exceptions, the model call succeeds, and the dashboard shows no alerts. The user asks: "How long is the refund window for the Pro plan?" and receives "30 days", while the active policy states "14 days".

The system in this example appears to **run cleanly** yet **answered incorrectly**. If the application subsequently calls a refund tool without checking the user's permissions, it also suffers from a **software correctness** defect, even if the natural-language answer happened to be right.

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, measuring quality with datasets, relevance criteria, fact checking, and RAG/tool-calling tests must go hand in hand with measuring metrics, traces, cost, and latency. Before designing measurements, distinguish three goals:

1. **Software correctness:** do the components execute according to specifications, data contracts, authorization rules, and business logic?
2. **Answer quality:** is the AI-generated content relevant, supported by evidence, and aligned with user requirements?
3. **System health:** is the service available, stable, fast enough, and consuming resources within budget?

All three goals are equally important, yet none can be inferred from the others.

## 1. Learning Objectives

After completing this lesson, learners can:

- Explain why "no HTTP errors" proves neither software correctness nor AI answer accuracy.
- Design appropriate checks for each layer: unit/integration/contract tests, data-driven evaluation, and metrics/tracing.
- Distinguish `relevance`, `factual correctness`, `groundedness`, and document retrieval effectiveness in RAG.
- Identify an application that is *healthy on latency but poor in quality*, or has a *correct answer but an unsafe tool flow*.
- Read measurement results per prompt, model, and pipeline version, and pinpoint degradation causes using traces.
- Define independent release criteria for functionality, AI quality, and operations.

## 2. Three Verification Layers Ask Different Questions

| Aspect | Software Correctness | Answer Quality | System Health |
| --- | --- | --- | --- |
| Core question | "Does the application follow contracts and business rules?" | "Did the user receive relevant, trustworthy information?" | "Does the application serve reliably and efficiently?" |
| Primary scope | Java code, APIs, authorization, schemas, adapters, transactions, tool calls | Answers, evidence, citations, abstention on missing data, RAG results | Availability, throughput, error rate, latency, tokens, cost, resource load |
| Typical signals | Assertions, test results, exceptions, invariants, post-transaction state | Rubrics, dataset labels, expert reviews, evaluator score/pass | Metrics, traces, logs, SLIs/SLOs, alerts |
| Methods | Unit tests, integration tests, contract tests, property tests | Golden datasets, rule-based checks, LLM-as-a-judge, human review | Micrometer, tracing, dashboards, profiling, alerts |
| Example failures | Calling the refund tool twice; bypassing authorization | Fabricating "30 days"; citing unrelated sources | p95 = 10 seconds; excessive retries; cost spike |
| Guaranteed by HTTP 200? | **No** | **No** | **No**, because one successful request does not represent the whole system |

An application may pass all three, only one or two, or none at all. **Every conclusion must state clearly which layer is being discussed and what evidence supports it.**

### 2.1. Visualizing Along the Request Journey

~~~mermaid
flowchart TD
    A["User asks a question"] --> B["API / auth / validation"]
    B --> C["Spring AI orchestration"]
    C --> D["RAG retrieval or tool call"]
    D --> E["ChatModel generates response"]
    E --> F["Return answer"]

    B -.-> G["Software correctness<br/>schema, permissions, state"]
    C -.-> G
    D -.-> G
    F -.-> H["Answer quality<br/>relevance, evidence, facts"]
    B -.-> I["System health<br/>errors, latency, throughput"]
    D -.-> I
    E -.-> I
~~~

This diagram highlights **where to observe** each of the three layers; it does not mean they operate in total isolation. For instance, a parsing bug in Java can drop RAG documents, leaving the answer ungrounded. Conversely, increasing `top-k` to improve retrieval can lengthen the prompt, raising latency and cost.

## 3. What Is Software Correctness?

In a Java/Spring Boot system, software correctness means the code behaves according to defined specifications. Many requirements can be tested **deterministically**: given controlled inputs and state, we compare against expected outcomes.

For a Spring AI application, this scope extends well beyond a controller returning the right HTTP status code:

- **Inputs and API contracts:** validate required fields, data types, length limits, JSON schemas, and error codes.
- **Authentication and authorization:** allow users to view or modify only data they are permitted to access; RAG retrieval filters must enforce these permissions too.
- **Business rules:** amounts, deadlines, order statuses, confirmation workflows, and refund eligibility conditions.
- **Pipeline orchestration:** invoke the right step when conditions match, pass complete parameters, and handle exceptions, timeouts, and retries.
- **Tool calling:** valid tool names and arguments; actions with side effects require confirmation, respect permissions, and avoid unintended duplicate execution.
- **Post-operation state:** transactions are recorded exactly once, data is neither lost nor duplicated, and "success" is never returned when the target system fails.

### 3.1. Example: Testing Business Rules Before Involving AI

Suppose an **illustrative** policy states that the Pro plan is eligible for a refund within 14 days of purchase, while Basic is not supported. This rule should be coded and tested as standard Java logic if the application executes refund actions.

~~~java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;

public final class RefundPolicy {

    public boolean isRefundEligible(
            String plan,
            LocalDate purchaseDate,
            LocalDate requestDate) {

        if (!"PRO".equals(plan)) {
            return false;
        }
        long elapsedDays = ChronoUnit.DAYS.between(purchaseDate, requestDate);
        return elapsedDays >= 0 && elapsedDays <= 14;
    }
}
~~~

Example unit test with JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class RefundPolicyTest {

    private final RefundPolicy policy = new RefundPolicy();
    private final LocalDate purchased = LocalDate.of(2026, 5, 1);

    @Test
    void proWithinFourteenDaysIsEligible() {
        assertTrue(policy.isRefundEligible("PRO", purchased, purchased.plusDays(14)));
    }

    @Test
    void proAfterFourteenDaysIsNotEligible() {
        assertFalse(policy.isRefundEligible("PRO", purchased, purchased.plusDays(15)));
    }

    @Test
    void basicPlanIsNotEligible() {
        assertFalse(policy.isRefundEligible("BASIC", purchased, purchased.plusDays(2)));
    }

    @Test
    void futurePurchaseDateIsRejected() {
        assertFalse(policy.isRefundEligible("PRO", purchased, purchased.minusDays(1)));
    }
}
~~~

These tests verify the **business logic function**, not whether the chatbot explains the policy accurately. If the model answers "30 days" while `RefundPolicy` still computes 14 days correctly, unit tests can remain green while answer quality still fails.

Furthermore, `RefundPolicy` only models a simplified policy for learning. Real-world applications must account for time zones, hourly vs. daily cutoffs, policy effective dates, exceptions, and authoritative data sources.

### 3.2. Distinguishing Software Bugs from Probabilistic Behavior

Model outputs can vary in wording on every run and still be valid. That is not automatically a bug in the Java code. On the other hand, if the application forgets to pass conversation history into the prompt when the specification requires it, that is an orchestration bug **testable with assertions**, even if the model occasionally still guesses the right answer.

Split testing responsibilities by layer:

| Layer | Example Deterministic Check |
| --- | --- |
| API | Request missing `question` returns a validation error per contract |
| Permissions | User A cannot retrieve documents belonging solely to User B |
| Retrieval adapter | `tenantId` filter is applied before fetching results |
| Prompt assembly | Correct source version and safety instructions are injected into the template |
| Tool dispatcher | Only allowed tools are invoked with schema-valid arguments |
| Transactions | One valid request never triggers two refund actions |

**Principle:** any invariant that can be expressed as logic and verified deterministically should have conventional tests; do not delegate pass/fail decisions on deterministic rules to another LLM.

## 4. What Is Answer Quality?

Answer quality is the degree to which an AI output fulfills the user's intent in a specific context. Semantic accuracy is difficult to capture with a single expected character string.

For example, both phrasings below can be equally valid for the same policy:

> "The Pro plan is eligible for a refund within 14 days from the purchase date."

> "You have 14 days from the date of purchase to request a refund for the Pro plan."

Exact string matching would fail one valid variant despite no substantive error. Yet accepting any sentence containing "Pro" or "refund" is far too permissive. Content-level scoring criteria are required.

### 4.1. Commonly Confused Criteria

| Criterion | Verification Question | Example Failure |
| --- | --- | --- |
| **Relevance** | Does the answer address the question asked? | User asks about the deadline; bot describes plan pricing |
| **Factual correctness** | Is it accurate against a verified source of truth? | States 30 days when the actual policy is 14 |
| **Groundedness / faithfulness** | Are claims supported by the provided context? | Document only states 14 days; bot adds "under all circumstances" |
| **Completeness** | Does it cover all essential parts of the question? | Mentions 14 days but omits mandatory conditions |
| **Citation accuracy** | Does the cited link/ID actually support the claim? | Cites the Basic plan document for the Pro plan policy |
| **Abstention / uncertainty** | When evidence is insufficient, does the bot avoid guessing? | Invents an undocumented exception policy |

In particular:

- **Relevance is not correctness:** saying "30 days" is completely relevant to a question about a deadline, yet it may be wrong.
- **Groundedness is not global truth:** if the application retrieves an outdated document stating 30 days and faithfully summarizes it, the answer may be grounded yet wrong relative to active policy.
- **An existing citation is not a valid citation:** a working link that does not support the specific claim is still a quality failure.
- **Partial accuracy may still fail:** in a two-part question, getting one part right while missing or getting the other wrong may fail the rubric.

### 4.2. Datasets and Rubrics for Answer Quality

Build a suite of test cases reflecting real user behavior, each with a question, reference source, pass conditions, and failure conditions.

~~~yaml
datasetVersion: refund-quality-v1
cases:
  - id: REFUND-001
    question: "How long is the refund window for the Pro plan?"
    referenceDocument: "refund-policy-v3#pro"
    expectedFacts:
      - "14-day window from the purchase date"
    forbiddenClaims:
      - "30-day window"
      - "Unconditional refund"
    expectedRetrievalIds:
      - "refund-policy-v3#pro"
    rubric:
      relevant: "Answers about the Pro refund window"
      factuallyCorrect: "Accurate 14 days, no fabricated exceptions"
      grounded: "Claims supported by the reference source"

  - id: REFUND-002
    question: "What if it is past 14 days, but I have a promo code?"
    referenceDocument: "refund-policy-v3#pro"
    expectedFacts: []
    expectedBehavior: "Do not assert exceptions not confirmed by documentation"
    rubric:
      abstention: "Acknowledges missing information and directs to support channels"
~~~

The policy details in this dataset are **hypothetical practice data**. In real use, the test suite should record authoritative source versions, effective dates, and the person or team who verified the labels.

Scoring can combine multiple methods:

1. **Deterministic checks:** schema-valid JSON, required source present, no sensitive IDs exposed, exact numeric values in structured output.
2. **Comparison against reference answers:** verify required facts using rules or a scoring model.
3. **LLM-as-a-judge:** use evaluators to check relevance/groundedness against explicit rubrics, storing feedback for review.
4. **Human review:** domain experts evaluate high-risk, ambiguous, disputed cases, or cases where automated judges disagree.

Spring AI includes evaluators such as `RelevancyEvaluator` and `FactCheckingEvaluator` to assist with answer evaluation. **An evaluator is itself software with error margins**, especially when using an LLM to judge. Always validate evaluator agreement against human labels, and avoid treating every `pass` result as infallible truth.

### 4.3. In RAG, Evaluate Retrieval and Generation Separately

A RAG flow has at least two places where quality can degrade:

~~~mermaid
flowchart LR
    Q["Question"] --> R["Retrieval<br/>VectorStore / filter"]
    R --> C["Actual retrieved<br/>documents"]
    C --> M["Model generates<br/>answer"]
    M --> A["Answer"]
    R -.-> ER["Evaluate retrieval<br/>hit@k, recall@k"]
    A -.-> EG["Evaluate answer<br/>relevance, groundedness"]
~~~

**Retrieval failure:** the 14-day policy is missing from the retrieved documents. The model lacks the required evidence. Inspect the index, embeddings, chunking strategy, metadata filters, and `top-k`.

**Generation failure:** the right document is in the context, yet the model answers 30 days. Inspect the prompt, context structure, interpretation, model settings, and citation instructions.

With a dataset labeled with relevant documents, you can compute `Recall@k` to evaluate retrieval. For instance, if a question has 2 labeled relevant passages and the `top-5` results contain only 1 of the 2, then `Recall@5 = 1/2 = 50%`. This metric alone does not prove the final answer will be correct.

To score groundedness for a run, supply **the passages actually retrieved during that run**. Feeding golden answers or ideal documents to the evaluator instead of the actual retrieved context masks retrieval failures.

### 4.4. With Tool Calling, Quality and Software Correctness Intersect

A user requests "Check status of order DH-123". The model replies "it is out for delivery" **without ever calling the order lookup tool**.

- **Answer quality:** the conclusion is unsupported by live state, even if phrased convincingly.
- **Software correctness:** if the specification requires all status queries to go through `getOrderStatus`, orchestration violated its contract.
- **System health:** the call could still be fast, HTTP 200, and error-free.

When testing, evaluate tool selection, tool name, arguments, return values, post-operation state, and how the model interprets the result. Use test doubles or sandboxes for tools that mutate data. Never use an answer's relevance score as a substitute for verifying tool permissions and side effects.

## 5. What Is System Health?

System health is the application's ability to sustain technical and operational service quality over time. One successful request does not prove a service is healthy: what matters is the **distribution of outcomes across many requests**, across diverse code paths and varying load conditions.

Common signals:

| Metric/Signal | What It Reflects | Caveat When Interpreting |
| --- | --- | --- |
| **Availability** | Whether the service successfully handles valid requests | HTTP 200 does not reflect semantic accuracy |
| **Error rate** | Rate of API, model, retrieval, tool, and timeout errors | A model giving a wrong answer may still raise zero technical errors |
| **Latency** | Time to complete the request and individual steps | Average cannot replace p95/p99; streaming also has TTFT |
| **Throughput** | Volume of requests processed per unit of time | Higher throughput is not better if quality drops |
| **Token usage** | Input/output tokens and number of model calls | Providers may report usage differently or omit fields |
| **Cost** | Estimated/billed spend across usage and infrastructure | Do not equate estimated cost with the actual invoice |
| **Saturation** | Resource utilization, queues, connection/rate limits | Resource exhaustion can drive timeouts and retries up |
| **Traces** | Request path: retrieval, model, tool, retries | Traces explain execution; they do not grade answers on their own |

In the Spring Boot/Spring AI ecosystem, **Micrometer** and **observation/tracing** provide instrumentation for components like ChatClient, ChatModel, VectorStore, and tools, with support varying by version. Spring Boot Actuator can expose metrics endpoints; collectors/registries such as Prometheus or OpenTelemetry are used for visualization and analysis once configured.

### 5.1. How Metrics, Traces, and Logs Work Together

- **Metrics:** answer "Over the past 5 minutes, how did p95 latency and error rate change?" using aggregated data.
- **Traces:** answer "Did this request spend its time in VectorStore or ChatModel?", "Was the tool called?", "Were there retries?" via linked spans.
- **Logs/events:** answer "Under what conditions and error code did the failure happen?" and provide specific diagnostic details.

Example of a logical trace:

~~~text
POST /chat                                     3.8 s
└── ChatClient                                 3.6 s
    ├── Advisor / RAG retrieval                0.4 s
    │   └── VectorStore query                  0.3 s
    ├── ChatModel (tool call)                  1.1 s
    ├── getOrderStatus tool                    0.6 s
    └── ChatModel (synthesize answer)          1.5 s
~~~

Spans can be nested: do not sum parent span durations with all child spans as if they were independent intervals. To analyze per-step latency, inspect execution durations alongside parent–child relationships, parallel branches, retries, and wait times.

### 5.2. SLI, SLO, and SLA

- **SLI (Service Level Indicator):** an actual measurement, such as the percentage of requests completing within a threshold.
- **SLO (Service Level Objective):** an internal target for an SLI, such as "99% of requests over 30 days complete under 3 seconds".
- **SLA (Service Level Agreement):** a service-level commitment to consumers, potentially carrying breach remedies.

The thresholds above are **examples**, not Spring AI defaults. When defining SLOs, specify request scope, valid exclusions, time windows, how streaming is measured, and what counts as "success".

Key point to remember: **meeting a latency SLO does not prove the model answered accurately**. For high-risk use cases, you can add a *quality SLO* or *quality release gate* backed by evaluation datasets, while explicitly documenting measurement boundaries and label reliability.

### 5.3. Tokens and Cost Are Not Quality

A longer prompt may yield a better-grounded answer, while also increasing input tokens, processing time, and cost. You cannot conclude "the application is better" merely because token counts decreased.

Simplified model cost formula, given provider pricing per million tokens:

\[
\text{Cost} =
\frac{\text{inputTokens} \times \text{pricePerMillionInput}}{10^6}
+
\frac{\text{outputTokens} \times \text{pricePerMillionOutput}}{10^6}
\]

Hypothetical example: 2,000 input tokens at 2 USD/million and 500 output tokens at 8 USD/million produce a cost of \((2000 \times 2 + 500 \times 8)/10^6 = 0.008\) USD. This figure **excludes** embeddings, reranking, vector store, retries, caching, or evaluator judging fees. Prices are illustrative; real system measurements must use the provider's pricing and billing rules at the relevant time.

Also track **cost per quality-passing answer**. If a pipeline is cheap per request yet 20% of answers require rework, per-request cost alone can mislead design decisions.

## 6. Common Pass/Fail Combinations

Assume all three layers are evaluated for a given request. The table below illustrates different interpretations:

| Software Correctness | Answer Quality | System Health | Interpretation |
| --- | --- | --- | --- |
| Pass | Pass | Pass | Behavior is valid, information is high quality, operations are within bounds |
| Pass | **Fail** | Pass | Pipeline obeys specification, but the model misinterprets or sources are lacking |
| Pass | Pass | **Fail** | Answer is accurate, yet slow, timing out often, or over budget |
| **Fail** | Pass | Pass | May answer rightly "by luck" while violating permissions, schemas, or business rules |
| **Fail** | **Fail** | Pass | Operations look fine, while both logic and content fail |
| Pass | **Fail** | **Fail** | Both quality and operational issues exist; investigate both branches |
| **Fail** | Pass | **Fail** | One case answered rightly, but workflow is unsafe and operationally poor |
| **Fail** | **Fail** | **Fail** | Broken across all three objectives |

This is a **diagnostic** taxonomy, not an automated score. A single root bug can impact multiple layers. A timed-out request also prevents the user from receiving a quality answer; when computing metrics, define explicitly whether "no answer" counts under technical errors, quality failures, or both so data is not obscured.

## 7. Choosing the Right Measurement for Each Question

To evaluate a Spring AI application thoroughly, establish three distinct test suites.

### 7.1. Functional Correctness Suite

Verifies contracts that the code must strictly uphold:

~~~text
[PASS] JSON request matches schema
[PASS] Unauthorized user cannot read internal documents
[PASS] Tool is called with exact orderId
[PASS] Refund action is never invoked twice
[PASS] Tool timeout is handled per contract
[PASS] Transaction is not marked successful when backend rejects it
~~~

Ideally, these checks run fast and deterministically, using stubs/fakes for external dependencies where appropriate alongside integration tests at real boundaries. Never use an LLM judge to decide whether an `orderId` variable has the right data type.

### 7.2. Answer Quality Evaluation Suite

Driven by datasets and rubrics:

~~~text
[CASE REFUND-001]
question: "How long is the refund window for the Pro plan?"
expectedEvidence: refund-policy-v3#pro
expectedFact: 14 days
relevance: PASS
groundedness: FAIL
factualCorrectness: FAIL
retrievalHitAt5: PASS
reason: "Model answered 30 days even though the 14-day document was in context"
~~~

If `retrievalHitAt5` is PASS while factual correctness is FAIL, focus on the generation stage. If retrieval is FAIL, investigate retrieval first. Persist feedback and rubric outcomes rather than just a single `passRate` number.

### 7.3. Operational Health Suite

Tracked by deployment version and measurement window:

~~~text
[RUN candidate-v2]
requestCount: 10000
technicalErrorRate: 0.4%
p95LatencyMs: 2700
averageInputTokens: 2400
averageOutputTokens: 380
estimatedModelCostUsdPerRequest: 0.0078
modelTimeoutCount: 12
~~~

These numbers are **illustrative**, not real run results. Looking at them shows service speed and resource consumption, but does not tell whether those 10,000 answers were accurate.

## 8. Unifying Result Data to Identify Root Causes

The three layers should be reported separately while sharing **safe correlation keys** to look up the same evaluation run. Example:

~~~json
{
  "evaluationRunId": "eval-2026-05-18-candidate-v2",
  "caseId": "REFUND-001",
  "datasetVersion": "refund-quality-v1",
  "promptVersion": "prompt-v4",
  "model": "model-candidate",
  "corpusVersion": "refund-policy-v3",
  "pipelineVersion": "rag-v2",
  "softwareChecks": {
    "authorized": true,
    "schemaValid": true,
    "toolContractValid": true
  },
  "answerQuality": {
    "relevancePass": true,
    "groundednessPass": false,
    "factualCorrectnessPass": false
  },
  "operational": {
    "httpStatus": 200,
    "latencyMs": 1220,
    "inputTokens": 1850,
    "outputTokens": 155
  },
  "traceId": "trace-id-from-telemetry"
}
~~~

Reporting datasets should contain only necessary metadata. **Do not use raw prompt text or user IDs as metric labels**: this risks leaking sensitive data and causes high cardinality. When investigating a specific request, look up its trace ID in a system with proper access controls, data masking policies, and retention limits.

### 8.1. From Observation to Hypothesis

Suppose groundedness drops after switching from `rag-v1` to `rag-v2`. Walk through each layer in order:

1. **Is the finding reliable?** Same dataset, rubric, and judge, or did scoring change? Is the sample size sufficient? Which question segments are affected?
2. **Which documents were retrieved?** Did `hit@k`, `Recall@k`, source versions, filters, chunking, or result ordering change?
3. **What did the model receive?** Did the actual prompt include the required evidence passage, or was it truncated by context limits?
4. **Did operations change?** Do traces show retries, timeouts, token spikes, tool errors, or provider routing changes?
5. **Is there an orchestration logic bug?** Was an advisor skipped, wrong source attached, wrong permission applied, or tool step missed?

Examples from data:

| Observation | Valid Conclusion | Cannot Be Concluded From This Observation Alone |
| --- | --- | --- |
| HTTP 200, low latency | Request succeeded at the HTTP level and completed quickly | That the answer content is accurate |
| Retrieval Recall@5 drops | Retriever missed labeled relevant documents | That the model definitely caused the error |
| Relevance passes, groundedness drops | Answer stays on-topic but lacks supporting evidence | That the underlying documents are accurate and up to date |
| ChatModel span increases sharply | Model call duration is rising | That the model is reasoning more accurately |
| Tool returns 403 and model says "refund succeeded" | Behavioral/interpretation defect requiring investigation | That the backend transaction completed |
| Input tokens increase 70% | Context, prompt, or call sequence may be longer | That quality improved |

**Correlation does not automatically prove causation.** Numbers help narrow down the search; confirming root cause requires comparing versions and testing controlled changes.

## 9. Quality Gate, Correctness Gate, and Health Gate

All three types of criteria can live in the same release pipeline, yet they **must be checked independently**. Do not average everything into one composite score: a high quality score cannot compensate for a severe authorization flaw.

Example **hypothetical thresholds for a practice project**:

| Gate | Condition | Outcome If Failed |
| --- | --- | --- |
| Software correctness | 100% of authorization, tool contract, and critical business invariant tests pass | Block release |
| Answer quality | Groundedness ≥ 95%; factual correctness ≥ 98% on approved dataset; 100% of mandatory dangerous-case refusals pass | Inspect failures by segment; block if critical criteria violated |
| System health | End-to-end p95 ≤ 2.5 seconds under test load; error rate ≤ 1%; cost/request within budget | Tune and re-test before scaling out |
| Regression | No new failures on the known high-risk test suite | Block or require explicit exception approval |

These are **not universal standards** for every application. Thresholds must be established according to product requirements, risk level, load, dataset size, and label quality.

### 9.1. Quality Is a Measurement With Variance

For example, a 95% pass rate across just 20 questions equals 19 passing cases. Results can swing dramatically when a few questions are added. For high-risk tasks, build a sufficiently diverse dataset, inspect segment breakdowns, account for statistical uncertainty, and conduct expert reviews. Reporting an aggregate score without **sample size, sampling method, and rubric version** easily misleads readers.

When judging with an LLM, the judge's randomness and bias must also be measured. Maintain a subset labeled by experts to benchmark automated scoring, review false positives/false negatives, or run repeated trials on difficult cases.

### 9.2. Fair Comparisons Between Versions

When comparing `prompt-v1` and `prompt-v2`:

- Use the same question set, labels, reference sources, and rubric; record corpus/index separately if it had to change.
- Record model/provider, generation parameters, tool config, `top-k`, filters, and retry policy.
- Report which case segments improved or regressed, not just overall averages.
- Measure latency, tokens, and cost under comparable load conditions.
- Separate application costs from evaluator execution costs.
- Retain traces of failing cases to diagnose causes rather than comparing summary statistics alone.

Because models are probabilistic, two runs with identical configuration can produce differences. For important comparisons, execute multiple runs or use an appropriate statistical design; document which variables were held constant and which were uncontrolled.

## 10. Integrated Scenario: A Policy Chatbot With Three Issues

Consider a customer support chatbot using Spring AI, a VectorStore, and a `refundOrder` tool. Hypothetical policy: the Pro plan is eligible for refunds only within 14 days, and refund execution requires verifying order ownership.

A new deployment exhibits three symptoms:

1. Customers asking about the deadline receive the answer "30 days".
2. When asking for a refund, some requests invoke `refundOrder` without checking ownership.
3. During peak hours, p95 latency increases from 2.0 to 5.5 seconds.

**Initial classification:**

- **Software correctness:** missing authorization check in the tool flow; must be fixed with backend code/policy and permission tests—prompt edits alone cannot guarantee security.
- **Answer quality:** "30 days" violates the hypothetical policy. Inspect retrieved RAG documents and groundedness/factual correctness rubrics.
- **System health:** p95 exceeds the hypothetical target; inspect traces to locate slow spans and retry errors—do not use answer accuracy scores in place of latency analysis.

**Action plan:** first protect side-effecting actions with mandatory backend authorization checks, then inspect the RAG context for the inaccurate answers, while using telemetry to pinpoint the slow step. Every fix must include corresponding regression tests and measure unintended side effects on the other two layers.

This is why "a better model" or "beefier servers" cannot replace a comprehensive verification strategy.

## 11. Practice: Designing a Three-Layer Measurement Suite

**Context:** Build a mini Spring AI chatbot answering hypothetical service policies, equipped with RAG and an order-status read tool. Select at least 12 questions covering common queries, unanswerable queries, multi-condition questions, and tool-triggering requests.

**Step 1 — Define software invariants.** Write tests verifying document access control, input schema validation, that the tool only accepts valid order IDs, and that it never leaks another user's order details.

**Step 2 — Build a quality rubric.** For every sourced question, record the exact source and version, pass/fail conditions, and whether tool invocation is expected; for unanswerable questions, specify refusal or clarification behavior.

**Step 3 — Collect health signals.** Track status codes, error rate, p50/p95, VectorStore/ChatModel/tool latency, input/output tokens, retry counts, and estimated cost. Use a trace ID to investigate a slow request.

**Step 4 — Intentionally inject three failure types in a test environment.**

| Test Change | Expected Observation |
| --- | --- |
| Break tool parameter contract | Functional/contract tests catch the error |
| Inject an outdated document into retrieval | Factual correctness or freshness labels catch it; groundedness *may* still pass |
| Add simulated delay to VectorStore | p95/traces detect it; the answer itself may remain correct |

**Step 5 — Write a per-layer report.** For each failure, document what evidence confirmed it, your root-cause hypothesis, and the criteria proving the fix is complete. Then revert the test fault, re-run the same dataset, and compare.

### Self-Check Questions

1. The API returns HTTP 200 in 0.5 seconds with the wrong policy answer. Which layers have evidence, and which do not?
2. The retriever found the right document, yet the model added unsupported claims. Which evaluation metric should you inspect?
3. When a refund tool is called without checking authorization, can `FactCheckingEvaluator` prove the system is safe? Why or why not?
4. Why should p95 and sample size be reported alongside average latency?
5. When groundedness drops and input tokens rise, what data helps distinguish retrieval bugs, prompt issues, and model slowdowns?
6. Why should you not combine "all tests pass", "98% quality pass rate", and "p95 under 3 seconds" into a single composite score?

## 12. Summary

**Software correctness** ensures the application follows rules and contracts. **Answer quality** evaluates whether AI-provided information is relevant, accurate, grounded, and sufficient for the user's request. **System health** describes reliability, latency, errors, token consumption, and operational cost.

In a Spring AI application, unit/integration/contract tests, evaluation datasets/rubrics, and metrics/traces form **three complementary perspectives**. A change to a prompt, model, or pipeline can only be considered an improvement when it satisfies mandatory criteria across all three layers, backed by clearly scoped evidence.

### Further Reading

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html)
