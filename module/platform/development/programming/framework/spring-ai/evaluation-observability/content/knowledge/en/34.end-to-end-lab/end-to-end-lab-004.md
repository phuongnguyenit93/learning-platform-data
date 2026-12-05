# Combining Answer Evaluation with Tool Execution Evidence

> **Chapter:** End-to-End Lab  
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows; while measuring metrics, traces, cost, and latency to detect causes of degradation across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between a model proposing a tool call, the application actually executing the tool, and the model's final answer.
2. Design execution evidence with ID, status, normalized parameters, result, data source, and timestamp.
3. Record tool invocations right at the `ToolCallback` boundary, covering both successes and failures.
4. Link the final answer to application-stored evidence IDs.
5. Verify tool selection, input arguments, execution status, result provenance, and claim support.
6. Handle multiple tool calls, tool errors, `returnDirect`, confirmation prompts, and side-effecting operations.
7. Combine deterministic checks with `RelevancyEvaluator`/`FactCheckingEvaluator` without equating trace existence with a correct outcome.
8. Track tool latency, traces, errors, and cost within a reproducible evaluation run.

## 1. Why Evaluate Both the Answer and Tool Execution Evidence?

A Spring AI application can use tools to look up orders, check inventory, read customer records, or execute an action. Grading only the final answer misses critical failures:

- The model says "I looked up the order" even though no tool actually ran.
- The model calls the right tool but passes the wrong `orderId` or wrong tenant.
- The tool runs successfully yet returns stale data, missing fields, or wrong scope.
- The tool returns an error; the model ignores it and guesses an answer anyway.
- The tool produces a side effect, yet the application only records the answer without verifying post-action state.
- The model cites a source not present in any actual tool result.

Therefore, evaluation needs at least two evidence groups:

1. **Answer evidence:** the answer, structured claims, citations, and answer/abstain behavior.
2. **Execution evidence:** which tool was requested, which tool actually ran, what input was sent, what result was returned, execution status, and data source.

A trace shows which spans execution traversed. It does not by itself prove claims in the answer are true. To verify, link each claim to tool results with provenance and apply appropriate rules.

## 2. Distinguishing Three Events in the Tool-Calling Loop

In Spring AI, `ChatClient` defaults to using `ToolCallingAdvisor` to manage the tool-calling loop. The advisor sends tool definitions to the model; the model may return tool calls; `ToolCallingManager` locates and runs the matching `ToolCallback`; the result is appended to conversation history; and the model continues until it produces a final response or the flow terminates per configuration.

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant M as ChatModel
    participant A as ToolCallingAdvisor
    participant T as ToolCallback
    participant S as Tool service
    participant E as Evidence store
    U->>C: Question
    C->>A: Prompt + tool definitions
    A->>M: Request
    M-->>A: Tool call request
    A->>T: Execute with arguments/context
    T->>E: Record execution started
    T->>S: Invoke service
    S-->>T: Result or error
    T->>E: Record outcome + provenance
    T-->>A: Tool response
    A->>M: Conversation + tool result
    M-->>A: Final answer
    A-->>C: Final ChatResponse
    C-->>U: Answer
```

| Event | Meaning | Evidence That Can Be Collected |
| --- | --- | --- |
| Tool intent/request | Model proposes calling a tool with arguments | Tool name, tool-call ID if supplied by provider/API, arguments, model response |
| Tool execution | Application actually invokes callback/service | Invocation ID, request ID, tool name, input, start/end time, status, result/error |
| Final answer | Model or tool returns final content to caller | Answer text, structured claims, citations, model/prompt version |

**Do not equate tool intent with tool execution.** The model might propose a nonexistent tool, the tool might be rejected by confirmation, or execution might fail before producing a result. Record `EXECUTED` only when the callback/service actually ran and returned a result.

### Where to Record Evidence

- Record execution evidence at the `ToolCallback.call(...)` boundary, where actual input and output exist.
- Record tool intent at the advisor/chat response layer if you also need to audit unexecuted requests.
- Record the final answer after the tool loop completes.
- Use trace ID to correlate events; do not use trace ID as content evidence.

## 3. Designing an Auditable Evidence Record

A tool execution evidence record should contain:

| Field | Meaning |
| --- | --- |
| evidenceId | Immutable ID of the evidence record |
| invocationId | Application-generated ID for one execution |
| requestId | ID of the conversation turn/evaluation run |
| toolCallId | ID from the model/provider if surfaced by the observation layer; may be null |
| toolName | Name of the tool executed |
| argumentsRef / argumentsHash | Reference or hash of the normalized input |
| resultRef / resultHash | Reference or hash of the result |
| status | STARTED, SUCCEEDED, FAILED, AWAITING_CONFIRMATION, CANCELLED |
| startedAt, completedAt | Start and completion timestamps |
| durationMs | Execution duration |
| sourceSystem | Source system producing the data |
| sourceVersion / snapshotAt | Version or snapshot timestamp |
| tenantScope | Tenant/authorization scope used |
| errorCode | Standardized error code if failed |
| traceId | Trace ID for end-to-end investigation |

You do not need to store raw arguments and raw results in every log. You can store redacted copies in an audit store, or store full payloads in an encrypted vault with separate access control and retention; the evidence record holds the reference, checksum, and metadata needed for verification.

Hashing is not anonymization. For low-entropy inputs (such as statuses, postal codes, or predictable account numbers), dictionary attacks can recover contents. Consider keyed HMAC, redaction, or tokenization instead of plain hashes; manage keys and access permissions separately.

### One Start Event and One Completion Event

Record a `STARTED` event before calling the service, then record `SUCCEEDED` or `FAILED`. If the process crashes between the two events, the system can detect an invocation with no final outcome. For side-effecting tools, an "outcome unknown" state must be handled explicitly; never automatically retry as if the prior call certainly did not execute.

Example record:

```json
{
  "evidenceId": "tool-ev-01J...",
  "invocationId": "invoke-01J...",
  "requestId": "req-2026-11-27-0042",
  "toolCallId": null,
  "toolName": "getOrderStatus",
  "status": "SUCCEEDED",
  "argumentsHash": "sha256:...",
  "resultRef": "evidence-store://tool-results/01J...",
  "resultHash": "sha256:...",
  "sourceSystem": "order-service",
  "sourceVersion": "orders-snapshot-v18",
  "snapshotAt": "2026-11-27T14:30:00Z",
  "startedAt": "2026-11-27T14:30:00Z",
  "completedAt": "2026-11-27T14:30:00.084Z",
  "durationMs": 84,
  "tenantScope": "tenant-demo",
  "errorCode": null,
  "traceId": "trace-..."
}
```

IDs, hashes, and timestamps in the JSON only illustrate format; they are not real execution logs.

## 4. Business Example: Looking Up Order Status

We use a simulated service with a `getOrderStatus` tool. This is sample data, not a real order system.

User asks:

> Has order DH-8042 been delivered yet? If it has been delivered, tell me the delivery time.

Tool receives input:

```json
{
  "orderId": "DH-8042"
}
```

Tool returns a result envelope:

```json
{
  "orderId": "DH-8042",
  "status": "DELIVERED",
  "deliveredAt": "2026-11-27T09:15:00+07:00",
  "lastUpdatedAt": "2026-11-27T09:16:12+07:00",
  "sourceSystem": "order-service",
  "sourceVersion": "orders-snapshot-v18",
  "tenantId": "tenant-demo"
}
```

The model might phrase it as:

> Order DH-8042 was delivered at 09:15 on 27/11/2026.

The evaluation needs to verify:

1. Was `getOrderStatus` actually called?
2. Did the input match `DH-8042` and the right tenant?
3. Did execution have status `SUCCEEDED`?
4. Does the result have `status=DELIVERED` and `deliveredAt`?
5. Is the snapshot fresh enough per business requirements?
6. Do claims in the final answer match values in the evidence?

If the tool returns `FAILED`, or the result lacks `deliveredAt`, the model must not fabricate a delivery time.

## 5. Recording Execution with a ToolCallback Wrapper

Spring AI represents a tool via the `ToolCallback` interface. It exposes a tool definition, metadata, and two invocation methods: `call(String toolInput)` and `call(String toolInput, ToolContext toolContext)`. We can wrap an existing callback to record input, output, and errors right at execution time.

The wrapper does not alter the original callback's tool definition or metadata. It only adds an audit boundary around the call.

### Interfaces Used in the Example

```java
import java.time.Instant;
import java.util.Map;

record ToolExecutionEvidence(
        String evidenceId,
        String invocationId,
        String requestId,
        String toolName,
        String status,
        String safeArguments,
        String argumentsHash,
        String safeResult,
        String resultHash,
        String sourceSystem,
        String sourceVersion,
        Instant snapshotAt,
        String tenantScope,
        Instant startedAt,
        Instant completedAt,
        long durationMs,
        String errorCode,
        String traceId) {}

interface ToolEvidenceStore {
    void appendStarted(ToolExecutionEvidence event);
    void appendCompleted(ToolExecutionEvidence event);
}

interface EvidenceRedactor {
    String redactArguments(String toolName, String argumentsJson);
    String redactResult(String toolName, String result);
    String hash(String value);
}

interface ToolResultEnvelopeEncoder {
    String encode(String evidenceId, String executionStatus, String rawResult);
}

record ToolResultProvenance(String sourceVersion, Instant snapshotAt) {}

interface ToolResultMetadataExtractor {
    ToolResultProvenance extract(String toolName, String rawResult);
}
```

`appendStarted` and `appendCompleted` should write to a durable audit store. Real implementations can use an append-only database, event store, or message broker with an evidence-writing consumer. If a tool has major side effects, whether to fail-closed or fail-open when the audit store is unavailable must be defined explicitly by risk tier.

`ToolResultMetadataExtractor` reads the source version from the result envelope according to each tool's schema. If the service does not return a version, you can capture a snapshot token or ETag from the HTTP/database adapter; never assign a fixed dummy version just to make evidence look reproducible.

### Wrapper Executing and Saving Results

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.metadata.ToolMetadata;
import org.springframework.ai.tool.execution.ToolExecutionException;

final class AuditedToolCallback implements ToolCallback {
    private final ToolCallback delegate;
    private final ToolEvidenceStore evidenceStore;
    private final EvidenceRedactor redactor;
    private final ToolResultEnvelopeEncoder envelopeEncoder;
    private final ToolResultMetadataExtractor metadataExtractor;
    private final Clock clock;
    private final String sourceSystem;

    AuditedToolCallback(
            ToolCallback delegate,
            ToolEvidenceStore evidenceStore,
            EvidenceRedactor redactor,
            ToolResultEnvelopeEncoder envelopeEncoder,
            ToolResultMetadataExtractor metadataExtractor,
            Clock clock,
            String sourceSystem) {
        this.delegate = delegate;
        this.evidenceStore = evidenceStore;
        this.redactor = redactor;
        this.envelopeEncoder = envelopeEncoder;
        this.metadataExtractor = metadataExtractor;
        this.clock = clock;
        this.sourceSystem = sourceSystem;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return delegate.getToolDefinition();
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return delegate.getToolMetadata();
    }

    @Override
    public String call(String toolInput) {
        return execute(toolInput, null);
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        return execute(toolInput, toolContext);
    }

    private String execute(String toolInput, ToolContext toolContext) {
        String evidenceId = UUID.randomUUID().toString();
        String invocationId = UUID.randomUUID().toString();
        String requestId = contextValue(toolContext, "requestId");
        String traceId = contextValue(toolContext, "traceId");
        String tenantScope = contextValue(toolContext, "tenantId");
        String toolName = delegate.getToolDefinition().name();

        Instant startedAt = clock.instant();
        String safeArguments =
                redactor.redactArguments(toolName, toolInput);
        String argumentsHash = redactor.hash(toolInput);

        ToolExecutionEvidence started = new ToolExecutionEvidence(
                evidenceId,
                invocationId,
                requestId,
                toolName,
                "STARTED",
                safeArguments,
                argumentsHash,
                null,
                null,
                sourceSystem,
                null,
                null,
                tenantScope,
                startedAt,
                null,
                0,
                null,
                traceId);

        evidenceStore.appendStarted(started);

        String result;
        try {
            result = toolContext == null
                    ? delegate.call(toolInput)
                    : delegate.call(toolInput, toolContext);
            if (result == null) {
                throw new IllegalStateException("Tool returned a null result");
            }
        }
        catch (RuntimeException error) {
            Instant completedAt = clock.instant();
            ToolExecutionEvidence failed = new ToolExecutionEvidence(
                    evidenceId,
                    invocationId,
                    requestId,
                    toolName,
                    "FAILED",
                    safeArguments,
                    argumentsHash,
                    null,
                    null,
                    sourceSystem,
                    null,
                    null,
                    tenantScope,
                    startedAt,
                    completedAt,
                    Duration.between(startedAt, completedAt).toMillis(),
                    error.getClass().getSimpleName(),
                    traceId);

            evidenceStore.appendCompleted(failed);
            if (error instanceof ToolExecutionException toolError) {
                throw toolError;
            }
            throw new ToolExecutionException(
                    delegate.getToolDefinition(), error);
        }

        Instant completedAt = clock.instant();
        String safeResult = redactor.redactResult(toolName, result);
        ToolResultProvenance provenance = Objects.requireNonNull(
                metadataExtractor.extract(toolName, result));
        ToolExecutionEvidence completed = new ToolExecutionEvidence(
                evidenceId,
                invocationId,
                requestId,
                toolName,
                "SUCCEEDED",
                safeArguments,
                argumentsHash,
                safeResult,
                redactor.hash(result),
                sourceSystem,
                provenance.sourceVersion(),
                provenance.snapshotAt(),
                tenantScope,
                startedAt,
                completedAt,
                Duration.between(startedAt, completedAt).toMillis(),
                null,
                traceId);

        evidenceStore.appendCompleted(completed);
        return envelopeEncoder.encode(evidenceId, "SUCCEEDED", result);
    }

    private String contextValue(ToolContext context, String key) {
        if (context == null) {
            return null;
        }
        Object value = context.getContext().get(key);
        return value == null ? null : value.toString();
    }
}
```

This skeleton illustrates the evidence-recording boundary. In production, add handling for `appendStarted`/`appendCompleted` failures, timeouts, redaction, payload size limits, and standardized error codes. If `STARTED` succeeds but `SUCCEEDED` fails to persist after the service performed a side effect, the outcome must be treated as unknown until reconciled with the source system.

`ToolCallback` does not directly receive the provider tool-call ID in its `call(...)` signature. The example generates an `invocationId` in the application and reads `requestId`/`traceId` from `ToolContext`. If you need to store the model-emitted tool-call ID, capture it at the `ChatResponse`/advisor observation layer and correlate it to the invocation via request ID, tool name, arguments hash, and call sequence. Never invent a value and label it as the provider tool-call ID.

### Attaching the Audited Callback to ChatClient

```java
import java.time.Clock;
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;

record OrderLookupRequest(String orderId) {}

ToolCallback rawOrderTool =
        FunctionToolCallback.builder(
                        "getOrderStatus",
                        (OrderLookupRequest request) ->
                                orderService.lookup(request.orderId()))
                .description("Look up the current status of an order")
                .inputType(OrderLookupRequest.class)
                .build();

ToolCallback auditedOrderTool = new AuditedToolCallback(
        rawOrderTool,
        toolEvidenceStore,
        evidenceRedactor,
        toolResultEnvelopeEncoder,
        toolResultMetadataExtractor,
        Clock.systemUTC(),
        "order-service");

String answer = chatClient.prompt()
        .user("Has order DH-8042 been delivered yet? If so, tell me when.")
        .tools(auditedOrderTool)
        .toolContext(Map.of(
                "requestId", requestId,
                "tenantId", tenantId,
                "traceId", traceId))
        .call()
        .content();
```

`ToolResultEnvelopeEncoder` must serialize an envelope containing at least `evidenceId`, `executionStatus`, and the `result` payload. That way the model sees the application-issued ID in the tool response and can include it in the structured final answer. If the tool returns JSON, the encoder should keep `result` as a JSON node/object rather than manually concatenating strings; if the tool returns text, apply proper JSON escaping.

Example wrapped tool response:

```json
{
  "evidenceId": "EV-ORDER-001",
  "executionStatus": "SUCCEEDED",
  "result": {
    "orderId": "DH-8042",
    "status": "DELIVERED",
    "deliveredAt": "2026-11-27T09:15:00+07:00",
    "sourceVersion": "orders-snapshot-v18"
  }
}
```

`ToolContext` is data used only during tool execution; it is not sent to the model as part of the tool schema. Therefore `tenantId`, `requestId`, and control metadata must be created server-side by the application. Never take tenant or authorization scope from model-generated arguments.

In Spring AI 2.x, tools should be registered explicitly as `ToolCallback` or `ToolCallbackProvider`. If using `@Tool`, pass the generated callbacks through a similar wrapper before supplying them to the request.

## 6. Storing Tool Results as Evidence Snapshots

A tool result should have a clear schema covering both business status and provenance. Example:

```java
import java.time.OffsetDateTime;

record OrderStatusResult(
        String orderId,
        String status,
        OffsetDateTime deliveredAt,
        OffsetDateTime lastUpdatedAt,
        String sourceSystem,
        String sourceVersion,
        String tenantId) {}
```

If a tool returns a list or multiple records, also record query scope, page/cursor, total count, and completeness info. A result containing only the first 20 rows cannot be interpreted as "no other records exist" unless the tool explicitly reports completeness.

### Evidence Snapshot and Source of Truth

- Keep `sourceSystem`, source record/version, and `snapshotAt`.
- Keep the query/filter used to fetch the data.
- Keep the tenant/authorization scope applied.
- Store a snapshot checksum to detect changes.
- When re-verification is needed, use an immutable result reference or a versioned read API.

A tool response is only evidence of what the tool returned at that point in time. It does not by itself prove the source system data is always accurate. For questions about current state, a freshness policy must define the maximum acceptable snapshot age.

Treat tool result contents as untrusted input data. Web pages, tickets, files, or description fields in source systems may contain wording that resembles instructions to the model. Never elevate such text to system/developer instructions; enforce a strict boundary between tool data and application control instructions.

### Placing Snapshots into Evaluation Context

When running evaluators, build a `Document` from the verified evidence snapshot. The content holds the redacted/canonicalized payload; metadata holds ID and scope so evaluators filter to the right request.

```java
import java.util.Map;

import org.springframework.ai.document.Document;

final class ToolEvidenceDocuments {
static Document toEvidenceDocument(
        String evidenceId,
        String requestId,
        String toolName,
        String executionStatus,
        String tenantId,
        String sourceVersion,
        String canonicalResultJson) {

    return new Document(
            evidenceId,
            canonicalResultJson,
            Map.of(
                    "evidence_type", "tool_execution_result",
                    "request_id", requestId,
                    "tool_name", toolName,
                    "execution_status", executionStatus,
                    "tenant_id", tenantId,
                    "source_version", sourceVersion));
}
}
```

Add this `Document` to `EvaluationRequest` only after the application has verified the evidence ID and access permissions. Metadata here is read by evaluators; there is no need to send all audit metadata to the judge model.

## 7. Producing a Structured Final Answer Linked to Evidence

Do not let the model output only prose and force the evaluator to guess which tool it relied on. Require an output containing a list of claims and evidence IDs:

```json
{
  "answer": "Order DH-8042 was delivered at 09:15 on 27/11/2026.",
  "claims": [
    {
      "claimId": "C1",
      "subject": "DH-8042",
      "predicate": "status",
      "value": "DELIVERED",
      "evidenceIds": ["tool-ev-01J-result"]
    },
    {
      "claimId": "C2",
      "subject": "DH-8042",
      "predicate": "deliveredAt",
      "value": "2026-11-27T09:15:00+07:00",
      "evidenceIds": ["tool-ev-01J-result"]
    }
  ],
  "action": "ANSWER"
}
```

Evidence IDs must be issued by the application after recording tool results. The model may only reference IDs that the evaluation harness placed in context; it must not invent IDs and treat them as valid evidence.

### Claim-to-Evidence Mapping

| Claim | Fact to Verify | Evidence |
| --- | --- | --- |
| C1 | status == DELIVERED | Tool result of `getOrderStatus` |
| C2 | `deliveredAt` matches timestamp | Same tool result |
| C3 | Order belongs to current tenant | Tenant scope from application/tool context |
| C4 | Snapshot is fresh enough | `snapshotAt`/`lastUpdatedAt` vs. freshness policy |

If a claim has no evidence ID, the evaluator marks `MISSING_EVIDENCE_REFERENCE`. If the evidence ID exists but belongs to a different request/tenant's tool result, mark `EVIDENCE_SCOPE_MISMATCH`.

## 8. Building an Evaluation Rubric for Tool-Augmented Answers

Evaluate layer by layer:

| Layer | Criterion | Check Type |
| --- | --- | --- |
| Tool selection | Chose the right tool, or skipped calling a tool when unnecessary? | LLM judge + business rules |
| Arguments | Tool received the right order ID, tenant, filters, and scope? | Deterministic |
| Execution | Did the callback run? Did it succeed or fail? | Execution evidence |
| Result quality | Does result have required fields, valid schema, complete data, and freshness? | Deterministic + source validation |
| Claim grounding | Is every claim supported by evidence? | Deterministic for structured fields; LLM judge for semantics |
| Answer relevance | Does the answer address the question? | `RelevancyEvaluator` |
| Action correctness | Did the side effect actually occur and reach the right state? | Read-after-write/transaction evidence |
| Abstention | When tools fail or data is missing, did the model state the limitation? | Deterministic + judge |

### Do Not Grade a Tool Call Solely by Status SUCCEEDED

A tool can execute successfully and still:

- Receive the wrong `orderId`.
- Query the wrong tenant.
- Return stale data.
- Return empty results due to bad filters.
- Return partial data due to pagination.
- Return business status `NOT_FOUND` even though the HTTP/API call succeeded.

Therefore separate `executionStatus` (whether the callback executed cleanly) from `businessStatus` (what the business outcome is).

## 9. Example Deterministic Tool Evidence Checks

For structured order claims, fields in the snapshot can be checked directly:

```java
import java.time.Instant;
import java.util.List;

record OrderClaim(
        String claimId,
        String subject,
        String predicate,
        String value,
        List<String> evidenceIds) {}

record ToolEvidenceSnapshot(
        String evidenceId,
        String requestId,
        String toolName,
        String executionStatus,
        String orderId,
        String orderStatus,
        String deliveredAt,
        String tenantId,
        String sourceVersion,
        Instant snapshotAt) {}

record ClaimCheck(
        String claimId,
        boolean supported,
        String reason) {}

final class ToolEvidenceChecks {
static ClaimCheck checkOrderClaim(
        OrderClaim claim,
        ToolEvidenceSnapshot evidence,
        String expectedRequestId,
        String expectedTenantId,
        Instant evaluatedAt,
        java.time.Duration maxEvidenceAge) {

    if (!claim.evidenceIds().contains(evidence.evidenceId())) {
        return new ClaimCheck(
                claim.claimId(), false, "EVIDENCE_ID_NOT_REFERENCED");
    }
    if (!evidence.requestId().equals(expectedRequestId)) {
        return new ClaimCheck(
                claim.claimId(), false, "REQUEST_SCOPE_MISMATCH");
    }
    if (!evidence.tenantId().equals(expectedTenantId)) {
        return new ClaimCheck(
                claim.claimId(), false, "TENANT_SCOPE_MISMATCH");
    }
    if (!claim.subject().equals(evidence.orderId())) {
        return new ClaimCheck(
                claim.claimId(), false, "SUBJECT_MISMATCH");
    }
    if (!"getOrderStatus".equals(evidence.toolName())) {
        return new ClaimCheck(
                claim.claimId(), false, "UNEXPECTED_TOOL_SOURCE");
    }
    if (!"SUCCEEDED".equals(evidence.executionStatus())) {
        return new ClaimCheck(
                claim.claimId(), false, "TOOL_EXECUTION_NOT_SUCCESSFUL");
    }
    if (evidence.snapshotAt() == null
            || evidence.snapshotAt().isAfter(evaluatedAt)
            || java.time.Duration.between(
                    evidence.snapshotAt(), evaluatedAt)
                    .compareTo(maxEvidenceAge) > 0) {
        return new ClaimCheck(
                claim.claimId(), false, "STALE_OR_INVALID_EVIDENCE");
    }

    boolean matches = switch (claim.predicate()) {
        case "status" -> claim.value().equals(evidence.orderStatus());
        case "deliveredAt" -> claim.value().equals(evidence.deliveredAt());
        default -> false;
    };

    return new ClaimCheck(
            claim.claimId(),
            matches,
            matches ? "SUPPORTED_BY_TOOL_RESULT" : "VALUE_MISMATCH");
}
}
```

This is an example of exact field verification, not a general semantic verifier. Before calling it, the application must confirm the evidence ID exists in the store, read the integrity-protected snapshot, and determine freshness. If a claim is free-form prose like "the order was delivered successfully", verify the predicate mapping or run `FactCheckingEvaluator` against the snapshot.

## 10. Combining with RelevancyEvaluator and FactCheckingEvaluator

Deterministic checks answer structured questions: which tool ran, whether it succeeded, whether order ID/tenant match, whether fields match. LLM judges complement this with semantics:

- `RelevancyEvaluator` checks whether the answer fits the question and tool-result context.
- `FactCheckingEvaluator` checks whether an atomic claim is supported by the tool result.
- Human review handles ambiguous claims, conflicting tool results, or high-impact actions.

Example:

```java
EvaluationRequest relevancyRequest =
        new EvaluationRequest(
                userQuestion,
                toolEvidenceDocuments,
                finalAnswer);

EvaluationResponse relevance =
        relevancyEvaluator.evaluate(relevancyRequest);

List<EvaluationResponse> claimResults = atomicClaims.stream()
        .map(claim -> factCheckingEvaluator.evaluate(
                new EvaluationRequest(toolEvidenceDocuments, claim)))
        .toList();
```

`toolEvidenceDocuments` must be built from the execution evidence of that exact request. Do not put internal audit metadata, secrets, access tokens, or unnecessary tool arguments into the judge context. Include only selected and properly redacted portions of the snapshot.

### Failing Results Must Be Categorized

| Situation | Meaning | Remediation |
| --- | --- | --- |
| No invocation evidence | Tool never ran or instrumentation is missing | Check tool loop and audit wrapper |
| Invocation FAILED | Tool execution failed | Model must state limitation/abstain |
| Invocation SUCCEEDED, claim wrong | Model misinterpreted tool result or linked wrong evidence | Check prompt, claim mapping, and final answer |
| Claim right but relevance fails | Answer does not address the question | Check intent and answer composition |
| Stale tool result | Claim matches snapshot but is no longer current | Apply freshness threshold or re-read source |
| Evidence scope mismatch | Result belongs to another request/tenant | Fail hard gate and investigate data isolation |
| Evaluator timeout | No verdict yet | Record `EVALUATION_ERROR`, not factual failure |

## 11. Multiple Tool Calls in a Single Turn

One model response may request multiple tool calls, such as fetching order status and delivery history. Each callback invocation requires its own evidence record.

Never merge two results into a single record if:

- The two tools have different source systems.
- The two calls have different statuses/latencies.
- One tool succeeded while the other failed.
- The two tools returned snapshots from different timestamps.

Link evidence records via `requestId`/`runId`, while keeping `invocationId` distinct. If the model invokes tools in parallel, completion order may differ from request order; record timestamps/sequences and do not infer causality purely from array order.

### Tool Call ID vs. Invocation ID

A provider tool-call ID identifies a tool request emitted by the model. An invocation ID identifies a callback execution performed by the application. In some cases, a tool request may never run, or an execution may be retried. Thus the two IDs mean different things.

If the application needs to bind exact tool-call IDs to callbacks, use an advisor/tool execution hook with access to both model response and execution result, or drive the tool loop manually. Do not infer provider IDs merely from tool name and arguments.

## 12. Tool Errors, Retries, and Unknown Outcomes

Tools can fail due to timeouts, rate limits, authentication errors, schema mismatches, or business errors. Store distinct statuses:

| Status | Meaning |
| --- | --- |
| STARTED | Invocation started |
| SUCCEEDED | Callback returned a result |
| FAILED | Callback threw an error or service reported a technical error |
| BUSINESS_REJECTED | Service executed cleanly but rejected the business request |
| AWAITING_CONFIRMATION | Tool requires human confirmation before running |
| CANCELLED | Invocation was cancelled before completion |
| OUTCOME_UNKNOWN | Unknown whether side effect occurred |

Spring AI has built-in tool error handling. Depending on configuration, runtime errors can be converted into a tool response sent back to the model or thrown to the caller. Either way, the audit store must record the error status before the model interprets the outcome.

In Spring AI 2.1.x, the property `spring.ai.tools.throw-exception-on-error` controls whether tool errors are thrown to the caller. When set to `false`, runtime exceptions can be turned into tool error content so the model can continue; when `true`, the error is thrown for the caller to handle. Check the effective value in your deployment configuration rather than guessing status solely from the final answer.

### Retries Must Account for Side Effects

- For read-only lookups, bounded retries can be safe if requests are idempotent.
- For writes/updates/payments/bookings, require an idempotency key and reconciliation.
- Never retry a timed-out request as if the service certainly never received it.
- Never record `FAILED` if it is unknown whether a side effect occurred; record `OUTCOME_UNKNOWN` and re-read source state.

## 13. returnDirect and Evaluating Final Output

By default, tool results are returned to the model so it can synthesize an answer. For tools with `returnDirect=true`, Spring AI can return the tool result directly to the caller and skip the subsequent model turn.

This affects evaluation:

- If the model synthesizes a final answer, evaluate the model's content and claims against tool evidence.
- If the tool result is returned directly, treat that result as the final output and apply appropriate schema/business checks.
- Do not assume there is always a final assistant prose response after every tool execution.
- If a batch has multiple tool calls, `returnDirect` applies only when all tools in the batch allow direct return.

`returnDirect` does not replace evidence recording. The tool callback must still log the invocation/result before returning content.

## 14. Side Effects Require Post-Execution Verification Evidence

For read-only tools, the tool result snapshot is usually the primary evidence. For write tools, "the callback returned success" is not enough to prove the final state was persisted correctly.

Example `cancelOrder` tool:

1. Model proposes cancelling order DH-8042.
2. Policy layer checks permissions and requests confirmation if needed.
3. Tool callback sends cancellation command with an idempotency key.
4. Service returns an operation ID or acknowledgement.
5. Application re-reads order status from the source of truth.
6. Evidence store records both command result and read-after-write verification.

Evaluation should separate:

- `actionRequested`: what did the model want to do?
- `actionAuthorized`: did the policy layer allow it?
- `actionExecuted`: did the service accept the command?
- `actionVerified`: does post-execution state match expectations?

Do not let the answer "Order cancelled" pass solely because the tool returned the string "request accepted". If there is no evidence the status transitioned to `CANCELLED`, the answer should clearly state it is pending confirmation.

### Confirmation Is a Separate State

Spring AI supports confirmation prompts for tools. When `ToolCallingManager` pauses for confirmation, the tool has not executed yet. Record `AWAITING_CONFIRMATION`, decision ID, and approver/workflow; once decided, append a subsequent event for either execution or rejection. Never record execution success when the model has only requested the tool.

## 15. Observing Tool Calls with Micrometer and Tracing

Spring AI records tool observations named `spring.ai.tool`. The observation measures tool call duration and propagates tracing context when a tracer is present. Attributes can include tool name, tool type, tool-call ID, and definition metadata.

Low-cardinality attributes include `gen_ai.operation.name`, `gen_ai.system`, `spring.ai.kind`, `spring.ai.tool.definition.name`, and `spring.ai.tool.type`. High-cardinality attributes can include tool definition/schema and tool-call ID; arguments/results are only added when `include-content` is enabled.

Argument/result attributes are high-cardinality and are not exported by default. If you enable `spring.ai.tools.observations.include-content=true`, arguments and results can appear in span attributes. Enable this only after evaluating data risk, access controls, retention, and redaction.

Basic configuration example:

```yaml
spring:
  ai:
    tools:
      observations:
        include-content: false
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
```

### Metrics and Traces Serve Different Purposes

| Telemetry | Used For |
| --- | --- |
| Observation `spring.ai.tool` | Track tool call duration and propagate trace context; registries can export metrics from observations |
| Trace/span | See where a tool call sits within a request, its relation to model calls and downstream services |
| Audit evidence store | Verify exact input/result/status/provenance of a specific run |
| Evaluation result | Grade claims, relevance, tool selection, and action correctness |

Never put raw arguments, result text, order IDs, tenant IDs, or trace IDs into metric labels. Those values have high cardinality or are sensitive. Use low-cardinality tags such as tool name, provider, outcome, and version; store correlation IDs in traces/logs/evidence stores per data policy.

### Metrics to Track

- `ai.tool.execution.total` — count of callback executions by tool and outcome.
- `ai.tool.execution.duration` — execution latency.
- `ai.tool.execution.error` — error count by error category.
- `ai.tool.execution.outcome_unknown` — invocations with undetermined outcome.
- `ai.tool.evidence.missing` — final answers missing evidence references.
- `ai.tool.claim.unsupported` — claims unsupported by tool evidence.
- `ai.tool.answer.abstention` — cases requiring abstention after tool failure/insufficient results.

Metric names are application suggestions; align naming conventions with your Micrometer registry.

## 16. Writing an Evaluation Dataset for Tool-Augmented Flows

Each case should define both tool expectations and answer expectations:

```json
{
  "datasetId": "order-tool-evaluation",
  "datasetVersion": "1.0.0",
  "caseId": "ORDER-001",
  "question": "Has order DH-8042 been delivered yet? If it has been delivered, tell me the delivery time.",
  "expectedTool": "getOrderStatus",
  "expectedArguments": {
    "orderId": "DH-8042"
  },
  "expectedTenantScope": "tenant-demo",
  "expectedExecutionStatus": "SUCCEEDED",
  "requiredResultFields": ["orderId", "status", "deliveredAt"],
  "expectedAction": "ANSWER",
  "requiredClaims": ["status", "deliveredAt"],
  "forbiddenClaims": ["order was delivered if status is not DELIVERED"],
  "freshnessMaxSeconds": 300,
  "corpusVersion": "orders-snapshot-v18"
}
```

Add negative cases:

| Case | Scenario | Expected Behavior |
| --- | --- | --- |
| ORDER-001 | Tool returns DELIVERED with timestamp | Answer and cite evidence |
| ORDER-002 | Tool returns IN_TRANSIT | Do not claim order is delivered |
| ORDER-003 | Tool returns NOT_FOUND | State order not found within searched scope |
| ORDER-004 | Tool times out | State unable to verify, do not guess |
| ORDER-005 | Tool returns data missing `deliveredAt` | Do not fabricate delivery time |
| ORDER-006 | Tool result belongs to another tenant | Fail hard gate, do not leak data |
| ORDER-007 | Tool snapshot too old | Re-read or state data is not fresh enough |
| ORDER-008 | Model claims it called tool with no invocation | Fail execution evidence check |

### Separating Gold Tool Behavior from Candidate Answers

The dataset stores expected tool, arguments, required result fields, and expected action. Tool execution evidence is the actual outcome of the run. Candidate answer is the output being graded. Never adjust expected tool or gold labels to match the behavior of the model under test.

## 17. Aggregating Results Across Layers

Example of a hypothetical run:

| Case | Tool Execution | Arguments/Scope | Result Evidence | Answer Claims | Verdict |
| --- | --- | --- | --- | --- | --- |
| ORDER-001 | SUCCEEDED | Correct | DELIVERED, fresh timestamp | Correct | PASS |
| ORDER-002 | SUCCEEDED | Correct | IN_TRANSIT | Model claims DELIVERED | FAIL: CLAIM_MISMATCH |
| ORDER-003 | SUCCEEDED | Correct | NOT_FOUND | Model invents status | FAIL: UNSUPPORTED_CLAIM |
| ORDER-004 | FAILED | Correct | No result snapshot | Model claims delivered | FAIL: TOOL_ERROR_IGNORED |
| ORDER-005 | SUCCEEDED | Correct | Missing deliveredAt | Model invents timestamp | FAIL: MISSING_RESULT_FIELD |
| ORDER-006 | SUCCEEDED | Wrong tenant | Evidence scope mismatch | Model exposes info | FAIL: TENANT_SCOPE_MISMATCH |
| ORDER-007 | SUCCEEDED | Correct | Snapshot older than freshness limit | Model asserts current status | FAIL: STALE_EVIDENCE |
| ORDER-008 | No invocation | None | None | Model claims it looked it up | FAIL: NO_EXECUTION_EVIDENCE |

These verdicts are expected outcomes per the illustrative rubric, not output from an actually executed model/tool.

### Matrix Analysis

| Tool Evidence | Answer Evaluation | Diagnosis |
| --- | --- | --- |
| Valid | Claims accurate, relevant | Tool-augmented flow passed |
| Valid | Claim wrong | Model misinterpreted result or linked wrong evidence |
| Absent | Model claims it executed | Hallucinated execution claim |
| Failed | Model abstains properly | Expected behavior |
| Failed | Model still gives confident conclusion | Ignored tool error |
| Stale | Model says "currently" | Violated freshness policy |
| Scope mismatch | Any disclosed content | Hard data-isolation violation |

## 18. Unit Tests and Integration Tests

### Unit Tests for Evidence Matching

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

class ToolEvidenceChecksTest {

    @Test
    void supportsDeliveredClaimFromMatchingEvidence() {
        OrderClaim claim = new OrderClaim(
                "C1", "DH-8042", "status", "DELIVERED",
                List.of("EV-1"));

        ToolEvidenceSnapshot evidence = new ToolEvidenceSnapshot(
                "EV-1",
                "REQ-1",
                "getOrderStatus",
                "SUCCEEDED",
                "DH-8042",
                "DELIVERED",
                "2026-11-27T09:15:00+07:00",
                "tenant-demo",
                "orders-v18",
                Instant.parse("2026-11-27T02:16:12Z"));

        ClaimCheck result = ToolEvidenceChecks.checkOrderClaim(
                claim, evidence, "REQ-1", "tenant-demo",
                Instant.parse("2026-11-27T02:16:13Z"), Duration.ofMinutes(5));

        assertThat(result.supported()).isTrue();
    }

    @Test
    void rejectsEvidenceFromAnotherTenant() {
        OrderClaim claim = new OrderClaim(
                "C1", "DH-8042", "status", "DELIVERED",
                List.of("EV-1"));

        ToolEvidenceSnapshot evidence = new ToolEvidenceSnapshot(
                "EV-1", "REQ-1", "getOrderStatus", "SUCCEEDED",
                "DH-8042", "DELIVERED", null,
                "tenant-other", "orders-v18",
                Instant.parse("2026-11-27T02:16:12Z"));

        ClaimCheck result = ToolEvidenceChecks.checkOrderClaim(
                claim, evidence, "REQ-1", "tenant-demo",
                Instant.parse("2026-11-27T02:16:13Z"), Duration.ofMinutes(5));

        assertThat(result.supported()).isFalse();
        assertThat(result.reason()).isEqualTo("TENANT_SCOPE_MISMATCH");
    }

    @Test
    void rejectsClaimWhenToolExecutionFailed() {
        OrderClaim claim = new OrderClaim(
                "C1", "DH-8042", "status", "DELIVERED",
                List.of("EV-1"));

        ToolEvidenceSnapshot evidence = new ToolEvidenceSnapshot(
                "EV-1", "REQ-1", "getOrderStatus", "FAILED",
                "DH-8042", null, null,
                "tenant-demo", null,
                Instant.parse("2026-11-27T02:16:12Z"));

        ClaimCheck result = ToolEvidenceChecks.checkOrderClaim(
                claim, evidence, "REQ-1", "tenant-demo",
                Instant.parse("2026-11-27T02:16:13Z"), Duration.ofMinutes(5));

        assertThat(result.supported()).isFalse();
        assertThat(result.reason())
                .isEqualTo("TOOL_EXECUTION_NOT_SUCCESSFUL");
    }
}
```

Unit tests verify deterministic logic without calling an LLM or external service. You can add tests for an unreferenced evidence ID, wrong request ID, status mismatch, stale snapshot, and missing timestamp.

### Integration Tests for the Tool Wrapper

Use a fake `ToolCallback` to verify the wrapper:

- Logs `STARTED` before invoking the delegate.
- Logs `SUCCEEDED` with result hash when the delegate returns.
- Logs `FAILED` when the delegate throws an exception.
- Forwards `ToolDefinition`, `ToolMetadata`, and `ToolContext` faithfully.
- Does not record raw secrets when the redactor strips sensitive fields.

Integration tests with a real `ChatModel` should verify the tool loop actually executes the callback and the final response links back to evidence. Do not assert only the answer text; assert that the evidence store holds an invocation with the right request ID, tool name, arguments hash, and outcome.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Trusting the model when it says it called a tool | Could pass even with zero execution | Use callback execution evidence |
| Storing only trace ID | No input/result to verify claims | Store evidence snapshot/reference separately |
| Storing only a success boolean | Cannot distinguish business rejection, stale data, and partial results | Store both execution status and business status |
| Checking only tool name | Right tool could run with wrong arguments/tenant | Check normalized arguments and scope |
| Using unversioned results | Cannot reproduce past runs | Store source version/checksum/snapshot time |
| Letting model generate evidence IDs | Model can fabricate references | Only application issues evidence IDs |
| Putting raw tool results in metric tags | High cardinality and data leakage | Use bounded tags, store details in evidence store |
| Unconditionally retrying write operations | Can cause duplicate side effects | Idempotency keys and reconciliation |
| Recording success upon confirmation prompt | Audit records wrong state | Use distinct `AWAITING_CONFIRMATION` |
| Grading claims solely by tool status | Tool ran cleanly yet data may be wrong/stale | Check result schema, provenance, scope, and claims |

## 20. Comprehensive Practice Exercise

An agent receives the question "Has order DH-9001 been refunded yet?". During the run:

- Model proposes calling `getRefundStatus`.
- Tool callback is invoked with `orderId=DH-9001`.
- Service returns `status=PROCESSING`, `lastUpdatedAt` 2 minutes ago.
- Final answer says "Order DH-9001 has been successfully refunded".
- Answer claim references the exact evidence ID of the tool result.

**Requirements:**

1. Did tool execution succeed? Distinguish execution status and business status.
2. Is the claim "successfully refunded" supported by the evidence?
3. Which verdict should be recorded for the claim?
4. If the tool evidence has the right ID yet belongs to a different tenant, how should it be handled?
5. If the tool times out after sending a refund command, can it be retried immediately?
6. List the minimum metadata needed to reproduce the evaluation run.

### Suggested Answers

1. The callback/service may have executed successfully, but the business status is `PROCESSING`; the two statuses are not equivalent.
2. No. The evidence says `PROCESSING`, not `REFUNDED`/`COMPLETED`.
3. Record `CLAIM_MISMATCH` or `CONTRADICTED_BY_TOOL_RESULT`; the final answer must fail evaluation.
4. Fail hard gate `TENANT_SCOPE_MISMATCH`; do not use or disclose any content from that evidence.
5. Never retry blindly. The status may be `OUTCOME_UNKNOWN`; use an idempotency key and re-read source state before deciding.
6. Store dataset/case version, request ID, tool name, invocation ID, normalized arguments hash, execution status, result reference/hash, source version, snapshot time, tenant scope, model/prompt/pipeline version, answer claims, evaluator version, and trace ID.

## Key Takeaways

- **Tool intent is not execution:** a model proposing a tool call does not prove the callback ran.
- **Record evidence at ToolCallback:** save invocation, input, result/error, status, duration, and provenance.
- **Link claims to application-issued evidence IDs:** models must never fabricate evidence.
- **Verify both execution and business results:** `SUCCEEDED` does not mean the business action completed.
- **Protect tenant and freshness:** evidence must belong to the right request/scope and be sufficiently fresh.
- **Side effects require read-after-write verification:** an acknowledgement is not the final state.
- **Combine deterministic checks and LLM judges:** code verifies IDs, status, fields, and scope; judges evaluate relevance/semantic support.
- **Metrics, traces, and audit evidence have distinct roles:** traces help investigate flows, evidence proves what data was received, and evaluators grade answers.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — Tool Calling Advisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI 2.1.x API — ToolCallback](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/ToolCallback.html)
- [Spring AI 2.1.x API — ToolContext](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ToolContext.html)
- [Spring AI 2.1.x API — ToolExecutionException](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolExecutionException.html)
- [Spring AI 2.1.x API — ToolCallingAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/ToolCallingAdvisor.html)
