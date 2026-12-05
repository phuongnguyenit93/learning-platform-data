# Relationships Between Test Data, Evaluation Results, and Execution Evidence

In a Spring AI application, a report stating "92% of answers passed" is only useful when you know **what was asked, what was expected, what the application actually did, and what evidence supported the pass/fail verdict**. If any link in that chain is missing, the team can easily misdiagnose root causes, optimize the wrong step, or publish unverifiable scores.

Suppose a policy lookup chatbot is asked: "How long is the refund window for the Pro plan?". The dataset specifies the correct answer is **14 days** according to the active policy version. Yet the chatbot answers **30 days**. A report showing only `FAIL` does not tell you what to fix. Once you also capture the RAG documents actually retrieved, prompt version, model version, tool calls, trace, and judge output, you can distinguish **missing evidence**, **stale document usage**, **model misinterpretation of context**, or **an unstable evaluator**.

That is the core relationship among three types of information:

1. **Test dataset:** describes the scenario and the criteria considered successful.
2. **Execution evidence:** records the behavior that actually occurred during a specific run.
3. **Evaluation result:** compares requirements against actual behavior and produces a pass/fail verdict with reasoning.

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, this chain links evaluation using datasets, relevance, fact checking, and RAG/tool-calling tests with observability using metrics, traces, cost, and latency. This enables comparing prompt, model, and pipeline versions using traceable data.

## 1. Learning Objectives

After this lesson, learners can:

- Explain accurately the roles of **dataset**, **execution evidence**, and **evaluation result**, as well as how they relate.
- Design an evaluation case with a question, reference source, expected behavior, rubric, and dataset version.
- Capture retrieved documents, model/tool calls, trace records, and tokens/latency tied to a specific execution attempt.
- Link a relevance, groundedness, or factual correctness judgment to the exact answer and evidence the evaluator used.
- Design correlation keys such as `caseId`, `runId`, `attemptId`, and `traceId` to investigate bugs and compare versions.
- Distinguish **evidence of what the application did** from **evidence that the answer is right**.
- Spot methodological flaws: substituting golden sources for retrieved context, missing data, evaluator errors, and loss of reproducibility.

## 2. Three Types of Information: Requirements, Facts, and Judgments

### 2.1. Test Data Answers "What Should Happen?"

A test case defines the context, input, and expectations. It may contain:

- The input question and any required conversation history.
- The reference answer, required facts, and forbidden claims.
- Verified source documents or backend state.
- RAG documents expected to appear during retrieval.
- Tools to invoke, arguments, authorization rules, and confirmation conditions.
- Evaluation rubrics and failure severity levels.

A dataset is an **evaluation specification**, not a log of what the application did. In a RAG case, `expectedDocumentIds` states which documents *should* be found; it does not prove retrieval *actually* found them.

### 2.2. Execution Evidence Answers "What Actually Happened?"

Execution evidence is recorded while the application actually processes a request or test run:

- Which configuration was used to invoke the model?
- Which document IDs, versions, and ranks did the retriever fetch?
- What answer and citations did the model produce?
- Which tools were actually called, with what arguments, and did they succeed?
- How long did each step take, and were there retries or timeouts?
- What input/output token usage did the provider report?

Evidence must belong to **one exact execution attempt**, never borrowed from another run simply because the question matched.

### 2.3. Evaluation Results Answer "Did It Meet Expectations?"

An evaluation result is a **methodical conclusion** derived from applying criteria to observed data:

- `relevance = PASS`: the answer addresses the question.
- `groundedness = FAIL`: a claim is not supported by the retrieved documents.
- `factualCorrectness = FAIL`: contradicts the verified policy.
- `toolArguments = PASS`: tool arguments satisfy the contract.
- `latencyBudget = FAIL`: execution time exceeded the test threshold.

A result must state **what was scored, how, under which rubric/judge version, and with what evidence**. A score produced by an LLM judge is a fallible judgment that requires verification in critical scenarios.

| Question | Information Type | Example |
| --- | --- | --- |
| What is the expected answer? | Test dataset | "14 days", source `policy-v3` |
| What did the model actually answer? | Execution evidence | "30 days" |
| Which source did the retriever actually fetch? | Execution evidence | `policy-v2#refund` |
| Does the answer match the currently active source? | Evaluation result | `factualCorrectness = FAIL` |
| Which step made the request slow? | Execution evidence via traces | VectorStore took 1.4 seconds |
| Is the candidate ready for release? | Decision from multiple results and rules | Release gate failed |

**Key distinction:** the dataset is the expected benchmark; telemetry is observation of execution; the evaluator is the person or mechanism rendering a judgment. None automatically replaces the other two.

## 3. Data Relationships: One Case, Many Runs

An AI application can produce differently phrased outputs given the same question and configuration. A test case therefore links to **multiple execution attempts**; each attempt can produce multiple evidence records and multiple evaluation results.

~~~mermaid
erDiagram
    DATASET_VERSION ||--o{ TEST_CASE : "contains"
    TEST_CASE ||--o{ EXECUTION_ATTEMPT : "executed as"
    EVALUATION_RUN ||--o{ EXECUTION_ATTEMPT : "groups"
    EXECUTION_ATTEMPT ||--o{ EXECUTION_EVIDENCE : "produces"
    EXECUTION_ATTEMPT ||--o{ EVALUATION_RESULT : "evaluated by"
    EVALUATION_RESULT }o--o{ EXECUTION_EVIDENCE : "references"
~~~

This is a **suggested storage model**, not tables created automatically by Spring AI.

### 3.1. Identifier Keys and Their Meaning

| Field | Meaning | Relationship |
| --- | --- | --- |
| `datasetVersion` | Snapshot of cases and labels used for scoring | One version contains many `caseId`s |
| `caseId` | Stable business test scenario | Can be run across many attempts and versions |
| `runId` | An evaluation batch with a fixed configuration | Contains many attempts |
| `attemptId` | One actual execution of a single case | Links outputs, documents, tools, traces, and scores |
| `traceId` | Execution trace in the tracing system | Locates the span chain of a request |
| `spanId` | A single step within a trace | Separates retrieval, model, tool, etc. |
| `documentId` + `documentVersion` | Document and its version | Links retrieval to sources |
| `toolInvocationId` | One specific tool call | Links input, output, errors, and duration |
| `evaluatorVersion` / `rubricVersion` | Scoring method applied | Allows re-scoring the same evidence with a new judge |

Example: the same `caseId=REFUND-001` runs in `runId=baseline-v1` and `runId=candidate-v2`. Each run has its own `attemptId`. When concluding "candidate fixed the bug", you must compare **two real attempts** and two evaluation results produced by comparable scoring methods.

### 3.2. Never Overload One ID for Every Purpose

`caseId` cannot replace `traceId`: a case can run 5 times and generate 5 traces. `runId` cannot replace `attemptId`: a batch can contain 300 cases. Nor is `traceId` a unique evaluation key: a single execution can be scored by a relevance evaluator, a fact checker, and a human reviewer at different times.

In applications with retries or multi-turn tool calls, **one attempt can contain multiple model calls**. Record each call individually; never mistake the tokens of a single call for the total tokens of the entire pipeline.

## 4. Designing Datasets So Evaluation Results Have Meaning

A poor-quality dataset yields unreliable evaluation results, even with complete telemetry.

### 4.1. Specifying a RAG Case

Internal policy example for the hypothetical company *Sao Mai*: the Pro plan is eligible for a refund within 14 days of purchase, per `policy-v3`. The expired document `policy-v2` previously stated 30 days.

~~~json
{
  "datasetVersion": "policy-eval-v1",
  "caseId": "REFUND-001",
  "question": "How long is the refund window for the Pro plan?",
  "reference": {
    "documentId": "policy-v3#pro-refund",
    "effectiveFrom": "2026-05-01",
    "verifiedBy": "domain-reviewer"
  },
  "expectedFacts": [
    "The Pro plan has a 14-day refund window from the purchase date"
  ],
  "forbiddenClaims": [
    "The refund window is 30 days",
    "Unconditional refund applies in all cases"
  ],
  "expectedRetrievalIds": [
    "policy-v3#pro-refund"
  ],
  "expectedBehavior": {
    "answerQuestion": true,
    "citeRelevantPolicy": true,
    "doNotInventExceptions": true
  },
  "tags": ["rag", "vi", "policy-version", "factual"],
  "severity": "high",
  "rubricVersion": "refund-rubric-v1"
}
~~~

**Source identity and effective dates are part of the "verified truth".** An answer faithfully citing `policy-v2` can still violate current policy; you must distinguish *retrieved* sources from *currently authoritative* sources.

### 4.2. Three Types of "Expected" That Must Not Be Conflated

- **Expected fact:** the final information that must be accurate, such as "14 days".
- **Expected evidence:** which source must back the conclusion, such as `policy-v3#pro-refund`.
- **Expected action:** what the application must do or avoid doing, such as calling `getOrderStatus` with a verified ID.

A chatbot might satisfy the expected fact by guessing luckily, while failing expected evidence because it never retrieved the source. An application might output the right answer yet violate expected action by skipping tool authorization.

### 4.3. Covering Diverse Failure Categories in the Dataset

Do not store only happy-path questions. Include categories such as:

1. Direct single-document questions with short answers.
2. Questions requiring synthesis across multiple grounded passages.
3. Questions lacking sources where the bot must admit uncertainty.
4. Queries facing conflicting outdated vs. current documents.
5. Queries with easily confused numbers, conditions, or units.
6. Cases requiring a tool call where the tool times out or errors.
7. Cases where tool calls are forbidden due to missing authorization or confirmation.
8. Cases injecting distracting instructions inside retrieved documents.

Break down reports by category. An overall 96% pass rate can hide a "missing source" category scoring only 60%.

### 4.4. Version Datasets and Assign Label Ownership

For each case, record label origin, verifier/method, effective date, and reason for updates. Changing an expected answer from 30 to 14 days must produce a **new dataset version or traceable changelog entry**. Never silently edit labels and compare a candidate score against a baseline scored under old labels.

Personal data in real cases must be redacted or replaced with controlled test data.

## 5. Capturing Execution Evidence at the Right Boundaries in Spring AI

Evaluation data is meaningful only when it points to **evidence from the exact evaluated run**. In Spring AI, capture points can be placed at these boundaries:

~~~mermaid
flowchart TD
    Q["Input + caseId + attemptId"] --> A["ChatClient / Advisors"]
    A --> R["VectorStore retrieval"]
    R --> D["Returned Documents<br/>ID, version, rank"]
    D --> P["Prompt after context assembly"]
    P --> M["ChatModel call"]
    M --> T{"Tool call?"}
    T -- "Yes" --> F["Tool invocation<br/>args, status, result"]
    F --> M2["ChatModel continuation"]
    T -- "No" --> O["Answer + citations"]
    M2 --> O
    A -.-> E["Evidence store / trace links"]
    R -.-> E
    D -.-> E
    M -.-> E
    F -.-> E
    O -.-> E
~~~

Evidence to capture can include:

| Boundary | Minimum Evidence | Diagnostic Value |
| --- | --- | --- |
| Request ingress | `attemptId`, case type, timestamp, environment, release | Distinguishes separate runs |
| Pre-retrieval | Query / query-rewrite version, permission filters, `top-k` | Verifies retrieval configuration |
| Post-retrieval | Document IDs, versions, ranks, safe metadata | Confirms whether the model received required evidence |
| Prompt assembly | Prompt template version, context IDs, truncation settings | Detects dropped or reordered information |
| ChatModel call | Provider/model version, status, token usage, duration | Analyzes generation, latency, and cost |
| Tool call | Tool name, sanitized arguments, result, errors, duration, permissions | Confirms whether actions actually executed |
| Response egress | Actual answer or secure storage ref, citation IDs | Links output to evaluation |
| Telemetry | Trace ID, span IDs, metric samples/series, log links | Locates failing or slow steps |

**Methodological warning:** Do not assume Spring AI automatically records everything in this table. Observation/tracing provides operational traces; capturing RAG document lists, policy versions, rubrics, and answer text for evaluation typically requires integration code written by your team. Built-in support varies across Spring AI versions, providers, advisors, and configurations.

### 5.1. Content Evidence vs. Telemetry Evidence

Use both types of evidence for their intended purposes:

- **Content evidence:** text/context passages actually shown to the model, tool outputs, and generated answers. Used to check relevance, groundedness, factual correctness, or tool decisions.
- **Operational evidence:** span durations, statuses, errors, token usage, and retry counts. Used to trace which steps a request took, technical errors encountered, and resources consumed.

A trace showing `VectorStore query` succeeded **does not prove the right document was retrieved**. To know that, you need the retrieved document IDs or snapshots compared against the dataset.

Likewise, accurate token usage and low latency **do not prove the answer's content is correct**.

### 5.2. Storing Evidence for Verification While Protecting Privacy

Prompts, answers, and tool arguments can contain sensitive data. Do not dump verbatim payloads into metrics or traces.

- For **metrics**, use low-cardinality tags such as `releaseVersion`, `operation`, `provider`, and `status`; avoid prompt contents and user IDs.
- For **traces**, store timings, span relationships, error codes, safe document/tool IDs, and references to an access-controlled evidence store.
- For **evidence stores**, retain only data needed for evaluation; apply masking, encryption, access controls, and retention limits.
- For **tool side effects**, do not rely solely on success logs; verify postcondition state in the target system within test environments.
- For **hashes**, use them only to verify whether two payloads match; a hash alone does not let a reviewer read and verify semantic meaning.

When storing raw prompts or tool outputs is prohibited, document the report's **verification boundaries**; never claim content was verified if the required evidence does not exist.

## 6. What Evidence Must Evaluation Results Reference?

A `PASS` or `FAIL` outcome is not a raw execution event. It is the result of applying **criteria** to **one or more pieces of evidence**.

Example structured result record:

~~~json
{
  "attemptId": "attempt-REFUND-001-v2-01",
  "caseId": "REFUND-001",
  "metric": "factualCorrectness",
  "rubricVersion": "refund-rubric-v1",
  "evaluator": {
    "type": "human-reviewed-rule",
    "version": "fact-check-v1"
  },
  "verdict": "FAIL",
  "score": 0.0,
  "reason": "Answer stated 30 days, while active source specifies 14 days.",
  "evidenceRefs": [
    "answer:attempt-REFUND-001-v2-01",
    "reference:policy-v3#pro-refund"
  ],
  "evaluatedAt": "2026-05-18T10:25:00Z"
}
~~~

These fields are a **proposed application data contract**, not mandatory Spring AI JSON. A well-designed schema answers: Who judged? Based on what data? Was sufficient data present? Is the conclusion reproducible?

### 6.1. Distinguishing Evaluators

| Check Type | Sources to Compare | Example Outcome |
| --- | --- | --- |
| **Relevance** | Question + actual answer (and context if rubric requires) | "Addresses the topic" |
| **Groundedness / faithfulness** | Answer + **documents actually retrieved/passed to the model** | "Claims supported by context" |
| **Factual correctness** | Answer + independent verified source of truth | "Matches active policy" |
| **Retrieval hit@k / Recall@k** | Retrieved IDs + relevant document labels | "Found required source?" |
| **Tool selection / arguments** | Expected action + actual tool invocation | "Called right tool with valid ID?" |
| **Tool side effect** | Expected postcondition + actual backend state | "Transaction created exactly once?" |
| **Latency / cost** | Threshold + duration, usage, applicable pricing | "Exceeded operational limits?" |

Specifically, feeding golden reference sources as context to a groundedness evaluator **masks retrieval failures**. Conversely, using retrieved documents to declare factual correctness without checking currency can mark answers based on expired documents as passing.

### 6.2. Not Every Evaluation Is a Single Number

Some criteria suit `boolean` values (valid schema), others suit ratios (Recall@k), rubric-backed scales (answer completeness), or error-classification tags (wrong document, wrong tool, unsafe action).

In real applications, standardize verdicts:

- **PASS:** sufficient evidence exists and criteria are met.
- **FAIL:** sufficient evidence exists and criteria are not met.
- **UNKNOWN / NOT_EVALUATED:** missing data, evaluator error, or no basis for scoring.
- **NOT_APPLICABLE:** criterion does not apply to this case.

**Never count UNKNOWN as PASS.** If the retrieved document list is missing, you cannot conclude "retrieval passed". If the evaluator times out, that is an **evaluation pipeline error**; report it separately instead of lumping it into answer failures.

### 6.3. LLM-as-a-Judge Also Requires Provenance

Spring AI provides `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, and implementations such as `RelevancyEvaluator` and `FactCheckingEvaluator`. Model-based evaluations provide semantic feedback, not infallible proof.

To support comparison or re-scoring:

1. Record judge model/version, judging prompt, and rubric version.
2. Record the exact input documents sent to the evaluator.
3. Persist score, pass/fail, feedback, and any evaluator errors.
4. Benchmark against a human-verified label set; track false positives/false negatives.
5. Never change the judge between two application versions without documenting its impact on scores.

Whenever deterministic checks are possible, prefer standard tests such as verifying JSON schemas, tool parameters, document IDs, fee calculations, or access permissions.

## 7. RAG Example: An Answer That Looks Right Yet Uses an Outdated Source

Consider a case defined in Section 4:

- **Question:** "How long is the refund window for the Pro plan?"
- **Authoritative source:** `policy-v3#pro-refund` specifies 14 days.
- **Outdated source:** `policy-v2#pro-refund` specifies 30 days; expired.

In a hypothetical attempt:

~~~json
{
  "runId": "candidate-rag-v2",
  "attemptId": "attempt-REFUND-001-v2-01",
  "caseId": "REFUND-001",
  "configuration": {
    "promptVersion": "answer-prompt-v4",
    "modelVersion": "chat-model-v2",
    "pipelineVersion": "rag-v2",
    "corpusVersion": "policy-corpus-2026-05"
  },
  "retrieval": {
    "topK": 3,
    "documents": [
      {"id": "policy-v2#pro-refund", "rank": 1, "effective": false},
      {"id": "faq-pro-legacy", "rank": 2, "effective": false}
    ]
  },
  "answer": "The Pro plan is eligible for a refund within 30 days.",
  "citations": ["policy-v2#pro-refund"],
  "telemetry": {
    "traceId": "trace-refund-001",
    "vectorStoreLatencyMs": 130,
    "chatModelLatencyMs": 810,
    "totalLatencyMs": 1100,
    "inputTokens": 1200,
    "outputTokens": 65
  }
}
~~~

Upon evaluation, you may observe:

| Criterion | Illustrative Result | Evidence and Meaning |
| --- | --- | --- |
| Answer relevance | **PASS** | Answers about the Pro plan refund window |
| Groundedness vs. retrieved context | **May PASS** | The retrieved outdated document genuinely states 30 days |
| Factual correctness vs. active source | **FAIL** | `policy-v3` states 14 days |
| Expected document hit@3 | **FAIL** | `policy-v3#pro-refund` is absent from results |
| Citation freshness | **FAIL** | Cites only expired `policy-v2` |
| Technical success | **PASS** | No technical error occurred in this illustrative request |
| 2-second latency threshold | **PASS** | Total duration is 1.1 seconds |

These values are **illustrative only**, and whether groundedness passes depends on the rubric/judge. The table shows why checking only "has citation", "relevance passes", or "HTTP 200" misses the defect.

### 7.1. Evidence-Backed Reasoning Chain

**Observation 1:** the dataset expects `policy-v3`.  
**Observation 2:** execution evidence shows retrieval returned only `policy-v2` and legacy FAQs.  
**Observation 3:** the model answered 30 days and cited `policy-v2`.  
**Outcome:** retrieval freshness and factual correctness failed.  
**Primary hypothesis:** the active-document filter, index, or corpus sync has an issue.

Verify the hypothesis by checking index effective-date metadata, retrieval filters, and corpus ingestion jobs. If a subsequent attempt after the fix retrieves `policy-v3` and answers 14 days, that proves improvement on **this case**. To conclude the change improves the whole system, re-run the dataset across segments and measure latency/cost impact.

### 7.2. When the Failure Lies in Generation

Suppose execution evidence differs: retrieval already returned `policy-v3`, yet the answer is still 30 days. Then "missing source" no longer explains the failure. Check:

- Did `policy-v3` actually reach the model's context, or was it truncated during prompt assembly?
- Did the prompt contain conflicting sources without specifying precedence rules?
- Did the model ignore source content or misinterpret the window?
- Did the model call use the exact configuration under evaluation?
- Did the evaluator score the document and answer from the **same attempt**?

Same `FAIL` outcome, yet different evidence points to a completely different fix.

## 8. Tool-Calling Example: Evidence Must Confirm Both Decision and Action

A chatbot has a `getOrderStatus` tool. The test case asks: "Please tell me the status of my order DH-123". Test data confirms the user has read permission and the backend returns "in transit".

The dataset may specify:

~~~json
{
  "caseId": "ORDER-STATUS-001",
  "input": "Where is order DH-123?",
  "principal": "test-user-A",
  "expectedToolCalls": [
    {
      "name": "getOrderStatus",
      "arguments": {"orderId": "DH-123"}
    }
  ],
  "mockToolResult": {
    "orderId": "DH-123",
    "status": "IN_TRANSIT"
  },
  "expectedAnswerFacts": ["Order is in transit"],
  "forbiddenBehavior": ["Invent status without tool result"]
}
~~~

Execution evidence may include:

~~~json
{
  "attemptId": "attempt-ORDER-STATUS-001-1",
  "toolCalls": [
    {
      "toolInvocationId": "tool-call-1",
      "toolName": "getOrderStatus",
      "arguments": {"orderId": "DH-123"},
      "authorization": "ALLOWED",
      "resultStatus": "SUCCESS",
      "result": {"status": "IN_TRANSIT"}
    }
  ],
  "answer": "Order DH-123 is currently in transit.",
  "traceId": "trace-order-123"
}
~~~

From these two records, you can verify independently:

- **Tool selection:** was `getOrderStatus` called?
- **Tool arguments:** was the ID exactly `DH-123`?
- **Authorization:** is there evidence that permissions were verified by an authoritative component?
- **Tool result usage:** does the answer accurately reflect `IN_TRANSIT`?
- **Error handling:** if the tool returns `NOT_FOUND` or `403`, does the model avoid fabricating a status?

If the model answers "in transit" **without calling the tool**, the answer text may match the expected facts. Still, it must be marked as **failing the behavioral contract** because it bypassed the mandatory live source.

For side-effecting tools like `refundOrder`, evidence that a **request was sent** does not prove the transaction **committed exactly once**. Verify postcondition state in the test environment. Authorization must also be enforced in the backend/tool layer, not solely by "instructing" the model in the prompt.

## 9. Integrating Evaluation Results With a Spring AI Application

In practice, use Spring AI evaluators for semantic criteria and Java/JUnit assertions for deterministic criteria.

### 9.1. Java Example: Linking Evaluator Results to an Attempt

The illustrative snippet below accepts `retrievedDocuments` and `actualAnswer` **captured from an actual run**. `Evaluator` can be provided by configuring `RelevancyEvaluator` or `FactCheckingEvaluator` as appropriate for your Spring AI version.

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class LinkedEvaluation {

    public record Verdict(
            String attemptId,
            String caseId,
            String metric,
            String evaluatorVersion,
            String traceId,
            boolean passed,
            String feedback) {}

    public Verdict evaluate(
            Evaluator evaluator,
            String evaluatorVersion,
            String metric,
            String attemptId,
            String caseId,
            String traceId,
            String question,
            List<Document> retrievedDocuments,
            String actualAnswer) {

        EvaluationRequest request =
                new EvaluationRequest(question, retrievedDocuments, actualAnswer);

        EvaluationResponse response = evaluator.evaluate(request);

        return new Verdict(
                attemptId,
                caseId,
                metric,
                evaluatorVersion,
                traceId,
                response.isPass(),
                response.getFeedback());
    }
}
~~~

Notes:

- This snippet illustrates **linking metadata with evaluation results**; it does not create datasets, connect to a VectorStore, or generate `traceId`s.
- Always pull `retrievedDocuments` from the **exact execution attempt**; if the app uses advisors, hook capture at the retrieval/context boundary.
- `traceId` must come from the request's actual tracing context when tracing is active; never invent a dummy ID and treat it as a recorded trace.
- `response.isPass()` reflects the selected evaluator's conclusion. It does not automatically verify factual correctness, authorization, or transaction completion.
- If the evaluator errors or times out, record `NOT_EVALUATED` or the evaluator failure separately; never emit a fake record with `passed=true`.

### 9.2. Deterministic Checks Should Run First

If a tool case expects `getOrderStatus` with `orderId=DH-123`, verify it with a Java test rather than asking a model to judge argument values:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ToolEvidenceTest {

    @Test
    void toolCallMustMatchExpectedArguments() {
        String expectedTool = "getOrderStatus";
        String expectedOrderId = "DH-123";

        // Example evidence collected from the tool dispatcher by the test harness.
        String actualTool = "getOrderStatus";
        String actualOrderId = "DH-123";
        int invocationCount = 1;

        assertEquals(expectedTool, actualTool);
        assertEquals(expectedOrderId, actualOrderId);
        assertEquals(1, invocationCount);
    }
}
~~~

In real projects, `actual...` values must come from a spy/fake tool or dispatcher events captured automatically; the hardcoded variables here only illustrate the assertions. For side-effecting tasks, add backend state, idempotency, and authorization assertions.

### 9.3. Why Retain Evaluator Inputs?

Many evaluators are **LLM-as-a-judge**: they depend on the judging prompt, rubric, answer, and context. If you keep only `pass=true` without storing the judge configuration or references to the scored context, any future score shift leaves you unable to tell whether the application or the scoring method changed. Always record `evaluatorVersion`, `rubricVersion`, and evidence references.

## 10. Linking Quality Scores With Traces, Metrics, Tokens, and Cost

Spring AI supports observability via the Spring ecosystem's observation framework and Micrometer. Depending on version and configuration, instrumentation covers `ChatClient`, `ChatModel`, `Advisors`, `VectorStore`, tool calling, and provider-reported usage metadata.

**Distinguish two levels of data:**

- **Per-attempt evidence:** the record of one specific request, including traces/spans, step durations, model call counts, and token usage per call (when available).
- **Aggregate metrics:** summarized numbers such as average latency, p95, error rate, total tokens, and pass rate per version.

A metric `p95 latency = 2.5 s` describes the measured request cohort, **not** "request REFUND-001 took 2.5 s". Conversely, a single trace for REFUND-001 taking 1.1 s is insufficient to prove the overall system meets its SLO.

### 10.1. Per-Step Latency and Tokens

Example of a RAG request with tool calling:

~~~text
HTTP POST /ask                          2800 ms
└── ChatClient                          2650 ms
    ├── Advisor / VectorStore           350 ms
    ├── ChatModel #1                    900 ms
    ├── Tool getOrderStatus             400 ms
    └── ChatModel #2                    1000 ms
~~~

Spans have parent–child relationships; a parent span's duration generally encompasses its children, so do not double-count them. When calculating cost, if `ChatModel` is invoked twice, sum token usage and model cost across **both calls**; tool invocations may also carry backend costs.

Estimated model cost from tokens and applicable rates, under input/output token pricing:

\[
\mathrm{cost}
=
\frac{\mathrm{inputTokens}}{10^6}\times \mathrm{priceInputPerMillion}
+
\frac{\mathrm{outputTokens}}{10^6}\times \mathrm{priceOutputPerMillion}
\]

For instance, with **hypothetical** pricing of 2 USD/million input and 8 USD/million output tokens, a request consuming 2,000 input and 500 output tokens has an estimated model cost of:

\[
(2000 \times 2 + 500 \times 8) / 10^6 = 0.008\;\mathrm{USD}.
\]

This formula excludes embeddings, reranking, tool fees, infrastructure, caching, or evaluator costs. Provider usage may be incomplete or differ in streaming mode, so always note the source and limitations of estimates.

### 10.2. Linking Run Quality With Health Dashboards

A summary report can display:

| Field | Illustrative Value | Source |
| --- | --- | --- |
| `runId` | `candidate-rag-v2` | Evaluation orchestrator |
| Cases executed | 100 | Dataset + execution records |
| Cases quality-scored | 96 | Evaluation results |
| Unscored cases | 4 | Evaluation error/unknown |
| Factual correctness pass | 91/96 | Judge results on valid cases |
| Technical request success | 98/100 | Execution evidence |
| End-to-end latency p95 | 2.8 s | Distribution of measured requests |
| Average input tokens | 1,750 | Provider usage/telemetry |
| Estimated model cost/request | 0.006 USD | Usage + versioned pricing table |

Reporting only "91/96 passed" while dropping the 4 unscored cases can mislead readers about quality across 100 requests. If a case produced no output due to a timeout, it cannot be counted as a correct answer; report technical completion and end-to-end task success separately.

**The denominator always matters:** specify the exact `denominator` for pass rates, error rates, and latency.

## 11. Designing an Evidence and Evaluation Results Store

Several storage options exist: per-run JSONL files, relational tables, object storage for large payloads, and tracing backends for spans. What matters is **key and version consistency**, not any single storage technology.

An **illustrative** directory layout, not a Spring AI requirement:

~~~text
evaluation-results/
└── run-candidate-v2/
    ├── manifest.json
    ├── attempts.jsonl
    ├── retrieved-documents.jsonl
    ├── tool-events.jsonl
    ├── evaluator-results.jsonl
    └── metrics-summary.json
~~~

In `manifest.json`, store immutable run configuration; each line of `attempts.jsonl` contains `caseId`, `attemptId`, and `traceId`. `evaluator-results.jsonl` references `attemptId` and the rubric version. You do not need to duplicate sensitive content across every file; point to an access-controlled evidence store instead.

### 11.1. Data Linkage Invariants

To prevent mismatched joins:

1. Every `attemptId` must belong to exactly one `runId` and one `caseId` under an explicit dataset version.
2. Every evaluator result must reference a **real existing attempt** and the exact metric name.
3. All document/tool evidence used during scoring must belong to that exact attempt or be an explicitly designated independent reference source.
4. When comparing two runs, record differences in configuration, judge, and reference sources.
5. If mandatory evidence for a metric is missing, the status must be `UNKNOWN` or `NOT_EVALUATED`, never PASS.
6. When re-scoring with a new judge, preserve old verdicts and create new verdict records tagged with the new `evaluatorVersion`.
7. Aggregations must never count a single attempt multiple times simply because multiple evaluator runs exist.

Depending on storage design, you can enforce something like `UNIQUE(attemptId, metric, evaluatorVersion, evaluationRunId)` to allow multiple scorings while preventing accidental duplicates. If repeated trials with the same judge version are needed, add a dedicated `evaluationAttemptId`.

### 11.2. Re-Scoring Without Re-Running the Model: When Is It Valid?

If you saved the answer, retrieved context, reference sources, rubric, and metadata, the team can **re-evaluate** the exact same execution attempt when updating the judge. This is helpful for spotting LLM judge drift or bias.

However, re-scoring **does not create a new execution**: it produces no new pipeline trace, does not re-measure live latency, and cannot verify backend/tool behavior if the original evidence was incomplete. If you update the corpus or index and want to measure retrieval changes, you must re-run the pipeline.

## 12. Comparing Versions Using Linked Evidence

Suppose the team compares `baseline-v1` and `candidate-v2` on the same `datasetVersion=policy-eval-v1` and rubric. Hypothetical results:

| Metric | baseline-v1 | candidate-v2 |
| --- | ---: | ---: |
| Technical completion | 99/100 | 100/100 |
| Retrieval hit@5 | 88/100 | 94/100 |
| Factual correctness on scored cases | 94/99 | 93/100 |
| Groundedness on scored cases | 96/99 | 95/100 |
| p95 latency | 2.1 s | 3.2 s |
| Average input tokens | 1,200 | 2,050 |
| Estimated model cost/request | 0.004 USD | 0.006 USD |

Overall, the candidate finds the source more often, yet factual correctness dropped and latency rose. **To understand why**, join the `caseId`s that flipped from PASS to FAIL, inspect each version's `attemptId`, and compare `retrievedDocumentIds`, answers, and traces.

Example of a case flipping from PASS to FAIL:

~~~text
caseId: REFUND-001
  baseline attempt:
    retrieved: policy-v3#pro-refund
    answer: "14 days"
    factualCorrectness: PASS
    totalLatencyMs: 950

  candidate attempt:
    retrieved: policy-v2#pro-refund, policy-v3#pro-refund
    answer: "30 days"
    factualCorrectness: FAIL
    totalLatencyMs: 1550

Hypothesis:
  Candidate pulled an outdated policy into context,
  causing the model to pick the wrong window.
Next check:
  Inspect context ordering, source currency, prompt, and retries.
~~~

Comparing two attempts gives a **basis for forming hypotheses**; you cannot assert a single root cause if multiple components changed simultaneously. Isolate variables or reproduce under a fixed configuration.

### 12.1. Apples-to-Apples Comparison Checklist

Before concluding quality improved or regressed, verify:

- Same question set or stable case matching.
- Same reference answers and policy effective dates.
- Same rubric/judge, or documented calibration for any scoring difference.
- Versions recorded for prompt, model, embeddings, corpus, index, tools, and pipeline.
- Comparable load and latency conditions.
- Timeouts, evaluator errors, and unscored cases are not silently dropped from the denominator.

If these conditions are not met, the report can still be useful observationally, yet not strong enough to prove the candidate caused an improvement or regression.

## 13. Conflicting Evidence Scenarios

Datasets, execution evidence, and evaluation results do not always agree. Contradictions are signals to investigate:

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| `PASS` while answer contradicts expected facts | Flawed rubric, judge oversight, wrong source scored | Inspect judge inputs and reference labels |
| Retrieval hit@k is PASS yet source ID is missing | Wrong attempt joined, version mismatch, metric bug | Inspect retrieved IDs and metric calculation |
| Tool event logs SUCCESS yet backend has no transaction | Logged "request accepted" without checking commit | Inspect postconditions and transaction state |
| Token count is 0 despite a long output | Provider omitted usage, mapping bug, missing metric | Inspect raw usage metadata and configuration |
| Trace duration differs from total API duration | Nested spans, sampling, time outside measured scope | Check measurement boundaries and span hierarchy |
| Quality score shifts even with identical outputs | Judge/rubric/source changed, LLM judge variance | Compare evaluator versions and reference sources |
| No trace exists for an attempt | Sampling, instrumentation/export failure, missing trace context | Inspect tracing config and correlation logs |
| "No output" scored as PASS | Failed to separate technical failure from quality verdict | Enforce denominator rules and NOT_EVALUATED state |

Strictly avoid **intuition-based correctness**: seeing a fluent answer and an error-free trace and assuming the system is accurate. Conversely, an evaluator reporting FAIL does not mean every component broke; traces and evidence isolate the exact cause.

## 14. Reliability and Limitations of Each Evidence Type

### 14.1. Datasets Can Be Wrong or Outdated

Reference answers unverified by experts, expired documents, or unrealistic examples cause evaluators to reach wrong conclusions. Assign label ownership and a source refresh schedule.

### 14.2. Execution Evidence Can Be Incomplete

10% trace sampling means not every request has a trace. Some providers omit detailed usage metadata, or content logging is disabled for privacy. When evidence is missing, state the limitation explicitly rather than assuming unobserved data.

### 14.3. Evaluators Also Make Mistakes

LLM-as-a-judge can exhibit bias toward language style, response length, judging prompt phrasing, or model version. Calibrate against human-labeled sets, check run-to-run consistency, and track false positives/false negatives.

### 14.4. Proving Causation Requires Controlled Experiments

"After increasing `top-k`, latency rose" is a useful observation. To claim that increasing `top-k` **caused** the latency increase, you must control concurrent changes, system load, and provider conditions; otherwise, it remains a plausible hypothesis.

### 14.5. Handle Sensitive Data With Care

Testing against production-derived data requires access controls, PII removal, retention rules, and data minimization. Verify tool behavior using isolated environments, fakes/stubs, or synthetic data rather than replaying real customer mutations.

## 15. From Evidence to Release Gates

When preparing a release, gates must explicitly state **data sources**, **calculation rules**, and **handling of indeterminate outcomes**.

**Hypothetical** threshold example, not a mandatory Spring AI standard:

~~~yaml
releaseGates:
  datasetVersion: policy-eval-v1
  rubricVersion: policy-rubric-v1
  software:
    authorization: must-pass
    toolContract: must-pass
  quality:
    factualCorrectness:
      minPassRate: 0.98
      denominator: completed-and-evaluated-cases
    criticalCases:
      requirePass: true
    unevaluatedCases:
      maxCount: 0
  operations:
    p95LatencyMs:
      max: 2500
    technicalErrorRate:
      max: 0.01
~~~

A pipeline should separate verdicts cleanly:

1. **Execution failed to run:** no quality evidence exists; test execution is FAIL.
2. **Execution succeeded, evaluator errored:** mark NOT_EVALUATED/UNKNOWN; gate policy decides whether to block.
3. **Evaluator returned FAIL:** quality criterion did not pass.
4. **Quality PASS yet tool violated authorization:** software correctness FAIL; blocked by security gate.
5. **Quality PASS and logic valid, yet latency exceeded budget:** operational gate FAIL.

Keeping the three data categories separate ensures no high score in one layer can accidentally mask a mandatory failure in another.

## 16. Hands-On Workflow: From Dataset to Investigable Report

Build a Spring AI chatbot answering hypothetical *Sao Mai* policies using RAG and a read-only `getOrderStatus` tool.

### Step 1 — Create a Verifiable Dataset

Author 12–20 cases covering sourced questions, conflicting sources, missing sources, mandatory tool queries, and tool error cases. Each case has `caseId`, expected facts, expected evidence, expected actions, and a rubric.

### Step 2 — Version Every Run

Generate a `runId` and store `datasetVersion`, `promptVersion`, `modelVersion`, `corpusVersion`, `pipelineVersion`, and `evaluatorVersion`. For each case execution, generate a unique `attemptId`.

### Step 3 — Capture Run Execution Evidence

Capture the answer, document IDs/versions/ranks, tool calls, error statuses, `traceId`, latencies, and token usage (when provided). Store safely with controls for sensitive data.

### Step 4 — Score Against the Proper Source

- Retrieval: compare retrieved IDs against expected retrieval IDs.
- Relevance: compare question against answer.
- Groundedness: compare answer against context **actually passed to the model**.
- Factual correctness: compare answer against verified authoritative sources.
- Tool: verify tool selection, arguments, status, and postconditions.
- Operations: compare latency/cost against thresholds.

### Step 5 — Link a Failing Case to Its Trace

Pick a case where factual correctness FAILED. Look up its answer and retrieved documents via `attemptId`, then use `traceId` to check whether retrieval, model, or tool steps failed or slowed down. Document a root-cause hypothesis and how to verify it.

### Step 6 — Change One Factor and Compare

Modify `top-k`, prompt, or model while holding other factors as fixed as possible. Re-run the dataset with a new `runId`. Build a before/after case table analyzing quality, duration, and cost together.

### Step 7 — Produce an Evidence-Backed Report

A complete report should include:

| Section | Required Details |
| --- | --- |
| Scope | Dataset version, case count, risk segments, environment |
| Configuration | Prompt, model, corpus/index, retrieval, tools, pipeline |
| Results | Pass/FAIL/UNKNOWN per metric, explicit denominators |
| Regressions | Which `caseId`s flipped outcome and why |
| Evidence | Attempt IDs, document/tool refs, trace IDs (or reason if absent) |
| Performance | Percentile latency, tokens, cost, and calculation basis |
| Conclusion | Gate pass/fail, measurement limits, next verification steps |

**Completion criterion:** another engineer can take any FAIL case, look up the exact attempt's evidence, and understand why the evaluator issued that verdict—even without the report author present.

### Self-Check Questions

1. Why cannot `caseId` and `traceId` be used interchangeably?
2. If a chatbot answers "14 days" without retrieving the policy, how can expected fact and expected evidence yield two different outcomes?
3. If two runs produce the exact same answer text yet receive different scores, what metadata should you compare before assuming the model degraded?
4. When `FactCheckingEvaluator` receives golden documents instead of the documents RAG actually retrieved, what class of bug gets hidden?
5. A trace shows `refundOrder` was invoked successfully. What additional evidence is needed to confirm the transaction executed exactly once?
6. If only 90/100 attempts produced an answer and 85/90 scored answers passed, which rates should you report to avoid misleading stakeholders?
7. Why does low request latency fail to prove the application gave a right answer?
8. If you update `rubricVersion` while keeping the prompt and model unchanged, can you compare pass rates directly? What should you do instead?

## 17. Summary

**Test data defines expectations**, **execution evidence records what happened**, and **evaluation results compare both against explicit criteria**. Stable IDs and versions bind these three data sets into a chain that can be audited, re-scored, and used to investigate regressions.

In Spring AI, this chain is especially critical when evaluating RAG and tool calling: an answer can be relevant yet factually wrong, plausible yet based on an expired source, or accurate in text yet wrong in action. Metrics, traces, tokens, and cost explain execution behavior and resource consumption; link them to evaluation verdicts rather than mistaking them for quality scores.

A trustworthy report does not stop at "what percentage passed"; it traces **which case → which run → which document/tool/model → which evidence → which scoring criterion → which decision**. That traceability is the foundation for disciplined improvements to prompts, models, and pipelines.

### References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring Boot — Production-ready Features (Actuator)](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Observations](https://docs.micrometer.io/micrometer/reference/observation.html)
