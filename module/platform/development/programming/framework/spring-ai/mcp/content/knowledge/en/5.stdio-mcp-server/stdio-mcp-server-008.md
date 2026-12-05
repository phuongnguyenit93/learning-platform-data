# Shutting Down the Server Process and Releasing Resources Safely

A **STDIO MCP Server** is typically a Java process launched by a host application or MCP Client. While running, the process exchanges Model Context Protocol (MCP) messages over the two standard streams, executes business tools, and may read resources or serve prompts. When a session ends, closing the chat window or disconnecting the Client **does not automatically prove** that all Java threads, database connections, background tasks, and write operations have terminated safely.

This lesson belongs to the **Building Your First MCP Server over STDIO** chapter of the **SPRING_AI_MCP** module. Its goal is to structure the MCP Server lifecycle in Spring Boot, distinguish closing a connection from exiting a process, clean up resources with clear ownership, and verify failure modes when a Client disconnects abruptly. These principles also prepare you for integrating Spring AI `ChatClient`, enforcing access control, and handling `tools/call` failures.

## 1. What Does a STDIO MCP Server Own?

Suppose you build a Server exposing two tools:

- `lookup_order_status(orderId)`: reads order data, potentially calling an API or database.
- `create_support_ticket(orderId, requestId)`: creates a support ticket and requires idempotency.

The application might also serve shipping policy resources and customer reply prompts. Depending on the implementation, the Server may hold the following resources:

| Resource | Who may own it? | Risk when closed improperly |
| --- | --- | --- |
| STDIO streams and MCP transport | MCP Java SDK / Spring AI auto-configuration | In-flight requests truncated, missing responses, hung Client |
| MCP Server session/handler | SDK, Starter, and Spring container | Callbacks run after objects are already disposed |
| Executors, schedulers, custom threads | Application code or Spring-managed beans | JVM refuses to exit, or tasks are aborted mid-flight |
| HTTP clients, sockets, connection pools | Application beans or shared libraries | Leaked sockets, lingering background tasks |
| `DataSource`, transactions, caches | Usually managed by Spring Boot and beans | Connections killed while transactions are still committing |
| File streams, watchers, temporary files | Tool handlers / resource providers | Open file handles or unflushed data lost |
| Tracing, log appenders, metrics exporters | Observability stack | Final logs/traces lost or shutdown blocked |
| Secondary child processes spawned by tools | Owned by the tool/service itself | Orphan processes keep running after the MCP Server dies |

**Ownership principle:** whichever component creates a resource must define which component closes it. If Spring already manages the lifecycle of a `DataSource` or `MCP Server` bean, do not close it manually in multiple places. If a tool creates its own `ExecutorService` via `Executors.newFixedThreadPool` without registering it as a lifecycle-managed bean, it needs an explicit cleanup method.

Two practical rules:

1. Every long-lived allocated resource must have a well-defined **creation point, closing point, and wait timeout**.
2. Cleanup must be **safe to invoke repeatedly (idempotent)** or guard against duplicate calls, because multiple shutdown triggers may fire together.

## 2. Target Lifecycle: Stop Accepting Work, Drain In-Flight Work, Then Close

Never collapse shutdown into a single `System.exit(0)` call. A safe design moves through explicit states:

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> RUNNING: Transport and handlers ready
    RUNNING --> QUIESCING: Shutdown signal received
    QUIESCING --> DRAINING: Stop accepting new work
    DRAINING --> CLOSING: Completed or cancelled per policy
    CLOSING --> EXITED: Close transport, beans, and resources
    EXITED --> [*]
    STARTING --> CLOSING: Startup failed
```

**STARTING:** Spring builds the application context, initializes the transport, registers tools/resources/prompts, and loads required resources. If this step fails, partially created resources must be closed.

**RUNNING:** The Client can `initialize`, discover capabilities, and invoke tools permitted by the Server. Requests should be tracked by ID and deadline to know how many requests are currently executing.

**QUIESCING:** A stop request arrives from the host, stream closure, or an operational control signal. The Server transitions to rejecting new work. Late-arriving requests must be rejected or handled according to transport/SDK policy.

**DRAINING:** Wait for in-flight requests to finish within a bounded window. For read-only operations, tasks can be cancelled once the deadline expires. For write operations, respect transaction boundaries and idempotency; never claim an operation did not run merely because the Client did not receive a response.

**CLOSING:** Stop schedulers/executors, flush data, and close application resources, then shut down transport/SDK components and the Spring context in the right ownership order. Exact ordering may be governed by bean/SDK lifecycles; verify against your active version.

**EXITED:** The process has terminated, the host receives an exit code, and no subprocesses or file handles remain open. If the timeout expires, the host may have to force-kill the process, though that path **offers no guarantee of complete cleanup**.

This state model is an **application-level design**, not a built-in enum provided by Spring AI or the MCP Java SDK.

## 3. Understanding EOF, Stream Closure, and OS Signals Properly

A STDIO MCP Server exchanges JSON-RPC messages over `stdin` and `stdout`; `stderr` is used for diagnostic logs. In Java, the Server normally receives these streams through the transport initialized by the SDK.

### 3.1. What Does EOF on stdin Mean?

When the host closes its write end connected to the Server's `stdin`, the Server observes **EOF**: no more input bytes remain. EOF means the incoming request channel has closed; **it is not a standard MCP method named `shutdown`**, nor does it guarantee every Server implementation automatically closes its Spring context.

Therefore, your architecture must clarify: when the transport receives EOF or is closed, what mechanism drives **session and process termination**? Use the lifecycle/callback hooks supported by the SDK and Spring Boot in your project version, and test actual process exit behavior.

Never spawn an extra thread that also reads `System.in` to "detect EOF" while the MCP transport is reading that stream: two readers will race for bytes and corrupt JSON-RPC. If you need to observe transport disconnects, subscribe to the appropriate event/lifecycle hook at the layer that owns the stream.

### 3.2. What Happens If stdout Closes Before Sending a Response?

A `tools/call` response may still be encoding and flushing to `stdout`. If the Server closes `stdout` the instant it receives a stop signal, the Client may receive a truncated message or EOF before the response finishes. Therefore:

- Stop generating or accepting new requests before closing the transport.
- Allow a bounded wait for in-flight responses to flush.
- Keep background tasks from writing plain text/logs to `stdout`.
- Let the transport or SDK own stream closure per contract; never call `System.out.close()` from a tool handler.

### 3.3. SIGTERM, Ctrl+C, Force Kill, and Unrecoverable Termination

| Event | Commonly observed behavior | Can cleanup be expected? |
| --- | --- | --- |
| Host closes MCP Client/transport cleanly | Channel closes per SDK lifecycle | Yes, **if the Server is designed to close its context when the session ends** |
| Host closes subprocess stdin | Server observes EOF or channel error | Only if transport/application maps EOF to shutdown |
| JVM receives a normal supported stop signal | JVM may run shutdown hooks; Spring normally closes context on normal shutdown | Cleanup has a chance to run, but needs timeouts and testing |
| Ctrl+C in terminal | OS/terminal-dependent; may request process stop | Do not rely blindly on identical behavior across all OSes |
| Timeout expires and process is force-killed / `SIGKILL` | Process terminates immediately with no chance to run Java code | **No** guarantee that `@PreDestroy` or flushes execute |
| Power loss, JVM crash, severe OOM | Abnormal termination | No guarantee any shutdown hook runs |

On Windows, process termination and signal mechanics differ from Unix; `Process.destroy()` or closing a terminal window is not necessarily equivalent to a graceful JVM shutdown. Never write logic that assumes every stop condition triggers `@PreDestroy`.

## 4. Who Is Responsible for Shutdown in Spring AI MCP?

When using the Spring Boot Starter for a STDIO MCP Server, many objects are created and managed by the **Spring ApplicationContext** and the **MCP Java SDK**. At the application layer, avoid prematurely closing resources owned by the framework.

```mermaid
flowchart TB
    H["MCP Host / Client<br/>Manages subprocess"] --> T["STDIO transport<br/>SDK owns streams"]
    T --> M["MCP Server / session<br/>SDK & Spring integration"]
    M --> O["OrderTools / TicketTools"]
    O --> R["OrderService / TicketService"]
    R --> E["Managed resources<br/>Executor / HTTP client / DataSource"]
    C["Spring ApplicationContext<br/>Closes beans per lifecycle"] -.-> M
    C -.-> O
    C -.-> R
    C -.-> E
```

At the **host** layer, when the session ends, stop issuing new requests, close the MCP Client using your SDK version's lifecycle API, and ensure the subprocess exits within a deadline. If the host spawned the process itself, the host is also responsible for reclaiming handles and checking the exit code.

At the **MCP Server** layer, the SDK/transport manages reading/writing JSON-RPC and dispatching handlers. Spring Boot manages the beans it creates and can invoke destroy callbacks when the context closes. Business code must explicitly shut down executors, timers, or resources **that it owns directly**.

### Common Spring Mechanisms

| Mechanism | When appropriate | Notes |
| --- | --- | --- |
| `@PreDestroy` on a Spring bean | Cleaning up self-created resources when context closes | Bean must be Spring-managed; cleanup needs a deadline |
| `@Bean(destroyMethod = "close")` | Bean exposes an `AutoCloseable` / client with `close()` | Use only for objects owned by that bean |
| `DisposableBean` / destroy callback | Direct integration with Spring lifecycle is needed | Avoid duplicating cleanup with other hooks |
| `SmartLifecycle` | Ordered start/stop coordination or async stop callbacks | Configure phases by dependency; never assume defaults suffice |
| SDK close/dispose APIs | Closing MCP Client/Server transport and session | API names and behavior vary by version; let the owner invoke them |

**A stop signal alone is not enough to trigger `@PreDestroy`:** that cleanup runs when the **Spring context actually closes**, not merely when a byte stream hits EOF. To shut down on disconnect, you need a wire from disconnect event → context close at the right layer.

### Things to Avoid

- Registering multiple shutdown hooks that close the same pool/transport without idempotency.
- Calling `System.exit` or `Runtime.halt` inside a `tools/call` handler before the response is sent.
- Closing `System.in` or `System.out` from `@PreDestroy` when the SDK owns them.
- Relying on `Thread.sleep(5000)` to "wait for tasks" instead of tracking in-flight requests or awaiting `ExecutorService`.
- Allowing another bean to keep submitting tasks after an executor has begun shutting down.

## 5. Practical Example: Cleaning Up an Application-Owned ExecutorService

Suppose the Server creates a dedicated pool for I/O tasks. The simple bean below demonstrates the rule: **stop accepting new tasks, wait up to a deadline, then request cancellation of remaining tasks**.

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

@Component
public final class OrderIoTasks {

    private final ExecutorService executor =
            Executors.newFixedThreadPool(4);

    private final AtomicBoolean closing = new AtomicBoolean(false);

    public void submit(Runnable task) {
        if (closing.get()) {
            throw new RejectedExecutionException("Order service is stopping");
        }
        // If shutdown occurs between the check and execute, ExecutorService
        // can still reject the task; callers must handle that exception.
        executor.execute(task);
    }

    @PreDestroy
    public void stop() {
        if (!closing.compareAndSet(false, true)) {
            return; // Cleanup has already started.
        }

        executor.shutdown();  // Reject new tasks.
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow(); // Interrupt running tasks.
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    System.err.println(
                            "Order I/O tasks did not stop within the deadline");
                }
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

What each step does:

1. `closing` flips once, making bean-level cleanup **idempotent**.
2. `shutdown()` lets already-accepted tasks finish while rejecting new ones.
3. `awaitTermination(...)` waits with a deadline. The 5-second and 2-second values are **examples only**; tune them to your latency and operational SLA.
4. `shutdownNow()` attempts to interrupt running tasks; it **does not guarantee** immediate termination, especially for blocking I/O or code that ignores interrupts.
5. `InterruptedException` is handled by invoking `shutdownNow()` and restoring the interrupt flag.
6. Diagnostic messages go to `stderr` so they never pollute the `stdout` protocol stream.

This snippet handles the lifecycle of an **application executor**, not the entire MCP Java SDK lifecycle. When a real program owns HTTP clients, file watchers, or other resources, register matching cleanup for each. Spring-managed `DataSource` instances already have their own shutdown mechanism; do not close them inside `OrderIoTasks`.

**Concurrency boundary:** checking `closing.get()` before `execute` is not atomic with shutdown. In the snippet above, the race is covered because the executor rejects submissions with `RejectedExecutionException`. If your contract strictly requires "every accepted call must drain," synchronize request acceptance, incrementing an in-flight counter, and transitioning into quiescing.

## 6. Tracking In-Flight Calls and Bounding Exit Time

A tool may take several seconds to call a downstream business API. If the host stops the Server while a call is active, you need to know whether **the call was accepted, is still running, or has already committed**. For learning purposes, you can design a state coordinator like this:

```text
onToolCallReceived(request):
    if lifecycle != RUNNING:
        reject_new_request("SERVER_STOPPING")
    else:
        register_in_flight(request.id)
        try:
            validate_identity_and_arguments(request)
            result = execute_business_operation(request)
            send_result_if_transport_alive(result)
        finally:
            unregister_in_flight(request.id)

onShutdown():
    transition RUNNING -> QUIESCING
    stop_accepting_new_work()
    await_in_flight_until(deadline)
    cancel_or_mark_pending_according_to_operation_type()
    close_owned_resources()
    close_context_and_transport_via_owner()
```

This is **design pseudocode**, not an API from Spring AI or the MCP Java SDK. To avoid dropping a call accepted right as shutdown begins, state checks and in-flight registration must be coordinated using locks, semaphores, or an equivalent synchronization primitive.

### Two Work Types Require Different Policies

**Read-only tools:** once the deadline hits, the task can be cancelled if the underlying backend supports cancellation. The Client should receive a safe failure or detect disconnect; never keep the JVM alive indefinitely for one stuck request.

**Write tools:** such as `create_support_ticket`. If the write committed but the transport closed before returning the result, the Client **must not infer that the tool did not run**. You should:

- Use a stable `requestId`/idempotency key per logical operation.
- Implement server-side transactions or duplicate-request handling.
- Query status with a read-only tool before retrying whenever possible.
- On timeout when status cannot be verified, report **unverified** rather than claiming failure.

Never put a policy like "retry every error on shutdown" into the model prompt. The host owns retry rules, deadlines, and side-effecting action policies.

### Cancellation Is Not Process Shutdown

MCP provides cancellation notifications in protocol versions that support them. A notification cancelling **a single request** asks the server to attempt stopping that specific work; it is not a standard command to shut down the entire MCP Server or destroy all Spring Boot resources. Never treat `notifications/cancelled` handling as an application-wide shutdown trigger.

## 7. Launching the STDIO Server for Clean Shutdown

To illustrate, consider a Spring Boot app packaged as a JAR using the **MCP Server STDIO Starter** matching your Spring AI version. The settings below only control Boot behavior and do not initialize the transport by themselves:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
```

Two primary purposes:

- `web-application-type: none` avoids starting an unnecessary HTTP server in a STDIO Server lab.
- `banner-mode: "off"` stops the Spring Boot banner from printing to the output stream. **Default console logs and `System.out.println` can still write to stdout** unless configured separately.

To get a working STDIO MCP Server, include the right Starter/dependency and configure transport per **your project's Spring AI / MCP Java SDK version**. Never assume these two Boot properties alone make the Server accept MCP connections.

### stdout/stderr Rules While Running the Server

| Stream | What it should contain | What to avoid |
| --- | --- | --- |
| `stdin` | JSON-RPC input read by the MCP transport | Other threads or debug code reading stdin |
| `stdout` | **Only** MCP protocol output written by the transport | Banners, `System.out.println`, debug text, hand-rolled JSON, stack traces |
| `stderr` | Logs, warnings, shutdown errors, and operational telemetry | Tokens/secrets, full user payloads, sensitive messages |

For instance, a proper logging config can direct Logback's console appender to `System.err`. You should not call `System.setOut` to swap the whole JVM's stream while the SDK transport is using `System.out`. When configuring via Logback, verify that **no** application, framework, or library logger writes to stdout. Besides the banner, framework initialization, startup scripts, or native libraries can also emit stray text.

### Host and Server Have Distinct Responsibilities

```mermaid
sequenceDiagram
    participant H as Host / MCP Client
    participant S as MCP Server STDIO
    participant B as Business Tool
    H->>S: Launch process + initialize
    H->>S: tools/call
    S->>B: Execute
    B-->>S: Result
    S-->>H: JSON-RPC result
    Note over H: User ends session
    H->>H: Stop sending new requests
    H->>S: Close MCP Client / transport
    Note over S: EOF or channel close event
    S->>S: Quiesce, drain, cleanup per lifecycle
    S-->>H: Exit process if configured
    H->>H: Collect exit code, release process handle
```

**This diagram shows the desired sequence, not a default guarantee across every SDK version.** Verify actual behavior after `client.close()`: whether the subprocess exits on its own, whether transport closes the Spring context, and whether any application threads remain alive.

## 8. Closing Properly from the Client/Host Side

If the MCP Client is configured so that **the SDK manages the subprocess**, invoke your SDK version's Client/transport close API and let the SDK manage its streams. Never close streams directly behind the SDK's back while another SDK thread is using them. Observe whether the SDK terminates the subprocess automatically; if not, the host needs supplemental process management matching the library's contract.

If the host **spawns a subprocess directly** using Java `ProcessBuilder`, here is minimal OS-level lifecycle logic:

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

public final class SubprocessShutdown {

    public static boolean awaitExitAfterClosingInput(
            Process process) throws IOException, InterruptedException {

        // Use only when the host directly owns the process's stdin.
        // Before this step, finish pending requests and stop the writer.
        process.getOutputStream().close(); // Send EOF to child's stdin.

        if (process.waitFor(5, TimeUnit.SECONDS)) {
            return true;
        }

        // Fall back to bounded termination.
        // destroy() is not guaranteed to run @PreDestroy.
        process.destroy();

        if (process.waitFor(2, TimeUnit.SECONDS)) {
            return true;
        }

        process.destroyForcibly();
        return process.waitFor(2, TimeUnit.SECONDS);
    }
}
```

**Limitations of this example:**

- This snippet receives an **existing** `Process` and **only** illustrates the wait/terminate step. The host must still drive the MCP Client and drain `stdout`/`stderr` appropriately while the process is alive; failing to drain pipes can deadlock the child when buffers fill.
- If the SDK created and owns the subprocess, **do not use the code above** to close `getOutputStream()` manually; use the SDK's lifecycle API instead.
- `process.destroy()` behavior is OS-dependent. On some platforms, it may terminate the app faster than Java code can clean up resources; graceful exit behavior must be **tested**, not assumed.
- `destroyForcibly()` is a last resort to prevent hung processes; it offers no cleanup guarantees.
- If `waitFor` is interrupted, callers must restore the interrupt status or apply their policy while ensuring the subprocess is not orphaned.

To prevent lingering child processes after the host exits, track PIDs/process handles, enforce timeouts, and clean up during host shutdown. If a tool spawns second-level child processes, manage their lifecycles explicitly too.

## 9. When the Server Must Proactively Close Its Spring Context

Sometimes an application has an **explicit shutdown trigger of its own**: an operator requests shutdown, or the active SDK transport exposes a disconnect callback and the app defines disconnect as process termination. In that case, the app can coordinate through `ConfigurableApplicationContext`.

```java
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicBoolean;

@Component
public final class ServerShutdownCoordinator {

    private final ConfigurableApplicationContext context;
    private final AtomicBoolean stopping = new AtomicBoolean();

    public ServerShutdownCoordinator(ConfigurableApplicationContext context) {
        this.context = context;
    }

    public void requestShutdown() {
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        // Call only after quiescing/draining per policy,
        // from a dedicated coordinator thread, without blocking handler threads.
        context.close();
    }
}
```

This is a **custom coordination hook**, not a built-in SDK STDIO callback. The code intentionally does not register its own `stdin` reader or call `requestShutdown()` from an arbitrary MCP method: the trigger must come from a lifecycle mechanism supported by your transport version or an authenticated operational signal.

Closing `ApplicationContext` makes Spring invoke destroy callbacks on managed beans; afterward, the JVM exits once no non-daemon threads remain. If custom threads/pools were not cleaned up properly, calling `context.close()` **will not necessarily** terminate the process.

### Ordering and Deadlock Warnings

Never call `context.close()` synchronously inside a callback that the framework itself is waiting on before closing the transport, as that can create a circular wait. For example: a tool handler requests context shutdown on the same call stack; Spring waits for the handler to return before stopping it; both sides deadlock waiting on each other.

The solution is a **coordinator running off the request-processing thread** that transitions to quiescing, waits for in-flight calls up to a deadline, and then closes the context. For complex lifecycles, use `SmartLifecycle` and phase/stop callbacks to make ordering explicit, and test stop ordering empirically.

## 10. Preventing Resource Leaks and Shutdown Failures

### 10.1. Do Not Leave Non-Daemon Threads Keeping the JVM Alive

Common symptom: the Client closed, the transport stopped exchanging messages, yet the Java PID lingers. Likely causes include custom schedulers, unclosed executors, hung worker threads, or an EOF event never wired to context closure.

How to handle it:

- Inventory every application-owned resource across your code and bean lifecycles.
- Log the in-flight task count when shutdown starts and when the deadline expires.
- Ensure every executor calls `shutdown/awaitTermination` or an equivalent stop path.
- Capture a thread dump when a process refuses to exit. Thread dumps reveal blocked socket reads, locks, pools, or deadlocked callbacks.
- If a STDIO process never sees EOF, check whether the host still holds its `stdin` writer open or failed to close the Client SDK.

### 10.2. Never Close Shared Beans Multiple Times

If an HTTP client, `DataSource`, or scheduler is a Spring bean managed by the container, having a tool call `close()` after a single request breaks subsequent calls. Only the **lifecycle owner** should close shared resources.

Handlers should receive resources via dependency injection, leaving cleanup to bean destruction. A service's `@PreDestroy` should not close an injected bean that has its own lifecycle unless ownership is explicitly designed that way.

### 10.3. Set Deadlines on Both Sides

- **Client/host:** response timeout, graceful subprocess exit timeout, force-kill timeout.
- **Server:** quiesce/drain timeout, HTTP/DB call timeouts, executor cleanup and flush deadlines.

An unbounded backend call can stall `@PreDestroy`. An unbounded `waitFor()` in the host can freeze the UI or deployment pipeline. Both sides need **bounded** time budgets—long enough for business work, never infinite.

### 10.4. Preserve Data Consistency for Write Operations

For ticket-creation / database-write tools:

- Use explicit transactions.
- Persist idempotency keys at the right business boundary.
- Ensure shutdown does not close DB connections while a transaction is committing/rolling back.
- On timeout after a write, verify status with a lookup tool.
- Never equate `notifications/cancelled` or a dropped connection with a transaction rollback.

A responsible system must never report "ticket was not created" merely because the response failed to reach the Client.

## 11. Distinguishing Shutdown Errors from Protocol and Tool Errors

| Symptom | Layer to inspect | Classification |
| --- | --- | --- |
| `tools/call` returns JSON-RPC `result` with `isError=true` | Business handler | **Tool execution error**; transport still delivered the result |
| Response carries `error.code=-32602` | Contract/schema or protocol validation | **JSON-RPC/protocol error** |
| Client receives EOF or `broken pipe` | STDIO / process lifecycle | **Transport/process failure**; unknown whether tool ran |
| Server exits non-zero right on startup | Process/JVM/configuration | Check `stderr`, classpath, env vars, and startup errors |
| SDK reports "connection closed" while host is shutting down | Client/Server lifecycle | May be expected; correlate with shutdown timing |
| Process stays alive after Client closes | Threads, resource lifecycle, missing EOF handler | Check bean cleanup, thread dump, and transport callbacks |
| Write tool times out right as Server stops | Transport + business | **Indeterminate outcome**; requires status check / idempotency |
| Log text interleaved between JSON-RPC frames | `stdout` channel polluted | Fix logger/banner/startup output config |

Log structured lifecycle markers such as `shutdown_requested`, `quiesce_started`, `in_flight_count`, `cleanup_completed`, `transport_closed`, and `process_exit`. Those events distinguish a rejection caused by entering shutdown from an error during normal Server operation.

## 12. Hands-On Lab: Verifying Safe Shutdown over STDIO

Use mock data, a STDIO Server exposing `lookup_order_status` and `create_support_ticket`, and a Client capable of initializing and sending calls. You do not need an LLM for transport testing; only wire `ToolCallback` into `ChatClient` after direct protocol tests pass.

### Setup

1. Select a compatible set of Spring Boot, Spring AI Starter, and MCP Java SDK versions; record exact versions in your test report.
2. Configure a **true STDIO Server**, not a server exposing only HTTP endpoints.
3. Disable the banner and route all normal logs to `stderr`; verify `stdout` contains only MCP messages.
4. Launch the Server under a restricted test process account, avoiding production data and accounts.
5. Add a mock backend that can delay calls and enforce idempotency for shutdown testing.

### Test Matrix

| ID | Scenario | What to observe |
| --- | --- | --- |
| `SD-01` | Start Client and Server, call read-only tool | Initialize and `tools/call` succeed; process stays running |
| `SD-02` | Close Client with no active requests | Server detects disconnect; process exits within design deadline |
| `SD-03` | Repeat start/close 10 times | No orphan processes, no bind/resource leaks, no stdout log leaks |
| `SD-04` | Call slow read-only tool, request shutdown | Server rejects new work; in-flight completes or cancels by deadline |
| `SD-05` | Call ticket creation tool, close connection before response | Ticket state is verified; retry with same requestId creates no duplicate |
| `SD-06` | Run a task ignoring interrupts | Shutdown does not hang forever; warning logged and host enforces deadline |
| `SD-07` | Deliberately let banner or log hit stdout | Test catches non-MCP output; fix logger and rerun |
| `SD-08` | Send schema-invalid request before shutdown | Distinguish JSON-RPC/tool errors from process-close EOF |
| `SD-09` | Force-kill the process | Do not rely on `@PreDestroy`; restart cleanly and verify data state |
| `SD-10` | Reconnect / relaunch Server | New session initializes cleanly; old resources were reclaimed |
| `SD-11` | Trigger cleanup twice from two shutdown paths | No double-close failures or corrupted in-flight counters |
| `SD-12` | Use `ChatClient` to call tool, then end host session | Evidence MCP callback ran, and both Client and process closed |

For `SD-02`, passing depends on **architectural intent**: if your design keeps the Server alive across multiple connections, document the retention condition explicitly. In **a STDIO Server spawned by one host for a single session**, the goal is for the subprocess to exit once the host stops using it.

### Expected Run Transcript

```text
[host] start child process
[server stderr] boot_completed
[host] MCP initialize → success
[host] tools/call lookup_order_status → success
[host] begin client shutdown; stop new requests
[server stderr] shutdown_requested; in_flight=0
[server stderr] resources_closed
[host] child process exited within deadline
[host] exit code recorded; no child process remains
```

This is an **expected reference transcript**, not captured output from a live run. Never place those `[server stderr]` lines on the MCP Server's `stdout`. When a timeout is exceeded, capture the PID, thread dump (if still possible), unclosed resources, and force-kill path for investigation.

### Verification Sign-Off Sheet

```markdown
# STDIO MCP Server — Shutdown Verification

Environment:
- OS / JDK:
- Spring Boot version:
- Spring AI version:
- MCP Java SDK version:
- Negotiated MCP protocol version:
- Server process command:
- Client/host type:
- Graceful timeout:
- Force-stop timeout:

Resources owned by application:
- Executor/scheduler:
- Files/watchers:
- Database/client pools:
- Background subprocesses:

| Test | PASS/FAIL | Evidence |
| --- | --- | --- |
| SD-01 | | |
| SD-02 | | |
| SD-03 | | |
| SD-04 | | |
| SD-05 | | |
| SD-06 | | |
| SD-07 | | |
| SD-08 | | |
| SD-09 | | |
| SD-10 | | |
| SD-11 | | |
| SD-12 | | |

Observations:
- Did Spring context close?
- Did owned resources close?
- Any in-flight call at deadline?
- Any orphan Java child process?
- Is stdout protocol-only?
- Was ticket idempotency preserved?

Final result: PASS / NEEDS_WORK
```

**Completion criteria:** Server and Client operate normally before shutdown; when the host stops, the Server exits as designed within the deadline; no subprocesses or application resources leak; write data stays consistent; tool errors remain distinct from transport errors; restarts work cleanly. Mark PASS only with supporting logs, exit codes, and test outputs.

## 13. Common Design Mistakes and Fixes

**Mistake 1 — Reading stdin yourself to watch for an "exit" keyword.** STDIO belongs to the MCP transport; a second thread reading stdin races with the JSON-RPC parser. Fix by using the SDK's lifecycle/disconnect callbacks or a separate control channel that does not interfere with the protocol.

**Mistake 2 — Calling `System.out.println("Stopping")` inside `@PreDestroy`.** That can emit invalid data onto the MCP stream. Fix by configuring logging to `stderr` and checking for any other JVM stdout output.

**Mistake 3 — Closing the Spring context inside a `shutdown` tool.** This risks closing the transport before the callback finishes sending its response, or causing a self-deadlock. If an operational shutdown is truly required, enforce authentication/authorization and run coordination off the request-handling thread, and never treat it as standard MCP API behavior.

**Mistake 4 — Calling `executor.shutdownNow()` and assuming the transaction rolled back.** Interruption is only a cooperative signal; the transaction may already have committed. Fix with business-level transactions, timeouts, and idempotency.

**Mistake 5 — Client closes the session, yet the process stays alive.** There may be no bridge from EOF → context close, or a non-daemon thread is still running. Fix by verifying ownership, SDK lifecycle hooks, context closure, and thread dumps.

**Mistake 6 — Retrying a write operation immediately after EOF.** The Client does not know whether the side effect succeeded. Fix by querying business state and retrying with the original idempotency key when permitted.

**Mistake 7 — Using force-kill as the primary shutdown path.** Cleanup is never guaranteed this way. Fix by implementing bounded graceful shutdown first and reserving force-kill as a last resort.

## 14. Self-Check Questions

1. What does EOF on stdin prove? Why does it not automatically mean the Spring context closed?
2. When should you use `@PreDestroy`, and when must you call MCP Java SDK `close/dispose` APIs?
3. Why must you stop accepting new requests before closing executors and the transport?
4. If a document-reading tool keeps running after the Client closes, where do you inspect active threads and in-flight counters?
5. Why can `@PreDestroy` never be guaranteed when a process receives `SIGKILL` or `destroyForcibly()`?
6. A ticket-creation tool committed, yet its response never reached the Client. What is the safe way to verify and retry?
7. How can you configure logging to `stderr` yet still accidentally corrupt `stdout`?
8. In a host where the SDK manages the subprocess, who should close streams and process handles?
9. Why should a shutdown hook avoid depending on making a new network request to a service that may already be stopping?
10. Besides a "Stopping" log line, what evidence is needed for a PASS shutdown test?

**Key takeaway:** with Spring AI MCP running over **STDIO**, closing the stream, closing the MCP session, closing the Spring ApplicationContext, and exiting the JVM are **distinct events**. A sound design connects them into a controlled pipeline: stop accepting new work, drain in-flight calls within a deadline, release resources by clear ownership, protect write transactions, and inspect exit codes. Keeping `stdout` strictly protocol-only, routing logs to `stderr`, and testing both graceful shutdown and sudden disconnects ensures your MCP Server leaves behind no leaked resources or ambiguous business state.
