# Closing clients, sessions, and child processes on application shutdown

In **Spring AI MCP** (**Model Context Protocol**), connecting successfully to an MCP Server is only the first half of lifecycle management. The other half is **closing connections cleanly when the application stops**, especially when the MCP Client opens HTTP streams, maintains a session on the MCP Server, or launches a **STDIO MCP Server as a child process**.

If only the web server stops while the child process keeps running, the system can retain unnecessary file handles, memory, and access permissions. If a transport closes while a write tool call is executing, the host may not know whether the transaction succeeded. If the client has a reconnection mechanism, it might even open a brand-new session right while the application is shutting down.

This lesson belongs to the chapter **Building an MCP Client and Managing Its Lifecycle** in the **SPRING_AI_MCP** module. We will design a time-bounded termination flow that separates **stopping new work**, **completing or cancelling in-flight work**, **closing the MCP Client**, **ending sessions**, **closing transports**, and **reaping child processes**. These principles apply to **ChatClient** applications, tools/resources/prompts, and **STDIO** or **Streamable HTTP** transports, with authorization controls and fault testing.

**Core principle:** **client**, **session**, **transport**, and **process** are distinct resources. Calling a single close method does not automatically prove all of them have been reclaimed; you must know who owns each resource, who is responsible for closing it, and how your SDK version actually behaves.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish the lifecycles of **MCP Client**, **MCP session**, **STDIO child process**, **HTTP connection/SSE**, and **Spring ApplicationContext**.
2. Design a **drain → close → release** sequence without arbitrarily rejecting in-flight work.
3. Use Spring Boot's **SmartLifecycle**, **DisposableBean**, or **@PreDestroy** appropriately according to resource ownership.
4. Close an HTTP MCP Client without accidentally deleting another user's session; understand how **DELETE with Mcp-Session-Id** works when supported by the MCP Server.
5. Close a STDIO MCP Client, handle stdin/stdout/stderr, and terminate application-owned child processes properly.
6. Design deadlines, timeouts, cancellation, and retries for `tools/call`, including side-effecting tools.
7. Prevent new reconnects and tool calls after application shutdown begins.
8. Test for process, session, stream, task, and executor leaks.
9. Observe and log shutdown without exposing tokens or sensitive tool payloads.

## 2. Scenario: an assistant connected to two MCP Servers

A Spring Boot **warehouse-assistant** application uses Spring AI **ChatClient** to answer inventory management questions. The app connects to:

- **local-docs-mcp over STDIO**, running via a host-launched executable/JAR and providing **resources/read** for permitted local documentation.
- **inventory-mcp over Streamable HTTP**, running as a network service, providing **tools/list**, **tools/call**, and optionally server-managed sessions.

A request may read a resource or call **get_stock** or **reserve_stock**. While a request is in flight, the platform signals the application to stop in order to deploy a new version.

~~~mermaid
flowchart LR
    USER["User"] --> API["Spring Boot API"]
    API --> CHAT["Spring AI ChatClient"]
    CHAT --> CALLBACKS["MCP ToolCallbacks / Host adapter"]
    CALLBACKS --> LOCAL["MCP Client STDIO"]
    CALLBACKS --> REMOTE["MCP Client HTTP"]
    LOCAL <-->|"stdin / stdout"| PROC["local-docs-mcp child process"]
    REMOTE <-->|"HTTP / SSE"| SERVER["inventory-mcp service"]
    SERVER --> DB[("Inventory DB")]
    API -.->|"Application shutdown"| LIFECYCLE["Shutdown coordinator"]
    LIFECYCLE -.-> LOCAL
    LIFECYCLE -.-> REMOTE
~~~

Without an orderly shutdown process, the following failures can occur:

| Symptom | Possible cause | Impact |
|---|---|---|
| Host exited, yet MCP Server JAR keeps running. | Host failed to reap child process or child spawned sub-processes. | Wastes RAM; retains permissions and file locks. |
| HTTP connections/SSE stay open. | Stream or client pool never closed. | Slow shutdown; connection leaks. |
| Server keeps unused sessions alive. | Client skipped session termination when supported, or died abruptly. | Holds cache/subscription/session state until expiry. |
| `reserve_stock` committed to DB, yet host reported timeout. | Response lost during shutdown. | Risk of duplicate retries. |
| Client reconnects right after closing. | Scheduler/retry loop unaware of shutdown state. | Opens new resources while system is stopping. |
| Bean cleanup calls both close and force-kill. | Unclear ownership and lack of idempotency. | Races, confusing logs, premature process termination. |

The goal is not guaranteeing every shutdown is graceful—crashes, power loss, or SIGKILL can still happen. The goal is **bounded, idempotent, observable best-effort termination**.

## 3. Distinguishing resources and ownership

Before writing code, inventory every resource the host creates during startup.

| Resource | Who typically creates it? | Who closes it? | Verification criterion |
|---|---|---|---|
| **MCP Client object** | Spring AI auto-configuration or application. | Bean/manager owning the client. | No new requests accepted; client closed via proper API. |
| **MCP session** | Session-enabled MCP Server at initialize. | Client/server coordinate via protocol-supported mechanism. | Session terminated or expires per policy. |
| **HTTP transport** | MCP SDK and HTTP client. | Owner of transport/pool. | Dedicated streams and pools closed. |
| **SSE stream/notification handler** | MCP Client or host. | Component that opened the stream/listener. | No remaining consumers or callbacks issuing new requests. |
| **STDIO child process** | Host or launching transport. | Component that actually owns the process. | PID exited; pipes/readers cleaned up. |
| **In-flight tool requests** | ChatClient/ToolCallback/MCP Client. | Request coordinator tracking and draining/cancelling. | Completed or classified as UNKNOWN/FAILED. |
| **Reconnect/refresh scheduler** | Host/client. | Owner of scheduled jobs. | No new connections created while closing. |
| **Shared HTTP pool/executor** | ApplicationContext/shared infrastructure. | Shared owner, not necessarily each MCP Client. | Does not break other services still using it. |
| **Caches** | Host/callback provider. | Cache owner. | No stale snapshots from old sessions/tenants reused. |

Some Spring AI starters or MCP Java SDK versions **automatically close clients and transports when beans are destroyed**. When using auto-configuration, verify your version's actual ownership model before adding extra shutdown hooks. Closing a client from multiple places is only safe if close is idempotent and steps do not race.

### 3.1. Sessions differ from connections

In Streamable HTTP, a single **MCP session** can span many POSTs while individual HTTP requests use different TCP connections. Conversely, an HTTP keep-alive connection can serve many requests without implying an MCP session exists.

In STDIO, client and server typically exchange messages over pipes tied to a long-lived process. Once the process exits, the transport cannot continue; however, whether **closing the Java MCP Client object** actually terminates the process depends on the SDK and ownership.

### 3.2. ChatClient differs from MCP Client

**ChatClient** orchestrates the model and tool callbacks. Ending a single conversation turn does not mean closing an MCP Client shared across requests. When the whole application stops, ensure `ChatClient` does not keep issuing calls against an already-closed MCP Client.

A model might emit a **second tool call** after application shutdown has already begun. Therefore, place an **admission gate** on the request coordinator/`ToolCallback`, rather than only closing the transport at the very end.

## 4. State machine for client lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING: Create transport
    CONNECTING --> READY: Initialize succeeded
    CONNECTING --> FAILED: Handshake error
    READY --> RECONNECTING: Unexpected disconnect
    RECONNECTING --> READY: Reconnect succeeded
    RECONNECTING --> FAILED: Retries exhausted
    READY --> DRAINING: Shutdown
    RECONNECTING --> DRAINING: Shutdown
    FAILED --> DRAINING: Shutdown
    DRAINING --> CLOSING: Completed or deadline expired
    CLOSING --> CLOSED: Cleanup completed
    CLOSED --> [*]
~~~

States:

- **NEW/CONNECTING:** not yet ready for normal tool calls.
- **READY:** can invoke features permitted by capabilities and policy.
- **RECONNECTING:** recovering from an unexpected error, only while the app is not shutting down.
- **DRAINING:** rejects new work; gives in-flight requests a chance to finish.
- **CLOSING:** runs protocol cleanup, closes client/transport, reaps processes.
- **CLOSED:** finished or recorded cleanup bounds; no new resources opened.
- **FAILED:** connection errored, yet still needs cleanup of any remaining resources.

**Rule 1 — Shutdown starts only once.** Use **`AtomicBoolean.compareAndSet`** or atomic state transitions to avoid running full cleanup repeatedly on multiple stop signals.

**Rule 2 — No new requests once draining begins.** Place an admission gate before **`tools/call`**, **`resources/read`**, and **`prompts/get`**. Coordinate the gate and in-flight counter with consistent atomic/locking primitives so shutdown never sees in-flight == 0 while a request just slipped past the gate.

**Rule 3 — Starting close does not mean close has finished.** If a second thread also triggers shutdown, it should await the first shutdown's future/condition rather than assuming resources are already closed.

## 5. Ordered graceful shutdown sequence

~~~mermaid
flowchart TD
    A["Receive stop signal"] --> B["Mark DRAINING"]
    B --> C["Stop new requests/tool calls"]
    C --> D["Stop reconnect, refresh, poller"]
    D --> E{"In-flight completed?"}
    E -- Time remaining --> F["Wait with bounded timeout"]
    F --> E
    E -- Done --> G["Protocol cleanup if supported"]
    E -- Expired --> H["Cancel wait; record UNKNOWN status if needed"]
    H --> G
    G --> I["Close MCP Client/streams"]
    I --> J["Close transport; reap child process"]
    J --> K["Clean up owned executor/cache/telemetry"]
    K --> L["Record CLOSED or cleanup incomplete"]
~~~

Reference sequence:

1. **Mark DRAINING** in the registry/manager.
2. **Stop accepting new work**, including API ingress and new tool callbacks proposed by the model.
3. **Cancel reconnects, polling, and scheduled refreshes** so no new resources open during close.
4. **Await in-flight calls** within an allotted window.
5. If time expires, **stop waiting or send best-effort cancellation**, marking tasks without definitive outcomes as uncertain.
6. **Unsubscribe/terminate sessions** if protocol, SDK, and connection still allow it.
7. **Close the MCP Client** and owned streams/transports.
8. For STDIO, **wait for child exit**, terminating and force-killing if needed per policy.
9. **Clean up executors/caches and record metrics**.

Exact ordering can vary across SDKs: **`client.close`** may close transports and processes itself, or require the transport to remain alive while sending final messages. Respect **the ownership contract and version-specific lifecycle APIs**; never close a transport before sending a message that depends on it.

### 5.1. Use a global deadline instead of adding multiple timeouts

If the platform grants at most **25 seconds** to stop, and code waits 20 seconds each for draining, closing clients, waiting on processes, and shutting down executors, total duration will far exceed the budget.

Design a **shared deadline**:

~~~text
T_shutdown = stop signal
Budget = 25 seconds

0s–1s:   stop admission, reconnect, and timers
1s–12s:  drain in-flight calls
12s–16s: best-effort unsubscribe/session close
16s–21s: close client/transport
21s–24s: wait/terminate process if needed
24s–25s: verify, metrics, final log
~~~

Numbers are illustrative only. Every step must consume **`remaining time`** from the same deadline rather than resetting the clock. The application deadline should be shorter than the orchestrator/OS force-kill grace period.

## 6. Shutdown hooks in Spring Boot

Spring Boot invokes lifecycle callbacks when **`ApplicationContext` closes cleanly**.

| Mechanism | Role | When to use |
|---|---|---|
| **SmartLifecycle** | Phased start/stop; supports stop callbacks. | Need to block new work early and coordinate multiple clients. |
| **DisposableBean.destroy()** | Bean destruction callback. | Bean directly owns a client or transport. |
| **@PreDestroy** | Cleanup at end of bean lifecycle. | Simple, short, bounded close logic. |
| **Bean destroyMethod/AutoCloseable** | Spring calls configured close method. | Resource exposes its own close method. |
| **ContextClosedEvent** | Signals ApplicationContext closing. | Notify components to stop spawning tasks; does not replace dispose. |
| **`server.shutdown: graceful`** | Web server stops new requests and drains active ones within limits. | HTTP hosts, though it does not close MCP children automatically. |

**Do not attach three separate callbacks closing the same client without clear ownership and idempotency.** For client beans created by Spring AI auto-configuration, verify how the framework manages lifecycle before adding manual cleanup.

### 6.1. Graceful HTTP host

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

This is Spring Boot configuration in releases supporting graceful shutdown. It **does not automatically guarantee all MCP Clients, SSE streams, remote sessions, and STDIO children have stopped**. Spring lifecycle phases and orchestrator deadlines must align.

For a pure STDIO host without a web server, graceful HTTP settings may not apply, yet closing `ApplicationContext` and MCP resources remains essential.

### 6.2. SmartLifecycle and phases

Normally, **higher phases start later and stop earlier than lower phases**, though bean dependencies can alter ordering. One design pattern:

~~~text
High phase: block ingress, tool admission, and reconnect
    ↓
Middle phase: drain workflows and in-flight tool requests
    ↓
Low phase: close MCP Client, transport, process
~~~

This is an application design, not guaranteed default phases of Spring AI. If closing requires an executor to complete futures, **never shut down that executor before cleanup callbacks finish running**.

### 6.3. Example `@PreDestroy` with clear ownership

~~~java
@Component
public final class McpClientShutdownOwner {

    private final ManagedMcpClients clients;
    private final AtomicBoolean closed = new AtomicBoolean(false);

    public McpClientShutdownOwner(ManagedMcpClients clients) {
        this.clients = clients;
    }

    @PreDestroy
    public void stop() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }
        clients.stopAcceptingNewCalls();
        clients.closeAllWithin(Duration.ofSeconds(10));
    }
}
~~~

**`ManagedMcpClients` is an application-created abstraction**, not a built-in Spring AI/MCP SDK type. This code demonstrates **ownership and idempotency**; the manager must also handle draining, reconnects, sessions, and processes as detailed below. If the starter already manages close, adjust so two owners do not compete.

## 7. Application shutdown coordinator

A useful manager tracks:

- The list of **clients, transports, and processes owned by the manager itself**.
- **In-flight request** counters and admission gates.
- **Notification subscriptions, SSE streams, and reconnect tasks**.
- **Server-issued Session IDs** if MCP sessions are used.
- **Deadlines and fail-safe policies**.
- **Close outcomes** for verification in logs, metrics, and tests.

### 7.1. Illustrative interface

~~~java
// Illustrative application interface, NOT an MCP SDK API.
public interface ManagedMcpConnection {
    String name();
    void rejectNewRequests();
    void stopReconnectAndPolling();
    boolean awaitInFlight(Duration remaining) throws InterruptedException;
    void cancelPendingRequests();
    void unsubscribeBestEffort(Duration remaining);
    void terminateServerSessionBestEffort(Duration remaining);
    void closeClientAndTransport(Duration remaining);
    void stopOwnedProcessIfAny(Duration remaining);
}
~~~

A **STDIO** implementation handles pipes/processes; a **Streamable HTTP** implementation handles SSE/sessions/HTTP resources. For shared HTTP pools, use a shared owner or reference counting so resources still used elsewhere are not closed prematurely.

### 7.2. Coordinator with deadline and idempotency

~~~java
// Java-like PSEUDOCODE.
// remaining(deadline), safely(...), and recordFailure(...)
// are helpers to implement, not Spring AI APIs.
public final class McpShutdownCoordinator {

    private final AtomicBoolean shuttingDown = new AtomicBoolean(false);
    private final List<ManagedMcpConnection> connections;

    public McpShutdownCoordinator(List<ManagedMcpConnection> connections) {
        this.connections = List.copyOf(connections);
    }

    public void shutdown(Duration maxDuration) {
        if (!shuttingDown.compareAndSet(false, true)) {
            return;
        }

        long deadline = System.nanoTime() + maxDuration.toNanos();

        for (var connection : connections) {
            safely(connection.name(), "reject",
                connection::rejectNewRequests);
            safely(connection.name(), "stopReconnect",
                connection::stopReconnectAndPolling);
        }

        for (var connection : connections) {
            try {
                boolean drained =
                    connection.awaitInFlight(remaining(deadline));
                if (!drained) {
                    connection.cancelPendingRequests();
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                connection.cancelPendingRequests();
                break;
            } catch (RuntimeException e) {
                recordFailure(connection.name(), "drain", e);
            }
        }

        for (var connection : connections) {
            safely(() -> connection.unsubscribeBestEffort(
                remaining(deadline)
            ));
            safely(() -> connection.terminateServerSessionBestEffort(
                remaining(deadline)
            ));
            safely(() -> connection.closeClientAndTransport(
                remaining(deadline)
            ));
            safely(() -> connection.stopOwnedProcessIfAny(
                remaining(deadline)
            ));
        }
    }
}
~~~

This expresses **intent**, not a drop-in compilable Java class: `safely` overloads, `remaining`, and logging must be implemented. Production code must ensure:

1. **`remaining(deadline)`** never returns negative values.
2. Every blocking operation is bounded or interruptible.
3. One client failing does not block cleaning up other clients when safe.
4. On interruption, code records it and preserves/handles the interrupt flag properly.
5. Independent clients can be cleaned up concurrently under a shared budget, avoiding races on shared resources.
6. While shutdown is in progress, a second caller must not assume resources are already closed merely because the flag is set.

### 7.3. Report success based on final state

A log saying **`client.close` returned** does not prove the child process exited or the HTTP SSE stream closed. Define success by observable criteria: **new requests blocked, no owned streams open, client closed, process exited**. If the deadline expires while a process stays alive, log **`forced termination/cleanup incomplete`** explicitly.

## 8. Closing STDIO MCP Clients and reaping child processes

With STDIO, the MCP Client typically spawns the server with `command`/`args` and exchanges JSON-RPC over child **`stdin`/`stdout`**; **`stderr`** carries logs. The exact behavior of `client.close` depends on **whether the SDK owns the process and waits for exit**.

### 8.1. Desired close order

~~~mermaid
sequenceDiagram
    autonumber
    participant APP as Spring Boot Host
    participant M as MCP Client Manager
    participant T as STDIO Transport
    participant P as MCP Child Process
    APP->>M: Begin shutdown
    M->>M: Reject new calls, stop retry
    M->>M: Drain/timeout in-flight
    M->>T: Close via SDK owner API
    T->>P: Close stdin / EOF if applicable
    P-->>T: Process exit if EOF handled
    T-->>M: Streams/process completion
    alt Child does not exit within grace deadline
        M->>P: Terminate if process is owned
        P-->>M: Exit or forced termination
    end
    M-->>APP: Cleanup result
~~~

Closing the child's **`stdin`** write end sends EOF and prompts the server to exit if written to terminate when input ends. However, **there is no guarantee every MCP Server exits immediately on EOF**; it may still have threads, scheduled jobs, or background tasks.

If the **MCP SDK launched the child**, call the SDK's close API first. Never instantiate a second `ProcessBuilder` or manually close pipes still managed by the SDK.

### 8.2. Do not mix stderr into MCP stdout

During shutdown, if the MCP Server prints:

~~~text
[WRONG - stdout]
Shutting down MCP Server...
{"jsonrpc":"2.0","id":42,"result":{...}}
~~~

the client may try to parse the diagnostic line as JSON-RPC and fail. **`stdout` is the protocol channel**; child logs must go to **`stderr`** or a separate sink. Never enable **`redirectErrorStream(true)`** in `ProcessBuilder` when stdout carries the protocol.

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java", "-jar", "/opt/mcp/local-docs-mcp.jar"
);

builder.redirectErrorStream(false);
builder.redirectError(ProcessBuilder.Redirect.INHERIT);

Process process = builder.start();
// Illustrates when the application owns the process.
// If the MCP SDK already created the process, DO NOT start another process.
~~~

This illustrates **separating stderr**, not a complete MCP STDIO transport.

### 8.3. Terminating an application-owned process

~~~java
void stopOwnedProcess(Process child) {
    if (child == null || !child.isAlive()) {
        return;
    }

    // Prefer letting the SDK close the MCP transport/stdin first.
    try {
        if (child.waitFor(3, TimeUnit.SECONDS)) {
            return; // Child exited gracefully.
        }

        child.destroy(); // Request termination.
        if (child.waitFor(2, TimeUnit.SECONDS)) {
            return;
        }

        child.destroyForcibly();
        if (!child.waitFor(2, TimeUnit.SECONDS)) {
            recordIncompleteTermination(child.pid());
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        child.destroy();
        recordInterruptedShutdown(child.pid());
    }
}
~~~

`record...` methods are application helpers, and this snippet only illustrates process termination. In production, compute wait times from the **shared deadline** rather than adding 3 + 2 + 2 seconds per process and blowing the budget. Exact `destroy`/`destroyForcibly` behavior also depends on the OS and Java runtime.

**Terminate only processes verified to be owned by you.** If an MCP Server is a shared daemon, closing a client does not authorize stopping the daemon. Never run commands killing all `java.exe` processes or anything matching `mcp`.

### 8.4. A child process may spawn sub-processes

Stopping a parent process does not always terminate all sub-processes. In Java, **`ProcessHandle.descendants()`** helps inspect descendants, though you must verify ownership, avoid races, and never kill external processes. For strict guarantees, use OS process groups, Windows Job Objects, or container process isolation where supported by the platform.

Besides processes, reclaim:

- The `stdin` pipe sending JSON-RPC.
- Threads/subscribers reading `stdout`.
- Consumers draining `stderr` if present.
- Pending request maps and notification listeners.
- Transport scheduled jobs.

Never hold a lock while waiting for a reader thread if that thread needs the same lock to exit—that causes deadlocks.

## 9. Closing Streamable HTTP MCP Clients and sessions

With **Streamable HTTP**, the client uses HTTP POST to the MCP endpoint; responses may be JSON or SSE depending on method and transport. Some servers manage **MCP sessions**, while others run **stateless**.

### 9.1. Server-issued `Mcp-Session-Id`

A session-enabled MCP Server may issue the **`Mcp-Session-Id`** header in the initialize response. The client retains the server-issued ID and sends it per protocol rules on subsequent requests.

In protocol versions supporting session termination, the client may request session deletion via **HTTP DELETE** to the MCP endpoint carrying **`Mcp-Session-Id`**, **if supported by the server**. Example:

~~~http
DELETE /mcp HTTP/1.1
Host: inventory.example.org
Mcp-Session-Id: server-issued-session-id
MCP-Protocol-Version: 2025-06-18
Authorization: Bearer <valid-token>
~~~

Version **2025-06-18** is illustrative only, not claiming to be the latest. There is **no guarantee every MCP Server implements DELETE**. A server may respond **`405 Method Not Allowed`** if clients are not permitted to terminate sessions explicitly. A **`404`** can mean the session no longer exists, expired, or had an invalid ID. Handle per contract without leaking session IDs or tokens in logs.

**`Mcp-Session-Id` is not an access token.** Never use someone else's privileges to delete a session, and never fabricate IDs for stateless servers.

### 9.2. HTTP client close order

1. Stop issuing new `tools/call`, `prompts/get`, and `resources/read` requests.
2. Drain/cancel active POSTs within the deadline.
3. If resource subscriptions were registered and the connection is still valid, send best-effort **`resources/unsubscribe`** per SDK.
4. Stop/close SSE streams and notification consumers owned by the client.
5. Request MCP session termination if the server issued an ID and supports DELETE.
6. Close client transports/HTTP resources owned by the application.
7. Clear session IDs, cached capabilities/tool metadata, and listeners from the old session.

Whether SSE streams close before or after DELETE depends on the SDK's transport needs; **do not close the entire transport before sending DELETE** if that request must reach the server. In some SDKs, `client.close` handles the entire sequence automatically.

### 9.3. Sessions differ from connection pools

**Closing an MCP session** does not necessarily mean closing the entire **HTTP connection pool** if that pool is shared with other services. Conversely, closing the pool before session cleanup can prevent DELETE from being sent.

~~~text
MCP Client A ─┐
              ├─ Shared HTTP client/pool ─ other services
MCP Client B ─┘

Close A → clean up A's requests/session
Close B → clean up B's requests/session
Close pool → executed only by shared owner when no consumers remain
~~~

Actual wiring depends on the SDK transport and configured `WebClient`/`HttpClient`. Never close a shared resource inside every `session.close` call.

### 9.4. Stateless Streamable HTTP

Stateless servers typically do not issue **`Mcp-Session-Id`**. Shutdown then focuses on:

- Stopping new requests, retries, and polling.
- Draining/cancelling in-flight HTTP POSTs.
- Closing SSE responses/GET streams if supported in that mode.
- Closing the MCP Client, transport, and **owned** HTTP pools.
- Removing callbacks/listeners and connection caches.

**Do not invent a session DELETE** when the server never issued a session. Stateless does not mean no slow requests exist: a long-running HTTP POST still needs a shutdown policy.

## 10. In-flight tool calls: drain, cancel, unknown

When the application stops, a tool call may be queued, in transit, running on the backend, already committed, awaiting response delivery, or being woven into an answer by `ChatClient`.

| Work type | Example | Policy on shutdown |
|---|---|---|
| **Read / idempotent** | `get_stock`, `resources/read`, `prompts/get`. | Let finish within grace period; if expired, cancel and report data unavailable. |
| **Idempotent write** | `reserve_stock` with transaction/key. | Query status afterward; retry with the same key after restart if policy allows. |
| **Non-idempotent write** | `confirm_dispatch` without duplicate guard. | Never auto-retry if response lost; require reconciliation. |
| **Long-running job** | Multi-minute report generation. | Use job IDs and durable backend state instead of holding calls open indefinitely. |
| **Subscription / stream** | `resources/subscribe`, GET SSE. | Unsubscribe/close consumers and listeners via proper APIs. |

### 10.1. Cancellation is not rollback

~~~text
T0: Host sends reserve_stock(SKU-18, 5)
T1: MCP Server commits successfully in database
T2: Host starts shutdown
T3: HTTP stream closes before host receives response
T4: User receives no confirmation result
T5: User retries
~~~

If the service lacks an idempotency key, the transaction may execute twice. **Cancelling a Future/Mono, closing an HTTP connection, or sending cancellation does not prove the backend never executed**.

For side-effecting tools, enforce:

- An **idempotency key** generated by a trusted component.
- Transactions/outcome persistence keyed by that key on the backend.
- An operation ID for post-restart status queries/reconciliation.
- Stopping blind retries when state is unknown.
- Distinguishing **SUCCEEDED**, **FAILED**, and **UNKNOWN**.

### 10.2. MCP cancellation notification

Some MCP versions define **`notifications/cancelled`** to inform the peer that a pending request's result is no longer needed, as supported by the SDK. Sending the notification **does not force the backend to halt immediately**, and not every SDK emits it automatically when a Future is cancelled.

Never send cancellations after the transport has already closed; notifications can also be lost during shutdown. The system still needs timeouts, idempotency, and transaction-state checks.

### 10.3. ChatClient can emit a new tool call mid-conversation

~~~text
User → LLM → tool get_stock
           → tool result
           → LLM → tool reserve_stock
           → tool result → final answer
~~~

If shutdown starts right after `get_stock`, the **new `reserve_stock` call** must pass through the admission gate and may be rejected, even though it belongs to a conversation turn started before shutdown. When an answer cannot complete, return an appropriate interrupted status; never fabricate business data.

## 11. Subscriptions, listeners, and scheduled tasks

An MCP Client holds more than request-response calls. It may hold:

- **`resources/subscribe`** registrations and notification payloads.
- Open GET SSE or streaming responses.
- Listeners for **`notifications/tools/list_changed`**, **`notifications/resources/list_changed`**, **`notifications/prompts/list_changed`**.
- Notification-triggered refresh schedulers.
- Reconnect/heartbeat tasks.
- Cached tool callbacks, prompt/resource metadata, and session capabilities.

During shutdown:

1. Stop schedulers that issue requests or retries.
2. Mark cached callbacks/sessions invalid.
3. Best-effort **`resources/unsubscribe`** if subscriptions exist and SDK allows.
4. Close local subscriptions/SSE consumers.
5. Unregister listeners so they do not call into destroyed beans.
6. Shut down executors **after** cleanup tasks requiring those executors complete.

**Do not invent an unsubscribe method for `tools`/`prompts` `list_changed`**, as those notifications do not carry per-client subscriptions requiring a dedicated unsubscribe RPC by default.

### 11.1. Prevent reconnects from reopening clients during shutdown

A classic bug sequence:

~~~text
Client loses connection → schedule reconnect in 2 seconds
Shutdown → close client
Timer fires → creates new client → spawns new STDIO process
~~~

The manager must check shutdown state both when scheduling and immediately before connecting:

~~~java
// Pseudocode, not an MCP Java SDK API.
void scheduleReconnect() {
    if (shuttingDown.get()) {
        return;
    }

    scheduler.schedule(() -> {
        if (shuttingDown.get()) {
            return;
        }
        connectIfAllowed();
    }, retryDelay);
}
~~~

Beyond the boolean flag, synchronize **new client registration**: a reconnect started just before shutdown might finish after shutdown scans the client list. Without a registration gate, the newly created resource may escape cleanup.

### 11.2. Late-arriving notifications

When the server emits **`prompts/list_changed`** just as the client is closing, a callback could fire and try to call `prompts/list` on a closed transport. Solutions:

- Ignore notifications once in `DRAINING`.
- Cancel queued refresh tasks.
- Never start new retries during `CLOSING`.
- Separate expected-on-close errors from unexpected runtime errors.
- Unregister listeners/consumers after appropriate draining.

## 12. Spring AI auto-configuration and MCP SDK ownership

Across Spring AI releases, MCP Clients may be **auto-configured** by a starter, built by a factory, or assembled manually by the app. The MCP Java SDK provides sync/async client types and close APIs that vary by release. **Never assume one method name, return type, or process-termination behavior holds across all versions**.

### 12.1. Spring-managed clients

~~~text
Spring ApplicationContext
  ├── Spring AI MCP Client starter / auto-config
  │     ├── MCP Client object(s)
  │     ├── transport(s)
  │     └── lifecycle/destroy hooks if supported
  └── ChatClient + ToolCallbacks
~~~

Verify:

- Which clients/transports are owned by Spring.
- Whether the SDK automatically reaps STDIO children.
- Whether HTTP sessions are terminated when supported.
- Whether close waits for in-flight requests.
- Whether the app needs an additional **admission/drain coordinator**.

If the starter closes resources itself, the application may only need to layer on **rejecting new calls and draining**, leaving low-level disposal to the starter. Never create two owners closing the same instance without checking SDK behavior first.

### 12.2. Application-created clients

~~~text
Application-owned MCP Client manager
  ├── Create/initialize per transport
  ├── Register callbacks with host
  ├── Track in-flight/retry/session
  ├── Reject new requests while draining
  └── SDK close → verify process/stream
~~~

The manager bears full responsibility for resources it creates. Do not instantiate a new MCP Client for every `ChatClient` request unless explicitly required; doing so increases session churn, process overhead, and leak risks.

### 12.3. Sync vs. async close

**Sync client:** a close method may block or merely initiate cleanup depending on the SDK. Enforce a deadline and wait for final state within bounds.

**Async client:** close may return **`Mono`** or **`CompletionStage`**. Subscribe/await per API so cleanup actually executes. **An unsubscribed `Mono` does not mean close completed.** At the same time, never call `block()` on a reactive event loop and deadlock. If shutdown must wait, run on an appropriate scheduler/context.

~~~java
// Pseudocode, not a standard SDK API.
CompletionStage<Void> closeAsync(ManagedClient client) {
    client.rejectNewRequests();

    return client.awaitInFlight()
        .thenCompose(ignored -> client.closeTransportAsync())
        .whenComplete((ignored, error) ->
            metrics.recordClose(client.name(), error)
        );
}
~~~

Even a completed Future does not prove the remote server deleted its session if the server lacks DELETE support. Distinguish **local cleanup** from **remote session termination**.

## 13. Security when closing clients and processes

| Subject | Risk | Mitigation |
|---|---|---|
| **STDIO child** | Keeps running with file/secret access after host stops. | Reap owned processes; enforce least-privilege OS permissions. |
| **Command/args** | Tokens exposed in command lines and logs. | Keep secrets out of command lines whenever safer mechanisms exist. |
| **HTTP session ID** | Treated as a token or logged verbatim. | Treat as sensitive metadata; mask in logs. |
| **Bearer token** | Leaked in DELETE/POST errors, traces, or telemetry. | Redact `Authorization`; never log credentials. |
| **Shared process** | Accidentally killing another app's process. | Verify ownership; never kill by generic process name. |
| **Shared HTTP pool** | Close breaks other services. | Clear ownership and reference counting. |
| **Write tools** | Response cancelled despite DB commit. | Idempotency, reconciliation, and audit. |
| **Client caches** | Reusing stale sessions/capabilities. | Invalidate or revalidate on reconnect/restart. |

**Closing an MCP session does not revoke tokens.** If credentials stay valid after the host stops, enforce separate credential lifetimes. And with remote MCP Servers, a client must terminate **only its own session**; never invoke an administrative "shutdown server" tool to stop a shared service.

## 14. Shutdown logging and metrics

A system with multiple MCP Clients must know **which clients closed** and **which resources remain alive**.

### 14.1. Structured logs

~~~text
event=mcp_shutdown_start connection=local-docs transport=stdio inFlight=2
event=mcp_shutdown_drained connection=local-docs remaining=0
event=mcp_process_exit connection=local-docs exitCode=0 forced=false
event=mcp_shutdown_start connection=inventory transport=http inFlight=1
event=mcp_session_delete connection=inventory result=unsupported_405
event=mcp_transport_closed connection=inventory
event=mcp_shutdown_finished totalMs=4820 status=PARTIAL_GRACEFUL
~~~

**PARTIAL_GRACEFUL** in this example means local resources were cleaned up while the server did not support optional session DELETE. That is not necessarily a severe error if the server expires sessions by design. Distinguish **unsupported optional feature** from **broken cleanup**.

Never log access tokens, full session IDs, private tool payloads, or sensitive arguments.

### 14.2. Relevant metrics

| Metric | Meaning |
|---|---|
| **`mcp_client_active`** | Number of active clients remaining. |
| **`mcp_inflight_requests`** | In-flight requests at shutdown start. |
| **`mcp_close_duration`** | Close duration by transport. |
| **`mcp_session_delete_result`** | Success, unsupported, or error. |
| **`mcp_owned_child_alive`** | Application-owned child processes still alive. |
| **`mcp_shutdown_forced_total`** | Count of forced process terminations. |
| **`mcp_reconnect_after_draining_total`** | Reconnect attempts occurring after shutdown began. |

Never use `userId`, `sessionId`, or full URIs as metric labels due to high cardinality and sensitivity.

## 15. Common shutdown bugs

| Symptom | Cause | Fix |
|---|---|---|
| Host exits, Java child keeps running. | SDK does not own child or server ignores EOF. | Verify owner; bounded graceful → terminate → force. |
| New process spawns right after close. | Reconnect loop still running. | Mark DRAINING first, cancel timers, guard registration race. |
| Remote session stays alive. | DELETE unsupported or never sent. | Check ID, 405/404, server expiry settings. |
| Client loses response after write tool. | Cancellation does not roll back. | Implement idempotency and reconciliation. |
| App hangs in `client.close`. | Stream/future waits forever, deadlock. | Enforce deadlines, close streams, use right schedulers. |
| Shutdown hook runs twice. | Multiple owners / duplicate callbacks. | Single owner, idempotency. |
| Server logs break STDIO JSON-RPC. | Writing to stdout or merging stderr. | Send logs to stderr. |
| HTTP pool stays alive after `client.close`. | Shared pool or different owner. | Distinguish shared resources from leaks. |
| Closing MCP client breaks other services. | Accidentally closing shared pool. | Close only at final owner. |
| Client receives `list_changed` and refreshes after close. | Listener/scheduler still active. | Unregister listeners and check state. |
| SIGKILL skips `@PreDestroy`. | OS forced termination. | Best-effort cleanup, TTLs, and durable recovery. |
| Mock close tests pass yet prod leaks PIDs. | Never tested real processes. | Add integration tests verifying process exit. |
| Reconnect reuses stale session ID. | Cache/state not reset. | Re-run initialize and session negotiation. |
| Timeout turned into "out of stock." | Wrong error classification in host. | Report unverified; never fabricate data. |

## 16. Multi-layer shutdown testing

**Unit-testing `close()` mocks is not enough.** You must test with real MCP Clients, transports, and MCP Servers.

### 16.1. Test matrix

| ID | Setup | Expected outcome |
|---|---|---|
| **L01** | Start STDIO client, initialize. | Child process has clear PID and ownership. |
| **L02** | Shutdown with no active requests. | Client closes; child exits within grace deadline. |
| **L03** | Shutdown while `resources/read` is running. | Bounded drain/cancel; no fabricated content. |
| **L04** | STDIO child ignores EOF. | Terminated/force-killed with accurate status logged. |
| **L05** | Server logs during shutdown. | Logs hit stderr; stdout stays pure MCP. |
| **L06** | Child spawns subprocesses. | Owned descendants reaped per policy. |
| **L07** | HTTP server issues session ID and supports DELETE. | Session terminated with right ID and auth. |
| **L08** | DELETE returns 405. | No crash; transport closed and optional unsupported logged. |
| **L09** | Stateless server issues no session ID. | Sends neither DELETE nor fabricated IDs. |
| **L10** | Open HTTP SSE stream. | Consumer/transport closed within deadline. |
| **L11** | `reserve_stock` commits, response lost. | Records UNKNOWN; retry only via idempotency/reconciliation. |
| **L12** | Reconnect timer scheduled before shutdown. | No new client/process spawned while draining. |
| **L13** | Late notification arrives. | No new refresh request triggered. |
| **L14** | Two threads invoke shutdown. | Idempotent; no double-kill or wrong-owner close. |
| **L15** | One client's close hangs. | Bounded by deadline; other clients still cleaned up safely. |
| **L16** | Shutdown during initialize. | Unready connections/transports reclaimed. |
| **L17** | HTTP pool shared with other services. | Closing MCP client does not disrupt other services. |
| **L18** | Normal `ApplicationContext` close. | Lifecycle callbacks and final metrics execute. |
| **L19** | Process forcibly killed. | Never assumes callbacks ran; recovery/expiry handles it. |
| **L20** | Host restarts after shutdown. | Never reuses stale sessions; reinitializes/rediscovers cleanly. |

### 16.2. Unit-testing action order

Use a fake **`ManagedMcpConnection`** recording invoked methods:

~~~text
Expected order:
  rejectNewRequests
  stopReconnectAndPolling
  awaitInFlight
  [cancelPendingRequests if expired]
  unsubscribeBestEffort
  terminateServerSessionBestEffort
  closeClientAndTransport
  stopOwnedProcessIfAny
~~~

Add tests where **`unsubscribe`** fails yet transport close still runs, where two threads shut down concurrently, where remaining deadline is zero, where the thread is interrupted, and where shared pools/processes are not owned.

### 16.3. STDIO integration tests

Use a test MCP Server capable of:

- Running a slow tool call that finishes cleanly.
- Simulating a hung tool returning no response.
- Logging to stderr.
- Refusing to exit on EOF.
- Spawning a child subprocess in an isolated environment.

Record the PID and verify process exit after shutdown within timeout. Never kill processes belonging to users or other applications. Do not check only the host's JVM thread count, since child processes run independently.

### 16.4. Streamable HTTP integration tests

Use a test MCP Server supporting modes:

1. Issuing **`Mcp-Session-Id`** and supporting session termination.
2. Returning **`405`** on DELETE.
3. Stateless, issuing no session ID.
4. Keeping a long-lived SSE stream open.
5. Providing a slow read tool and a write tool with an idempotency key.

Inspect requests/responses on the wire, headers, tokens, and permissions. After closing, verify old session IDs are never reused and no retries occur while draining.

### 16.5. End-to-end via ChatClient

Use a fake model producing deterministic tool calls:

~~~text
User → ChatClient → tool get_stock
     → MCP Client → MCP Server → tool result
     → ChatClient → final response
~~~

Trigger shutdown while the tool is running:

- Finishes within grace: host processes the result per policy.
- Exceeds grace: host reports interruption without fabricating inventory.
- Model emits a new tool call after `DRAINING`: callback rejects safely.
- Verify in-flight count drops to 0 or records `UNKNOWN` for reconciliation.

## 17. Hands-on exercise: shutting down a dual-transport warehouse assistant

Build a Spring Boot host using two MCP Clients:

- **local-docs-mcp over STDIO**: documentation or sandboxed file-reading tool.
- **inventory-mcp over Streamable HTTP**: `get_stock`, optionally issuing a session ID.

### Implementation requirements

1. Identify the bean/manager owning each client, transport, process, and session.
2. Create a shared **`DRAINING`** state blocking new requests.
3. Track in-flight calls against a global deadline.
4. Stop reconnect/refresh timers before closing.
5. For STDIO, use the matching SDK close API, verify child exit, and add a termination fallback for owned processes.
6. For HTTP, check whether initialize returned `Mcp-Session-Id`; terminate the session only if present and supported by the server.
7. Close SSE/subscriptions and listeners before releasing transports.
8. Separate expected-on-shutdown errors from business errors.
9. Test mid-flight tools, reconnect races, DELETE 405, non-exiting children, and double shutdown.
10. Wire `ChatClient` to verify no new tool calls execute after `DRAINING` and no guessed results are returned on disconnect.

### Suggested budget

~~~text
Application is given 20 seconds:

0–1s:   DRAINING + stop admission/retry
1–10s:  wait in-flight
10–14s: best-effort unsubscribe/session close
14–18s: close client/transport, terminate if needed
18–20s: verify exits, metrics, final log

Every step uses remaining deadline, without adding unbounded timeouts.
~~~

If a business job exceeds the grace period, use a **job ID + durable backend state** with status polling instead of holding tool requests open indefinitely.

### Self-check questions

**Q1.** Does calling `close` on an MCP Client always guarantee the STDIO Server child exits?

**Hint:** there is no universal guarantee. Check whether the SDK/transport owns the process and verify actual exit.

**Q2.** If an HTTP server does not issue `Mcp-Session-Id`, should the client invent an ID and send DELETE at shutdown?

**Hint:** no. Never fabricate sessions; only terminate sessions when the server genuinely issued one and the contract permits it.

**Q3.** Why can closing the transport before DELETE or unsubscribe be wrong?

**Hint:** those protocol requests need a live channel. Perform best-effort protocol cleanup first unless the SDK bundles that order inside `close`.

**Q4.** If the host loses the response after `reserve_stock` commits, can it conclude the business operation failed?

**Hint:** no. Status is `UNKNOWN` until reconciled; use idempotency to prevent duplicates.

**Q5.** What risk arises if a reconnect scheduler fires while `CLOSING`?

**Hint:** spawning a brand-new client, session, or process. Block it via shutdown state and synchronization at registration.

**Q6.** Should you kill all Java processes to clean up MCP Servers?

**Hint:** no. Stop only processes verified to be owned by you; use OS isolation where needed.

**Q7.** Does closing an SSE stream mean the MCP session was deleted?

**Hint:** no. Streams/connections and sessions are separate; sessions may still require DELETE or expiry.

## 18. Summary

1. **MCP Client, session, transport, process, stream, and Spring beans are distinct resource layers** with separate owners.
2. **Stop accepting new requests/tool calls before closing connections** so work is not created mid-shutdown.
3. **Drain with a deadline**; once expired, stop waiting and record uncertain status when needed rather than fabricating results.
4. **Side-effecting tools require idempotency/reconciliation**, because cancellation or disconnection never guarantees rollback.
5. **Spring Boot lifecycle callbacks aid cleanup**, but do not automatically prove every STDIO child or HTTP session was cleaned up.
6. **STDIO processes must be reaped per ownership**, preferring SDK close, waiting for graceful exit, then terminating/forcing if needed.
7. **Streamable HTTP sessions** may support **DELETE with `Mcp-Session-Id`**; do not apply this to stateless servers with no ID.
8. **SSE streams and HTTP pools are not MCP sessions**; never close a shared pool while other services still rely on it.
9. **Listeners, subscriptions, and retry/reconnect loops must stop**, preventing new connections from opening after close.
10. **Close must be idempotent, observable, and backed by integration tests** verifying final sessions, streams, and processes.
11. **Security applies during shutdown too**: never leak tokens, kill unowned processes, or reuse stale session caches.
12. **`ChatClient` must respect `DRAINING`**, including new tool calls proposed by the model mid-conversation.

When shutdown lifecycle is managed properly, **SPRING_AI_MCP** operates reliably from development to production: MCP Clients close cleanly, sessions and transports follow actual capabilities, application-owned child processes are reclaimed, and critical tool calls retain safe tracking and recovery when the system stops.
