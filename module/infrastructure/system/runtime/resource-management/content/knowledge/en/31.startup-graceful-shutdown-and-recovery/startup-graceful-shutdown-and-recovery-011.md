# Container Stop Signals and Granted Termination Windows

When a container stops, the container platform sends a signal to its main process and grants a window of time for the application to exit cleanly. If the application finishes within that window, the process exits normally. When the granted window expires, the runtime may send `SIGKILL` to terminate the process immediately. `SIGKILL` denies the application any chance to run cleanup handlers, shutdown hooks, or flush final state.

Graceful shutdown must therefore be designed around the time window the orchestrator actually grants. The application must stop admitting new work, report unready status, drain running requests, stop consumers and schedulers, cancel remaining work at the deadline, close resources in ownership order, and flush telemetry before exiting. A shutdown hook is only the starting point of the procedure; it does not by itself guarantee all requests, transactions, or remote tasks have finished.

This lesson explains the path of stop signals from the container runtime to the JVM, how Docker and Kubernetes grant termination grace periods, the impact of PID 1 and entrypoints, how to compute shutdown budgets, coordinating drain/cancel/cleanup in Java, and testing to prevent data loss or premature `SIGKILL`.

## Learning Objectives

After this lesson, learners can:

- Distinguish stop signals, `SIGTERM`, and `SIGKILL`.
- Describe the role of PID 1 and how signals reach the Java process.
- Explain the effect of Docker `STOPSIGNAL` and container stop wait timeouts.
- Explain `terminationGracePeriodSeconds` and `preStop` hooks in Kubernetes.
- Calculate actual time remaining for the application after `preStop` and platform reserves.
- Distinguish readiness, liveness, and draining states.
- Design procedures to stop admitting new requests and drain in-flight requests.
- Stop schedulers, consumers, and background tasks in a controlled manner.
- Use JVM shutdown hooks or framework lifecycles properly.
- Enforce per-phase deadlines and avoid unbounded waits.
- Cancel tasks, roll back transactions, and release resources via proper owners.
- Flush logs/metrics/traces before process exit.
- Test `SIGTERM`, `SIGKILL`, timeouts, and rolling deployments.
- Monitor shutdown duration, drain progress, and forced terminations.

## 1. Container Stop Is a Time-Bounded Process

Containers lack a built-in business-aware mechanism to know which requests must finish, which messages committed, or which connections need closing. The runtime can only send a stop signal and wait for a configured period.

A typical sequence:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant R as Container runtime
    participant P as PID 1 / JVM
    participant A as Application
    participant D as Dependencies

    O->>R: Stop container
    R->>P: Configured stop signal (usually SIGTERM)
    P->>A: JVM begins shutdown sequence
    A->>A: Mark unready and stop intake
    A->>A: Drain in-flight work
    A->>D: Finish or cancel downstream work
    A->>D: Close pools and flush telemetry
    A-->>P: Shutdown hooks/lifecycle complete
    P-->>R: Process exits
    alt Grace period expires first
        R->>P: SIGKILL
    end
~~~

Exact steps can differ across Docker, Kubernetes, and runtimes. What they share is a hard deadline. The application must finish before that deadline; the runtime will not wait indefinitely just because cleanup is still running.

### Graceful Shutdown vs. Process Termination

- **Graceful shutdown:** the application proactively stops accepting new work, completes or cancels running work, closes resources, and exits.
- **Forced termination:** the runtime kills the process when the grace period expires or an operator requests immediate termination.
- **Crash:** the process stops abnormally due to errors, OOM kills, native crashes, or runtime failures.
- **Restart:** the orchestrator launches a new process/container after the old one exits or becomes unhealthy.

Graceful shutdown does not replace durability. If the process receives `SIGKILL` or a node loses power, data must remain safe via transactions, checkpoints, durable queues, idempotency, and recovery protocols.

## 2. `SIGTERM` and `SIGKILL`

### `SIGTERM`

`SIGTERM` is a signal requesting a process to terminate. Processes can catch and handle this signal. In the JVM, `SIGTERM` normally triggers the JVM shutdown sequence and runs registered shutdown hooks.

Applications should treat `SIGTERM` as the notification to begin a deadline-bounded procedure:

1. Transition state to draining.
2. Stop admitting new work.
3. Allow running work to complete within budget.
4. Cancel remaining work at the threshold.
5. Close resources and exit.

### `SIGKILL`

`SIGKILL` forces the kernel to terminate the process. Processes cannot catch, block, or handle `SIGKILL`. The JVM gets no opportunity to run shutdown hooks on `SIGKILL`.

Therefore, shutdown hooks cannot be relied upon to write final data before `SIGKILL`. Critical state must be committed/checkpointed regularly during processing rather than waiting for container termination.

### Stop Signals Can Be Configured

Container images can declare a stop signal using `STOPSIGNAL`. The runtime uses the configured stop signal when stopping the container; if unconfigured, `SIGTERM` is the typical choice.

Do not pick an unusual signal merely to distinguish shutdown paths. The application, runtime, and process supervisor must agree on the same contract. For typical Java applications, `SIGTERM` is the standard choice.

## 3. PID 1 and Signal Forwarding

Inside a container, the runtime sends the stop signal to the container's main process, normally PID 1. If the Java process is PID 1, the JVM receives the signal directly.

Problems arise when `ENTRYPOINT` launches a shell or wrapper:

~~~dockerfile
# Exec form: Java process becomes the main process
ENTRYPOINT ["java", "-jar", "app.jar"]
~~~

Shell form can leave the shell as PID 1, and shells do not necessarily forward signals as the application expects:

~~~dockerfile
# Shell form: must verify signal forwarding of the shell/wrapper
ENTRYPOINT java -jar app.jar
~~~

If a shell script is unavoidable, use `exec` to replace the shell with the Java process after setup finishes:

~~~sh
#!/bin/sh
set -eu

# Prepare required configuration or permissions.
exec java -jar /opt/app/app.jar
~~~

### Multi-Process Containers

If a container runs multiple processes, PID 1 must manage signal forwarding and reap zombie processes. A lightweight init process like `tini` or the runtime's init mode can be used. Never assume signals sent to PID 1 automatically reach all child processes.

For single-Java-application containers, an exec-form entrypoint is usually the simplest and most predictable option.

### Inspecting the Process Tree

When shutdown fails to run, check:

- Which process actually holds PID 1.
- Whether the Java process is a child of a shell.
- Whether the wrapper forwards `SIGTERM`.
- Whether child workers or sidecar processes require separate signals.
- Whether the runtime sent `SIGKILL` before hooks finished.

Application logs only show that the JVM received the signal if the signal actually reached the JVM. If shutdown hook logs never appear, inspect the process tree and runtime events before concluding hook code is broken.

## 4. Docker Stop Signals and Timeouts

When running a container stop command, Docker sends the configured stop signal to the main process and waits for the timeout. If the process has not exited when the timeout expires, Docker sends `SIGKILL`.

Example:

~~~dockerfile
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/opt/app/app.jar"]
~~~

Stop a container with a specific wait time:

~~~sh
docker stop --timeout 45 my-service
~~~

The 45-second value here is an example. Configure it based on the application's measured drain and cleanup duration.

### Timeouts Must Match the Workload

An API service with short requests can drain quickly. Workers processing large files, batches, or messages may require checkpoints/cancellation. Do not choose long timeouts merely to mask requests lacking deadlines; nor choose timeouts too short, causing valid requests to be killed routinely.

### Docker Compose

In Compose, configure `stop_grace_period` and `stop_signal` per service. Values must align with the application's shutdown budget and dependencies.

~~~yaml
services:
  api:
    image: example/api:latest
    stop_signal: SIGTERM
    stop_grace_period: 45s
~~~

Verify exact option names and behaviors for your deployed Docker Compose/runtime version.

## 5. Kubernetes Termination Flow

When a Pod is deleted or replaced during a rollout, kubelet initiates termination. A common flow:

1. The Pod transitions to terminating state.
2. The termination grace period countdown starts.
3. Endpoint/traffic routing updates the Pod's state; propagation to all proxies/load balancers may take time.
4. If `preStop` is configured, kubelet executes the hook inside the container.
5. Once the hook finishes, the runtime sends the stop signal to the main process.
6. The application performs graceful shutdown in the remaining time.
7. When the grace period expires, still-running processes may receive `SIGKILL`.

~~~mermaid
flowchart TD
    A[Pod termination begins] --> B[Grace countdown starts]
    B --> C[Endpoint routing begins to remove Pod]
    C --> D{preStop configured?}
    D -- Yes --> E[Run preStop within grace period]
    D -- No --> F[Send stop signal]
    E --> F
    F --> G[Application drains and cleans up]
    G --> H{Process exits before deadline?}
    H -- Yes --> I[Container exits normally]
    H -- No --> J[SIGKILL after grace expires]
~~~

Endpoint updates and signal delivery can overlap at the control plane layer. Applications must never assume all load balancers stopped routing requests the moment `SIGTERM` arrives.

### `terminationGracePeriodSeconds`

`terminationGracePeriodSeconds` is the configured maximum time Kubernetes allocates for Pod termination. It includes `preStop` hook execution time. If the hook takes 10 seconds, the application no longer has the full grace period left to drain after receiving `SIGTERM`.

Never set the internal application shutdown timeout equal to the full grace period while ignoring `preStop` and reserves. Subtract hook duration, runtime propagation, and a safety margin.

### Endpoint Removal Is Not Instantaneous

Kubernetes updates endpoint state when a Pod is terminating, yet proxies, ingress controllers, service meshes, or client-side discovery may not observe the change immediately. Applications still need a readiness/draining gate and must handle new requests arriving during the transition window.

### Forced Deletion Is Not Graceful Shutdown

A force delete with a zero grace period skips waiting for the Pod to exit gracefully. The API object may disappear before the node confirms the process stopped; if the node becomes unreachable, the old process can keep running while a replacement workload spawns elsewhere. For consumers, leaders, or side-effecting tasks, use leases/fencing and idempotency to prevent two owners committing concurrently. Never use force deletion as a routine rollout action.

`PodDisruptionBudget` limits how many Pods can be disrupted during voluntary disruptions; it does not extend an individual Pod's termination grace period.

## 6. What Is the `preStop` Hook For?

The `preStop` hook runs before the runtime sends the stop signal to the container process. Hooks are commonly used to instruct the application to start draining, invoke an internal endpoint, or perform brief preparation.

Pod example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: api
      image: example/api:latest
      ports:
        - name: admin
          containerPort: 8081
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: admin
            scheme: HTTP
~~~

The `/internal/drain` endpoint should:

- Flip readiness to false immediately.
- Stop accepting new requests per policy.
- Tell consumers/schedulers to begin pausing.
- Return a fast response after initiating the draining state.
- Be idempotent if invoked repeatedly or called manually by operators.
- Be reachable only from internal/authorized administrative networks.

This endpoint should not wait for all requests to finish if the application still waits for `SIGTERM` to trigger the shutdown lifecycle. It can simply initiate draining and return; the application continues awaiting and cleaning up after receiving the signal.

### `preStop` Consumes the Grace Period

The grace countdown starts before the hook runs. If `preStop` blocks, time remaining for the application shrinks accordingly. Do not use fixed sleeps hoping load balancers have updated; measure actual propagation and allocate an explicit budget.

If the hook calls an unresponsive endpoint, Kubernetes still proceeds per the grace period. Therefore the endpoint needs timeouts and fail-safe behavior.

### Never Put All Cleanup Inside `preStop`

`preStop` may not run under every process failure mode. It does not replace JVM shutdown hooks or framework lifecycles. Critical cleanup must be triggered when the JVM receives the stop signal; `preStop` is merely an extra opportunity to initiate draining early.

## 7. Readiness, Liveness, and Draining

These three states serve distinct purposes:

| State | Question | Behavior |
|---|---|---|
| Readiness | Should the instance accept new traffic? | False when draining starts |
| Liveness | Is the process alive and able to progress? | Not used to signal normal shutdown |
| Draining | Is the instance terminating in a controlled way? | Rejects new intake, finishes running work |

When shutdown begins:

- Set readiness false.
- Keep liveness stable during draining while the process remains healthy.
- Never intentionally fail liveness to force an orchestrator restart; doing so can turn graceful shutdown into a restart/kill.
- Servers need a mechanism to stop admitting new requests even before endpoint routing finishes updating.

False readiness does not automatically close listeners or terminate all keep-alive connections. Configure server graceful shutdown or implement an application-layer admission gate.

## 8. Shutdown Budget: Calculating Actual Available Time

Let:

- $G$: total grace period granted by the runtime/orchestrator.
- $P$: time consumed by `preStop`.
- $M$: margin for signal delivery, runtime overhead, and scheduling skew.
- $A$: remaining application budget after receiving the signal.

Estimate as:

\[
A = G - P - M
\]

The application must complete draining and cleanup within $A$. Do not spend all of $A$ on request draining; keep reserves for cancellation, resource closing, and telemetry flushing.

### Splitting the Budget into Phases

A policy may partition:

| Phase | Goal |
|---|---|
| Stop intake | Mark unready, stop admitting new work |
| Drain | Wait for running requests/tasks within bounds |
| Cancel | Cancel remaining tasks, roll back/checkpoint |
| Close | Close executors, pools, sockets, and files |
| Flush | Flush logs/metrics/traces |
| Reserve | Cushion for scheduling and slow cleanup |

Phases must have individual deadlines whose total does not exceed the application budget.

### Budget Calculation Example

Suppose Kubernetes grants 45 seconds:

| Item | Time |
|---|---:|
| `preStop` | 4 seconds |
| Platform margin | 3 seconds |
| Budget after `SIGTERM` | 38 seconds |
| Drain requests/tasks | 24 seconds |
| Cancel remaining work | 5 seconds |
| Close resources | 5 seconds |
| Flush telemetry | 1 second |
| Final reserve | 3 seconds |

These are illustrative numbers. Gather p95/p99 shutdown durations from production-like tests to choose the grace period. If valid requests can run 60 seconds while only 30 seconds of grace remain, adjust request deadlines or move long work into durable workflows.

### Use a Monotonic Clock

Measure shutdown durations with `System.nanoTime()`, never wall clock since system time can be adjusted. Construct one local deadline when draining starts and pass remaining duration to each phase.

Never pass `nanoTime` values between processes or hosts. Propagate remaining duration/deadlines per protocol, and have each process create a local monotonic deadline.

## 9. Designing a Shutdown State Machine

A simple state machine:

~~~mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> DRAINING: preStop or SIGTERM
    DRAINING --> CANCELLING: drain deadline reached
    DRAINING --> CLOSING: all work completed
    CANCELLING --> CLOSING: cancellation phase completed
    CLOSING --> FLUSHING: resources closed
    FLUSHING --> TERMINATED: process exits
~~~

A state machine keeps components from shutting down in conflicting orders. Drain/close commands should be idempotent because both `preStop` and `SIGTERM` can trigger the coordinator.

### `RUNNING`

- Readiness true.
- Server accepts requests.
- Consumers poll messages.
- Schedulers spawn work.
- Background workers accept tasks.

### `DRAINING`

- Readiness false.
- Reject new requests/tasks.
- Stop accepting or switch the server to graceful mode.
- Pause consumer polling and schedulers.
- Wait for in-flight requests/tasks within deadline.

### `CANCELLING`

- Send cancellation to unfinished tasks.
- Roll back uncommitted transactions.
- Persist checkpoints or leave messages redeliverable.
- Close streams/responses owned by cancelled tasks.
- Accept no additional child tasks.

### `CLOSING`

- Stop worker executors after tasks drain/cancel.
- Close connection pools, HTTP clients, sockets, files, and native resources.
- Ensure resource owners are no longer using objects being closed.

### `FLUSHING`

- Flush logs/metrics/traces within a short timeout.
- Write shutdown summary.
- Close telemetry exporters.
- Exit the process.

## 10. Stopping New HTTP Requests

Once readiness turns false, traffic routing gradually stops sending requests to the instance. However, new requests can still arrive during propagation, over keep-alive connections, or from clients caching endpoints.

Add an admission gate:

- Check `RUNNING` state before starting operations.
- Return a retryable/overloaded error with a clear contract for new requests while `DRAINING`.
- Never admit new requests into unbounded queues.
- Allow admitted requests to finish within the drain budget.
- Do not launch optional fan-out when the shutdown deadline is nearly exhausted.

### Keep-Alive and HTTP/2

A TCP connection can outlive readiness turning false. The server must handle new requests on existing connections according to drain policy.

HTTP/2 can send `GOAWAY` telling clients not to open new streams on that connection; active streams can finish within budget. gRPC servers provide dedicated graceful shutdown APIs depending on the framework.

### WebSockets and Streaming Responses

WebSockets, Server-Sent Events, and streaming responses can outlive ordinary requests. Needed:

- Send reconnect/shutdown notifications if supported by the protocol.
- Stop accepting new subscriptions.
- Enforce a maximum drain duration for streams.
- Flush final frames within budget.
- Close connections before the hard deadline.
- Let clients reconnect to another healthy instance.

Never let an unbounded stream keep a container alive until `SIGKILL`.

## 11. Stopping Schedulers and Background Producers

Schedulers can keep generating tasks while executors drain. Stop work sources before awaiting workers.

Order:

1. Transition application state to `DRAINING`.
2. Prevent schedulers from scheduling new runs.
3. Stop producers from creating new events/tasks.
4. Pause queue consumers or message polling.
5. Wait for accepted tasks to complete.
6. Cancel remaining tasks per deadline.
7. Close executors.

Simply calling `executor.shutdown()` before stopping schedulers causes schedulers to submit into a shutting-down executor, generating rejections and error noise.

### Periodic Tasks

- Start no new runs while draining.
- Active runs may finish within budget if safe.
- Long tasks need checkpoints or cancellation tokens.
- Schedule no new retries during shutdown.
- Persist state so the next run resumes.

## 12. Stopping Message Consumers Safely

For message consumers, graceful shutdown must preserve broker and consumer semantics:

- Stop polling/receiving new messages.
- Finish processing in-flight messages within budget.
- Only ACK/commit offsets after processing and side effects commit successfully.
- Unfinished messages must remain redeliverable per contract.
- Ensure consumers are idempotent because redelivery can occur.
- Release leases/partition ownership per protocol.
- Never commit offsets past unprocessed messages if the broker uses ordered offset commits.

### When the Drain Budget Expires

If tasks remain unfinished:

- Request cooperative task shutdown.
- Roll back uncommitted transactions.
- Never ACK unprocessed messages.
- Close the consumer so the broker can redeliver.
- Log task/partition/offset for investigation without logging sensitive payloads.

Never try to finish every message by extending the grace period indefinitely. Enforce maximum processing durations and design for redelivery/idempotency.

## 13. Requests and Tasks with Individual Deadlines

The shutdown deadline is the hard outer bound. Individual requests/tasks may carry shorter deadlines.

When entering `DRAINING`:

- Never reset deadlines of running requests.
- Shorten deadlines to match the shutdown deadline if allowed by contract.
- Reject new tasks whose expected duration exceeds remaining budget.
- Never retry expired operations.
- Propagate remaining time downstream.
- Cancel child tasks when parents expire.

A request with 2 seconds left while shutdown has 20 seconds left must still finish within its own 2-second deadline. Conversely, a request with 60 seconds left while shutdown has 10 seconds left must drain/cancel at the outer bound.

## 14. Java Shutdown Hooks

The JVM supports registering shutdown hooks:

~~~java
Runtime.getRuntime().addShutdownHook(
    new Thread(
        () -> shutdownCoordinator.shutdown(Duration.ofSeconds(30)),
        "application-shutdown"
    )
);
~~~

This example fits applications managing lifecycles themselves. Frameworks like Spring Boot may already manage graceful shutdown and their own hooks. Never register multiple independent coordinators closing the same resources.

### When Do Shutdown Hooks Run?

Shutdown hooks normally run when the JVM initiates shutdown due to `SIGTERM` or `System.exit`. The JVM runs hooks concurrently; no ordering guarantee exists between hooks.

Therefore:

- Never rely on registration order to close dependencies.
- Use one explicitly ordered lifecycle coordinator.
- Hooks must never block indefinitely.
- Never let a hook depend on an executor already shut down by another hook.
- Never assume hooks run on `SIGKILL`, `Runtime.halt`, or process/node crashes.

### Idempotency

The coordinator must guard against repeated calls:

~~~java
private final AtomicBoolean shutdownStarted = new AtomicBoolean();

void shutdown(Duration budget) {
    if (!shutdownStarted.compareAndSet(false, true)) {
        return;
    }

    // Begin phases per deadline.
}
~~~

If the `preStop` endpoint already moved the app to `DRAINING`, the later hook must continue the same lifecycle rather than launching a second cleanup pass.

## 15. Java: Coordinator with an Overall Deadline

The example below shows coordination structure. Components must provide bounded APIs or manage their own timeouts; never allow an arbitrary `close()` to block forever.

~~~java
final class ShutdownCoordinator {
    private final AtomicBoolean started = new AtomicBoolean();
    private final Readiness readiness;
    private final HttpIntake http;
    private final ConsumerGroup consumers;
    private final Scheduler scheduler;
    private final InFlightTracker inFlight;
    private final WorkerPool workers;
    private final ResourceCloser resources;
    private final Telemetry telemetry;
    private final Duration cancellationReserve;
    private final Duration closeReserve;
    private final Duration telemetryReserve;

    void shutdown(Duration budget) {
        if (!started.compareAndSet(false, true)) {
            return;
        }

        long deadline = System.nanoTime() + budget.toNanos();
        long telemetryReserveNanos = telemetryReserve.toNanos();
        long closeReserveNanos = closeReserve.toNanos();
        long cancellationReserveNanos = cancellationReserve.toNanos();
        long closeDeadline = deadline - telemetryReserveNanos;
        long cancellationDeadline = closeDeadline - closeReserveNanos;
        long drainDeadline = cancellationDeadline - cancellationReserveNanos;

        readiness.markNotReady();
        scheduler.stopScheduling();
        consumers.pausePolling();
        http.stopAcceptingNewRequests();

        inFlight.awaitUntil(drainDeadline);
        workers.awaitUntil(drainDeadline);
        consumers.awaitInFlight(drainDeadline);

        consumers.cancelUnfinished();
        workers.cancelOutstanding();
        consumers.awaitTerminationUntil(cancellationDeadline);
        workers.awaitUntil(cancellationDeadline);

        resources.closeWithin(closeDeadline);
        telemetry.flushWithin(deadline);
    }
}
~~~

This is pseudocode with illustrative APIs. Reserves must derive from validated configuration and remaining time after `preStop`/runtime margins. Draining stops before the overall deadline so cancellation, close, and flush still have time. If draining waits up to the overall deadline, subsequent steps get zero budget.

### Partitioning Phase Deadlines

~~~java
long telemetryDeadline = shutdownDeadline;
long closeDeadline = telemetryDeadline - telemetryReserveNanos;
long cancellationDeadline = closeDeadline - closeReserveNanos;
long drainDeadline = cancellationDeadline - cancellationReserveNanos;

inFlight.awaitUntil(drainDeadline);
workers.awaitUntil(drainDeadline);
consumers.awaitInFlight(drainDeadline);
workers.cancelOutstanding();
workers.awaitUntil(cancellationDeadline);
resources.closeWithin(closeDeadline);
telemetry.flushWithin(telemetryDeadline);
~~~

This remains pseudocode. Validate non-negative durations, ensure the sum of phase budgets does not exceed the total budget, and guard against arithmetic overflow on unbounded duration configs. When one phase ends early, the next phase can use the leftover time without exceeding the next deadline.

## 16. Bounded Executor Shutdown

With `ExecutorService`:

~~~java
try {
    executor.shutdown();

    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();

        if (!executor.awaitTermination(3, TimeUnit.SECONDS)) {
            recordShutdownTimeout();
        }
    }
} catch (InterruptedException interrupted) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

The example shows illustrative timeouts. In production, numbers must come from remaining shutdown budget rather than hard-coding independently of the orchestrator grace period. If the coordinating thread is interrupted, the code requests stopping the executor and restores interrupt status so callers can handle the signal.

### Meaning of the Steps

- `shutdown()`: rejects new tasks, lets submitted tasks continue.
- `awaitTermination()`: waits with a time bound.
- `shutdownNow()`: requests interrupting running tasks and returns unstarted tasks.
- Second `awaitTermination`: gives tasks a chance to react and exit.

`shutdownNow()` does not guarantee running tasks stop. Tasks require cooperative interruption/cancellation. Never release resource permits or mark tasks stopped while workers are still running.

### Unstarted Tasks

The task list returned from `shutdownNow()` must be handled by ownership:

- If tasks belong to a durable queue, let the broker redeliver or requeue.
- If tasks are in-memory only, record dropped tasks per contract.
- Never blindly re-run tasks if side effects may already have occurred.
- Ensure idempotency when tasks are redelivered.

## 17. Closing Resources in Ownership Order

A generally sound sequence:

1. Stop intake and new work creation.
2. Drain requests/tasks using resources.
3. Cancel/roll back/checkpoint remaining work.
4. Stop executors after tasks finish.
5. Close connection pools and clients after no borrowers remain.
6. Close files, sockets, buffers, and remaining application-owned native resources.
7. Flush telemetry/logs and close exporters.

Exact order follows the dependency graph. If workers still need the DB to commit, never close the DB pool before workers finish. If a telemetry exporter uses its own HTTP client, never close that client before flushing.

### Resource Owners Are Responsible for Cleanup

Each resource needs a clear owner:

- Server owner closes listeners and connections.
- Consumer owner pauses/closes consumers.
- Task owner closes task streams/files/statements.
- Pool owner closes the pool after borrowers drain.
- Application lifecycle owner coordinates overall order.

Never allow multiple shutdown hooks to close the same connection pool or executor without idempotency.

### Close Can Block

Some client closes/flushes wait on the network or workers. Configure timeouts where APIs support them, run cleanup inside an appropriate bounded executor, and allocate dedicated time. Never wait indefinitely inside shutdown hooks.

## 18. Transactions and In-Flight Data Writes

When shutdown occurs mid-transaction:

- If commit already completed, keep the committed outcome.
- If uncommitted, roll back when possible.
- If commit outcome is unknown due to connection loss, use idempotency keys or query operation status before retrying.
- Never record a "success" status merely because the process is shutting down.
- Never ACK messages before side effects are durable.

For files or object storage:

- Write to temporary/staging paths.
- Flush data per contract.
- Atomically rename/commit metadata if supported by the system.
- Delete staging files of cancelled tasks.
- Subsequent startups can detect and clean up leftover staging artifacts.

Graceful shutdown reduces the probability of mid-flight interruption; durability protocols handle interruptions that still happen.

## 19. HTTP Clients, JDBC Pools, and Socket Cleanup

Before closing clients/pools:

- Wait for requests using the client to finish.
- Cancel remaining calls at the deadline.
- Close response bodies/streams.
- Cancel statements and roll back uncommitted transactions.
- Return connections to the pool once operations stop using them.
- Close pools/clients afterward.

Do not close the JDBC pool immediately upon receiving `SIGTERM` if running requests need connections to commit or roll back. Nor let borrowers hold connections indefinitely past the drain deadline.

### Sockets and Server Listeners

Stop accepting new connections while letting existing connections finish per policy. For idle connections or long streams, enforce drain timeouts. Close sockets before the hard deadline so the runtime does not have to kill the process while sockets still hold resources.

## 20. Long-Running Tasks and Checkpoints

Batches, exports, media processing, and background computations can outlast the termination grace period.

Design long tasks with:

- Periodic checkpoints.
- Durable progress state.
- Cancellation tokens.
- Maximum task durations.
- Idempotent chunk processing.
- Lease/ownership tokens.
- Temporary output cleanup.
- Resume protocols when a new process starts.

At shutdown:

1. Stop accepting new tasks.
2. Ask running tasks to checkpoint at a safe point.
3. Grant a brief budget for checkpointing.
4. Cancel tasks that fail to checkpoint before budget expires.
5. Let the durable queue reassign the task.
6. New instances resume from valid checkpoints.

Never try to finish a 30-minute batch inside a 30-second grace period. Split batches into resumable units of work.

## 21. Shutdown and Virtual Threads

Virtual threads do not make shutdown automatically safe. Applications still must:

- Stop submitting new operations.
- Track active tasks.
- Propagate cancellation/deadlines.
- Close resources used by tasks.
- Wait for tasks to stop within budget.
- Avoid leaving thousands of virtual threads waiting on connections after the container drained.

Structured concurrency can help manage child tasks by scope, though scopes and APIs depend on JDK/framework versions. Even with virtual threads, DB pools, sockets, file descriptors, and downstream capacity remain finite.

## 22. Startup and Shutdown Readiness

Shutdown readiness continues the startup lifecycle:

- Startup: switch readiness true only when dependencies and application state are ready.
- Running: readiness reflects capacity to accept new traffic.
- Draining: readiness turns false before the process closes.
- Terminated: process has exited.

Never use a readiness endpoint that only checks whether the process is alive. It must reflect application state, yet should not run heavy dependency checks on every probe.

Liveness exists to detect processes unable to progress. Never fail liveness merely to pull an instance from traffic at shutdown; readiness/draining already handles that.

## 23. Multiple Shutdown Signals and Repeated Calls

An application may receive multiple stop requests:

- `preStop` endpoint.
- `SIGTERM`.
- Operator invoking internal drain.
- Framework context close.
- JVM shutdown hook.
- Application admin endpoint.

All must converge on one coordinator/state machine.

Rules:

- `RUNNING` → `DRAINING` transitions happen exactly once.
- Shutdown deadlines must never extend on repeated signals.
- Never spawn multiple cleanup threads for the same resource.
- Repeated calls return current status or the already-started drain result.
- Errors in one phase must not skip essential cleanup phases.
- Record the shutdown initiator and monotonic timestamp.

A second `SIGTERM` must not be treated as a deadline extension. The runtime still enforces its own hard deadline and may send `SIGKILL`.

## 24. Shutdown Failures and Fallbacks

If a component fails to stop on time:

- Log the component, phase, and remaining budget.
- Issue cancellation/interruption per API.
- Do not block other independent components if concurrent cleanup is safe.
- Close resources that can be closed without breaking other tasks.
- Preserve durable state so new instances recover.
- Exit before the hard deadline once budget is exhausted.

Do not attempt heavy diagnostic dumps with only a few hundred milliseconds remaining. Collect lightweight logs/metrics while ample budget remains; run deep diagnostics beforehand or out-of-process.

### Never Fake Cleanup Success

If tasks are still running after cancellation timeout, explicitly record outstanding tasks. Never log shutdown completed or fake permit releases. The runtime may kill the process; the next startup must rely on the recovery protocol.

## 25. Kubernetes Example with a Drain Endpoint

An illustrative configuration:

~~~yaml
apiVersion: v1
kind: Pod
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: api
      image: example/api:latest
      ports:
        - name: http
          containerPort: 8080
        - name: admin
          containerPort: 8081
      readinessProbe:
        httpGet:
          path: /ready
          port: http
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: admin
            scheme: HTTP
~~~

The `/internal/drain` endpoint must transition state to `DRAINING` and return quickly. Once `preStop` finishes, the runtime sends the stop signal; the JVM shutdown hook or framework lifecycle continues drain/cancel/close within the remaining budget.

Ensure the admin port is not public and the drain endpoint enforces proper authorization. If the readiness probe merely reads a state variable, the transition to false must happen synchronously before the endpoint returns its response.

## 26. Dockerfile and Stop Command Example

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /opt/app
COPY app.jar /opt/app/app.jar
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/opt/app/app.jar"]
~~~

Stop with an explicit grace period:

~~~sh
docker stop --timeout 45 my-api
~~~

If using a shell wrapper, use `exec` so Java replaces the shell:

~~~sh
#!/bin/sh
set -eu
exec java -jar /opt/app/app.jar
~~~

Test the actual built image; a correct Dockerfile does not guarantee runtime deployment has not added another outer wrapper.

## 27. Observability for Shutdown

Shutdown needs metrics/logs answering: when did the signal arrive, how much time remains, which requests have not drained, and which resources failed to close?

### Lifecycle Metrics

- Shutdown initiated count.
- Shutdown reason/signal.
- Current lifecycle state.
- Shutdown duration.
- Time spent in `preStop`/drain/cancel/close/flush where measurable.
- Remaining budget at each phase.
- Normal exit and forced termination counts from the platform.

### In-Flight Work

- Active HTTP requests.
- Active streams/WebSocket sessions.
- Active worker tasks.
- Queue pending count/age.
- Consumer in-flight messages.
- Consumer lag/partition assignment.
- Outstanding cancellation count.

### Cleanup Outcomes

- Cancel requested/acknowledged/completed.
- Tasks still running at deadline.
- Connection pool close duration/errors.
- Open file/socket count if available.
- Transaction rollback count.
- Checkpoint success/failure.
- Telemetry flush success/timeout.

`SIGKILL` denies the process a chance to emit final metrics. Forced terminations must be observed via container runtime/orchestrator events, exit codes, and termination reasons at the platform layer.

### Structured Shutdown Logs

Each phase log should contain:

- Application instance/pod identity.
- Shutdown reason.
- Lifecycle state.
- Phase name.
- Monotonic elapsed duration or normalized elapsed time.
- Remaining budget.
- In-flight count.
- Outcome/error.

Never log payloads, credentials, or user data in shutdown logs.

## 28. Alerts and Runbooks

Useful alerts:

- Shutdown duration frequently near the grace period.
- Pods/containers frequently ending in forced kills.
- `preStop` hook timeouts.
- Draining fails to reduce in-flight count.
- Consumer lag spikes abnormally after rollouts.
- Cleanup/telemetry flush timeouts.
- Executor tasks still running past cancellation grace.
- Connection pools failing to close or dragging out closes.
- Rolling deployments degrading core SLOs because too many replicas drain simultaneously.

When an alert fires:

1. Check termination reasons and runtime events.
2. Compare `preStop` duration against the grace period.
3. Identify which phase consumes the most budget.
4. Inspect still in-flight requests/streams/tasks.
5. Verify signals actually reached the JVM process.
6. Check PID 1 and wrappers.
7. Identify which dependencies/drivers lack cancellation support.
8. Tune request/task deadlines or checkpoints.
9. Increase grace periods only after confirming valid work genuinely needs more time.
10. Re-test rollouts and forced terminations.

Increasing grace periods can be valid for workloads with measured drain times. However, if tasks lack deadlines or leak, extending time only delays the failure.

## 29. Testing Graceful Shutdown

Test in staging or test containers under realistic workloads.

### Signal and Process Tests

- `SIGTERM` directly to the Java process.
- `SIGTERM` when a shell is PID 1.
- Exec-form entrypoint.
- Container with an init process.
- `SIGKILL` before cleanup finishes.
- Runtime stop timeout shorter than shutdown duration.
- Repeated signals or repeated admin drain calls.

### Request Drain Tests

- Short in-flight requests.
- Requests approaching the deadline.
- New requests arriving after readiness turns false.
- Keep-alive connections sending new requests.
- Active HTTP/2 streams.
- Long-lived WebSockets/SSE.
- Requests calling slow downstreams.

### Background Work Tests

- Scheduler about to submit a task.
- Consumer processing a message.
- Processed message not yet ACKed.
- Task needing checkpoints.
- Task ignoring interrupts.
- Executor queue holding unstarted tasks.
- Pending retry timers.

### Resource Cleanup Tests

- JDBC transaction commits/rollbacks.
- HTTP response bodies/streams.
- Sockets/file descriptors.
- Native/direct buffer owners.
- Connection pools with active borrowers.
- Telemetry exporters requiring flushing.
- Cleanup APIs blocking or throwing exceptions.

### Assertions

- Readiness turns false immediately when draining starts.
- No new work admitted outside policy.
- In-flight requests/tasks drain or cancel within budget.
- Unfinished work is never ACKed/committed.
- Side effects do not duplicate on redelivery.
- Pools/sockets/files close via proper owners.
- Telemetry flushes respect timeouts.
- Process exits before the grace deadline under normal conditions.
- `SIGKILL` cases are never expected to run shutdown hooks.
- Fresh startups recover remaining incomplete tasks/checkpoints.

## 30. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking `SIGKILL` runs shutdown hooks | Cleanup and final data lost | Commit/checkpoint frequently |
| Shell as PID 1 without forwarding signals | JVM misses `SIGTERM` on time | Exec-form or init/signal proxy |
| App timeout equal to full grace period | No time left for `preStop`/runtime | Subtract hooks and safety margin |
| Sleeping too long in `preStop` | Exhausts termination budget | Fast hook, measure propagation |
| Setting readiness false only | Keep-alive/streams keep sending work | Admission gate and server drain |
| Using liveness to drain | Pods may restart/get killed | Use readiness and lifecycle states |
| Closing DB pools before draining requests | Unexpected transaction errors/rollbacks | Drain borrowers before closing |
| Stopping executors before schedulers | Schedulers submit to closed executors | Stop producers before workers |
| Acking messages before tasks commit | Messages lost on kill | Ack after durable success |
| Waiting indefinitely on requests | Killed by `SIGKILL` | Deadlines and bounded draining |
| Treating `shutdownNow` as tasks stopped | Tasks still hold resources | Track actual termination |
| Every component registers its own hook | Races and out-of-order closes | Single coordinator with clear owners |
| Untimed telemetry flushes | Process fails to exit | Short flush budget |
| Raising grace periods to hide leaks | Slow shutdowns with bugs still present | Investigate phases and resource owners |
| Never testing real wrappers/containers | Local vs. production divergence | Test real images/deployments |

## 31. Design Checklist

- [ ] Container image declares a clear stop signal.
- [ ] Java is PID 1 or a wrapper forwards signals properly.
- [ ] `SIGTERM` initiates the shutdown lifecycle.
- [ ] `SIGKILL` is treated as unhandleable forced termination.
- [ ] Docker/Kubernetes grace periods fit measured shutdown durations.
- [ ] `preStop` is counted inside the total grace period.
- [ ] Safety margin exists for runtime and scheduling overhead.
- [ ] Readiness flips false when draining starts.
- [ ] Liveness is never used as a drain signal.
- [ ] Server stops admitting new requests and drains existing connections.
- [ ] Schedulers/producers stop before worker executors.
- [ ] Consumers pause polling and ACK/commit per semantics.
- [ ] Requests/tasks have deadlines and cancellation.
- [ ] Transactions commit or roll back in a controlled manner.
- [ ] Resources close in ownership/dependency order.
- [ ] Shutdown coordinator is idempotent.
- [ ] Every phase has timeouts and total budget is finite.
- [ ] Logs/metrics/traces flush within budget.
- [ ] Checkpoints/idempotency support recovery after forced kills.
- [ ] `SIGTERM`, `SIGKILL`, `preStop`, PID 1, and rollouts are tested.
- [ ] Dashboards/alerts surface forced terminations and shutdown phases.

## Conclusion

A container stop signal is a request to begin terminating the process within a granted time window. `SIGTERM` gives the JVM an opportunity to execute its shutdown lifecycle; `SIGKILL` terminates the process immediately without running hooks. PID 1, shell wrappers, and signal forwarding determine whether the JVM actually receives the stop request.

In Kubernetes, the termination grace countdown includes `preStop` duration. In Docker, the stop timeout dictates how long the runtime waits before force-killing. Applications must calculate actual remaining budgets after hooks and safety margins, then split them across draining, cancellation, resource closing, and telemetry flushing.

An idempotent shutdown coordinator should transition readiness to false, stop intake, pause producers/consumers, drain requests/tasks, cancel remaining work, close resources by ownership, and flush telemetry within the deadline. Never ACK uncommitted work and never assume a cancellation request already stopped remote work. Checkpoints, transactions, and idempotency protect data when graceful shutdown cannot finish.

Measure overall shutdown duration and individual phases in production-like environments, test real process trees/containers, and base grace periods on real data. The goal is for processes to exit normally before the hard deadline while new instances can safely recover any incomplete work.
