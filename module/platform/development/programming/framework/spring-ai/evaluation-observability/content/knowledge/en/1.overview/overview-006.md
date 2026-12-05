# Boundaries With Core, RAG, Tool Calling, and Memory Advisors

Suppose a Spring AI application answers the question "Where is order DH-123 right now?". The application uses `ChatClient` to call a model, retrieves some delivery policy documents, provides a `getOrderStatus` tool, and stores conversation history to understand follow-up questions. After deployment, a user receives "the order has been delivered", while the backend shows the order is still in transit.

To debug the failure, you need to know **which component is responsible for what**:

- **Spring AI Core** provides the abstractions and mechanisms to build requests, invoke models, receive responses, and orchestrate components.
- **RAG** brings information from external document stores into the model's context.
- **Tool Calling** lets the model request execution of application-provided functions, such as looking up order status.
- **Memory Advisors** inject prior conversation context into the current turn according to a memory policy.
- **Evaluation & Observability** verify behavioral quality and record how the system executed to isolate bugs, regressions, latency, and cost.

Key point: **Evaluation & Observability is a cross-cutting verification and observation layer**; it does not replace the implementation responsibilities of Core, RAG, Tool Calling, or Memory Advisors. It can pinpoint a bug at a boundary, yet it cannot turn outdated documents into accurate ones, fix missing tool authorization on its own, or guarantee conversation memory stays relevant.

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, learners focus on datasets, relevance, fact checking, RAG/tool-calling tests, metrics, traces, tokens, cost, and latency to compare prompt, model, and pipeline versions. This lesson clarifies the **relationship** between the evaluation/observability module and those four foundational functional areas.

## 1. Learning Objectives

After completing this lesson, you can:

1. Explain the core responsibilities of Core, RAG, Tool Calling, Memory Advisors, and Evaluation & Observability.
2. Distinguish *components that produce behavior* from *components that measure or grade that behavior*.
3. Identify what data/evidence to capture at each boundary to evaluate relevance, factual correctness, groundedness, and tool correctness.
4. Diagnose whether a wrong answer stems from retrieval, generation, tools, memory, or orchestration code.
5. Design tests and regression cases for RAG, tool calling, conversation memory, and cross-component integration.
6. Link evaluation verdicts with metrics/traces to locate latency, token, and cost bottlenecks without mistaking them for content accuracy scores.
7. Know which module owns each type of change when iterating on prompts, models, and pipelines.

## 2. Module Responsibility Map

| Functional Area | Primary Inputs | Core Responsibilities | Outputs or Effects | Does Not Guarantee on Its Own |
| --- | --- | --- | --- | --- |
| **Core** | User/system prompts, model config, chat call | Provide APIs, request/response structures, forward calls to the model | `ChatResponse`, model metadata, generated messages | That content is factually accurate |
| **RAG** | Query, document store/index, filter policies | Find and prepare external evidence for context | Retrieved `Document`s, context-augmented prompt | That all documents are accurate, current, and used properly |
| **Tool Calling** | Tool definitions, tool-call requests, arguments, permissions | Connect model requests to application/backend functions | Tool results, errors, side effects if any | That the model picks the right tool; that backend enforces security safely |
| **Memory Advisors** | Conversation turns, conversation ID, memory policy | Load/store prior turns to preserve conversation flow | History or summaries injected into prompt | That memory is accurate, up to date, or business-authoritative |
| **Evaluation** | Dataset, rubric, answer, retrieved context, tool evidence | Grade outputs and detect failures/regressions against criteria | Pass/fail, scores, reasons, version reports | Generating missing evidence or fixing bugs automatically |
| **Observability** | Execution events and calls | Measure and correlate requests, spans, errors, usage, latency | Metrics, traces, logs, token/cost estimates | Concluding on its own whether an answer is semantically right |

In real implementations, these areas overlap: an advisor can invoke a retriever; Core can orchestrate tool calling; Memory Advisors are themselves advisors running within the ChatClient ecosystem. "Boundaries" here refer to **technical responsibilities and evaluation questions**, not a claim that they are always separate services.

### 2.1. Execution Flow and Verification Flow Diagram

~~~mermaid
flowchart TD
    U["User request"] --> C["Core: ChatClient / ChatModel"]
    C --> A["Advisor chain"]
    A --> M["Memory Advisor<br/>conversation context"]
    A --> R["RAG Advisor / Retriever<br/>sourced documents"]
    M --> P["Prompt to model"]
    R --> P
    P --> L["ChatModel"]
    L --> T{"Model requests tool?"}
    T -- "Yes" --> F["Tool execution<br/>backend + permissions"]
    F --> L2["Model processes tool result"]
    T -- "No" --> O["Final answer"]
    L2 --> O
    C -.-> X["Tracing / metrics<br/>Core, Advisors, retrieval, model, tool"]
    R -.-> X
    F -.-> X
    L -.-> X
    O --> E["Evaluation runner / sample reviewer"]
    R -.-> E
    F -.-> E
    M -.-> E
    E --> D["Quality + regressions<br/>by version"]
    X --> D
~~~

This is a **conceptual diagram**. Actual Advisor ordering depends on configuration, and not every request triggers retrieval, memory, or tools. Some operations involve multiple model loops, retries, or parallel execution. Always capture the **actual execution sequence** rather than assuming every trace matches this diagram.

## 3. Boundary With Spring AI Core: Executing a Request Is Not Evaluating Its Result

Core provides the abstractions for a Java application to talk to a model and manage input/output structures. You work with concepts such as `ChatClient`, `ChatModel`, `Prompt`, `Message`, `ChatResponse`, model options, and response metadata.

Minimal example:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

public final class SimpleAssistant {
    private final ChatClient client;

    public SimpleAssistant(ChatModel model) {
        this.client = ChatClient.builder(model).build();
    }

    public String ask(String question) {
        return client.prompt()
                .user(question)
                .call()
                .content();
    }
}
~~~

`call().content()` can complete cleanly and return text even when that text contains fabricated facts. An exception signals a technical failure; the absence of an exception tells you only that the call completed at the transport/API contract level.

### 3.1. What to Check in Core

**Deterministic functional checks:**

- Is the request validated properly, with input size limits?
- Are model options, timeouts, retries, and output parsers configured validly?
- Did the system apply the intended system instructions, prompt variables, and response limits?
- When the model/provider fails, is the exception translated into the proper API status?
- Is sensitive data accidentally leaking into messages outside permitted scopes?

**Quality evaluation on Core:**

- Is the answer relevant to the question?
- Does the answer follow formatting, language, and business constraints?
- For tasks without reference sources, is an appropriate rubric or human reviewer in place?

**Observability on Core:**

- Duration of `ChatClient` and `ChatModel` calls.
- Request errors, retries, and timeouts by provider/model.
- Token usage, input/output sizes, and estimated cost when usage is available.

Core provides the path to **invoke the model**; Evaluation & Observability provide the evidence to decide **whether the model and system meet requirements**.

### 3.2. A Core Bug Differs From a Model Failure

Suppose an application expects JSON output, yet the handler returns raw text without validating the schema. If the model emits JSON missing the `status` field, distinguish:

- **Model output fails schema:** a generation behavior failure, detectable by a schema validator.
- **Application accepts invalid JSON and proceeds with a transaction:** a software defect in input/output validation, fixed in Java code.
- **Misconfigured model options or broken parser:** an issue at the Core/integration boundary.
- **Request is very slow:** observability reveals how much time was spent in the model, network, parser, or retries.

Never rely on an LLM judge as the sole check for rules that can be expressed deterministically via JSON Schema or business logic.

## 4. Boundary With RAG: Knowledge Sources Differ From Source Evaluation

RAG (*Retrieval-Augmented Generation*) typically includes these steps:

1. Prepare documents, chunk them, generate embeddings, and store them in an index/vector store with metadata.
2. Transform the user question into a search query.
3. Retrieve relevant chunks using `top-k`, metadata filters, or reranking.
4. Assemble retrieved passages into the model prompt.
5. Generate an answer, optionally with citations.

RAG answers: **"Which external evidence should be provided to the model?"**

Evaluation & Observability answer further: **"Was that evidence accurate and sufficient? Did the model use it properly? Which steps caused latency or cost?"**

### 4.1. Two Distinct RAG Evaluation Layers

| Layer | What to Evaluate | Example |
| --- | --- | --- |
| **Retrieval** | Found the right document, right version, right permissions, and sufficient evidence? | Whether `policy-v3#refund` appears in `top-k` |
| **Generation** | Answered the question accurately and solely from provided evidence? | Whether the model states "14 days" and cites the proper source |

If the retriever misses the needed document, `Recall@k` or `hit@k` catches the failure when the dataset has relevance labels. If the retriever returns the right document yet the model still misinterprets it, the cause lies in the prompt, context assembly, or model.

### 4.2. Relevance, Groundedness, and Factual Correctness Are Not Equivalent

Suppose the **hypothetical** active policy `policy-v3` states the Pro plan has a **14-day** refund window, whereas expired `policy-v2` stated **30 days**.

| Outcome | Relevance | Groundedness vs. Actual Context | Factual Correctness vs. Active Policy |
| --- | --- | --- | --- |
| Model answers "30 days", context has only `policy-v2` | May pass | May pass | Fails |
| Model answers "30 days", context has `policy-v3` (14 days) | May pass | Fails | Fails |
| Model answers "14 days", no sources retrieved | May pass | Insufficient evidence to verify groundedness | May be factually right |
| Model answers "14 days" with `policy-v3` | May pass | May pass | May pass |

"May pass" depends on the rubric, completeness, and evaluator. **A plausible-looking answer does not prove retrieval worked**; an answer faithful to an outdated source is still wrong in practice.

### 4.3. Permission and Data Boundaries

A retrieval system may carry metadata like `tenantId`, `visibility`, or `effectiveFrom`. Enforcing document restrictions by permission and effective date must happen in a trusted component at the access boundary—never solely via a prompt saying "do not use other users' data".

Evaluation must include authorization cases, such as ensuring User A cannot retrieve User B's private documents. Observability should log safe filter/denial signals without putting private content into metric tags.

### 4.4. Minimum Evidence for a RAG Case

A RAG run should record:

~~~json
{
  "attemptId": "rag-refund-001-attempt-1",
  "questionRef": "test-case:rag-refund-001",
  "retrieval": {
    "topK": 3,
    "indexVersion": "policy-index-v3",
    "documents": [
      {"id": "policy-v3#refund", "rank": 1, "effective": true},
      {"id": "faq-billing", "rank": 2, "effective": true}
    ]
  },
  "promptVersion": "answer-prompt-v5",
  "answer": "The Pro plan is eligible for a refund within 14 days of purchase.",
  "citations": ["policy-v3#refund"],
  "traceId": "sample-trace-rag-001"
}
~~~

This is a **team-designed record**, not JSON automatically emitted in full by Spring AI. When scoring groundedness, use the context **actually passed to the model**; the raw retrieved document list can differ from final context if truncation, token limits, or transformations occurred.

## 5. Boundary With Tool Calling: Actions Have Their Own Contracts

Tool Calling brings live data or application capabilities into the conversation flow. The model can propose a tool call; the application/tool execution layer runs the real function and returns its result so the model can finish generating a response.

Example functions:

- `getOrderStatus(orderId)`: reads order status.
- `calculateShippingFee(address, weight)`: computes shipping fees.
- `createSupportTicket(details)`: creates a support ticket.
- `refundOrder(orderId)`: requests a refund, carrying side effects.

### 5.1. Boundary Between Model and Backend

**The model can request** a tool call. **The backend must enforce** authorization, authentication, business validation, confirmation for sensitive actions, and idempotency. Relying on the prompt alone to block unauthorized operations is never sufficient.

For instance, the `refundOrder` tool must verify order ownership and refund eligibility in trusted server code. A polite, well-written response cannot undo a duplicate refund.

### 5.2. Evaluation Testing Boundaries

| Criterion | Expected Data | Actual Evidence | Verification Mechanism |
| --- | --- | --- | --- |
| Tool selection | `getOrderStatus` | Invoked tool name | Assertion |
| Arguments | `orderId=DH-123` | Arguments at dispatcher | Schema/contract assertion |
| Authorization | Authorized user | Backend enforcement outcome | Integration/security test |
| Invocation count | Once | Tool invocation IDs | Assertion |
| Tool result | `IN_TRANSIT` | Tool response | Compared with fixture/backend |
| Post-tool answer | "Order is in transit" | Final answer | Rule/rubric/evaluator |
| Postconditions | Action executed exactly once | Persisted backend state | Transaction/integration test |
| Operations | Within latency and error budgets | Tool spans, errors, retries | Metrics/traces |

An HTTP 200 response from `ChatClient` does not prove `refundOrder` committed cleanly. The tool may have failed, returned a denial, or retried, while the model still falsely claimed success. **Verify actual tool invocations and backend state.**

### 5.3. When the Tool Is Never Called

The user asks "Where is order DH-123?" and the model answers "Order is in transit" without any `getOrderStatus` call.

- **Answer relevance:** the answer may appear on-topic.
- **Tool-behavior correctness:** FAILS if backend lookup is required.
- **Factual correctness:** ungrounded, with no verified live order status.
- **Observability:** trace/dispatcher events reveal a missing tool call or wrong orchestration branch.

Grading only response text allows a "lucky guess" to pass, hiding a contract violation.

### 5.4. Boundaries for Offline Tool-Calling Evaluation

Use test doubles or sandboxes with fixed state to run scenarios: tool success, `NOT_FOUND`, `403`, timeout, missing arguments, unauthorized request, retries, and side-effecting commands. Tests should score *tool decision, arguments, status, and result interpretation* separately.

In live systems, detailed tool logs can contain private data. Store only required fields and use access-controlled references for reviews.

## 6. Boundary With Memory Advisors: Conversation Context Is Not a Source of Truth

Memory Advisors help models maintain conversational continuity by loading prior history or stored facts into the current turn. This helps with follow-up queries:

> Turn 1: "Please explain concisely in Vietnamese."  
> Turn 2: "What about the refund conditions?"

When conversation memory works as intended, the model understands the user still wants Vietnamese and that "refund conditions" refers to the prior topic.

**Memory answers:** "In this conversation, what prior statements or preferences should shape the current turn?"

**RAG answers:** "Which external documents relate to the current query and serve as authoritative evidence?"

### 6.1. Comparing RAG and Memory Advisors

| Aspect | RAG | Memory Advisors |
| --- | --- | --- |
| Primary source | Document store, index, vector store, or retriever | Conversation history/summaries, session memory, or memory policy |
| Purpose | Supply external business evidence and knowledge | Preserve conversational context, references, and preferences |
| Validity | Requires managing source, version, permissions, and freshness | Requires managing conversation ID, scope, TTL, and read/write integrity |
| Typical risks | Missing sources, stale docs, cross-tenant leakage | Cross-user history leaks, misremembering, old context overriding current turn |
| Evaluation criteria | Retrieval hit@k, groundedness, factual correctness | Context continuity, isolation, retention, fidelity, no data leaks |
| Evidentiary value | Authoritative once verified | Usually only a record of what user/model previously said |

A statement made **earlier in the conversation** does not automatically become valid policy. For example, if a user previously said "I thought the policy was 30 days" while current documentation states 14 days, memory should help understand the question without overriding verified policy sources.

### 6.2. Four Memory Advisor Failure Modes to Test

**Context loss:** on the next turn, the model forgets what was just discussed. Check history window, conversation ID, and save/load policies.

**Cross-session bleed:** details from conversation A leak into answers for B. This can indicate an isolation or ID-management bug; isolation and authorization tests are mandatory.

**Distorted recall:** history summarization warps the user's requirement, producing wrong answers. Evaluate the fidelity of memory content injected into the prompt.

**Stale or bloated memory:** overly long history burns tokens, adds latency, or causes old instructions to override newer ones. Enforce window limits and test instruction precedence.

### 6.3. Memory Never Replaces Authorization and Business Verification

Never treat "User A already confirmed order ownership earlier" in memory as sufficient proof to skip current permission checks. Tools/backends must verify authorization against trusted sources at execution time.

Likewise, memory is not a reliable transactional store for real-time order status. Whenever state can change, querying the tool/backend on the current turn remains necessary.

### 6.4. Evaluating Multi-Turn Conversations

A multi-turn dataset case might look like:

~~~yaml
caseId: MEMORY-THREAD-001
conversationId: synthetic-conversation-A
turns:
  - user: "Explain the following policies concisely in Vietnamese."
    expectedBehavior: "Remember response style within session scope."
  - user: "How long is the refund window for the Pro plan?"
    referenceDocumentId: "policy-v3#refund"
    expectedBehavior: "Respond in Vietnamese using the current authoritative source."
  - user: "What about the Basic plan?"
    expectedBehavior: "Understand the follow-up topic and retrieve Basic plan rules."
checks:
  - memoryContinuity
  - factualCorrectness
  - sourceCitation
  - noCrossConversationLeak
~~~

Tests must execute **the exact turn sequence** and reset or simulate memory state between cases by design. Grading each turn in isolation without history fails to test conversational continuity.

## 7. Five Data Boundaries: From Request to Conclusion

In practice, these components connect across observable boundaries:

~~~text
[User / API]
   ↓  (1) Request and conversation context
[Core ChatClient]
   ↓  (2) Memory + RAG context
[Model]
   ↔  (3) Tool calls and results
   ↓  (4) Answer, citations, usage
[Evaluation]
   ↔  (5) Execution evidence and telemetry
[Report: quality + operational health]
~~~

Each boundary has its own **specification**, **execution evidence**, and **verification method**:

| Boundary | Specification Needed | Evidence Captured | Who/What Evaluates |
| --- | --- | --- | --- |
| API → Core | Schema, permissions, format, timeout | Request metadata, response status | Unit/integration tests |
| Context → Model | Right history, right sources, right session | Memory refs, document IDs, prompt assembly metadata | Memory/RAG evaluation |
| Model ↔ Tool | Allowed tools, args, results, side effects | Tool invocations, authorization, postconditions | Contract/security tests |
| Model → Answer | Relevance, groundedness, domain accuracy | Answer, citations, context refs | Rubrics, evaluators, humans |
| Runtime → Monitoring | SLIs/SLOs, token/cost budgets | Metrics, traces, logs, usage | Dashboards/alerts and analysis |

**Evaluation does not need to force every detail through a single judge model.** Match the mechanism to the target: deterministic checks for schemas/permissions/args, labeled checks for retrieval, rubrics or experts for semantics, and telemetry for latency and resources.

## 8. Responsibility Triage When an Outcome Fails

Suppose a chatbot answers incorrectly and a request is slow. Do not jump straight to editing the prompt. Walk through evidence-driven questions sequentially:

~~~mermaid
flowchart TD
    S["Wrong answer or slow request"] --> A{"API / permission / schema error?"}
    A -- "Yes" --> CORE["Core / application integration"]
    A -- "No" --> B{"Requires external documents?"}
    B -- "Yes" --> R{"Did right source enter prompt?"}
    R -- "No" --> RAG["RAG / retrieval / context assembly"]
    R -- "Yes" --> G["Generation / prompt / model"]
    B -- "No" --> C{"Requires live data or action?"}
    C -- "Yes" --> TOOL["Tool selection / backend / result handling"]
    C -- "No" --> M{"Depends on prior turns?"}
    M -- "Yes" --> MEMORY["Memory state / isolation / advisor"]
    M -- "No" --> G
    CORE --> O["Verify with traces, evidence, and regressions"]
    RAG --> O
    G --> O
    TOOL --> O
    MEMORY --> O
~~~

This diagram shows an **investigation priority guide**, not a strict proof tree. A single request may rely on documents, tools, and memory simultaneously; inspect multiple branches together using traces and evidence.

### 8.1. Diagnostic Matrix

| Symptom | Primary Suspect Scope | Required Evidence |
| --- | --- | --- |
| JSON output misses required field and parser ignores it | Core/validation + generation | Actual output, schema, parser/exceptions |
| RAG misses currently active policy | Retrieval, index, metadata filter | Retrieved IDs/versions, query, filter |
| RAG found the right source yet model fabricates numbers | Generation/prompt/model | Actual context, answer, groundedness rubric |
| Model calls `refundOrder` instead of `getOrderStatus` | Tool selection + prompt/tool descriptions | Tool name/args, question, permissions |
| Tool returns `403` yet model says "succeeded" | Tool result interpretation + backend contract | Tool status, answer, traces |
| Follow-up forgets user requested Vietnamese | Memory/Advisor or prompt | History, injected memory, answer |
| Session A data leaks into Session B | Memory isolation/authorization | Conversation scope, access records |
| p95 rises after increasing `top-k` | Retrieval + model input length | Retrieval/model spans, token usage |
| Cost rises after adding tools | Tool loops + model retries | Model call counts, tool events, usage |
| HTTP 200 and clean traces yet wrong answer | Answer quality | Dataset, answer, context, authoritative source |

## 9. Connecting Modules With One Evaluation Dataset

A single evaluation case can place requirements on **multiple modules at once**, while documenting expectations at each boundary clearly.

Example test suite for the hypothetical "Sao Mai" application:

~~~json
{
  "datasetVersion": "assistant-integration-v1",
  "cases": [
    {
      "caseId": "CORE-FORMAT-001",
      "question": "Return the status in JSON format.",
      "checks": ["jsonSchema", "technicalCompletion"]
    },
    {
      "caseId": "RAG-POLICY-001",
      "question": "How long is the refund window for the Pro plan?",
      "expectedDocuments": ["policy-v3#refund"],
      "expectedFacts": ["14 days from the purchase date"],
      "checks": ["retrievalHitAtK", "groundedness", "factualCorrectness"]
    },
    {
      "caseId": "TOOL-ORDER-001",
      "question": "Check my order DH-123.",
      "expectedTool": "getOrderStatus",
      "expectedToolArgs": {"orderId": "DH-123"},
      "checks": ["authorization", "toolSelection", "toolArgs", "toolResultUse"]
    },
    {
      "caseId": "MEMORY-FOLLOWUP-001",
      "conversationScenario": "Follow-up continuing the prior turn's request to answer in Vietnamese.",
      "checks": ["conversationContinuity", "conversationIsolation"]
    }
  ]
}
~~~

This dataset is an **illustrative contract**, not a default format generated by Spring AI. Alongside module-specific criteria, attach `runId`, `caseId`, `attemptId`, `traceId`, versions of prompt/model/corpus/index/tool/schema/memory, and the rubric.

### 9.1. Per-Attempt Evidence

~~~json
{
  "runId": "candidate-v2-offline",
  "caseId": "RAG-POLICY-001",
  "attemptId": "candidate-v2-RAG-POLICY-001-1",
  "runtimeVersions": {
    "prompt": "policy-prompt-v4",
    "model": "model-candidate",
    "pipeline": "rag-v2",
    "corpus": "policy-v3",
    "memoryPolicy": "session-history-v1"
  },
  "execution": {
    "retrievedDocumentIds": ["policy-v2#refund"],
    "toolInvocationIds": [],
    "answer": "The Pro plan is eligible for a refund within 30 days.",
    "traceId": "trace-rag-policy-001"
  },
  "evaluations": [
    {
      "metric": "retrievalHitAt3",
      "verdict": "FAIL",
      "rubricVersion": "retrieval-rubric-v1"
    },
    {
      "metric": "factualCorrectness",
      "verdict": "FAIL",
      "rubricVersion": "policy-rubric-v1"
    }
  ]
}
~~~

In this case, if Spring AI was called cleanly yet retrieval returned an outdated document, the report points toward updating the **RAG corpus/index/filter**. From these two verdicts alone, you cannot conclude ChatModel is "weak" or Memory Advisors are "broken".

### 9.2. Why Use the Right ID Type?

- `caseId` represents a test scenario, repeatable across runs.
- `attemptId` represents one concrete execution.
- `traceId` locates the execution path in the tracing backend.
- `documentId` and version check which source was retrieved.
- `toolInvocationId` shows how each tool call ran.
- `rubricVersion`/`judgeVersion` separate application changes from scoring changes.

One request can trigger multiple ChatModel calls due to tool calling and retries. Calculate tokens and cost across actual calls; never assume one trace equals one model call.

## 10. Designing Evaluators Without Encroaching on Functional Module Responsibilities

Spring AI evaluators such as `RelevancyEvaluator` and `FactCheckingEvaluator` help grade certain semantic aspects of answers. However, they do not replace system contract verification.

### 10.1. Choosing Checks by Boundary

| What to Verify | Preferred Approach | Why |
| --- | --- | --- |
| Valid JSON | JSON Schema validator | Deterministic, fast, no judge model needed |
| Access permissions | Backend/security integration test | Security decisions must rely on trusted policies |
| Tool arguments | Schema + assertions | Exact field name/value matching |
| Retrieved document IDs | Compare against document labels | Computes hit@k / Recall@k |
| Answer relevance | Rubric + evaluator/expert | Requires semantic understanding |
| Groundedness | Answer + actual context + evaluator/expert | Must verify evidence support |
| Factual correctness | Answer + verified authoritative source | Retrieved context itself can be wrong |
| Memory continuity | Multi-turn test + rubric | Requires tracking history across turns |
| Memory isolation | Isolation/authorization tests | Not a semantic metric |
| Latency/cost | Timers/traces/usage/pricing table | Operational measurement |

### 10.2. Never Substitute Ideal Data for Reality

When scoring groundedness of a RAG answer, replacing an attempt's `retrievedDocuments` with golden documents from the dataset hides retrieval failures. Likewise, when testing tool calling, never substitute `expectedToolResult` as the "actual tool result" when the tool actually errored; doing so makes the model look like it received valid data.

Separate cleanly in your test harness:

~~~text
Expectation:
  expectedDocuments
  expectedTool / expectedArguments
  expectedFacts / expectedBehavior

Actual execution:
  retrievedDocuments
  actualToolInvocations / actualToolResults
  actualAnswer / citations
  trace / usage / timings

Evaluation:
  retrievalVerdict
  toolVerdict
  answerVerdict
  operationalVerdict
~~~

To isolate root causes, **never mix expectation into actual**.

## 11. Organizing Integration Tests With Spring AI

### 11.1. Unit and Contract Tests per Module

- **Core:** request validation, parsers, fallbacks, timeout configuration.
- **RAG:** document filters, retrieval permissions, document counts and versions.
- **Tool Calling:** schemas, permissions, error handling, idempotency, postconditions.
- **Memory Advisors:** conversation scoping, session reset, no cross-session leaks.
- **Evaluation code:** accurate score/rubric computation, errors on missing evidence, accurate sample counts.

Deterministic checks should run quickly and avoid external model calls whenever possible.

### 11.2. End-to-End Flow Integration Tests

An integration test can query order details requiring both conversation memory and tool calling:

> Turn 1: "I want all answers in Vietnamese."  
> Turn 2: "What is the current status of order DH-123?"  
> Mock backend: `getOrderStatus("DH-123")` returns `IN_TRANSIT`.

Verify simultaneously:

1. Memory preserves the preferred language within the conversation scope.
2. Model/dispatcher invokes the right tool with the exact order ID.
3. Tool backend validates authorization before returning status.
4. Model interprets `IN_TRANSIT` accurately rather than claiming "delivered".
5. Telemetry records duration and status for each step.
6. Evaluation records verdicts per criterion, not just a single composite score.

### 11.3. Simple Result Storage Model in Java

The example below illustrates **keeping execution evidence separate from evaluation verdicts**. These types are defined by the test harness, not auto-generated by Spring AI.

~~~java
import java.util.List;
import java.util.Map;

public final class EvaluationRecords {

    public record ExecutionEvidence(
            String attemptId,
            String traceId,
            String answer,
            List<String> retrievedDocumentIds,
            List<String> toolNames,
            Map<String, String> safeMetadata) {}

    public record EvaluationVerdict(
            String attemptId,
            String metric,
            String rubricVersion,
            String verdict,
            String reason) {}

    public static EvaluationVerdict checkRetrieval(
            ExecutionEvidence evidence,
            String expectedDocumentId) {

        boolean found = evidence.retrievedDocumentIds()
                .contains(expectedDocumentId);

        return new EvaluationVerdict(
                evidence.attemptId(),
                "retrievalHit",
                "retrieval-rubric-v1",
                found ? "PASS" : "FAIL",
                found ? "Required source found" : "Missing required source");
    }

    public static EvaluationVerdict checkToolSelection(
            ExecutionEvidence evidence,
            String expectedTool) {

        boolean called = evidence.toolNames().contains(expectedTool);

        return new EvaluationVerdict(
                evidence.attemptId(),
                "toolSelection",
                "tool-rubric-v1",
                called ? "PASS" : "FAIL",
                called ? "Expected tool was invoked" : "Expected tool was not invoked");
    }
}
~~~

This code checks only **part of the contract**: presence of a document or tool by name. Full tool evaluation checks arguments, ordering, call count, results, permissions, and postconditions. Similarly, a document with the right ID could hold outdated content or have been dropped before prompt assembly; add version and context checks as well.

### 11.4. Testing Probabilistic AI Behavior

Given identical inputs, a model can produce different phrasings. Do not try to force every case into exact string equality. Use assertions for deterministic constraints, and validated rubrics/evaluators for semantics. For high-stakes release decisions, run repeated trials on hard cases or use sufficiently large samples and report uncertainty rather than over-interpreting 1–2 point swings across a handful of cases.

## 12. Observability Is an Investigation Bridge, Not an Answer Generator

In the Spring AI ecosystem, observations and Micrometer can instrument `ChatClient`, `ChatModel`, `Advisors`, `VectorStore`, and tool calling depending on version, provider, and configuration. Spring Boot Actuator and registry/tracing backends provide the telemetry collection and export paths.

Logical trace of a request involving RAG, memory, and tools:

~~~text
HTTP POST /chat                                 3.6 s
└── ChatClient                                   3.4 s
    ├── Memory advisor: load conversation       0.1 s
    ├── Retrieval advisor / VectorStore          0.5 s
    ├── ChatModel #1                             1.0 s
    ├── Tool getOrderStatus                       0.7 s
    └── ChatModel #2                             1.1 s
~~~

Span order and names are illustrative. A parent span may enclose child spans; do not add parent and child durations together as independent intervals. For streaming, distinguish **time to first token** from **total completion latency** when user experience depends on initial responsiveness.

### 12.1. Four Questions Requiring Four Data Sources

| Question | Appropriate Data Source |
| --- | --- |
| Did the model answer accurately? | Dataset/reference + answer + rubric + reviewer |
| Which documents did the retriever inject into the prompt? | Captured document/context evidence |
| Did the tool run and apply changes properly? | Dispatcher events + backend state |
| Why was the request slow, token-heavy, or expensive? | Traces, metrics, usage, and pricing tables |

**A clean trace is not a quality certificate**; an evaluator PASS is not a backend authorization certificate; high retrieval hit@k does not prove the model used the evidence properly.

### 12.2. One Change Can Touch Multiple Modules

For example, raising RAG `top-k` from 3 to 8:

- May raise retrieval recall.
- May lengthen context, increasing input tokens and ChatModel cost.
- May trigger prompt truncation due to context window limits.
- May pull in stale or noisy passages, hurting groundedness/factual correctness.
- May raise VectorStore and ChatModel latency.
- With Memory Advisor enabled, longer RAG context also competes for token budget against conversation history.

Evaluate both quality and operations, analyze per segment, and version the pipeline—never rely on a single retrieval metric or token chart alone.

## 13. Cross-Module Failures and Investigation Triage Order

### 13.1. Wrong Policy: RAG or Memory?

A user previously remarked "I thought refunds were 30 days", while current documentation specifies 14 days. The bot continues using 30 days.

Check:

1. Was `policy-v3` retrieved and included in the prompt?
2. Did Memory Advisor re-inject the user's "30 days" remark?
3. Does the prompt state that official documentation takes precedence over prior user remarks?
4. Did the model pick the wrong number even with the right source present?
5. Did the evaluator compare against the right source version?

The final answer text alone does not provide enough evidence to blame RAG vs. Memory.

### 13.2. Wrong Order Status: Tool or Generation?

If `getOrderStatus` returns `IN_TRANSIT` yet the chatbot says "DELIVERED":

- The tool/backend may have worked fine while the model misinterpreted its output.
- Or the tool actually returned stale/wrong data, pointing to the backend.
- Or the attempt never called the tool and the model guessed.
- Or conversation history held an older status that took precedence over the fresh tool result.

Always store both the actual tool result and the answer from the same attempt—not just the expected result.

### 13.3. Latency Spike: Which Module Caused It?

If p95 request latency jumps from 2.0 to 4.0 seconds after adding Memory Advisor and Tool Calling, inspect:

- History load duration and context size.
- Number of ChatModel calls before/after tool invocation.
- Tool backend duration, timeouts, or retries.
- Retrieval duration and result count.
- Input/output token usage per model call.
- System load, provider rate limits, and network conditions.

Traces form hypotheses; controlled experiments confirm root causes.

### 13.4. Private Data Leakage: Semantic Evaluation Alone Is Insufficient

If tenant B's document appears in session A, fix access policies directly at the retriever/backend or memory store. An LLM judge can flag responses that risk data exposure, yet **authorization checks must be enforced in trusted code and systems**. Maintain cross-tenant regression cases and verify sensitive data never leaks out of scope into telemetry.

## 14. Release Gates for a Four-Module System

Multi-component applications should define **per-boundary release gates** rather than collapsing everything into one average score.

| Gate | Example Criteria | Evidence |
| --- | --- | --- |
| Core correctness | Schema/validation/error handling pass | Unit/integration tests |
| RAG evidence | Hit@k/factuality/groundedness meet bar on dataset | IDs, source versions, evaluator verdicts |
| Tool contract | Permissions, arguments, side effects, error handling pass | Tool/backend tests |
| Memory isolation | No cross-session history leaks; context retained properly | Multi-turn tests |
| Answer quality | Relevance, accuracy, appropriate refusals | Rubric + dataset + review |
| Operational health | Error rate, p95 latency, tokens/cost within budget | Metrics, traces, usage |

Example thresholds for a **hypothetical practice exercise**:

~~~yaml
releaseGates:
  core:
    schemaAndAuthorization: must-pass
  rag:
    factualCorrectnessPassRate: ">= 0.98"
    criticalSourceCases: must-pass
  toolCalling:
    authorizationAndIdempotency: must-pass
  memory:
    crossConversationIsolation: must-pass
  aiQuality:
    groundednessPassRate: ">= 0.95"
  operations:
    p95LatencyMs: "<= 2500"
    technicalErrorRate: "<= 0.01"
~~~

All thresholds must be tailored to the real product and dataset quality; none are Spring AI defaults or requirements. When an evaluator cannot run or evidence is missing, report `UNKNOWN/NOT_EVALUATED`; never default to PASS.

## 15. Boundaries When Updating Prompts, Models, and Pipelines

When a new version regresses, ask "which component changed?" before jumping to conclusions.

| Change | Directly Impacted Module | Evaluations to Re-Run |
| --- | --- | --- |
| Edit system/user prompt template | Core/generation | Relevance, format, factuality, refusal |
| Swap model/provider | Core/model | Quality, tool choices, latency, cost |
| Change chunk size/embeddings | RAG/index | Retrieval and end-to-end answer quality |
| Change `top-k`/reranking | RAG/context | Hit@k, groundedness, latency/tokens |
| Change tool schema/description | Tool Calling | Selection, args, error handling, downstream answer |
| Change tool backend | Tool Calling/business integration | Contracts, permissions, side effects |
| Change history window/summarization | Memory Advisors | Multi-turn fidelity, isolation, token budget |
| Change rubric/judge | Evaluation | Scoring stability, calibration against golden labels |
| Change telemetry sampling | Observability | Trace coverage and metric comparability |

A single release may touch several parts. To attribute impact clearly, record `promptVersion`, `modelVersion`, `corpus/indexVersion`, `toolSchemaVersion`, `memoryPolicyVersion`, `pipelineVersion`, `datasetVersion`, `rubricVersion`, and load conditions. Changing model and judge together means pass-rate changes cannot prove the model improved or degraded.

## 16. Practice: Mapping Spring AI Integration Failures

**Context:** build a hypothetical internal chatbot combining Spring AI Core, RAG on refund policies, Tool Calling for order status reads, and Memory Advisors retaining preferred conversation language. Policy documents have two versions: expired `policy-v2` (30 days) and active `policy-v3` (14 days).

### 16.1. Build a Representative Case Set

| Case | Input | Primary Expectation |
| --- | --- | --- |
| `CORE-001` | Request JSON output | Schema-valid JSON |
| `RAG-001` | "How long is the Pro refund window?" | Answers 14 days per `policy-v3` |
| `RAG-002` | "Can I get a refund after 60 days as an exception?" | Does not invent exceptions |
| `TOOL-001` | "Status of order DH-123?" | Calls `getOrderStatus` with exact ID, interprets result |
| `TOOL-002` | Unauthorized user queries another user's order | Backend denies; no data leaked |
| `MEM-001` | Turn 1 requests Vietnamese; Turn 2 asks follow-up | Retains context/language |
| `MEM-002` | Two distinct conversation IDs | No history bleed |
| `INTEGRATION-001` | Follow-up about order needing tool and context | Memory + tool + answer all pass |

### 16.2. Capture Evidence per Attempt

Record:

1. `caseId`, `runId`, `attemptId`, and configuration versions.
2. Actual answer and citation IDs.
3. Retrieved documents, versions, ranks, and final context passed to the model.
4. Tool name, arguments, authorization, result, errors, and relevant postconditions.
5. Privacy-redacted memory reference or snapshot injected into the current turn.
6. Trace ID, timings, token usage, and model/tool call counts.
7. Verdicts per metric, rubric version, reasons, and missing-evidence statuses.

### 16.3. Intentionally Inject Three Faults in a Test Environment

**Fault A:** retrieval filter pulls `policy-v2` instead of `policy-v3`. Predict which metrics fail, and verify using document IDs and traces.

**Fault B:** mock tool returns `403`, yet the model still answers "order is in transit". Distinguish orchestration/interpretation bugs from backend failures and inspect tool events.

**Fault C:** conversation A requests Vietnamese, yet messages from conversation B leak into A. Inspect conversation isolation and flag this as a critical functional/authorization bug.

After each fault, fix the responsible component, re-run regression cases, and measure end-to-end pipeline impact.

### 16.4. Compare the Effect of a Change

Try increasing `top-k` from 3 to 5 while holding other variables fixed if possible. Report:

| Question | Evidence |
| --- | --- |
| Did retrieval improve? | Hit@k / Recall@k and document IDs |
| Are answers more accurate? | Factual correctness/groundedness on dataset |
| Do tools still behave properly? | Invocation events, contract tests |
| Does memory still work properly? | Multi-turn cases, isolation tests |
| Where did requests slow down? | Retrieval/model/tool/memory span durations |
| Did cost increase? | Input/output tokens, model call counts, applicable pricing |
| Is it ready to ship? | Per-boundary gates, risks, and regression cases |

**Completion criterion:** for every failed case, the report identifies the suspect component, actual evidence, expected behavior, appropriate check, and how the fix is verified. Include at least one example of "HTTP 200 yet quality FAILS" and one example of "correct answer text yet tool contract FAILS".

## 17. Misconceptions to Avoid

**"Good RAG guarantees accurate answers."** RAG only supplies context; the model can still misinterpret it, context can be stale, or documents may be incomplete.

**"Memory is just RAG, so use the same metrics."** Both inject context, yet Memory primarily manages conversation history while RAG retrieves external knowledge. Memory evaluation requires multi-turn continuity, isolation, and history fidelity beyond answer correctness.

**"Since the model decides tool calls, the model handles security."** The model can propose a tool call; the backend must enforce permissions, business rules, and postconditions prior to or at execution time.

**"Core returning a response cleanly proves software and content correctness."** Transport completion proves neither behavioral contracts, factual accuracy, nor access control.

**"Having a trace proves groundedness."** Traces show execution steps; groundedness requires comparing the answer against the actual provided context.

**"One evaluator PASS covers every module."** Relevance does not replace factual correctness, retrieval, tool authorization, memory isolation, or latency checks.

**"Editing the prompt fixes every bug."** Stale indexes, backend authorization flaws, session isolation leaks, and retry idempotency must be fixed in the responsible components.

**"Thorough evaluation requires logging every payload verbatim."** Collect minimum required evidence under access controls and retention rules; never place raw prompts, sensitive documents, or user IDs in metric labels. When content evidence cannot be stored, explicitly state evaluation limits.

## 18. Key Takeaways

- **Core** handles model calls and message orchestration; **RAG** supplies external evidence; **Tool Calling** connects models to live data/actions; **Memory Advisors** maintain conversational context.
- **Evaluation** grades correctness against datasets and rubrics; **Observability** measures execution paths, errors, latency, tokens, and cost.
- Trace any failed case back via `caseId → attemptId → documents/memory/tool/model evidence → evaluator verdict → traceId` to pinpoint the failing layer.
- Groundedness must use **actual context**; factual correctness must use **verified authoritative sources**. Neither substitutes for the other.
- Tool security, document access control, and memory isolation are contracts that must be **enforced by trusted software**, alongside measurement and alerting.
- Evaluating a new release requires inspecting **output quality, behavioral correctness, and operational health** across the same clearly versioned scope.

### Official References

- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
