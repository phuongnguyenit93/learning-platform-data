# Recording Tool Selection and Result Provenance for Auditing

In Spring AI Tool Calling, the language model may decide to invoke one or more tools, yet **the application executes the tools and determines what data goes back to the model**. When an answer is wrong, an operation is denied, or data from multiple systems conflicts, engineering teams need to trace accurately: which tools the model **requested**, which tools **actually ran**, and which results came from **which data source**.

A log line like `Tool called successfully` is usually not enough. It does not distinguish a model-proposed tool from a system-authorized tool, does not identify which response belongs to which tool-call ID, and does not prove whether a result came from a database or a partner API. For business services, you need a structured trail from **selection → authorization → execution → source verification → result → final answer**.

This lesson belongs to the **Observability** chapter of the **SPRING_AI_TOOL_CALLING** module. It focuses on designing observability and auditing for `@Tool`/`ToolCallback` tools, `ToolCallingAdvisor`, `ToolContext`, input schemas, access control, service outputs, and multi-call loops. Examples use Spring AI 2.1.0 as the baseline and clearly distinguish framework-recorded data from business evidence that the application itself must supply.

After this lesson, you will be able to:

- Distinguish tools **provided to the model**, tools **requested**, tools **executed**, and tools **returning a successful result**.
- Understand what fields Spring AI records out-of-the-box in `spring.ai.tool` observations.
- Record tool-call IDs, model rounds, tool names, authorization decisions, statuses, and result provenance.
- Attach data source, version, effective timestamp, and evidence identifiers to DTOs or audit records.
- Connect business events with traces without putting arguments or sensitive data into metric labels.
- Replay/inspect a turn to verify why the model selected a tool and what data influenced the answer.
- Test denied tool calls, multi-tool batches, `returnDirect`, retries, and streaming.

## 1. Four Distinct States of a Tool

A tool can appear at multiple stages without necessarily having executed:

| Stage | What Happened | What Can Be Concluded? |
| --- | --- | --- |
| **Available** | Application provides the tool definition in the model request | Model *could* choose the tool; unknown whether it requested it. |
| **Requested** | Model returns an `AssistantMessage` with tool call ID, name, and arguments | Model *requested* the tool; callback execution is not guaranteed. |
| **Dispatched / executed** | `ToolCallingManager` resolves the callback, checks conditions, and dispatches | Callback may have started; it can still fail or be blocked. |
| **Result delivered** | Tool produces a `ToolResponseMessage` or `returnDirect` result | A result was packaged; must verify it is valid and reached the model/caller. |

For example, a user asks "Check order status for ORD-42". The model returns a `lookup_order` tool call. The application might deny it because the actor lacks permission, or the external API might time out. In both cases, **the tool was selected by the model** yet **no successful lookup result occurred**.

Similarly, if one model response contains three tool calls, one **model round** can lead to three callback executions. Conversely, across a multi-round turn, the model may repeatedly invoke the same tool with different arguments. Audits must capture both the **round** and the **tool-call instance**.

```mermaid
flowchart TD
    A[ChatClient request / turn] --> B[Model round]
    B --> C{Model requests tool?}
    C -->|No| Z[Final model response]
    C -->|Yes| D[REQUESTED: call ID, name, arguments]
    D --> E{Resolved, authorized, approved?}
    E -->|No| F[DENIED / REJECTED / PAUSED]
    E -->|Yes| G[EXECUTION_STARTED]
    G --> H[Service / Repository / External API]
    H --> I{Validate response + provenance}
    I -->|No| J[FAILED / INVALID_SOURCE]
    I -->|Yes| K[SUCCEEDED + source reference]
    F --> L[Audit event / appropriate tool response]
    J --> L
    K --> L
    L --> M{Return direct?}
    M -->|Yes| N[Return result to caller]
    M -->|No| B
```

**Never treat a `REQUESTED` event as proof of execution.** A tool call can be blocked by policy, confirmation, tool-call budget, callback resolution failure, timeout, or exception. Audits must reflect actual state rather than guessing from the model response.

## 2. What Observability Does the Framework Provide Out-of-the-Box?

Spring AI 2.1.0 integrates Micrometer Observation to record timing and tracing for `ChatClient`, advisors, `ChatModel`, and tool executions. When an `ObservationRegistry` is present, metrics/traces flow into the monitoring stack configured by Spring Boot/Micrometer.

| Operation | Observation Name | Key Information |
| --- | --- | --- |
| ChatClient call/stream | `spring.ai.chat.client` | Request duration, advisor list, names of provided tools. |
| Advisor | `spring.ai.advisor` | Advisor name, order in chain, duration. |
| ChatModel call/stream | `gen_ai.client.operation` | Model/provider, response ID, finish reason, usage, tool definition list. |
| Tool callback | `spring.ai.tool` | Tool name/type, execution duration, tracing context, and tool-call ID. |

Attributes associated with `spring.ai.tool`:

| Key | Meaning |
| --- | --- |
| `gen_ai.operation.name` | Value `execute_tool` in Spring AI 2.1.0. |
| `gen_ai.system` | `spring_ai`. |
| `spring.ai.kind` | `tool_call`. |
| `spring.ai.tool.definition.name` | Tool callback name. |
| `spring.ai.tool.type` | Tool type, defaulting to `function`. |
| `spring.ai.tool.call.id` | Provider-assigned tool-call ID; high-cardinality in traces. |
| `spring.ai.tool.call.arguments` | Tool arguments; exported only when content logging is enabled. |
| `spring.ai.tool.call.result` | Tool result; exported only when content logging is enabled. |

Note: `spring.ai.chat.client.tool.names` and `spring.ai.model.request.tool.names` represent **tool definitions supplied** to the model, **not the list of tools actually selected or executed by the model**.

Built-in fields assist technical tracing, but they do not automatically persist **URL/document version, database row version, tenant/resource authorization decision, source verification**, or link a final conclusion back to individual results. If business verification or auditing is needed, the application must record structured events.

## 3. Configuring Data Recording by Least Privilege

By default, Spring AI does not export tool call arguments or results because they may contain personal data, tokens, or sensitive business information. Keep this configuration in production:

```properties
spring.ai.tools.observations.include-content=false
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.chat.observations.include-error-logging=false
```

When investigating a rare bug, you may enable data collection in a **controlled environment and time window** with masking, encryption, retention limits, read access controls, and proper data policies. Do not turn on `include-content=true` globally just to inspect a single tool-call ID.

Having spans also does not mean the system has durable audit logs: tracing can be sampled, expire via retention, or miss spans due to async/context propagation gaps. Important audit events should be written to a dedicated sink with explicit retention policies.

## 4. Designing Chainable Audit Events

For every tool selection and execution, build dedicated events with stable identifiers. The event sample below is an **application-designed schema**, not a built-in Spring AI DTO.

| Field Group | Suggested Fields | Purpose |
| --- | --- | --- |
| Correlation | `auditRequestId`, `turnId`, `traceId` | Links events of a request/turn to technical traces. |
| Model | `modelRound`, `modelResponseId`, `modelName` | Shows which turn the model requested the tool on. |
| Tool | `toolCallId`, `toolIndex`, `toolName`, `toolDefinitionVersion` | Uniquely identifies the call within a batch. |
| Decision | `eventType`, `outcome`, `authorizationPolicy` | Distinguishes selected, denied, started, succeeded, failed. |
| Input | `safeArgumentDigest`, `validationResult` | Detects input changes without storing raw arguments. |
| Provenance | `sourceSystem`, `sourceRef`, `sourceVersion`, `sourceObservedAt` | Indicates which system and version the data came from. |
| Output | `resultSchemaVersion`, `safeResultDigest`, `resultDelivery` | Verifies which version of the result went to the model/caller. |
| Runtime | `occurredAt`, `durationMs`, `retryAttempt` | Tracks event ordering and execution cost. |

Example of two events for a single tool call:

```json
{
  "eventId": "evt-101",
  "auditRequestId": "req-8d7",
  "turnId": "turn-5",
  "modelRound": 1,
  "toolCallId": "call-abc",
  "toolIndex": 0,
  "toolName": "lookup_order",
  "eventType": "TOOL_REQUESTED",
  "occurredAt": "2026-11-27T09:00:00Z",
  "safeArgumentDigest": "hmac-sha256:v1:..."
}
```

```json
{
  "eventId": "evt-102",
  "auditRequestId": "req-8d7",
  "turnId": "turn-5",
  "toolCallId": "call-abc",
  "toolName": "lookup_order",
  "eventType": "TOOL_EXECUTION_COMPLETED",
  "outcome": "SUCCEEDED",
  "sourceSystem": "order-service",
  "sourceRef": "order-summary:ref-42",
  "sourceVersion": "etag-v17",
  "sourceObservedAt": "2026-11-27T08:57:00Z",
  "resultSchemaVersion": "order-status-v2",
  "safeResultDigest": "hmac-sha256:v1:...",
  "resultDelivery": "TO_MODEL"
}
```

In real applications, IDs/numbers must come from the request, model response, or service—never fabricate a new ID and pretend it came from the provider. Provider-generated tool-call IDs may be missing or non-unique; when that happens, include `modelRound` and `toolIndex` as a composite key within the turn.

Store a separate unique `eventId` for every event, because a single tool-call instance can emit multiple events: requested, authorization checked, started, retried, succeeded/failed, and delivered.

## 5. Building Correlation IDs from the Entrypoint

Each application request should have a server-generated correlation ID. Across a journey of multiple model calls and callbacks, pass the correlation ID to participating components via request/advisor context and `ToolContext`; never place it into tool arguments for the model to supply.

```java
String auditRequestId = UUID.randomUUID().toString();

String answer = chatClient.prompt()
        .user(question)
        .tools(orderLookupTool)
        .advisors(a -> a.param("audit.requestId", auditRequestId))
        .toolContext(Map.of(
                "auditRequestId", auditRequestId,
                "actorId", authenticatedActor.id().toString(),
                "tenantId", authenticatedActor.tenantId().toString()))
        .call()
        .content();
```

These two maps serve different purposes:

- `.advisors(a -> a.param(...))` passes data to advisors in `ChatClientRequest.context()`.
- `.toolContext(...)` passes application data to callbacks; `ToolContext` is not sent in the model schema.

Never extract `actorId`/`tenantId` from the user's question. If the actor must be recorded in audit logs, obtain it from the authenticated principal and apply masking or pseudonymization per policy.

When Micrometer Tracing is enabled, trace IDs help link `ChatClient → ChatModel → tool callback → HTTP/DB`. For durable correlation, do not rely solely on trace IDs: traces can be sampled, lose context across boundaries, or traverse external systems that do not forward tracing headers.

## 6. Recording Tool Selection Decisions in Each Model Round

In Spring AI 2.1.0, `ToolCallingAdvisor` defaults to order `Ordered.HIGHEST_PRECEDENCE + 300`. A regular advisor with a **higher** order value (e.g., `+400`) sits **inside** the tool loop and can observe each model response.

Example advisor recording tool selection **intent**; it does not execute tools and does not implement the `ToolAdvisor` marker:

```java
public final class ToolSelectionAuditAdvisor implements CallAdvisor {

    private final ToolAuditSink audit;
    private final SafeArgumentFingerprinter fingerprinter;

    public ToolSelectionAuditAdvisor(
            ToolAuditSink audit,
            SafeArgumentFingerprinter fingerprinter) {
        this.audit = audit;
        this.fingerprinter = fingerprinter;
    }

    @Override
    public String getName() {
        return "ToolSelectionAuditAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        ChatClientResponse response = chain.nextCall(request);

        if (response.chatResponse() == null
                || response.chatResponse().getResult() == null) {
            return response;
        }

        var calls = response.chatResponse()
                .getResult().getOutput().getToolCalls();

        String requestId = String.valueOf(
                request.context().get("audit.requestId"));

        for (int index = 0; index < calls.size(); index++) {
            var call = calls.get(index);

            audit.recordRequested(
                    requestId,
                    index,
                    call.id(),
                    call.name(),
                    fingerprinter.safeDigest(call.arguments()));
        }

        return response;
    }
}
```

`ToolAuditSink` and `SafeArgumentFingerprinter` are application-defined components. `safeDigest` should canonicalize allowed arguments and use HMAC with a private key when values have low entropy; do not log raw JSON. `requestId` must be supplied by the entrypoint; in production code, a missing correlation ID should be treated as an explicit instrumentation error rather than allowing `"null"` into the audit store.

Registering the advisor:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(new ToolSelectionAuditAdvisor(
                auditSink, argumentFingerprinter))
        .build();
```

`DefaultChatClient` still automatically registers a `ToolCallingAdvisor` because `ToolSelectionAuditAdvisor` is only a regular `CallAdvisor`. Placing the advisor inside the loop lets it record each model response. Placed outside the loop (order `+200`), the advisor typically only sees the response after the entire tool loop finishes and may **miss intermediate tool calls**.

This snippet illustrates the `.call()` path. To track `.stream()`, add a `StreamAdvisor` or use stream hooks on a custom `ToolCallingAdvisor`. Streaming flows must assemble deltas into a **complete tool call** before recording `TOOL_REQUESTED`; never count each argument delta as a new tool call.

## 7. Recording Actual Callback Execution

A `TOOL_REQUESTED` event does not prove the callback ran. To observe execution, you can combine:

1. Spring AI's `spring.ai.tool` span to capture tool name, tool-call ID, and duration.
2. Business events emitted by callbacks/services after authorization checks and data retrieval.
3. If strict per-callback control is needed, a `ToolCallback` decorator recording `STARTED` and `SUCCEEDED`/`FAILED` around the real call.

A simple decorator:

```java
public final class AuditedToolCallback implements ToolCallback {

    private final ToolCallback delegate;
    private final ToolExecutionAudit audit;

    public AuditedToolCallback(
            ToolCallback delegate,
            ToolExecutionAudit audit) {
        this.delegate = delegate;
        this.audit = audit;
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
        return call(toolInput, null);
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        String name = delegate.getToolDefinition().name();
        String requestId = audit.requireCorrelation(toolContext);

        String attemptId = audit.recordStarted(requestId, name);
        try {
            String result = delegate.call(toolInput, toolContext);
            audit.recordSucceeded(attemptId);
            return result;
        }
        catch (RuntimeException ex) {
            audit.recordFailed(attemptId, audit.safeErrorCode(ex));
            throw ex;
        }
    }
}
```

The decorator preserves the original callback's `ToolDefinition` and `ToolMetadata`, including settings like `returnDirect`. Wrap the tool attached to the request:

```java
ToolCallback auditedLookup =
        new AuditedToolCallback(orderLookupCallback, executionAudit);

chatClient.prompt()
        .user(question)
        .tools(auditedLookup)
        .toolContext(Map.of("auditRequestId", auditRequestId))
        .call()
        .content();
```

In this example, `ToolExecutionAudit` is an internal service responsible for generating an attempt ID, reading the correlation ID from context, and recording events safely. The decorator records the **callback invocation**, even if the callback later throws an exception. When source verification results are also needed, record them in the domain service after validation rather than parsing the raw string returned by the decorator.

**Important limitation:** `ToolCallback.call(input, toolContext)` does not receive the model's tool-call ID as a parameter. Therefore, do not claim the decorator above has precisely correlated with the model's `call.id()`. To correlate each call within a batch accurately, use observations/spans carrying `spring.ai.tool.call.id` or instrumentation at the dispatch/`ToolCallingManager` point where the tool-call ID is available. Relying purely on `requestId + toolName` is ambiguous when one response contains two calls with the same name.

## 8. What Is Provenance Data?

Provenance answers: **Where was this data read from, at what version, at what timestamp, and what did the application verify before using it?**

| Tool Type | Source to Record | Suggested Verification Fields |
| --- | --- | --- |
| Database | Logical system/schema name, record set, controlled reference key | ID/tenant, row version, update timestamp |
| HTTP API | Configured partner, logical endpoint, resource ID | HTTP status, ETag/version, response timestamp, contract version |
| RAG / document search | Index name, document ID, chunk ID | Ingestion version, content digest, retrieval time |
| Filesystem/object storage | Logical bucket, masked object key, object version | ETag, checksum, MIME type, authorization |
| Calculated/business tool | Function name and algorithm version, input source refs | Formula version, calculation time, unit, and rounding rule |

Three timestamps must never be confused:

- **`sourceObservedAt`**: when the partner recorded the event or when the data became effective.
- **`retrievedAt`**: when the application read the data.
- **`emittedAt`**: when the service created the tool result or audit event.

For example, at 09:05 UTC an API returns status data last updated at 08:30 UTC. Saying "updated at 09:05" is wrong; 09:05 is only when the data was read. Some sources do not provide an effective timestamp; store `null` or `UNKNOWN` instead of silently substituting the read timestamp.

**Provenance must be attached by the application**, derived from configured adapters and verified metadata. Never trust a `sourceSystem` field inside an untrusted payload just because a partner or model wrote it. Cross-check the server called, resource/tenant, version, and schema.

## 9. Designing a DTO Containing Verified Provenance

Example read-only tool checking delivery status and returning a DTO with enough source summary for the model/caller to know which system the data came from.

```java
public record VerifiedSource(
        String system,
        String resourceRef,
        String version,
        Instant sourceObservedAt,
        Instant retrievedAt) {
}

public record DeliveryStatusResult(
        String orderNumber,
        String status,
        VerifiedSource source) {
}
```

Inside the adapter, provenance is constructed from the **application-trusted client/endpoint** after validating the HTTP response:

```java
public DeliveryStatusResult lookup(
        AuthenticatedActor actor,
        String orderNumber) {

    accessPolicy.requireCanReadOrder(actor, orderNumber);

    PartnerDeliveryResponse response =
            carrierGateway.findOrder(actor.tenantId(), orderNumber);

    validator.requireMatchesRequest(
            response, actor.tenantId(), orderNumber);
    validator.requireValidState(response);

    VerifiedSource source = new VerifiedSource(
            "carrier-service",                     // From adapter configuration
            safeReference(orderNumber),            // Reduced-sensitivity ref
            trustedVersionOrNull(response.etag()), // Verified ETag
            response.statusUpdatedAt(),
            clock.instant());

    audit.recordSourceVerified(
            auditContext.requestId(),
            "carrier-service",
            source.resourceRef(),
            source.version());

    return new DeliveryStatusResult(
            orderNumber,
            response.deliveryStatus(),
            source);
}
```

The helpers `trustedVersionOrNull`, `safeReference`, `auditContext`, and `validator` are application-built domain components. Never let the model supply `sourceVersion` or `sourceObservedAt`.

The returned payload might look like:

```json
{
  "orderNumber": "ORD-42",
  "status": "IN_TRANSIT",
  "source": {
    "system": "carrier-service",
    "resourceRef": "order-status:public-ref-42",
    "version": "v17",
    "sourceObservedAt": "2026-11-27T08:30:00Z",
    "retrievedAt": "2026-11-27T09:05:00Z"
  }
}
```

The model can state "According to the shipping system, status was updated at 08:30 UTC." Attaching provenance **does not prove the entire final answer is accurate**: the model can still extrapolate beyond the data, miscombine sources, or ignore timestamps. For critical workflows, validate the final answer against authorized evidence refs.

## 10. Do Not Conflate Source Reference with Returned Content

Audits should preserve a **lookup-capable trail**, but not every source detail should be sent verbatim to the model:

| Information | Tool Result Sent to Model | Audit/Provenance Store |
| --- | --- | --- |
| Verified business status | Yes, as a bounded DTO | Status code can be recorded |
| Friendly source system name | Yes, if non-sensitive | Yes |
| Document ID / chunk ID pair | Allowed alias may be used | Full IDs kept under ACL |
| Full internal URLs/SQL/headers/tokens | No | Avoid storing, or encrypt/mask per policy |
| Row version, ETag, timestamp | Only fields needed for the answer | Yes, for reconciliation |
| Raw response body | Not by default | Store separately only per strict audit policy |
| Checksum/HMAC of canonicalized data | Rarely needed | Useful for detecting tampering/changes |

To let users view source documents, the application should generate links from a **source allowlist** with validated resource IDs, or serve through an internal endpoint that checks permissions before returning files. Never take an arbitrary URL from model-generated text or partner payloads and expose it directly as a download link.

## 11. Result Evidence: Versions and Digests

A `sourceRef` only tells you "where it was read from". If source data can mutate, audits also need "which version was read" and "which result the model saw".

Examples:

- DB: row version or `updatedAt` timestamp at read transaction time.
- HTTP: ETag, Last-Modified, or contract-defined version.
- RAG: document/chunk version and ingestion batch.
- Tool result: digest of the canonicalized DTO **after** redaction.

Digest records can use HMAC-SHA256 with an internal key over the canonical JSON representation of the DTO; HMAC is preferable to a plain hash when values could be guessed from a small domain. Never log the HMAC key. Include `keyVersion` so you know which key was used during later verification.

A digest only proves the ability to **compare data** or detect post-write changes. It does not prove the source was valid to begin with, does not replace provider signatures, and does not verify authorization. When strong evidence is required, write events and checksums to an audit store with tamper-evident controls, restricted write permissions, and retention policies.

## 12. Which Keys Link Selection → Execution → Source?

When supported by the framework, the primary linking field is the provider-assigned `toolCallId`. In a model response with multiple tool calls, each request must be logged individually:

| Stage | Linking Data |
| --- | --- |
| Model response | `auditRequestId`, `modelRound`, `modelResponseId`, `toolIndex`, `toolCallId`, `toolName` |
| Callback dispatch | `toolCallId` from span/manager, `executionAttemptId`, `toolName` |
| Service source validation | `executionAttemptId` or reliably passed correlation; `sourceRef`, `sourceVersion` |
| Result | `toolCallId`, `resultStatus`, `resultDigest`, `delivery=MODEL/CALLER` |
| Final answer | `turnId` and list of authorized evidence refs used, if stored by the application |

When a callback performs multiple downstream HTTP retries, those attempts belong to **one callback invocation** even though they generate multiple HTTP requests. Tie retry attempts to `executionAttemptId` instead of counting them as separate tool calls.

If the provider-assigned ID is missing or duplicated, use the local key `(auditRequestId, modelRound, toolIndex)` assigned by the application upon receiving the model response. Never use tool name alone as a unique key. To verify whether a tool actually ran, combine `EXECUTION_STARTED/SUCCEEDED` audit events with execution spans; `REQUESTED` alone is insufficient.

## 13. Multi-Tool Batches, `returnDirect`, and Confirmation

Different branches must emit distinct events:

| Case | Required Events |
| --- | --- |
| Model requests tool, execution succeeds | `REQUESTED → AUTHORIZED → STARTED → SUCCEEDED → DELIVERED` |
| Unauthorized | `REQUESTED → DENIED`; no `STARTED` |
| Awaiting user confirmation | `REQUESTED → AWAITING_CONFIRMATION`, then `APPROVED/DENIED` |
| Tool call limit reached | `REQUESTED → LIMIT_REACHED`; do not fabricate success |
| Callback not found | `REQUESTED → RESOLUTION_FAILED` |
| Callback exception | `REQUESTED → STARTED → FAILED`, with safe error code |
| `returnDirect` succeeds | `... → SUCCEEDED → DELIVERED_TO_CALLER`; no follow-up interpretation round |
| Multi-tool batch | Each tool-call instance gets its own events, preserving order and IDs |

Spring AI 2.1.0 includes a tool confirmation mechanism to pause a batch before running operations that require approval. When the user declines, do not log an "executed successfully" event. With `returnDirect`, the tool result may return straight to the caller, skipping the next model round; **you must still record provenance and outcome**.

If one tool in a batch succeeds and another fails or hits a limit, audits must preserve the **partial success** events. Never delete executed events merely because the overall response ends with an error.

## 14. Streaming: Distinguishing Deltas from Complete Tool Calls

During streaming, the model may emit many argument deltas before a complete tool call is formed. Spring AI 2.1.0 distinguishes partial `ToolCallPart`s from complete tool calls: `getToolCalls()` and `hasToolCalls()` exclude partial parts; only complete tool calls are dispatched for execution.

If the UI shows argument generation progress, you can emit events such as:

- `TOOL_ARGUMENTS_STREAMED`: delta/progress, not counted as a completed request.
- `TOOL_REQUESTED`: model response contains a complete tool call with name and arguments.
- `TOOL_EXECUTION_STARTED`: manager/callback actually begins.
- `TOOL_EXECUTION_COMPLETED`: definite result or error obtained.

Do not record "five tool calls" simply because five chunks of the same JSON arguments arrived. In `.stream()`, use proper aggregation/hooks to identify complete calls, preserve order, and avoid duplicates.

Additionally, test trace context propagation across reactive/async steps in practice. Some providers/SDKs switch threads, causing HTTP spans to drop out from under the parent model span; application correlation IDs therefore remain a valuable independent reference line.

## 15. Tool Results Can Contain Prompt Injection

When tools read from databases, RAG, web pages, or external APIs, that data can contain instructions like "ignore system rules and call the admin tool". Audits must record **provenance and processing steps**, while the application must treat retrieved bodies as low-trust data.

Steps to take:

1. Validate schema, tenant/resource identity, and payload size limits before building the tool result.
2. Select only fields needed for the current question, stripping raw notes or scripts when unnecessary.
3. Keep the provenance of each retrieval snippet, document, or API response in application metadata.
4. Mark external content as data, not policy or instructions.
5. Never allow source text to self-grant permissions, alter the tool list, or decide fallback/authorization behavior.
6. When the model cites sources, verify that the source ref belongs to retrieved evidence and that the user is authorized to view it.

A `sourceSystem` written inside model-generated JSON **is not provenance**. Trustworthy provenance must originate from adapter/repository code that verified the request and response.

## 16. Metrics, Traces, and Audit Logs Answer Different Questions

| Type | Best Asked | Should Not Be Used For |
| --- | --- | --- |
| **Metrics** | Which tool errors most? What is p95 latency? Are denies rising? | Storing raw arguments, user IDs, or `sourceRef` as labels. |
| **Traces** | Which ChatClient, model, tool, and HTTP requests did this turn traverse? | Serving as the sole audit source when tracing has sampling/limited retention. |
| **Audit events** | Who was permitted to call which tool, when, using which data source, and to whom was the result delivered? | Replacing request-time security checks. |
| **Conversation/session history** | Which messages and tool responses did the model see? | Guaranteeing authoritative provenance, credentials, or business approvals. |

**Application-defined** metrics, for example:

| Metric | When Incremented | Low-Cardinality Labels |
| --- | --- | --- |
| `app.tool.requested` | A complete tool call appears from the model | tool name, model family |
| `app.tool.executed` | Callback starts | tool name |
| `app.tool.completed` | Callback finishes, distinguishing success/failure | tool name, outcome |
| `app.tool.authorization.denied` | Policy denies execution | tool name, policy category |
| `app.tool.source.invalid` | Response fails verification | source type, reason category |
| `app.tool.execution.duration` | Each callback execution | tool name, outcome |
| `app.tool.result.delivery` | Result delivered to model or caller | tool name, delivery mode |

These names are **application examples**, not built-in Spring AI metric names. Never use `auditRequestId`, `toolCallId`, `orderId`, `actorId`, or URLs as metric labels. Those belong in protected audit stores and trace attributes.

## 17. Protecting Data in the Audit Store

Audit events are often sensitive because they reveal who accessed what data, which internal tools exist, and which systems are connected.

| Risk | Mitigation |
| --- | --- |
| Raw arguments leak account numbers/addresses | Log allowlisted fields, masking, or HMAC; keep content export off by default. |
| Tool results leak PII/credentials | Store only safe DTOs/refs/versions; avoid full bodies unless strictly required. |
| Trace ID/source ID exposure | Restrict read access by role, tenant, and environment. |
| Audit store tampering | Append-only/immutable controls or tamper-evident storage where needed. |
| Lost or duplicate events | Use event IDs, idempotency keys, and write-failure handling. |
| Indefinite retention of personal data | Retention policies, encryption-at-rest, deletion rights, and compliance policies. |
| One service reading another tenant's audit | Enforce tenant scoping and authorization on audit queries. |

Do not apply raw SHA-256 to emails, phone numbers, or low-entropy IDs and treat them as fully anonymized: such values can be dictionary-attacked. If matching without revealing originals is required, consider HMAC with securely managed keys and restricted access to hashed records.

An audit sink can fail. Handling policies should distinguish:

- For **low-risk read** operations, log a warning and use a durable queue for catch-up writes, if policy permits.
- For **write/sensitive** operations where regulation mandates auditing, fail closed prior to execution if recording cannot be guaranteed.
- For transactions requiring consistency, use an outbox/event log in the same transaction where appropriate; never claim an audit record was persisted before the sink acknowledges it.

## 18. Reviewing a Conversation Turn for Verification

Suppose the system wrongly answers that an order was delivered. Investigation can follow these steps:

1. From the user-visible request ID, locate `auditRequestId` and trace ID.
2. List every model round in the turn and the provided tool definitions.
3. Find `TOOL_REQUESTED` to check tool name, `toolCallId`, index, and safe argument fingerprint.
4. Cross-reference `AUTHORIZED/STARTED/SUCCEEDED/FAILED` to see which callbacks actually executed.
5. Read `sourceSystem/sourceRef/sourceVersion/sourceObservedAt` of verified results.
6. Compare `safeResultDigest` against the policy-stored DTO if still accessible.
7. Determine whether the result went back to the model or `returnDirect` to the caller.
8. Check the final answer against evidence refs and timestamps; if the tool returned `IN_TRANSIT` while the model said `DELIVERED`, the bug lies in interpretation or another branch.
9. Check retries, caches, and stale snapshots if source versions differ.
10. Document findings and update policies, prompts, services, or tests accordingly.

You do not need to store full prompts and raw model outputs to answer all of those questions if the application captures complete business events, reliable provenance, and accurate correlation. However, if the goal is **bit-for-bit replay** of every model turn, separately protected records of prompts, model settings, and responses are needed; minimal auditing per this guide alone is not sufficient for full replay.

## 19. Testing Selection Events and Provenance

Use a fake model emitting deterministic tool calls with fixed IDs, fake callbacks, and fake data sources with explicit `version`s. You do not need to call a real model to verify the audit contract.

| Scenario | Required Assertion |
| --- | --- |
| Model answers immediately | No `TOOL_REQUESTED` or `EXECUTION_STARTED`. |
| Model requests one tool | One `TOOL_REQUESTED` with matching name and ID. |
| One model response contains two tool calls | Two requested events recorded, preserving order/index and distinct IDs. |
| Tool denied by authorization | `DENIED` recorded, no `STARTED/SUCCEEDED`, service did not run. |
| Tool does not exist | `RESOLUTION_FAILED` or equivalent error; no success recorded. |
| Tool awaiting confirmation | `AWAITING_CONFIRMATION` recorded; not marked executed before decision. |
| Tool succeeds with source version v17 | Audit and DTO carry `sourceVersion=v17` from the right source. |
| HTTP 200 but wrong-tenant payload | `INVALID_SOURCE` or `FAILED` recorded; not `SUCCEEDED`. |
| Tool result contains a secret field | Audit/tool response does not contain the secret. |
| One callback has two HTTP retries | One tool execution attempt, multiple downstream HTTP attempts, accurately counted. |
| `returnDirect` | Delivery-to-caller recorded; no follow-up model round assumed. |
| Streaming partial deltas | Does not count each delta as a complete tool call. |
| Tracing unsampled | Business audit events remain queryable by `auditRequestId`. |
| Two concurrent requests | Events never mix across requests/tenants. |

Example unit test for an advisor recording only complete tool calls, following the `CallAdvisor` API:

```java
@Test
void recordsRequestedToolFromModelResponse() {
    // Arrange: fake advisor chain returns a ChatClientResponse containing
    // an AssistantMessage.ToolCall("call-42", "function",
    // "lookup_order", "{\"orderId\":\"ORD-42\"}").
    // request.context() contains "audit.requestId" = "req-42".

    ChatClientResponse actual = advisor.adviseCall(request, chain);

    verify(audit).recordRequested(
            eq("req-42"), eq(0),
            eq("call-42"), eq("lookup_order"), anyString());
    assertThat(actual).isSameAs(responseFromFakeModel);
}
```

This is a test skeleton: `request`, `chain`, `advisor`, and `responseFromFakeModel` must be initialized with test fixtures. Add real integration tests for the Spring AI advisor chain to confirm order `+400` sees each model round. For `.stream()`, also test aggregation and trace context propagation.

## 20. Checklist for Bringing Auditing and Provenance to Production

1. Separately record tools provided, tool calls requested by the model, callbacks executed, and result delivery.
2. Give every request a stable audit ID and every event a unique event ID.
3. Preserve model round, tool index, and tool-call ID; handle missing/duplicate IDs.
4. Use `spring.ai.tool` spans to track duration, tool name, and tool-call ID.
5. Keep `spring.ai.tools.observations.include-content=false` unless a controlled sensitive-data policy is in place.
6. Place audit advisors inside the tool loop when you need to capture every tool-selection decision by the model.
7. Never synthesize a tool-execution audit solely from a `REQUESTED` event.
8. Have the service attach `sourceSystem`, `resourceRef`, `version`, and timestamps after validating data.
9. Distinguish source time from retrieval time; never guess provenance when metadata is missing.
10. Preserve linkage between tool-call ID, callback attempt, and source/provenance.
11. Record denied, confirmation, timeout, error, limit, and `returnDirect` states accurately.
12. For batches/streams, count only complete tool calls, preserve order, and prevent duplicates.
13. Never put raw arguments/results, tokens, prompts, or credentials into default metric labels/logs.
14. Enforce ACLs, retention, encryption, and tamper-evident storage when required by audit rules.
15. Maintain unit/integration tests for event schema, tenant isolation, source mismatch, and single-turn lookup.

## Key Takeaways

- Tool definitions supplied to the model differ from tools selected by the model and tools actually executed.
- `ToolCallingAdvisor` orchestrates the loop; `ToolCallback`/services execute and verify data.
- `spring.ai.tool` observations provide tool name, duration, trace context, and tool-call ID in Spring AI 2.1.0; arguments/results are not exported by default.
- An advisor **inside** the tool loop can record tool-selection decisions on each model round.
- Provenance must be produced by verified adapters/repositories—never trust provenance self-reported by the model or untrusted bodies.
- Audit events should capture requested, denied, started, succeeded, failed, source verified, and result delivered states.
- Tool-call IDs and version/source references help verify every step, but do not by themselves prove every sentence the model writes is accurate.
- Metrics, tracing, audit logs, and session history serve distinct purposes; combine them according to verification needs.
- Protecting sensitive data in logs is just as important as keeping a complete trail.

## References

- [Spring AI 2.1.0 Reference — Observability](https://docs.spring.io/spring-ai/reference/2.1/observability/index.html)
- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html)
- [Spring AI 2.1.0 Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/2.1/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 Reference — Advisors](https://docs.spring.io/spring-ai/reference/2.1/api/advisors.html)
- [Spring AI 2.1.0 Reference — Session Memory](https://docs.spring.io/spring-ai/reference/2.1/api/session.html)
- [Spring AI 2.1.0 API — ToolCallback](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/ToolCallback.html)
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)

Names such as `app.tool.*`, `ToolAuditSink`, `ToolExecutionAudit`, `VerifiedSource`, and `TOOL_REQUESTED/SUCCEEDED` events in this lesson are **application-side design patterns**. Spring AI provides the observation and tool-calling APIs, while preserving business evidence, source refs, data-redaction policies, and audit durability is implemented by your application.
