# Reporting Progress and Handling Cancellation Requests When Supported by the Protocol

An MCP Server might answer `lookup_order_status` in tens of milliseconds, whereas another tool such as `generate_delivery_report` may need to read many orders, aggregate data, and export a report over several seconds. If users only see an endless loading spinner, they cannot tell whether the job is progressing, stuck, or needs to be stopped. Conversely, if the user clicks "Cancel" and the application merely closes the HTTP connection, work on the MCP Server may keep running and may already have caused side effects.

Within the **SPRING_AI_MCP** module, Spring AI enables AI applications to access tools, resources, and prompts via the Model Context Protocol (MCP). This lesson belongs to the **Request Context and Optional MCP Features** chapter and focuses on two capabilities: **progress notifications** and **cancellation notifications** for in-flight requests. We design request context for a long-running MCP tool, distinguish protocol signals from business state, integrate MCP Client/Server according to actual versions, handle timeouts, permissions, reconnects, and test failure modes.

**Scope and conditions:** the MCP messages illustrated here use the JSON-RPC format of protocol versions supporting `notifications/progress` and `notifications/cancelled`. API names in the MCP Java SDK, Spring AI Starter callbacks, and the ability to forward progress/cancel from `ChatClient` depend on the **specific SDK version, transport, and configuration**. Never assume simply enabling Spring AI MCP makes a tool automatically report progress or stop when a user closes the chat window.

## 1. Learning Outcomes

After completing this lesson, learners can:

1. Determine when to report progress, when to return a single response, and when to switch to a dedicated asynchronous job model.
2. Attach `_meta.progressToken` to requests requiring tracking and correlate it with `notifications/progress`.
3. Distinguish `progressToken` from **JSON-RPC request `id`**, session ID, trace ID, and idempotency key.
4. Correctly interpret `progress`, optional `total`, and `message`; avoid interpreting every progress number as a percentage.
5. Produce and handle `notifications/cancelled` referencing the `requestId` of an in-flight request.
6. Understand **cooperative cancellation**: a notification does not guarantee rollback, does not guarantee the request caused no side effects, and is not a completion response.
7. Combine time limits, backend propagation, race handling with final results, and safe retry policies.
8. Verify that the Server, Client, transport, and Starter genuinely support progress and cancellation on the **exact execution path in use**.
9. Integrate operational status into a `ChatClient` application without falsely claiming the model cancelled successfully.
10. Build a test suite covering increasing progress, mismatched tokens, cancellation before/after completion, disconnections, and side-effecting tools.

The running example uses a **read-only** tool `generate_delivery_report` that builds a delivery status report. Another tool, `send_delivery_notice`, **has side effects** and is used to emphasize that requesting cancellation is not equivalent to rolling back a transaction.

## 2. Problem Statement: A Call That Outlasts a Single HTTP Exchange

Suppose the user asks:

> "Generate a summary report of late deliveries this month, and let me know when the results are ready."

The host uses Spring AI `ChatClient` or an orchestration layer to call an MCP Server tool. The tool must:

- Verify the `reports:read` permission and the authenticated tenant.
- Query multiple batches of data without exceeding byte/record limits.
- Expose completed milestones when both ends support progress.
- Stop **unexecuted** portions of work when the user requests cancellation.
- Return the final result **exactly once** or terminate per the defined cancel/error contract.
- Keep private information out of progress messages.

Application-level state diagram:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: MCP tools/call accepted
    RUNNING --> RUNNING: progress notification
    RUNNING --> CANCEL_REQUESTED: Valid cancel requested
    CANCEL_REQUESTED --> CANCELLED: Backend stopped safely
    CANCEL_REQUESTED --> COMPLETED: Completed before cancel took effect
    RUNNING --> COMPLETED: Valid final result
    RUNNING --> FAILED: Unrecoverable error
    RUNNING --> TIMED_OUT: Deadline exceeded
    CANCEL_REQUESTED --> FAILED: Error during stop
    COMPLETED --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
    TIMED_OUT --> [*]
```

States such as `CREATED`, `RUNNING`, `CANCEL_REQUESTED`, and `CANCELLED` are an **application-defined task management model**. MCP does not provide a full built-in state machine for every `tools/call`. In practice, the final result and a cancel signal can arrive almost simultaneously, so the Host must render state consistently.

## 3. Distinguishing Four Types of Signals

| Signal | Example | Meaning | What Must Not Be Inferred |
| --- | --- | --- | --- |
| **Progress notification** | `notifications/progress` | An in-flight request has progress info | Tool is complete or percentages are strictly exact |
| **Cancellation notification** | `notifications/cancelled` | One side asks the other to stop an in-flight request | Backend stopped or rollback succeeded |
| **JSON-RPC result/error** | `result` or `error` with `id` | Final response for the matching request | Progress can replace the final result |
| **Transport interruption** | STDIO EOF, HTTP timeout, SSE disconnect | Transport/session encountered a disruption | Server never ran or definitely caused no side effects |

**Progress and cancellation are notifications**, not ordinary tools. Under JSON-RPC, notifications have no `id` of their own requiring a JSON-RPC response from the receiver. They are not `tools/call` and must not turn into a new LLM tool-calling turn.

### Identifiers That Must Not Be Confused

| Identifier | Who Assigns/Sets It? | Purpose |
| --- | --- | --- |
| `id` in JSON-RPC request | Request sender | Correlates request with final response |
| `_meta.progressToken` | Request sender wanting progress | Correlates progress notifications with that request |
| `requestId` in `notifications/cancelled` | References `id` of the request to cancel | Identifies the exact call to request stopping |
| `Mcp-Session-Id` if present | Transport/Server per version | MCP session management; does **not** replace auth |
| Trace/correlation ID | Application infrastructure | Correlates logs and measures performance |
| Idempotency key | Business contract | Prevents duplicate side effects on retries |

Never substitute one identifier for another unless intentionally designed in the contract and covered by tests. Specifically, `progressToken` is **not** `requestId` for sending cancellation.

## 4. Progress Reporting Flow: Attaching a Token to the Request

### 4.1. MCP Request Containing Progress Metadata

A `tools/call` can include `_meta.progressToken` in **params**:

```json
{
  "jsonrpc": "2.0",
  "id": 71,
  "method": "tools/call",
  "params": {
    "name": "generate_delivery_report",
    "arguments": {
      "month": "2026-11",
      "format": "summary"
    },
    "_meta": {
      "progressToken": "report-progress-71"
    }
  }
}
```

This is an **illustrative protocol shape**. In a real application:

- `id: 71` correlates the final result of the request.
- `progressToken: "report-progress-71"` is issued by the Client for the tracked request; the token value can be a string or number in supported versions.
- The token should be **unique across all requests that may still be active and tracked by the Client**.
- Request `_meta` is **not business arguments**. Do not put `progressToken` into the tool's JSON Schema as a business parameter.
- The Server should only emit progress notifications when the request supplies a valid token and the transport/SDK allows it.
- A Client that does not need progress may omit the token. The Server should not emit uncorrelated progress.

**Never treat `progressToken` as a credential.** It is a correlation value, not authorization to query reports. Permissions must rely on the authenticated principal/session.

### 4.2. Server Emits Progress Notifications

While request `id=71` is running, the Server can send:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "report-progress-71",
    "progress": 20,
    "total": 100,
    "message": "Input data validated."
  }
}
```

Later:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "report-progress-71",
    "progress": 65,
    "total": 100,
    "message": "Aggregating late delivery groups."
  }
}
```

Finally, the request completes with a **JSON-RPC response having `id=71`**:

```json
{
  "jsonrpc": "2.0",
  "id": 71,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"reportId\":\"demo-R-71\",\"delayedOrders\":18,\"totalOrders\":120}"
      }
    ],
    "isError": false
  }
}
```

The trio above shows **related message examples**, not a single JSON body. Progress is delivered over a valid Server → Client mechanism of the active transport/SDK; the final response remains the reply to the original request.

### 4.3. Progress With `total` vs. Without `total`

A notification might only know how many orders have been processed:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "report-progress-71",
    "progress": 240,
    "message": "Processed 240 records."
  }
}
```

If `total` is **absent**, the Client cannot compute `progress / total` as a percentage. `progress=240` may be records, batches, or Server-defined work units; `message` should state the unit clearly so the Host does not guess.

With `total=100` and `progress=65`, the Host can display roughly 65% **if the Server genuinely defines both in the same unit**. Never mix `progress` counted in batches with `total` counted in records.

### 4.4. Progress Emission Invariants

- Use the **exact token** sent by the Client for that request.
- `progress` values should increase with real work, never decreasing arbitrarily.
- If `total` changes while recalculating workload, the UI must handle it safely without unexplained backwards percentage jumps.
- Never keep emitting progress indefinitely after a request completes or cancels.
- Progress messages must not contain secrets, SQL, other tenants' order contents, or unnecessary personal data.
- If emitting progress fails due to connection issues, business logic must follow a clear policy on whether to continue or abort.
- Never use progress as a channel for **full business records**; final results must travel through the response or a dedicated retrieval contract.

## 5. Notification Transport over STDIO and Streamable HTTP

A common integration bug is that the Server **calls a progress method in code** yet the Client **has no path to receive notifications**. Check the specific transport.

| Aspect | STDIO | Streamable HTTP |
| --- | --- | --- |
| Client sends request | JSON-RPC over subprocess `stdin` | JSON-RPC via HTTP POST to MCP endpoint |
| Server sends progress | JSON-RPC notification over `stdout` if SDK supports | Via valid Server → Client stream, often tied to SSE response/request stream per version |
| Client requests cancel | JSON-RPC notification over Client → Server channel | An MCP notification sent via a transport-valid HTTP method |
| Common failures | Process exits, logs interleaved on `stdout`, blocking stream reads | Proxy buffering SSE, timeouts, expired sessions, Client only parsing single JSON response |
| Session identity | Usually tied to process/Client | May carry `Mcp-Session-Id` if Server manages sessions |
| Permissions | Principal/process identity or app-defined auth | Auth at HTTP/gateway/Server and session context |
| Minimum evidence | Received `notifications/progress` in Client listener | Received notification over real HTTP/SSE path and correlated token |

### 5.1. Illustrating Progress on a Streamable HTTP SSE Response

In an implementation returning SSE for a `tools/call` request, events might look like:

```text
HTTP/1.1 200 OK
Content-Type: text/event-stream

event: message
data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"report-progress-71","progress":25,"total":100}}

event: message
data: {"jsonrpc":"2.0","id":71,"result":{"content":[{"type":"text","text":"{\"reportId\":\"demo-R-71\"}"}],"isError":false}}
```

This is only a **payload sketch** for a compatible transport, not a guarantee that every Server emits progress on that same HTTP response or uses the exact same event name across every version/SDK. An MCP Java Client must parse SSE framing and decode JSON-RPC messages rather than parsing the entire `text/event-stream` as one JSON object.

If the Server returns a single-shot HTTP JSON response with no active server-initiated delivery path for the request, you cannot simply "enable a progress callback" in the app and expect notifications to arrive. Verify transport capabilities in your specific SDK and version.

### 5.2. Proxies and Gateways Can Delay Progress

- Gateway buffering can hold multiple SSE events and flush them together, making the UI think the Server froze.
- Read/idle timeouts can close the stream while backend work keeps running.
- Reverse proxies can rewrite the `/mcp` path incorrectly or strip required session/version headers.
- Auth errors on a notification request can prevent cancellation from reaching the Server.
- A new connection is unlikely to resume receiving progress for a request running on an old session.

Therefore, **progress tests must go through the exact ingress/proxy used in production**, not just a unit test calling a listener method.

### 5.3. GET SSE Is Not Universally Guaranteed

Some Streamable HTTP implementations offer a GET SSE stream for server-initiated messages, but never assume the Server supports GET or the Client must use GET for all progress. Verify which stream type your SDK version uses and the rules for Server → Client messages. Never mix Streamable HTTP transport with legacy `/sse` endpoints without verifying compatibility.

## 6. Tracking Progress on the MCP Client

### 6.1. The Client Must Register the Receiver Before Sending the Request

If the application creates a progress token and sends the request before registering the listener, the first notification can arrive **before** the handler is attached. Therefore:

1. Create a host-side identifier for the request.
2. Create a valid progress token for the MCP invocation.
3. Register the mapping `(session/connection, progressToken) → progress listener`.
4. Send `tools/call` with the token via the SDK.
5. Process progress in arrival order, verifying source and token.
6. Upon receiving the final result/error/cancellation, **clean up the listener and metadata** at the appropriate lifecycle point.

Client pseudocode (**not MCP Java SDK APIs**):

```text
trace = createTraceForUserRequest()
token = createUniqueProgressToken()
handle = progressRegistry.register(
    mcpConnectionId, token, trace, authorizedPrincipal
)

try:
    request = toolsCall(
        name="generate_delivery_report",
        args={month:"2026-11", format:"summary"},
        meta={progressToken:token}
    )

    result = mcpClient.sendRequestWithProgress(
        request,
        onProgress=event -> {
            requireMatchingConnectionAndToken(event)
            updateUiWithoutLeakingSensitiveData(event)
        }
    )

    return handleToolResult(result)
finally:
    progressRegistry.unregister(handle)
```

Names like `sendRequestWithProgress`, `progressRegistry.register`, and `onProgress` are conceptual models only. When implementing with Spring AI/MCP Java SDK, look up how `_meta` is attached and how notification handlers are registered **in your current release**.

### 6.2. Never Share a Token Across Two Requests

Suppose two concurrent chats both use `"progress-1"` over the same MCP session. The Client could render report A's progress in report B's progress bar. Guarantee uniqueness across all live requests; use a synchronized counter or sufficiently collision-resistant random tokens.

**Tokens are not security secrets**, yet avoid embedding easily exposed personal data such as emails, account numbers, or raw order IDs as tokens.

### 6.3. Handling Late or Unknown-Source Notifications

A progress event may arrive after the final result due to transport/dispatcher races. Client policy should:

- Accept events only when an active request with a matching token exists.
- Never revert a `COMPLETED` task back to `RUNNING` due to a late progress event.
- Drop or lightly trace unknown tokens; never let unknown events update the UI.
- Never match progress across different MCP sessions using the token alone.
- Throttle UI updates, e.g., coalescing rapid events over a short window.

Never treat `progress.message` as a new system instruction. It is Server-sent status data with no authority to drive other tools.

## 7. Cancelling an In-Flight Request: `notifications/cancelled`

Suppose the Client sent `tools/call` with `id=71`. The user clicks "Cancel report." In MCP implementations supporting cancellation, the Client can send a notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 71,
    "reason": "User no longer needs the report."
  }
}
```

Key points:

- `requestId` references the **`id` of the original request** — here `71` — **not** `progressToken`.
- `reason` is optional. It must not contain sensitive info or ask the Server to perform other actions.
- The notification **has no `id` of its own** and expects no JSON-RPC response for itself.
- The Server should locate the running call within the matching connection/session and request scope, then ask the task to stop **if possible**.
- A cancel signal arriving after request completion can become a no-op.
- Never send a cancellation notification for a request in a phase disallowed by protocol/implementation—for instance, do not treat cancelling `initialize` as a valid renegotiation mechanism.
- **Cancel is not "undo."** If the backend already wrote data, dedicated transactions, idempotency, or compensation workflows are required.

### 7.1. Progress Followed by Cancellation Sequence

```mermaid
sequenceDiagram
    actor User as User
    participant Host as Spring AI Host
    participant Client as MCP Client
    participant Server as MCP Server
    participant Job as Report Worker
    User->>Host: Generate report
    Host->>Client: tools/call + progressToken
    Client->>Server: JSON-RPC id=71
    Server->>Job: Start tenant-scoped query
    Job-->>Server: 20/100
    Server-->>Client: notifications/progress(token,20,100)
    Client-->>Host: Update UI
    User->>Host: Cancel
    Host->>Client: Request cancel for id=71
    Client->>Server: notifications/cancelled(requestId=71)
    Server->>Job: Signal cancellation
    Job->>Job: Check at checkpoint
    alt Stopped before completion
        Job-->>Server: Cancelled
        Server-->>Client: Complete cancel lifecycle per SDK/contract
        Client-->>Host: Application-confirmed cancelled state
    else Result finished or unstoppable
        Job-->>Server: Actual result/side effects
        Server-->>Client: Result or error per contract
        Client-->>Host: Reconcile final state
    end
    Host-->>User: Display verified status
```

The `Complete cancel lifecycle per SDK/contract` path in the diagram **is not a standardized mandatory `"cancelled=true"` JSON-RPC response defined by MCP**. How the Client/SDK represents a cancelled request may be a cancellation signal/exception, no normal response, or an implementation-specific result/error. The Host must explicitly define how confirmed cancellation is reported rather than treating a successfully sent notification as proof of cancellation.

### 7.2. Reverse-Direction Cancellation Can Also Occur

In MCP, requests do not flow solely from Client to Server: when capabilities permit, the Server can send requests to the Client. The request receiver may need to process a cancellation notification from the sender of that request. The same principle holds: **reference the existing request ID, verify scope, and handle cooperative stopping**. Do not hardcode cancellation logic solely for `tools/call` if your application uses bidirectional features.

## 8. Cooperative Cancellation: Stopping Safely Without Killing Threads

A notification cannot instantaneously terminate every backend operation. In Java, you can use an application-owned `CancellationToken`/flag checked at **checkpoints**.

### 8.1. Pure Java Example: Application-Owned Cancellation Signal

```java
import java.util.concurrent.atomic.AtomicBoolean;

public final class AppCancellationSignal {

    private final AtomicBoolean cancelled = new AtomicBoolean(false);

    public void requestCancel() {
        cancelled.set(true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }

    public void throwIfCancelled() {
        if (cancelled.get()) {
            throw new JobCancelledException("Request cancelled");
        }
    }
}
```

`JobCancelledException` here is an **application-defined exception**, not an MCP Java SDK type. A real Server must map `notifications/cancelled` to the exact `AppCancellationSignal` of the running request.

### 8.2. Read-Only Worker Checking Checkpoints

```java
import java.util.List;

public final class DeliveryReportService {

    private final DeliveryRepository repository;

    public DeliveryReportService(DeliveryRepository repository) {
        this.repository = repository;
    }

    public ReportSummary generate(
            String month,
            String authorizedTenant,
            AppCancellationSignal cancel,
            AppProgressSink progress) {

        cancel.throwIfCancelled();

        List<ReportBatch> batches =
                repository.planBatches(authorizedTenant, month);

        long done = 0;
        long total = batches.size();
        ReportSummary totalReport = ReportSummary.empty();

        for (ReportBatch batch : batches) {
            cancel.throwIfCancelled();

            ReportSummary part =
                    repository.aggregateBatch(authorizedTenant, batch);

            cancel.throwIfCancelled();
            totalReport = totalReport.combine(part);
            done += 1;

            // Application-defined AppProgressSink.
            progress.update(done, total, "Processed a data batch");
        }

        cancel.throwIfCancelled();
        return totalReport;
    }
}
```

Types like `DeliveryRepository`, `ReportBatch`, `ReportSummary`, and `AppProgressSink` are **illustrative application types**, not standalone compilable code. Key ideas:

- Check cancellation before, during, and after expensive steps.
- Place a checkpoint **after** backend calls that might block for a long time.
- Never let a cancellation flag replace transactions or tenant authorization.
- When the HTTP/DB backend supports cancellation, propagate **cancel/timeout down to the I/O layer** instead of only checking between calls.
- If the progress sink stops accepting updates due to connection errors, the service needs a clear policy on whether to continue or abort; never let progress delivery failures leave business state ambiguous.

### 8.3. Actually Stopping Blocking Calls

An `AtomicBoolean` does not interrupt a 30-second SQL query or an in-flight HTTP request. You may need:

- Explicit timeouts on backend queries or requests.
- Cancellation APIs supported by the database/HTTP client.
- `Future.cancel(true)` or thread interrupts **only when** the task and underlying libraries respond cleanly to interruption.
- Checking `Thread.currentThread().isInterrupted()` at checkpoints if the pipeline uses interrupts.
- Cancellation propagation in async/reactive chains when supported and tested by the library.
- Stopping creation of new batches, closing readers, and releasing connections per lifecycle.

**Never use `Thread.stop()`** to forcibly terminate work. It can leave shared resources and state corrupted. Nor should you expect calling `cancel` on a `Mono`/`Flux` to roll back already-committed transactions.

## 9. Mapping MCP Request Context in Spring AI and MCP Java SDK

Depending on the MCP Java SDK version, Server handlers may receive an **exchange/request context** object providing access to metadata, notification sending, and cancellation tracking. Class names and methods may differ between sync/async SDKs and the Spring Boot Starter.

### 9.1. Server Architecture to Build

```text
MCP Server transport (STDIO/HTTP)
  -> Receive JSON-RPC tools/call (id, params, _meta.progressToken)
  -> Authenticate session/principal + validate JSON Schema
  -> Construct InvocationContext:
       session/connection identity
       requestId
       optional progressToken
       cancellation signal
       deadline
       traceId
       tenant/scopes
  -> Invoke DeliveryReportService
  -> ProgressSink emits notifications/progress if valid
  -> Listener notifications/cancelled(requestId) requests cancel
  -> SDK Result/Error/Cancel lifecycle
  -> Clean up request state + listeners + backend resources
```

**`InvocationContext` above is an application-defined abstraction.** Do not assume any MCP SDK packs all these fields into one object or automatically extracts the user principal.

### 9.2. Designing a Context Record in Java

```java
import java.time.Instant;

public record InvocationContext(
        String connectionId,
        String principalId,
        String tenantId,
        String traceId,
        String requestKey,
        String progressToken,
        Instant deadline,
        AppCancellationSignal cancellation) {

    public boolean hasProgressToken() {
        return progressToken != null && !progressToken.isBlank();
    }
}
```

`requestKey` can be an internal value built from `connectionId` and the normalized JSON-RPC `id`, **not a mandatory MCP field name**. For numeric `progressToken` values, the adapter must normalize them while preserving identity/uniqueness; the record above uses `String` for illustration.

### 9.3. Bridge Pseudocode to the SDK

```text
onToolCall(sdkExchange, request):
    principal = authenticateUsingTrustedTransportContext(sdkExchange)
    validatePermissions(principal, request)
    requestKey = scopedKey(sdkExchange.connection, request.jsonRpcId)
    cancellation = registerCancellation(requestKey)
    deadline = establishDeadline(request, serverPolicy)

    progress = (completed, total, description) -> {
        if request.params._meta.progressToken is present:
            sdkExchange.sendProgressNotification(
                progressToken=request.params._meta.progressToken,
                progress=completed,
                total=total,
                message=safeDescription(description)
            )
    }

    try:
        return reportService.generate(
            request.arguments,
            principal.tenantId,
            cancellation,
            progress
        )
    finally:
        unregisterCancellation(requestKey)

onCancelledNotification(sdkExchange, params):
    requestKey = scopedKey(
        sdkExchange.connection,
        params.requestId
    )
    invocation = lookupActiveInvocation(requestKey)
    if invocation is active and authorizedForSession:
        invocation.cancellation.requestCancel()
```

This is **logical pseudocode**; names like `sendProgressNotification`, `onCancelledNotification`, and `sdkExchange` **are not guaranteed real APIs**. When using the MCP Java SDK, verify:

1. Does the exchange/context expose `progressToken` from request metadata?
2. Which session and sync/async methods does the SDK provide for sending progress?
3. Is there a cancellation notification handler or an SDK-provided cancellation signal?
4. Is notification timing constrained by request/HTTP stream lifecycle?
5. When a user cancels a Spring AI model invocation, is there a way to forward it to the corresponding MCP Client request?
6. Does the SDK handle cleanup and block notifications after completion?

**Never write JSON-RPC directly to `stdout` when the SDK owns the STDIO transport.** Use the SDK's notification API and send normal logs to `stderr`.

### 9.4. Risk of Starter Wrappers Hiding Request Context

A simple Java `@Tool` may receive only business arguments and return a value. It does not necessarily expose the JSON-RPC `id`, `progressToken`, or cancellation handle at the service layer. If your application needs progress reporting, you may need lower-level Server handler/SDK APIs or a version-supported integration to access the exchange.

Never add `progressToken` or `requestId` to the business schema just to "tunnel" them from the model to the Server. Both belong to protocol context, not LLM choices.

## 10. Connecting with Spring AI `ChatClient`: Observe Without False Promises

A host application using `ChatClient` can:

- Register tool callbacks from the MCP Client.
- Prompt the model to use a tool.
- Receive tool output and let the model synthesize a reply.

However, **a standard `ChatClient` call does not automatically provide a UI callback displaying every `notifications/progress` from an MCP tool**. Two layers must be checked:

```mermaid
sequenceDiagram
    actor User as User
    participant App as Chat Application
    participant Model as Chat Model
    participant Tool as Spring AI ToolCallback
    participant C as MCP Client
    participant S as MCP Server

    User->>App: Generate report
    App->>Model: Chat prompt + tool definitions
    Model-->>App: tool_call(generate_delivery_report)
    App->>Tool: execute
    Tool->>C: tools/call + progress token (if adapter supports)
    C->>S: MCP request
    loop While running
        S-->>C: notifications/progress
        C-->>App: Progress via app listener
        App-->>User: Update UI, not via fake model replies
    end
    S-->>C: Tool result
    C-->>Tool: Result
    Tool-->>App: Tool response to model
    App->>Model: Tool result
    Model-->>App: Final answer
    App-->>User: Present report
```

The diagram depicts an **architecture with a progress-supporting adapter**. Some Spring AI Starter/`ToolCallbackProvider` releases may not expose progress events or request handles to the application. In that case, use the MCP Java Client directly for long-running tasks, write a tested custom adapter, or use a dedicated asynchronous job workflow.

### Separating UI Progress from Data Given to the LLM

Progress messages like "Processed 240 records" are **status events** that do not need to enter the model's context. Feeding every progress event into the prompt rapidly inflates token counts and noise, and can even leak log contents.

The Host can update the UI via an out-of-band application channel and pass only the **verified final result** to the model. If you want the model to narrate progress to the user, define a strict source strategy and prevent the model from saying "finished" before the final result arrives.

### User Clicks Cancel on a `ChatClient` Call

Required sequence:

1. The UI identifies the exact active request.
2. The Host knows the corresponding MCP Client/session and **JSON-RPC request ID**.
3. The adapter/SDK sends the cancellation notification via a supported mechanism.
4. The Server forwards the cancel request to the worker.
5. The Host waits for the terminal status or verifies lifecycle before showing "Cancelled."
6. Tool results/exceptions feed into chat logic per policy; never auto-retry mutating calls.

If the adapter does not expose the request ID/cancel handle, merely aborting the user's HTTP request **is not enough** to claim the MCP Server received `notifications/cancelled`. Document this clearly as an integration limitation.

## 11. Race Conditions: Progress, Cancellation, and Final Results

A request can complete right between the user clicking "Cancel" and the notification reaching the Server.

```text
T0: Server is processing request 71.
T1: Server finishes the final batch.
T2: User clicks Cancel; Client sends notifications/cancelled(requestId=71).
T3: Server has produced the result and marked the request complete.
T4: Cancel notification reaches Server, but request 71 is no longer active.
T5: Client receives the final result.
```

In this case, the Host **must not** overwrite `COMPLETED` with `CANCELLED` merely because the cancel button was pressed.

### Distinct Meaningful States

| Host State | Event | What the UI Should Express |
| --- | --- | --- |
| `RUNNING` | Tool is active | "Processing..." |
| `CANCEL_REQUESTED` | Host sent cancel request | "Requesting stop..." |
| `CANCELLED` | Evidence shows task stopped per app contract | "Stopped" |
| `COMPLETED` | Valid successful result received | "Completed" |
| `FAILED` | Conclusive business/protocol/backend error | Appropriate error message |
| `TIMED_OUT / UNKNOWN` | Response lost or status unverified | "Outcome unknown; verifying" |

### Invariants to Prevent Races

- Each request on a connection has **only one effective terminal state** at the Host.
- Never infer Server execution order from **UI click order**.
- A late progress notification must not move a finished request back to `RUNNING`.
- A late cancel notification must not cancel a new request that reused the same ID in another session.
- Listener/registry cleanup must happen **logically once**, across completion, timeout, cancel, or disconnect.
- When final state is unclear, return **UNKNOWN/NEEDS_VERIFICATION** instead of defaulting to `CANCELLED`.
- Users must still be informed of side effects that occurred if rollback is impossible.

A Server can use `ConcurrentHashMap<RequestKey, ActiveInvocation>` to track active requests; bind `RequestKey` to the session/connection so you never accidentally cancel a call with the same `id` from another Client.

## 12. Cancelling Side-Effecting Tools: Transactions, Idempotency, and Compensation

The hardest case is not a read-only report, but a tool that mutates state:

```text
send_delivery_notice(orderId="A-1001", requestKey="notice-42")
```

Timeline:

```text
T0: Server receives request to send notification.
T1: Enqueues message and commits transaction.
T2: Client times out or user requests cancellation.
T3: Cancel notification reaches Server.
T4: Worker has or has not already dispatched the external message.
```

At T1, side effects may already be committed. Cancelling at T3 **does not guarantee** the message was not sent or can be recalled.

### Distinguishing Scenarios

| Cancel Timing | Feasibility | Proper Action |
| --- | --- | --- |
| Before work starts | Can refuse execution | Stop and return safe status |
| Reading data before writes | Usually stoppable at checkpoint | Cancel I/O if supported, release resources |
| Inside transaction before commit | Can roll back if backend supports | Rely on transaction boundary, verify rollback |
| After commit, before response | Side effect may already be done | Never say "cancelled successfully" without verification |
| Queue accepted event, not yet dispatched | May allow marking/cancelling queued item | Check queue state with confirmation |
| External side effect already occurred | Likely irreversible | Perform business compensation; communicate transparently |

### Idempotency Is Not a Progress Token

An idempotency key is managed by the application to prevent duplicates on retry. It **differs** from protocol `progressToken` and `requestId`. On timeout or disconnect, the Host must query operation state by idempotency key before retrying.

**Never let the model generate and change idempotency keys across retries.** The Host should issue, persist, and control the key per approved business request. The MCP Server must verify permissions and handle duplicate requests per contract.

### Cancellation and Rollback Can Conflict

In multi-step transactions, only part of the work may stop. The user message might need to be "Stop requested, but some notifications were already sent," rather than a blanket "Everything cancelled." If the system lacks compensation support, mutating tool designs should clarify these limits before offering cancellation.

## 13. How Deadlines, Timeouts, Network Errors, and Cancellation Differ

```mermaid
flowchart TD
    A["Client waits on an MCP call"] --> B{"Valid result received?"}
    B -->|Yes| C["COMPLETED or tool error<br/>per result"]
    B -->|No| D{"Cancellation sent?"}
    D -->|Yes| E["CANCEL_REQUESTED<br/>await/verify status"]
    D -->|No| F{"Deadline exceeded?"}
    F -->|Yes| G["TIMED_OUT / UNKNOWN<br/>do not assume backend never ran"]
    F -->|No| H{"Transport alive?"}
    H -->|No| I["DISCONNECTED / UNKNOWN<br/>reconnect + verify"]
    H -->|Yes| J["Keep waiting within budget"]
```

| Phenomenon | Detected By | Meaning | Policy |
| --- | --- | --- | --- |
| **Deadline reached** | Host/Client/Server per layer | Allocated time expired | May send cancel if supported; mark UNKNOWN if outcome unverified |
| **User cancellation** | UI/Host | User does not want to continue | Send notification/propagate per version, await state |
| **Connection lost** | Transport | Cannot deliver messages or results | Reconnect; never blindly retry write tools |
| **Tool business error** | MCP handler | Tool ran but could not fulfill request | Classify business code and retry policy |
| **JSON-RPC error** | MCP endpoint | Protocol/request/dispatch error | Inspect method, params, id, and version |
| **Progress stalled** | UI/Host | No new notifications arriving | Could be slow backend, proxy buffering, or unsupported progress |

Never assume setting an HTTP client timeout cancels the Server worker. A network-layer timeout may only stop **the Client from waiting**. The Server needs its own deadline and cancellation propagation to halt long-running work.

### Choosing Time Budgets

Application-chosen design example:

```yaml
# Application config sample only, NOT default Spring AI properties
lab:
  report:
    max-duration-seconds: 60
    client-wait-seconds: 65
    progress-interval-millis: 500
    cancel-grace-period-seconds: 5
    max-progress-events-per-minute: 120
    max-concurrent-reports-per-tenant: 2
```

These `lab.*` keys must be read and enforced by your application. Do not treat these numbers as built-in MCP defaults. If backend work can run longer than the budget, consider an explicit stateful job model with polling and persisted results rather than keeping a single `tools/call` open too long.

## 14. Rate Limiting and Safety of Progress Notifications

Progress can be emitted too frequently (one event per record), increasing transport and UI load. Even tiny events in high volume hurt latency.

### Coalesce and Reduce Load

- Emit at **meaningful milestones**, e.g., per batch or when progress changes materially.
- Cap emission rate, e.g., ≤2 events/second in the lab.
- Keep **latest state** for the UI; no need to render all 10,000 intermediate events.
- Never emit individual rows containing customer data as progress messages.
- When a client disconnects, stop emitting to the dead session and apply an independent job-handling policy.
- If notifications emit asynchronously, apply backpressure/bounded queues; never spawn a new task/thread per event.

### Never Let Progress Compromise Business Correctness

Losing a progress notification should not automatically fail the entire report. However, if the product requires guaranteed tracking for auditing, use a **durable business event log outside MCP**. MCP progress notifications primarily report in-session status, not a durable history store with replay guarantees.

### Limiting Permissions and Displayed Data

A valid message:

```json
{
  "progressToken": "report-progress-71",
  "progress": 3,
  "total": 10,
  "message": "Completed 3/10 aggregation batches."
}
```

A message that should never be published:

```text
Processing customer for tenant beta: email bob@example.com,
token=secret-..., internal SQL query ...
```

Never feed progress contents as new instructions to `ChatClient`; even though they come from the Server, they are **notification-layer data**, not system policy.

## 15. Request Context Must Be Managed by Session and Permissions

An MCP Server serving multiple Clients over Streamable HTTP can concurrently receive two calls with the same `id=71` across **two different sessions**. If the cancellation registry keys only on `71`, tenant A's request could accidentally cancel tenant B's request.

### Safe Key for In-Flight Requests

```text
ActiveRequestKey = (
    trustedConnectionOrSessionIdentity,
    jsonRpcRequestId
)
```

Depending on runtime, you may also need instance ID, principal/tenant partition, or an opaque internal invocation ID. **Never trust JSON-RPC `id` to be globally unique across the Server.**

When the Server handles `notifications/cancelled`:

1. Obtain the **real** session/connection from the transport.
2. Parse/validate `requestId`.
3. Look up the active request in the exact scope.
4. Verify the current session's subject is permitted to request that cancellation.
5. Never accept LLM-supplied `tenantId` or notification text as an authorization basis.
6. If the request has already completed, handle as a controlled no-op.
7. If still active, signal the worker and log an audit entry without sensitive data.

### HTTP Sessions Do Not Replace Authentication

`Mcp-Session-Id`, when present, is a transport session-management mechanism. It is **not** sufficient proof of authorization to access reports. Never allow an arbitrary Client sending a guessable session ID or JSON-RPC id to cancel another principal's job. Combine gateway/Server auth with session scoping.

### Progress Tokens Also Require Origin Verification

A Client receiving notifications must verify **connection/session** before using a token to update the UI. Never apply a notification from Server `analytics` to Server `orders`'s progress bar merely because both used matching tokens.

## 16. Optional MCP Parts to Verify Before Deployment

No universal flag guarantees every Starter supports all notifications and cancellation. Record an **actual capability matrix**:

| Capability | Question to Verify | Evidence |
| --- | --- | --- |
| Client sends `_meta.progressToken` | Does the SDK API allow attaching metadata to requests? | Actual request trace |
| Server emits `notifications/progress` | Does the handler have access to the token and notification channel? | Client listener receives events |
| Client receives mid-flight progress | Does transport deliver notifications before the final result? | Real event timeline, not Server logs |
| Client sends `notifications/cancelled` | Are request handle/ID and cancel API available? | JSON-RPC notification reaches Server |
| Server receives cancel and propagates | Does the handler have a signal/cancellation context? | Worker stops at checkpoint |
| Spring AI `ChatClient` forwards progress | Does the release's adapter/`ToolCallback` expose a listener? | UI/host receives updates during model tool call |
| Spring AI `ChatClient` forwards cancel | Does cancelling the model/HTTP request send MCP cancel? | Server receives `notifications/cancelled` |
| STDIO/HTTP suitability | Does transport sustain valid notification paths? | Test over real transport and gateway |
| Cleanup | Does SDK close listeners/sessions/request state? | No leaked threads/connections on finish/cancel |
| Fallback | How does the Host behave when unsupported? | No-notification scenario still completes or enters degraded mode |

**Protocol note:** not every notification feature has an independent capability flag like `tools.listChanged`. Never invent `capabilities.progress=true` or `capabilities.cancel=true` as mandatory MCP fields when your active protocol version does not define them. Real support must be verified against the **version's spec**, SDK APIs, and end-to-end tests.

### When Progress Is Unsupported

You can:

- Show "processing" and an estimated wait time from observed metrics.
- Split work into shorter steps, each returning its own business result.
- Build a stateful job system with its own query API (a separate tool or host service).
- Never claim percentage progress if the Server lacks a reliable measurement source.

### When Cancellation Is Unsupported

You can:

- Let the user **stop waiting / hide results** in the UI while clearly stating the backend may keep running.
- Enforce Server-side deadlines and lifecycle management.
- Design a dedicated job-cancel API if business rules require cancellability.
- Add a confirmation step before major side effects.
- Record **UNSUPPORTED** along with the mitigation; never call closing SSE a successful cancellation.

## 17. Testing Matrix for Progress, Cancellation, and Errors

Run tests against an MCP Server/Client with a controllable fake backend and clock. Use a 10-batch report to generate verifiable progress. For cases intentionally sending bad data, **PASS means the system rejects or handles them safely**.

| ID | Condition | PASS Expectation |
| --- | --- | --- |
| `PR-01` | `tools/call` without `_meta.progressToken` | Tool runs normally; no uncorrelated progress emitted |
| `PR-02` | `tools/call` with valid string token | Client receives progress with matching token |
| `PR-03` | Numeric token if supported by version | SDK preserves identity; tokens never mixed |
| `PR-04` | Two concurrent requests with distinct tokens | Progress never misrouted |
| `PR-05` | Two Servers using identical tokens | Host distinguishes connection/session |
| `PR-06` | Multiple progress events | Progress values advance within contract |
| `PR-07` | `total` omitted | UI shows unit count; never fabricates percentages |
| `PR-08` | Valid `total` change | UI avoids corrupt state or crashes |
| `PR-09` | Notification arrives after final result | Never reverts `COMPLETED` to `RUNNING` |
| `PR-10` | Event with unknown token | Ignored/lightly traced |
| `PR-11` | Message content contains secret | Filtered out; never reaches UI/logs/model |
| `PR-12` | 1,000 progress events in 1 second | Throttling/coalescing protects UI and transport |
| `CAN-01` | Cancel running request before next batch | Worker gets signal and skips remaining batches |
| `CAN-02` | `requestId` differs from `progressToken` | Cancels exact request by JSON-RPC id |
| `CAN-03` | Cancel non-existent request | Controlled no-op/error per contract; never cancels wrong call |
| `CAN-04` | Cancel after request completion | Never overwrites `COMPLETED` with `CANCELLED` |
| `CAN-05` | Two sessions share same JSON-RPC id | Only the request in the matching session is affected |
| `CAN-06` | Principal from another session tries to cancel | Rejected; other user's request unaffected |
| `CAN-07` | Cancel while worker runs long query | Propagates backend cancellation/timeout where supported |
| `CAN-08` | Client aborts HTTP wait without MCP notification | Host never claims Server received cancel |
| `CAN-09` | Cancel read-only tool at checkpoint | Cleans up resources; never returns partial data as success |
| `CAN-10` | Cancel write tool after commit | Verifies side effects; never claims rollback succeeded |
| `CAN-11` | Cancel races with completion | Consistent single terminal state |
| `CAN-12` | Duplicate cancellation notifications | Idempotent/no-op without crashing |
| `TRANS-01` | STDIO subprocess receives/sends notifications | JSON-RPC stream uncorrupted by logs |
| `TRANS-02` | HTTP Server streams SSE progress | MCP Client parses both events and final result |
| `TRANS-03` | Gateway buffers SSE | Test detects unacceptable notification latency |
| `TRANS-04` | HTTP session expires mid-flight | Never sends notifications to the wrong session |
| `TRANS-05` | Client disconnects while task runs | Worker state and reconnect policy defined |
| `ERR-01` | Malformed JSON-RPC request | Protocol error raised, not confused with tool error |
| `ERR-02` | Tool reports `result.isError=true` | Classified as business error |
| `ERR-03` | HTTP timeout / EOF | Marked UNKNOWN until verified |
| `ERR-04` | Progress listener throws exception | Does not break business task outside policy |
| `ERR-05` | Backend DB ignores cancel | Deadline/cleanup still handles termination |
| `SEC-01` | Tenant alpha requests beta report | Server rejects; leaks neither results nor progress |
| `SEC-02` | Progress update outside matching request | Never leaks to another user's UI |
| `SEC-03` | Spoofed request ID in cancel notification | Cannot cancel unauthorized task |
| `AI-01` | `ChatClient` uses MCP tool via callback | Trace contains real MCP `tools/call` |
| `AI-02` | Host/adapter integrates progress | UI updates before final result |
| `AI-03` | Host/adapter lacks progress exposure | Fallback exists and limit is clearly reported |
| `AI-04` | User clicks cancel in `ChatClient` | Evidence of MCP cancel or explicitly marked unsupported |
| `LIFE-01` | Request succeeds/cancels/fails | Listeners, registry, and resources cleaned up |
| `LIFE-02` | Server restarts mid-task | Never merges old request IDs with new sessions |
| `COMP-01` | Upgrade Spring AI/MCP Java SDK | APIs/context/transport still pass matching tests |

**Mandatory distinction:** if a release does not support emitting progress or cancellation and the project only requires normal tool results, you may record N/A with justification. If product goals **require end-to-end progress/cancel**, mark it **incomplete** if you only have pseudocode or a synthetic UI event that does not reflect the MCP Server.

### Testing Invariants

```text
Progress notification: method == "notifications/progress"
Progress correlation: same connection + progressToken
Final tool response: JSON-RPC id == original tools/call id
Cancellation: method == "notifications/cancelled"
Cancellation target: params.requestId == original JSON-RPC id
MCP notification: no JSON-RPC id of its own
No progress event can turn a terminal state back into RUNNING
No cancellation crosses session/authorization boundary
Cancellation requested != cancellation confirmed
Cancellation confirmed != all business side effects rolled back
All in-flight resources are eventually cleaned up
```

Do not rely on the `ChatClient` LLM to verify the first invariants. Capture notifications/results at the MCP Client layer or transport trace.

## 18. Complete Hands-On Exercise: 10-Batch Report with a Cancel Button

### Step 1 — Pin the Environment

Record Spring Boot, Spring AI BOM, MCP Java SDK, negotiated protocol version, transport, and supported capability/notification APIs. The Server publishes `generate_delivery_report` with input:

```json
{
  "type": "object",
  "properties": {
    "month": {
      "type": "string",
      "pattern": "^[0-9]{4}-(0[1-9]|1[0-2])$"
    },
    "format": {
      "type": "string",
      "enum": ["summary", "json"]
    }
  },
  "required": ["month", "format"],
  "additionalProperties": false
}
```

### Step 2 — Prepare a Mock Backend with Checkpoints

Create 10 batches, each returning mock data and controllable via a test barrier. No need for real-time sleeps to test races; use a fake backend/cancellation signal to control when the worker advances to the next batch.

### Step 3 — Verify the Tool Directly via MCP Client

Send `tools/call` with `id=71` and `_meta.progressToken="report-progress-71"`. Register the listener before sending. Verify progress messages arrive with matching tokens, followed by a valid final result.

### Step 4 — Add Cancellation Support

In the UI, bind a "Cancel report" button to the active request. When clicked:

- Transition UI to `CANCEL_REQUESTED`.
- Send `notifications/cancelled` with **requestId=71** via the SDK-supported path.
- Wait for the Server/worker to confirm stopping or verify actual outcome.
- Display `CANCELLED` only with confirmation evidence; otherwise display `UNKNOWN`/"Verifying."

### Step 5 — Test Side Effects Separately

For `send_delivery_notice`, set an idempotency key and inspect state before/after commit. A cancel request after commit must never cause the UI to say "No notice was sent" when an event already occurred.

### Step 6 — Test Through Spring AI `ChatClient`

Register tools as supported by your release. Have the model request report generation and inspect the actual `tools/call`. If the adapter exposes a progress listener, route events to the UI **outside** the model's reply text. When the adapter does not support it, document clearly and use direct calls or a job service as an alternative.

### Step 7 — Fault Injection

Test wrong tokens, wrong sessions, buffered SSE, backend queries ignoring cancellation, timeouts right before commit, multiple callers sharing an ID, and closing the Client mid-task. Every failure needs trace/correlation without secrets.

### Acceptance Report

```markdown
# MCP Progress & Cancellation — Acceptance Report

Environment:
- Spring Boot version:
- Spring AI version:
- MCP Java SDK version:
- Negotiated MCP protocol version:
- Transport / endpoint or STDIO command:
- MCP Server / Client identity:
- Progress feature supported:
- Cancellation feature supported:
- SDK exchange/context API:
- ChatClient adapter progress/cancel support:

Policy:
- Report deadline:
- Per-tenant concurrent request limit:
- Progress throttling:
- Cancellation grace period:
- Backend cancellation propagation:
- Idempotency policy for write tools:
- Authorization/session scoping:

| Group | IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| Progress | PR-01..PR-12 | | |
| Cancellation | CAN-01..CAN-12 | | |
| Transport | TRANS-01..TRANS-05 | | |
| Errors | ERR-01..ERR-05 | | |
| Security | SEC-01..SEC-03 | | |
| Chat integration | AI-01..AI-04 | | |
| Lifecycle | LIFE-01..LIFE-02 | | |
| Compatibility | COMP-01 | | |

Evidence:
- Original tools/call request with _meta.progressToken:
- Received notifications/progress events:
- Cancellation requestId and Server trace:
- Worker cancellation checkpoint:
- Final request outcome:
- Timeout/side-effect/idempotency verification:
- Listener/connection cleanup:
- Unsupported features and fallback strategy:

Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** complete when Client and Server genuinely exchange progress with the right token, cancel with the right request ID and scope, the backend stops safely where possible, outcomes/side effects are verified, and the Host never reports cancellation success prematurely. If a version lacks full support, document the fallback rather than faking MCP capabilities.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `progressToken` as `requestId` when cancelling | Request not found or wrong request cancelled | Cancel using the original JSON-RPC request `id` |
| Putting `progressToken` in tool arguments | Model alters token freely; schema mixes with protocol | Place in `params._meta` via the SDK |
| Emitting progress when request supplied no token | Client cannot correlate updates | Emit only when a valid token exists |
| Displaying every `progress` value as a percentage | Wrong display when `total` is absent | Show progress units or an indeterminate spinner |
| Treating sent cancel notification as successful cancellation | Misleading UI; side effects may have happened | Distinguish `CANCEL_REQUESTED` from `CANCELLED` |
| Only closing the HTTP stream and reporting cancelled | Server may still be running | Use MCP cancel when supported and verify |
| Looking up tasks by global JSON-RPC `id` | Cancels another session/tenant's task | Scope keys by connection/session |
| Sending progress after request completion | UI reverts state; stray events | Clean up listeners and guard terminal state |
| Using a cancel flag while SQL queries stay blocked | Worker misses deadline | Propagate timeout/cancel to DB client |
| Calling `Thread.stop()` | Corrupts concurrent state/resources | Cooperative cancellation and clean lifecycle |
| Retrying write tools after timeout | Duplicate side effects | Idempotency keys and state verification |
| Assuming every Starter exposes progress to `ChatClient` | UI receives no events | Verify APIs or build a custom adapter |
| Mixing legacy SSE endpoints with Streamable HTTP | Framing/routing errors | Pick matching transport and endpoint |
| Sending private info via `progress.message` | Data leaks into UI/logs | Safe messages with bounded data |
| Treating progress as the final result | Missing/invalid contract | Return explicit tool result or job status |
| Ignoring cancellation on shutdown | Leaked tasks/threads, wasted load | Deadlines, stop signals, and cleanup |
| Sending new cancel requests onto a reconnected session | Wrong cancellation or misleading status | Identify new session, verify active request |

## 20. Self-Check Questions

1. Why might a long-running tool need progress reporting while a short lookup tool does not?
2. Where does `_meta.progressToken` sit in `tools/call` and how does it differ from `arguments`?
3. Do `progressToken` and JSON-RPC `id` serve the same purpose? Which one is used when cancelling a request?
4. If `notifications/progress` only has `progress=240` without `total`, what should the UI show?
5. Why can a progress notification not replace the final JSON-RPC result?
6. Does sending `notifications/cancelled` guarantee the Server stopped and rolled back all side effects?
7. What checkpoints are needed so a loop processing multiple batches can be cancelled?
8. If the backend database does not support query cancellation, is an `AtomicBoolean` flag sufficient?
9. When the user clicks cancel at the same moment the Server finishes, how should the Host resolve state?
10. Why must the active request registry bind request `id` to the session/connection?
11. How does an HTTP timeout differ from a user cancellation request?
12. Why does SSE buffering make progress appear broken even when the Server emitted events?
13. Is Spring AI `ChatClient` guaranteed to forward progress notifications to the UI automatically?
14. When an adapter does not expose the cancel handle/request ID, how can the application handle it?
15. Which tests prove a cancelled request neither leaks nor affects another tenant's tasks?
16. Why can an idempotency key not be replaced by a progress token?
17. How do you verify whether a side-effecting write tool completed before cancellation arrived?
18. If an implementation does not support optional notifications, how should that be recorded in the acceptance report?

**Key takeaway:** in MCP, **progress** is correlated via `_meta.progressToken` and `notifications/progress`, whereas **cancellation** targets the original JSON-RPC request via `notifications/cancelled(requestId)`. Both require the Client, Server, transport, and SDK to genuinely support the matching message paths. **Cancellation is a cooperative signal, not an automatic rollback**; the Server must still check permissions, propagate cancellation to workers, and manage timeouts and side effects. Spring AI `ChatClient` achieves a complete progress/cancel experience only when the Host or adapter wires events and request lifecycles into the application with end-to-end verification.
