# Preserving Report Traceability Back to Every Input and Piece of Evidence

A Spring AI evaluation report shows that factual correctness dropped from 98% to 91%. That number is alarming, yet the engineering team still does not know which data to open to find the root cause. They need to trace backward from the report metric to the cases forming its denominator, each attempt, the input question, the effective prompt, the retrieved RAG documents, the context sent to the model, the answer, tool events, evaluator verdicts, and technical traces.

If a report only stores a single number and a few lines of commentary, investigation forces the team to re-run the app or guess. Re-running may produce a different answer due to model stochasticity, corpus updates, or provider model alias changes. The evidence from when the issue occurred may already be gone.

**Data provenance and evidence lineage** solve this by recording the origin, versions, relationships, and integrity of the data producing an evaluation result. Every conclusion in a report must link back to the records and artifacts that produced it; every key artifact must state where it came from, which run/attempt it belongs to, when it was created, and how it can be verified.

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, traceability helps teams explain why relevance, fact checking, RAG, or tool calling passed or failed; compare prompts/models/pipelines; and connect quality verdicts with metrics, traces, tokens, cost, and latency. The goal is creating an inspectable, access-controlled evidence chain durable enough for auditing.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish provenance, lineage, evidence, traces, and report artifacts.
2. Design a traceability chain from summary metrics down to cases, attempts, and actual inputs.
3. Identify the inputs and versions to record for datasets, prompts, models, RAG, tools, evaluators, and report builders.
4. Distinguish a prompt template from the effective prompt/context actually sent to the model.
5. Store retrieval results, effective context, tool events, answers, and evaluator evidence under stable identifiers.
6. Use immutable manifests, content digests, and schema versions to verify integrity.
7. Connect evidence with Spring AI observations/traces without assuming every trace always exists.
8. Design report drill-downs and evidence links for every verdict.
9. Handle missing data, redaction, access controls, and retention periods.
10. Assess practical reproducibility limits when external providers/models or dynamic data change.
11. Model provenance using Java, JSON, and JUnit.
12. Build a workflow to investigate a regression from report metrics to a verified root cause.

## 2. Concepts to Distinguish

The terms below are closely related but not interchangeable.

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Provenance** | Where did this data come from, and who/what created it? | Which model generated the answer, from which input? |
| **Lineage** | Through which steps did data/artifacts link and transform? | Dataset → retrieval → context → answer → verdict |
| **Evidence** | What concrete proof supports or refutes a conclusion? | Document ID, answer ref, tool result, reference fact |
| **Trace** | How did the request traverse components and how long did each take? | ChatClient → VectorStore → ChatModel → tool |
| **Manifest** | With which versions/parameters was a run configured? | Dataset digest, prompt version, model, rubric |
| **Report artifact** | From which data and rules was the report generated? | `summary.json`, `failures.jsonl`, `report.md` |

A technical trace does not prove an answer is accurate. A saved document ID does not prove the model received that document's content. A PASS verdict is insufficient for auditing without rubric, judge version, and evidence refs.

### 2.1. Traceability Mindset

Start from a reviewer's question:

> Why did case POLICY-017 fail factual correctness in run candidate-v5?

A traceability chain can look like:

1. Report metric → case outcome POLICY-017.
2. Case outcome → accepted attempt ID.
3. Attempt → input snapshot and prompt/context refs.
4. Generation → model/provider, parameters, actual answer.
5. RAG → retrieved document IDs, ranking, effective context.
6. Reference → policy source and effective date.
7. Evaluator → rubric, judge, verdict, feedback.
8. Trace → retrieval/model timings and related runtime errors.
9. Report builder → aggregation rules and report generation version.

If any link lacks data, the report must explicitly state which evidence is missing. Never infer content that was never captured.

## 3. Lineage Model from Dataset to Report

An evaluation result does not emerge from a single model call. It is the product of many data sources and processing steps.

~~~mermaid
flowchart TD
    A["Dataset snapshot + reference labels"] --> B["Case input + conversation context"]
    M["Run manifest + resolved config"] --> B
    B --> C["Prompt assembly / advisors"]
    C --> D["Retrieval + effective context"]
    D --> E["ChatModel request / response"]
    E --> F["Tool calls and results, if any"]
    F --> G["Final answer + execution outcome"]
    G --> H["Evaluator + rubric + judge"]
    R["Reference facts / trusted sources"] --> H
    D --> H
    H --> I["Metric verdicts + evidence refs"]
    G --> J["Metrics / traces / usage"]
    I --> K["Case outcome"]
    J --> K
    K --> L["Summary / failure list / report"]
    M --> L
~~~

The diagram shows logical relationships; a specific pipeline may involve multiple model calls, multiple tool rounds, query rewriting, reranking, or multiple evaluators. Lineage should reflect the **actual events** of an attempt rather than forcing every run into a fixed single-call graph.

### 3.1. A Core Design Principle

Every key artifact should carry:

- A stable identifier.
- Data type and schema version.
- Generating source and timestamp.
- Parent/child or input/output relationships.
- Linked run, case, and attempt.
- Content digest if integrity verification is needed.
- Access controls and retention policy.
- Capture status: `available`, `redacted`, `sampled`, `expired`, `unavailable`, or `not applicable`.

### 3.2. Two Navigation Directions

**Forward lineage:** from dataset/input through retrieval, answer, verdict, and report.

**Backward lineage:** from metric/report backward to underlying cases, attempts, and source evidence.

A strong investigation system supports both directions. Forward lineage clarifies the impact of corpus/prompt changes; backward lineage explains a specific number or failure.

## 4. Identifiers and Linking Keys

Never use filenames or row positions as primary identifiers. Those can shift when artifacts move or reports are re-exported.

| ID | Scope | Example |
| --- | --- | --- |
| `runId` | One logical evaluation run | `support-eval-v5` |
| `caseId` | One scenario in a dataset | `POLICY-017` |
| `attemptId` | One execution of a case | `POLICY-017-attempt-2` |
| `modelCallId` | One model invocation | `model-call-8f31` |
| `toolCallId` | One tool invocation | `tool-call-a42c` |
| `artifactId` | One input/output/evidence artifact | `artifact-answer-991` |
| `evaluationId` | One scoring pass | `eval-judge-v2-781` |
| `metricVerdictId` | One metric verdict | `verdict-factual-17` |
| `traceId` / `spanId` | Telemetry correlation | ID issued by tracing system |
| `reportId` | One specific report | `report-v5-2026-05-18` |

### 4.1. IDs Must Be Immutable Within Their Scope

- Retrying the same logical case creates a new `attemptId`.
- A model call retry creates a new call attempt or call event, still linked to the case attempt.
- Re-scoring with a new judge version creates a new `evaluationId`.
- Re-exporting a report with a new report builder creates a new `reportId`.
- Resuming the same logical run keeps `runId`, creating a separate `resumeSessionId` if needed.
- Changing dataset/prompt/model/pipeline per the evaluation contract typically creates a new run.

Never reuse an `attemptId` for a fresh execution simply because `caseId` is the same.

### 4.2. Never Substitute Trace ID for Case ID

One case may have multiple traces due to retries or evaluator calls; one trace can contain many spans. Trace sampling can also omit traces. Therefore, store `attemptId → traceId/spanIds` links when available while keeping business identifiers independent.

## 5. Run Manifest: Configuration Snapshot of the Evaluation

The manifest describes **how the evaluation was run**. It must store resolved values, not mutable aliases or config paths.

Example:

~~~yaml
schemaVersion: evaluation-run-manifest-v1
run:
  runId: support-eval-candidate-v5
  createdAt: "2026-05-18T10:00:00Z"
  runType: FULL_REGRESSION
  environment: ci
  commitId: "resolved-commit-sha"
  buildId: "build-2481"

dataset:
  datasetId: support-regression
  version: v5
  snapshotRef: artifact://datasets/support-regression/v5
  contentDigest: "sha256:..."
  selectedCaseCount: 500

application:
  springAiVersion: "resolved-version"
  promptTemplateVersion: support-prompt-v7
  promptTemplateDigest: "sha256:..."
  pipelineVersion: rag-v4
  advisorConfigurationDigest: "sha256:..."

model:
  provider: example-provider
  requestedModelId: chat-model-stable
  resolvedModelId: "provider-resolved-revision-if-available"
  parameters:
    temperature: 0
    maxOutputTokens: 800

rag:
  corpusVersion: policy-v3
  indexSnapshotRef: artifact://indexes/policy-v3
  embeddingModel: embedding-v2
  chunkingVersion: chunker-v3
  retrievalTopK: 5
  filterConfigurationDigest: "sha256:..."

tools:
  toolSchemaVersion: support-tools-v4
  fixtureVersion: order-fixtures-v2
  authorizationPolicyVersion: auth-policy-v3

evaluation:
  rubricVersion: support-rubric-v3
  judgeProvider: example-provider
  judgeModel: judge-model-v2
  judgePromptDigest: "sha256:..."
  aggregationPolicyVersion: aggregate-v2

report:
  reportBuilderVersion: report-builder-v3
  outputSchemaVersion: evaluation-report-v2
~~~

Values are illustrative. This is a schema designed by the evaluation system, not a mandatory Spring AI config file.

### 5.1. Manifests Need Resolved Values

If a manifest stores only a `stable` model alias, after a few days that alias may point to a different model revision. Record both requested ID and resolved ID if the provider exposes it. If revisions cannot be pinned, document the reproducibility limitation.

Likewise, paths like `latest-index` or `current-rubric` are insufficient. Store snapshots/versions/digests and immutable retrievable references.

### 5.2. Distinguish Intended Config from Executed Config

The manifest describes intended run configuration. Attempt-level provenance records actual observed config and metadata: model response metadata, tool selection, actual retrieval results, retry count, and effective context. If runtime/provider overrides parameters, the report must capture the difference rather than assuming the manifest tells the whole story.

## 6. Tracing Every Case Input

A dataset case can contain many fields, yet reports do not need to duplicate raw inputs everywhere. Retain enough metadata to identify **exactly which input was used** via access-controlled artifact refs.

An input record might contain:

~~~json
{
  "artifactId": "input-POLICY-017-v1",
  "artifactType": "CASE_INPUT",
  "schemaVersion": "case-input-v2",
  "runId": "support-eval-candidate-v5",
  "caseId": "POLICY-017",
  "source": {
    "datasetId": "support-regression",
    "datasetVersion": "v5",
    "sourceRecordId": "POLICY-017",
    "sourceRef": "artifact://datasets/support-regression/v5/POLICY-017"
  },
  "content": {
    "storageRef": "secure://evidence/input/POLICY-017",
    "contentDigest": "sha256:...",
    "redactionProfile": "evaluation-safe-v2"
  },
  "createdAt": "2026-05-18T10:00:01Z"
}
~~~

### 6.1. Record Normalized Inputs and Actual Sent Inputs

Inputs can exist in multiple forms:

- Raw dataset record.
- Post-schema-validation/normalization input.
- Conversation history after selecting relevant turns.
- Query after rewriting.
- Prompt variables after template binding.
- Final prompt/context sent to the model.

Whenever steps can alter content, store `derivedFrom` links and digests/refs for each version needed for investigation.

### 6.2. Do Not Store Only the Prompt Template

Template example:

~~~text
You are a policy assistant.
Answer based on the following documents:
{context}
Question: {question}
~~~

This template does not show which context the model actually received. The effective prompt also depends on variables, system/developer instructions, conversation history, advisors, query rewrites, and truncation.

To trace generation, store template version/digest **and** the rendered/effective request or sufficient constituent parts to reconstruct it, subject to data protection policy. When raw prompt storage is disallowed, store a secure reference, digest, and redacted representation; explicitly note that a digest cannot replace content for semantic review.

### 6.3. Input Lineage for Multi-Turn Conversations

With memory, record message IDs/turns injected into context, pseudonymized session/conversation references, memory policy/version, and trim/summarization actions. Never record only a session ID and assume the model received the entire history.

## 7. Provenance of Prompt Assembly and Model Invocations

A model invocation should trace back to:

- `modelCallId` and parent attempt.
- Provider, requested/resolved model ID.
- Prompt template version/digest.
- Rendered input or secure reference.
- Actual generation parameters.
- Provided tool definitions/schemas.
- Call timestamp, timeout/retry metadata.
- Response reference, finish reason, and usage.
- Trace/span reference if available.

### 7.1. Example Model Call Record

~~~json
{
  "modelCallId": "model-call-8f31",
  "runId": "support-eval-candidate-v5",
  "caseId": "POLICY-017",
  "attemptId": "POLICY-017-attempt-1",
  "callSequence": 1,
  "provider": "example-provider",
  "requestedModelId": "chat-model-stable",
  "resolvedModelId": "model-revision-if-exposed",
  "promptArtifactRef": "secure://evidence/rendered-prompt/8f31",
  "promptDigest": "sha256:...",
  "parameterSnapshotRef": "artifact://model-params/8f31",
  "toolSchemaVersion": "support-tools-v4",
  "requestStartedAt": "2026-05-18T10:00:03Z",
  "responseReceivedAt": "2026-05-18T10:00:04Z",
  "status": "SUCCEEDED",
  "responseArtifactRef": "secure://evidence/model-response/8f31",
  "usage": {
    "inputTokens": 1680,
    "outputTokens": 185
  },
  "traceRef": {
    "traceId": "actual-trace-id",
    "spanId": "actual-span-id"
  }
}
~~~

Data is illustrative only. If the provider does not return resolved model revision or usage, record `NOT_PROVIDED`/`UNKNOWN` instead of fabricating values.

### 7.2. One Case Can Have Multiple Model Calls

Tool calling often loops:

1. Model chooses a tool and generates arguments.
2. Application executes the tool.
3. Tool result is fed back into the conversation.
4. Model generates the final answer.

Each model invocation must have its own `callSequence`/parent link and artifact refs. Never store only the initial request and final answer and claim full traceability.

## 8. RAG Provenance: Tracing from Answer Back to Actual Documents

RAG needs more than a list of document IDs. A report claiming `retrieval hit@5 PASS` cannot explain failures without knowing the query, filters, result ordering, and final context.

### 8.1. Retrieval Event

A retrieval record should store:

- Actual query sent to the retriever (or secure ref).
- Query rewrite/version if applicable.
- VectorStore/index/corpus snapshot.
- Embedding model/version.
- Filters, tenant/scope, and top-k.
- Ordered list of retrieved IDs.
- Scores/ranks if provided by the API.
- Chunk ID, document version, and source metadata.
- Latency, errors, and trace span ref.

Example:

~~~json
{
  "retrievalId": "retrieval-31",
  "attemptId": "POLICY-017-attempt-1",
  "queryArtifactRef": "secure://evidence/retrieval-query/31",
  "corpusVersion": "policy-v3",
  "indexSnapshotRef": "artifact://indexes/policy-v3",
  "embeddingModel": "embedding-v2",
  "topK": 5,
  "filters": {
    "locale": "vi",
    "status": "CURRENT"
  },
  "results": [
    {
      "documentId": "policy-v3#refund-pro",
      "chunkId": "refund-pro-chunk-02",
      "rank": 1,
      "score": 0.91,
      "documentVersion": "v3"
    },
    {
      "documentId": "faq-v2#refund",
      "chunkId": "faq-refund-chunk-01",
      "rank": 2,
      "score": 0.82,
      "documentVersion": "v2"
    }
  ],
  "traceRef": null
}
~~~

Score and filter fields are illustrative; not every VectorStore returns identical metadata.

### 8.2. Retrieved Documents Differ from Effective Context

Pipelines may rerank, filter, deduplicate, compress, summarize, truncate by token budget, or assemble context windows. Distinguish:

1. **Retrieved set:** documents/chunks returned by the retriever.
2. **Selected set:** chunks remaining after reranking/filtering.
3. **Effective context:** exact content entering the model request.

Saving only the retrieved set hides which documents were dropped or which content was truncated. Groundedness needs actual effective context; retrieval metrics need actual retrieved results.

### 8.3. Context Assembly Record

~~~json
{
  "contextAssemblyId": "context-assembly-31",
  "attemptId": "POLICY-017-attempt-1",
  "derivedFrom": ["retrieval-31"],
  "selectedChunkIds": ["refund-pro-chunk-02"],
  "excludedChunkIds": ["faq-refund-chunk-01"],
  "truncationApplied": true,
  "effectiveContextRef": "secure://evidence/effective-context/31",
  "effectiveContextDigest": "sha256:...",
  "tokenEstimate": 720
}
~~~

Never infer effective context from document IDs if neither content nor a secure artifact reference was captured. When context was not captured, groundedness verdicts must reflect that gap via `NOT_EVALUATED` or an evidence-gap status per the rubric.

## 9. Tool Provenance: Recording Invocations, Permissions, and Results

A tool call is a critical event in the AI execution chain. You must know what the model requested, what the application executed, and what the backend actually returned.

### 9.1. Fields to Record

- `toolCallId`, `attemptId`, and `modelCallId` that requested the tool.
- Tool name and schema version.
- Sanitized arguments or secure reference.
- Validation outcome.
- Authorization decision and policy version.
- Backend operation/request ID.
- Execution status, duration, and error code.
- Result reference/digest.
- Idempotency key reference if applicable.
- Trace/span reference.

### 9.2. Example Tool Event

~~~json
{
  "toolCallId": "tool-call-a42c",
  "attemptId": "ORDER-004-attempt-1",
  "requestedByModelCallId": "model-call-91",
  "toolName": "getOrderStatus",
  "toolSchemaVersion": "support-tools-v4",
  "argumentsRef": "secure://evidence/tool-args/a42c",
  "argumentDigest": "sha256:...",
  "validationStatus": "VALID",
  "authorization": {
    "decision": "DENY",
    "policyVersion": "auth-policy-v3",
    "reasonCode": "ORDER_NOT_OWNED_BY_USER"
  },
  "backendOperationId": "backend-request-71",
  "executionStatus": "DENIED",
  "resultRef": "secure://evidence/tool-result/a42c",
  "durationMs": 38,
  "traceRef": null
}
~~~

The example shows a security test denied as expected. `DENIED` can be the right outcome per test expectations and score authorization PASS—do not conflate it with a technical error.

### 9.3. Never Use Prompts as Permission Boundaries

Provenance must record authorization decisions from a trusted backend. A model can propose a tool call, yet the application/backend is responsible for verifying user, tenant, resource ownership, and permissions.

For side-effect tools, store idempotency/operation refs and reconciliation status; never put secrets or full payment details into reports.

## 10. Answer and Evaluator Provenance

### 10.1. Answer Artifact

Save the final answer and link it to the model calls and tool results that produced it. If the answer is post-processed, cited, redacted, or reformatted after generation, create a separate artifact/transform event rather than overwriting the raw response.

Example:

~~~json
{
  "answerArtifactId": "answer-POLICY-017-1",
  "attemptId": "POLICY-017-attempt-1",
  "finalModelCallId": "model-call-8f31",
  "toolCallIds": [],
  "contentRef": "secure://evidence/answers/POLICY-017-1",
  "contentDigest": "sha256:...",
  "postProcessingVersion": "answer-renderer-v2",
  "createdAt": "2026-05-18T10:00:05Z"
}
~~~

### 10.2. Evaluator Inputs Must Be Traceable

A relevance/groundedness/factual correctness verdict needs:

- Question/input reference.
- Actual answer artifact.
- Effective context (when required by the metric).
- Reference facts/documents.
- Rubric version.
- Judge model/provider/prompt version if using an LLM judge.
- Human reviewer or rule engine version where applicable.
- Evaluation attempt ID and timestamp.
- Feedback/reason code and evidence refs.

### 10.3. Example Metric Verdict

~~~json
{
  "metricVerdictId": "verdict-factual-17",
  "evaluationId": "eval-judge-v2-781",
  "caseId": "POLICY-017",
  "attemptId": "POLICY-017-attempt-1",
  "metric": "factualCorrectness",
  "status": "FAIL",
  "reasonCode": "WRONG_POLICY_WINDOW",
  "rubricVersion": "support-rubric-v3",
  "judgeVersion": "judge-v2",
  "inputRefs": [
    "input-POLICY-017-v1",
    "answer-POLICY-017-1",
    "policy-v3#refund-pro"
  ],
  "evidenceRefs": [
    "secure://evidence/answers/POLICY-017-1",
    "artifact://policy/policy-v3/refund-pro"
  ],
  "feedback": "Answer states 30 days; current reference states 14 days."
}
~~~

Feedback is illustrative and must be appropriately sanitized/anonymized. Never use feedback as a high-cardinality metric label.

### 10.4. Judge Retries and Re-Evaluations Must Remain Distinct

Retrying the same judge/rubric on the same evidence after a timeout belongs to the same evaluation operation with its own attempt. Re-scoring with a new judge or rubric version is a new evaluation. Never overwrite old verdicts, since reviewers must see which exact result supported a report at approval time.

## 11. Lineage of Metrics, Traces, Tokens, and Cost

Quality reports must link to telemetry to diagnose regressions or cost spikes.

| Data | Required Link | Investigation Question |
| --- | --- | --- |
| End-to-end latency | run/case/attempt, request span | Which stage slowed the case down? |
| Retrieval latency | retrieval event/span | Is VectorStore or reranker slow? |
| Model latency | `modelCallId`/span | Which provider/model is slow? |
| Tool latency | `toolCallId`/backend operation | Which tool/backend is slow? |
| Token usage | `modelCallId` and provider usage | Which call consumed excess tokens? |
| Cost estimate | usage + price table version | Which rate card was applied? |
| Retry count | call/attempt + reason | Why were extra requests triggered? |
| Quality verdict | answer/context/reference refs | Why did it FAIL? |
| Trace | real `traceId`/`spanId` | Which technical execution chain relates? |

### 11.1. Never Attach High-Cardinality Data to Metrics

Metrics backends suit bounded-value labels such as `stage`, `provider`, `status`, `model_family`, and `suite`. Never put raw prompts, user IDs, case IDs, trace IDs, or parameterized URLs into metric labels.

Store IDs in reports/evidence stores; metrics can be analyzed by run/group through artifacts or appropriate query systems.

### 11.2. Traces and Evidence Stores Serve Different Roles

Traces are often sampled and have shorter retention than evidence artifacts. Evidence stores retain answers/context/reference refs per policy; traces explain timing and span relationships.

Record trace IDs when present, and explicit status when absent. Never reconstruct fake traces from logs or invent trace IDs. If traces expire while evidence remains, reports can still verify content while noting that span inspection is unavailable.

### 11.3. Cost Requires Storing Rate Cards and Methodology

An estimation formula:

\[
\mathrm{modelCost} =
\frac{\mathrm{inputTokens}\times\mathrm{inputPricePerMillion}}{10^6}
+
\frac{\mathrm{outputTokens}\times\mathrm{outputPricePerMillion}}{10^6}.
\]

For reproducibility, store provider/model, per-call token usage, currency, `priceTableVersion`, timestamp/region if pricing varies by them, and cache/retry accounting. Separate generation cost, evaluator cost, and infrastructure/tool cost.

## 12. Evidence Graphs and `derivedFrom` Relationships

A collection of disconnected JSON records is insufficient without explicit links. Represent lineage via nodes and edges.

### 12.1. Suggested Node Types

- `DATASET_SNAPSHOT`
- `REFERENCE_SOURCE`
- `CASE_INPUT`
- `PROMPT_TEMPLATE`
- `RENDERED_PROMPT`
- `RETRIEVAL_EVENT`
- `CONTEXT_ASSEMBLY`
- `MODEL_CALL`
- `TOOL_EVENT`
- `ANSWER_ARTIFACT`
- `EVALUATION`
- `METRIC_VERDICT`
- `TRACE`
- `REPORT_ARTIFACT`

### 12.2. Suggested Edge Types

| Edge | Meaning |
| --- | --- |
| `CONTAINS` | Dataset snapshot contains case |
| `DERIVED_FROM` | Artifact was produced from another input/artifact |
| `USED_BY` | Artifact was consumed by a downstream step |
| `EMITTED_BY` | Artifact produced by model/tool/evaluator |
| `EVALUATED_AGAINST` | Answer compared against reference |
| `OBSERVED_BY` | Operation observed by trace/metric |
| `AGGREGATED_INTO` | Verdict/case aggregated into report |
| `SUPERSEDES` | Newer artifact/version replaces prior version |
| `REDACTED_FROM` | Redacted copy created from original |

### 12.3. Graph Example

~~~mermaid
flowchart LR
    DS["Dataset snapshot"] --> CASE["Case input"]
    REF["Reference policy v3"] --> VERDICT["Factual verdict"]
    CASE --> PROMPT["Rendered prompt"]
    RET["Retrieved chunks"] --> CTX["Effective context"]
    PROMPT --> MC["Model call"]
    CTX --> MC
    MC --> ANSWER["Answer artifact"]
    ANSWER --> VERDICT
    CTX --> VERDICT
    RET --> RETRIEVAL["Retrieval evidence"]
    TOOL["Tool event"] --> ANSWER
    VERDICT --> CASEOUT["Case outcome"]
    CASEOUT --> REPORT["Report artifact"]
    TRACE["Trace spans"] -. "observes" .-> MC
    TRACE -. "observes" .-> RET
~~~

In real systems, the graph can be stored as relational foreign keys, document references, event logs, or a graph database. A dedicated graph database is not mandatory; what matters is that relationships are queryable and preserved when exporting reports.

## 13. Content Digests, Canonicalization, and Integrity

A digest checks whether artifact bytes changed since storage. However, a digest does not prove content is accurate, sources are authoritative, or the artifact came from a trusted pipeline.

### 13.1. Hashing Content

SHA-256 example:

~~~text
contentDigest = SHA256(artifactBytes)
sha256:3d7f... (illustrative)
~~~

Given identical input bytes, SHA-256 yields identical digests. When loading an artifact, recompute its digest and compare against the saved manifest/metadata.

### 13.2. Canonicalize Structured Data Before Hashing

JSON can represent identical data with different key ordering, whitespace, or escaping. Hashing arbitrary serialized JSON can give different digests for equivalent payloads.

Define canonical serialization: UTF-8 encoding, deterministic key ordering, number/null representation, Unicode normalization if needed, and stripping volatile fields like timestamps if the digest targets logical content only.

Never omit business-meaningful fields. Record `canonicalizationVersion` so readers know which rules produced the digest.

### 13.3. Java: Computing SHA-256 over Canonicalized Bytes

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ContentDigest {

    public static String sha256(byte[] canonicalBytes) {
        try {
            byte[] digest = MessageDigest
                    .getInstance("SHA-256")
                    .digest(canonicalBytes);

            return "sha256:" + HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(
                    "SHA-256 is required by the Java platform",
                    impossible);
        }
    }

    private ContentDigest() {}
}
~~~

This method accepts already-canonicalized bytes. It does not serialize objects or guarantee canonical JSON. Decouple canonicalization from hashing so each step can be tested independently.

### 13.4. Digests and Signatures Serve Different Purposes

Digests detect tampering relative to a trusted reference digest. When you must verify which system or authority issued an artifact, use digital signatures or MACs with securely managed keys. Never store signing keys inside reports. Hashing a file when an attacker can alter both file and digest proves nothing about origin.

## 14. Reports Must Trace Back to the Sources Producing Each Number

A summary metric should not be just `value: 0.91`. It must describe scope and the exact dataset used for computation.

Example:

~~~json
{
  "reportId": "report-candidate-v5-2026-05-18",
  "runId": "support-eval-candidate-v5",
  "metric": "factualCorrectnessPassRate",
  "value": 0.9286,
  "numerator": 455,
  "denominator": 490,
  "unit": "ratio",
  "denominatorDefinition": "Evaluated PASS + FAIL verdicts only",
  "datasetSnapshotRef": "artifact://datasets/support-regression/v5",
  "rubricVersion": "support-rubric-v3",
  "aggregationPolicyVersion": "aggregate-v2",
  "includedVerdictRefs": {
    "queryRef": "report-query:factual-pass-v2",
    "artifactRef": "artifact://reports/candidate-v5/factual-verdict-ids"
  },
  "excludedCounts": {
    "notEvaluated": 8,
    "technicalError": 2,
    "skipped": 0
  }
}
~~~

Numbers are illustrative. In real reports, numerator/denominator must match published rules; this example does not imply denominators always include `NOT_EVALUATED`.

### 14.1. Drilling Down from Summary to Case

When inspecting a metric, reviewers should be able to:

1. View numerator/denominator and aggregation policy.
2. Open the aggregated set of verdict IDs.
3. Filter by PASS/FAIL/NOT_EVALUATED.
4. Open the case outcome and accepted attempt.
5. Open evidence refs for answer, context, reference, and evaluator.
6. Open trace spans if traces remain available.
7. Inspect configs/versions from the manifest.

If a report stores only `queryRef` yet the query can no longer run because the data store changed, store a snapshot of the ID set or query result as required by policy.

### 14.2. The Failure List Also Needs Lineage

Each failure row needs at minimum `runId`, `caseId`, `attemptId`, metric, reason code, severity, rubric/judge version, and evidence refs. For RAG failures, add retrieval/context refs; for tool failures, add tool event/backend operation refs; for technical failures, add error stage and trace ref if available.

### 14.3. The Report Builder Is Also Part of Provenance

Two reports built from identical verdicts with different aggregation logic can yield different numbers. Record `reportBuilderVersion`, `outputSchemaVersion`, query/filter definitions, and generation timestamp. When re-exporting a report, create a new `reportId` or explicit revision; never silently replace an artifact already used for sign-off.

## 15. Missing Evidence: Explicitly Record What Cannot Be Traced

Not every system captures every piece of data. Sampling, provider metadata limits, privacy rules, storage expiration, or instrumentation gaps can leave evidence missing.

Use meaningful statuses:

| Evidence Status | Meaning |
| --- | --- |
| `AVAILABLE` | Artifact is retrievable and passes digest verification |
| `REDACTED` | Policy-redacted copy available; raw data may be restricted |
| `SAMPLED_OUT` | Not captured due to sampling policy |
| `NOT_CAPTURED` | Pipeline does not collect this field |
| `EXPIRED` | Past retention window or deleted per policy |
| `ACCESS_DENIED` | Artifact exists, but viewer lacks permission |
| `NOT_APPLICABLE` | Not applicable to this case |
| `UNKNOWN` | Status cannot be determined |

### 15.1. Missing Trace Does Not Mean Missing Answer

Trace sampling may drop spans while answers/evidence remain in the store. Reports can still draw content conclusions from surviving evidence while stating no trace is available for latency/span analysis.

### 15.2. Missing Effective Context Affects Groundedness

Without actual context, you cannot claim the answer was supported by any specific context. Groundedness verdicts should be `NOT_EVALUATED` or an evidence gap per the rubric. Never substitute expected/reference documents.

### 15.3. Missing Provider Usage Affects Cost

If a provider omits usage on a timeout, cost may be unknown. Reports should show `unknown`/`estimated` with the estimation method rather than defaulting to 0.

### 15.4. Missing Artifacts Must Trigger Integrity Warnings

If a manifest lists an artifact ref yet the artifact store returns not-found or digest mismatch, that is not merely a missing field. It is an integrity/provenance failure—flag the report as incomplete and consider blocking approval if the artifact is critical.

## 16. Privacy, Redaction, and Retention

Evidence lineage may contain prompts, conversation histories, document contexts, tool arguments, answers, and user data. Traceability does not mean everyone gets to view raw data.

### 16.1. Tiered Data Classification

| Tier | Examples | Suggested Access |
| --- | --- | --- |
| Report summary | Counts, rates, versions | Reviewers/engineering per scope |
| Operational metadata | Latency, tokens, status, trace IDs | SRE/engineering |
| Redacted evidence | Anonymized inputs/answers | Authorized QA/reviewers |
| Raw evidence | Verbatim prompts/context/tool payloads | Restricted need-to-know |
| Secrets | API keys, credentials, signing keys | Never store in evidence/reports |

### 16.2. Redaction Needs Separate Lineage

Never overwrite a raw artifact with its redacted version. Create a new artifact with:

- `derivedFrom` pointing to the raw artifact.
- `redactionProfile`/version.
- `redactedAt`.
- Digest of the redacted copy.
- Creating actor/process and access controls.

Raw and redacted artifacts can have different retention periods. When a raw artifact is purged per policy, lineage should retain `EXPIRED`/`DELETED_BY_POLICY` and valid minimal metadata.

### 16.3. Never Put Raw Content into Metric Tags

Never attach prompts, answers, user IDs, document content, or tool arguments to Micrometer tags. Tags can export to many backends and cause high cardinality. Keep artifact refs in an authorized system; log/trace attributes must also obey privacy and cardinality rules.

### 16.4. Access Logs for Viewing Evidence

For sensitive evidence, log audit events recording which user or service read an artifact, purpose, timestamp, and authorization outcome. Never write sensitive contents into the access log itself.

## 17. Reproducibility: Traceability Does Not Guarantee Bit-Identical Re-Runs

Distinguish four levels:

| Level | What Can Be Guaranteed? | Prerequisite |
| --- | --- | --- |
| **Traceability** | Know exact inputs, configs, evidence, and generation steps | Complete provenance refs |
| **Integrity** | Detect whether artifacts were altered | Digests/signatures and trusted metadata |
| **Re-executability** | Sufficient data to re-run a closely matched pipeline | Snapshots, dependencies, configs |
| **Bitwise reproducibility** | Byte-for-byte identical outputs | Deterministic env/model/runtime; rarely guaranteed on hosted providers |

A hosted model can change server-side implementation even when the requested model ID stays the same. Temperature 0 does not guarantee identical outputs across every provider. Retrieval can depend on index snapshots, ranking code, and dynamic data.

Therefore, prioritize **saving actual evidence** to explain what happened; save configs and snapshots to re-run when feasible. Never promise bitwise reproducibility when providers cannot pin revisions.

### 17.1. Re-Evaluation Differs from Re-Running Generation

To change a judge/rubric, re-score saved answers/contexts. To test a new prompt/model, start a new generation run. To measure stochasticity, run deliberate repeated attempts. Each operation has its own purpose and identifiers.

### 17.2. Provenance of Ground-Truth Changes

When policies change, new reference sources and dataset labels must carry versions, effective dates, approvals, and `supersedes` relationships. Historical reports must continue pointing to the exact standard used at evaluation time rather than silently updating to the latest document.

## 18. Java: Strongly Typed Provenance Model

The Java 17+ example models minimal identifiers and links. It is provider-neutral, not a built-in Spring AI class.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class EvaluationProvenance {

    public record ArtifactRef(
            String artifactId,
            String artifactType,
            String schemaVersion,
            String storageRef,
            String contentDigest,
            String evidenceStatus) {

        public ArtifactRef {
            Objects.requireNonNull(artifactId);
            Objects.requireNonNull(artifactType);
            Objects.requireNonNull(schemaVersion);
            Objects.requireNonNull(evidenceStatus);
        }
    }

    public record VersionSnapshot(
            String datasetVersion,
            String datasetDigest,
            String promptVersion,
            String modelProvider,
            String requestedModelId,
            String resolvedModelId,
            String pipelineVersion,
            String corpusVersion,
            String rubricVersion,
            String judgeVersion,
            String reportBuilderVersion) {}

    public record LineageEdge(
            String fromArtifactId,
            String relation,
            String toArtifactId) {}

    public record AttemptProvenance(
            String runId,
            String caseId,
            String attemptId,
            VersionSnapshot versions,
            List<ArtifactRef> inputs,
            List<ArtifactRef> outputs,
            List<LineageEdge> edges,
            String traceId,
            Instant startedAt,
            Instant endedAt) {

        public AttemptProvenance {
            Objects.requireNonNull(runId);
            Objects.requireNonNull(caseId);
            Objects.requireNonNull(attemptId);
            Objects.requireNonNull(versions);
            inputs = List.copyOf(inputs);
            outputs = List.copyOf(outputs);
            edges = List.copyOf(edges);
        }
    }

    public record MetricVerdictProvenance(
            String evaluationId,
            String verdictId,
            String metric,
            String status,
            String rubricVersion,
            String judgeVersion,
            List<String> inputArtifactIds,
            List<String> evidenceArtifactIds,
            String reasonCode) {

        public MetricVerdictProvenance {
            inputArtifactIds = List.copyOf(inputArtifactIds);
            evidenceArtifactIds = List.copyOf(evidenceArtifactIds);
        }
    }

    public record ReportProvenance(
            String reportId,
            String runId,
            String reportBuilderVersion,
            String outputSchemaVersion,
            List<String> sourceCaseOutcomeIds,
            List<String> sourceVerdictIds,
            List<ArtifactRef> reportArtifacts,
            Instant generatedAt) {

        public ReportProvenance {
            sourceCaseOutcomeIds = List.copyOf(sourceCaseOutcomeIds);
            sourceVerdictIds = List.copyOf(sourceVerdictIds);
            reportArtifacts = List.copyOf(reportArtifacts);
        }
    }

    private EvaluationProvenance() {}
}
~~~

### 18.1. Why Use `ArtifactRef`?

This record describes an artifact accessible via a storage reference without forcing raw bytes into every report. For instance, a report holds only a secure reference to a prompt, while authorized reviewers fetch it via an evidence service.

In real implementations, `evidenceStatus` should be an enum to prevent arbitrary strings. `storageRef` can be null when `NOT_CAPTURED`, yet field/status combinations must be validated.

### 18.2. Never Cram the Entire Graph into One Giant JSON

Store nodes/edges separately or save per-attempt manifests with refs. What matters is efficient querying by `runId`, `caseId`, `attemptId`, `artifactId`, `evaluationId`, and `reportId`.

## 19. Java: Validator Checking Lineage Completeness

A simple validator catches broken links before a report is published.

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class ProvenanceValidator {

    public record ValidationIssue(
            String code,
            String subjectId,
            String message) {}

    public static List<ValidationIssue> validate(
            EvaluationProvenance.AttemptProvenance attempt) {

        Set<String> artifactIds = new HashSet<>();
        for (var artifact : attempt.inputs()) {
            if (!artifactIds.add(artifact.artifactId())) {
                return List.of(new ValidationIssue(
                        "DUPLICATE_ARTIFACT_ID",
                        artifact.artifactId(),
                        "Artifact ID appears more than once"));
            }
        }
        for (var artifact : attempt.outputs()) {
            if (!artifactIds.add(artifact.artifactId())) {
                return List.of(new ValidationIssue(
                        "DUPLICATE_ARTIFACT_ID",
                        artifact.artifactId(),
                        "Artifact ID appears more than once"));
            }
        }

        var issues = new java.util.ArrayList<ValidationIssue>();

        for (var edge : attempt.edges()) {
            if (!artifactIds.contains(edge.fromArtifactId())) {
                issues.add(new ValidationIssue(
                        "LINEAGE_SOURCE_MISSING",
                        edge.fromArtifactId(),
                        "Edge source is not in the attempt artifact set"));
            }
            if (!artifactIds.contains(edge.toArtifactId())) {
                issues.add(new ValidationIssue(
                        "LINEAGE_TARGET_MISSING",
                        edge.toArtifactId(),
                        "Edge target is not in the attempt artifact set"));
            }
        }

        for (var output : attempt.outputs()) {
            if ("AVAILABLE".equals(output.evidenceStatus())
                    && (output.storageRef() == null
                    || output.contentDigest() == null)) {
                issues.add(new ValidationIssue(
                        "AVAILABLE_ARTIFACT_WITHOUT_REFERENCE_OR_DIGEST",
                        output.artifactId(),
                        "Available artifact requires a reference and digest"));
            }
        }

        return List.copyOf(issues);
    }

    private ProvenanceValidator() {}
}
~~~

This is a basic validator checking links within a single attempt's artifact set. Real systems must verify cross-attempt/reference refs, artifact store existence and permissions, digests, schema compatibility, parent run/case identities, and cycle rules if the graph must be acyclic.

### 19.1. Never Turn Missing Evidence into a False Validation Bug

If a trace is absent due to sampling, the record can be `SAMPLED_OUT` with no storage ref. Validators must check `evidenceStatus` rather than flagging every null ref as invalid. Conversely, an artifact claiming `AVAILABLE` without a ref/digest is an integrity failure.

## 20. JUnit: Testing Provenance and Report Links

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

class ProvenanceValidatorTest {

    private EvaluationProvenance.ArtifactRef artifact(
            String id, String status, String ref, String digest) {
        return new EvaluationProvenance.ArtifactRef(
                id, "ANSWER", "artifact-v1", ref, digest, status);
    }

    private EvaluationProvenance.AttemptProvenance attempt(
            List<EvaluationProvenance.ArtifactRef> inputs,
            List<EvaluationProvenance.ArtifactRef> outputs,
            List<EvaluationProvenance.LineageEdge> edges) {

        var versions = new EvaluationProvenance.VersionSnapshot(
                "dataset-v1", "sha256:dataset",
                "prompt-v1", "provider", "model-requested",
                "model-resolved", "pipeline-v1", "corpus-v1",
                "rubric-v1", "judge-v1", "report-v1");

        return new EvaluationProvenance.AttemptProvenance(
                "run-1", "case-1", "attempt-1",
                versions, inputs, outputs, edges, null,
                Instant.parse("2026-05-18T10:00:00Z"),
                Instant.parse("2026-05-18T10:00:01Z"));
    }

    @Test
    void validAvailableArtifactHasNoIssues() {
        var input = artifact(
                "input-1", "AVAILABLE", "secure://input/1", "sha256:1");
        var answer = artifact(
                "answer-1", "AVAILABLE", "secure://answer/1", "sha256:2");
        var edge = new EvaluationProvenance.LineageEdge(
                "input-1", "USED_BY", "answer-1");

        var issues = ProvenanceValidator.validate(
                attempt(List.of(input), List.of(answer), List.of(edge)));

        assertTrue(issues.isEmpty());
    }

    @Test
    void missingLineageTargetIsDetected() {
        var input = artifact(
                "input-1", "AVAILABLE", "secure://input/1", "sha256:1");
        var edge = new EvaluationProvenance.LineageEdge(
                "input-1", "USED_BY", "missing-answer");

        var issues = ProvenanceValidator.validate(
                attempt(List.of(input), List.of(), List.of(edge)));

        assertEquals(1, issues.size());
        assertEquals("LINEAGE_TARGET_MISSING", issues.get(0).code());
    }

    @Test
    void availableArtifactWithoutReferenceIsInvalid() {
        var answer = artifact("answer-1", "AVAILABLE", null, null);

        var issues = ProvenanceValidator.validate(
                attempt(List.of(), List.of(answer), List.of()));

        assertEquals(
                "AVAILABLE_ARTIFACT_WITHOUT_REFERENCE_OR_DIGEST",
                issues.get(0).code());
    }

    @Test
    void sampledOutTraceDoesNotRequireStorageReference() {
        var trace = new EvaluationProvenance.ArtifactRef(
                "trace-1", "TRACE", "trace-v1",
                null, null, "SAMPLED_OUT");

        var issues = ProvenanceValidator.validate(
                attempt(List.of(), List.of(trace), List.of()));

        assertTrue(issues.isEmpty());
    }
}
~~~

These tests verify the sample validator; they do not confirm Spring AI captured every event properly. Integration tests must verify actual instrumentation, artifact persistence, trace correlation, and access control.

## 21. Spring AI Observability and Correlation

Spring AI integrates observations with the Spring/Micrometer ecosystem; depending on version, provider, configuration, and instrumented components, operations such as `ChatClient`/`ChatModel`, `VectorStore`, and tool execution can be observed.

### 21.1. Observations/Traces Are Not a Complete Provenance Store

Observations provide operation names, low-cardinality metadata, timings, errors, and trace contexts. However, full prompts, contexts, document contents, or tool arguments generally should not be attached to span attributes due to privacy and cardinality.

Good design:

- Use observations/traces to describe operations and timing.
- Use `runId`, `caseId`, and `attemptId` as correlation metadata where permitted by cardinality/privacy policies.
- Store content/evidence in an access-controlled artifact store.
- Link real trace IDs into attempt records when provided by the tracing backend.
- Keep explicit status if a trace was sampled out or expired.

### 21.2. Cross-Layer Correlation

As a request flows through `ChatClient`, `VectorStore`, `ChatModel`, and tool backends, maintain correlation between operations and the attempt. When calling external services over HTTP, propagate trace context via configured tracing standards—never invent arbitrary trace IDs or inject IDs into prompt contents.

### 21.3. Metric Tags and Artifact References

Use bounded-cardinality labels like `stage`/`provider`/`status`/`suite`. To investigate specific cases, query reports or evidence indices by `caseId`/`attemptId`. Never turn every case into a separate metrics time series.

### 21.4. Trace Sampled Out Yet Attempt Remains Traceable

An attempt record can carry `traceStatus=SAMPLED_OUT` and `traceRef=null` while answer/context/evaluator artifacts remain intact. Reports should still allow inspecting content evidence while stating span analysis is unavailable.

## 22. Guaranteeing End-to-End Lineage During Report Generation

A report bundle can include:

~~~text
evaluation-reports/
  <report-id>/
    report-manifest.json
    run-manifest.json
    summary.json
    case-outcomes.jsonl
    metric-verdicts.jsonl
    failure-list.jsonl
    evidence-index.jsonl
    lineage-edges.jsonl
    telemetry-summary.json
    report.md
~~~

This is a suggested layout. Raw evidence can reside in a separate store; `evidence-index.jsonl` holds only refs, digests, statuses, and permissions. Avoid duplicating sensitive data into the report bundle.

### 22.1. Report Manifest

Store:

- `reportId`, `runId`, generation timestamp.
- Report builder version and output schema version.
- Run manifest ref/digest.
- Aggregation query/policy version.
- List of artifact IDs or snapshot refs consumed.
- Counts of records read, skipped, and errored.
- Content digest of each output artifact.
- Approval/review metadata if the report is used for release.

### 22.2. Checking Counts and Links

Before marking a report complete:

1. Total case outcomes match the planned dataset scope or explain gaps.
2. All verdict refs used by the summary exist.
3. Every failure row has case/attempt and reason.
4. `AVAILABLE` artifact refs are readable and match digests.
5. `REDACTED` artifacts point to valid redacted copies.
6. Trace refs are validated against retention/backend when traces are claimed.
7. `NOT_CAPTURED`/`EXPIRED`/`SAMPLED_OUT` are never presented as `AVAILABLE`.
8. Report schema version and builder version are recorded.
9. Summary numerators/denominators can be recomputed from source records.
10. Report artifact digests are saved in the report manifest.

### 22.3. Immutable Reports and Revisions

Reports used to approve a release must stay immutable. If labels are fixed, aggregation rules change, or evaluators re-run, create a new report revision/`reportId` with `supersedes` or `re-evaluates` links. Never overwrite approved history.

## 23. Investigation Workflow from a Regression Report

Suppose a report shows factual correctness dropped. An investigation can proceed in order:

1. Open the metric definition and verify numerator/denominator, dataset, rubric, judge, and aggregation policy.
2. Retrieve the aggregated FAIL verdicts and case IDs.
3. Pick a high-severity case and open its accepted attempt.
4. Inspect input/conversation refs and prompt template/rendered prompt refs.
5. Inspect actual retrieved documents, ranks, filters, and corpus/index versions.
6. Open the effective context ref to inspect the exact content sent to the model.
7. Inspect model call records, model metadata, parameters, answer, and usage.
8. If tools ran, inspect requested tool, arguments, authorization, result, and postconditions.
9. Open the evaluator record, rubric, judge version, feedback, and reference facts.
10. Inspect trace spans if still retained to locate per-stage latency/errors.
11. Compare against the baseline attempt for the same case.
12. Record the verified root cause or leave the hypothesis marked unconfirmed.

### 23.1. Example RAG Case

Report: POLICY-017, factual correctness FAIL.

| Evidence | Baseline | Candidate |
| --- | --- | --- |
| Corpus version | `policy-v3` | `policy-v3` |
| Retrieved top-1 | `policy-v3#refund-pro` | `faq-v2#refund` |
| Effective context | Contains 14-day clause | Contains outdated 30-day FAQ |
| Answer | 14 days | 30 days |
| Factual verdict | PASS | FAIL |

Hypothesis: candidate changed filters/ranking, prioritizing the outdated FAQ. That is an investigation lead; verify by inspecting actual query, filters, index metadata, and the context artifact.

### 23.2. Example Tool Case

Report: ORDER-004, tool contract FAIL.

- Input ref identifies the pseudonymized user/session.
- Model call record shows which tool was proposed.
- Tool event shows arguments and schema version.
- Authorization record shows backend ALLOW/DENY decision.
- Backend result ref shows the actual state.
- Final answer ref shows how the model interpreted the result.
- Trace ref (if any) shows backend and model call timings.

This lets the team distinguish whether the model picked the wrong tool, mapped arguments wrongly, the backend properly denied access, or the model misinterpreted the tool result.

## 24. Auditing, Governance, and Change Control

For release-gating reports, audits must show who generated/approved them, which inputs were used, and any subsequent changes.

An approval record can store:

~~~json
{
  "approvalId": "approval-104",
  "reportId": "report-candidate-v5-2026-05-18",
  "decision": "APPROVED_WITH_CONDITIONS",
  "reviewerRef": "team-reviewer-identity",
  "approvedAt": "2026-05-19T08:30:00Z",
  "conditions": [
    "Monitor factual correctness in canary",
    "Retain critical-case evidence for review"
  ],
  "reportDigest": "sha256:..."
}
~~~

Hypothetical example; `reviewerRef` should come from an authorized identity system rather than putting personal emails in public artifacts unnecessarily.

### 24.1. Audit Events Should Be Append-Only

Events for manifest creation, attempt persistence, verdict scoring, redaction, report export, approval, revocation, or retention deletion should capture actor/service, action, object ref, and timestamp. Only authorized owners may edit labels or change source facts; changes require a new version and rationale.

### 24.2. Never Let Evidence Links Become Unlimited Access

Signed URLs expire; reports should point to artifact IDs through an authorization service rather than embedding long-lived bearer-token URLs. Whenever a viewer opens a link, enforce permissions at access time.

### 24.3. Retention Must Align with Lineage

When raw inputs are purged per retention rules, keep permitted minimal metadata showing the artifact expired by policy. Never keep digests/refs as a loophole to bypass deletion requests. For long-term audits, retain only fields permitted by policy and legal rules.

## 25. Common Mistakes

**Saving only summary scores.** Cannot trace which cases caused shifts.

**Saving only prompt templates.** Does not reveal the actual prompt/context sent to the model.

**Using expected documents instead of actual retrieved/effective context.** Hides retrieval failures and corrupts groundedness.

**Using trace IDs instead of attempt IDs.** One case can have multiple traces or none due to sampling.

**Assuming a successful trace proves an accurate answer.** Traces describe technical execution paths, not ground truth.

**Putting raw prompts/context in metric tags.** Causes high cardinality and data leak risks.

**Not versioning judges/rubrics/report builders.** Cannot tell whether score shifts came from scoring or aggregation changes.

**Using `latest`/`stable` aliases as snapshots.** Configurations can shift silently.

**Hashing data without canonicalization.** Digests mismatch due to formatting or omit meaningful fields.

**Treating digests as proof of content correctness.** Hashes only verify byte integrity against a trusted digest.

**Conflating `NOT_CAPTURED` with `NOT_APPLICABLE`.** Reviewers mistake missing evidence for irrelevance.

**Overwriting old answers/verdicts on retries or re-evaluations.** Destroys history and breaks auditability of approved reports.

**Putting tool secrets or personal data into reports.** Violates access controls and risks exposure.

**Keeping reports while deleting all source records without retention design.** Links break with no explanation.

## 26. Hands-On Exercise: Tracing a Verdict Back to Inputs and Evidence

**Scenario:** a Spring AI chatbot using RAG for policies and a `getOrderStatus` tool. A candidate report shows `POLICY-017` failed factual correctness, `ORDER-004` failed tool contract, and p95 latency rose.

### Part A — Creating Manifest and Identifiers

1. Build a run manifest recording dataset snapshot/digest, prompt, model, pipeline, corpus/index, tool schema, rubric/judge, and report builder.
2. Choose stable IDs for run, case, attempt, model call, tool call, artifacts, and verdicts.
3. Record schema version and canonicalization version.

**Output:** immutable manifest and ID registry for the run.

### Part B — Capturing a Complete RAG Case

For `POLICY-017`, record input ref, rendered prompt ref, retrieval query/results, selected chunks, effective context ref, model call/answer, reference source, and evaluator verdict. Verify every artifact has matching parent/`derivedFrom` links.

**Output:** end-to-end lineage from dataset to factual verdict.

### Part C — Capturing a Tool Case

For `ORDER-004`, record the model call proposing the tool, schema version, arguments ref, authorization decision, backend operation/result, final answer, and metric verdict. Test an expected `DENY` case.

**Output:** tool event provenance and traceable authorization.

### Part D — Connecting Telemetry

Link real trace/span IDs if present, model/retrieval/tool latency, token usage, and cost estimates to the attempt. For sampled-out traces or missing provider usage, record the appropriate missing status.

**Output:** telemetry summary with clear sources and measurement scope.

### Part E — Building Drill-Down Reports

Export summary, case outcomes, verdicts, failure list, evidence index, and lineage edges. Drill down from factual pass-rate to verdict ID, case, attempt, effective context, and reference. Verify report builder/aggregation versions.

**Output:** traceable report bundle.

### Part F — Testing Integrity and Access Controls

Compute SHA-256 over canonicalized bytes and verify digests when reading artifacts. Test a tampered artifact, a missing ref, a sampled-out trace, and an access-denied artifact. Confirm the report displays exact statuses without inventing fake evidence.

**Output:** validation report, access policy, and missing-evidence inventory.

### Acceptance Checklist

- [ ] Manifest includes run ID and snapshots/versions/digests for key inputs.
- [ ] Every case and attempt has a stable ID.
- [ ] Prompt templates are separated from effective prompts/context.
- [ ] Actual retrieval results and effective context have separate refs.
- [ ] Model calls, parameters, responses, and usage are linked.
- [ ] Tool calls capture schema, arguments, authorization, and result provenance.
- [ ] Verdicts include rubric/judge versions and input/evidence refs.
- [ ] Report metrics specify numerators, denominators, and aggregation policies.
- [ ] Failure list traces down to attempts and evidence.
- [ ] Trace refs use real IDs or explicit missing statuses.
- [ ] Metric tags never contain raw prompts, user IDs, or case IDs.
- [ ] Artifact digests specify a defined canonicalization version.
- [ ] Digests are verified on read without claiming hashes prove factual accuracy.
- [ ] Redaction creates new artifacts with lineage.
- [ ] Access/retention policies govern both raw and redacted evidence.
- [ ] Report builder/schema versions are saved.
- [ ] Missing/expired/sampled-out evidence is never presented as `AVAILABLE`.
- [ ] Approved reports are never silently overwritten.

### Self-Check Questions

1. How does provenance differ from lineage?
2. Why does a successful trace not prove factual correctness PASS?
3. Is a prompt template enough to reconstruct the exact request the model received?
4. How do retrieved document IDs differ from effective context?
5. When a judge scores an answer, which artifact refs must be recorded?
6. Why are `attemptId` and `traceId` not interchangeable?
7. If a provider does not expose a resolved model revision, what should the manifest record?
8. Does a content digest prove reference facts are business-accurate?
9. Why canonicalize JSON before hashing?
10. When a trace is sampled out while answer/context remain, what can still be audited?
11. When effective context is missing, how should groundedness be reported?
12. How do you link p95 latency to a specific case's model calls and tool spans?
13. Why does the report builder version affect summary explainability?
14. Should redaction overwrite raw artifacts or create new artifacts with `derivedFrom`?
15. When raw evidence exceeds retention, what status should the report show?
16. How do you verify a failure row was properly included in the summary?
17. Why never put case IDs and trace IDs into metric labels?
18. If the judge version changes, should you retry the evaluator or create a new evaluation?

## 27. Summary

A Spring AI evaluation report can only be trusted and investigated when **every conclusion has a path back to the sources that produced it**. The run manifest identifies the dataset, prompt, model, corpus/index, tool schema, rubric, judge, and report builder. Case/attempt provenance records actual inputs, retrieval, effective context, model calls, tool events, answers, and verdicts. The evidence graph links artifacts via IDs and `DERIVED_FROM`, `USED_BY`, `EVALUATED_AGAINST`, and `AGGREGATED_INTO` relationships.

Metrics and traces add an operational view without replacing content evidence. Traces can be sampled out; providers may omit resolved revisions or usage; raw evidence may be redacted or expire. Those limits must be recorded explicitly. Digests detect byte changes against trusted metadata yet never prove data accuracy. Re-execution likewise cannot guarantee byte-identical outputs when external models/providers change.

When reports preserve `runId`, `caseId`, `attemptId`, `artifactId`, `evaluationId`, versions, digests, access controls, and complete lineage, reviewers can trace from any metric straight to the exact input, context, answer, reference, evaluator, and trace behind the result. That is the foundation for explaining regressions, auditing release decisions, and improving quality across prompt, model, and pipeline iterations.

### References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [Java — MessageDigest](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
