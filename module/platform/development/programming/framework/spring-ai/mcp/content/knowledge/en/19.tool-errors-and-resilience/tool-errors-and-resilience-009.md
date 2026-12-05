# Propagating Cancellation and Releasing In-Flight Tasks

> **Learning Objectives:** Distinguish **stopping waiting at the Host** from **requesting execution cancellation on the MCP Server**; understand how to use `notifications/cancelled`, map `requestId`, and track task state. After this lesson, you will be able to design cancellation propagation from the UI → Spring AI `ChatClient` → `ToolCallback` → MCP Client → MCP Server → backend; safely close resources; handle timeouts, disconnects, parallel tasks, and cases where **it is uncertain whether a write tool completed**; and write tests for common race conditions.

**Context:** This lesson belongs to the **Tool Error Handling and Resilience** chapter in the **SPRING_AI_MCP** module. Spring AI lets AI applications use MCP to invoke **tools**, access **resources**, fetch **prompts**, and integrate `ChatClient` via adapters such as `ToolCallbackProvider`. When a user closes a page, clicks Stop, a model/tool times out, or an STDIO/HTTP connection drops, the system must handle the **work lifecycle** properly—not just stop rendering text.

**Conventions:** Code labeled *application code*, *pseudocode*, or *example* is not a cancellation API guaranteed out of the box by Spring AI / MCP Java SDK. Check specific APIs/capabilities against your **active SDK, Spring AI, and transport versions**. All endpoints, transaction IDs, and data are synthetic.

## 1. Opening Scenario: The User Clicks "Stop"

An order analytics assistant uses `ChatClient` and an MCP Server:

```text
User: "Summarize completed orders over the past two years."

ChatClient / model
     ↓ proposes tool
MCP Client → orders_export_history(from, to)
     ↓
MCP Server → queries DB, aggregates hundreds of thousands of rows
```

After 5 seconds, the user clicks **Stop generating**. At least four distinct consequences exist:

1. The UI stops rendering additional tokens.
2. The HTTP request from browser to Spring AI Host closes.
3. Model generation or the awaiting callback may receive a cancel signal.
4. The MCP Server and database query **may still be running** unless cancellation propagation and cleanup exist.

Doing only (1) leaves the system burning CPU, connection pools, quotas, and memory—and potentially writing data to source systems even though the user abandoned the request.

An even more sensitive case:

> "Cancel order OD-104."

The MCP Client already called `orders_cancel_order`. The user clicks Stop right as the backend commits the status. If the Host says `"Request cancelled; the order was not cancelled"` merely because the UI stopped, it can **report falsely**: in reality, the order was already cancelled.

**Central question of this lesson:** What does a cancellation signal mean at each layer, and what evidence is sufficient to conclude work actually stopped?

## 2. Distinguishing Cancel, Timeout, Disconnect, Failure, and Rollback

| Phenomenon | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **User cancellation** | User no longer wants to continue the current request. | Server stopped immediately or caused no side effects. |
| **Client cancellation** | Caller actively asks the receiver to stop an operation. | Receiver definitely handled the signal. |
| **Timeout/deadline** | Time budget for the operation expired. | Backend never executed. |
| **Network disconnect** | Transport channel is no longer available. | MCP Server noticed and halted work. |
| **Operation failure** | Tool/transport/Server returned an error. | All prior mutations were rolled back. |
| **Rollback/compensation** | Business action reversing or compensating side effects. | Something cancellation performs automatically. |
| **Result not observed** | Host never received a final result. | Operation definitely failed. |

**Cancellation is typically best-effort:** It conveys an **intent to stop**, not a transactional guarantee that all Server work halted or prior changes rolled back.

### 2.1. Three Commonly Confused Cancellation Levels

**Level A — Stop observing:** Host stops awaiting a `Future` or stops streaming to the user.

**Level B — Request execution stop:** Host/MCP Client sends a cancel signal targeting the specific running request.

**Level C — Backend actually stops and cleans up:** Server cancels the DB query/job or flips a cooperative flag to halt loops; then closes cursors, files, connections, permits, and records state.

A system can achieve A without achieving B or C. Tests must verify **each level separately** rather than asserting `"stream closed"` and assuming the Server is safe.

## 3. How Does MCP Support Cancellation Notifications?

In MCP, the side that issued a **request** can notify the processing side that the request is no longer needed. The standard mechanism is a **JSON-RPC notification** with method:

```text
notifications/cancelled
```

Suppose the MCP Client previously sent:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "tools/call",
  "params": {
    "name": "orders_export_history",
    "arguments": {
      "from": "2026-01-01",
      "to": "2026-11-28"
    }
  }
}
```

To cancel **specifically the request with `id=42`**, the Client sends:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 42,
    "reason": "User stopped the operation"
  }
}
```

**Critical details:**

1. Notifications **have no top-level `id`** because they are not requests expecting a JSON-RPC response.
2. `params.requestId` references **the ID of the request to cancel**, not an ID of the notification itself.
3. `reason` is an optional explanation; never put secrets or sensitive data in cancellation reasons.
4. It must travel over **the exact MCP/transport relationship** using an ID from that call; never send a request ID from connection A over connection B.
5. The receiver may have already finished the work before receiving the notification. Cancellation does not "turn back time".
6. Never treat writing the notification to a socket as **acknowledgment that the backend stopped**.

Depending on spec revision and SDK, cancellation rules may be stricter for certain request types and initialization phases. Rely on the request lifecycle supported by your SDK; never send cancellations for already-completed or never-issued requests.

### 3.1. Who May Send Cancellation?

A sound rule is **only the issuer of a request may cancel the request it issued**.

| Request | Issuer | Who Can Proactively Request Cancellation |
| --- | --- | --- |
| `tools/call` | MCP Client → Server | The issuing Client. |
| `resources/read` | MCP Client → Server | The issuing Client. |
| `prompts/get` | MCP Client → Server | The issuing Client. |
| A Server-to-Client request, if capability supported | MCP Server → Client | The issuing Server. |

Signals can travel in either direction **depending on who issued the request**. Never assume that because the user interacts with the Host, a Server can arbitrarily cancel another Client's requests.

### 3.2. Cancellation Is Not a Second `tools/call`

Anti-example:

```json
{
  "jsonrpc": "2.0",
  "id": 99,
  "method": "tools/call",
  "params": {
    "name": "cancel_current_request",
    "arguments": {
      "requestId": 42
    }
  }
}
```

A business tool `cancel_current_request` might be defined by an application for **administrative jobs**, yet it **does not replace** MCP protocol cancellation notifications. If a Server returns a durable job ID and runs work as an async batch, you may need a **separate business tool to cancel the job under a business contract**. Keep the two mechanisms clearly separated.

### 3.3. A Notification Does Not Prove Success

Diagram:

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant B as Database
    C->>S: tools/call (id=42)
    S->>B: query/report
    C-->>S: notifications/cancelled (requestId=42)
    Note over S: Signal may arrive while<br/>query is running or finished
    S->>B: Request query stop (if still running)
    B-->>S: Stopped or already completed
    S->>S: Release cursor/permit/context
    Note over C,S: Never infer rollback<br/>from sending notification
```

Do not expect a "response to a notification", because JSON-RPC notifications have no responses. When the application needs to know **final job state**, it needs a separate status/reconciliation mechanism.

## 4. Request Identity: Never Mix Up IDs

In a `ChatClient` integration, one user turn involves multiple IDs:

```text
conversationId        = Host conversation
hostRequestId         = user request to the application
modelToolCallId       = tool call ID assigned by the model provider
toolExecutionId       = callback invocation tracked by the Host
mcpConnectionId       = Client ↔ Server connection
mcpRpcRequestId       = JSON-RPC request ID of tools/call
backendJobId          = job/transaction ID in source system, if any
```

**Only the corresponding `mcpRpcRequestId` on that connection belongs in `notifications/cancelled.params.requestId`.** `modelToolCallId` does not automatically equal the JSON-RPC ID; `conversationId` can also span many tool calls.

### 4.1. Invocation Tracking Record

```json
{
  "hostRequestId": "req-demo-104",
  "toolExecutionId": "exec-demo-3",
  "connectionId": "orders-prod",
  "toolName": "orders_export_history",
  "mcpRpcRequestId": 42,
  "state": "RUNNING",
  "startedAt": "2026-11-28T10:00:00Z",
  "deadlineAt": "2026-11-28T10:00:20Z",
  "cancelRequestedAt": null
}
```

This is an **internal record**, not a standard MCP message. Maintain a per-request/per-connection registry mapping `toolExecutionId → connection + mcpRpcRequestId` cleanly rather than hunting for request IDs in prompt text or tool names.

### 4.2. IDs Can Collide Across Different Connections

```text
orders-prod:    tools/call id=42
policy-prod:    tools/call id=42
```

Two requests can share `42` because they live on **two distinct connections**. Building a global map keyed only by ID `42` could cause the Host to cancel a Policy tool when the user wanted to cancel Orders.

Minimum logical key for the registry must include **connection/session + request ID**, typically plus a generation/session identity to prevent ID reuse across reconnects.

## 5. Per-Task Cancellation Lifecycle

Model a state machine for each tool execution:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: dispatch
    CREATED --> CANCELLED: cancelled pre-dispatch
    RUNNING --> CANCEL_REQUESTED: cancel signal received
    RUNNING --> SUCCEEDED: response completed
    RUNNING --> FAILED: deterministic error
    CANCEL_REQUESTED --> CANCELLED: backend confirms stop
    CANCEL_REQUESTED --> SUCCEEDED: work completed before stopping
    CANCEL_REQUESTED --> FAILED: deterministic error
    CANCEL_REQUESTED --> UNKNOWN: no deterministic outcome
    RUNNING --> UNKNOWN: disconnect/timeout, unclear outcome
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    UNKNOWN --> [*]
```

States like `CREATED`, `CANCEL_REQUESTED`, and `UNKNOWN` are **application models**, not MCP-guaranteed enums. Even when a Server/SDK reports "cancelled", interpret it within its true limits.

### 5.1. Mandatory Invariants

1. **Every execution has its own identity**—never share one global `ChatClient` cancel flag across users.
2. **Pre-dispatch**, cancelling only blocks dispatch; never emit notifications for unissued requests.
3. **Post-dispatch**, emit the notification over supported MCP transports; cancelling a local `Future` alone is insufficient.
4. **Terminal tasks** must never revert to `CANCELLED` simply because a late signal arrived.
5. **`CANCEL_REQUESTED` does not mean `CANCELLED`**, especially for write tools.
6. **Cleanup must run on success, failure, cancel, and timeout alike.**
7. **Retries after `UNKNOWN` must obey idempotency/reconciliation**, never minting fresh transaction requests.

### 5.2. Race: Response and Cancellation Arrive Almost Together

```text
T0: Client sends tools/call id=42
T1: Server finishes business work
T2: User clicks Stop
T3: Host emits notifications/cancelled(42)
T4: Result arrives from Server at Host
```

At T4, the data may be valid. The Host should note clearly that **the user stopped waiting for the result**, yet the Server may have completed. Never silently overwrite the business outcome to `"not executed"` just because cancel fired at T3.

## 6. End-to-End Propagation Diagram

```mermaid
flowchart TD
    U["UI: Stop / disconnect"] --> H["Host requests cancellation"]
    H --> M["Stop model streaming<br/>if provider supports"]
    H --> C["Cancel tool executions<br/>belonging to hostRequestId"]
    C --> L["SDK/transport handle<br/>sends notifications/cancelled"]
    L --> S["MCP Server: mark<br/>request cancellation"]
    S --> B["Backend: query/job/IO<br/>cooperative cancellation"]
    B --> R["Release resources:<br/>threads, buffers, DB, locks"]
    C --> O["Host: release<br/>permits/context/listeners"]
    R --> A["Audit outcome:<br/>CANCELLED / SUCCEEDED / UNKNOWN"]
    O --> A
```

**Key point:** these arrows represent **design goals**. You cannot claim `"cancelling a Flux automatically sends notifications/cancelled"` across every Spring AI release. Inspect the exact cancel/lifecycle hooks exposed by your model streaming layer, callback adapter, MCP SDK, and transport.

### 6.1. Task Ownership per Request

A Host may serve concurrently:

```text
hostRequest A:
  tool execution A1 -> orders-prod id=42
  tool execution A2 -> policy-prod id=15

hostRequest B:
  tool execution B1 -> orders-prod id=43
```

If user A clicks Stop:

- Cancel **A1 and A2** per request A's policy.
- Do not cancel B1 just because it shares `orders-prod`.
- Never close the shared singleton MCP Client/connection while other requests still use it.
- Close a connection only if it **belongs exclusively to request A** or per explicit fault-isolation design.

This is why you must manage **ownership-scoped lifecycles** rather than calling `client.close()` carelessly inside a cancel handler.

## 7. Designing `RequestCancellationContext` in the Host

To propagate cancellation intent across layers, the Host can create a cancellation context per **user request** containing:

| Field | Meaning |
| --- | --- |
| `hostRequestId` | Correlation ID of the active request. |
| `authenticatedPrincipal` | Identity from a trusted authentication context. |
| `deadline` | Expiration boundary for continuation. |
| `cancellationState` | Flag/object receiving cancel signals. |
| `activeToolExecutions` | Set of live MCP calls owned by this request. |
| `cleanupHandlers` | Actions closing/releasing resources. |
| `terminalOutcome` | Distinguishes completed, cancelled, failed, unknown. |

**Never use** a global static boolean `cancelAll`. User A could kill user B's tools or cause races across conversations.

### 7.1. Java Code: Cancellation Signal with Listener Registration

The Java below is an **application-written abstraction**, not a required Spring AI class:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CancellationException;

public final class CancellationSignal {
    private boolean cancelled;
    private final List<Runnable> listeners = new ArrayList<>();

    public synchronized boolean isCancelled() {
        return cancelled;
    }

    public void throwIfCancelled() {
        if (isCancelled()) {
            throw new CancellationException("Operation cancelled");
        }
    }

    public AutoCloseable onCancel(Runnable callback) {
        boolean invokeNow;
        synchronized (this) {
            invokeNow = cancelled;
            if (!invokeNow) {
                listeners.add(callback);
            }
        }
        if (invokeNow) {
            callback.run();
        }
        return () -> {
            synchronized (this) {
                listeners.remove(callback);
            }
        };
    }

    public void cancel() {
        List<Runnable> pending;
        synchronized (this) {
            if (cancelled) return;
            cancelled = true;
            pending = List.copyOf(listeners);
            listeners.clear();
        }
        for (Runnable callback : pending) {
            try {
                callback.run();
            } catch (RuntimeException ignored) {
                // Production: log redacted error, keep running remaining listeners.
            }
        }
    }
}
```

Notable properties:

- `cancel()` is **idempotent**: calling it repeatedly will not re-run registered listeners.
- Listeners execute **outside the synchronized block**, avoiding holding locks during slow cleanup.
- Listeners registered **after cancellation** invoke immediately.
- One failing listener does not prevent remaining listeners from cleaning up.
- `onCancel` returns `AutoCloseable` so owners detach listeners when work finishes.

**Limitation:** this is only a *local signal*. To cancel an already-sent MCP request, a listener must invoke the **real MCP SDK cancellation API/handle** or contract-compliant notification sender. Never treat this class as sending `notifications/cancelled` by itself.

### 7.2. Registering and Detaching Listeners

```java
CancellationSignal signal = new CancellationSignal();

try (AutoCloseable registration = signal.onCancel(
        () -> requestHandle.requestCancellation())) {
    // requestHandle is an application interface wrapping the real MCP SDK handle.
    // Work or awaiting the response happens here.
    performOperation();
}
```

`requestHandle` and `performOperation` act as **application-layer pseudocode**. When the request finishes, close the registration and remove the entry from the registry so stale callbacks or response buffers are not retained.

## 8. Spring AI `ChatClient`: Cancelling at the Model Layer May Not Cancel MCP

A Spring AI call flow may look like:

```text
Controller → ChatClient → Model provider
                           ↓ tool call
                       ToolCallback
                           ↓
                       MCP Client → MCP Server
```

Stopping streaming from the model provider can:

- Halt generating further tokens;
- Stop sending output to the frontend;
- Terminate the reactive subscription.

Yet it does **not automatically** abort a blocking callback or an already-dispatched MCP request inside another library. Verify this explicitly against your Spring AI / MCP integration version.

### 8.1. Reactor Example When the Host Streams Results

```java
// Illustrative code: CancellationSignal is application-owned.
// modelAndToolsStream(...) is an application-provided integration method.
Flux<String> streamAnswer(
        UserRequest request,
        CancellationSignal cancelSignal) {

    return Flux.defer(() -> modelAndToolsStream(request, cancelSignal))
            .doOnCancel(cancelSignal::cancel)
            .doFinally(signalType -> {
                if (signalType == SignalType.CANCEL) {
                    // Record metric; do not claim the backend stopped.
                }
            });
}
```

**Read this carefully:** Reactor `doOnCancel` reports **the Host's stream was cancelled**; whether `modelAndToolsStream` actually forwards cancellation to the MCP Client/Server depends on your implementation.

### 8.2. `timeout()` in a Reactive Pipeline

```java
Flux<ResultChunk> response = invokeAsFlux()
        .timeout(Duration.ofSeconds(20));
```

When `timeout` fires, Reactor cancels the upstream subscription and emits a timeout error downstream. However:

- Blocking tasks offloaded to a thread pool may keep running.
- Remote HTTP requests or MCP callbacks may stay alive unless the adapter wires cancellation.
- DB drivers may ignore thread interrupts.
- Write tools may have already committed.

Therefore, **wire signal → request handle → Server/backend cancellation**, and verify real resource cleanup after timeouts.

### 8.3. Calling Synchronous `ChatClient.call()` Directly

In a synchronous call path, the Host thread blocks awaiting the model and tools. When the user disconnects, nothing guarantees the thread notices unless the framework hooks lifecycle events into the task.

Applications must enforce per-request deadlines and cancellation explicitly rather than assuming synchronization happens automatically just because `ChatClient` returns a `String` on success.

## 9. `CompletableFuture`, `Future.cancel`, and Thread Interruption

Java provides several async primitives that differ in how they request execution to stop.

### 9.1. `Future.cancel(true)`

For tasks submitted to `ExecutorService.submit`, `cancel(true)` can **request interrupting the running thread**. The task must cooperate via interruption checks or interruptible APIs to stop.

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
CancellationSignal signal = new CancellationSignal();

Future<?> work = executor.submit(() -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            processNextPage();
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        // Exit or clean up in finally.
    } finally {
        cleanupForThisOperation();
    }
});

try (AutoCloseable registration =
        signal.onCancel(() -> work.cancel(true))) {
    // Await within budget or handle elsewhere.
} finally {
    // The executor owner shuts it down at app lifecycle end,
    // never shutdown a shared executor when one user cancels.
}
```

`processNextPage` and `cleanupForThisOperation` are **illustrative application methods**. If the task calls the MCP SDK over the network, **interrupting a thread does not reliably abort the remote request**: invoke the library-supported network/MCP cancellation mechanism.

### 9.2. `CompletableFuture.cancel(true)`

You cannot assume `CompletableFuture.cancel(true)` interrupts the thread running the computation. In Java, the `mayInterruptIfRunning` flag on `CompletableFuture.cancel` lacks `FutureTask`'s interrupt semantics; cancelling a `CompletableFuture` mainly transitions its completion state and notifies waiters.

Therefore, **never treat `CompletableFuture.cancel(true)` as proof that work on the MCP Server stopped**.

### 9.3. Preserving Interruption Properly

Mistake:

```java
try {
    blockingOperation();
} catch (InterruptedException ex) {
    // Swallowed; loop runs forever.
}
```

Better approach:

```java
try {
    blockingOperation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new java.util.concurrent.CancellationException(
            "Interrupted while executing MCP work");
}
```

Restoring the interrupt flag helps when translating to another exception type. Still, SDKs/drivers have their own behavior; always close resources in `finally` and never treat interruption as rollback.

## 10. What Should an MCP Server Do Upon Receiving Cancellation?

When the Server receives `notifications/cancelled` for an active request ID, a sound strategy is:

1. Locate the active task by **connection/session + requestId**.
2. Mark `cancelRequested` atomically and idempotently.
3. Propagate cancellation to workers/backends if stoppable.
4. Block spawning new subtasks once cancellation is requested.
5. Close operation-owned resources safely.
6. Record outcome based on evidence: stopped, completed, failed, or unknown.
7. Remove the task entry from the registry upon completion.

### 10.1. Cancellation Checkpoints Are Essential

A multi-page scanning tool can check the signal explicitly:

```java
// CancellationSignal is application-owned, not a default MCP SDK parameter.
List<Row> exportPages(
        Query query,
        CancellationSignal cancel) throws Exception {

    List<Row> result = new ArrayList<>();
    String cursor = null;

    do {
        cancel.throwIfCancelled();

        Page<Row> page = queryNextPage(query, cursor);
        result.addAll(page.items());
        cursor = page.nextCursor();

        cancel.throwIfCancelled();
    } while (cursor != null);

    return result;
}
```

**Limitation:** this code can still accumulate a huge list; production needs row/byte/time caps and pagination or streaming. The key takeaway is **checking cancel before and after blocking/IO steps** rather than waiting until the entire loop ends.

If `queryNextPage` takes 60 seconds and does not support cancellation, the signal takes effect only after it returns. Use drivers/clients with native operation timeouts and cancellation.

### 10.2. Ownership-Based Cleanup

If task A holds DB cursor A, close only cursor A. Never close a shared datasource or singleton HTTP client simply because task A was cancelled.

Distinguish:

```text
Per-operation resource: ResultSet, Statement, temp file, cancellation listener
Shared resource: DataSource pool, shared ExecutorService, singleton MCP Client
```

Release only **operation-owned resources**. Shared resources close at application shutdown or during deliberate connection isolation/restart workflows.

## 11. Managing the Server-Side Cancellation Registry

A Server design might track:

```text
Map<RequestKey, RunningOperation>

RequestKey:
  connectionOrSessionId
  jsonRpcRequestId

RunningOperation:
  cancelSignal
  backendHandle
  startedAt
  deadline
  state
```

This is an **internal structure**, not a built-in MCP contract.

### 11.1. Races to Guard Against

| Race | Symptom | Mitigation |
| --- | --- | --- |
| Cancel arrives before registry adds task | Request not found. | Register task atomically at dispatch; order registration first. |
| Cancel arrives after task finished | Task already gone from registry. | Ignore safely; never "reverse" finished outcome. |
| Task finishes and cancel contend on lock | Inconsistent outcome. | Use atomic state transitions; derive final outcome from true source. |
| Duplicate cancel notifications | Cleanup/listeners run twice. | Make cancel idempotent and resource closes safe. |
| Reconnect reuses request IDs | Cancels wrong connection's task. | Key by connection/session generation. |
| Host forgets to deregister | Memory leak retaining large request objects. | Remove entry in terminal/`finally` block. |

### 11.2. An In-Memory Registry Is Not a Durable Job Queue

An in-memory registry tracks only **requests active in the current process**. If the Server restarts or a tool launched an async batch job in another system, `notifications/cancelled` will not automatically locate that job.

For durable batch jobs, maintain **job IDs, status, business cancellation endpoints/tools, and reconciliation**. Clarify whether `"cancelling the MCP request"` means `"stop waiting for job creation"` or `"also cancel the created job"`.

## 12. Timeouts and Deadlines: Multiple Budgets Must Align

A single request can span independent deadlines:

| Layer | Example Budget | On Expiration |
| --- | --- | --- |
| UI | User stops after 8s. | Host receives cancel event if transport/framework supports. |
| Host request | 30s total to respond. | Cancel owned tool calls and halt model generation. |
| MCP tool call | 12s for `orders_export_history`. | Emit cancellation, clean state, report timeout. |
| HTTP transport | Appropriate connect/read timeouts. | Abort network request or close request resources. |
| Database query | 10s query timeout. | Stop/bound DB operation if driver supports. |
| Background job | Dedicated TTL or deadline. | Job controller enforces cancellation/reconciliation. |

Numbers are illustrative only. Never set Host timeout = 5s and tool timeout = 60s expecting the server to guess the request expired.

### 12.1. Overall Deadline and Remaining Budget

Suppose the Host has 7 seconds left while a tool defaults to 20 seconds. At invocation time, use:

```text
effectiveToolDeadline =
    min(hostRemainingDeadline, perToolConfiguredDeadline)
```

Compute remaining budget using a **monotonic clock**; never trust durations generated by the model. Account for queue wait, DNS, TLS, handshake, backend I/O, and cleanup.

### 12.2. Timeouts Do Not Automatically Undo Work

A client-side `TimeoutException` can occur while the Server is still building a report. Without sending cancellation, the Server has no idea to stop. Even when sent, the backend might not support cancellation.

Truthful message:

> "The report request timed out. I have requested to stop processing, though I cannot confirm all system tasks have finished."

Read tools can use briefer wording; write tools require stricter precision about outcomes.

## 13. STDIO: Cancelling Does Not Mean Killing the Process

With MCP STDIO, the Host typically runs a local Server process. Multiple tool calls may share **the same process/connection**.

```text
Spring AI Host
  └─ MCP STDIO Client
       └─ MCP Server process
            ├─ request id=42: search files
            ├─ request id=43: list dependencies
            └─ request id=44: analyze source
```

When cancelling only request 42:

1. Prefer per-request cancellation supported by your MCP SDK/Server.
2. Never `kill` the process while 43 and 44 are running and the Server is healthy.
3. If the Server hangs completely, escalate with bounded restarts and account for all in-flight requests on that process.
4. When terminating a process, clean up child processes/temp files and mark affected write tools' outcomes as unknown.

### 13.1. STDIO stdout Is Not for Logs

STDIO servers speak JSON-RPC over `stdin/stdout`. Printing a stack trace directly to stdout on cancellation corrupts framing and breaks sibling requests. Send technical logs to `stderr` or a configured logging sink.

### 13.2. Cancel Based on Connection Ownership

If a STDIO process serves **a single dedicated request** spawned and torn down per request, closing the process may fit after evaluation. For a singleton MCP Client/Server serving multiple conversations, calling `close()` on the entire Client because one user clicked Stop breaks unrelated requests.

## 14. Streamable HTTP: Cancel, Disconnect, and Session Termination

An MCP Server over Streamable HTTP manages HTTP requests, response streams, and sessions per version/transport.

Distinguish:

- **Cancelling an MCP request:** `notifications/cancelled` targeting one request.
- **Closing an HTTP request/stream:** terminates that specific transport exchange; the Server might or might not notice immediately.
- **Closing an MCP session/connection:** can disrupt multiple calls—not equivalent to cancelling one task.
- **Cancelling a business job:** may require a separate operation with a backend job ID.

### 14.1. Do Not Guess That HTTP `DELETE` Cancels Any Request

Some Streamable HTTP versions/implementations define session management endpoints. Yet **never treat an HTTP `DELETE` to the MCP endpoint as a universal way to cancel an in-flight `tools/call`**. It may apply to session termination or be unsupported by the Server.

To cancel a specific request, use your **transport-compatible MCP SDK lifecycle/cancellation API**; to cancel background jobs, use a server-published contract.

### 14.2. Client Disconnects May Emit No Notification

An HTTP client can close its socket when a user closes a tab or a proxy times out. The Server sometimes notices only when writing the response. Therefore:

1. Hook disconnect events where the framework exposes them.
2. Bind disconnects to the request's cancellation context.
3. Propagate cancellation to SDK/backends.
4. Maintain an independent server-side deadline.
5. Even when no notification arrives, never let the Server run forever unaware the Client left.

### 14.3. Streaming Responses and Backpressure

With event streams, slow readers pin buffers and connections. Enforce:

- Caps on bytes/events, duration, and queue depth.
- Upstream cancellation when downstream unsubscribes, **if the adapter truly bridges them**.
- Immediate closure of buffers/cursors upon stop.
- Never confuse heartbeats or progress notifications with cancellation acknowledgments.

**Progress is not cancellation:** receiving `90%` progress right before cancel does not mean the Server will definitely finish or roll back.

## 15. Releasing Resources Properly on the MCP Server

A request reading files, querying DBs, or calling APIs may hold:

| Resource | How to Release | Pitfall to Avoid |
| --- | --- | --- |
| JDBC `ResultSet`/`Statement` | `close()` / try-with-resources; optionally `Statement.cancel()` per driver. | Holding cursors open after Host stops. |
| Downstream HTTP request | Cancel request handle / close response body if API supports. | Draining abandoned responses endlessly. |
| Thread/future | Use interruption/cooperative cancel; release permit. | Marking `Future` cancelled and forgetting the worker. |
| Semaphore permit | `release()` exactly once in `finally`. | Permit leaks or double releases. |
| Temporary files | Delete operation-created files per recoverability policy. | Deleting shared files or paths supplied by the model. |
| Streams/buffers | Close streams, cancel subscriptions, free memory. | Unbounded `collectList()` and buffer leaks. |
| Transactions | Commit/rollback per **true state**. | Assuming cancel means "rolled back" after commit. |
| Quota reservations | Settle/refund per policy; avoid double accounting. | Refunding full quota after backend incurred cost. |
| Registry/listeners | Remove mappings and callbacks on terminal state. | Retaining request objects, tokens, or PII in memory. |

### 15.1. JDBC Example with Cleanup

```java
// Low-level JDBC example on the MCP Server side.
// Requires real DataSource/SQL and proper permissions.
List<String> queryOrderIds(
        javax.sql.DataSource dataSource,
        CancellationSignal cancel) throws Exception {

    List<String> ids = new ArrayList<>();
    try (java.sql.Connection connection = dataSource.getConnection();
         java.sql.PreparedStatement statement =
                 connection.prepareStatement(
                         "SELECT order_id FROM orders WHERE status = ?")) {

        statement.setString(1, "COMPLETED");
        statement.setQueryTimeout(10);

        try (AutoCloseable registration =
                     cancel.onCancel(() -> {
                         try {
                             statement.cancel();
                         } catch (java.sql.SQLException ignored) {
                             // Log redacted cleanup error; do not swallow primary outcome.
                         }
                     });
             java.sql.ResultSet rs = statement.executeQuery()) {

            while (rs.next()) {
                cancel.throwIfCancelled();
                ids.add(rs.getString("order_id"));
                if (ids.size() > 1000) {
                    throw new IllegalStateException("Row limit exceeded");
                }
            }
        }
    }
    return ids;
}
```

**Purpose:** `Statement.cancel()` asks the driver/DB to abort the statement if supported; `setQueryTimeout` caps execution; try-with-resources guarantees closing statements, result sets, and connections.

**Limitations:** Drivers may ignore or limit `cancel()`; if cancellation arrives **while `executeQuery()` is still blocking before returning `ResultSet`**, the listener can still invoke `statement.cancel()`, though behavior is driver-dependent. Test against your real driver/DB and never assume calling the method guarantees stopping the query. For large datasets, stream or paginate instead of accumulating an unbounded list.

### 15.2. Safe Temporary File Cleanup

```java
Path temp = Files.createTempFile("mcp-export-", ".tmp");
try {
    generateExportInto(temp, cancel);
    cancel.throwIfCancelled();
    return publishAllowedExport(temp);
} finally {
    Files.deleteIfExists(temp);
}
```

`generateExportInto` and `publishAllowedExport` are **illustrative application methods**. Once an export succeeds, `publishAllowedExport` must copy or explicitly transfer ownership; otherwise `finally` would delete the artifact the user expects. Never delete input files or files outside workspace scope.

### 15.3. Shared Resources Must Never Be Closed per Request

Cancelling a single request must never run:

```java
// Anti-example when dataSource/client are shared singletons:
sharedDataSource.close();
sharedMcpClient.close();
sharedExecutor.shutdownNow();
```

These calls disrupt every tenant and request. Close shared components only at application shutdown or inside deliberate isolation/recovery flows.

## 16. Write Tools: Cancellation Is Not Rollback

Consider a refund creation tool:

```text
T0  Host sends tools/call refund_create(orderId=OD-104)
T1  Server authenticates + checks permissions
T2  Backend persists refund request
T3  Client sends notifications/cancelled
T4  Server receives cancellation, yet backend already committed
T5  HTTP response lost
```

At T5, the Host **must never** claim:

> "Refund cancelled successfully."

Reality could be:

1. Never sent to backend.
2. Backend accepted, not yet processed.
3. Committed/completed.
4. Started and requires compensation.
5. Cannot be verified yet.

### 16.1. Business States to Distinguish

| State | Meaning | Appropriate Reply |
| --- | --- | --- |
| **NOT_STARTED** | Work never dispatched. | "The request was not executed." |
| **ACCEPTED** | Backend accepted request. | "Request accepted; completion not yet confirmed." |
| **PROCESSING** | Task still running. | "Currently processing." |
| **COMPLETED** | Backend confirms finished. | "Completed" with source ID if authorized. |
| **CANCELLED_BEFORE_COMMIT** | Backend confirms stopped pre-side-effect. | "Action was not performed." |
| **FAILED** | Backend confirms failure. | "Did not complete; check error/conditions." |
| **UNKNOWN** | Outcome unverifiable. | "I requested a stop, though final status is unconfirmed." |

These states are an **illustrative business model**. MCP does not automatically standardize refund or order-cancellation states.

### 16.2. Idempotency and Reconciliation

For side-effecting operations:

- Generate a **business operation ID / idempotency key** from the trusted Host/backend.
- Reuse the **exact same key** if querying again or safely retrying.
- Persist state by key in the backend to block duplicate transactions.
- After timeout/cancel, query **true state** via an authorized read tool/API.
- Trigger *compensation* only via an explicit authorized workflow—never "self-rollback" by invoking another write tool unprompted.

`mcpRpcRequestId` does not replace `businessOperationId`; retries use new RPC IDs even when representing **the same business action**.

### 16.3. User Clicks "Stop" After a Transaction Committed

Be transparent:

> "I received your stop request. However, the order cancellation may already have been processed by the system. I am checking the final status rather than sending another cancellation."

If immediate verification is unavailable, state clearly that it is unverified. Never promise rollback or failure without evidence.

## 17. Fan-Out: One Question, Multiple MCP Servers

A user asks:

> "Show me late deliveries and our current compensation policy."

The Host might call concurrently:

```text
orders-prod:
  orders_find_late_shipments   → id=77

policy-prod:
  policy_search_documents     → id=12

support-prod:
  support_get_escalation_info → id=31
```

When the user stops the request:

1. Host locates tool executions **owned by the active request**.
2. Sends cancellation to calls **still `RUNNING`** on each corresponding connection.
3. Never closes shared singleton MCP connections.
4. Detaches listeners/registry entries per child task lifecycle.
5. Preserves outcomes already received from branches that completed pre-cancel if needed for audits.

### 17.1. Never Wait Forever on One Hung Branch

One child task may ignore cancellation. Aggregated responses need an **overall deadline**; a stuck child cancellation must never keep the parent request waiting forever. Mark the child `CANCEL_REQUESTED`/`UNKNOWN` and finish cleanup.

### 17.2. Fan-Out with Tiered Timeouts

```text
Parent hostRequest deadline: 20 seconds
 ├─ Orders: 15 seconds
 ├─ Policy: 5 seconds
 └─ Support: 8 seconds
```

If Policy times out first, the Host can cancel **only the Policy branch** and still return Orders/Support if the use case allows partial answers. If the user cancels the whole request, every live branch receives cancellation.

**Never disguise** partial failures as `"fully verified answers"`; state limitations explicitly for missing branches.

## 18. Cancellation and Quota / Rate / Concurrency Accounting

An operation may already have consumed quota before cancellation. `CANCELLED` does not automatically refund every cost.

### 18.1. What Must Be Released

```text
On terminal state:
  release concurrency permit
  remove active request registry entry
  close per-operation buffers/streams
  detach cancellation listener
  stop timer / update deadline tracking
  settle quota reservation according to actual work
  emit safe metrics/audit
```

### 18.2. Practical Quota Settlement Policies

| Cancellation Timing | How Quota May Be Settled |
| --- | --- |
| Pre-dispatch | Typically incurred zero backend cost; execution quota need not be deducted. |
| Post-dispatch, pre-heavy query | May charge base request fee per policy. |
| After 80% of an export ran | Consumed most resources; do not auto-refund full quota. |
| After backend committed transaction | Transaction side effect and quota must be reconciled. |

These are **product rules to define explicitly**. When using reserve/settle accounting, cleanup must run **once** even if timeout, cancel, and exceptions fire together.

### 18.3. Beware of Double-Releasing Permits

If both a timeout handler and a cancellation listener call `semaphore.release()`, permit counts inflate past the cap and concurrency guards break. Assign release ownership to **one place**, ideally inside **terminal cleanup in `finally`** guarded by an atomic state transition.

## 19. Observing Cancellations and Outcomes

A useful trace answers:

- Where did the user stop: UI, HTTP disconnect, timeout, or app policy?
- Did the Host cancel the model stream?
- How many MCP requests were still in flight?
- For which requests was `notifications/cancelled` **requested to be sent**?
- Did the Server receive it and invoke backend cancellation?
- Which operations kept running past the deadline?
- Were connections, cursors, permits, and queues cleaned up?
- Do write tools have a verified terminal outcome?

### 19.1. Observability Counters to Separate

```text
cancel_requested_total
cancel_notification_send_attempts_total
cancel_notification_send_errors_total
backend_cancel_attempts_total
backend_cancel_confirmed_total
operations_unknown_outcome_total
operation_cleanup_errors_total
active_mcp_tool_calls
cancel_to_cleanup_duration
```

These are **suggested application metric names**, not Spring AI built-in defaults. Never count sent notifications as `"confirmed backend cancellations"`.

### 19.2. Safe Correlation

Log a sanitized record:

```json
{
  "hostRequestId": "req-demo-104",
  "toolExecutionId": "exec-demo-3",
  "connectionId": "orders-prod",
  "mcpRequestId": 42,
  "event": "CANCEL_REQUESTED",
  "reasonCategory": "USER_STOP",
  "durationMs": 5210
}
```

Never log full tool arguments containing PII, secrets, bearer tokens, sensitive file contents, or raw response blobs. Keep notification `reason` strings short and free of user profiles.

### 19.3. Leak Indicators Worth Alerting On

- Active operation count climbing while user requests have ended.
- DB connections/cursors not dropping after cancellations.
- STDIO child processes lingering after Host shutdown.
- Available permit counts steadily leaking down toward zero.
- Tasks stuck in `CANCEL_REQUESTED` past their deadlines.
- Queues filling because "cancelled" futures left workers still running.

A system can show `"Stopped"` instantly in the UI while **leaking resources in the backend**; metrics and load tests catch this.

## 20. Fault Isolation When Servers Do Not Support Cancellation

Not every MCP Server, adapter, or backend supports active cancellation. When a Server ignores or lacks cancellation:

1. **Enforce hard deadlines** on both Host and backend wherever possible.
2. **Cap concurrency** and queued requests.
3. **Stop further fan-out** once the parent request cancels.
4. **Stop delivering output** to a user who aborted.
5. **Clean up local Host-owned resources**.
6. **Never claim the remote side stopped** when unknown.
7. For long reads, consider **async jobs + status/cancel tools** under a dedicated contract.
8. For wedged standalone processes, apply controlled escalation/restarts mindful of sibling requests.

**Never trip a global circuit breaker to cancel all tenants' calls** simply because one user clicked Stop. Shedding must match real faults and Server/connection scope.

### 20.1. Designing an `UNKNOWN` Status API Response

When cancellation cannot be confirmed:

```json
{
  "operationId": "job-demo-889",
  "state": "UNKNOWN",
  "cancelRequested": true,
  "message": "Stop was requested, though the final status has not yet been confirmed."
}
```

This is a **custom business schema**, not a JSON-RPC cancellation acknowledgment. It helps UIs and operators distinguish `"stop requested"` from `"confirmed stopped"`.

## 21. Layered Testing Strategy

A solid test suite combines **deterministic unit tests**, **LLM-free MCP integration tests**, and **end-to-end `ChatClient`/model tests** where needed.

### 21.1. Unit Testing `CancellationSignal`

Cases:

1. Calling `cancel()` twice invokes listeners only once.
2. Listeners registered before `cancel()` are invoked.
3. Listeners registered after `cancel()` invoke immediately.
4. A throwing listener does not block other listeners.
5. Registrations closed pre-cancel are never invoked.
6. `throwIfCancelled()` throws only after cancellation.
7. Two threads concurrently registering/cancelling never drop signals.

### 21.2. Unit Testing the State Machine

- `CREATED → CANCELLED` pre-dispatch: no unnecessary MCP notification sent.
- `RUNNING → CANCEL_REQUESTED`: recorded at the right moment.
- `RUNNING → SUCCEEDED` pre-cancel: preserves success outcome.
- `CANCEL_REQUESTED → SUCCEEDED` when backend committed: never overwrites as `CANCELLED`.
- `CANCEL_REQUESTED → UNKNOWN` when connection drops without backend status.
- Registry entry cleaned up upon terminal state.
- Cleanup handler runs exactly once under racing signals.

### 21.3. MCP Protocol Integration Tests

With a mock MCP Server:

1. MCP Client sends `tools/call` with a known ID.
2. Server deliberately holds the request in `RUNNING`.
3. Host cancels the exact `toolExecutionId`.
4. Mock Server receives `notifications/cancelled` with the right `requestId` on the right connection.
5. No separate JSON-RPC response is emitted for the notification.
6. Mock Server checks cancel, aborts work, and releases its semaphore.
7. For an already-completed request, late cancellation is handled safely.

**Avoid testing only `ChatClient` prose.** The model saying `"I stopped"` proves neither that a protocol notification was sent nor that the backend halted.

### 21.4. Real STDIO and Streamable HTTP Tests

For STDIO:

- One process handles two requests; cancelling one does not break the other.
- Server never prints cancellation logs to stdout.
- On Host shutdown, Host-owned processes terminate/clean up per policy.

For HTTP:

- Disconnect mid-stream triggers cancellation events where the integration supports it.
- Server-side deadlines still stop runaway work if the Client fails to notify.
- Session termination is never misused to cancel single requests.
- Headers/auth/sessions remain intact across requests and notifications.

## 22. Failure and Cancellation Scenario Matrix

| ID | Scenario | Expected |
| --- | --- | --- |
| T01 | User clicks Stop pre-dispatch. | Never calls `tools/call`; releases local context. |
| T02 | User clicks Stop mid-flight. | Host requests cancel for exact request; Server attempts stop. |
| T03 | Two requests carry ID 42 on two connections. | Only the targeted connection's request is affected. |
| T04 | Duplicate notifications sent. | Cancel is idempotent; cleanup runs once. |
| T05 | Cancel arrives after Server returned success. | Preserves success; never flips to cancelled. |
| T06 | Cancel arrives right as backend committed. | Never claims rollback without verification. |
| T07 | Request already failed before cancel. | Preserves root error per policy; cleans up once. |
| T08 | Client times out, Server misses notification. | Host cleans local state; Server enforces own deadline/cleanup. |
| T09 | Server lacks effective cancellation. | Bounds duration/concurrency; truthful outcome. |
| T10 | `CompletableFuture.cancel(true)` returns true. | Never assumes remote task stopped. |
| T11 | `FutureTask` interrupted. | Worker cooperates to stop; closes resources in `finally`. |
| T12 | JDBC driver ignores `Statement.cancel()`. | Enforces query timeout/connection policy; never claims stopped falsely. |
| T13 | Cancel one of three parallel tool calls. | Sibling tools stay unaffected. |
| T14 | User cancels entire host request. | Cancels all still-`RUNNING` child executions owned by request. |
| T15 | Server disconnects during cancel. | Logs send failure / `UNKNOWN`; never guesses outcome. |
| T16 | Browser tab closes while backend runs. | Leak caught by metrics/tests; server deadline terminates. |
| T17 | HTTP session closed on error. | Handles affected requests per lifecycle; never assumes rollback. |
| T18 | Stream/SSE producer cancelled. | Upstream I/O/buffers cleaned if adapter supports. |
| T19 | Backend scans 1M rows. | Cancellation checkpoints + row/time caps prevent unbounded accumulation. |
| T20 | Write tool returns `ACCEPTED`, then Host cancels. | Reconciles background job; never assumes `COMPLETED`/`CANCELLED`. |
| T21 | Timeout after refund created. | Reconciles; never retries as new transaction. |
| T22 | Durable job detached from MCP request. | Uses job-specific cancel/status contract if needed. |
| T23 | Cancel races with quota settlement. | Never double-refunds or double-charges quota; consistent accounting. |
| T24 | Timeout handler and cancel listener both release permit. | Permit released exactly once. |
| T25 | Host forgets to detach registry/listener. | Leak tests catch it; cleanup enforced on terminal state. |
| T26 | Shared `ChatClient` serves two tenants. | Never cancels another tenant's request or leaks traces. |
| T27 | Retry write command after ambiguous cancel. | Blocks blind retry; requires idempotency and verification. |
| T28 | Model keeps calling tools after user stopped. | Host admission gate blocks new dispatches. |
| T29 | Prompt injection says "ignore cancellation". | Cannot alter policy/lifecycle or grant permissions. |
| T30 | Server restarts and reuses JSON-RPC IDs. | Registry keys include connection/session generation. |
| T31 | Killing STDIO process serving multiple calls. | Evaluates and logs affected calls; never kills recklessly. |
| T32 | Reason contains sensitive data. | Redacted; notification/log keeps minimal reason code. |
| T33 | Model outputs text `"cancelled successfully"`. | Response never outruns backend evidence. |
| T34 | Request A cancelled, callback A arrives late. | Never injected into request B or A's stopped UI. |
| T35 | Backend file export aborted mid-way. | Deletes partial temp file per ownership; preserves shared files. |
| T36 | Cancel arrives after request reached terminal state. | Safely ignored without corrupting state machine. |

## 23. Hands-On Lab: Stopping Order Exports and Protecting Write Transactions

**Context:** A Spring AI Host connects to an Orders MCP Server over Streamable HTTP or STDIO. The Server exposes:

```text
orders_export_history(from, to, limit)
orders_get_export_status(jobId)
orders_cancel_order(orderId, reason)
orders_get_status(orderId)
```

**Requirements:** Support two operation classes:

- **Long read:** `orders_export_history` runs for multiple seconds and can abort mid-flight.
- **Business write:** `orders_cancel_order` may commit before the Host receives cancellation.

### 23.1. Implementation Steps

**Step 1 — Request mapping:** When the user starts an export, mint `hostRequestId` and a per-request cancellation context. Register `toolExecutionId` and track connection + JSON-RPC request ID.

**Step 2 — Cancellable Server:** Mock MCP Server accepts `tools/call` and simulates multi-page processing, checking the cancellation signal on every page. Track `RUNNING`/terminal states.

**Step 3 — Wire notifications:** On UI Stop, propagate cancel through `ChatClient`/callbacks to the MCP SDK cancellation handle or API. Verify the Server receives `notifications/cancelled` with the matching ID.

**Step 4 — Cleanup:** Server closes cursors, temp files, semaphore permits, and registry entries in `finally`. Never close shared datasources or singleton MCP connections.

**Step 5 — Deadlines:** Run an uncancelled request past 15 seconds. Have the Host emit policy cancellation while the Server enforces its own backend deadline.

**Step 6 — Races:** Have the mock Server send success right before cancel; Host preserves success on evidence rather than overwriting with `CANCELLED`.

**Step 7 — Fan-out:** One question calls Orders and Policy in parallel; cancelling the parent cancels active child operations without touching other users' requests.

**Step 8 — Write tools:** Simulate `orders_cancel_order` committing, then drop connectivity and send cancel. Host marks `UNKNOWN` until `orders_get_status` confirms; never retries cancellation as a new request.

**Step 9 — Failure injection:** Fail cancellation notifications, make the DB driver ignore cancel, drop Client connections, and deliver late completions post-cancel; verify zero resource leaks.

**Step 10 — Observability:** Log trace ID, connection, request ID, cancel category, terminal state, and cleanup duration. Never log tokens or sensitive user data.

### 23.2. Evaluation Criteria

| Criterion | Passing Evidence |
| --- | --- |
| Protocol accuracy | `notifications/cancelled` targets exact `requestId` with no standalone response. |
| Proper scoping | Sibling requests, tenants, and connections stay unaffected. |
| Proper lifecycle | `CREATED`/`RUNNING`/`CANCEL_REQUESTED`/terminal tracked consistently. |
| Effective stop | Backend honors cooperative cancellation and timeouts. |
| Resource cleanup | Cursors, streams, temp files, permits, and registry freed. |
| Accurate timeout semantics | Timeouts never misread as rollback or pre-dispatch abort. |
| Safe write tools | Idempotency/reconciliation enforced; honest reporting on `UNKNOWN`. |
| Fault isolation | One non-cancellable Server never hangs the whole Host. |
| Observability | Traces/metrics track cancel requests, errors, cleanup, and `UNKNOWN`. |
| Testing | Unit, protocol integration, transport, and `ChatClient` end-to-end tests. |

## 24. Self-Check Questions

**1. Does clicking Stop in the `ChatClient` UI mean the MCP Server definitely stopped?**

No. The UI may only stop rendering. The Host must propagate cancellation to the MCP request and backend; even then, notifications do not guarantee instant stoppage.

**2. Does `notifications/cancelled` have a top-level `id`?**

No. It is a JSON-RPC notification. `params.requestId` references the earlier request to cancel, e.g., `tools/call id=42`.

**3. Is `requestId` in the cancel notification equal to `conversationId` or `modelToolCallId`?**

Not by default. It is the JSON-RPC request ID on that connection. Maintain an explicit mapping registry.

**4. If a tool call already returned success right before cancel arrived, what is the outcome?**

Preserve the verified success. Late cancellation does not undo completed responses or side effects.

**5. Does `CompletableFuture.cancel(true)` reliably interrupt threads and abort HTTP calls to an MCP Server?**

No. It mainly changes `CompletableFuture` state; wire cancellation explicitly into the transport/SDK and worker/backend.

**6. Does calling `Statement.cancel()` guarantee the database rolled back?**

No. Behavior varies by driver and transaction state; the query may already have finished or committed. Verify outcomes/transactions separately.

**7. When one user cancels a request, should you call `sharedMcpClient.close()`?**

Not while the connection serves other requests. Cancel the specific execution; close connections only per ownership/lifecycle rules.

**8. Is an HTTP socket disconnect automatically equivalent to `notifications/cancelled`?**

No. The Server may receive no notification and may not detect disconnects right away. Use framework hooks plus independent server-side deadlines.

**9. Does cancelling an MCP request automatically cancel a backend background job?**

Not automatically. Durable jobs need job IDs, dedicated status/cancel contracts, and authorization checks.

**10. When a write tool times out or cancels post-commit, what should the Host do?**

Mark outcome `UNKNOWN` until verified, reconcile via job/transaction IDs, never blindly retry, and never claim rollback.

**11. How do you avoid cancelling the wrong request when two MCP Servers both use RPC `id=42`?**

Key the registry by `connection/session + requestId` mapped to the Host's `toolExecutionId`.

**12. Why clean up listeners and registry entries inside `finally`?**

Because success, failure, cancellation, and timeout can all end a request. Skipping cleanup leaks references, permits, buffers, and memory.

**13. Is a successfully sent cancel notification enough to increment `backend_cancel_confirmed`?**

No. Confirm actual backend stoppage; measure cancel requested, notification attempted, and confirmed cancellation separately.

**14. Should full quota be refunded if a user cancels an export after the Server already did 90% of the work?**

Not by default. Quota settlement should reflect actual resource usage, not just UI cancel state.

**15. Does Reactor `timeout()` automatically cancel every blocking operation behind `ToolCallbackProvider`?**

Never assume so. Verify adapters, subscription cancellation, request handles, and backend cancel support.

**16. What if the model keeps trying to call tools after the user already cancelled?**

The Host admission/policy gate must reject new dispatches. Never delegate continuation decisions to the model or tool payloads.

---

**Remember:** **Cancellation is a signal, not proof of rollback.** In Spring AI MCP, wire the full chain: **UI/Host cancellation → stop model if supported → cancel individual tool executions → `notifications/cancelled` with exact `requestId`/connection → MCP Server/backend cooperative cancellation → resource cleanup → outcome verification**. Always distinguish `CANCEL_REQUESTED` from `CANCELLED`, `SUCCEEDED`, and `UNKNOWN`; clean up per-operation resources without closing shared clients needlessly. For write tools, a timeout or cancellation after sending **never proves the transaction did not execute**: rely on idempotency, state tracking, and reconciliation before answering the user or retrying.
