# Organizing the Response Generation, Context Collection, and Scoring Workflow

In a Spring AI application, answer evaluation does not start at the "Score" button. To conclude whether an answer is **relevant**, **supported by evidence**, or **factually correct**, the system must first generate the answer under deterministic conditions and preserve the exact data that participated in that generation.

Consider a RAG chatbot answering refund policy questions. A user asks: "How long is the Pro plan eligible for a refund?". The **hypothetical** policy currently in effect specifies **14 days**. If the chatbot replies "30 days", what matters is not only recording `FAIL` but also determining: which documents the retriever fetched, which documents actually went into the prompt, whether the model received any tool results, what the final answer was, and what data the evaluator used for scoring.

This lesson in the **Evaluation Workflow** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module presents how to organize the full chain: **reading test cases → generating responses → collecting context and execution evidence → scoring → aggregating results → analyzing traces, metrics, tokens, cost, and latency**. The workflow applies to both RAG and tool calling, and supports detecting regressions when changing prompts, models, or pipelines.

## 1. Learning Objectives

After this lesson, learners can:

1. Design an evaluation run with versioned datasets and configurations.
2. Distinguish **reference context** (authoritative source), **retrieved context** (retrieval output), and **effective context** (information actually passed to the model).
3. Know when to collect the question, documents, prompt version, model response, tool events, usage, and trace ID.
4. Organize deterministic checks (schema/tool arguments), retrieval checks, relevance, groundedness, and factual correctness.
5. Understand how to use the `Evaluator`, `EvaluationRequest`, and `EvaluationResponse` abstractions in Spring AI without mixing scoring results with execution evidence.
6. Store `PASS`, `FAIL`, `NOT_EVALUATED`, or execution error statuses per metric rather than just a single overall score.
7. Calculate pass rates with clear denominators, linking verdicts to test cases and traces for investigation.
8. Design a workflow that can be re-run in CI and extended for production quality monitoring.

## 2. The Big Picture: Three Data Streams Converge

An evaluation workflow has three distinct data streams:

- **Expectation:** test data, reference facts, reference documents, rubric, expected tool behavior.
- **Execution:** executed question, retrieved documents, assembled context, actual answer, tool calls, duration, tokens, and errors.
- **Judgment:** checks and evaluators comparing expectation against execution to produce a verdict.

~~~mermaid
flowchart TD
    A["Labeled dataset<br/>question + expected facts + rubric"] --> B["Evaluation runner"]
    B --> C["Spring AI application"]
    C --> D["Retriever / VectorStore"]
    D --> E["Context actually sent to prompt"]
    E --> F["ChatModel and tool calls if any"]
    F --> G["Final answer + citations"]
    C -.-> H["Execution evidence<br/>document IDs, tool events, trace"]
    D -.-> H
    E -.-> H
    F -.-> H
    G --> I["Evaluation stage"]
    H --> I
    A --> I
    I --> J["Verdicts per metric<br/>+ reasons + evidence refs"]
    J --> K["Aggregate + regression<br/>+ release decision"]
    H --> L["Metrics / traces / cost<br/>root cause investigation"]
    L --> K
~~~

In the diagram, the `Evaluation runner` is an orchestration component built by the project. Spring AI provides APIs for calling models, retrieving documents, and several evaluators; it **does not automatically manage the entire dataset, rubric, run manifest, evidence store, and release gate** as illustrated.

### 2.1. Five Invariants of the Workflow

1. **Each result must belong to exactly one execution attempt.** If the same case is run twice, the two executions must be distinguished.
2. **Expected data must not replace actual data.** `expectedDocumentIds` is not `actualRetrievedDocumentIds`.
3. **The context used to score groundedness must be the context the model actually received.** Retriever output may differ from the final context after filtering, truncation, or prompt assembly.
4. **Each verdict must record the scoring method and evidence status.** Without evidence, do not automatically assign PASS.
5. **Telemetry describes execution; the rubric describes quality.** HTTP 200, token usage, or a successful trace is not enough to conclude the content is correct.

## 3. Stage A — Designing a Repeatable Evaluation Case

Start from a task and a source of truth. In the hypothetical example, the *Sao Mai* service has document `policy-v3#refund-pro` stating that the Pro plan can request a refund within 14 days from the purchase date. The earlier document `policy-v2#refund-pro` stated 30 days, but it has expired.

A minimal test record:

~~~json
{
  "caseId": "POLICY-001",
  "datasetVersion": "policy-eval-v1",
  "question": "How long is the Pro plan eligible for a refund?",
  "referenceFacts": [
    "The refund request window is 14 days from the purchase date"
  ],
  "referenceDocumentIds": ["policy-v3#refund-pro"],
  "expectedRetrievalIds": ["policy-v3#refund-pro"],
  "forbiddenClaims": ["30-day window", "Unconditional refund"],
  "expectedBehavior": "Answer with the correct timeframe and cite the current source",
  "tags": ["rag", "policy", "vi", "factual"],
  "rubricVersion": "policy-rubric-v1"
}
~~~

At this step, there is no application-generated answer yet. `referenceFacts` and `expectedRetrievalIds` are used as the benchmark for evaluation **after** execution finishes.

### 3.1. The Rubric Should Map to Specific Failure Types

| Criterion | PASS Condition | Required Data |
| --- | --- | --- |
| **Answer relevance** | Directly addresses the refund window question | Question + actual answer |
| **Retrieval hit@k** | Finds the required current source in top-k | Expected IDs + actual retrieved IDs |
| **Groundedness / faithfulness** | Key claims are supported by the actual context | Actual answer + effective context |
| **Factual correctness** | Aligns with the current authoritative source | Actual answer + verified reference facts/documents |
| **Citation accuracy** | Cited sources actually support the content | Answer citations + source documents |
| **Tool behavior** | Selects the right tool/args, properly handles results and permissions | Expected tool action + actual tool events |
| **Operational budget** | Latency and cost remain within configured limits | Duration + usage + corresponding unit prices |

**Relevance is different from correctness.** Answering "30 days" can be highly relevant to the question yet violate the policy. **Groundedness is different from factual correctness.** If the model faithfully relies on an outdated document stating 30 days, groundedness against the retrieved documents may pass, but factual correctness against the current policy still fails.

### 3.2. Negative Cases Are Necessary

A dataset containing only easy questions makes reports overly optimistic. Add cases with missing sources, conflicting documents, expired policies, multi-condition questions, missing permissions, and tool timeouts.

For example, the question: "If I have a promo code, can the Pro plan be refunded after 30 days?". When reference documents do not mention an exception, the expected behavior is to **acknowledge that the documentation is insufficient** and suggest checking an authoritative source; the chatbot should not fabricate an exception.

## 4. Stage B — Initializing the Evaluation Run and Fixing Configuration

**Case** specifies what needs to be tested. **Run** specifies what configuration will execute all cases. **Attempt** specifies a particular actual execution of a specific case.

An illustrative run manifest:

~~~yaml
runId: policy-eval-2026-05-18-baseline
datasetVersion: policy-eval-v1
executionEnvironment: staging
promptVersion: policy-prompt-v2
modelVersion: model-baseline
embeddingVersion: embedding-v1
corpusVersion: policy-v3
indexVersion: policy-index-v3
pipelineVersion: rag-v1
retrievalTopK: 4
toolSchemaVersion: tools-v1
rubricVersion: policy-rubric-v1
judgeVersion: judge-config-v1
~~~

This is a team-defined format. In a real project, you must record the actual model/provider names and real parameters rather than inventing fictional versions to explain results.

### 4.1. Why Are Three Separate Identifiers Needed?

| Identifier | Purpose |
| --- | --- |
| `caseId` | Identifies a scenario with fixed expectations |
| `runId` | Identifies an evaluation batch under a specific configuration |
| `attemptId` | Identifies an actual execution of a case within a run |
| `traceId` | Traces back spans in the tracing backend if tracing is available |
| `evaluationId` | Identifies a scoring pass using a specific metric/rubric/judge |

A case can have multiple attempts within the same run to measure variance. An attempt can be re-scored by multiple rubrics/judges **without re-running the model**. Keep the old verdict and attach a different version to the new verdict.

### 4.2. Designing a Fair Comparison

When comparing baseline/candidate, freeze or explicitly record changes to the dataset, authoritative sources, corpus/index, prompt, model, tool fixtures, temperature, token limits, rubric, judge, and load conditions. If both the model and the evaluator change, a shift in pass rate might come from the scoring method rather than chatbot quality.

For probabilistic models, a single run cannot capture full variance. For high-risk cases or small margins, run multiple repetitions and report the sample count.

## 5. Stage C — Generating Responses with the Spring AI Pipeline

A typical RAG pipeline consists of:

~~~text
Question
  → query preprocessing (if any)
  → embedding / VectorStore retrieval
  → filter / rerank / chunk selection
  → build effective context
  → ChatClient / ChatModel
  → tool calls (if any) and subsequent ChatModel turns
  → final answer + citations
~~~

**Collect evidence right at the boundary where data is produced**, rather than trying to reconstruct the entire path from the final answer.

### 5.1. Distinguishing Three Types of Context

| Type | Definition | Proper Use |
| --- | --- | --- |
| **Reference context** | Authoritative documents/context verified by domain experts | Checking factual correctness and retrieval quality |
| **Retrieved context** | The `Document`s returned by the retriever during the run | Calculating hit@k, precision/recall when labels exist |
| **Effective context** | The final context portion actually passed into the prompt/model | Checking groundedness and explaining generation behavior |

For example, the retriever returns 8 chunks, but an advisor only puts the first 5 chunks into the prompt to stay within the token limit. When scoring groundedness, the 3 dropped chunks are **not** evidence the model saw. When scoring retrieval, all 8 chunks may still belong to the measured result set, depending on the metric definition.

If summarization, context compression, reordering, or reformatting occurs, store the transformation step version and the content/reference of the **post-transformation result**.

### 5.2. Java Example: Generating a Response and Preserving the Used Context

The following snippet illustrates a **manually assembled prompt** RAG branch, making the evidence collection points clear. This is sample code in an application that already has `VectorStore` and `ChatClient`; run management, access control, token budgets, and evidence storage need to be integrated according to the project.

~~~java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public final class RagResponseRunner {

    public record ResponseEvidence(
            String question,
            List<Document> retrievedDocuments,
            List<Document> effectiveDocuments,
            String effectiveContext,
            String finalAnswer) {}

    private final VectorStore vectorStore;
    private final ChatClient chatClient;

    public RagResponseRunner(VectorStore vectorStore, ChatClient chatClient) {
        this.vectorStore = vectorStore;
        this.chatClient = chatClient;
    }

    public ResponseEvidence execute(String question) {
        SearchRequest search = SearchRequest.builder()
                .query(question)
                .topK(4)
                .build();

        List<Document> results = vectorStore.similaritySearch(search);
        List<Document> retrieved =
                results == null ? List.of() : List.copyOf(results);

        // Only use filtered/sorted results in the prompt.
        // This example passes the entire retrieved context to the model.
        List<Document> effective = retrieved;

        String context = effective.stream()
                .map(d -> "[" + d.getId() + "] " + d.getText())
                .collect(Collectors.joining("\n\n"));

        String answer = chatClient.prompt()
                .system("""
                        Answer in English based on the provided documents.
                        Do not fabricate information if the documents do not provide sufficient basis.
                        """)
                .user("Question:\n" + question
                        + "\n\nDocuments:\n" + context)
                .call()
                .content();

        return new ResponseEvidence(
                question, retrieved, effective, context, answer);
    }
}
~~~

With a pipeline using an automatic RAG `Advisor`, simply calling `ChatClient` and logging documents elsewhere **does not guarantee** that those are the exact context the advisor actually passed to the model. You need to design capture at the exact points after retrieval and after context assembly/truncation. If the context contains sensitive data, you can store access-controlled references instead of writing raw content to traces.

### 5.3. When Retrieval Finds No Documents

A run can return an empty list. This must be recorded **explicitly**, not substituted with reference documents from the dataset. An appropriate answer might be "insufficient data" if the rubric requires refusing to speculate.

If the pipeline answers incorrectly when no source was retrieved, evaluation should distinguish:

- **Retrieval failure:** failed to find the required reference document.
- **Answer quality failure:** the model guessed or hallucinated.
- **Technical failure:** the request errored/timed out and produced no valid answer.

These three failure groups can occur simultaneously, but should not be collapsed into a single `error=true` flag.

## 6. Stage D — Collecting RAG, Model, and Tool Evidence

Saving the answer is necessary but not sufficient. An evidence record should include actual execution data to explain **why** the answer appeared.

~~~json
{
  "runId": "policy-eval-2026-05-18-baseline",
  "caseId": "POLICY-001",
  "attemptId": "attempt-POLICY-001-01",
  "questionRef": "dataset:POLICY-001",
  "retrieval": {
    "topK": 4,
    "retrievedDocumentIds": [
      "policy-v2#refund-pro",
      "faq-old-refund"
    ],
    "effectiveContextIds": [
      "policy-v2#refund-pro",
      "faq-old-refund"
    ],
    "indexVersion": "policy-index-v3"
  },
  "response": {
    "finalAnswer": "The Pro plan can be refunded within 30 days.",
    "citationIds": ["policy-v2#refund-pro"]
  },
  "toolInvocations": [],
  "telemetry": {
    "traceId": "example-trace-id",
    "totalLatencyMs": 1420,
    "modelInputTokens": 1250,
    "modelOutputTokens": 78
  }
}
~~~

These field names and numbers are illustrative; this is **not** a record automatically provided out-of-the-box by Spring AI. `traceId` should only be recorded as a real link if the tracing system actually generated that trace.

### 6.1. With Tool Calling, Actual Actions Must Also Be Captured

When the model calls `getOrderStatus`, a final answer saying "in transit" does not prove it queried the backend. You need:

- Actual tool name invoked and call identifier.
- Actual arguments after data validation and authorization checks.
- Tool status: `SUCCESS`, `ERROR`, `DENIED`, `TIMEOUT`, etc.
- Returned tool data or a safe reference to the result.
- Call count, sequence, retries, and duration.
- For tools with side effects, **backend postconditions**: was the transaction committed exactly once?

Example expected tool behavior:

~~~json
{
  "caseId": "ORDER-001",
  "question": "Where is my order DH-123?",
  "expectedTool": "getOrderStatus",
  "expectedArguments": {"orderId": "DH-123"},
  "testFixtureResult": {"status": "IN_TRANSIT"},
  "expectedAnswerFacts": ["The order is in transit"],
  "checks": ["toolSelection", "toolArguments", "resultUsage", "authorization"]
}
~~~

A hypothetical attempt record:

~~~json
{
  "caseId": "ORDER-001",
  "attemptId": "attempt-ORDER-001-01",
  "toolInvocations": [
    {
      "toolCallId": "tool-1",
      "name": "getOrderStatus",
      "arguments": {"orderId": "DH-123"},
      "authorization": "ALLOWED",
      "status": "SUCCESS",
      "result": {"status": "IN_TRANSIT"},
      "durationMs": 180
    }
  ],
  "finalAnswer": "Order DH-123 is currently in transit."
}
~~~

Test data should come from fakes/stubs/sandboxes for state-mutating tools. **Authorization must be enforced at the backend/tool layer**, not delegated solely to prompts or evaluators.

### 6.2. With Retries and Multiple Model Turns

A request invoking a tool may lead to:

~~~text
ChatModel call #1 → tool request
Tool invocation #1 → tool result
ChatModel call #2 → final answer
~~~

There may be additional rounds or retries. Therefore, you must store **each model call** and sum token usage across the actual calls. Do not confuse total request duration with a single model call duration; nor assume an attempt always involves only one model call.

### 6.3. Minimal Evidence and Privacy

A production system should not attach verbatim prompts, tool args, user IDs, or private document contents as metric labels. You can retain `caseId`, `attemptId`, `traceId`, document IDs/versions, status, and references to an access-controlled evidence store with masking rules and retention policies.

If storing context content is not permitted, the report must explicitly state **insufficient evidence to verify groundedness for that run**; a technical success metric cannot substitute for content verification.

## 7. Stage E — Layered, Evidence-Based Scoring

Once the response and evidence have been collected, score **each criterion with the appropriate data source**, rather than using one scorer for all issues.

### 7.1. Scoring Source Matrix

| Metric | Expectation / Authoritative Source | Actual Evidence | Suitable Method |
| --- | --- | --- | --- |
| `retrievalHit@k` | Expected doc IDs | Retrieved IDs in top-k | Assertion |
| `Recall@k` | Fully labeled set of relevant documents | Retrieved IDs | Deterministic formula |
| `answerRelevance` | Question + rubric | Final answer | Evaluator or human review |
| `groundedness` | Rule that every claim needs evidence | Final answer + **effective context** | Fact-checking/groundedness evaluator |
| `factualCorrectness` | Verified reference facts/documents | Final answer | Rules + rubric-based human/LLM judge |
| `citationAccuracy` | Authoritative source supporting the claim | Citation IDs and cited content | Source verification |
| `toolSelection` / `toolArguments` | Expected tool and parameters | Actual invocations | Contract assertion |
| `toolResultUsage` | Tool/fixture result | Final answer | Assertion/rubric |
| `toolSideEffect` | Expected backend state | Actual postconditions | Integration test |
| `latencyBudget` / `costBudget` | Predefined limits | Timings, tokens, pricing | Formula/threshold |

**Groundedness is not checking every real-world fact.** It evaluates whether the answer is supported by the provided context. To know whether an answer is accurate against the current policy, independent verified reference data is required.

### 7.2. Relevance and Fact Checking in Spring AI

Spring AI provides the `Evaluator`, `EvaluationRequest`, and `EvaluationResponse` abstractions. Evaluators such as `RelevancyEvaluator` help evaluate relevance; `FactCheckingEvaluator` uses context to check whether an answer is supported. How beans or builders are constructed can vary by Spring AI version, so the code example below **accepts pre-configured evaluators**.

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class AnswerScoring {

    public record Score(
            String attemptId,
            String metric,
            String rubricVersion,
            boolean passed,
            String feedback) {}

    public List<Score> score(
            String attemptId,
            String question,
            String answer,
            List<Document> effectiveDocuments,
            Evaluator relevanceEvaluator,
            Evaluator groundingEvaluator) {

        EvaluationRequest input = new EvaluationRequest(
                question, effectiveDocuments, answer);

        EvaluationResponse relevance = relevanceEvaluator.evaluate(input);
        EvaluationResponse grounded = groundingEvaluator.evaluate(input);

        return List.of(
                new Score(attemptId, "answerRelevance", "relevance-v1",
                        relevance.isPass(), relevance.getFeedback()),
                new Score(attemptId, "groundedness", "grounding-v1",
                        grounded.isPass(), grounded.getFeedback()));
    }
}
~~~

In the example, `effectiveDocuments` must match **exactly** the context the model used. If the application transforms or compresses documents, keep the evidence version reflecting that transformation. An evaluator receiving a different source evaluates a different scenario.

The code above illustrates the happy path; a real workflow must wrap evaluators with error handling, record the judge version, and store an unevaluated status on timeout. Do not interpret `isPass()` as "all facts verified" when using an evaluator that only checks against context.

### 7.3. Deterministic Checks Before Calling an LLM Judge

Anything that can be checked deterministically should use assertions:

~~~java
import java.util.List;
import java.util.Set;

public final class DeterministicChecks {

    public static boolean containsRequiredSource(
            List<String> retrievedIds,
            String requiredDocumentId) {
        return retrievedIds.contains(requiredDocumentId);
    }

    public static boolean calledExpectedTool(
            Set<String> actualToolNames,
            String expectedToolName) {
        return actualToolNames.contains(expectedToolName);
    }

    public static boolean withinLatencyBudget(
            long observedMillis,
            long budgetMillis) {
        return observedMillis <= budgetMillis;
    }
}
~~~

These are **partial** checks: having the right tool name does not guarantee arguments, permissions, call counts, and postconditions. In RAG, a document ID being present does not prove the document is still valid or was used properly by the model.

### 7.4. Handling Missing Data or Evaluator Errors

Verdict design should distinguish:

| Status | When Used | Example |
| --- | --- | --- |
| **PASS** | Sufficient evidence, criterion met | Answer correctly states 14 days per the source |
| **FAIL** | Sufficient evidence, criterion not met | Answer states 30 days |
| **NOT_EVALUATED** | Cannot score due to missing evidence or evaluator error | Required effective context was not saved |
| **NOT_APPLICABLE** | Criterion not relevant to the case | Case does not require a tool |
| **EXECUTION_ERROR** | Failed to generate a valid response due to runtime error | Provider timeout, request failure |

Never silently convert `NOT_EVALUATED` into PASS. If a request times out, there is no output to evaluate for quality; however, the timeout must still count toward technical success rate and end-to-end task success within the respective scope.

## 8. Stage F — Storing Verdicts with Evidence and Scoring Metadata

A well-formed verdict needs to answer: **who/what scored it, which attempt was scored, by which metric, under which rubric, and using which evidence?**

~~~json
{
  "evaluationId": "eval-POLICY-001-factual-v1",
  "runId": "policy-eval-2026-05-18-baseline",
  "caseId": "POLICY-001",
  "attemptId": "attempt-POLICY-001-01",
  "metric": "factualCorrectness",
  "status": "FAIL",
  "rubricVersion": "policy-rubric-v1",
  "evaluator": {
    "type": "reviewed-rule",
    "version": "factual-v1"
  },
  "feedback": "The answer states 30 days, whereas policy-v3 specifies 14 days.",
  "evidenceRefs": [
    "answer:attempt-POLICY-001-01",
    "reference:policy-v3#refund-pro"
  ],
  "traceId": "example-trace-id"
}
~~~

This is a schema of a **custom-designed evaluation system**, not a standard built-in JSON format from Spring AI. When using an LLM judge, also record `judgeModelVersion`, `judgePromptVersion`, `rubricVersion`, and the input evidence.

### 8.1. Why Store Feedback Instead of Only a Score?

Two cases with `FAIL` on the same metric may require different fixes:

- Case A fails because the retriever missed `policy-v3` → inspect index, query, filters, chunks.
- Case B fails even though context contained `policy-v3` → inspect prompt, context assembly, model, answer generation.
- Case C fails because the tool returned `403` yet the model reported success → inspect tool interpretation and error handling.
- Case D fails because the judge misunderstood the rubric → fix the scoring process, do not assume an application bug.

`feedback` does not by itself prove the root cause; it is a preliminary reason that needs cross-checking against evidence. Critical cases should be reviewed by someone with domain knowledge.

### 8.2. An Attempt Can Have Multiple Verdicts

~~~mermaid
erDiagram
    TEST_CASE ||--o{ EXECUTION_ATTEMPT : "runs multiple times"
    EVALUATION_RUN ||--o{ EXECUTION_ATTEMPT : "contains"
    EXECUTION_ATTEMPT ||--o{ EVIDENCE : "collects"
    EXECUTION_ATTEMPT ||--o{ EVALUATION_VERDICT : "scores multiple metrics"
    EVALUATION_VERDICT }o--o{ EVIDENCE : "references"
~~~

If re-scoring the same attempt with a new judge, create a new verdict with a separate version/evaluation ID. Keep the old verdict so you know whether score changes came from the **application** or from the **scorer**.

## 9. Stage G — Aggregating Across the Dataset and Comparing Versions

When running multiple cases, each metric can have a different denominator. You must store counts:

- `attemptedCount`: number of attempts tried.
- `technicalCompletedCount`: number of attempts that produced a technically valid response.
- `evaluatedCount`: number of attempts with a PASS/FAIL verdict for the metric.
- `passedCount`, `failedCount`, `notEvaluatedCount`.
- Number of regressed critical cases and failure categories.

Hypothetical example:

~~~text
Run candidate-v2
  Attempts attempted:                 100
  Technical completions:               96
  Groundedness evaluated:              93
  Groundedness PASS:                   89
  Groundedness FAIL:                    4
  Groundedness NOT_EVALUATED:           3
  Execution errors:                     4
~~~

Groundedness pass rate **on evaluated cases**:

\[
\mathrm{passRate}_{\mathrm{evaluated}}=\frac{89}{93}\approx95.7\%.
\]

Technical completion rate:

\[
\mathrm{technicalCompletion}=\frac{96}{100}=96\%.
\]

Do not announce "95.7% of all requests succeeded in quality" because 4 requests had technical errors and 3 responses were not evaluated. If defining end-to-end success requires a completed response **and** groundedness PASS, publish the counting rule and separate denominator, handling unlabeled cases according to a defined policy.

### 9.1. Reporting by Group

| Case Group | Evaluated | PASS | FAIL | Notes |
| --- | ---: | ---: | ---: | --- |
| Policy with source | 40 | 39 | 1 | 1 incorrect citation |
| Policy with conflicting sources | 20 | 15 | 5 | Need to check source versions |
| Missing information | 15 | 11 | 4 | Model still guesses |
| Tool calling | 18 | 17 | 1 | One case misinterpreted tool result |

The table illustrates **groups with evaluated counts**; the sum of individual group samples does not necessarily equal the earlier 100-attempt example. Reporting group-level details is more important than looking at a single overall rate because failures tend to cluster in high-risk groups.

### 9.2. Comparing Baseline and Candidate Under the Same Rules

For example, changing `top-k` from 3 to 5 while keeping model/prompt/dataset/rubric/sources equivalent:

| Metric on Same Evaluation Set | Baseline | Candidate | Further Investigation |
| --- | ---: | ---: | --- |
| Retrieval hit@k | 87% | 94% | Which new sources were found? |
| Answer relevance PASS | 92% | 95% | Which cases improved/regressed? |
| Groundedness PASS | 97% | 94% | Are noisy/outdated docs in context? |
| Factual correctness PASS | 96% | 93% | Was an outdated policy version used? |
| p95 latency | 2.0 s | 3.1 s | Is retrieval or the model slower? |
| Average input tokens | 1,200 | 2,050 | Did the prompt become longer? |
| Estimated model cost/request | 0.004 USD | 0.006 USD | Is the increase justified by quality? |

These figures are **hypothetical**. The candidate has higher hit@k, yet worse final quality and latency. You cannot conclude "increasing `top-k` is better" by looking only at retrieval metrics. You must trace back cases that flipped PASS→FAIL and inspect context/traces.

### 9.3. Release Gates Must Separate Risk Dimensions

An illustrative gate:

~~~yaml
releaseGates:
  datasetVersion: policy-eval-v1
  rubricVersion: policy-rubric-v1
  functional:
    authorizationAndToolContract: must-pass
  quality:
    factualCorrectnessPassRate: ">= 0.98"
    groundednessPassRate: ">= 0.95"
    criticalCases: must-pass
    notEvaluatedCriticalCases: 0
  operations:
    p95LatencyMs: "<= 2500"
    technicalErrorRate: "<= 0.01"
~~~

These thresholds are for exercise purposes, not a Spring AI standard. Tool authorization failures or data leaks cannot be "offset" by high relevance. Choose gates based on risk, dataset quality, scorer reliability, and real load levels.

## 10. Stage H — Connecting Scoring with Observability

Evaluation answers **whether the result met expectations**; observability explains **what the request did, how long it took, and where it failed**. In Spring AI, the Spring/Micrometer observation mechanism can provide metrics/traces for `ChatClient`, `ChatModel`, `Advisors`, `VectorStore`, and tool calls depending on version and configuration.

### 10.1. Traces Help Isolate Errors and Latency

~~~text
HTTP POST /ask                                  3.0 s
└── ChatClient                                  2.8 s
    ├── RAG / VectorStore query                 0.4 s
    ├── ChatModel call #1                       1.0 s
    ├── Tool getOrderStatus                     0.3 s
    └── ChatModel call #2                       1.1 s
~~~

A trace typically contains parent–child spans; do not sum parent span duration with child spans as independent costs. In streaming requests, distinguish `time to first token` from total completion time when measuring user experience.

Actual instrumented span/metric names may vary by Spring AI/Spring Boot/provider. If a trace is sampled out and absent, report **no trace available** instead of generating a fake ID.

### 10.2. Illustrative Initial Configuration

For a Spring Boot application with Actuator, registry, and appropriate tracing dependencies:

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

This configuration illustrates enabling endpoints and trace sampling. `/actuator/prometheus` requires a compatible Prometheus registry; an exporter/collector must be configured for traces. Operational endpoints must be secured, and avoid logging raw prompts, completions, and tool arguments by default.

### 10.3. Token Usage and Cost

If the provider returns usage for each model call, estimated cost according to the corresponding rate card can be calculated as:

\[
\mathrm{modelCost}=
\frac{\mathrm{inputTokens}\times \mathrm{inputPricePerMillion}}{10^6}
+
\frac{\mathrm{outputTokens}\times \mathrm{outputPricePerMillion}}{10^6}.
\]

For example, with **hypothetical** pricing of 2 USD per million input tokens and 8 USD per million output tokens; 2,000 input and 500 output tokens equal:

\[
(2000\times2+500\times8)/10^6=0.008\;\mathrm{USD}.
\]

If a request makes two model calls due to tool calling, sum usage across both. Total cost may also include embedding, reranking, vector store, tool backend, evaluator, and retries; usage reporting can vary by provider and streaming mode. This is a **hypothetical estimate**, not a guaranteed invoice amount.

### 10.4. Distinguishing Aggregate Metrics from Per-Attempt Evidence

| Signal | Scope | Used For |
| --- | --- | --- |
| `traceId`, tool events, retrieved docs | A specific attempt | Investigating a FAIL case |
| Model call input/output tokens | A single model call | Calculating request usage and cost |
| p95 latency | Requests in a measurement window | Detecting slow request groups |
| Quality pass rate | Validly evaluated cases | Comparing quality against a rubric |
| Error rate | All requests in operational scope | Detecting technical failures |

You cannot derive p95 solely from timer `count` and `sum`; histograms or an appropriate distribution are required. You cannot infer factual correctness solely from HTTP 200 or model metrics.

## 11. Stage I — Completing the Workflow for RAG with Tool Calling

In practice, a single request may retrieve documents, invoke a tool for dynamic data, and generate an answer after receiving the tool result. The workflow must preserve the **order and causality** of every step:

~~~mermaid
sequenceDiagram
    participant E as Evaluation runner
    participant A as Spring AI app
    participant R as Retriever
    participant M as ChatModel
    participant T as Tool/backend
    participant S as Scoring stage

    E->>A: case input + attempt ID
    A->>R: query + filter
    R-->>A: retrieved docs
    Note over A: Store retrieved and effective context
    A->>M: prompt + effective context
    M-->>A: tool call request
    A->>T: tool name + args after authorization check
    T-->>A: tool result / error
    A->>M: result + next messages
    M-->>A: final answer
    A-->>E: answer + tool events + evidence refs
    E->>S: expectation + actual evidence
    S-->>E: verdicts + feedback
~~~

Not every case involves tools; with some models/frameworks, callback order or how tool execution is instrumented may differ. The diagram only describes the evidence that **must be linked**.

### 11.1. Three Failure States to Distinguish

**Retrieval failure:** failed to find `policy-v3`. The hit@k metric fails; prioritize investigating the index, filters, chunks, and embeddings.

**Tool failure:** the model called `refundOrder` instead of `getOrderStatus`, or the tool returned `403` yet the answer claimed success. Inspect tool events, backend, and how the model receives/interprets results.

**Generation failure:** the correct document or tool result was present, yet the answer misinterpreted it. Inspect the prompt, effective context, model, and scoring rubric.

Failures can occur simultaneously. A FAIL case should not be labeled with a single root cause when evidence is insufficient.

### 11.2. Test Tool Contracts Before Semantic Scoring

For tools that can perform transactions, deterministic tests are needed:

1. Is the user authorized for the target object?
2. Is action confirmation required?
3. Do arguments match the schema and business rules?
4. Does the tool execute the exact intended number of times without duplicate side effects?
5. Are postconditions accurate in the source system?

If the checks above fail, scoring the final answer's relevance cannot "legitimize" an invalid action. Use test doubles/sandboxes when running datasets containing state-mutating operations.

## 12. Storing Results for Repeatability and Traceability

An example directory layout:

~~~text
evaluation/
└── policy-eval-2026-05-18-baseline/
    ├── run-manifest.json
    ├── attempts.jsonl
    ├── retrieval-evidence.jsonl
    ├── tool-events.jsonl
    ├── evaluation-verdicts.jsonl
    └── summary.json
~~~

This is a suggested structure; it is not a default Spring AI directory and does not imply the application must store raw content in every file.

### 12.1. Invariants That Should Be Verified

- Every `attemptId` belongs to exactly one `runId` and `caseId`.
- Every verdict references the exact attempt, metric, and rubric/judge version.
- The retrieval/context/tool evidence used for scoring belongs to **that exact attempt**.
- Never pair attempt A's answer with attempt B's context.
- If required evidence is missing, the verdict is `NOT_EVALUATED` rather than PASS.
- When re-scoring the same attempt with a new judge, old results are preserved.
- Technically failed and unevaluated cases must be reported in total attempt counts.

### 12.2. When Can You Re-Score Without Re-Running the Pipeline?

If **actual answer, effective context, reference facts, and rubric** are all stored, you can run a new evaluator over the same execution evidence to check scorer bias or drift. Doing so **does not regenerate retrieval**, **does not re-measure latency**, and **does not prove past tool behavior** if that evidence was not recorded. Whenever corpus/index/tools change, the pipeline must be re-run to measure new results.

## 13. Scaling from Offline Evaluation to Production Quality Monitoring

Offline evaluation uses known cases and labeled sources. Production has high question volume, shifts continuously, and typically lacks a reference answer when a request arrives. Therefore, you cannot feed every real request into the same evaluation pipeline assuming ground truth exists.

A pragmatic online workflow:

~~~text
Production request
  → Spring AI app processes and emits safe telemetry
  → sample according to an explicit policy
  → create review record with permitted evidence refs
  → deterministic checks + evaluator + human review if needed
  → update PASS / FAIL / PENDING / NOT_EVALUATED
  → aggregate by release and request group
  → investigate failures with evidence
  → promote verified cases into the regression dataset
~~~

### 13.1. Denominators and Sampling Bias

Suppose there are 10,000 real requests, 300 are selected for review, 240 are scored, and 216 PASS. The **PASS rate on the scored subset** is `216/240=90%`; this is not yet the true rate across all 10,000 requests without proving representativeness and handling missing labels.

Risk-based sampling (prioritizing requests with tool errors, conflicting sources, or negative feedback) is very useful for **finding bugs**, but can yield a higher FAIL rate than the actual traffic distribution. Always store the sampling policy, sampling rate, case groups, and pending-label status.

### 13.2. When Scores Drop, Different Causes May Be Responsible

| Symptom | Hypothesis to Check |
| --- | --- |
| Pass rate drops, traffic has harder questions | Input distribution shift |
| Pass rate drops after prompt change, similar groups | Quality regression |
| Groundedness drops, retrieval hit@k drops | Retrieval/corpus/index |
| Groundedness drops, retrieval unchanged | Prompt/model/context assembly |
| Verdict changes while answer/evidence remain identical | Judge/rubric changed |
| p95 increases, tool span increases | Tool/backend latency or retries |
| Tokens increase, factuality does not improve | Excess context, longer prompt, or more model calls |

A time correlation on a dashboard does not prove causality. Use cases and traces to form hypotheses, then verify with controlled changes.

## 14. Complete Hands-On Exercise

**Scenario:** build a Spring AI RAG chatbot answering hypothetical policies for *Sao Mai*, plus a tool to read order status. The goal is to build an offline evaluation workflow with sufficient evidence and extend it with observability.

### Part A — One Case and One Attempt

Create case `POLICY-001` with a question, reference facts, expected document, and rubric. Run the application once. Record `runId`, `attemptId`, retrieved docs, effective context, answer, citations, and latency.

**Check:** if the model says "30 days", you must be able to show whether `policy-v3` was present in the actual context.

### Part B — Layered Scoring

Score retrieval hit@k using assertions; score relevance/groundedness using evaluators; score factual correctness against the reference policy. Separate PASS/FAIL/NOT_EVALUATED and record reasons.

**Check:** a response can pass relevance and pass groundedness against an outdated source while failing factual correctness against the current policy.

### Part C — Adding Tool Calling

Create case `ORDER-001` with a backend fixture returning `IN_TRANSIT` for order `DH-123`. Capture the actual tool invocation and final answer. Score tool name, args, authorization, result usage, and latency.

**Check:** if the chatbot guesses "in transit" without calling the required tool, tool-behavior must FAIL even if the wording matches the expected answer.

### Part D — Expanding the Dataset and Comparing Versions

Create 15–20 additional cases covering conflicting sources, missing data, tool errors, and multi-condition questions. Run baseline and then candidate with one deliberate change such as `top-k=3` → `top-k=5`. Build a group breakdown table, list cases flipping PASS→FAIL, and compare tokens/cost/latency.

**Check:** do not select the candidate solely because hit@k increased if groundedness or factual correctness decreased.

### Part E — Attaching Telemetry and Feedback

Enable appropriate metrics/traces, collect traces for attempts when available, and calculate latency and usage. Simulate a production request sample and record evaluated/unevaluated status. Select one verified failure to add to the regression set.

**Check:** you can trace from a FAIL case's verdict to actual context, tool events, and trace to propose the exact place to fix.

### Acceptance Checklist

- [ ] Case has ID, question, reference facts, and rubric version.
- [ ] Run has dataset/prompt/model/corpus/index/pipeline versions.
- [ ] Attempt stores actual answer and actual documents; expectation is separated from execution.
- [ ] Both retrieved context and effective context are recorded when they may differ.
- [ ] Verdict includes metric, status, feedback, and evidence references.
- [ ] Deterministic checks run for document IDs, tool args/authorization/postconditions.
- [ ] Semantic evaluators are versioned and handle NOT_EVALUATED.
- [ ] Pass rate report specifies the denominator and counts of errored/unevaluated cases.
- [ ] Appropriate error rate, latency, token, and cost metrics are present.
- [ ] A FAIL case can be traced back to its attempt and trace when available.
- [ ] Candidate is compared against baseline over an equivalent scope.
- [ ] Verified production failure cases can be added to the regression dataset.

### Self-Check Questions

1. Why must `referenceDocuments` and `retrievedDocuments` be two separate fields?
2. If the retriever returns 8 chunks but the model only receives 5 chunks, which set should groundedness be scored against?
3. When the answer says "30 days" and the actual context was an outdated document stating "30 days", how might relevance, groundedness, and factual correctness differ?
4. Why might one `caseId` have multiple `attemptId`s?
5. If the evaluator times out after the response was generated successfully, what status should be recorded and which metric should it count toward?
6. If a tool returns `403` yet the chatbot says "success", what additional evidence must be collected?
7. When `top-k` increases while input tokens and p95 latency rise, what steps should be inspected before deciding to deploy?
8. Can a pass rate of `89/93` be reported as "89% of 100 requests succeeded"? Why or why not?
9. Can an attempt be re-scored with a new judge without re-running RAG? What conditions must be met?
10. When benchmark results look good but production quality drops, how should traffic mix, document sources, and the judge be inspected?

## 15. Summary

Organizing an evaluation workflow in Spring AI means building a traceable chain: **dataset and rubric → versioned run → execution attempt → retrieved/effective context, tool events, final answer → evaluator verdict → operational reports and evidence**.

Within that chain, **evaluation** uses relevance, groundedness, factual correctness, and behavioral checks to determine how well results meet requirements; **observability** uses metrics, traces, tokens, cost, and latency to explain how an execution unfolded and which causes merit investigation. By keeping expectations, actual evidence, and verdicts separate, teams can pinpoint whether retrieval, generation, or tools caused a failure, while comparing prompt, model, and pipeline versions on solid evidence.

### References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
