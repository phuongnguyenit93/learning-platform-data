# Managing Shutdown Hooks and Ordering with Framework Lifecycles

When the JVM stops, the application must stop admitting new work, complete or cancel running work, and then close resources in the appropriate order. A Java application often has multiple lifecycle layers: JVM shutdown hooks, framework lifecycles, bean destruction callbacks, server listeners, executors, schedulers, connection pools, HTTP clients, and telemetry exporters. If every component registers its own shutdown hook, closing order becomes unpredictable and a resource may be closed while another component still needs it.

The core principle is that **JVM shutdown hooks initiate process termination; the framework lifecycle coordinates the shutdown order of components belonging to the application context**. In the **RUNTIME_RESOURCE_MANAGEMENT** module, managing this ordering properly prevents abandoned tasks, prematurely closed connections, hung threads, and resource leaks during shutdown.

## 1. Lifecycle Layers in a Java Application

A Java process can have several distinct lifecycle layers:

| Layer | Role | Example |
|---|---|---|
| JVM lifecycle | Initiates process shutdown sequence | Shutdown hooks |
| Framework context | Coordinates stopping components in the application | Spring `ApplicationContext` |
| Component lifecycle | Stops admitting work and completes running work | Server, listener, consumer |
| Resource destruction | Releases resources owned by components | `DataSource`, HTTP client, executor |
| Process/container lifecycle | Enforces deadlines and terminates the process | Kubernetes, systemd, container runtime |

Each layer has its own contract. Never use JVM hooks to replace the framework lifecycle when the framework already provides a context-closing mechanism.

## 2. What Is a JVM Shutdown Hook?

A JVM shutdown hook is a thread registered with `Runtime` to execute when the JVM begins a normal shutdown sequence.

Example:

~~~java
Thread hook = new Thread(
        () -> System.out.println("JVM is shutting down"),
        "application-shutdown"
);

Runtime.getRuntime().addShutdownHook(hook);
~~~

When shutdown starts, the JVM launches registered hooks. Hooks execute in dedicated threads and must finish before the JVM exits normally.

Shutdown hooks suit a process-level action required when the JVM stops, or acting as the entry bridge into a lifecycle coordinator. A hook is not a scheduler for managing the closing order of every bean and resource.

## 3. Execution Order Across Multiple Shutdown Hooks Is Not Guaranteed

If multiple hooks are registered, the JVM does not guarantee the order in which they start or finish. Hooks may be launched concurrently.

Unsafe example:

~~~java
Runtime.getRuntime().addShutdownHook(
        new Thread(dataSource::close, "close-database")
);

Runtime.getRuntime().addShutdownHook(
        new Thread(workerExecutor::shutdown, "stop-workers")
);
~~~

You cannot assume the executor always stops before the `DataSource` simply because one hook was registered before or after another. If the `DataSource` closes while workers still execute queries, workers can fail or leave partial state.

When operations have dependencies, place ordering inside a single coordinator or delegate to a framework lifecycle with clear semantics.

## 4. Shutdown Hooks Do Not Guarantee Absolute Cleanup

Shutdown hooks run only on shutdown paths where the JVM can execute its shutdown sequence. They are not guaranteed to run in every scenario:

- The process is force-killed.
- The machine or node loses power.
- The kernel crashes.
- The container runtime or host stops abruptly.
- The runtime invokes `halt` instead of normal shutdown.
- The JVM crashes in a state unable to run hooks.

In Kubernetes, `SIGTERM` normally gives the JVM an opportunity to begin normal shutdown; `SIGKILL` upon grace period expiration will not run hooks. Therefore, data and resources must be crash-safe rather than relying solely on shutdown hooks for data commits or mandatory cleanup.

## 5. Shutdown Hooks Must Never Call `System.exit()`

Never call `System.exit()` inside a shutdown hook. Once the shutdown sequence has started, a subsequent exit call may wait indefinitely while hooks are running, causing a deadlock.

Likewise, never call `Runtime.halt()` to force another hook to finish. `halt` bypasses the shutdown sequence and can skip remaining cleanup.

A hook should invoke a close method with a clear contract, wait for a finite duration, and record the outcome.

## 6. Hooks Can Hang JVM Shutdown

The JVM waits for shutdown hooks to finish during a normal shutdown sequence. If a hook waits indefinitely, the process may fail to exit.

Common causes:

- Calling network APIs without timeouts.
- Awaiting executors without deadlines.
- Waiting on a lock held by a thread making no further progress.
- One hook waiting on another in an unguaranteed order.
- Flushing telemetry or log exporters indefinitely.
- Spawning a new thread and awaiting its completion without a timeout.

Every shutdown operation must have a finite deadline or timeout. When budget expires, record incomplete cleanup and let the supervisor terminate the process per policy.

## 7. Framework Lifecycles and JVM Hooks Serve Different Roles

Framework lifecycles understand components within the application context and dependencies between them. A JVM hook only knows a thread to invoke on process shutdown.

A framework may register its own JVM shutdown hook to close its context. When that hook runs, the framework stops lifecycle components sequentially and invokes destruction callbacks per its rules.

If the application adds another hook to close individual beans, two shutdown flows can run in parallel and break dependency ordering. Maintain a single lifecycle owner per resource.

## 8. Spring `ApplicationContext` and Shutdown Integration

In Spring applications, closing the `ApplicationContext` triggers lifecycle shutdown and destruction callbacks. Spring Boot typically manages closing the application context on JVM shutdown; Spring Framework also provides `registerShutdownHook()` on the context when an application needs to register explicitly.

Check how the context is created and managed in your specific version/framework. If Spring Boot already manages the shutdown hook, do not register an extra hook just to call `close()` again.

For manually created contexts, use `try-with-resources` or call `close()` in the appropriate lifecycle owner. Avoid having multiple components assume ownership of the same context.

## 9. Stop Order with `SmartLifecycle`

Spring provides `Lifecycle` and `SmartLifecycle` so components can participate in `ApplicationContext` start/stop.

`SmartLifecycle` has a `phase`. Components with higher phase values start after lower-phase components and stop before lower-phase components.

Conceptual ordering example:

| Component | Illustrative phase | Intent |
|---|---:|---|
| Inbound listener/server | 300 | Stop accepting requests early |
| Message consumer | 250 | Stop receiving new messages |
| Worker/drain coordinator | 200 | Finish work in flight |
| Internal scheduler | 100 | Stop scheduling new work |
| Shared dependency/resource | 0 | Close after consumers stop |

Phase values are examples. Choose values based on actual dependencies and framework semantics. Never assign phases merely for tidy numbers.

## 10. Stop Phase and Destruction Callbacks Are Two Separate Steps

When a Spring context closes, the lifecycle processor stops beans participating in `Lifecycle`/`SmartLifecycle`. Afterward, the framework executes bean destruction callbacks such as `@PreDestroy`, `DisposableBean.destroy()`, or configured destroy methods.

Thus, stop and destroy are not one single callback:

- Stop: stop accepting work, halt activity, and drain the component.
- Destroy: release resources and end the bean's lifecycle.

For example, a server can stop accepting requests in the stop phase, wait for in-flight requests to finish, and then close sockets and executors in the destruction phase. Closing sockets or pools too early breaks other components that still need them while draining.

## 11. Using `@PreDestroy` for Bean Cleanup

Jakarta `@PreDestroy` or the framework's equivalent annotation marks cleanup methods invoked when a bean is destroyed.

~~~java
@Component
final class LocalCache {

    @PreDestroy
    void close() {
        clearTemporaryState();
    }
}
~~~

This method fits short, synchronous cleanup owned by the bean. It should not orchestrate whole-application shutdown or wait long for asynchronous tasks.

If cleanup requires ordering across multiple components, use lifecycle phases or a dependency graph rather than relying on arbitrary order across independent callbacks.

## 12. `DisposableBean` and Destroy Methods

Spring supports contracts like `DisposableBean.destroy()` and bean-configured destroy methods. These are ways of declaring destruction callbacks.

Do not implement multiple overlapping cleanup mechanisms for the same resource if they can invoke `close` repeatedly. Choose one owner and make `close` idempotent if multiple call paths remain possible.

When a bean needs to close a resource it created itself, a destruction callback is the right place. When it needs to stop traffic or drain tasks, perform that in the earlier lifecycle stop phase.

## 13. Dependency Ordering When Destroying Beans

The Spring container tracks dependencies between beans. Dependent beans are normally destroyed before the beans they depend on, keeping dependencies alive while dependent beans clean up.

For example, a service depending on a `DataSource`: the service must stop/destroy before the `DataSource` so it no longer queries the database once the pool closes.

Do not rely on bean declaration order in source files to infer destruction order. Declare true dependencies via constructor injection or dependency metadata so the framework knows ownership relationships.

## 14. `@Order` Is Not a General Mechanism for Shutdown Ordering

`@Order` can affect the ordering of certain injected collections, filters, interceptors, or callbacks per their specific contracts. It is not a general mechanism for ordering all bean destruction callbacks.

With Spring `SmartLifecycle`, use `phase`. With bean dependencies, declare dependencies. For a custom cleanup sequence, use an explicitly ordered coordinator.

Always verify the semantics of a given annotation/API; never infer shutdown order solely from an annotation named `Order`.

## 15. Modeling Shutdown via a Dependency Graph

Map resource dependencies before choosing closing order.

Example:

~~~text
Inbound traffic
      |
      v
Request handlers -----> JDBC DataSource
      |                         ^
      v                         |
Worker executor ---------------+
      |
      v
HTTP client -----> Remote service

Telemetry exporter receives events from all components
      |
      v
Telemetry backend
~~~

Inbound traffic must stop first so no new requests enter. Workers must finish before `DataSource` and HTTP clients close. The telemetry exporter should flush after telemetry-emitting components stop, yet before the process exhausts its shutdown budget.

This is a conceptual dependency graph; real systems may require additional phases or coordinators.

## 16. Typical Shutdown Sequence

A commonly used sequence:

1. Mark the instance no longer ready.
2. Stop accepting new requests, messages, and scheduled work.
3. Stop admission into queues or semaphores.
4. Drain in-flight requests/tasks within deadline.
5. Cancel pending tasks that expired or are no longer valuable.
6. Close transactions and return connections/buffers/file handles.
7. Complete executor, scheduler, and consumer shutdown after intake stops and work drains.
8. Close HTTP clients, `DataSource`, and resource pools.
9. Flush log/trace/metric exporters with a timeout.
10. Finish context closing and allow the process to exit.

Exact order depends on component ownership. For instance, executors may need to stay alive during draining; connection pools must remain alive until the last worker returns its connection.

## 17. Stop Admitting Work Before Draining

Graceful shutdown starts by blocking new work. If you simply wait for an executor to empty while the server still accepts requests, the queue can keep refilling and draining may never complete.

Common steps include:

- Readiness flips to false.
- Load balancers/service discovery stop routing new requests.
- Server stops accepting new connections or new requests per framework behavior.
- Message consumers pause/stop polling.
- Schedulers stop spawning new jobs.
- Admission gates reject new operations.
- Queues reject new tasks outside defined policy.

Note that readiness propagation has latency. The server may need to keep existing connections alive while stopping acceptance of new requests.

## 18. Draining In-Flight Requests and Tasks

Draining means waiting for already-accepted operations to complete within a finite duration.

Know precisely what counts as in-flight:

- Requests inside handlers.
- Tasks submitted but not yet started.
- Tasks running in executors.
- Messages received but not yet acked.
- Futures awaiting downstream responses.
- Open transactions.
- Streams or response bodies not yet consumed/closed.

Do not count active threads alone. A task may be queued after submission; an async operation may continue after the submitting thread returns.

Use a lifecycle tracker or framework/server metrics to determine live operation counts.

## 19. Bounded Drain Deadlines

Do not wait indefinitely for every request to finish. Set a drain deadline shorter than the total shutdown grace period so time remains for cleanup.

Example:

~~~java
long deadline = System.nanoTime()
        + TimeUnit.SECONDS.toNanos(20);

while (inFlight.get() > 0) {
    long remaining = deadline - System.nanoTime();

    if (remaining <= 0) {
        break;
    }

    TimeUnit.NANOSECONDS.sleep(
            Math.min(remaining, TimeUnit.MILLISECONDS.toNanos(100))
    );
}
~~~

This example illustrates polling; production code should use `Condition`, `CountDownLatch`, `Phaser`, or lifecycle callbacks to avoid unnecessary polling. Use `System.nanoTime()` for internal elapsed time and deadlines.

When the deadline expires, apply an explicit policy: cancel remaining tasks, record the unfinished count, and proceed with closing resources per contract.

## 20. Executor Shutdown and Pending Tasks

With `ExecutorService`, `shutdown()` stops admitting new tasks while letting submitted tasks continue. `awaitTermination()` waits up to a bounded time. `shutdownNow()` attempts to interrupt running tasks and returns unstarted tasks per implementation contract.

~~~java
executor.shutdown();

try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        recordPendingTasks(neverStarted.size());

        if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
            recordExecutorDidNotTerminate();
        }
    }
} catch (InterruptedException interrupted) {
    List<Runnable> neverStarted = executor.shutdownNow();
    recordPendingTasks(neverStarted.size());
    Thread.currentThread().interrupt();
}
~~~

`shutdownNow()` does not guarantee running tasks stop immediately. Tasks must react to interruption or cancellation. Unstarted tasks may require cleaning up leases/permits acquired before submission.

## 21. Never Close Dependencies While Workers Still Use Them

If workers still run queries, do not close the `DataSource` before workers. If callbacks still send HTTP calls, do not close the HTTP client before callbacks. If tasks still hold `ByteBuf`s, do not dispose allocators or pools before ownership ends.

A useful rule is closing in reverse dependency order: components using a resource stop first, and the used resource closes afterward.

When the shutdown deadline expires while workers have not stopped, a final policy is needed. You may close resources to force operations to fail, recognizing this is a forced shutdown and recording that tasks/transactions may be interrupted.

## 22. Closing Connection Pools After Transactions and Workers

A typical database sequence:

1. Stop accepting new requests/jobs.
2. Wait for current transactions to commit/roll back.
3. Wait for workers to stop using the `DataSource`.
4. Close the `DataSource`/pool.
5. Close database-related schedulers/maintenance components if not managed by the pool itself.

Do not call `DataSource.close()` from multiple independent beans. Designate the pool-owning bean and a single lifecycle path to close it.

Connection leaks or hung transactions can prevent draining from completing. Monitor active connections, transaction ages, and remaining shutdown time.

## 23. Closing HTTP Clients and Sockets

HTTP clients can manage connection pools, selectors/event loops, timers, and response bodies. Before closing:

- Stop sending new requests.
- Cancel or finish pending requests per policy.
- Read or close response bodies.
- Wait for transports to finish cleanup.
- Close the client and event loops.
- Free buffers/native resources if required by the API.

Do not simply close the client and assume all futures completed. Verify close semantics of the client library and request cancellation.

## 24. Schedulers Must Stop Spawning New Work

`ScheduledExecutorService` or framework schedulers can keep triggering tasks during shutdown. Stop schedulers early during work-intake cessation.

Distinguish running tasks from scheduled-but-unstarted tasks. Policies may:

- Prevent delayed tasks from running after shutdown.
- Allow current periodic tasks to finish.
- Cancel scheduled futures.
- Record dropped tasks.
- Clean up resources/leases held by pending tasks.

Never let schedulers spawn new tasks after worker executors or dependencies have closed.

## 25. Shutdown Hooks Should Only Bridge to the Framework Context

If the framework already owns the application context, the JVM-level hook should invoke only the single context close/shutdown method managed by the framework. Do not add separate hooks for `DataSource`, executors, HTTP clients, and schedulers if those resources are lifecycle-managed beans.

A simple hook:

~~~java
Thread hook = new Thread(() -> {
    try {
        applicationContext.close();
    } catch (RuntimeException error) {
        logger.error("Application context shutdown failed", error);
    }
}, "application-context-shutdown");

Runtime.getRuntime().addShutdownHook(hook);
~~~

This example applies only when `applicationContext` does not already have a shutdown hook managed by the framework or launcher. If the framework registers a hook automatically, adding this hook creates two competing close paths.

## 26. A Single Shutdown Coordinator for Self-Managed Applications

Applications not using a framework lifecycle can build a single coordinator with explicit phases and timeouts.

~~~java
final class ShutdownCoordinator {
    private final AtomicBoolean started = new AtomicBoolean();
    private final Server server;
    private final ExecutorService workers;
    private final DataSourceOwner database;
    private final Telemetry telemetry;

    ShutdownCoordinator(
            Server server,
            ExecutorService workers,
            DataSourceOwner database,
            Telemetry telemetry) {
        this.server = server;
        this.workers = workers;
        this.database = database;
        this.telemetry = telemetry;
    }

    void shutdown() {
        if (!started.compareAndSet(false, true)) {
            return;
        }

        server.stopAccepting();

        workers.shutdown();
        boolean workersStopped = awaitWorkersOrCancel();
        if (!workersStopped) {
            recordForcedShutdown();
        }

        database.close();
        server.close();
        telemetry.flushWithTimeout();
    }

    private boolean awaitWorkersOrCancel() {
        try {
            if (workers.awaitTermination(10, TimeUnit.SECONDS)) {
                return true;
            }
            List<Runnable> pending = workers.shutdownNow();
            recordPendingTasks(pending.size());
            boolean stopped = workers.awaitTermination(2, TimeUnit.SECONDS);
            if (!stopped) {
                recordExecutorDidNotTerminate();
            }
            return stopped;
        } catch (InterruptedException interrupted) {
            List<Runnable> pending = workers.shutdownNow();
            recordPendingTasks(pending.size());
            Thread.currentThread().interrupt();
            return false;
        }
    }
}
~~~

This skeleton illustrates ownership and order. Production code must calculate an overall deadline, handle pending task cleanup, determine when the server closes, and ensure telemetry remains active long enough to record shutdown outcomes.

## 27. Idempotency When Multiple Shutdown Signals Arrive Simultaneously

Shutdown can be triggered by a JVM hook, framework event, admin endpoint, or orchestrator signal. If multiple paths call `close`, resources can be closed repeatedly or phases can execute concurrently.

Use a state machine or atomic guard so a single owner coordinates:

~~~java
enum State {
    RUNNING,
    STOPPING,
    STOPPED
}
~~~

Transition states with atomic compare-and-set. Subsequent callers should await the ongoing shutdown result or return per contract, never starting a second sequence.

Individual resource `close` methods should also be idempotent when permitted by APIs, though idempotent `close` does not replace clear ownership.

## 28. Startup and Shutdown Can Race

A shutdown signal can arrive while the application is still starting up. For instance, listeners may be open while dependencies are not yet ready, or executors created before schedulers are initialized.

Handle this by:

- Publishing readiness only after required startup phases finish.
- Ensuring shutdown during startup closes already-created resources.
- Never assuming every bean/resource already exists.
- Registering ownership immediately upon successful resource creation.
- Rolling back in reverse creation order if startup fails.
- Preventing background tasks from starting before lifecycle state reaches `RUNNING`.

A coordinator must track which resources initialized so it can clean up safely when startup only partially completed.

## 29. Spring `SmartLifecycle` Example for an Inbound Component

An inbound component can use `SmartLifecycle` to stop early by phase:

~~~java
@Component
final class InboundListenerLifecycle implements SmartLifecycle {
    private volatile boolean running;
    private boolean stopped;

    @Override
    public synchronized void start() {
        if (running) {
            return;
        }
        startListener();
        running = true;
        stopped = false;
    }

    @Override
    public void stop(Runnable callback) {
        try {
            stopInternal();
        } catch (RuntimeException failure) {
            recordStopFailure(failure);
            throw failure;
        } finally {
            callback.run();
        }
    }

    @Override
    public void stop() {
        stopInternal();
    }

    private synchronized void stopInternal() {
        if (stopped) {
            return;
        }

        try {
            stopAcceptingNewRequests();
            drainCurrentRequests();
        } finally {
            running = false;
            stopped = true;
        }
    }

    @Override
    public boolean isRunning() {
        return running;
    }

    @Override
    public int getPhase() {
        return 300;
    }
}
~~~

The example omits listener APIs and error policies. With `stop(Runnable)`, the callback must be invoked once the component stops; otherwise the lifecycle processor may wait until phase timeout. If `stop` throws an error, record the failure before invoking the callback per policy so the framework does not wait indefinitely. Draining must enforce its own deadline and never block forever.

## 30. `SmartLifecycle` Phases for Consumers and Dependencies

Consumers normally must stop polling/receiving before workers or dependencies close. One way to organize this:

- Consumers at a high phase to stop early.
- Worker/drain components at the next phase to finish received messages.
- `DataSource` or client dependencies at a lower phase so they close only after consumers/workers stop.

Verify the framework's exact stop order and bean phases. When sharing the same phase, frameworks may process multiple components using internal rules; never rely on class declaration order to establish dependencies.

If two components require strict ordering, express explicit dependencies or use a coordinator instead of relying on incidental scheduling.

## 31. `@PreDestroy` Is Unsuitable for Long Drains

`@PreDestroy` works well for closing bean-owned resources, but is a poor place to await a long, complex drain workflow.

For example, a `DataSource` bean can close its pool in the destroy phase after dependent components have stopped. A server listener should use lifecycle `stop` to stop accepting and drain requests earlier.

Do not put sleeps or unbounded polling inside `@PreDestroy`. If the framework enforces lifecycle phase timeouts, configure them deliberately and keep every callback within budget.

## 32. Other Frameworks Also Have Their Own Lifecycle Contracts

Frameworks provide distinct shutdown APIs: CDI containers have `@PreDestroy`, Quarkus has shutdown events, Micronaut has bean destruction/lifecycle events, and Jakarta EE has application lifecycle callbacks. Exact API names and ordering vary by framework and version.

General rules:

1. Use framework-managed lifecycles for container-managed components.
2. Use JVM hooks only at the process level when a bridge is needed.
3. Never assume one framework's callback order matches another's.
4. Read the contract for the exact version used.
5. Test actual ordering in integrated applications.

Never mix multiple lifecycle mechanisms for the same resource without a single coordinating owner.

## 33. Kubernetes Grace Periods and Shutdown Hooks

When Kubernetes terminates a Pod, kubelet initiates the termination grace period. If a `preStop` hook is configured, it runs before the container receives `SIGTERM`; `preStop` duration counts inside the total grace period.

Once the container receives the stop signal, the JVM gets a chance to run shutdown hooks and the framework lifecycle. If the process has not exited when the grace period expires, the runtime can send `SIGKILL`.

Therefore, the total budget must account for:

- `preStop` duration.
- Readiness/load balancer propagation.
- Stopping traffic acceptance.
- Draining in-flight requests.
- Executor and consumer shutdown.
- Resource closing.
- Telemetry flushing.
- Safety margin before `SIGKILL`.

Never set drain timeout equal to the full `terminationGracePeriodSeconds`; leave time for the remaining phases.

## 34. `SIGTERM`, `SIGINT`, and `SIGKILL`

`SIGTERM` is typically a catchable termination request. JVMs on Unix-like environments normally intercept this signal to initiate the shutdown sequence.

`SIGINT` typically corresponds to a terminal interrupt and can also initiate the shutdown sequence.

`SIGKILL` cannot be caught or handled by a process. The JVM cannot run shutdown hooks upon receiving `SIGKILL`.

Container images must run the JVM as a process receiving signals properly. If a shell wrapper or init process sits in front of the JVM, ensure signals forward correctly; exec-form container entrypoints typically allow the JVM to receive signals directly.

## 35. `systemd` and External Supervisor Timeouts

`systemd` or supervisors may send `SIGTERM` and wait `TimeoutStopSec` before force-terminating the process per policy.

Applications must set shutdown budgets smaller than supervisor timeouts and never assume hooks will be waited on forever.

When multiple supervisor layers nest, understand each layer's timeout: orchestrator, container runtime, init process, and service manager. The effective deadline is the tightest bound the process actually obeys.

## 36. Telemetry and Logs Must Flush Near the End

During shutdown, logs and telemetry record which phases succeeded or failed. However, exporters are also resources that can block.

A common order:

1. Stop new requests/tasks.
2. Drain running operations.
3. Close application resources.
4. Record cleanup outcomes and shutdown metrics.
5. Flush telemetry/log exporters with a timeout.
6. Close exporters.

Do not close telemetry exporters before other components emit their final logs. Conversely, never let exporter flushing wait indefinitely and hang the process.

## 37. Overall Deadline and Per-Phase Budgets

Establish one overall deadline when shutdown starts, then allocate budgets to each phase. Never reset a full timeout at each phase, as total duration could exceed the grace period.

Illustrative budget example for a 40-second grace period:

| Phase | Budget |
|---|---:|
| Stop accepting and readiness propagation | 5 seconds |
| Drain requests/tasks | 20 seconds |
| Cancellation and executor termination | 5 seconds |
| Close pools/clients/resources | 4 seconds |
| Flush telemetry/logs | 3 seconds |
| Safety margin | 3 seconds |

Numbers must reflect SLAs, workloads, and supervisor timeouts. Use a monotonic clock to calculate remaining time and pass what remains to the next phase.

## 38. Avoiding Shutdown Deadlocks

Deadlocks can occur if a hook holds a lock while awaiting workers that need that same lock to finish; or if the framework lifecycle awaits a callback that awaits an already-closed dependency.

Avoid:

- Waiting on another hook in an assumed order.
- Holding `synchronized` locks while calling close/network operations.
- Awaiting executors while holding locks needed by tasks.
- Closing dependencies before dependent components.
- Stop callbacks failing to invoke completion.
- Nested close calls creating circular waits.

Thread dumps during shutdown help identify where threads are waiting. Record phases and remaining deadlines to distinguish progressing shutdowns from hung ones.

## 39. Observability for Shutdown

Record these metrics/logs:

| Signal | Meaning |
|---|---|
| `shutdown_started_total` | Number of process shutdowns initiated |
| `shutdown_phase_duration_seconds` | Duration of each phase |
| `shutdown_phase_timeout_total` | Phases exceeding budget |
| `shutdown_inflight_at_start` | Requests/tasks at start |
| `shutdown_inflight_remaining` | Operations remaining after drain |
| `shutdown_cancelled_tasks_total` | Cancelled tasks |
| `shutdown_pending_tasks_total` | Unstarted tasks dropped |
| `shutdown_resource_close_failures_total` | Resource close failures |
| `shutdown_hook_duration_seconds` | JVM hook duration |
| `shutdown_telemetry_flush_seconds` | Exporter flush duration |

Metric names are suggestions. Use low-cardinality labels such as `phase`, `resource_type`, and `outcome`. Never use request IDs or tenant IDs as labels.

Structured logs should include shutdown reason, signal if identifiable, phase, remaining deadline, in-flight count, and exception category.

## 40. Testing Shutdown Ordering

Shutdown tests must verify actual ordering, not merely process exit codes.

A test can use fake components recording events:

~~~text
stop-inbound
drain-workers
close-database
close-http-client
flush-telemetry
context-closed
~~~

Scenarios to verify:

1. JVM hook invokes only one context close path.
2. Two shutdown calls do not run cleanup twice.
3. Inbound listeners stop admitting new work before draining.
4. Workers finish before `DataSource` closes.
5. Pending tasks are properly cancelled/cleaned up.
6. Async callbacks do not use clients after clients close.
7. Stop callbacks are always invoked.
8. Phase timeouts do not make shutdown wait forever.
9. Startup failures still close created resources.
10. `SIGTERM` permits graceful shutdown within the grace period.
11. `SIGKILL` is never assumed to run cleanup.
12. Telemetry flush completes or times out within budget.

Use latches, fake clocks, or test hooks to control ordering. Never rely on `Thread.sleep()` to infer that a phase completed.

## 41. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Multiple JVM hooks closing individual resources | Hooks run concurrently in undefined order | One framework lifecycle owner/coordinator |
| Assuming earlier-registered hooks run first | Dependencies close out of order | Never rely on registration order |
| Hooks waiting indefinitely | JVM shutdown hangs | Finite deadlines and timeouts |
| Calling `System.exit()` inside a hook | Unpredictable shutdown behavior | Hook only invokes close coordinator |
| Using `@PreDestroy` to drain the whole system | Lacks proper ordering/timeouts | Lifecycle stop phase and coordinator |
| Relying on `@Order` for bean destruction | Order may violate desired contract | `SmartLifecycle` phases/dependency graphs |
| Closing `DataSource` before workers | Running tasks lose connections | Drain dependents before dependencies |
| Calling `executor.shutdown()` only | Pending or long tasks remain alive | Await deadline, cancel, and clean up |
| Closing telemetry too early | Shutdown logs/metrics lost | Flush near the end |
| Spending the whole grace period on drain | No time left to close resources | Split budget and keep safety margin |
| Relying on hooks for `SIGKILL`/crashes | Cleanup does not run | Design crash-safe persistence and recovery |
| Ignoring shutdown during startup | Created resources left behind | Track partial initialization and roll back |

## 42. Shutdown Lifecycle Design Workflow

1. **Map owners/dependencies:** identify which component creates, uses, and closes each resource.
2. **Select the lifecycle owner:** framework context or a process-level coordinator.
3. **Use JVM hooks as bridges:** only when needed and without duplicating framework hooks.
4. **Set stop order:** inbound, consumers, workers/drain, then dependencies.
5. **Set destroy order:** close resources after dependent components stop.
6. **Set overall deadline:** shorter than supervisor grace period with a safety margin.
7. **Set per-phase timeouts:** never wait indefinitely on executors, networks, or telemetry.
8. **Handle cancellation:** clean up pending tasks, permits, connections, and buffers via proper owners.
9. **Ensure idempotency:** multiple shutdown signals never launch multiple sequences.
10. **Test:** verify ordering, timeouts, partial startup, and forced termination.

## 43. Review Checklist

- [ ] JVM shutdown hooks are distinguished from framework lifecycles.
- [ ] Registration order across multiple shutdown hooks is not relied upon.
- [ ] A single owner coordinates context/process shutdown.
- [ ] Framework-managed contexts are not closed via competing hooks.
- [ ] `SmartLifecycle` phases reflect actual dependencies and stop order.
- [ ] Stop phases are separated from `@PreDestroy`/destroy callbacks.
- [ ] Bean dependencies are explicitly declared rather than relying on source file order.
- [ ] `@Order` is not misused in place of lifecycle phases.
- [ ] Inbound traffic and consumers stop admitting new work before draining.
- [ ] In-flight requests, tasks, messages, and async callbacks are tracked.
- [ ] Executor shutdown has deadlines, cancellation, and pending-task cleanup.
- [ ] `DataSource`/HTTP clients close only after dependent work finishes.
- [ ] Schedulers spawn no new tasks after shutdown begins.
- [ ] Close operations have explicit ownership and idempotency.
- [ ] Startup failures and shutdown/startup races have cleanup paths.
- [ ] Total shutdown budget is smaller than the supervisor grace period.
- [ ] Kubernetes `preStop` is counted inside the termination grace period.
- [ ] `SIGKILL`/crashes are never assumed to run hooks.
- [ ] Telemetry flushing has timeouts and runs after application cleanup.
- [ ] Metrics/logs cover phase durations, timeouts, and resource close failures.
- [ ] Ordering, timeouts, duplicate signals, and forced termination are tested.

A shutdown hook is the JVM-level starting point for shutdown, whereas the framework lifecycle is the right place to coordinate components and resources according to dependencies. Stop admitting work first, drain dependent operations while connections/clients remain alive, and then close resources and flush telemetry within a single finite overall deadline. When hooks, stop phases, and destruction callbacks have clear owners, applications terminate cleanly without depending on hook execution orders that the JVM does not guarantee.
