# Designing Graceful Shutdown and Handling Active Connections

## 1. Context: Stopping an Application Does Not Mean Stopping Work

In the **SPRING_AI_MCP** module, Spring AI connects AI applications to the **Model Context Protocol (MCP)** to access **tools, resources, and prompts** via a unified contract. A Host typically uses `ChatClient` so the model selects tools, runs MCP Clients targeting multiple Servers, and may itself host an MCP Server using **STDIO** or **Streamable HTTP**.

In production operations, an application does not run forever in a single process: it gets upgraded, scaled down, rolling-restarted, reconfigured, stripped of rotated certificates, or evicted by the platform. At that exact moment, MCP connections and business requests may still be active.

For instance, right as a pod is scheduled for replacement:

1. User A is asking about an order status; the model just proposed `orders.lookup`.
2. User B just confirmed an order cancellation; the Host sent `tools/call orders.cancel`.
3. Another MCP Client is reading page two of `tools/list`.
4. The MCP Server is calling the Payments API and awaiting a response.
5. A Streamable HTTP session remains open for messages or streaming.
6. An STDIO MCP Server is still running as a child process of the application.

If the Host immediately closes the HTTP client and kills processes, users may hit timeouts even though the backend **already committed** the cancellation. If the Server stops accepting requests while the Client keeps routing new callbacks to the old connection, a wave of errors erupts. If you enable only web-server graceful shutdown without halting `ToolCallback` executions and background threads, the process can keep holding resources after inbound HTTP requests stop.

This lesson belongs to the **Deployment, Operations, and Upgrades** chapter and dives deep into **graceful shutdown**—a coordinated, time-bounded shutdown sequence that protects in-flight work and releases resources without unintended side effects.

After this lesson, you should be able to:

- Identify who owns the Host, MCP Client, MCP Server, STDIO processes, HTTP sessions, and backend requests.
- Design the sequence **quiesce → drain → cancel/reconcile → close → verify**.
- Block new tool calls using a synchronized **execution gate** tied to shutdown state.
- Handle read vs. write `tools/call` requests under distinct policies, including dropped responses.
- Configure Spring Boot and runtime environments without confusing web-server graceful shutdown with MCP shutdown.
- Distinguish **Streamable HTTP session termination** from HTTP transport close and **STDIO process termination**.
- Design Kubernetes rolling updates, readiness, termination grace, and shutdown fault tests.
- Test race conditions, late responses, reconnections, and zero resource leaks.

**Core principle:** **A client timing out or closing a connection does not prove Server-side work never ran; graceful shutdown must govern admission of new work, active in-flight work, and underlying business state.**

## 2. Distinct Lifecycle Objects in Spring AI + MCP

You cannot write one `shutdownEverything()` method and assume every component closes the same way.

| Object | Typical Owner | Nature | Shutdown Considerations |
| --- | --- | --- | --- |
| **End-user HTTP request** | Spring Boot Host/web server. | Product request with its own deadline. | May be mid-model call or mid-tool call when `SIGTERM` arrives. |
| **Spring AI `ChatClient` / model workflow** | Host/application. | Coordinates conversations across model turns and tools. | Must not start new tool rounds once Host quiesces; finish or report safe status. |
| **MCP Client connection** | Host or MCP client manager. | Connection to one Server holding negotiated version/capabilities. | Close per SDK after all callbacks using it have stopped. |
| **MCP Client catalog** | Host/registry. | Snapshot of discovered tools/resources/prompts. | Stop refreshes and block stale callbacks once connection epoch is invalid. |
| **STDIO Server process** | Host-spawned or externally managed. | OS process plus `stdin`/`stdout`/`stderr` streams. | Terminate/kill only processes actually owned by the application. |
| **Streamable HTTP connection** | HTTP transport/client, possibly via proxy/pool. | Physical connection or stream. | Closing the TCP socket does not necessarily terminate the MCP session. |
| **MCP session** | MCP Server in stateful session mode. | Session state optionally identified by `Mcp-Session-Id`. | Terminated per protocol/SDK and Server support; never assume `DELETE` always succeeds. |
| **MCP Server handler** | MCP Server. | Executes a JSON-RPC `tools/call`. | May keep running after Client gives up; needs deadlines, cancellation, and cleanup. |
| **Downstream transaction** | Orders/Payments/Database service. | Business mutation, potentially side-effecting. | Never rolls back automatically when MCP transport closes; needs idempotency/reconciliation. |

### 2.1. Resource Ownership Dictates Who May Stop What

A Host may connect to a shared internal MCP Server used by multiple applications. **Closing Host A's MCP Client must never stop the shared Server**, because Host B still relies on it.

Conversely, if the Host spawns a dedicated STDIO process and owns its full lifecycle, closing the Client may require requesting process exit, waiting within a bounded timeout, and forcefully terminating **only that owned child process** if necessary.

Document an explicit **ownership map** before deployment:

```text
Host A
  ├── MCP Client: orders-http       -> Standalone Server; process NOT owned
  ├── MCP Client: knowledge-http    -> Shared Server; process NOT owned
  └── MCP Client: local-file-stdio  -> Process spawned and owned by Host A

Host B
  └── MCP Client: orders-http       -> Same Server as Host A
```

When Host A shuts down, only Clients, sessions, and processes owned by Host A should be cleaned up. Shared Servers must keep serving Host B uninterrupted.

## 3. Goals of Graceful Shutdown and What It Does Not Promise

**Graceful shutdown** does not guarantee every piece of work will finish. It is a **bounded, orderly attempt to wind down**, report outcomes truthfully, and release resources.

| Goal | Guaranteed at the Host? | Additional Layers Needed |
| --- | --- | --- |
| Stop admitting new tool invocations after entering `DRAINING`. | Yes, if the gate is synchronized and applied across all call paths. | Callback wrappers, schedulers, and background jobs must share the same gate. |
| Let short read tools finish before the deadline. | Possible when Client/Server respond on time. | Timeouts and active-request tracking. |
| Send cancellation signals for requests that cannot wait longer. | Possible when SDK/version supports it. | Server and downstream cancellation support. |
| Guarantee zero side effects when the Client times out. | **No.** | Backend transaction status, idempotency, and reconciliation. |
| Close HTTP sessions cleanly. | Depends on Server/transport. | Verified session termination support. |
| Stop Host-spawned STDIO processes cleanly. | Usually achievable with timeouts. | Process ownership, OS process APIs, and cleanup. |
| Prevent late responses from attaching to new requests. | Requires explicit design. | Connection epochs, request correlation, and registry lifecycles. |
| Zero request disruption on abrupt pod kill. | **Cannot be guaranteed.** | Readiness, grace periods, replicas, durable workflows, and recovery architecture. |

### 3.1. Graceful Shutdown vs. Abrupt Termination

- **Graceful:** provides a window to refuse new work, wait for active work, close connections, reconcile outcomes, and flush telemetry.
- **Abrupt:** process crash, OOM, node power loss, or immediate kill; cleanup hooks never run.
- **Crash recovery:** cannot rely on in-memory counters or `@PreDestroy`. Transactional safety requires durable state, idempotency, and backend reconciliation.

A sound design handles normal graceful shutdowns **and** behaves safely under abrupt termination.

## 4. Four-Phase Architecture: Quiesce, Drain, Terminate, Verify

```mermaid
flowchart TD
    A[RUNNING / READY] -->|SIGTERM / admin stop / rolling update| B[QUIESCE]
    B --> C[Flip readiness NOT_READY, stop accepting new work]
    C --> D[DRAIN in-flight requests within deadline]
    D --> E{Any in-flight remaining at expiry?}
    E -->|No| F[CLOSE transport/session/process]
    E -->|Yes| G[Best-effort cancel + record UNKNOWN/reconcile]
    G --> F
    F --> H[VERIFY cleanup, metrics, and state]
    H --> I[CLOSED]
```

**Phase 1 — Quiesce:** atomically transition internal state from `ACCEPTING` to `DRAINING`; reject new tool calls, scheduled refreshes, or chat turns needing closing MCP connections. Flip readiness to not-ready so infrastructure stops routing new work, keeping in mind **propagation lag**.

**Phase 2 — Drain:** wait for already-admitted requests to finish within a **total overall deadline**. Account for queues, tool callbacks, MCP Clients, Server handlers, and any final model calls needed to complete replies. Never grant the full timeout budget separately to each step.

**Phase 3 — Terminate:** for unfinished work, send best-effort cancellations per SDK and classify outcomes; then close HTTP sessions/transports or STDIO processes according to ownership. For write tools, never claim rollback or blindly retry.

**Phase 4 — Verify:** check remaining pending requests, listeners/futures, process handles, connection pools, callback registries, and leak indicators. Emit minimal logs/metrics for investigation.

### 4.1. Shutdown Ordering Matters More Than Timeout Length

A flawed order:

```text
close MCP Client
  -> ChatClient/ToolCallback still accepts new tool calls
  -> new requests throw connection closed
  -> model proposes retries
  -> shutdown drags on and risks duplicate side effects
```

A better order:

```text
stop new Host workflows and tool callback executions
  -> stop scheduled discovery/refresh and background MCP calls
  -> drain in-flight requests within remaining budget
  -> record unknown outcome / issue cancellation if needed
  -> close MCP client sessions and transports
  -> stop owned STDIO processes
  -> release bean resources and finish shutdown
```

If an application acts as both Host and MCP Server, coordinate both the **inbound side** (external Clients calling our Server) and **outbound side** (our Host calling other Servers). Never shut down outbound dependencies while inbound handlers still rely on them to finish admitted requests.

## 5. State Machine to Prevent Shutdown Race Conditions

A clean design includes:

- `ACCEPTING`: admits new calls when auth/policy and connection are READY.
- `DRAINING`: rejects new calls; retains already-admitted requests for draining/cancellation.
- `CLOSING`: actively closing sessions/transports/processes; zero new executions.
- `CLOSED`: resources verified released.
- `FAILED` or `DEGRADED`: diagnostic error states that do not automatically admit new calls.

```mermaid
stateDiagram-v2
    [*] --> ACCEPTING
    ACCEPTING --> DRAINING: Shutdown requested
    ACCEPTING --> FAILED: Connection broken
    DRAINING --> CLOSING: In-flight drained or grace expired
    FAILED --> CLOSING: Cleanup
    CLOSING --> CLOSED: Transport/process cleanup
    CLOSED --> [*]
```

Invariants to test:

1. **Zero new requests enter after `ACCEPTING → DRAINING`**, including background schedulers, stale callbacks, and event listeners.
2. Each admitted request holds **one permit/lease**, released exactly once upon completion.
3. `inFlight` never turns negative and never stays positive forever due to exceptions or timeouts.
4. Zero `tools/call` invocations fire after the transport is `CLOSED`.
5. No new catalogs are published while a connection is `DRAINING`/`CLOSING`.
6. Responses from an older epoch are never bound to a new user, session, or epoch.
7. In a multi-Server app, draining Server A must not force Server B into `CLOSED` unless a business dependency requires it.

### 5.1. The Linearization Point

If thread A is about to invoke `tools/call` while thread B initiates shutdown, they can race:

```text
A: reads state == ACCEPTING
B: sets state = DRAINING
A: increments inFlight and sends new request   <-- BUG
```

Checking `state` and incrementing `inFlight` must form **one atomic operation** (e.g., under the same lock), not two unsynchronized steps. Every invocation is then strictly admitted **before** the drain point or rejected **after** it.

### 5.2. Permit Scope

A permit must cover the entire stretch of work the Host intends to wait for: admitted request, policy checks, MCP I/O, result processing, and final business completion.

If an async callback returns a `CompletableFuture` immediately and a `try-with-resources` block closes the permit right after creating the future, `inFlight` drops to 0 **before real I/O finishes**. For async/reactive code, release permits at **terminal completion** of the future/publisher, never upon receiving the handle object.

## 6. Java 17: A Shutdown-Safe In-Flight Gate

The example below is an **application-defined utility** illustrating atomic admission and drain tracking. It is **not a class from Spring AI or the MCP Java SDK**.

```java
import java.time.Duration;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class ToolDrainGate {

    public enum State { ACCEPTING, DRAINING, CLOSED }

    private final ReentrantLock lock = new ReentrantLock();
    private final Condition empty = lock.newCondition();
    private State state = State.ACCEPTING;
    private int inFlight;

    public Permit enter() {
        lock.lock();
        try {
            if (state != State.ACCEPTING) {
                throw new RejectedExecutionException(
                        "MCP tool gateway is draining/closed");
            }
            inFlight++;
            return new Permit(this);
        } finally {
            lock.unlock();
        }
    }

    public void beginDrain() {
        lock.lock();
        try {
            if (state == State.ACCEPTING) {
                state = State.DRAINING;
            }
        } finally {
            lock.unlock();
        }
    }

    public boolean awaitEmpty(Duration maxWait)
            throws InterruptedException {
        if (maxWait.isNegative()) {
            throw new IllegalArgumentException("maxWait must be non-negative");
        }

        long nanos = maxWait.toNanos();
        lock.lockInterruptibly();
        try {
            while (inFlight > 0) {
                if (nanos <= 0L) {
                    return false;
                }
                nanos = empty.awaitNanos(nanos);
            }
            return true;
        } finally {
            lock.unlock();
        }
    }

    // Call ONLY AFTER closing transport/Server resources.
    public void markClosed() {
        lock.lock();
        try {
            if (state != State.DRAINING) {
                throw new IllegalStateException(
                        "Must call beginDrain before markClosed");
            }
            state = State.CLOSED;
        } finally {
            lock.unlock();
        }
    }

    public int inFlight() {
        lock.lock();
        try {
            return inFlight;
        } finally {
            lock.unlock();
        }
    }

    public State state() {
        lock.lock();
        try {
            return state;
        } finally {
            lock.unlock();
        }
    }

    private void leave() {
        lock.lock();
        try {
            if (inFlight <= 0) {
                throw new IllegalStateException("Invalid permit");
            }
            inFlight--;
            if (inFlight == 0) {
                empty.signalAll();
            }
        } finally {
            lock.unlock();
        }
    }

    public static final class Permit implements AutoCloseable {
        private final ToolDrainGate owner;
        private final AtomicBoolean released = new AtomicBoolean();

        private Permit(ToolDrainGate owner) {
            this.owner = owner;
        }

        @Override
        public void close() {
            if (released.compareAndSet(false, true)) {
                owner.leave();
            }
        }
    }
}
```

Usage on a **synchronous call path**:

```java
final class AuthorizedToolExecutor {

    private final ToolDrainGate gate;
    private final BusinessToolGateway mcpGateway;

    AuthorizedToolExecutor(
            ToolDrainGate gate,
            BusinessToolGateway mcpGateway) {
        this.gate = gate;
        this.mcpGateway = mcpGateway;
    }

    ToolResult execute(TrustedActor caller, ToolCommand command)
            throws Exception {

        // Permit covers actual I/O of the synchronous call.
        try (ToolDrainGate.Permit permit = gate.enter()) {
            // Policy/tenant/confirmation must be checked before execution.
            return mcpGateway.callAuthorizedTool(caller, command);
        }
    }
}

// The types below are application-defined interfaces/domain types.
interface BusinessToolGateway {
    ToolResult callAuthorizedTool(TrustedActor caller, ToolCommand command)
            throws Exception;
}
record TrustedActor(String principalId, String tenantId) {}
record ToolCommand(String toolName, java.util.Map<String, Object> args) {}
record ToolResult(String safeSummary, boolean isError) {}
```

**Design limitations:**

- The gate only guarantees **no new work is admitted** and **active work passing through it is counted**; it does not enforce runtime timeouts, cancel requests, or replace authorization.
- `awaitEmpty` waits **within a bound**. If requests remain, the shutdown coordinator must trigger cancellation/close per policy.
- `markClosed` does not prove the Server stopped—only that the Host executed its close step.
- Java `Duration.toNanos()` can overflow on huge durations; keep `maxWait` bounded in real configuration.
- An async callback must never release the permit right after creating a future. Use `whenComplete` or an equivalent terminal callback with accurate cancellation tracking.
- A write tool admitted before drain may still commit **after Client timeout**; the gate never rolls back side effects.

### 6.1. Async Callbacks: Hold Permits Until Terminal Completion

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.function.Supplier;

final class AsyncGateAdapter {

    private final ToolDrainGate gate;

    AsyncGateAdapter(ToolDrainGate gate) {
        this.gate = gate;
    }

    <T> CompletionStage<T> run(
            Supplier<? extends CompletionStage<T>> start) {

        ToolDrainGate.Permit permit = gate.enter();
        try {
            CompletionStage<T> stage = start.get();
            if (stage == null) {
                throw new IllegalStateException("Async stage null");
            }
            return stage.whenComplete((result, failure) ->
                    permit.close());
        } catch (RuntimeException | Error ex) {
            permit.close();
            throw ex;
        }
    }
}
```

**Cancellation caveat:** a `CompletionStage` may complete via Host-side cancellation while the transport or Server continues executing. The permit tracks **Host wait duration**, not whether the Server finished. Tracking true Server-side active calls requires **Server-side** metrics/tracking and a reconciliation policy.

## 7. Splitting Shutdown Deadlines and Request Deadlines

Setting `shutdownGracePeriod=30s` **does not mean** each tool still gets 30 seconds. If shutdown starts when a request has already spent 18 seconds out of an original 20-second budget, only ~2 seconds remain for that request regardless of the 30-second grace period.

Formula:

```text
effectiveWorkBudget =
    min(remainingRequestDeadline,
        remainingShutdownGraceDeadline,
        configuredToolMaximum)
```

For read work that cannot finish within the remaining budget, the Host can return an incomplete-data notice and attempt cancellation. For write work with an unknown outcome, never auto-retry inside the grace window merely to return an answer to the user.

### 7.1. Illustrative 40-Second Process Budget

| Phase | Illustrative Max Budget | Action |
| --- | ---: | --- |
| Quiesce/readiness | 3 seconds | Block new calls; stop receiving new traffic. |
| Drain ongoing work | 25 seconds | Wait for admitted invocations; prioritize safe completion. |
| Cancel/reconcile preparation | 5 seconds | Send best-effort cancellations; persist `UNKNOWN` statuses when needed. |
| Close/cleanup | 5 seconds | Close owned sessions, transports, and processes. |
| Reserve margin | 2 seconds | Flush telemetry and absorb overhead. |
| **Total** | **40 seconds** | Illustrative application policy, not a Spring Boot/MCP default. |

Phases can finish faster than their budgets, leaving slack for subsequent steps. **Never allocate the full 40 seconds to every phase independently**, or their sum will exceed the platform's `terminationGracePeriodSeconds`.

### 7.2. Monotonic Clocks and Hard Bounds

Use an in-process monotonic clock to compute remaining budgets. When propagating deadlines to another service, use application/transport-supported mechanisms and account for clock skew; **never assume `tools/call` has a standard JSON-RPC `shutdownDeadlineMs` field**.

Reliable calculation:

```text
shutdownStartedAt = monotonicNow()
shutdownDeadline = shutdownStartedAt + configuredGrace

beforeEachDrainWait:
    remaining = max(0, shutdownDeadline - monotonicNow())
    if remaining == 0:
        escalateToCancelAndCleanup()
```

If the platform's terminate signal arrives late or a `preStop` hook consumes time, the application must treat the **effective grace window as shorter than configured**.

## 8. Classifying In-Flight MCP Requests by Behavior and Outcome

Never apply one blanket "cancel everything" policy across all tools.

| Request Type | Examples | On Shutdown Signal | On Grace Expiry |
| --- | --- | --- | --- |
| **Discovery/catalog reads** | `tools/list`, `resources/list`, `prompts/list`. | Stop starting new refreshes; let nearly-done calls finish if useful. | Cancel; discard incomplete snapshots; never publish partials. |
| **Resource reads** | `resources/read`. | Brief drain if user still waiting and authorized. | Cancel/close; never leak stale data to another request. |
| **Read-only tools** | `orders.lookup`, `catalog.search`. | Wait within remaining budget. | Best-effort cancel; safe fallback if policy allows. |
| **Idempotent write tools** | `orders.cancel` with operation ID. | Prioritize verifying outcome; never issue a second attempt. | Record `UNKNOWN`/reconcile using durable transaction keys. |
| **Non-idempotent write tools** | Legacy `email.send`. | Never retry blindly; minimize duplicate side-effect risk. | Requires backend check or operational intervention. |
| **Reverse-interactive tools** | Elicitation/sampling when supported by version. | Prevent opening new interactions; handle pending ones per policy. | Best-effort cancel; never auto-confirm on user's behalf. |
| **Streaming/SSE** | Streamable HTTP responses. | Stop opening new streams; bound active streams. | Close stream cleanly; never treat transport close as rollback. |

### 8.1. Handling Write Tools That Time Out

Suppose the Host sent:

```json
{
  "jsonrpc": "2.0",
  "id": 71,
  "method": "tools/call",
  "params": {
    "name": "orders.cancel",
    "arguments": {"orderId": "DH-2048"}
  }
}
```

If the Client times out or disconnects before receiving the response, the Server/backend **may still complete the cancellation**. JSON-RPC `id=71` only pairs requests and responses—it is not an idempotency key. An application/backend-managed operation ID must bind to caller/action/order and persist durably if policy requires exactly-once-like behavior.

Safe flow:

```text
before execution:
    generate/persist trusted operationId and intent
    authorize caller + target + state
    call backend using idempotency contract where supported

on shutdown/transport failure:
    if confirmed completed -> record SUCCESS
    else if confirmed rejected before effect -> record FAILED
    else -> record UNKNOWN; schedule reconciliation via durable mechanism

after restart:
    query backend by trusted operationId/transaction status
    do NOT blindly replay a write based only on MCP timeout
```

**To be precise:** idempotency does not magically create **exactly-once network delivery**. It is a mechanism to handle duplicate requests safely per backend contract; verify state persistence, key TTLs, scoping, and transaction atomicity.

### 8.2. When the Final Model Turn Is Still Synthesizing

A tool may have succeeded while `ChatClient` has not yet generated the final summary. Shutdown must never replay a write tool just because the final model call was cut off. The Host can persist verified structured tool results and display "completed" or "unconfirmed" based on business evidence—never letting LLM prose decide transaction truth.

## 9. Cancellation in MCP: Best Effort and Late Responses

Some MCP versions support a cancellation notification for in-flight requests:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 71,
    "reason": "Host shutting down"
  }
}
```

This is a **notification**, not a JSON-RPC request expecting a `result`. `requestId` identifies the MCP request to cancel; it does not automatically roll back third-party business transactions.

### 9.1. Realistic Outcomes

- The Client can send the notification while the transport remains open and the SDK supports it.
- The Server may receive it and abort the handler if the handler/SDK supports cancellation.
- The Server may have already committed before the notification arrives.
- The connection may already be closed so the Server **never sees** the signal.
- The Client may cancel its local future while the backend keeps running.
- The Server may send a late response after the Client already dropped its pending request map.

**Therefore, the shutdown coordinator must track and record outcomes by certainty level**; never conclude "tool canceled" merely from "cancellation signal sent".

### 9.2. Outcomes to Distinguish

| Internal Outcome | Meaning | Post-Shutdown Action |
| --- | --- | --- |
| `SUCCESS_CONFIRMED` | Backend/tool returned verified proof of success per contract. | No retry; use verified result. |
| `FAILED_CONFIRMED` | Failure occurred before side effects, or backend confirmed zero commit. | Report failure; retry per policy only if truly safe. |
| `CANCEL_REQUESTED` | Cancellation signal emitted. | No business conclusion yet; verify further if needed. |
| `UNKNOWN` | No proof whether commit occurred or not. | Reconcile via backend; never blindly replay. |
| `DENIED_BEFORE_EXECUTION` | Host/Server rejected before issuing tool call or side effects. | Zero transaction occurred; log policy event. |

These are **application states**, not a standard MCP enum.

## 10. Spring Boot Web Server Graceful Shutdown: Its True Scope

Spring Boot supports graceful shutdown for embedded web servers in supporting releases. Illustrative configuration:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

**Critical realities:**

1. This mainly governs the **web server lifecycle and Spring application context shutdown phases** per your Spring Boot version.
2. It **does not replace** a gate tracking `ToolCallback`, `McpClient`, or STDIO processes.
3. It **does not guarantee** all outbound MCP requests, model calls, or background schedulers stop on time.
4. Non-web apps (such as an STDIO MCP Server) still need their own transport and process lifecycle cleanup.
5. When beans have dependency ordering, design phases/lifecycles so **new work stops before dependencies serving active work are shut down**.

### 10.1. Readiness and Liveness Are Separate Concepts

- **Readiness:** should this instance accept **new work**? On drain start, flip to not-ready.
- **Liveness:** is the process still alive and capable of finishing or recovering? During drain, keep liveness healthy so existing work can finish.
- **Shutdown status:** tracks internal states such as `DRAINING`, `CLOSING`, `CLOSED`.

Never fail liveness immediately on drain start if the platform will kill the process early and destroy the drain window. Use readiness/routing updates to stop new traffic, paired with an execution gate because propagation is never instantaneous.

Spring Boot Actuator offers health probes depending on version and config. **Do not assume enabling Actuator automatically wires readiness to a custom `ToolDrainGate`**; explicitly register/wire your health indicator policy and test the live endpoint.

### 10.2. Why `@PreDestroy` Alone Can Fall Short

`@PreDestroy` helps with local cleanup, yet if all drain logic waits until bean destruction, dependent components may already be torn down or background callbacks may still be accepting calls.

Coordinate stopping new requests, awaiting active requests, and closing dependencies in sequence. Spring offers lifecycle hooks such as `SmartLifecycle` and shutdown phases; verify `stop()`/`stop(Runnable)` contracts and dependency order for your Boot/Framework release, avoiding overly long blocking waits in unsuitable callbacks.

### 10.3. Mapping to the Spring Lifecycle (Pseudocode)

```text
onApplicationShutdownRequested:
    readiness = NOT_READY
    hostMcpGateway.beginDrain()
    inboundMcpServerGate.beginDrain()
    backgroundCatalogRefresh.stopAcceptingWork()

    awaitInFlightWithinDeadline()
    bestEffortCancelAndPersistUnknownOutcomes()
    closeMcpClientConnections()
    closeOwnedStdioProcesses()
    closeMcpServerTransportsAndSessions()
    releaseMetricsAndExecutors()
    lifecycleCallbackComplete()
```

This is an **application sequence**, not a Spring AI/MCP SDK API signature. Notably, if an MCP Server relies on an outbound MCP Client to finish an already-admitted inbound handler, **never close that outbound Client before the inbound handler finishes**.

## 11. Spring `SmartLifecycle`: Controlled Phase Coordination

`SmartLifecycle` is a Spring Framework lifecycle extension where beans provide `start()`, `stop()`, `stop(Runnable callback)`, `isRunning()`, and `getPhase()`. During Spring context shutdown, stop order generally follows phases and bean dependencies; verify exact behavior on your Boot/Framework version.

An application adapter can:

- receive the stop signal;
- transition `ToolDrainGate` to `DRAINING` immediately;
- launch a time-bounded cleanup task;
- **invoke `callback.run()` exactly once when stop completes**.

**Never invoke the callback prematurely before real draining finishes**, or Spring will proceed to destroy dependencies early. Conversely, if the callback is never invoked within framework limits, context shutdown can hang or time out.

Pseudocode:

```java
// Illustrative skeleton, not a complete Spring program.
class HostMcpLifecycle /* implements SmartLifecycle */ {
    // Fields: ToolDrainGate, coordinator, running state, etc.

    void stopWithCallback(Runnable callback) {
        gate.beginDrain();  // must happen before scheduling cleanup

        // Executor remains alive and application-managed.
        shutdownExecutor.execute(() -> {
            try {
                coordinator.drainCancelCloseWithinDeadline();
            } finally {
                callback.run(); // exactly once inside the lifecycle adapter
            }
        });
    }
}
```

**Open details omitted in pseudocode:** handle executor rejection during shutdown, exceptions, idempotent repeated stop calls, time limits, and guarding against duplicate callback invocations. Also, `SmartLifecycle` runs under the context's phase timeout: your drain operation deadline must be **shorter** than the total time allowed by the framework and platform.

## 12. STDIO MCP Server: Closing Child Processes by Ownership

STDIO typically runs a local MCP Server via a command with `arguments`, `environment`, and `working directory`. The Client sends JSON-RPC over `stdin`/`stdout`; the Server must reserve `stdout` strictly for protocol messages and direct ordinary logs to `stderr`.

```text
Spring AI Host
  ├── MCP Client (STDIO transport)
  │     ├── stdin  -> JSON-RPC requests
  │     ├── stdout <- JSON-RPC responses/notifications
  │     └── stderr <- child process diagnostics
  └── owned MCP Server child process
```

### 12.1. Controlled STDIO Close Sequence

1. **Quiesce Host callbacks:** prevent models or schedulers from issuing new `tools/call` requests to this Client.
2. **Stop discovery work:** halt ongoing `tools/list`/`resources/list`/`prompts/list` refreshes; never publish partial metadata.
3. **Drain admitted calls:** wait within budget, or cancel per policy.
4. **Close the MCP Client/STDIO transport via SDK lifecycle APIs**: let the SDK clean up pending futures and I/O.
5. **Close `stdin` and related streams per ownership and SDK**: EOF signals the Server that input has ended.
6. **Wait for the child process to exit with a finite timeout**.
7. If owned by the Host and still alive, **escalate termination** strictly for that owned PID/process handle within limits and confirm exit.
8. Clean up `stderr` readers, log collectors, streams, and OS handles; leave zero zombies or orphans.

**Never invent a custom JSON-RPC `shutdown` request** and send it assuming every MCP version supports it. Shutdown mechanics live in the transport/SDK and OS process ownership.

### 12.2. EOF, Crashes, and Intentional Closes Differ

| STDIO Event | How to Record |
| --- | --- |
| Client intentionally closes transport after drain. | Expected shutdown; do not classify as a production error when scheduled. |
| Server process exits unexpectedly while `READY`. | Transport failure; in-flight requests have unknown outcomes. |
| Process exits mid-`initialize`. | Handshake failed; emit no new callbacks. |
| Process exits mid-read `tools/call`. | Error with missing response; conditional retry allowed per policy. |
| Process exits mid-write `tools/call`. | `UNKNOWN` until backend verified; zero blind retries. |
| Process refuses to exit after close. | Resource leak / shutdown timeout; terminate strictly the owned process. |
| Server prints ordinary logs to `stdout`. | Corrupts JSON-RPC framing—more than a simple timeout. |

No single OS rule governs process termination: Windows and Unix systems differ on signals, child trees, and process groups. Integration tests must assert outcomes: process exited, handles released, and unowned processes untouched.

### 12.3. When an STDIO MCP Server Is a Shared User Tool

An IDE or desktop Host might launch an STDIO Server per workspace. If a user closes one tab while the same Server still serves another open session, **do not kill the process immediately** if its lifecycle is shared. Manage reference counts/owners in a reliable process manager rather than inferring ownership solely from having a transport handle.

## 13. Streamable HTTP: Closing Streams, Connections, and MCP Sessions Are Three Different Things

In supporting versions of **Streamable HTTP**, JSON-RPC rides over HTTP. Responses can use spec/SDK-compliant mechanisms including streaming where appropriate. Some Servers maintain **stateful sessions**, while others run **stateless**.

### 13.1. Three HTTP Close Layers

| Layer | Object | Effect of Closing |
| --- | --- | --- |
| **HTTP request/stream** | One POST/response stream. | Ends one request/stream; Server handler may keep running. |
| **HTTP transport/client** | Connection pool and MCP Client network resources. | Stops Client send/receive; **does not automatically delete Server session**. |
| **MCP session** | Server-issued state, optionally via `Mcp-Session-Id`. | Terminated per spec and Server support; may require HTTP `DELETE`. |

If the Server is **stateless**, there is no `Mcp-Session-Id` to delete. If **stateful**, the Client must track session IDs per protocol rules and never reuse a terminated session.

`Mcp-Session-Id` **is not an auth token** and never replaces HTTP authentication checks. Even though logging session IDs poses risks, never treat that header as proof of caller authorization.

### 13.2. Conditional HTTP `DELETE` Termination

In modes and versions supporting session termination, a Client **may** send an HTTP `DELETE` to the MCP endpoint with required session headers. Depending on the Server/SDK, this may succeed or be rejected.

**Never assume** every Streamable HTTP Server accepts `DELETE`, or that an HTTP error from `DELETE` proves the Server is still processing business requests.

Applications should:

- Check the active transport/version and confirm a session actually exists.
- Use SDK/API session termination hooks when provided.
- Handle unsupported Servers cleanly with finite bounds—never retry `DELETE` forever.
- Clean up client-side resources even when remote session termination cannot be confirmed.
- Implement Server-side session expiry and cleanup for abrupt Client disconnects.

### 13.3. Shutdown While Long Streams Are Active

A stream actively emitting events may **never trigger an idle timeout**, yet it still needs a hard workflow/shutdown deadline.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as Spring AI Host
    participant C as HTTP MCP Client
    participant S as HTTP MCP Server
    participant D as Backend
    U->>H: Request needing tool
    H->>C: tools/call
    C->>S: POST MCP request
    S->>D: Downstream operation
    Note over H,S: Host enters DRAINING
    H->>H: Block new tools
    H->>C: Wait/cancel within grace
    alt Backend responds within budget
        D-->>S: Result
        S-->>C: MCP response
        C-->>H: Verified result
    else Grace expires / connection drops
        H-->>C: Best-effort cancel
        C-->>S: Cancellation if transport/SDK supports
        Note over S,D: Backend may still commit
    end
    H->>C: Close session/transport cleanly
    H-->>U: Evidence-backed result or unknown status
```

### 13.4. HTTP Keepalive and Proxies

During rolling restarts, a load balancer may still route new requests to a draining pod while endpoint updates propagate. You need a **Server-side execution gate** to reject them safely rather than relying solely on readiness or closing keepalive connections.

Proxy idle timeouts, ingress request timeouts, MCP Client request timeouts, and termination grace **are separate clocks**. An HTTP session may span many requests, yet every tool call still needs its own deadline and authorization checks.

## 14. MCP Server Shutdown: Inbound Requests and Downstream Dependencies

When an application **hosts an MCP Server** for external MCP Clients, you must protect the inbound path.

### 14.1. Five Problems to Solve

1. **Stop admitting new calls:** readiness + Server-side gate in transport handlers.
2. **Await started handlers:** track Server in-flight requests separately from outbound Client attempts.
3. **Finish or cancel bounded tasks:** stop pulling from queues once remaining budget is too small.
4. **Do not close downstream pools too early:** active handlers may still need the Orders/Payments API.
5. **Close Server transports/sessions after drain:** never kill a shared HTTP service when only one Client disconnects.

A handler flow can look like:

```text
MCP Server receives tools/call
  -> Server gate.enter()
  -> authenticate caller
  -> validate arguments and business authorization
  -> invoke backend with deadline
  -> serialize CallToolResult or error
  -> Server gate.leave()
```

If the handler returns asynchronously, release the permit when **actual I/O and handler execution finish**, not when returning the publisher or future.

### 14.2. When a Draining Server Rejects New Requests

How rejections surface depends on the transport and layer:

- An HTTP gateway may reject new requests with an appropriate HTTP status (`503 Service Unavailable` plus `Retry-After` if supported by policy/infra); this is **transport-level admission control**.
- An MCP request already reaching a handler may return a JSON-RPC error or tool error result per SDK/API and application policy.
- If the connection already closed, the Client sees a transport exception or EOF instead of a JSON-RPC response.

**Never assume a single universal JSON-RPC `"SHUTTING_DOWN"` error code** exists across all Servers. What matters is a clear error contract, zero fake `isError=false` results, and zero new side effects admitted during `DRAINING`.

### 14.3. Do Not Lose Track of Work After Returning Early

A Server handler might enqueue an async job and return "accepted". If the business job keeps running after the HTTP/MCP handler exits, the handler's `inFlight` counter drops to 0 while **business work remains active**.

For long-running background workflows, use a **durable job manager** with states `ACCEPTED/RUNNING/SUCCEEDED/FAILED` and restart handoff. Never treat `handler.inFlight == 0` as proof all background tasks finished.

## 15. Spring AI `ChatClient` and `ToolCallback`: Blocking Execution at Request Time

Spring AI invokes `ToolCallback` instances when the model emits tool calls. During shutdown, what matters is not whether the model "knows" the app is stopping, but **having a code gate before any callback performs I/O**.

### 15.1. Checkpoints: Before Model, Before Callback, and Before Backend

| Checkpoint | Action | What It Does NOT Replace |
| --- | --- | --- |
| **Before a new model turn** | In `DRAINING`, refuse to start new workflows needing tools. | Blocking a callback emitted by an earlier model turn. |
| **Building tool list for model** | Supply callbacks only for `READY` Servers, filtered by caller and scope. | Pre-execution permission checks. |
| **Right before `ToolCallback` execution** | Check gate state + permissions + deadline + connection epoch. | Server-side authorization. |
| **MCP Server handler** | Re-verify caller, tenant, operation state, and deadline. | Host reconnect and late-response handling. |
| **Backend transaction commit** | Verify business state, idempotency, and active permissions. | Never skipped because tool metadata says "read-only". |

If the model proposes `orders.cancel` after `DRAINING` begins, the Host must reject it **before sending `tools/call`**, even if the model saw the tool definition while the session was still `READY`.

### 15.2. Stale Callbacks and Connection Epochs

A Host may refresh its catalog when a Server emits `notifications/tools/list_changed`, or after reconnecting. During shutdown/restart, previously created callbacks might still sit inside a `ChatClient` or long-running workflow.

Safety keys:

```text
ConnectionRef = (configuredServerId, connectionEpoch)
ToolRef = (configuredServerId, originalMcpToolName, catalogGeneration)
```

`connectionEpoch` and `catalogGeneration` are **Host-managed metadata**, not standard MCP fields. Callbacks must verify the active connection epoch **right before execution**, not only when the callback was constructed.

An external Server claiming `serverInfo.name="orders-prod"` must never trick the Host into confusing it with an internally configured Server. If Server A is `CLOSED` while Server B stays `READY`, block only Server A's calls—never wipe the entire registry over a colliding tool name.

### 15.3. Stopping Refreshes and Watchers

During draining:

- Stop automatic `tools/list`, `resources/list`, and `prompts/list` refreshes.
- If a Server emits `list_changed`, do not start new refreshes on a closing Client.
- Never publish partial snapshots or responses from an older epoch.
- Clean up listeners, subscriptions, and executors according to ownership.
- Keep callback registry updates atomic for incoming requests.

Never treat stopping an event listener as proof that active requests have finished.

## 16. Kubernetes Rolling Updates: Readiness, `SIGTERM`, and Termination Windows

Kubernetes deployments normally replace pods via rolling updates. However, Kubernetes **does not inspect MCP `tools/call` payloads** and cannot tell a refund apart from an order lookup. The application must implement its own quiesce/drain mechanics.

### 16.1. Sequence to Account For

Typical sequence when a pod is terminated:

1. The Pod is marked terminating, and endpoints/routing update **asynchronously**.
2. If configured, the `preStop` hook executes inside the termination grace period.
3. The container runtime sends the primary stop signal, typically `SIGTERM`.
4. The Spring context/web server begins shutdown, provided the process receives and handles the signal properly.
5. Once grace expires, the platform may force-kill the container without waiting for cleanup callbacks.

**Kubernetes termination grace begins at termination start and includes `preStop` hook duration**; do not treat `preStop` time as free extra time added onto the deadline. Leave real **headroom** for endpoint propagation, hooks, app draining, and resource cleanup.

### 16.2. Illustrative Deployment Configuration

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spring-ai-mcp-host
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: spring-ai-mcp-host
  template:
    metadata:
      labels:
        app: spring-ai-mcp-host
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: host
          image: registry.example.internal/spring-ai-mcp-host:1.2.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
```

This is an **illustrative deployment**, not production-ready configuration. Verify Actuator probe exposure/security, exact probe paths, resource limits, startup times, TLS/ingress, networking, and app-specific draining.

With a 60-second platform grace period, the app can set a **shorter** internal drain budget—say 40 seconds—leaving time for `SIGTERM` delivery, transport cleanup, and telemetry. **Never set Spring Boot shutdown, drain gate, MCP Client, and backend timeouts each to 60 seconds sequentially**, or their sum will blow past termination grace.

### 16.3. Readiness False Cannot Replace an Execution Gate

Once readiness flips false, routing control planes still take time to drop the pod from endpoints. Existing keepalive connections or in-flight packets can still arrive. Therefore:

- Block new MCP calls with a Host/Server execution gate.
- Return controlled errors for requests arriving after quiesce.
- Preserve the grace window for work admitted prior to drain.
- Never spawn new processes or connections during shutdown.

A fixed `preStop` sleep is sometimes used to absorb endpoint propagation lag, yet **it must never be the sole safeguard**: it consumes termination grace and cannot guarantee the load balancer stopped routing. Measure and test in your actual environment.

### 16.4. Liveness During Draining

Liveness is not readiness. A draining instance may still be **healthy enough to finish active work**. If liveness fails immediately upon entering drain, the runtime will kill the pod early and ruin graceful shutdown. Design readiness to stop new traffic while keeping liveness tied strictly to stuck/unrecoverable processes per orchestration policy.

## 17. Stateful Sessions and Rolling Upgrades of HTTP MCP Servers

A **stateful** MCP Server may bind sessions to a specific instance or a shareable session store. During rolling updates:

- Clients may keep sending session IDs to the endpoint while the load balancer forwards them to a new pod **that knows nothing about that session**.
- The old pod may exit while a client still has a pending `tools/call`.
- Session termination may occur before the Client receives its final response.
- A new Server may expose different capabilities or tool schemas than the old Server.

### 17.1. Three Session Strategies

| Strategy | Requirement | Risks and Testing |
| --- | --- | --- |
| **Session affinity / sticky routing** | Infra pins session requests to the living owner instance. | Pod termination can still drop sessions; requires reconnect and grace handling. |
| **External / shared session state** | Server/SDK genuinely supports sharing/migrating runtime state. | Copying session IDs alone is insufficient; synchronize state, ownership, and concurrency. |
| **Stateless Server** | Workflows need no server-side session state, or SDK supports stateless mode. | Easier to scale, though requests still need auth, timeouts, and write reconciliation. |

**Never assume the MCP Java SDK provides automatic session migration** across pod replacements. Use shared sessions only when implementation and deployment are verified; otherwise, build explicit Client reconnect/reinitialize handling.

### 17.2. Reconnect Does Not Mean Blindly Replaying the Workflow

After losing an old session:

1. Open a new transport/session per SDK.
2. Run `initialize`, verifying `protocolVersion` and capabilities.
3. Re-fetch `tools/list`, `resources/list`, and `prompts/list` as needed and supported.
4. Rebuild catalogs/callbacks tagged with the new connection epoch.
5. Re-verify caller permissions and tool schemas.
6. For any write tool from the old session still in `UNKNOWN` state, **reconcile at the backend first**; never automatically resend `tools/call` just because reconnect succeeded.

`notifications/tools/list_changed` only announces catalog updates inside a supporting session; **it is not capability renegotiation**. When a Server upgrade alters capabilities, inspect the new session's `InitializeResult`.

### 17.3. Protocol Versions and Mixed-Version Rollouts

During a rolling update, older Clients and newer Servers may run concurrently. Maintain a compatibility matrix across **MCP protocol version**, **Spring AI BOM**, **MCP Java SDK**, **Server release**, and **STDIO/Streamable HTTP** modes.

`serverInfo.version` is a self-reported software version, not a replacement for `protocolVersion`. A new Server can alter schemas or capabilities while keeping the same tool names; relying on stale cached Host metadata creates operational and security risks.

## 18. Coordinating Multiple MCP Servers and Active Dependencies

A Host may depend on multiple Servers:

```text
ChatClient
  ├── orders-prod (Streamable HTTP)
  ├── knowledge-prod (Streamable HTTP)
  └── local-files (STDIO process)
```

Two scenarios apply:

**Full Host shutdown:** block all new tool invocations, drain admitted calls per Server, and close Clients in dependency/ownership order.

**Server A fails or needs reconnect:** quiesce calls strictly to A; keep Servers B and C active if workflows and policies permit.

### 18.1. Dependency Ordering

If Server A needs Server B to finish an already-admitted request, close in this order:

```text
stop new requests into A
drain active A handlers that depend on B
close A -> B dependencies only when no longer needed
close transports and resources with ownership checks
```

Never close B before A has a chance to drain valid work depending on B. For circular dependencies, enforce an **overall deadline**, deadlock prevention, and bounded fallback—never wait forever for mutual agreement.

### 18.2. Separating Availability from Business Data

While Server A is `DRAINING`:

- Tools from A are ineligible for new requests.
- Cached resources from A may be used **only if** permissions, TTLs, and business contracts still hold.
- Never silently substitute Server B's results for A when their semantics differ.
- Never treat Server B being `READY` as proof that every `ChatClient` request can succeed.

That is why state should be tracked **per `configuredServerId`** rather than via a single global flag whenever partial degradation is supported.

## 19. Observability and Shutdown Operations

Observe the **shutdown process itself**, not just a single `"Application stopped"` log line.

| Application Metric / Event | Question It Answers |
| --- | --- |
| `app.mcp.lifecycle.state` | Is the instance/connection `ACCEPTING`, `DRAINING`, `CLOSING`, or `CLOSED`? |
| `app.mcp.shutdown.started` | Which shutdown ran, and was it part of a rolling update? |
| `app.mcp.shutdown.duration` | Total time from quiesce to cleanup; did it exceed budget? |
| `app.mcp.tool.inflight` | How many tool calls are running at Client/Server? |
| `app.mcp.tool.started/completed` | Did any new calls slip past the drain point? |
| `app.mcp.tool.cancel_requested` | How many cancellation attempts were sent? |
| `app.mcp.tool.outcome_unknown` | How many write operations remain unverified? |
| `app.mcp.tool.late_responses` | Were late responses detected after deadline/close? |
| `app.mcp.client.connection_closes` | How many MCP Clients closed? |
| `app.mcp.server.owned_processes` | Are any Host-owned STDIO processes still alive? |
| `app.mcp.session.termination_errors` | How often did remote HTTP session termination fail or expire? |
| `app.mcp.reconciliation.pending` | Business operations awaiting backend verification post-shutdown. |

These metric names are **application conventions**, not built-in Spring AI/MCP metrics.

### 19.1. Illustrative Trace

```text
host.shutdown (grace=40s)
  ├── mark_not_ready
  ├── gateway.begin_drain (inflight_start=12)
  ├── wait_for_inflight (remaining=10)
  ├── cancel_outstanding (requested=2)
  ├── persist_unknown_outcomes (pending=1)
  ├── close_mcp_client.orders_prod
  ├── close_mcp_client.local_files
  ├── terminate_owned_stdio_process.local_files
  └── verify_cleanup
```

These spans and attributes are illustrative. Never assume traces propagate automatically over STDIO; never place raw order IDs, API keys, user prompts, tool arguments, `Mcp-Session-Id`, or customer data into metric labels.

### 19.2. Shutdown Metrics May Not Flush

If an exporter or agent shuts down before shutdown spans/metrics flush, **telemetry may disappear** even though process logs claim `"done"`. Reserve a bounded cleanup window for telemetry and rely on **durable backends/audit logs** for critical transactions—never depend on metric scrapes to prove a transaction succeeded.

### 19.3. Distinguishing Graceful Stops from Crashes

During power loss or OOM, `@PreDestroy` and `SmartLifecycle.stop` may never run; an absent `shutdown.started` metric does not mean the process wasn't terminated. Inspect container exit statuses, platform events, liveness/restarts, and transactional reconciliation.

## 20. Java/JUnit 5: Testing the Drain Gate Against New Admissions

This illustrative test exercises `ToolDrainGate` from Section 6. It verifies:

- requests admitted before shutdown stay counted;
- after `beginDrain()`, new requests are rejected;
- `awaitEmpty()` times out while a permit remains held;
- once the permit releases, draining finishes;
- `markClosed()` runs strictly after drain.

```java
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.concurrent.*;

import static org.junit.jupiter.api.Assertions.*;

final class ToolDrainGateTest {

    @Test
    void stopsNewCallsAndWaitsForExistingCall() throws Exception {
        ToolDrainGate gate = new ToolDrainGate();
        ExecutorService executor = Executors.newSingleThreadExecutor();

        CountDownLatch admitted = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            Future<?> ongoing = executor.submit(() -> {
                try (ToolDrainGate.Permit ignored = gate.enter()) {
                    admitted.countDown();
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(admitted.await(2, TimeUnit.SECONDS));
            assertEquals(1, gate.inFlight());

            gate.beginDrain();
            assertEquals(ToolDrainGate.State.DRAINING, gate.state());

            assertThrows(RejectedExecutionException.class, gate::enter);

            // Permit still held; must not report drained yet.
            assertFalse(gate.awaitEmpty(Duration.ofMillis(10)));

            release.countDown();
            ongoing.get(2, TimeUnit.SECONDS);

            assertTrue(gate.awaitEmpty(Duration.ofSeconds(1)));
            assertEquals(0, gate.inFlight());

            // In real systems, close MCP transport before markClosed.
            gate.markClosed();
            assertEquals(ToolDrainGate.State.CLOSED, gate.state());

        } finally {
            release.countDown();
            executor.shutdownNow();
        }
    }

    @Test
    void releasingPermitTwiceDoesNotMakeCounterNegative()
            throws Exception {
        ToolDrainGate gate = new ToolDrainGate();

        ToolDrainGate.Permit permit = gate.enter();
        assertEquals(1, gate.inFlight());

        permit.close();
        permit.close(); // permit is designed to be idempotent

        assertEquals(0, gate.inFlight());
        gate.beginDrain();
        assertTrue(gate.awaitEmpty(Duration.ZERO));
    }
}
```

This is a **gate unit test**; it does not prove a real MCP Client halts network I/O or deletes HTTP sessions. Integration tests must wire real test Servers/Clients, inspect `tools/call` on the wire, and check resource cleanup after close.

### 20.1. Testing Races at the Drain Boundary

Test concurrency with a barrier:

```text
given Thread A ready to call gate.enter()
and Thread B ready to call gate.beginDrain()

when both threads release simultaneously

then every invocation:
    either entered before the linearization point and is counted inFlight
    or was rejected after the gate entered DRAINING
and zero requests slip through uncounted
```

Do not run a concurrency test once and declare race conditions solved. Repeat stress iterations while avoiding `sleep` as a primary synchronization tool.

### 20.2. Testing Async Permits

For callbacks returning `CompletionStage` or reactive publishers, verify specifically:

- Permits stay held while the future/publisher is non-terminal.
- Success, exception, and cancellation all execute cleanup exactly once.
- Early future completion is **never treated** as Server rollback/completion without transport proof.
- If `whenComplete` cleanup throws, log clearly without swallowing the request's primary outcome.
- Shutdown never hangs forever if an async stage never terminates; enforce deadlines and cancellation.

## 21. Integration Test and Fault-Injection Matrix for Shutdown

Preferably use **real test MCP Client + Server**, fake backends, scripted delays/transport failures, and spies counting `tools/call` invocations. Business-state tests should use a fake data store or test backend providing operation IDs/idempotency.

| ID | Scenario | Required Assertion |
| --- | --- | --- |
| SH-01 | Shutdown with zero active calls. | Quiesce, close, and verify finish within deadline. |
| SH-02 | One read tool running. | Waits to complete within grace; zero new calls sent. |
| SH-03 | Read tool runs too long. | Grace expires, best-effort cancellation fires, no infinite hang. |
| SH-04 | Write tool commits then response drops. | Outcome `UNKNOWN`/reconcile, zero blind retries. |
| SH-05 | Final model turn times out after write tool succeeds. | Never replays tool; displays status from evidence. |
| SH-06 | Model proposes tool after quiesce. | Execution gate rejects before sending `tools/call`. |
| SH-07 | Stale callback remains in `ChatClient`. | Never executes against a `CLOSED` connection epoch. |
| SH-08 | `tools/list` page 2 pending. | Never publishes partial snapshot after drain. |
| SH-09 | Server emits `tools/list_changed` while `CLOSING`. | Never initiates a new refresh. |
| SH-10 | Concurrent `enter()` and `beginDrain()`. | Accurate linearization; zero missing counts. |
| SH-11 | Async callback still pending. | Permit never releases early; bounded deadline holds. |
| SH-12 | Exception inside callback. | Permit releases exactly once. |
| SH-13 | Callback timeout. | Zero leaked counters/threads; side effect not falsely marked failed. |
| SH-14 | Send `notifications/cancelled`. | Sent only when supported; never assumed to guarantee rollback. |
| SH-15 | Cancel never reaches Server. | Server may keep running; Host records `UNKNOWN` if needed. |
| SH-16 | Late response arrives after close. | Never attached to another user or epoch. |
| SH-17 | STDIO Server exits normally. | Owned process and handles released. |
| SH-18 | STDIO Server refuses to exit. | Bounded termination targets strictly the owned process. |
| SH-19 | STDIO Server crashes mid-write tool. | Zero replays; triggers backend status check. |
| SH-20 | Unowned external STDIO Server while Client closes. | Unowned process is never killed. |
| SH-21 | Stateless HTTP Server. | Never fabricates session IDs or sends session `DELETE`. |
| SH-22 | HTTP session termination supported. | Terminates session with proper headers/version. |
| SH-23 | HTTP `DELETE` session unsupported. | Cleans up locally; never retries `DELETE` forever. |
| SH-24 | HTTP session expired before close. | Never reuses dead session; cleans up and reconnects properly. |
| SH-25 | Active HTTP stream during shutdown. | Drains/cancels/closes within budget; never hangs forever. |
| SH-26 | Proxy still sends requests to `DRAINING` pod. | Server-side gate rejects new calls safely. |
| SH-27 | Rolling update with 3 replicas. | New pods become `READY` before last old pod leaves traffic per policy. |
| SH-28 | Liveness fails during drain. | Test catches premature pod kill and fixes probe policy. |
| SH-29 | `preStop` consumes almost full grace. | Tests realistic deadline; cleanup never falsely assumes completion. |
| SH-30 | K8s sends `SIGKILL` at grace expiry. | Durable workflows/reconciliation recover after restart. |
| SH-31 | Two HTTP Clients share one Server. | Closing Client A never breaks Client B. |
| SH-32 | Server A draining, Server B `READY`. | Host keeps using B if workflow permits. |
| SH-33 | Dependency A needs B during drain. | B stays open until in-flight A finishes. |
| SH-34 | Reconnect after pod replacement. | Fresh initialize, protocol/capabilities, and catalog. |
| SH-35 | Stateful session lands on another pod. | Never reuses stale session unknown to new Server; triggers reconnect. |
| SH-36 | Caller permissions revoked while waiting. | Re-checks auth before commit; shutdown never bypasses auth. |
| SH-37 | Cached resource data across restart. | Used only while permissions, TTL, and provenance remain valid. |
| SH-38 | Shutdown logger leaks bearer/session IDs. | Redaction active; zero PII labels in metrics. |
| SH-39 | Telemetry exporter closes too early. | Test flags lost spans; never treats metrics as durable business audit. |
| SH-40 | Close requested twice. | Zero double-closed permits/counters or leaks. |
| SH-41 | New startup overlaps old instance `DRAINING`. | Never mixes connection epochs or callback registries. |
| SH-42 | HTTP auth fails after reconnect. | Never retries to bypass permissions or accepts unauthenticated sessions. |
| SH-43 | Backend queue job continues past handler. | `handler.inFlight == 0` never treated as proof job completed. |
| SH-44 | Startup lacks outbound MCP readiness. | Never advertises `READY` before required dependencies are ready. |

### 21.1. Evidence-Backed Backend State Assertions

```text
given orderId = "DH-2048"
and trusted operationId = "op-42"
and backend commits cancellation before MCP response is lost

when Host begins shutdown and closes transport

then no second orders.cancel is sent automatically
and operation "op-42" is tracked as UNKNOWN until verified
and backend stores only one cancellation effect
and after restart reconciliation confirms the final status
```

This assertion matters far more than merely checking whether `Client.close()` was called.

### 21.2. Testing Readiness Endpoints and Processes in Real Environments

An integration test can follow these steps:

1. Send a slow read-only tool request gated by a latch.
2. Trigger instance draining (via an admin/test hook).
3. Verify readiness flips false and **the gate rejects new requests**.
4. Release the latch and verify the in-flight request finishes cleanly.
5. Verify transport/process/session cleanup finishes within budget.
6. Start a replacement instance and verify initialize, capabilities, catalog, and tool calls.
7. Inspect shutdown metrics, traces, and counters.

Never substitute fake application stubs for real Spring AI shutdown hooks; tests must exercise **the actual shutdown mechanics of your version and deployment**.

## 22. Common Operational Failures and Investigation Points

| Symptom | Possible Cause | Where to Inspect |
| --- | --- | --- |
| New requests still arrive while pod is terminating. | Slow readiness propagation; missing callback/Server gate. | Drain timestamp vs. `tools/call` start; admission logs. |
| Spring Boot exits while STDIO process stays alive. | Wrong ownership/cleanup or reader holding handle. | Process tree, `stderr`/`stdout` handles, SDK transport close. |
| Host shutdown stalls even with `inFlight=0`. | Active background jobs, HTTP pools, streaming subscriptions, or executors. | Thread, connection, and active-job metrics. |
| Write tool executes twice after restart. | Blind timeout retry or missing idempotency. | Operation ID, backend transaction log, retry policy. |
| Clients hit invalid session after rollout. | Stateful session pinned to old pod without migration. | `Mcp-Session-Id` handling, routing, reconnect logic. |
| Old tools still appear after Server reconnect. | Catalog snapshot/`ToolCallback` cache not refreshed by epoch. | `InitializeResult`, `listChanged`, registry generation. |
| Late response corrupts another user's answer. | Broken pending-request correlation or epoch/session isolation. | Request ID lifecycle and per-caller context. |
| Tool callback starts after `beginDrain`. | Non-atomic state check + counter increment; un-gated call path. | Concurrency tests and callback invocation paths. |
| Web server graceful shutdown works while model keeps running. | Web server shutdown does not halt outbound model/tool workflows. | Host workflow manager and model client cancellation. |
| Shutdown times out despite long configured grace. | `preStop`/sidecar/phase timeouts eating budget; uncoordinated deadlines. | Kubernetes events and lifecycle phase durations. |
| HTTP `DELETE` session returns an error. | Session expired or Server does not support termination mode. | Transport version, session policy, HTTP response. |
| Metrics show zero in-flight while backend jobs remain. | Counting only handlers instead of durable jobs. | Job store/queue states and downstream tracing. |
| New Pod reports `READY` while tools still fail. | Readiness ignores required MCP initialize/catalog state. | Startup probes and `configuredServer` state. |
| Zero shutdown events in logs. | Process crash/OOM/`SIGKILL`, skipped hooks, unflushed telemetry. | Container exit reason, node events, durable audit logs. |

### 22.1. Sample Diagnostic Timeline

```text
22:10:00.000 Host state=ACCEPTING, inFlight=8
22:10:00.010 SIGTERM / shutdown requested
22:10:00.012 Host state=DRAINING, readiness=false
22:10:01.000 inFlight=6 (new tool attempts rejected)
22:10:10.000 inFlight=2 (one write needs reconciliation)
22:10:25.000 grace drain reached; cancel requested=1
22:10:27.000 MCP clients closing; STDIO process exiting
22:10:30.000 transports closed, remaining UNKNOWN operations=1
22:10:31.000 Host state=CLOSED, reconciliation queued durably
```

These timestamps are **illustrative**, not real log lines. Tests must prove zero new attempts enter after the drain mark, unknown writes persist durably, and resources close strictly per ownership.

## 23. Case Studies and Discussion Exercises

### Exercise 1. Spring Boot Graceful Shutdown Is Not Enough

An application enables `server.shutdown=graceful`, yet `ChatClient` still lets the model call `orders.lookup` after the web server begins closing. Why? Design an execution gate and the closing order for callbacks, Clients, and downstream pools.

### Exercise 2. Race Between Enter and Drain

Thread A reads `ACCEPTING`, thread B flips to `DRAINING`, then A increments the counter and sends `tools/call`. Identify the bug, explain the linearization point, and write a concurrency test.

### Exercise 3. Async Request Counted Done Too Early

A callback builds a `CompletableFuture` and closes its permit immediately upon returning the future. Shutdown sees `inFlight=0` and closes the HTTP client, losing the response. Fix permit management and test success, error, and cancellation branches.

### Exercise 4. Write Tool Loses Response During Shutdown

`payments.refund` executes at the backend, yet the response never reaches the Host before close. A developer immediately retries after restart. Analyze the risk and design operation IDs/idempotency, `UNKNOWN` state, and reconciliation.

### Exercise 5. Closing Client A Kills a Shared Server

Two Hosts share the same HTTP MCP Server. Host A shuts down and remotely kills the Server process. Why does this violate ownership? Separate Client/session closure from Server service termination.

### Exercise 6. STDIO Process Refuses to Exit

The Host closes `McpClient`, yet the child process stays alive holding the `stderr` reader. Propose a bounded wait mechanism that terminates only owned processes, checks handles, and tests on Windows and Unix.

### Exercise 7. Stateful Session Lost After Rolling Update

A Client holds `Mcp-Session-Id`; the old Server pod is replaced and the new pod does not recognize the session. How should the Client respond? When can sticky routing or shared session stores apply? Why must write tools not auto-resend?

### Exercise 8. 60-Second Shutdown Grace

Kubernetes sets `terminationGracePeriodSeconds=60`; `preStop` takes 15 seconds, app drain is set to 50 seconds, and cleanup takes 10 seconds. What goes wrong? Reallocate the grace budget with headroom and measure real timings.

### Exercise 9. Readiness False Yet Requests Still Arrive

Ingress takes several seconds to update endpoints after readiness turns false. A new request still hits the `DRAINING` MCP Server. How should the Server reject it, and what must never happen for write tools?

### Exercise 10. Circular Dependency Between Two Servers

Server A needs B to finish a tool, while B awaits a reverse call back through A. When shutting down concurrently, both wait forever. Design deadlines, cancellation, and deadlock prevention using the dependency graph.

### Exercise 11. Catalog Changes Mid-Close/Reconnect

Page two of `tools/list` from epoch 7 arrives late after the Host creates epoch 8. Publishing it would overwrite the newer catalog. Explain how to use epochs, atomic snapshots, and stale-callback policies.

### Exercise 12. Process Crash Skips `@PreDestroy`

A node loses power while the Server is writing an order. Zero shutdown logs or cleanup callbacks run. Why is graceful shutdown insufficient? What durable operation state, idempotency, and recovery mechanisms are required?

### Exercise 13. Shutdown Metrics

Design a dashboard tracking readiness, in-flight calls, shutdown duration, canceled requests, `UNKNOWN` outcomes, and process/session leaks. Which fields must never become metric labels? How do you detect new requests slipping past `DRAINING`?

### Exercise 14. Final Model Turn Times Out

`orders.cancel` returned success, and the model is summarizing when the Host receives `SIGTERM`. Can the response finish using the verified structured result? Distinguish an incomplete summary from a committed transaction.

### Exercise 15. Server Upgrade Alters Capabilities

The new Server adds a resource catalog and updates tool schemas. The Client reconnected yet still uses stale callbacks. Design initialize/capability discovery, contract validation, and a rollout compatibility matrix.

## 24. Pre-Deployment Checklist

- [ ] Identify which Host/Server owns every STDIO process, HTTP session, connection pool, and executor.
- [ ] Separate Host inbound MCP Servers from outbound MCP Clients.
- [ ] Enforce a clear `ACCEPTING → DRAINING → CLOSING → CLOSED` state machine.
- [ ] Execute state checks and in-flight increments atomically before every tool execution.
- [ ] Ensure every tool path, scheduler, and catalog refresh honors drain state.
- [ ] Release sync/async permits exactly once at true terminal completion.
- [ ] Block stale callbacks from invoking closed connection epochs during drain.
- [ ] Enforce an overall shutdown deadline on Host and Server rather than repeating full budgets per step.
- [ ] Differentiate graceful drain policies across read tools, write tools, and background jobs.
- [ ] Never equate write-tool timeouts or cancellations with rollback or confirmed failure.
- [ ] Maintain durable operation IDs, idempotency, and reconciliation for critical write actions.
- [ ] Emit `notifications/cancelled` when SDK-supported, understanding best-effort semantics.
- [ ] Terminate STDIO processes strictly when owned by the application.
- [ ] Cover STDIO startup/exit/EOF and stdout/stderr cleanup with integration tests.
- [ ] Test Streamable HTTP separately for stateless/stateful sessions and long-lived streams.
- [ ] Send HTTP `DELETE` session termination only when supported by protocol and Server.
- [ ] Never fabricate a JSON-RPC `shutdown` method assuming it is universal across MCP.
- [ ] Flip readiness `NOT_READY` on drain; never let liveness kill draining pods early.
- [ ] Coordinate Spring Boot `server.shutdown` with `SmartLifecycle`/bean phases cleanly.
- [ ] Set `terminationGracePeriodSeconds` larger than app drain + cleanup with headroom.
- [ ] Never rely solely on `preStop sleep` to block incoming requests.
- [ ] Configure rolling updates with readiness, sufficient capacity, and proper surge/unavailable bounds.
- [ ] Never assume MCP session state migrates automatically across HTTP Server replicas.
- [ ] On reconnect, re-initialize and re-verify `protocolVersion`, capabilities, and catalogs.
- [ ] Never replay unknown-outcome write tools simply because a new Server reports `READY`.
- [ ] Track multiple Servers by `configuredServerId` and connection epoch to prevent callback/catalog collisions.
- [ ] Ensure traces, metrics, and logs distinguish planned shutdowns from crashes and transport failures.
- [ ] Keep secrets, raw tool arguments, user PII, and session IDs out of logs.
- [ ] Cover races, async paths, long-running calls, `SIGTERM`/kills, rollback assumptions, and leaks in tests.
- [ ] Confirm zero dangling futures, listeners, owned processes, or streams remain after shutdown.
- [ ] Confirm restart recovery restores durable operation outcomes while preserving tenant isolation.

## 25. Summary

**Designing graceful shutdown for Spring AI + MCP is a coordination and resource-ownership problem, not just calling `close()`.** The Host must stop admitting new work **before** closing MCP Clients and Server transports; callbacks already chosen by the model must still pass through an execution gate prior to I/O. In-flight work must drain within a bounded total deadline, attempt cancellation when supported, and classify business outcomes strictly by evidence.

**STDIO** requires managing Host-owned child processes and I/O streams. **Streamable HTTP** requires separating individual streams, client transports, and MCP sessions; HTTP `DELETE` session termination is not universally supported by every Server. Spring Boot web-server graceful shutdown is helpful, yet **it does not automatically halt outbound model/MCP requests or background tasks**. Kubernetes readiness and termination grace aid rolling updates, though endpoint propagation is never instantaneous and containers can still be killed before cleanup ends.

For side-effecting tools, **closing a connection never rolls back a transaction**: when responses drop, outcomes may be `UNKNOWN` and require idempotency/reconciliation instead of blind retries. When Servers rotate or upgrade, Clients must re-handshake, verify negotiated protocols/capabilities, and rebuild catalogs/callbacks under a fresh connection epoch while rejecting late responses from obsolete sessions.

A reliable design combines **a clear state machine, atomic admission gates, unified deadlines, ownership-aware cleanup, durable business recovery, and fault-injection testing**. That ensures your application not only starts cleanly, but also **stops admitting new work on time, preserves verified results, reports uncertain operations honestly, and releases resources safely during every upgrade or shutdown**.
