# Correlating Tool Call IDs with Model Calls and Application Requests

A user asks a Spring AI assistant: **"Has order DH-204 failed delivery? If it failed, create a support ticket."** The model calls `lookup_order`, receives the status `DELIVERED`, yet still issues a `create_support_ticket` command afterward. The logs show two "tool completed" lines and three model calls. Without identifiers linking the events, it is very hard to answer: **which model call requested which tool, which callback executed that request, which result was fed back to the model, and which user request the entire flow belongs to?**

This is the **correlation** problem. A `tool call ID` returned by the model/provider is not always the ID of the executing callback, nor is it the HTTP request ID or trace ID. Understanding these identifier layers helps build a verifiable event chain, analyze tool failures, latency, and cost, and use traces to evaluate **tool-calling correctness** rather than looking only at the final answer.

This lesson belongs to the **Tool Observability** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI application quality using datasets, relevance, fact checking, RAG, and tool calling; while measuring metrics, traces, cost, and latency to detect quality degradation across prompt, model, tool, and pipeline versions. The focus of this lesson is **correlating tool call IDs with the right model call and application request**, even when there are multiple tools, retries, parallel execution, or mid-flight failures.

> **Principle:** use **IDs to express relationships**, rather than inferring relationships solely from tool names, temporal proximity, or log line order. Identifiers need a clear **uniqueness scope** and must be generated at the right ownership boundary.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **application request ID**, **trace/span ID**, **model request/turn ID**, **provider tool call ID**, **callback invocation/attempt ID**, and **logical operation ID**.
2. Describe how a tool request in model output travels through dispatch, callback, tool result message, and the next model call.
3. Design **scoped correlation keys**, avoiding mismatches when a provider does not emit an ID or reuses an ID value in another turn.
4. Record **one-to-many** relationships across application requests, model rounds, tool requests, and callback attempts; handle **fan-out, retries, parallelism, and timeouts**.
5. Create structured event records, reconstruct execution chains from logs/traces, and check for missing or duplicate links.
6. Combine Spring AI `ChatClient`, `@Tool` methods, and Micrometer Observation/Tracing at a level appropriate for your project version.
7. Keep **per-instance IDs** in access-controlled logs/traces, and only use **low-cardinality tags** for metrics.
8. Connect tool traces with human/rule labels to distinguish **tool ran successfully** from **agent behaved correctly for the business**.

## 2. From One Question to Multiple Model and Tool Turns

A simple workflow can require sending messages to the model multiple times:

```text
USER REQUEST R-204:
"If DH-204 failed delivery, open a support ticket."

  MODEL REQUEST M-01:
    Model suggests tool call TC-01:
      name = lookup_order
      arguments = {"orderId":"DH-204"}

  TOOL CALLBACK INVOCATION I-01:
    Execute lookup_order("DH-204")
    result = {"deliveryStatus":"DELIVERED"}

  TOOL RESULT MESSAGE:
    Attached to TC-01, carrying DELIVERED

  MODEL REQUEST M-02:
    Receives result of TC-01
    Model suggests tool call TC-02:
      name = create_support_ticket
      arguments = {"orderId":"DH-204"}

  TOOL CALLBACK INVOCATION I-02:
    Execute create_support_ticket(...)
    result = {"ticketId":"SUP-51"}

  TOOL RESULT MESSAGE:
    Attached to TC-02, carrying ticketId SUP-51

  MODEL REQUEST M-03:
    Receives result of TC-02
    Final answer: "I have created ticket SUP-51."
```

One **application request** contains three **model turns** and two **tool call proposals**. Each tool request is paired with a corresponding **callback invocation** and a result for the model to continue. Both callbacks may return technical success, yet **the workflow is wrong** because the model created a ticket when the status was `DELIVERED`, not failed delivery.

You cannot infer this bug from two independent "callback success" lines. You need to join **user intent → model tool request → callback execution → tool result → next model decision** into a single causal chain.

### 2.1. Distinguishing Request and Execution

| Concept | What happened | Is it certain the callback ran? |
|---|---|---|
| **Model-suggested tool call** | Model output requests a tool and arguments | **No** |
| **Tool dispatch** | System resolves tool name, parses/validates arguments | **Not necessarily** |
| **Callback invocation** | Tool code was actually called | **Yes** |
| **Callback attempt** | One execution try; a retry creates a new attempt | **Yes** |
| **Tool result message** | Result returned into the model's conversation loop | Can represent success, controlled error, or be missing |
| **Logical operation** | One business goal, possibly spanning multiple attempts | Not necessarily identical to a single model request turn |

If the tool name does not exist or arguments are rejected **before entering the callback**, record the failure at the dispatch layer. Never fabricate a "callback success" merely because the model emitted a tool request. Conversely, if a callback times out, you must know **which attempt was started** even if no complete tool result exists.

## 3. Seven Types of Identifiers and Their Scopes

To keep them clear, use an illustrative set of IDs:

| ID | Example | Unit identified | Who typically issues it? |
|---|---|---|---|
| **`applicationRequestId`** | `req-204` | One business/HTTP request or agent task | Application/gateway |
| **`traceId`** | `tr-8f...` | One distributed trace | Tracing runtime, in the system's format |
| **`spanId`** | `sp-a1...` | One specific span in a trace | Tracing runtime |
| **`modelRequestId`** | `model-turn-01` | One application call to the model | Application or model metadata if available |
| **`providerToolCallId`** | `call_v7` | One tool request identified by model output | Model/provider when the API supports it |
| **`callbackInvocationId`** | `invoke-01` | One callback attempt that actually runs | Application/instrumentation |
| **`logicalOperationId`** | `support-op-204` | One business goal used to group retries/check idempotency | Business orchestrator |

Additional fields may be needed:

- **`modelResponseId`:** identifier of the response from the provider, when available.
- **`toolCallOrdinal`:** position of the tool call within the same response when no provider tool call ID exists.
- **`toolResultMessageId`:** application-managed ID of a result message.
- **`attemptIndex`:** retry sequence number within a logical operation or a tool request, per convention.
- **`agentRunId`/`conversationId`:** agent session or conversation; one conversation can span multiple `applicationRequestId`s.
- **`parentSpanId`/`span links`:** tracing relationships, which do not completely replace business relationships between tool requests/results.

**Do not treat these IDs as synonymous.** A `traceId` can span all three model requests and two callbacks; a `providerToolCallId` points only to a specific proposal in the model output, while retries can produce **multiple `callbackInvocationId`s** for one proposal.

### 3.1. Who Owns ID Assignment?

Principles:

- **Application request ID:** issued by the application gateway/agent runner, or trusted after validation; never accept arbitrary values from LLM text answers.
- **Trace/span IDs:** issued by the tracing system and propagated per protocol; upstream context may be accepted via trusted mechanisms, while still requiring policies against spoofed data at public boundaries.
- **Provider tool call ID:** read from the structured metadata of the **model response**, not extracted from text answers that happen to look like JSON.
- **Invocation ID:** generated **fresh for each callback attempt**. Never use `tool.name` or `orderId` alone as an ID because multiple calls can share both values.
- **Logical operation ID:** determined by the application to identify an operation needing idempotency; it may persist across retries, but never reuse one shared ID for two different operations.

An order code like `DH-204` is **business data**, not a `providerToolCallId` or `traceId`. Two users can ask about the same order code, and their two agent runs **must not be merged** into a single tool call.

## 4. Safe Correlation Keys: Scope First, ID Second

A dangerous assumption is that **`providerToolCallId` is always unique across every request and all time**. In practice, uniqueness guarantees vary across providers, API versions, and response scenarios. A reliable application must **explicitly record scope** rather than relying on unpromised global uniqueness.

### 4.1. Recommended Keys

For a tool call that has a provider ID:

```text
ToolCallKey =
(
  applicationRequestId,
  modelRequestId,
  providerToolCallId
)
```

When the provider **does not issue a stable tool call ID**, use an **application-generated internal key**:

```text
ToolCallKey =
(
  applicationRequestId,
  modelRequestId,
  appToolCallKey
)

appToolCallKey can be constructed from:
  responseIndex + toolCallOrdinal
or a unique ID issued by the application when reading the model response.
```

**You must distinguish `appToolCallKey` from `providerToolCallId` in stored data.** If the API has no native ID, do not invent a value and report it as provided by the provider.

For an application with multiple nodes/workers, `modelRequestId` must be unique within the defined scope; an application-issued random ID/ULID can be used. If you want to use turn indices `1,2,3`, the key must also include `applicationRequestId` and the corresponding session state.

### 4.2. Two Model Turns Can Reuse the Same ID String

```text
Request req-204
  Model turn M-01 -> providerToolCallId = "call_1"
  Model turn M-02 -> providerToolCallId = "call_1"
```

If a table stores a unique key of only `call_1`, the later turn can **overwrite or mismatch the earlier turn's result**. The two correct keys are:

- `(req-204, M-01, call_1)`
- `(req-204, M-02, call_1)`

For a long-running system, you also need a policy ensuring application IDs do not collide across instances/deployments. What matters is not a specific UUID syntax, but having a real **uniqueness contract and storage constraint**.

### 4.3. Do Not Match by Temporal Proximity

A flawed heuristic:

> "Take the tool result that appears right after the tool call with the same name."

It fails when the model proposes **two tool calls with the same name but different arguments**, or when callbacks finish out of request order. Match properly using **keys, invocation metadata, and result linkage**. Timestamps and tool names are investigative clues, **not reliable identity keys**.

## 5. Correlation Flow from Model Response to Tool Result Message

A typical flow (orchestrated automatically or manually) consists of:

1. **Generate the application request/run ID**, and open the parent trace/span per configuration.
2. **Before the model call**, issue `modelRequestId`, and record model/prompt versions and trace context.
3. **Receive the model response**. If there are tool requests, read the list via the structured API, extracting tool name, arguments, and **provider tool call ID if present**.
4. **Register each tool request** with its `ToolCallKey` and `toolCallOrdinal`. One response may contain multiple tool requests.
5. **Dispatch** via the tool registry. If rejected before the callback, record `DISPATCH_REJECTED` and the reason; do not fabricate a fake invocation.
6. **Right before each callback attempt**, issue a new `callbackInvocationId`; store the `ToolCallKey` → invocation link.
7. **When the callback finishes**, record outcome, duration, error category, and permitted result/result summary. Retries create a new attempt, still linked to the same logical operation/call per convention.
8. **Create the tool result message** corresponding to the tool call in the model response. If the provider protocol requires the original call ID, use **that exact ID**, not `callbackInvocationId` as a substitute.
9. **Send tool results to the next model request** in the order and format required by the API/provider. Record the next `modelRequestId` and which tool call keys were supplied results.
10. **Aggregate traces and evaluate**: compare tool sequence/arguments/results against rules or human labels.

### 5.1. Sequence Diagram

```mermaid
sequenceDiagram
    participant U as Application
    participant M as ChatModel
    participant D as Tool dispatcher
    participant T as Tool callback
    participant L as Event store/tracing
    U->>L: appRequest=req-204
    U->>M: modelRequest=M-01
    M-->>U: toolCallId=call-01, lookup_order
    U->>L: proposed(req-204,M-01,call-01)
    U->>D: dispatch call-01
    D->>T: invocation=inv-01
    T-->>D: deliveryStatus=DELIVERED
    D->>L: completed(inv-01, call-01)
    D-->>U: tool result for call-01
    U->>M: modelRequest=M-02 + result(call-01)
    M-->>U: final answer
    U->>L: response done, trace closed
```

The diagram depicts only **business relationships**; actual parent-child spans in tracing may differ depending on Spring AI/tool execution mode and context propagation.

### 5.2. Preserve `tool call ID` When Creating Result Messages

Many tool calling protocols use a field equivalent to `tool_call_id` to connect the **tool result message** with the assistant's **request**. If the framework creates tool result messages automatically, it is usually responsible for attaching this link per the provider protocol. When building a manual tool loop, the developer must implement it accurately per the corresponding API.

If you pass `callbackInvocationId` `inv-01` where the provider expects `call-01`, the next model request may be rejected or fail to match the response. An application needs to store both:

```text
providerToolCallId = "call-01"       // model protocol
callbackInvocationId = "inv-01"      // logging and application operations
```

**Do not turn a log correlation ID into a model protocol ID** just because both are strings.

## 6. Structured Event Data to Reconstruct the Flow

An event-based record is a simple way to query and verify linkage quality. Example of an **application-designed** schema, not a default Spring AI format:

```json
{
  "eventType": "TOOL_CALLBACK_COMPLETED",
  "eventId": "event-204-05",
  "occurredAt": "2026-11-27T10:00:00Z",
  "applicationRequestId": "req-204",
  "agentRunId": "agent-run-204",
  "traceId": "example-trace-id",
  "parentSpanId": "example-parent-span",
  "spanId": "example-callback-span",
  "modelRequestId": "model-turn-01",
  "modelResponseId": "provider-response-01",
  "providerToolCallId": "call-01",
  "appToolCallKey": "model-turn-01:0",
  "toolCallOrdinal": 0,
  "callbackInvocationId": "inv-01",
  "logicalOperationId": "op-lookup-DH-204",
  "attemptIndex": 1,
  "canonicalToolName": "lookup_order",
  "toolSchemaVersion": "orders-v2",
  "executionStatus": "COMPLETED",
  "outcome": "success",
  "durationMs": 82,
  "resultCategory": "DELIVERED",
  "inputPayloadLogged": false,
  "outputPayloadLogged": false
}
```

The IDs in this example are **illustrative values**, not technically valid OpenTelemetry trace ID formats. Real systems must use values generated by the tracing runtime when integrating with exporters/collectors, and use measured timestamps/durations rather than fabricated times.

### 6.1. Which Event Types Should Exist?

| Event | When to record? | Required application-level IDs |
|---|---|---|
| `APP_REQUEST_STARTED` | User task begins | `applicationRequestId` |
| `MODEL_REQUEST_STARTED` | Sending a model turn | `applicationRequestId`, `modelRequestId` |
| `MODEL_TOOL_CALL_PROPOSED` | Model returns a tool call request | `modelRequestId`, scoped tool call key |
| `TOOL_DISPATCH_REJECTED` | Unresolved/invalid before callback | scoped tool call key, reason category |
| `TOOL_CALLBACK_STARTED` | Callback attempt starts | scoped key, `callbackInvocationId` |
| `TOOL_CALLBACK_COMPLETED` | Callback attempt ends | `callbackInvocationId`, outcome/duration |
| `TOOL_RESULT_EMITTED` | Result created to send back to model | scoped key, `toolResultMessageId` |
| `MODEL_REQUEST_CONSUMED_TOOL_RESULTS` | Next model request receives results | new `modelRequestId`, list of scoped keys |
| `APP_REQUEST_FINISHED` | Request completes or fails | `applicationRequestId`, final status |

An application does not necessarily have to store **every raw event** forever. You can combine structured logs, sampled traces, and an event/counter store with an appropriate retention period. However, if a linkage ratio requires **complete counts**, do not calculate it by assuming a sampled trace backend contains 100% of all calls.

### 6.2. One-to-Many Relationships to Represent

```text
Application Request 1
 ├── Model Request 1
 │    ├── Tool Call A
 │    │    ├── Callback Attempt A.1
 │    │    └── Callback Attempt A.2 (retry)
 │    └── Tool Call B
 │         └── Callback Attempt B.1
 ├── Model Request 2 (receives results A and B)
 │    └── Tool Call C
 │         └── Callback Attempt C.1
 └── Model Request 3 (final answer)
```

Takeaways from the diagram:

- `modelToolCallId` is not synonymous with `callbackInvocationId`;
- Retries **do not by default create a new tool request** from the model;
- Two tool requests in a single model response can run in parallel;
- A subsequent model request can **receive multiple results** from different tool calls.

## 7. Which IDs Should Be Emitted to Metrics, Logs, and Traces?

`traceId`, `applicationRequestId`, and `callbackInvocationId` are nearly unique values. Putting them into **metric tags** can create vast numbers of time series, driving up costs and overloading the observability system.

| Data | Metric tag? | Log/trace? | Notes |
|---|---|---|---|
| Canonical `tool.name` | **Yes**, if registry is finite | Yes | Avoid raw names fabricated by the model |
| `tool.outcome` | **Yes** | Yes | `success`, `timeout`, `dependency_error`... |
| `tool.version` | Yes, if version count is bounded | Yes | Regression tracking |
| `model.provider`/`model.family` | Yes, if cardinality is controlled | Yes | Do not use arbitrary names from prompts |
| `applicationRequestId` | **No** | Yes, with proper permissions | Unique per request |
| `traceId`/`spanId` | **No** | Yes | Managed by the tracing system |
| `providerToolCallId` | **No** | Yes if available | Do not trust as globally unique |
| `callbackInvocationId` | **No** | Yes | Unique per attempt |
| `orderId`, email, raw arguments | **No** | Restricted and masked | Business/sensitive information |
| `exception.message` | **No** | Only after redaction | May contain secrets |

Emit aggregated metrics by **tool kind, status, and version**, while keeping detailed correlation in logs/traces/event stores. To inspect a specific turn, search by trace ID in the tracing system or request ID in the log index, not via time-series metric labels.

### 7.1. Do Not Trust Strings in the Answer as Metadata

A generator may produce text:

```text
tool_call_id = call-999
Status: SUCCESS
```

That is **model-generated content**, not execution data from the dispatcher. Only take provider tool call IDs from **structured model response metadata**, or have the application issue an internal key when missing. Do not regex-scan the answer and write a "metadata-looking" ID into the ledger.

## 8. Spring AI: Which Layer Can IDs Live In?

Spring AI provides `ChatModel`, `ChatClient`, tool calling/`ToolCallback`, and tool declaration mechanisms such as `@Tool`. These APIs can vary by Spring AI version, provider, and tool execution mode.

There are two common orchestration modes to distinguish:

### 8.1. Framework-Managed Automatic Tool Calling

The application calls `ChatClient`; the framework can handle the tool request → callback → tool result → next model loops internally. The advantage is less orchestration code. However:

- A `@Tool` method typically receives only converted **business arguments**, such as `orderId`.
- **Do not assume** a `@Tool` method automatically has `providerToolCallId`, `modelRequestId`, and `applicationRequestId` in its parameters.
- Built-in tool observations/metadata can vary by version/configuration; check **documentation and actual traces**.
- To accurately pair a tool request ID with a callback ID, you may need hooks in the **tool calling manager/dispatcher**, callback wrappers, or an observation mechanism matching your version.

If your goal is only measuring latency/outcome per tool, built-in observations may suffice. If your goal is **one-to-one auditing per provider tool call ID**, verify whether the version/framework actually passes that ID down to the instrumentation layer.

### 8.2. Application-Controlled Orchestration Loop

If the application needs a complete event ledger with custom mapping and dispatch policies, you can use an explicit orchestration loop **if the framework/provider allows**:

```text
1. Issue modelRequestId before calling the model.
2. Call the model configured not to auto-execute tools where custom control is needed.
3. Read structured tool requests from the model response.
4. Generate keys and record MODEL_TOOL_CALL_PROPOSED.
5. Resolve tools, issue callbackInvocationId for each attempt.
6. Execute tools and record outcome, duration.
7. Build tool result messages with protocol-accurate tool call IDs.
8. Call the model next with the tool result messages.
9. Repeat until final answer or round/timeout limit.
```

This is **architectural pseudocode**, not a specific API guaranteed to have identical names across all Spring AI versions. If choosing this approach, verify the library version's tool calling capabilities, tool result roles, internal execution settings, and context passing. **Do not execute side-effecting tools twice** by leaving auto-execution enabled while also dispatching manually.

### 8.3. How to Verify the Integration

Before writing custom instrumentation:

1. Use a read-only `lookup_order` tool in a test environment.
2. Enable observability appropriate for your Spring AI/Spring Boot/Micrometer version.
3. Inspect a model response with two tool requests; confirm **whether the tool call ID is present in the provided API structures/traces**.
4. Inspect callback spans, tool outcomes, parent/child relationships, and whether subsequent model turns can be traced back to tool result messages.
5. If an ID is missing at a boundary, add an **application-issued ID** there, without pretending it is a provider ID.
6. Verify you do not create overlapping boundary instrumentation causing each callback to be counted twice.
7. Explicitly document the **Spring AI version, model/provider, tool execution mode, and observation convention** in the project's deployment docs.

## 9. Java Example: A Ledger Correlating Tool Requests with Callback Attempts

The Java 17+ code below demonstrates **deterministic application-owned logic**. It is provider-independent and makes no network calls. The ledger illustrates a **sequential aggregation process over collected events**; in a multithreaded application, use an event store/transaction or proper synchronization rather than sharing this `HashMap` directly across parallel callbacks.

**The `ToolCallKey` must be created right when reading the structured model response.** When the provider does not issue an ID, create a separate `appToolCallKey` and record its source. The example assumes `callKey` is already an internal key unique **within the scope of `modelRequestId`**, whether its origin is the provider or the application.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class ToolCallLinkLedger {

    public record ToolCallKey(
            String appRequestId,
            String modelRequestId,
            String callKey) {
    }

    public record Proposed(
            ToolCallKey key,
            String canonicalToolName,
            int toolCallOrdinal,
            String providerToolCallId) {
    }

    public record Attempt(
            String invocationId,
            ToolCallKey key,
            int attemptIndex,
            String outcome) {
    }

    public record ResultLink(
            ToolCallKey key,
            String resultMessageId,
            String consumingModelRequestId) {
    }

    private final Map<ToolCallKey, Proposed> proposals =
            new HashMap<>();
    private final Map<String, Attempt> attemptsByInvocation =
            new HashMap<>();
    private final Map<ToolCallKey, List<Attempt>> attemptsByCall =
            new HashMap<>();
    private final Map<ToolCallKey, ResultLink> results =
            new HashMap<>();

    public void recordProposed(Proposed p) {
        if (p == null || p.key() == null
                || blank(p.key().appRequestId())
                || blank(p.key().modelRequestId())
                || blank(p.key().callKey())
                || blank(p.canonicalToolName())
                || p.toolCallOrdinal() < 0
                || proposals.putIfAbsent(p.key(), p) != null) {
            throw new IllegalArgumentException(
                    "Invalid or duplicate proposed tool call");
        }
    }

    public void recordAttempt(Attempt a) {
        if (a == null || blank(a.invocationId())
                || a.key() == null
                || !proposals.containsKey(a.key())
                || a.attemptIndex() < 1
                || blank(a.outcome())
                || attemptsByInvocation.containsKey(a.invocationId())) {
            throw new IllegalArgumentException(
                    "Invalid attempt or missing proposal");
        }

        List<Attempt> previous = attemptsByCall
                .computeIfAbsent(a.key(), ignored -> new ArrayList<>());

        boolean duplicateIndex = previous.stream()
                .anyMatch(x -> x.attemptIndex() == a.attemptIndex());

        if (duplicateIndex) {
            throw new IllegalArgumentException(
                    "Duplicate attempt index for one tool call");
        }

        attemptsByInvocation.put(a.invocationId(), a);
        previous.add(a);
    }

    public void recordToolResult(ResultLink r) {
        if (r == null || r.key() == null
                || !proposals.containsKey(r.key())
                || blank(r.resultMessageId())
                || blank(r.consumingModelRequestId())
                || results.putIfAbsent(r.key(), r) != null) {
            throw new IllegalArgumentException(
                    "Invalid or duplicate tool result link");
        }
    }

    public List<ToolCallKey> withoutCallbackAttempt() {
        List<ToolCallKey> missing = new ArrayList<>();
        for (ToolCallKey key : proposals.keySet()) {
            if (!attemptsByCall.containsKey(key)) missing.add(key);
        }
        return missing;
    }

    public List<ToolCallKey> withoutToolResult() {
        List<ToolCallKey> missing = new ArrayList<>();
        for (ToolCallKey key : proposals.keySet()) {
            if (!results.containsKey(key)) missing.add(key);
        }
        return missing;
    }

    public int proposedCount() { return proposals.size(); }

    public int attemptCount() {
        return attemptsByInvocation.size();
    }

    public int emittedResultCount() {
        return results.size();
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

Example of recording the links:

```java
var ledger = new ToolCallLinkLedger();

var key = new ToolCallLinkLedger.ToolCallKey(
        "req-204", "model-turn-01", "call-01");

ledger.recordProposed(
        new ToolCallLinkLedger.Proposed(
                key, "lookup_order", 0, "call-01"));

ledger.recordAttempt(
        new ToolCallLinkLedger.Attempt(
                "inv-01", key, 1, "success"));

ledger.recordToolResult(
        new ToolCallLinkLedger.ResultLink(
                key, "tool-result-message-01", "model-turn-02"));

// proposedCount = 1
// attemptCount = 1
// emittedResultCount = 1
// withoutCallbackAttempt = []
// withoutToolResult = []
```

### 9.1. Understanding the Example's Limits Properly

- The code demonstrates **how to model relationships** and detect missing/duplicate links; it **does not guarantee event ordering, thread safety, or durability across process crashes**.
- `recordAttempt` in the example takes completed attempt outcomes; in production, have separate **STARTED** and **COMPLETED/FAILED** events to detect callbacks that started and then lost contact.
- `ResultLink` records only **one final result message** per tool call. For flows with streaming chunks or intermediate statuses, event design should support multiple events while preserving **one protocol-level final result** when appropriate.
- `withoutToolResult` is not automatically a bug: dispatch may have rejected the call, the request may have been cancelled, or the provider/app intentionally ended the loop with an error. You must **attach the cause** rather than lumping everything together as "lost result".
- Before saving an actual `ResultLink`, verify it belongs to the **right tool call key** and that the consuming model turn follows the turn that created the call. This snippet does not validate chronological order.
- If the provider uses the same `providerToolCallId` twice within one response, rely on the provider contract to flag a protocol error or generate a distinguishing internal key, **never silently overwrite**.
- In multi-worker systems, use a database/queue with **unique constraints** on `ToolCallKey`, `callbackInvocationId`, and `resultMessageId`; treat redelivered events in *at-least-once* systems as **idempotent** rather than creating new links.

### 9.2. Do Not Equate a Callback Retry with a New Tool Request

Suppose callback `inv-01` times out and is retried as `inv-02`:

```text
ToolCallKey=(req-204,model-turn-01,call-01)
  Callback attempt 1: inv-01 -> timeout
  Callback attempt 2: inv-02 -> success
  Tool result message: tool-result-message-01
```

This is **one model tool request, two callback attempts, one final tool result**. If the model **itself proposes another** tool request in the next turn, a new `ToolCallKey` must be created even if the arguments are identical.

For tools with side effects, retries must not rely solely on the callback timing out: the external operation may already have completed. You need an **idempotency key**, commit status, and verification mechanism per business logic.

## 10. Spring AI Example: Creating Parent Spans for the Request and Business Tool

The following Java illustration uses `ChatClient` and `@Tool`. It shows how to create observations at the **application request** and **tool body** boundaries via Micrometer Observation. These are two application-named observations; they **do not automatically produce the `provider tool call ID` ↔ `invocation ID` mapping**. To obtain that mapping, hook into the dispatcher/tool execution layer as discussed in section 8.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.annotation.Tool;

import java.util.Objects;

public final class ObservableSupportAgent {

    public record OrderSnapshot(
            String orderId, String deliveryStatus) {
    }

    public interface OrderService {
        OrderSnapshot lookup(String orderId);
    }

    public static final class OrderTools {
        private final OrderService service;
        private final ObservationRegistry registry;

        public OrderTools(OrderService service, ObservationRegistry registry) {
            this.service = Objects.requireNonNull(service);
            this.registry = Objects.requireNonNull(registry);
        }

        @Tool(description = "Look up delivery status by order ID")
        public OrderSnapshot lookupOrder(String orderId) {
            Observation obs = Observation
                    .createNotStarted("app.ai.tool.business.lookup", registry)
                    .lowCardinalityKeyValue("tool.name", "lookup_order");

            String outcome = "error";
            obs.start();

            try (Observation.Scope scope = obs.openScope()) {
                OrderSnapshot result = service.lookup(orderId);
                outcome = "success";
                return result;

            } catch (RuntimeException ex) {
                obs.error(ex);
                throw ex;

            } finally {
                obs.lowCardinalityKeyValue("tool.outcome", outcome);
                obs.stop();
            }
        }
    }

    private final ChatClient agentClient;
    private final OrderTools tools;
    private final ObservationRegistry registry;

    public ObservableSupportAgent(
            ChatModel generatorModel,
            OrderTools tools,
            ObservationRegistry registry) {

        this.agentClient = ChatClient.builder(generatorModel).build();
        this.tools = Objects.requireNonNull(tools);
        this.registry = Objects.requireNonNull(registry);
    }

    public String answer(String question) {
        Observation root = Observation
                .createNotStarted("app.ai.agent.request", registry)
                .lowCardinalityKeyValue("agent.flow", "support");

        root.start();

        try (Observation.Scope scope = root.openScope()) {
            // Framework may orchestrate tool calls internally.
            return agentClient.prompt()
                    .user(question)
                    .tools(tools)
                    .call()
                    .content();

        } catch (RuntimeException ex) {
            root.error(ex);
            throw ex;

        } finally {
            root.stop();
        }
    }
}
```

### 10.1. What This Code Measures and Does Not Measure

**Measured when observability is configured properly:**

- Request duration at `app.ai.agent.request`;
- Execution duration of the tool body at `app.ai.tool.business.lookup`;
- Success/error outcome of the tool body;
- Parent–child span relationships in synchronous calls when observation scope/context is propagated correctly.

**Not automatically provided by this snippet:**

- Provider `tool_call_id` for each model proposal;
- `modelRequestId` for model turns run internally by the framework;
- One-to-one mapping between tool requests and callback invocations, especially with multiple/parallel requests;
- Retry policy/`logicalOperationId`/idempotency key;
- Classification of parse/dispatch errors **before entering the `@Tool` method**;
- Verification that the tool trace is business-correct.

If Spring AI already provides a tool callback observation at the same boundary, the observation inside `@Tool` should be understood as an **additional business span**, and must not be added together with the framework's callback span when reporting callback attempt counts. Check version docs and actual traces before choosing boundaries.

### 10.2. Putting Correlation IDs at the Right Layer

To emit `MODEL_TOOL_CALL_PROPOSED` with the provider ID and `TOOL_CALLBACK_STARTED` with the invocation ID, you need a layer that actually sees **both the model tool request metadata and the callback call**. This can be:

- An application layer that orchestrates tool requests directly;
- A wrapper/hook supported by your specific Spring AI version at tool dispatch;
- An adapter managed by the development team right before calling the implementation;
- An observation convention/tracing integration if the framework already exposes complete metadata.

**Do not change the signature `@Tool lookupOrder(String orderId)` to add a `providerToolCallId` parameter assuming the framework will fill it automatically.** The model may treat that parameter as a **business argument it must generate**, which is both unreliable and corrupts the tool schema. Context IDs must travel via the **orchestration metadata channel**, not a model-determined payload.

## 11. Trace Relationships, Observations, and Business Correlation Are Not the Same

In distributed tracing:

- **Trace** is the collection of related spans in a distributed request/flow.
- **Span** measures a unit of work: HTTP request, model request, callback, downstream API call.
- **Parent/child** represents one form of causal relationship within an execution context.
- **Span link** can connect related tasks that do not fit a single-parent model, such as across queues or batching.
- **Application correlation IDs** describe business relationships that automatic tracing does not always know about, such as one tool request leading to two retry attempts.

### 11.1. One Trace ID Can Span Multiple Model Turns

```mermaid
flowchart TD
    A["Application request req-204 / trace TR-1"] --> M1["Model request M-01"]
    M1 --> C1["Model tool call (M-01,call-01)"]
    C1 --> I1["Callback invocation inv-01"]
    I1 --> DB["Downstream order DB"]
    I1 --> O1["Tool result for call-01"]
    O1 --> M2["Model request M-02"]
    M2 --> C2["Model tool call (M-02,call-02)"]
    C2 --> I2["Callback invocation inv-02"]
    I2 --> API["Downstream support API"]
    I2 --> O2["Tool result for call-02"]
    O2 --> M3["Model request M-03 / final answer"]
```

The diagram is a **logical DAG for reconstruction**, meaning not every arrow must correspond to an actual OpenTelemetry parent-child relationship. Often multiple spans share the same trace ID, while the provider tool call ID linkage must be stored separately in event attributes.

### 11.2. Why Keep Both Trace ID and Tool Call Key?

Both `lookup_order` and `create_support_ticket` can belong to the **same trace**, yet `traceId` alone is not enough to know:

- Which **model round** proposed which tool call?
- Was the result of tool call A actually fed to the second model turn?
- How many times was tool call A retried?
- Which result was the model using when it decided to call tool B?

**Trace ID helps locate the whole flow; tool call key builds true one-to-one/one-to-many linkage.** Never substitute one for the other.

## 12. Propagating Correlation Across Threads, Async, and Other Systems

In a synchronous system, observation scope can be propagated along the current call stack. But when a callback is handed off to an executor, message queue, Reactor, or remote service, context **can be lost** without proper propagation configuration.

### 12.1. Three Layers of Information to Propagate

1. **Trace context:** standard trace/span and the propagation mechanism in use; allows downstream spans to attach to the trace.
2. **Application correlation:** `applicationRequestId`, `logicalOperationId`, or task identifier; should stay in appropriately authorized metadata.
3. **Tool call linkage:** scoped `ToolCallKey`, `callbackInvocationId`; only needed in components that actually manage dispatch/results, no need to push them into every tool argument.

**Do not put IDs into the model prompt just to pass them to a callback** if they can be passed through orchestration context. The model might alter the ID, fabricate a different ID, or leak it in the final answer.

### 12.2. Asynchronous Callback Case

Suppose `create_report` only **enqueues a job and returns `jobId`**. The callback invocation might finish in 25 ms, while the actual job runs for 5 minutes.

- Callback observation: measures **scheduling time**.
- Job-processing span: measures **job execution time**.
- `logicalOperationId`/`jobId`: links the two business phases.
- `providerToolCallId`: links the model request with the **job submission command**, not automatically with job completion.
- Final answer may state "report created" only if there is an **actual completion signal**, not merely because the tool submitted the job successfully.

In a message broker model, you can use trace context propagation and span links; check exporter/sampling and security policies before placing IDs into message metadata.

### 12.3. Two Parallel Tools Returning Out of Order

```text
Model response M-01 suggests:
  call-A -> lookup_order(DH-204)
  call-B -> get_refund_policy("VN")

Callback execution:
  inv-A -> waits 800 ms
  inv-B -> finishes after 120 ms

Results arrive:
  call-B first, call-A second
```

If matched by **arrival order**, the policy result could be mistaken for the order lookup result. The right approach:

- `result-B` must link to `call-B`;
- `result-A` must link to `call-A`;
- The next model request receives results in the provider's **required format/protocol**, without guessing mapping from timing.

Each callback has its own invocation ID and span, even within the same request/trace.

## 13. Retries, Timeouts, and Limits of Correlation

### 13.1. One Proposal Can Cause Multiple Callback Attempts

```text
Application request = req-204
Model request = M-01
Tool call ID = call-01
Logical operation = op-lookup-204

  Attempt inv-01: dependency timeout
  Attempt inv-02: success
  Tool result: tool-result-01
```

If you report "tool calls = 2" without explanation, readers might think the model **requested twice**. In fact, the model proposed **once** and the application tried the callback **twice**. A dashboard should at minimum separate:

- Model-proposed tool calls;
- Dispatch-resolved tool calls;
- Callback attempts;
- Logical operations with retries;
- Final tool result messages.

### 13.2. Timeout Is a State Requiring Traceability

A timeout can happen:

- Before dispatch: callback **never ran**;
- Inside the callback: there is a callback attempt, but it did not complete normally;
- After downstream committed: callback timeout **does not prove the operation did not occur**;
- While returning the tool result to the model: callback succeeded, yet **the model never received the result**.

Thus each phase needs its own status, rather than collapsing everything into "tool failed". For write tools, use an **idempotency key** and verify status before retrying; never rely on the model's answer to decide whether to repeat an operation.

### 13.3. Tool Request Proposed Without a Callback

A `ToolCallKey` missing a callback can happen because:

1. The tool name does not exist;
2. Arguments failed schema validation and were rejected before the callback;
3. Authorization/precondition failure at dispatch;
4. The request was cancelled before execution;
5. Events were lost due to logging/exporter failures;
6. The trace was sampled out so the callback span does not appear, even though the callback actually ran.

Only by classifying by **dispatch outcome and a reliable event source** can you tell a "lost link" from **intentional non-execution**. Never take the absence of a sampled span as proof that the tool did not run.

## 14. Calculation Example: How Many Tool Requests Were Actually Correlated?

Suppose an offline evaluation run has:

- **100 application requests**;
- **170 model requests** (including model turns continuing after tool results);
- **120 model-proposed tool calls**;
- **4 tool calls rejected by the dispatcher** before the callback because the tool name was unregistered;
- **116 tool calls dispatched** to callbacks;
- Among the 116 logical tool executions, **14 operations were retried once**;
- Total **130 callback attempts** = 116 initial tries + 14 retries.

After the entire flow completes:

- **108 operations** return `success`;
- **5 operations** return valid `business_rejected`;
- **3 operations** end in technical failure;
- **113 valid tool result messages** are returned to the model for the 108 + 5 protocol-successful operations;
- The 4 dispatch rejections and 3 technical failures **do not produce tool result messages** in this illustrative policy; their requests terminate or report an error at the orchestration layer.

### 14.1. Ratios from the Right Denominator

| Metric | Formula | Result |
|---|---|---:|
| Proposal dispatch rate | 116/120 | **96.7%** |
| Attempts per dispatched call | 130/116 | **≈ 1.12** |
| Percentage of operations with retries | 14/116 | **≈ 12.1%** |
| Technical completion rate by operations, including `business_rejected` | (108+5)/116 | **≈ 97.4%** |
| Final technical error rate by operations | 3/116 | **≈ 2.6%** |
| Results received by model vs. all proposed calls | 113/120 | **≈ 94.2%** |
| Proposals without tool result due to recorded cause | (4+3)/120 | **≈ 5.8%** |

These numbers are **illustrative** and internally consistent in this example. The 94.2% rate is **not** "5.8% lost linkage" because all seven cases without a result have an **explicit operational reason**. A separate **unexplained linkage gaps** metric measures cases missing linkage without a valid terminal state.

### 14.2. Do Not Confuse Callback Attempt and Logical Operation Denominators

The 130 total attempts may include multiple timeouts or dependency failures that later succeeded on retry. To compute the **attempt technical error rate**, you need the outcome **of each attempt** — the final operation counts 108/5/3 are not enough to infer how many initial attempts failed. Never take `3/130` and call it the attempt error rate just because three operations ended in failure.

Similarly, 170 model requests differ from 120 proposed calls. To know "how many tools does the model call per turn on average", you can report `120/170 ≈ 0.71 proposals per model request`, noting the distribution can be skewed: some turns call no tools, while others request several tools at once.

### 14.3. Completeness Audit

An event ledger system should classify all 120 proposed calls into terminal states:

```text
120 proposed
  ├── 4 dispatch_rejected
  └── 116 dispatched
        ├── 113 terminal_result_emitted
        └── 3 callback_terminal_error
```

If the dashboard counts 120 proposed calls yet only **118** terminal states and no active cancellation/in-flight timeout, there are **two missing-state cases to investigate**. That is a genuinely useful **unresolved tool call linkage** metric.

## 15. Metrics and Queries for Event Reconstruction

**Illustrative** custom metrics:

| Metric | Unit | Suggested low-cardinality tags | Meaning |
|---|---|---|---|
| `app.ai.tool.proposed` | Counter | tool.name, model.family | How many tool calls the model proposed |
| `app.ai.tool.dispatched` | Counter | tool.name, dispatch.outcome | How many calls were resolved/forwarded to callbacks |
| `app.ai.tool.callback.duration` | Timer | tool.name, tool.outcome | Callback attempt latency |
| `app.ai.tool.callback.errors` | Counter | tool.name, error.category | Errors from executed callbacks |
| `app.ai.tool.retries` | Counter | tool.name, retry.reason | Retry attempts |
| `app.ai.tool.results.emitted` | Counter | tool.name, result.kind | How many tool result messages |
| `app.ai.tool.linkage.unresolved` | Counter/batch gauge | reason.category, workflow | Calls lacking an explained terminal state |
| `app.ai.agent.model.rounds` | Distribution | workflow, model.family | Model rounds per application request |

These are **not guaranteed default metric names** from Spring AI. If the framework/Micrometer already emits counts from a Timer/Observation, avoid double-counting. Choose names/schemas to match your library version, dashboards, and existing metric system.

### 15.1. A Logical Query to Find Mismatches

In a relational event store, the check can be expressed conceptually as:

```text
For each MODEL_TOOL_CALL_PROPOSED:
  key = (applicationRequestId, modelRequestId, callKey)

  Find the corresponding terminal state:
    - DISPATCH_REJECTED, or
    - CALLBACK_TERMINAL_ERROR, or
    - TOOL_RESULT_EMITTED, or
    - CANCELLED, or
    - IN_PROGRESS within time bound.

  If no valid state exists after the observation timeout:
    flag UNEXPLAINED_LINK_GAP for investigation.

  If >1 final TOOL_RESULT_EMITTED for the same key
  when the protocol allows only one:
    flag DUPLICATE_TOOL_RESULT.

  If a TOOL_RESULT_EMITTED points to a key with no PROPOSED:
    flag ORPHAN_TOOL_RESULT.
```

Use unique indexes and **scoped** constraints in the event store to block duplicates, while providing replay/idempotency handling when event delivery is *at-least-once*. Queries must define a clear **grace period** before flagging orphans: async events can arrive out of order.

### 15.2. Do Not Measure "Linkage Correctness" by Parsing Text

If the model writes "I called lookup_order" without a `MODEL_TOOL_CALL_PROPOSED` in structured metadata, that narrative **does not prove the call occurred**. Conversely, if a callback exists yet the final answer does not mention it, the callback still ran. **The source of truth for execution** is the dispatcher/observability/event store, not generator-produced text.

## 16. Measuring Latency and Cost Using the Right Relationships

An application request may go through:

```text
App request req-204
  Model M-01: 520 ms
  Tool call TC-01:
     callback attempt inv-01: 90 ms
  Model M-02: 610 ms
  Tool call TC-02:
     callback attempt inv-02: 340 ms
  Model M-03: 440 ms
  Other sequential overhead: 70 ms

End-to-end (purely sequential illustrative example):
  520 + 90 + 610 + 340 + 440 + 70 = 2,070 ms
```

This sum is valid only for this **non-overlapping sequential illustrative path**. If callbacks run in parallel, use the **actual elapsed time of the parent request**; do not add durations of two parallel spans to infer wall-clock time. If an HTTP/DB span is nested inside a callback, do not add it again to callback duration.

### 16.1. Model and Tool Costs

- **Model tokens:** take usage from **each model request**, summed by `applicationRequestId` and model version. Do not use callback count as a proxy for model calls.
- **Tool/API charges:** count by actual dependent service invocations/transactions if billed, distinguishing retries and cached calls.
- **Latency:** measure p50/p95/p99 separately for **model requests**, **callback attempts**, **logical operations**, and **end-to-end application requests**.
- **RAG context:** adding long sources can increase input tokens and model latency without necessarily increasing callback duration.
- **Traces/metrics cost:** span and log event volume also carry operational costs; use sampling/retention consciously without sacrificing events needed to reconstruct transactions.

A simple example: both model M-01 and M-02 incur token charges even though the user sent **one request**. Reporting "single-call model cost" instead of summing across `applicationRequestId` will underestimate the impact of multi-round tool calling.

### 16.2. Changing Prompts Can Increase Latency While Callbacks Stay Fast

After updating the agent prompt:

- Latency per `lookup_order` stays around ~100 ms;
- Tool calls per request increase from 1.0 to 1.8;
- Model rounds increase because the model queries the tool unnecessarily.

**End-to-end p95 increases** even though callback p95 is unchanged. In that case, the issue likely lies in the **model/prompt tool-calling policy**, not order lookup API performance. The `modelRequestId` ↔ `ToolCallKey` link lets you pinpoint which turn is making redundant calls.

## 17. Connecting Observability with Tool Correctness Evaluation

You can build a gold set with human evaluator data or business rules:

```json
{
  "sampleId": "support-case-204",
  "datasetVersion": "tool-eval-v2",
  "userIntent": "Only create ticket if DH-204 failed delivery",
  "orderSnapshot": {
    "orderId": "DH-204",
    "deliveryStatus": "DELIVERED"
  },
  "expectedToolSequence": [
    {"tool": "lookup_order", "orderId": "DH-204"}
  ],
  "observedToolSequence": [
    {"tool": "lookup_order", "orderId": "DH-204"},
    {"tool": "create_support_ticket", "orderId": "DH-204"}
  ],
  "humanOrRuleVerdict": "FAIL",
  "failureCategory": "INVALID_PRECONDITION",
  "applicationRequestId": "req-204",
  "modelRequestIds": ["M-01", "M-02", "M-03"],
  "traceId": "example-trace-id"
}
```

This record is an **illustrative schema**. When scoring for real, use canonical records with `ToolCallKey` and invocation references rather than just a list of tool names: a plain list is a **human-readable summary**, insufficient for multiple same-name tool calls or retries.

### 17.1. What Is Workflow Quality Measured By?

| What you want to know | Correlation data needed | Check |
|---|---|---|
| Did the model choose the right tool? | User intent, model tool request, tool name | Expected tool selection against gold set |
| Were the arguments right? | Tool request/validated arguments, user request | Schema and semantic assertions |
| Was the order right? | `ModelRequestId`, `ToolCallKey`, invocation/event index | Rule/state machine |
| Was the precondition met? | Which `lookup_order` result was passed to the model before `create_support_ticket` | Check order status and causal relationship |
| Did the callback actually succeed? | Invocation outcome, response/commit status | Technical/business outcome |
| Did the model use the result properly? | Tool result message and model continuation | Fact checking/faithfulness against tool output |
| Were dangerous retries triggered? | Logical operation ID, attempt index, idempotency status | Check no duplicate tickets created |
| Was regression caused by model or tool? | Prompt/model/tool schema/dependency versions | Compare on locked set with traces and human labels |

**Callback success ≠ agent correctness.** A completed ticket-creation API call can be a **serious agent failure** if calling that API was forbidden when `DELIVERED`.

### 17.2. Did the Tool Result Exist Yet the Model Never Received It?

If `TOOL_CALLBACK_COMPLETED` exists for `call-01` yet there is no `TOOL_RESULT_EMITTED` or consuming model continuation, distinguish:

- Callback finished, but result serialization failed;
- Tool result was lost because the request was cancelled;
- Next model request was never created due to timeout;
- Event/trace logging was dropped due to sampling or exporter issues;
- Tool result was delivered, yet the model still ignored its contents.

Only by linking **all checkpoints** can you tell where the failure occurred. If you lose the `modelRequestId` of the subsequent turn, it is easy to blame the model for ignoring tool output when in reality it **never received it**.

## 18. Correlation Test Scenarios You Should Not Miss

| Test | Scenario | Expectation |
|---|---|---|
| **TC01** | One model call, one tool, one callback success | Exactly one proposed, one invocation, one result |
| **TC02** | One model response proposes two tools with the same name | Two distinct `ToolCallKey`s, not matched by name |
| **TC03** | Two parallel tools, results return out of order | Each result links to the right scoped key |
| **TC04** | Callback times out then succeeds on retry | One tool request, two invocation IDs, one final result |
| **TC05** | Model in the next turn proposes the same tool again | **New `ToolCallKey`**; not mixed with old retry |
| **TC06** | Provider does not supply a tool call ID | Use `appToolCallKey`, mark ID source=APPLICATION |
| **TC07** | Two model rounds reuse the provider ID string | Scoping by `modelRequestId` prevents collision |
| **TC08** | Tool name does not exist | Dispatch rejected, **no** fake callback attempt |
| **TC09** | Tool result points to a key with no proposal | Detect orphan, do not guess mapping by timestamp |
| **TC10** | Two final tool results for one call | Detect duplicate or verify valid streaming mechanism |
| **TC11** | Async job scheduled but not finished | Distinguish callback completed from job completed |
| **TC12** | Trace context lost on thread switch | App correlation IDs remain clear; verify propagation to connect spans |
| **TC13** | Side-effect callback times out after commit | Idempotency/status recorded; no blind retry |
| **TC14** | Tracing sampling drops a callback span | Do not conclude callback never ran solely from span absence |
| **TC15** | User injects `tool_call_id=foo` into prompt | Do not treat that string as a structured provider ID |
| **TC16** | Two instrumentations enabled on the same boundary | Do not double-count callbacks or duplicate spans/counters |
| **TC17** | Model/tool error cancels subsequent round | Unfinished calls have a final failure/cancel reason |
| **TC18** | Multiple users query the same order ID | Do not merge calls by business key `orderId` |
| **TC19** | Model response returns final answer, calls no tools | Do not create fake proposed tool events |
| **TC20** | One callback invoked twice concurrently due to race | Detect two invocation IDs, check idempotency and block duplicate side effects |

In automated tests, use a **fake tool/repository**; do not execute real ticket creation or live transactions. Verify event counts using an event sink or test `ObservationRegistry` suitable for your Micrometer version; do not rely solely on a sampled tracing UI.

## 19. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Using only `tool.name` as correlation key | Mismatches two calls to the same tool | Scoped `ToolCallKey` |
| Treating provider tool call ID as globally unique | Collisions across model turns/requests | Add request/turn scope |
| Passing `callbackInvocationId` as `tool_call_id` to the model | Protocol violation, mismatched tool result | Keep provider ID and invocation ID separate |
| Creating an invocation per proposal even when tool never ran | Counts phantom callbacks | Issue invocation only when callback starts |
| Treating a retry as a new model tool proposal | Miscounts model decisions | Separate attempts and logical operations |
| Matching results by completion order | Fails when parallel/out-of-order | Match by validated ID |
| Using `orderId` to merge all tool calls | Mixes different users/sessions | Correlate by application request |
| Using text in model final answer as execution source | Model may misreport or hallucinate | Read structured tool/dispatcher events |
| Putting raw provider ID/request ID in metric tags | Cardinality and cost spike sharply | Put in access-controlled logs/traces |
| Assuming trace ID suffices to know which tool call produced which result | Missing model round ↔ call relationship | Store scoped keys and result links |
| Treating missing sampled span as callback not running | False conclusion from sampling | Use reliable events/counters, check sampling |
| Forgetting context propagation across executors/queues | Fragmented spans, hard to debug | Propagate context and correlation metadata |
| Assuming callback completion means model received result | Serialization/tool result transfer may fail | Track `TOOL_RESULT_EMITTED` and consumed |
| Counting callback success to declare agent correct | Agent may call tools under wrong preconditions | Gold set, rule/state-machine evaluation |
| Re-running side-effecting tool to "verify" trace | Creates duplicate tickets/transactions | Snapshots/mocks/idempotency |
| Enabling auto tool execution and also invoking callbacks manually | Side effects and traces duplicated | Choose one orchestration mode, check version |
| Not versioning prompt/model/tool schema | Unable to pinpoint regression causes | Record metadata per run and sample |

## 20. Implementation Workflow in a Spring AI Project

1. **Define counting units:** app requests, model requests, proposed tool calls, dispatch outcomes, callback attempts, logical operations, result messages.
2. **Choose ID policy:** scope of each ID, issuance mechanism, provider/application source, and unique key constraints.
3. **Determine tool mode:** framework auto-execution or application orchestration; verify where tool call ID metadata actually appears in your Spring AI version.
4. **Enable appropriate observability:** Spring Boot/Micrometer/tracing; verify actual parent-child spans and existing observations.
5. **Instrument missing boundaries:** model request, proposed calls, dispatch, callback invocation, result emission/consumption; avoid double-recording.
6. **Store structured events:** `ToolCallKey`, invocation/attempt, result link, status, timestamps, tool version, trace ID; protect sensitive data.
7. **Keep business IDs separate:** order ID, logical operation, and idempotency key do not replace model tool call IDs.
8. **Test concurrency/retries:** two tools with the same name, out-of-order results, timeouts, cancellations, duplicate final responses.
9. **Classify terminal outcomes:** result emitted, dispatch rejected, callback terminal error, cancelled; alert on unexplained linkage gaps.
10. **Aggregate metrics with the right denominators:** proposed/dispatched/callback attempts/operations/result messages, timeouts, and end-to-end latency.
11. **Connect tool traces to gold sets:** evaluate tool choice, args, preconditions, sequence, and model result handling.
12. **Compare versions:** lock dataset and rubric, track generator prompt/model, tool schema, downstream services, cost, and latency.
13. **Monitor production:** watch retries, orphans/duplicates, missing propagation, p95, tokens, and cost; inspect problematic traces.
14. **Maintain:** changing tools/providers/models requires re-running correlation tests and bounding side-effect risks.

### Checklist Before Considering Tracing Coverage Complete

- [ ] Reliable `applicationRequestId` exists for each application request.
- [ ] Separate `modelRequestId` exists for each model call turn.
- [ ] `providerToolCallId` is stored separately, explicitly noting when absent.
- [ ] Properly scoped `ToolCallKey` exists, not just tool name.
- [ ] Fresh `callbackInvocationId` exists for **every** actual execution attempt.
- [ ] Retries and logical operations are linked without being conflated.
- [ ] Tool results are linked to the **exact** call ID per model protocol.
- [ ] Dispatch rejection, error, timeout, and cancellation events exist.
- [ ] Parallel/out-of-order and duplicate call tests exist.
- [ ] Trace ID, span ID, and application IDs are not mixed up.
- [ ] High-cardinality IDs/request payloads are not written into metric tags.
- [ ] Timings and model/tool turn counts exist separately to compute cost/latency.
- [ ] Labels/rules check **tool-calling correctness**, not only callback success.
- [ ] Framework instrumentation was verified by **version** to avoid double-counting.

## 21. Practice Exercises

### Exercise 1 — Classify the IDs

An HTTP request has `applicationRequestId=req-01`, `traceId=tr-01`. Model request `M-01` proposes two tool calls `call-A` and `call-B`. Callbacks run with `inv-A-1` and `inv-B-1`. Only `call-A` times out and is retried with `inv-A-2`.

Determine:

1. Number of application requests, model requests, proposed calls, and callback attempts.
2. Should `inv-A-2` be used as the tool result ID sent to the model instead of `call-A`?
3. Which attempts must share the same `ToolCallKey`?

### Exercise 2 — Model Turns Reusing Native IDs

Within `req-01`, model `M-01` emits ID `call_1` for `lookup_order`. Turn `M-02` again emits ID `call_1` for `get_refund_policy`.

What key design prevents mismatches? What happens if the database only has key `providerToolCallId`?

### Exercise 3 — Results Completing Out of Order

The model returns `call-A -> lookup_order` and `call-B -> get_refund_policy`. B's callback finishes before A's. A piece of code takes "the next result" and attaches it to the first tool call.

What bug occurs? What correlation data needs to be added?

### Exercise 4 — Calculating Counts with the Right Denominators

Based on the section 14 example: 120 proposed calls, 4 dispatch rejects, 116 dispatched calls, 14 calls retried once, 130 total attempts, and 113 final tool result messages.

Calculate the dispatch rate, retry operations rate, final technical completion rate of dispatched calls, and percentage of proposed calls with a final tool result. Why are the 7 calls without a tool result in the example **not a correlation error**?

### Exercise 5 — Tool Success but Wrong Agent

`lookup_order("DH-204")` returns `DELIVERED`. The model still proposes `create_support_ticket("DH-204")` and the callback returns `SUP-51`.

What do the correlation IDs help prove? What evaluation check is still needed to conclude the workflow FAILED?

### Exercise 6 — Timeout After Commit

A ticket creation tool times out on `inv-01`, but the external API may have already created it successfully. The scheduler plans to retry `inv-02`, keeping the same logical operation.

Name two **idempotency/status** requirements and two correlation details to store so investigation prevents duplicate tickets.

### Exercise 7 — Tracing Sampling

The tracing backend has no callback span for `inv-05`, yet the event store records complete `TOOL_CALLBACK_STARTED/COMPLETED` events with key and duration.

Can you conclude the callback never ran? How should you inspect the observability setup?

### Exercise 8 — Prompt Change, Cost Increase

A new prompt version generates more tool calls and increases model rounds; latency of each individual callback is nearly unchanged, yet total tokens and request p95 increase.

Which ID fields, metrics, and traces would you use to confirm the root cause?

### Suggested Answers

1. **1 app request**, **1 model request**, **2 proposed calls**, **3 callback attempts**. Do not use `inv-A-2` instead of `call-A` in the provider-protocol tool result. `inv-A-1` and `inv-A-2` share `ToolCallKey=(req-01,M-01,call-A)`.
2. Use a scoped key `(applicationRequestId,modelRequestId,providerToolCallId)`. Keying only on `call_1` causes **collisions and misassigned** tool results between turns.
3. B's data may be treated as A's result. You need `ToolCallKey` and callback results linked to the exact key, rather than matching by completion order.
4. Dispatch = `116/120 ≈ 96.7%`; operations with retries = `14/116 ≈ 12.1%`; final technical completion = `113/116 ≈ 97.4%`; result coverage over proposed = `113/120 ≈ 94.2%`. The seven cases already have recorded terminal states: **4 dispatch rejects + 3 terminal callback errors**, so they are not unexplained missing states.
5. IDs prove `M-01` emitted the order lookup call, the `DELIVERED` result was fed into the next model request, and then the model still requested creating a ticket. A business rule ("create only if `DELIVERY_FAILED`") or human label confirms **tool workflow FAIL**.
6. Use a fixed idempotency key per logical operation and verify commit status before retrying; store each attempt's `callbackInvocationId`, `ToolCallKey`/logicalOperationId, and commit result if available.
7. **No.** The span may have been dropped by sampling/exporter/context propagation; cross-check reliable events, exporter config, sampling, and trace ID correlation.
8. Inspect `applicationRequestId`, `modelRequestId`, `ToolCallKey`, `callbackInvocationId`, prompt/model/tool versions, proposed call count and model rounds, per-turn token usage, end-to-end request p95, retries, and cost. If individual callback latency is steady while round count rises, the issue likely lies in **redundant tool-calling behavior from the model/prompt**.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tools, callbacks, and model–tool loop organization; check your exact project version.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): using `ChatClient`, tool specifications, and model results.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observability scope for Spring AI components depending on version/configuration.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html): using Observation, scopes, and low/high-cardinality key values.
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/): context propagation and span correlation.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): traces, spans, attributes, links, and distributed business relationships.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): standard for propagating trace identifiers across systems.

**Conclusion:** a tool call ID is only truly useful when you know **which model request it belongs to, which application request it serves, which callback invocation executed it, and which result was sent back to the model**. Use scoped keys, separate provider IDs from app invocation IDs, explicitly record retries/parallelism/cancellations, and keep metric tags low-cardinality. Only by correlating the entire chain can you distinguish tool invocation failures, downstream dependency failures, lost tool results, and **wrong business decisions by the agent**, thereby accurately measuring the quality, cost, and latency of a Spring AI application.
