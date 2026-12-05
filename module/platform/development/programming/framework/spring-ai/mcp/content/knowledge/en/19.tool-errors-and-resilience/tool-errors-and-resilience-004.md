# Coordinating Timeouts Across Model, Client, Server, and Downstream Services

## 1. The Problem: One Question, Many Countdown Clocks

In the **SPRING_AI_MCP** module, Spring AI allows AI applications to access **tools**, **resources**, and **prompts** using the **Model Context Protocol (MCP)**. When integrating an MCP Client into Spring AI `ChatClient`, a single user request traverses the model, Host, MCP transport, MCP Server, and downstream services. **A timeout at one layer does not mean the entire workflow has stopped.**

Suppose a customer asks:

> "Check order DH-2048 and estimate the shipping fee."

A typical flow includes:

1. The Host receives the request and sends it to `ChatClient`.
2. The model proposes `shipping.quote(orderId="DH-2048")`.
3. Spring AI `ToolCallback` calls the MCP Client; the MCP Client sends `tools/call`.
4. The MCP Server authenticates and fetches order details from Orders Service.
5. The MCP Server calls Shipping API to compute the fee.
6. The MCP Server returns `CallToolResult`; the Host passes the result back to the model.
7. The model generates the final answer, and the Host returns it to the user.

If each team independently sets a **30-second** timeout, the total can far exceed 30 seconds: the model runs one turn, the MCP tool runs, and the model runs another turn. If the MCP Client stops waiting after 10 seconds while the Server allows the backend 60 seconds, the Server may continue holding threads/connections or finish the action after the Host has already reported failure.

Risks to prevent:

- **Poor user experience:** the user waits past the SLA even though no individual step exceeded its own timeout.
- **Resource waste:** the Server keeps processing expired work, tying up queues and connection pools.
- **Orchestration misdiagnosis:** model timeouts are mistaken for MCP errors or vice versa.
- **Duplicate side effects:** the Client retries `orders.cancel` or `payments.refund` even though the prior attempt committed.
- **Cross-session data leakage:** a late tool response gets associated with a different request or tenant.
- **Opaque observability:** every exception gets logged generically as `"tool timeout"`, hiding the true bottleneck.

This lesson belongs to the **Tool Error Handling and Resilience** chapter. After completing it, you should know how to allocate an **overall deadline**, configure intentional timeouts for the model, MCP Client, Server, and backend, handle cancellation/retry, classify errors, and test slow or dropped-connection scenarios.

**Principle:** not receiving a result on time **does not prove** the downstream action never occurred.

## 2. Distinguishing Timeout, Deadline, Cancellation, and Retry

| Term | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Timeout** | Maximum duration an operation is configured to wait. | Expiring does not prove the remote side stopped. |
| **Deadline** | Absolute wall-clock boundary by which all or part of a workflow must finish. | A Host deadline does not automatically propagate to the Server. |
| **Cancellation** | A signal requesting an in-flight request/task to stop. | Does not guarantee rollback of a committed transaction. |
| **Retry** | Issuing a new attempt after a failure per policy. | Not safe by default for write tools. |
| **Idempotency** | Repeating the same business request can be handled without duplicate side effects, per backend contract. | JSON-RPC `id` is not an idempotency key. |
| **Backoff** | Pause before retrying to avoid load spikes. | Backoff consumes the overall budget—it is not free time. |

### 2.1. Relative Timeout vs. Overall Deadline

If the Host starts a request at `t0` with a 30-second budget, the deadline is `t0 + 30s`. After 7 seconds of model analysis and 1 second of auth/orchestration, roughly 22 seconds remain; you must not grant another full 30 seconds to the MCP Client followed by 30 seconds for the final model turn.

A child task receives a time budget using the rule:

```text
childBudget = min(configuredChildMaximum,
                  remainingParentDeadline - reservedOverhead)
```

If `childBudget <= 0`, the application should stop cleanly or take an approved fallback—never launch work guaranteed to miss its deadline.

### 2.2. Connect Timeout, Read Timeout, and Overall Deadline

For HTTP, distinguish:

- **Connect timeout:** TCP/TLS handshake must finish within this limit.
- **Pool acquire timeout:** waiting for an available connection from the pool.
- **Response/read/idle timeout:** library-dependent; often measures silence between bytes rather than total request duration.
- **Overall request deadline:** cap on total elapsed time from start to completion.
- **Per-attempt timeout:** cap on a single attempt when retries are enabled.

A stream delivering bytes steadily may **never trip an idle timeout**, yet still blow past the overall deadline. Never assume an HTTP client's `responseTimeout` guarantees a total wall-clock cap for every request shape.

## 3. Timing Flow of Spring AI `ChatClient` and MCP

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as Host / ChatClient
    participant M as Model provider
    participant C as MCP Client
    participant S as MCP Server
    participant D as Downstream service
    U->>H: Request shipping quote
    Note over H,D: Host starts overall deadline
    H->>M: Model turn 1
    M-->>H: Propose shipping.quote
    H->>H: Recheck auth + remaining time
    H->>C: ToolCallback
    C->>S: tools/call
    S->>D: Orders/Shipping API
    D-->>S: Quote or error
    S-->>C: CallToolResult
    C-->>H: Tool result
    H->>M: Model turn 2 with tool result
    M-->>H: Answer
    H-->>U: Verified result
```

Each layer must be managed separately:

| Layer | Responsibility | Where to Enforce Limits? | On Expiration |
| --- | --- | --- | --- |
| **Overall Host** | Entire request/conversation turn. | Controller/orchestrator/API gateway. | End workflow; block new tasks, attempt to stop running work. |
| **Model** | Tool selection, final synthesis, streaming. | Model client/provider and Host. | Report provider/model timeout; never auto-replay write tools. |
| **MCP Client** | `initialize`, `tools/list`, `tools/call`. | MCP SDK, transport, Host gateway. | Stop waiting, clean up pending calls and cancel per SDK. |
| **MCP Server** | Tool handler, result normalization, authorization. | Server service layer, request context. | Stop cleanly, release resources, return error if channel remains open. |
| **Downstream** | HTTP/gRPC/database/queue. | Backend client, service policy. | Return error/unknown state and verify side effects. |
| **Infrastructure** | Reverse proxy, container, connection pool. | Deployment platform. | May sever streams/connections independently of business deadlines. |

`ChatClient` and **MCP Client** are not the same object. `ChatClient` talks to the model, whereas the MCP Client talks to the MCP Server; they can have **different timeout settings** and are typically owned by different libraries.

## 4. Designing End-to-End Deadlines Before Choosing Sub-Timeouts

A practical strategy:

1. **Define the user SLA:** e.g., interactive requests must finish within 30 seconds, including error replies.
2. **List all steps:** first model turn, auth, tool calls, final model turn, network, and output mapping.
3. **Reserve overhead:** serialization, queueing, logging, proxy hops, and final model synthesis.
4. **Recompute remaining budget before each step:** never re-grant full timeouts after each call.
5. **Give children tighter deadlines than parents:** prevent downstream from running longer than the Host waits on the Server.
6. **Define budget-exhausted branches:** decline starting a tool, use verified cache if allowed, or report unconfirmed status.
7. **Instrument every hop:** request ID, trace, elapsed, remaining, error type, attempt count, and side-effect status.

```mermaid
flowchart TD
    A[Host creates overall deadline] --> B[Model selects tool]
    B --> C[Measure elapsed time]
    C --> D{Enough budget for tool + final model?}
    D -->|No| X[Return insufficient time or safe fallback]
    D -->|Yes| E[Bound MCP Client tools/call]
    E --> F[Server bounds handler]
    F --> G[Downstream uses shorter deadline]
    G --> H{Valid result?}
    H -->|Yes| I[Final model turn with remaining budget]
    H -->|No| J[Classify error + cancellation/reconcile]
    I --> K[Return response]
    J --> K
```

**Note:** multiple tools may execute sequentially or in parallel. Sequentially, elapsed times add up. In parallel calls, wall-clock elapsed roughly equals the slowest branch plus overhead, yet all branches share the **overall deadline** and concurrency limits.

## 5. Example 30-Second Budget with One Tool

A hypothetical workflow:

| Phase | Max Budget | Function |
| --- | ---: | --- |
| Model turn 1 | 7 seconds | Propose tool name and arguments. |
| Entire tool phase | 12 seconds | Routing, MCP Client, MCP Server, downstream. |
| Model turn 2 | 7 seconds | Formulate reply from tool results. |
| Reserve | 4 seconds | Auth/queue/transport/serialization. |
| **Total** | **30 seconds** | Illustrative business threshold, not an SDK default. |

Inside the **12-second tool phase**, a nested breakdown might be:

```text
MCP Client hard timeout:        12 s
MCP Server execution deadline:  10 s
Downstream total timeout:        8 s
Remaining Server slack:         ~2 s
Remaining network/Host slack:   ~2 s
```

These limits are **nested**; do not add 12 + 10 + 8 to get 30 seconds.

If model turn 1 took 11 seconds instead of 7, the Host must recalculate. With 19 seconds left and reserving 7 seconds for the final model plus 2 seconds for overhead, the tool may use **at most 10 seconds**—not 12 seconds simply because that was the static config property.

If the model consumed almost the entire budget, the Host should **stop early** when insufficient realistic time remains. Never fabricate tool data to "meet the SLA".

### 5.1. Relationship Between Child and Parent Timeouts

You can apply the design rule of thumb:

```text
backendDeadline < serverExecutionDeadline
serverExecutionDeadline < clientToolsCallDeadline
clientToolsCallDeadline <= remainingHostBudgetForTool
```

This notation expresses a **typical target**, not a mandatory MCP protocol rule. For Servers using reverse requests (elicitation/sampling), slow networks, or special workloads, budget those steps explicitly. If a structured error cannot be returned before the Client times out, the Host must handle the missing-response case.

## 6. Model Timeouts: Multi-Turn, Streaming, and Tool Execution

### 6.1. The Model May Be Called Multiple Times Per Request

With Spring AI `ChatClient`, the model can:

1. Answer directly without calling tools.
2. Propose one or more tools.
3. Receive tool results and propose additional tools.
4. Synthesize the final answer after multiple rounds.

If each model turn has a 30-second timeout with unbounded loops, a single workflow can stretch for minutes.

The Host needs an **overall deadline**, **max model turns**, **max total tool calls**, and if retries exist, the total retry budget must also fit inside the deadline.

### 6.2. Streaming Does Not Eliminate the Overall Deadline

With streaming, configure:

- Provider connection timeout.
- Time-to-first-token/byte timeout.
- Maximum silence between frames/tokens if the SDK exposes an idle timeout.
- Hard deadline for the entire model turn.
- Hard deadline for the entire Host conversation turn.

A model can drip tokens steadily without tripping an idle timeout while still exceeding the total SLA. Conversely, a model may stall during initialization and get severed by a reverse proxy while the Host still has budget.

### 6.3. Timeouts Before vs. After a Tool Have Different Consequences

| Timeout Location | What Is Known | What Must Never Be Claimed |
| --- | --- | --- |
| Model turn 1 times out before tool call emitted. | No valid tool proposal within budget. | Never claim the backend was queried. |
| Model turn 2 times out after read-only tool succeeded. | Backend returned data, but model failed to summarize. | Never say the tool failed if traces show tool success. |
| Model turn 2 times out after write tool committed. | The tool may have mutated state. | **Never re-run the write tool** just to produce a reply. |
| Model proposes another tool when deadline is nearly spent. | Workflow lacks budget per policy. | Never grant a fresh full timeout as if it were a new request. |

For critical transactions, the Host may display the **structured backend result** directly even if model summarization failed, once permissions and state are verified.

## 7. MCP Client Timeouts: Handshake, Discovery, and Tool Calls

An MCP Client needs distinct limits by task group:

| Group | Methods / Tasks | Recommendation |
| --- | --- | --- |
| Initialization | Spawn STDIO or open HTTP transport, `initialize`, `notifications/initialized`. | Dedicated startup/handshake limit; if it fails, never mark READY. |
| Discovery | `tools/list`, `resources/list`, `prompts/list`, and pagination. | Total deadline across the whole crawl; do not reset timeout per page. |
| Execution | `tools/call`. | Budget per tool risk and remaining deadline. |
| Session management | Reconnect, session renewal, shutdown. | Bound cleanup; never replay write actions with unknown status. |

Example `tools/call` request:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "method": "tools/call",
  "params": {
    "name": "shipping.quote",
    "arguments": {
      "orderId": "DH-2048"
    }
  }
}
```

`id` is the **JSON-RPC request–response correlation ID**, not a deadline timestamp or idempotency key. If the Client times out and the `id=41` response arrives late, the SDK must clean up pending-request lifecycles properly; the Host must never attach that result to a newer request.

### 7.1. Client Giving Up Does Not Mean Server Stopped

When an `McpSyncClient` or async MCP Client times out, the Server may still be running. If the SDK and protocol version support cancellation, the Client can emit a best-effort cancel notification. If the connection dropped, the Server may **never receive** that signal.

Never re-invoke `initialize` on a READY connection just to "reset a timeout". If the session truly failed, reconnect/reinitialize per SDK lifecycle, verify new capabilities, and refresh the catalog only when appropriate.

### 7.2. Never Guess Timeout Property Names

Spring AI starter names, request timeout properties, HTTP transport options, sync/async APIs, and cancellation handling vary across releases. Inspect your exact **Spring AI BOM, MCP Java SDK, and transport**. A timeout property you assumed was active—but silently ignored by property binding—can leave requests unbounded.

## 8. MCP Server Timeouts: Handlers Must Respect the Parent Budget

A handler might execute:

```text
tools/call shipping.quote
    -> verify caller, tenant, and arguments
    -> Orders Service: fetch shipping address/region
    -> Shipping API: calculate fee
    -> normalize result and return CallToolResult
```

If the Server has a 10-second execution deadline, never configure **10 seconds for each sequential step**, because actual total time can exceed 20 seconds.

For example:

- Orders Service took 2 seconds.
- Server has 8 seconds left.
- Reserve ~1 second for validation/serialization/transport.
- Shipping API gets at most **7 seconds**, even if its default timeout is 15 seconds.

The Server must also account for **queue wait time**, not merely active handler runtime. If a request expires before acquiring a thread/semaphore, return a controlled timeout rather than consuming a worker needlessly.

### 8.1. Blocking vs. Async

An MCP Client timeout **does not automatically interrupt** a Java thread blocked inside a database or HTTP call. With async/reactive stacks, cancelling a subscription/future may propagate downstream, depending on the SDK/client.

Inspect:

- Thread pools, bounded queues, and connection pools.
- Deadlines at enqueue time and execution start time.
- Cancellation propagation to HTTP clients, DB drivers, or futures.
- Background tasks spawned from handlers.
- Cleanup when a request times out or the Client disconnects.
- The difference between **stopping waiting** and **rolling back committed side effects**.

A Server handling mutations must also re-check permissions and business state **right before committing**; timeouts do not replace authorization.

## 9. Downstream Timeouts: DNS, Connect, Response, Transaction

An MCP Server may call REST APIs, gRPC, databases, or queues. This layer requires both **local bounds** and alignment with the Server deadline.

| Limit | What to Manage |
| --- | --- |
| DNS/connect timeout | Never wait indefinitely to establish a connection. |
| Connection-pool acquisition | Never queue indefinitely waiting for a connection. |
| Response/read/idle timeout | Understand semantics: some libraries measure only idle gaps. |
| Total request deadline | Cap the entire request, not just a single I/O read. |
| Per-attempt timeout | Each attempt must be smaller than the remaining deadline. |
| Retry/backoff total | Total attempts, sleeps, and overhead must not exceed the Server deadline. |
| DB statement/transaction timeout | Bound queries/transactions per driver and service. |

### 9.1. Illustrative Reactor Netty Example

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;

HttpClient downstreamHttpClient = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(6));
```

This snippet configures only Reactor Netty's **connect timeout** and **response timeout**. It **does not automatically enforce an overall business deadline**, omits queueing/retries, and does not substitute for checking your Spring Boot / Reactor Netty version. When using `WebClient` or another HTTP client, verify the connector and actual configuration bindings.

### 9.2. A Database Timeout Does Not Mean the Whole Transaction Rolled Back

`Statement.setQueryTimeout`, transaction timeouts, or DB-side statement timeouts bound I/O, yet cannot guarantee aborting a distributed operation already committed in another service. If a backend finished a write and the network timed out before the Server received the response, the task state is **indeterminate**, not guaranteed failed.

## 10. Transport Specifics: STDIO and Streamable HTTP

### 10.1. STDIO

For child-process MCP Servers, separate:

- Startup/spawn timeout and executable path.
- `initialize` timeout and protocol version compatibility.
- Per-request `tools/call` timeout.
- EOF/process crash and failing pending requests.
- Process shutdown/cleanup timeout.

**MCP Server stdout must be reserved exclusively for MCP protocol messages.** Logs or banners written to stdout corrupt JSON-RPC parsing and are sometimes misdiagnosed as timeouts. Redirect diagnostic logs to stderr.

### 10.2. Streamable HTTP

For HTTP, verify:

- HTTPS, TLS, DNS, proxy, and connect timeouts.
- Client/proxy request timeouts and idle timeouts.
- Streaming responses and keeping connections alive when needed.
- `Mcp-Session-Id` if Server-issued; session expiry per supported mode.
- `MCP-Protocol-Version` in versions requiring that header.
- Reconnect/reinitialize and tool state when old sessions expire.

`Mcp-Session-Id` is **not a credential** and not a timer. An open HTTP connection does not prove a tool finished; HTTP 200 does not replace validating a valid MCP response.

Avoid setting a **very short idle timeout** across every Streamable HTTP exchange if the Server is awaiting a valid reverse request; equally, never omit an overall task deadline just because the transport supports streaming.

## 11. Deadline Propagation: Recompute Budget Before Every Hop

Never hand a static 30-second timeout from the Host to each library assuming they will share one deadline. **Elapsed time cannot be re-granted.**

An application formula:

```text
remaining = max(0, parentDeadline - now)
childTimeout = min(childConfiguredMax, remaining - safetyReserve)

if childTimeout <= 0:
    failEarly("NOT_ENOUGH_TIME")
else:
    invokeChild(childTimeout)
```

When the model spends more budget than planned, the Host can shrink the MCP tool timeout or skip calling the tool to preserve budget for the final SLA response. For workflows needing only raw machine data (no second model synthesis), the final model reserve can be 0. **Budgets depend on the actual workflow.**

### 11.1. Use a Monotonic Clock Within the Same Process

Measure elapsed time using `System.nanoTime()` or an equivalent monotonic clock to avoid wall-clock jumps. An `Instant` deadline is useful for logging and cross-service messages, yet two machines can have **clock skew**, so never treat an external timestamp as absolute local truth.

When forwarding remaining budget across internal HTTP services, you can use a **custom application header** carrying remaining milliseconds clamped against a server-side max; authenticate the source and guard against negative or oversized values. This is an **application-designed mechanism**, not a standard field required by MCP on every `tools/call`.

### 11.2. Never Accept Privileged Deadlines Inside Model Tool Arguments

A model could propose:

```json
{
  "name": "shipping.quote",
  "arguments": {
    "orderId": "DH-2048",
    "timeoutSeconds": 3600
  }
}
```

If `inputSchema` does not declare `timeoutSeconds`, the Server must reject or strip it per contract; even if the schema supports such a business parameter, it **must never extend the Server's safety timeout**. True deadlines must be enforced by the Host/Server via trusted context, not filled in by the model.

### 11.3. Deadlines Shrink While Queued

A request created with 12 seconds remaining might wait 6 seconds for a semaphore. Once a worker actually starts, only 6 seconds remain. The Server must recompute remaining time right **after leaving the queue**.

Never design around "capturing initial timeout when creating a future and starting the countdown only once a thread runs" if the SLA is measured from when the user submitted the query.

## 12. Java 17: A Testable Time-Budget Utility

This is an **application-defined class**, not a standard Spring AI or MCP Java SDK class. It tracks local budgets via a monotonic ticker and enables deterministic unit tests without real sleeps.

```java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.TimeoutException;
import java.util.function.LongSupplier;

public final class DeadlineBudget {

    private final LongSupplier ticker;
    private final long startedNanos;
    private final long totalNanos;

    public DeadlineBudget(Duration total, LongSupplier ticker) {
        Objects.requireNonNull(total, "total");
        this.ticker = Objects.requireNonNull(ticker, "ticker");

        if (total.isNegative() || total.isZero()) {
            throw new IllegalArgumentException("Deadline must be positive");
        }

        // Typical requests last seconds/minutes; validate bounds
        // to avoid Duration.toNanos() overflow on huge durations.
        this.totalNanos = total.toNanos();
        this.startedNanos = ticker.getAsLong();
    }

    public static DeadlineBudget start(Duration total) {
        return new DeadlineBudget(total, System::nanoTime);
    }

    public Duration remaining() {
        long elapsedNanos =
                Math.max(0L, ticker.getAsLong() - startedNanos);
        long remainingNanos =
                Math.max(0L, totalNanos - elapsedNanos);
        return Duration.ofNanos(remainingNanos);
    }

    public Duration childTimeout(
            Duration configuredMax,
            Duration reserveAfterChild) throws TimeoutException {

        Objects.requireNonNull(configuredMax, "configuredMax");
        Objects.requireNonNull(reserveAfterChild, "reserveAfterChild");

        if (configuredMax.isZero() || configuredMax.isNegative()
                || reserveAfterChild.isNegative()) {
            throw new IllegalArgumentException("Invalid bounds");
        }

        Duration available = remaining().minus(reserveAfterChild);
        if (available.isZero() || available.isNegative()) {
            throw new TimeoutException("Insufficient remaining budget");
        }

        return configuredMax.compareTo(available) <= 0
                ? configuredMax
                : available;
    }
}
```

**Caveats:** this code targets short requests, assumes a monotonic clock that never moves backward, and assumes durations will not overflow `long` nanosecond subtraction; validate input ranges for production. Never pass raw `System.nanoTime()` values from machine A to machine B.

### 12.1. Budget Usage Example

```text
budget = DeadlineBudget.start(30 seconds)

firstModelTimeout = budget.childTimeout(
    configuredMax=7s,
    reserveAfterChild=16s
)
toolChoice = callModel(firstModelTimeout)

toolTimeout = budget.childTimeout(
    configuredMax=12s,
    reserveAfterChild=9s
)
toolResult = callMcpTool(toolChoice, toolTimeout)

finalModelTimeout = budget.childTimeout(
    configuredMax=7s,
    reserveAfterChild=2s
)
answer = callModelWithToolResult(toolResult, finalModelTimeout)
```

This is **pseudocode**, not actual `ChatClient` or MCP Java SDK method names. A real application must wire each `Duration` into the configuration or request timeouts actually enforced by your **model client and MCP SDK versions**. Merely passing a `Duration` into a custom method without binding it to I/O will **have no effect**.

### 12.2. Unit Testing with a Fake Ticker

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

class DeadlineBudgetExample {

    void demonstrate() throws Exception {
        AtomicLong fakeNanos = new AtomicLong(0L);
        DeadlineBudget budget = new DeadlineBudget(
                Duration.ofSeconds(30),
                fakeNanos::get);

        Duration first = budget.childTimeout(
                Duration.ofSeconds(12), Duration.ofSeconds(9));
        // first == 12 s (30 - 9 > 12)

        fakeNanos.set(Duration.ofSeconds(22).toNanos());
        Duration second = budget.childTimeout(
                Duration.ofSeconds(12), Duration.ofSeconds(3));
        // second == 5 s (remaining 8 - reserve 3)

        fakeNanos.set(Duration.ofSeconds(29).toNanos());
        // budget.childTimeout(12s, 3s) -> TimeoutException
    }
}
```

This is illustrative, not a complete JUnit test. Production tests should assert `first`, `second`, the exception, and boundary cases at 0 and 30 seconds. Even with clock-verified budgets, **integration tests** are still necessary to prove transports and model clients enforce timeouts in practice.

## 13. Cancellation: Stopping Waiting Does Not Mean Stopping Execution

### 13.1. Cancellation in MCP

In MCP versions that support it, one side can send a notification to cancel an in-flight request:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 41,
    "reason": "Host deadline exceeded"
  }
}
```

Here `requestId=41` is the ID of the MCP request to cancel. A notification is not a `CallToolResult` response, and there is no guarantee the Server stops processing immediately upon receipt.

A sound sequence:

1. Host records the timeout reason or user abort.
2. MCP Client cancels the pending wait/stream using the SDK API.
3. When supported by SDK/transport, send the appropriate cancellation notification to the MCP Server.
4. Server attempts to cancel cancellable subtasks and free resources.
5. Host handles late/missing responses without correlating them to another request.
6. For side-effecting actions, verify true state; **never treat cancellation as rollback**.

Do not confuse `notifications/cancelled` with `action:"cancel"` inside an `elicitation/create` response when elicitation is supported; those are **two completely different contracts**.

### 13.2. Cancellation Signals Are Best Effort

```mermaid
sequenceDiagram
    autonumber
    participant H as Host
    participant C as MCP Client
    participant S as MCP Server
    participant D as Backend
    H->>C: Tool call with deadline
    C->>S: tools/call id=41
    S->>D: Call downstream service
    Note over H,D: Host expires or user aborts
    H-->>C: Cancel workflow
    C-->>S: notifications/cancelled if supported
    S-->>D: Best-effort cancel downstream
    D-->>S: May have partially committed
    S-->>C: Late result or no response
    C-->>H: Never claim backend rolled back
```

If the network dropped, the cancel notification may never reach the Server. If the backend does not support cancellation, it may run until its own timeout expires. If a transaction already committed, cancelling a client-side future **does not undo the transaction**.

### 13.3. Late Responses

After the Client times out, a response with the same `id` may arrive later. The SDK/Host must:

- Never apply late results to a different request.
- Never leak data across users or tenants.
- Never falsely state the operation never ran.
- Record the correlation ID and known state.
- For write transactions, run **reconciliation** to verify actual state.

## 14. Retry and Idempotency: The Most Dangerous Area During Tool Timeouts

### 14.1. Not All Tools Retry Alike

| Tool Category | Examples | Retry After Timeout? |
| --- | --- | --- |
| Read with no side effects | `catalog.search`. | May do bounded retries on transient faults while budget remains. |
| Sensitive read | `orders.lookup`. | May retry if caller stays authorized and without overloading. |
| Computation with service cost | `shipping.quote`. | Check downstream contract/pricing/quota before retrying. |
| State mutation | `orders.cancel`, `tickets.update`. | Never blindly retry when outcome is unknown. |
| Monetary transaction | `payments.refund`. | Retry only with verified idempotency/state per backend contract. |
| External dispatch | `email.send`, `webhook.publish`. | Requires deduplication/idempotency to avoid duplicate sends. |

A `403`, missing required argument, invalid JSON Schema, missing method, or policy denial is **not a transient error** to retry with the same payload.

### 14.2. Total Retry Time Still Belongs to the Parent Deadline

```text
sum(attempt_elapsed)
+ sum(backoff_elapsed)
+ queue/network/serialization overhead
<= remainingParentDeadline
```

For example, if the Client retries 3 times and the Server also retries Shipping API 3 times, one Host request can trigger **9 downstream calls** if both layers exhaust 3 attempts. With additional retry layers, call counts multiply further. Enforce a **controlled retry budget** and total attempt limits across layers.

Pseudocode for read-only tools only:

```text
function callReadOnlyToolWithRetry(tool, budget):
    attempt = 0

    while attempt < MAX_ATTEMPTS:
        remaining = budget.remaining()
        if remaining <= MINIMUM_USEFUL_TIME:
            return DEADLINE_EXHAUSTED

        attempt += 1

        try:
            return callTool(
                tool,
                timeout=min(PER_ATTEMPT_MAX, remaining)
            )
        catch knownTransientTransportError:
            if attempt == MAX_ATTEMPTS:
                return RETRIES_EXHAUSTED

            delay = exponentialBackoffWithJitter(attempt)
            if delay >= budget.remaining():
                return DEADLINE_EXHAUSTED

            cancellableSleep(delay)
```

Never retry if the exception indicates **bad input or denied permissions**, and never assume arbitrary exceptions are transient.

### 14.3. Idempotency for Write Operations

```text
operationId: "op-42"
action: "orders.cancel"
orderId: "DH-2048"
caller: authenticatedPrincipal
```

When a backend supports an idempotency contract, it stores outcomes keyed by `operationId` bound to caller/action/target. Repeated requests with the same operation ID return the recorded outcome or avoid duplicate side effects.

**Important:**

- JSON-RPC `id` is **not** an operation ID.
- Never use a model-generated ID to prove authorization or uniqueness.
- If the first call committed and the response was lost, the Host should inspect `operationId` / business state before deciding to retry.
- If the Server/backend **lacks** idempotency support, a write-tool timeout must be marked **UNKNOWN**, never assumed FAILED.

### 14.4. Timeouts and "Unknown Outcomes"

```mermaid
flowchart TD
    A[Host calls write tool] --> B{Authoritative response?}
    B -->|Success| C[Record success]
    B -->|Deterministic error, pre-side-effect| D[Report exact error]
    B -->|None, timeout/disconnect| E[State UNKNOWN]
    E --> F[Query status by operation ID / backend]
    F --> G{Backend confirms?}
    G -->|Committed| C
    G -->|Not committed & safe to retry| H[Controlled retry with idempotency]
    G -->|Indeterminate| I[Do not auto-retry; require verification]
```

Never claim `"timeout = transaction did not happen"`, especially for money, emails, or order state transitions.

## 15. Distinct Error Surfaces: Provider, MCP, Tool, and Downstream

| Surface | Indicator | Recommended Classification |
| --- | --- | --- |
| Model/provider | Model fails to emit tool proposal or reply on time. | `MODEL_TIMEOUT`; not necessarily an MCP error. |
| Host overall deadline | Entire request budget expired. | `WORKFLOW_DEADLINE`; side effects may have occurred. |
| MCP Client `tools/call` | No response before limit. | `MCP_REQUEST_TIMEOUT`; Server may still be running. |
| JSON-RPC error | Bad method/params, dispatch failed. | `MCP_PROTOCOL_ERROR` or specific code. |
| MCP `CallToolResult.isError=true` | Handler returned error inside `result`. | `TOOL_EXECUTION_ERROR`; not a transport error. |
| HTTP auth | `401` or `403`. | `AUTH_ERROR`; never retry to bypass permissions. |
| HTTP/STDIO transport | EOF/process exit/session expired/TLS error. | `TRANSPORT_ERROR`; outcome may be unknown. |
| Downstream timeout | Shipping API/database timed out. | `DOWNSTREAM_TIMEOUT`; Server may map to a tool error. |
| Cancellation | Stop requested. | `CANCEL_REQUESTED`; does not prove rollback. |

Names such as `MODEL_TIMEOUT` are **illustrative internal conventions**, not standard MCP or Spring AI fields.

### 15.1. Example: Server Returning a Tool Error

If Shipping API times out while the MCP Server still has time to respond:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "SHIPPING_API_TIMEOUT: Unable to calculate shipping fee right now."
      }
    ],
    "isError": true
  }
}
```

`CallToolResult.isError=true` is a **tool execution error**. If the network dropped, the Client might **receive no `CallToolResult` at all**. Never force every timeout into `isError=true` or treat the string `SHIPPING_API_TIMEOUT` as a standard MCP error code.

### 15.2. Preventing Model Tool-Call Loops

After a tool error, the model may propose calling the same tool again. Without Host guardrails, repeated model + tool rounds can cause overload loops.

Enforce in code:

- Maximum model/tool rounds per request.
- Maximum calls per tool (by error type and side effects).
- Overall deadline and remaining budget checks.
- No retrying write tools with unknown outcomes.
- Target/caller/tenant remain valid before the next call.
- Distinction between retryable and deterministic failures.

## 16. Spring AI Design: Binding Budgets to Gateways and Callbacks

### 16.1. Layer Layout

```text
RequestController
  -> authenticate and initialize DeadlineBudget

ChatOrchestrator
  -> model call 1 with remaining budget
  -> bound max model/tool rounds
  -> final model call with remaining budget

ApprovedToolCallback / McpToolGateway
  -> validate tool/schema and current permissions
  -> compute per-tool timeout from budget
  -> apply timeout to MCP SDK/transport
  -> classify tool result, timeout, transport errors

MCP Server ToolHandler
  -> verify caller, tenant, business state
  -> bound handler/queue duration
  -> call downstream with tighter timeout

DownstreamGateway
  -> connect/response/total deadline
  -> conditional retries and idempotency as needed
```

If Spring AI uses automatic `ToolCallback` execution, verify that **permission checks and deadlines are genuinely enforced right before execution**. A timeout on the model client does not automatically stop a long-running callback or stop the Server from committing writes.

### 16.2. Example Spring AI MCP Client Configuration

In certain Spring AI releases, a project may include the starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

Illustrative STDIO configuration:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            shipping:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/shipping-server.jar"
```

**Note:** Spring AI BOMs, MCP Java SDKs, `ToolCallbackProvider` autoconfiguration, HTTP transports, and timeout property names **vary across releases**. Never invent a YAML key like `timeout: 12s` and assume it governs the model, Client, Server, and backend together.

### 16.3. Clear-Deadline Java Façade Without Assuming SDK APIs

```java
import java.time.Duration;
import java.util.Objects;

// Application-owned interface; MCP SDK does not provide a quote() method.
interface ShippingMcpGateway {
    ShippingQuote quote(
            String trustedCallerId,
            String orderId,
            Duration requestTimeout) throws Exception;
}

record ShippingQuote(String orderId, long feeMinorUnits) {
}

final class ShippingQuoteUseCase {

    private final ShippingMcpGateway gateway;

    ShippingQuoteUseCase(ShippingMcpGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    ShippingQuote run(
            String callerId,
            String orderId,
            DeadlineBudget budget) throws Exception {

        if (callerId == null || callerId.isBlank()
                || orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing caller/orderId");
        }

        Duration timeout = budget.childTimeout(
                Duration.ofSeconds(12),
                Duration.ofSeconds(9));

        // Implementation must apply the real timeout to MCP SDK/transport.
        // Passing Duration into an interface alone does not stop I/O.
        return gateway.quote(callerId, orderId, timeout);
    }
}
```

This is an **architectural pattern**, not a complete program. The `ShippingMcpGateway` adapter must use an initialized MCP Client, invoke `tools/call shipping.quote`, inspect `CallToolResult` and permissions, apply actual SDK timeouts, propagate cancellation when supported, and classify errors.

Never send a model-populated `callerId` string to prove identity. Identity must come from a trusted security context, and the MCP Server must authorize independently.

## 17. Operations: Per-Hop Traces and Metrics

If every failure is logged simply as `"MCP timeout"`, engineers cannot tell whether to tune the model provider, HTTP proxy, or database. Track:

| Field / Metric | Purpose |
| --- | --- |
| `workflow.total_duration` | Elapsed from Host receipt to completion. |
| `model.first.duration` | Model tool selection turn. |
| `model.final.duration` | Model synthesis after tool results. |
| `tool.callback.queue_duration` | Time waiting for worker/semaphore. |
| `mcp.client.tools_call_duration` | Time from sending `tools/call` to response/error. |
| `mcp.server.handler_duration` | Server handler runtime. |
| `downstream.connect_duration` | Time establishing connection to downstream API. |
| `downstream.total_duration` | Total downstream time across attempts. |
| `deadline.remaining_at_tool_start` | Budget left when tool begins. |
| `retry.attempt_count` | Distinguishes initial attempt from retries. |
| `cancellation.requested` | Whether cancellation was requested (not proof of rollback). |
| `tool.outcome` | Success, tool error, protocol/transport error, timeout, unknown. |

Preserve correlation IDs, `configuredServerId`, tool name, and connection epoch; JSON-RPC `id` does not replace an operation ID or end-to-end trace ID.

### 17.1. A Diagnostic Timeline

```text
SLA: 30 seconds
 0.0 -  4.0s : model proposes shipping.quote
 4.0 -  4.5s : auth + callback queue
 4.5 - 13.5s : MCP tool call
    5.0 -  5.5s : Server validate
    5.5 - 13.0s : Shipping API
   13.0 - 13.5s : Server returns response
13.5 - 18.0s : model synthesizes answer
18.0s        : Host responds to user
```

The workflow finishes in 18 seconds, leaving ~12 seconds before the overall deadline. Never derive static timeout thresholds from a single 18-second run; evaluate percentiles, load conditions, network jitter, and retry budgets.

### 17.2. Logs Must Never Leak Data

Never log Bearer tokens, MCP session IDs, personal info inside tool arguments, or full prompts/tool outputs in public logs. Log normalized error codes, Host-configured Server names, tool names, durations, attempt counts, and controlled correlation IDs.

## 18. Resilience Beyond Timeouts: Bulkheads and Backpressure

A Server handling 1,000 concurrent requests can still collapse even if every request times out on schedule. Combine:

1. **Concurrency limits:** cap simultaneous tool calls per Server/tenant.
2. **Bulkheads:** isolate thread/connection pools for critical backends.
3. **Bounded queues:** prevent requests from queuing indefinitely only to expire upon reaching a worker.
4. **Circuit breakers:** temporarily shed calls to repeatedly failing backends with controlled recovery.
5. **Backoff with jitter:** dampen retry storms.
6. **Retry budgets:** prevent uncoordinated multi-layer retries across Client and Server.
7. **Rate limits:** stop models/users from flooding calls.
8. **Load shedding:** reject early when completion before the deadline is impossible.
9. **Scoped/TTL caches:** fall back only to verified, still-authorized cached results.
10. **Cleanup:** close streams/processes/futures or release semaphores upon cancellation.

An open circuit breaker is a **backend availability failure**, not a permission error; classify it accurately so user messages stay clear.

## 19. Timeout and Resilience Test Matrix

You can test protocol and budget logic using a **mock MCP Client + Server** without a live LLM, then test callbacks/Host with a mock model, and finally run targeted end-to-end tests.

| Test Case | Scenario | Expected |
| --- | --- | --- |
| Model turn 1 timeout | Provider fails to propose tool on time. | Never fabricate tool result; never invoke `tools/call`. |
| Model turn 2 timeout | Tool succeeded, model stalls summarizing. | Never replay write tool; preserve verified backend state. |
| Overall deadline exhausted | Sequential steps exceed SLA. | Clean termination; never grant unbounded extra timeouts. |
| MCP initialize timeout | Server fails handshake on time. | Client not READY; tools unavailable. |
| Paginated catalog | `tools/list` spans multiple cursors. | Total budget caps crawl; never publish half a catalog. |
| MCP Client tool timeout | Server fails to respond in time. | Appropriate unknown/timeout outcome; cancel attempted if supported. |
| Server deadline shorter than Client | Downstream slow; Server still has time left. | Server returns structured tool error. |
| Downstream connect timeout | Shipping API unreachable. | Does not hang indefinitely. |
| Downstream read timeout | API sends no response. | Never fabricate shipping fee. |
| HTTP session expired | Old session invalid. | Reconnect/reinitialize; never replay uncertain writes. |
| STDIO process crash | Process exits mid-`tools/call`. | Pending requests fail; resources cleaned up. |
| Proxy idle timeout | Stream silent too long. | Distinguish proxy idle timeout from total deadline. |
| Prolonged streaming | Model still streaming tokens past 30s. | Overall deadline still enforced. |
| Read tool cancellation | Host requests stop. | Best-effort propagation and cleanup. |
| Post-commit cancellation | Backend committed before cancel arrived. | Never claims rollback; reconciles state. |
| Late response | Result arrives after Client timeout. | Never attached to wrong request/tenant. |
| Transient read retry | First attempt network error, second succeeds. | Respects backoff, max attempts, and shared deadline. |
| Permission failure | HTTP 403. | Never retries to bypass authorization. |
| Schema failure | Missing required argument. | Stops; never repeats futile calls. |
| Write tool without idempotency | Timeout after sending request. | Never blindly retries; marks `UNKNOWN`. |
| Write tool with idempotency | Retried with same operation ID. | Zero duplicate transactions. |
| Sequential tools | Model calls tools back to back. | Remaining time subtracted before each tool. |
| Parallel tools | One fast, one slow. | Enforces overall deadline; partial handling per policy. |
| Model tool loop | Mock model keeps proposing same tool. | Host stops via max iterations / max tool calls. |
| Queue saturation | Unable to acquire worker/connection. | Bounded queue and load shedding. |
| Revoked permissions while queued | Request queued long before write. | Server rechecks right before commit. |
| Multi-tenant | Late response for A arrives while B runs. | Zero state/response leakage to B. |
| Audit | Timeouts and retries log sensitive payloads. | Logs safe metadata only. |

### 19.1. Testing Deadlines Without Real Sleeps

```text
given totalBudget = 30s
and fakeClock shows elapsed = 22s

when childTimeout(configuredMax=12s, reserve=3s)
then chosenTimeout == 5s

when fakeClock shows elapsed = 29s
and childTimeout(configuredMax=12s, reserve=3s)
then TimeoutException is thrown
```

### 19.2. Most Critical Test for Side Effects

```text
given backend accepts operationId "op-42"
and orders.cancel commits before the network response is lost

when MCPClient reports timeout
and Host reconciles operation "op-42"

then order is cancelled exactly once
and Host does not blindly replay the operation
and user is not told cancellation definitely failed
```

Even when the backend lacks idempotency, tests must prove **the Host never blindly retries**. When a mutation committed yet the final model turn timed out, the Host should display the verified backend status or truthfully explain that final summarization did not finish.

## 20. Scenario Exercises

### Exercise 1. 25-Second Budget

A workflow allocates 6s for the first model turn, 12s for the MCP tool, 6s for the final model turn, and 1s reserve. The first model turn takes 9s. Recompute remaining time and determine the maximum budget available to the tool while preserving the 6s final turn and 1s reserve. Why must the tool not still be given 12s unconditionally?

**Guidance:** 25 - 9 - 6 - 1 = 9 seconds maximum for the tool before accounting for new overhead.

### Exercise 2. 5-Second Client, 60-Second Backend

The MCP Client times out after 5 seconds, yet the Server sets Shipping API's timeout to 60 seconds with no server-side deadline. Analyze the impact on workers, quotas, and UX. Propose appropriate deadline relationships across Client, Server, and downstream.

### Exercise 3. HTTP Response Timeout Is Not an Overall Deadline

A team sets `responseTimeout=5s` and claims every request is guaranteed to finish in 5 seconds. Analyze streaming, pool acquisition, retries, redirects, and queueing.

### Exercise 4. Final Model Turn Times Out After Refund

`payments.refund` returned success, yet the model timed out summarizing the answer. The Host restarts from scratch with the same prompt. Why is this dangerous? What tool outcome, transaction ID, and response handling are needed?

### Exercise 5. Cancellation After Commit

The Host sends `notifications/cancelled` for `tools/call id=41`. The backend already committed before the Server received the notification. Does cancellation automatically roll back? What should the Client do with a late response and the transaction state?

### Exercise 6. Multiple Parallel Tools

`catalog.search` finishes in 2 seconds; `shipping.quote` times out after 10 seconds. Can the Host return partial results? How do you avoid turning `"no shipping quote"` into a fee of 0?

### Exercise 7. Retry Storm

The Host retries `tools/call` 3 times; on each attempt, the MCP Server retries Shipping API 3 times. In the worst case, how many downstream attempts occur? Outline a unified retry budget and backoff strategy.

**Guidance:** up to 3 × 3 = 9 downstream calls, excluding any additional retry layers.

### Exercise 8. Schema Errors Must Not Be Retried

The model sends `shipping.quote` missing `orderId`. The Host treats every error as transient and resends the exact same arguments 5 times. Distinguish deterministic vs. transient errors and propose where to validate before calling MCP.

### Exercise 9. HTTP Proxy Severs the Stream

MCP Streamable HTTP uses response streaming; a reverse proxy drops the connection due to idle timeout. Which traces distinguish a proxy idle timeout from a Client request timeout and a Server handler deadline?

### Exercise 10. Permissions Revoked While Queued

An `orders.cancel` request sits in a queue for 8 seconds. Before it runs, the caller's `orders:cancel` scope is revoked. Budget remains, and the Server is about to commit. Do timeouts solve authorization? Where must permissions be re-checked?

## 21. Summary

**Coordinating timeouts across the model, MCP Client, MCP Server, and downstream services must start with an end-to-end deadline.** Each hop must know its remaining budget and reserve time for downstream stages. In sequential flows, normally keep **downstream deadlines shorter than the Server execution deadline, and Server deadlines shorter than the MCP Client `tools/call` deadline**, while fitting the whole tool phase within the Host deadline.

Distinguishing failure surfaces is essential: a provider timeout is not an MCP Client timeout; `CallToolResult.isError=true` is not a JSON-RPC `error` or an HTTP/STDIO disconnect. **A Client timeout does not prove the Server stopped; cancellation is best effort; a timeout after a write action does not prove the transaction failed to commit.** Retries must be bounded by deadlines and tool semantics, and write actions require idempotency/reconciliation.

A reliable Spring AI + MCP system bounds model/tool rounds, queues, concurrency, and retries; enforces authorization before execution; records per-hop telemetry; and validates behavior with fault-injection tests. Always check the timeout properties and APIs for your **exact Spring AI / MCP Java SDK release, transport, and sync/async mode**. Success is not merely answering fast on sunny days—it is **failing at the right layer, never reporting false success, and never causing duplicate side effects when connections drop**.
