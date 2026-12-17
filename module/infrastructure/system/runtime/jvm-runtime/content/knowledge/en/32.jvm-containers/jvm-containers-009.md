# Readiness, Warm-Up, and Shutdown Grace Period in Orchestration Platforms

A Java service in a container can start up successfully yet not be ready to serve traffic. The JVM may have created the process and opened the HTTP port while the application is still loading configuration, connecting to databases, populating caches, initializing models, or running warm-up. Conversely, when the orchestration platform requests the container to stop, the process must stop accepting new requests, finish in-flight requests, and release resources within a bounded timeframe.

Three mechanisms must work together:

- **Startup probe:** informs the platform whether the application has finished its startup phase. This probe protects the application from being declared dead by the liveness probe during legitimate startup.
- **Readiness probe:** indicates whether the instance can accept new traffic. Readiness can change throughout the lifecycle, such as while warm-up is incomplete, an essential dependency disconnects, or the application is draining.
- **Graceful shutdown:** handles termination signals, stops accepting new requests, drains active work, and exits before the termination grace period expires.

For the JVM, startup and warm-up times are also influenced by class loading, static initialization, JIT compilation, caches, connection pools, and CPU quota. Therefore, probes must reflect real serving readiness, and shutdown timing must be derived from actual drain and cleanup durations.

This lesson explains the lifecycle of a Java container in Kubernetes, how to design startup/readiness/liveness probes, safe warm-up strategies, handling `SIGTERM` and grace periods, and a testing workflow to prevent traffic from hitting unready instances or dropping requests during rollouts.

## 1. Lifecycle of a Java Container

A Java container does not jump directly from process creation to steady-state serving. There are usually multiple stages:

1. The container runtime creates the container and launches the entrypoint.
2. The JVM starts, parses flags, builds runtime structures, and loads the main class.
3. The application initializes the framework, dependency injection, configuration, and listeners.
4. The application connects to dependencies, creates pools, loads data, and runs warm-up.
5. Readiness transitions to passing; the Service can route new traffic to the instance.
6. During operation, readiness may flip to false if the instance can no longer take new work.
7. During rollout, scale-down, or pod deletion, the platform initiates termination.
8. The application drains requests, closes listeners, finishes tasks, and releases resources.
9. The JVM exits before the deadline; otherwise, the container runtime may send `SIGKILL`.

~~~mermaid
stateDiagram-v2
    [*] --> ContainerStarting
    ContainerStarting --> JVMStarting
    JVMStarting --> ApplicationInitializing
    ApplicationInitializing --> WarmingUp
    WarmingUp --> Ready: startup complete and readiness passes
    Ready --> NotReady: dependency / overload / drain
    NotReady --> Ready: condition recovered
    Ready --> Terminating: rollout or stop
    NotReady --> Terminating: rollout or stop
    Terminating --> Draining: stop accepting new requests
    Draining --> Exited: tasks finished and resources closed
    Draining --> ForceKilled: grace period expired
    Exited --> [*]
    ForceKilled --> [*]
~~~

These stages can overlap. For instance, an application may open its HTTP server early to serve health status while warm-up continues. That is helpful provided startup and readiness probes distinguish states accurately.

### 1.1. A Live Process Does Not Mean a Ready Instance

The JVM process can exist and the port can be listening while:
- The database connection pool has not been created yet.
- Required caches have not been populated.
- Models or rule sets have not finished loading.
- Migrations or initialization are incomplete.
- Warm-up is consuming CPU.
- Worker pools are not ready.
- Essential dependencies are unavailable.

If readiness succeeds too early, the Service may send traffic to the instance and cause 5xx errors or high latency during startup.

### 1.2. An Unready Instance Does Not Mean a Dead Process

An instance may need to pause accepting traffic temporarily because:
- It is overloaded and requires admission control.
- An essential dependency lost connectivity.
- It is draining prior to shutdown.
- Warm-up or configuration reload is not complete.
- A subsystem is unready while the JVM remains healthy.

Readiness is a routing/admission signal. Liveness is a signal about the process's ability to make forward progress. Using liveness to react to every dependency error can trigger restart loops and amplify an outage.

## 2. Distinguishing Startup, Readiness, and Liveness Probes

The three probes answer three different questions.

| Probe | Question | On Failure | Primary Purpose |
|---|---|---|---|
| Startup | Has the application completed its startup phase? | After `failureThreshold`, kubelet restarts the container | Allow slow startup within an expected bound |
| Readiness | Can the instance accept new requests? | Marks endpoint unready; does not restart the container | Traffic control |
| Liveness | Is the process still making progress and worth keeping alive? | After `failureThreshold`, kubelet restarts the container | Recover hung or unserviceable processes |

### 2.1. Startup Probe

A startup probe fits when startup duration varies or can be long. When `startupProbe` is configured, Kubernetes delays running liveness and readiness probes until the startup probe succeeds.

If the startup probe fails `failureThreshold` consecutive times, kubelet restarts the container. Therefore:
- The probe must allow enough time for legitimate startup.
- The startup endpoint must reflect that the application completed essential initialization.
- Do not use a startup probe to mask an indefinitely hung startup.
- Critical warm-up should be included intentionally in startup or readiness criteria.

### 2.2. Readiness Probe

The readiness probe determines whether the pod can receive traffic from a Service. When readiness fails, the endpoint is marked unready to stop receiving new traffic per platform routing rules.

Readiness failure does not automatically restart the container. This is a key distinction from liveness.

Readiness can check:
- Application initialization is complete.
- Required warm-up has finished.
- The HTTP server can process requests.
- Essential dependencies respond according to service policy.
- The application has not entered draining state.

Do not include every optional dependency in readiness. If a non-essential auxiliary system fails and all instances flip `NotReady` together, the service can lose all capacity even though it could still serve partial functionality.

### 2.3. Liveness Probe

The liveness probe should answer whether the process is still running in a recoverable state. Examples:
- Event loop or primary worker is hung.
- Internal progress monitor has stopped updating for a long time.
- Server cannot process health requests due to an internal deadlock.
- Process entered an unrecoverable state.

Do not make liveness depend directly on databases, remote APIs, or message brokers. When an external dependency fails, restarting all application instances usually does not fix the dependency; it adds connection storms, retries, and recovery load.

### 2.4. Health Endpoints Should Be Lightweight and Time-Bounded

Health endpoints are polled periodically by kubelet. Endpoints should:
- Return fast and consistent responses.
- Avoid heavy queries.
- Avoid opening new connections to every dependency on every probe.
- Avoid locking critical business resources.
- Have short, predictable timeouts.
- Avoid returning sensitive data.

You can use dependency statuses updated asynchronously rather than calling every dependency synchronously per probe. Prevent health checks from generating load that overwhelms the system.

## 3. Designing Health Endpoints in a Java Application

Separate startup state, traffic-accepting ability, and continued liveness.

A simple model:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

public final class ServiceLifecycle {
    private final AtomicBoolean startupComplete = new AtomicBoolean();
    private final AtomicBoolean ready = new AtomicBoolean();
    private final AtomicBoolean draining = new AtomicBoolean();

    public boolean isStartupComplete() {
        return startupComplete.get();
    }

    public boolean isReady() {
        return ready.get() && !draining.get();
    }

    public boolean isDraining() {
        return draining.get();
    }

    public void markStartupComplete() {
        startupComplete.set(true);
    }

    public void markReady() {
        if (!draining.get()) {
            ready.set(true);
        }
    }

    public void beginDrain() {
        draining.set(true);
        ready.set(false);
    }
}
~~~

HTTP handlers can map:
- `GET /health/startup`: succeeds when `startupComplete` is true.
- `GET /health/ready`: succeeds when `isReady` is true.
- `GET /health/live`: succeeds when the process can still make progress.

This is a minimal state example. A production application should update state via a lifecycle coordinator, startup failures, dependency policy, and shutdown path. Never let readiness flip true before essential serving conditions are confirmed.

### 3.1. State Should Be Updated by Events

Example sequence:
1. JVM starts.
2. HTTP health listener starts.
3. `startupComplete` remains false.
4. Framework loads configuration and creates beans.
5. Connects to database and message broker per policy.
6. Loads required caches/models.
7. Warm-up completes.
8. `markStartupComplete` and `markReady`.
9. When draining starts, `beginDrain` flips readiness to false.

If startup fails, do not mark ready. Log the specific cause and allow the startup probe to fail per policy or exit the process with a clear error status.

### 3.2. Do Not Use One Boolean for Every Meaning

With only a single `healthy` variable, it is easy to conflate:
- App has started up.
- App can receive traffic.
- App is still alive.
- App is draining.
- A dependency is temporarily unavailable.

These states carry different orchestration behaviors. A clear model keeps endpoints from returning success at the wrong time.

## 4. Configuring Probes in Kubernetes

The Deployment example below uses HTTP probes on port 8080:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jvm-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jvm-service
  template:
    metadata:
      labels:
        app: jvm-service
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: registry.example.com/jvm-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

These parameters are illustrative only, not optimal values for every service. Choose them based on startup distribution, request latency, and recovery goals.

### 4.1. Calculating the Startup Budget

In the example above, the startup probe runs every 5 seconds and allows 36 consecutive failures. This yields roughly a three-minute window, plus probe timeout and scheduling overhead per how kubelet executes probes.

Do not treat `periodSeconds * failureThreshold` as a millisecond-accurate deadline. Use it as a design budget, then verify against actual startup times and event timelines.

### 4.2. initialDelaySeconds Does Not Replace a Startup Probe

`initialDelaySeconds` only delays the first probe. If startup duration varies widely, a startup probe usually expresses intent more clearly because it has its own failure threshold and protects liveness/readiness during startup.

Do not set a massive `initialDelaySeconds` merely to avoid restarts without a startup endpoint confirming the application is making progress.

### 4.3. successThreshold and failureThreshold

- `failureThreshold`: consecutive failed probes before the corresponding action is taken.
- `successThreshold`: consecutive successes needed to transition back to passing; for liveness/startup, Kubernetes requires `successThreshold` to be 1.
- `periodSeconds`: interval between probes.
- `timeoutSeconds`: maximum time allowed for a single probe.
- `terminationGracePeriodSeconds`: time budget allowed for container termination, not a probe timeout.

Readiness can use a `successThreshold` greater than 1 to avoid flapping when a service recovers unsteadily. However, a higher threshold slows returning the instance to service.

## 5. JVM and Application Warm-Up

The JVM can enter `main` very quickly, yet first-request performance remains lower than after the system stabilizes.

Warm-up can include:
- Class loading and linking.
- Static initialization.
- Dependency injection and framework metadata creation.
- JIT profiling and compilation.
- Creating connection pools.
- Loading caches, dictionaries, models, or templates.
- Initializing TLS/session state.
- Building serializers, regex patterns, or query plans.
- Initializing native libraries or accelerators.

### 5.1. Class Loading and Initialization

First use of a class can trigger loading, linking, or class initialization. Static initializers can read files, allocate objects, or register resources. If static initialization is heavy, the first request traversing that class can be slow.

Do not move all work into static initializers if it involves slow I/O or hard-to-manage side effects. Use lifecycle components with explicit states, timeouts, and clear logging to control startup.

### 5.2. JIT Warm-Up

HotSpot generally begins executing bytecode via the interpreter while gathering profiles. Hot enough methods can be compiled into native code by the JIT compiler.

Early on:
- Some methods are not yet compiled.
- Profiles have little data.
- Compilation can compete with requests for CPU.
- Code may be progressively optimized based on observed behavior.
- Deoptimization can occur when optimization assumptions no longer hold.

No fixed invocation count fits every method. Warm-up should use a representative workload and measure p50/p95/p99, throughput, CPU, and compilation activity. Do not run artificial loops solely to bump invocation counts if they do not represent production code paths.

### 5.3. Warm-Up Does Not Mean Waiting to JIT-Compile the Entire Application

Applications contain many rare code paths. Waiting for every method to be JIT-compiled can stretch startup without practical benefit.

Identify critical paths:
- Frequently called APIs.
- Common serializers/deserializers.
- Core queries and mappings.
- Compute-critical code paths.
- Native libraries needing initialization.

Readiness should reflect the ability to meet SLOs for expected traffic, without necessarily waiting for every piece of code in the process to warm up.

## 6. Designing Safe Warm-Up

Warm-up should have clear goals, time bounds, and cancellation support.

### 6.1. Warm-Up with a Representative Workload

Examples:
- Execute an internal request with a payload that causes no side effects.
- Compile templates or build serializers for common schemas.
- Preload essential cache entries.
- Open minimum connection pools.
- Run a representative computation on safe data.
- Verify a native library can execute a basic operation.

Do not use production customer requests as warm-up if they could write data, send emails, charge payments, or emit business messages.

### 6.2. Warm-Up Must Have a Timeout

Each step should have:
- Its own deadline.
- Start/end logs and duration.
- Bounded retry policy.
- Error classification.
- Cancellation when shutdown begins.
- Clear optional vs. required policy.

If warm-up fails to finish, the instance should stay `NotReady` or fail startup depending on criticality. Do not leave warm-up running indefinitely in the background while reporting readiness true.

### 6.3. Avoid Creating Load Spikes During Rollouts

If many new pods warm up simultaneously:
- All of them may open connection pools at once.
- Caches may all query the same backend together.
- JIT warm-up may spike node CPU.
- Model downloads or decompression may create I/O bursts.

Use rollout strategies, `maxSurge`, startup pacing, concurrency limits, or warm-up queues to spread load. Warm-up must also respect dependency capacity.

### 6.4. Do Not Use Readiness to Create an Infinite Warm-Up Loop

A failing readiness probe only prevents the instance from receiving traffic via orchestrated endpoints. It does not advance warm-up on its own. If warm-up waits for a request that can only arrive via the Service, a logical deadlock can occur.

Use an internal task or a controlled dedicated endpoint for warm-up; readiness simply reflects the outcome.

## 7. Optimizing Startup and Warm-Up

### 7.1. Measure Startup Phases

Log timestamps for milestones:
- Process start.
- JVM `main` entered.
- HTTP listener ready.
- Framework context initialized.
- Dependency connections established.
- Cache/model loaded.
- Warm-up complete.
- Readiness true.
- First production request.
- Stable latency reached.

From there, distinguish startup duration from warm-up duration and time to first useful response.

### 7.2. Use JFR When Needed

JFR can aid analysis of:
- Class loading.
- Compilation.
- CPU samples.
- Allocation.
- Thread activity.
- GC pauses.
- File/network I/O if events are enabled.
- Custom application events for each warm-up phase.

Capture recordings during the startup window to see which steps spike CPU and allocation. Verify event metadata and recording settings on the actual JDK; do not assume every event is enabled in the default profile.

### 7.3. Class Data Sharing

Class Data Sharing (CDS) and AppCDS can lower class loading and startup cost for some workloads by sharing properly archived class metadata.

CDS does not eliminate:
- Application static initialization.
- Connecting to dependencies.
- Loading caches/models.
- JIT warm-up.
- Native library initialization.

Measure startup before and after enabling CDS on the exact JDK/build. The archive must match the runtime and classpath/module path it was generated for.

### 7.4. JDK and Framework Startup Modes

Frameworks may support lazy initialization, ahead-of-time processing, generated metadata, or native image. Each strategy carries trade-offs:
- Lazy initialization speeds startup but shifts cost onto the first request.
- Eager initialization lengthens startup but makes readiness more predictable.
- Native image can reduce startup yet changes runtime behavior, footprint, and build pipelines.
- CDS trims part of class metadata cost without solving dependency warm-up.

Choose based on latency objectives and deployment frequency rather than an isolated startup benchmark.

## 8. Readiness When a Dependency Fails

Readiness should express serving capability under the service's contract.

### 8.1. Essential vs. Optional Dependencies

Examples:
- If the service cannot process any request when the primary database is down, readiness can flip false.
- If a cache is purely an optimization and the application has a fallback, a cache outage need not mark the instance `NotReady`.
- If an auxiliary API is down and only one route is affected, per-route degradation can be used instead of marking the entire pod `NotReady`.

Pod-wide readiness is a coarse signal. Do not turn it into a status dashboard for every dependency.

### 8.2. Avoiding Readiness Flapping

If readiness toggles true/false rapidly due to a flaky dependency:
- Service endpoints churn constantly.
- Connection distribution and load balancing oscillate.
- Pods may not receive steady enough traffic to recover.
- Observability becomes hard to read.

Use hysteresis, failure/success thresholds, timeouts, and appropriate circuit breakers. Do not stay `Ready` when the service truly cannot handle new requests, yet do not overreact to a single transient failure.

### 8.3. Readiness and Circuit Breakers Are Different

A circuit breaker governs calls to a specific dependency or operation. Readiness controls whether the whole instance receives new traffic.

An open dependency breaker does not automatically require the whole pod to go `NotReady`. It can return fallbacks or degraded responses for one feature set. Mark `NotReady` only when the instance cannot serve the traffic it is expected to handle.

## 9. Graceful Shutdown in Kubernetes

When a pod is deleted or a Deployment replaces old pods, Kubernetes executes termination. The application must prepare for a bounded window.

A common sequence:
1. The pod is marked terminating and the deletion grace period starts.
2. EndpointSlice/controllers update endpoint status; terminating endpoints are typically no longer marked ready for new traffic.
3. If a `preStop` hook is defined, kubelet runs it within the grace period.
4. After the hook, the container runtime sends the stop signal, usually `SIGTERM`.
5. The JVM receives `SIGTERM` and initiates its shutdown sequence.
6. The application drains requests and closes resources.
7. If the grace period expires before the process exits, the runtime may send `SIGKILL`.

Endpoint updates and container stopping proceed asynchronously across multiple components. Do not assume all load balancers have stopped sending traffic before `SIGTERM` reaches the application. Design the application to tolerate a traffic propagation overlap window.

### 9.1. Endpoint Removal Is Not a Synchronous Barrier

When a pod begins terminating, EndpointSlice can mark the endpoint terminating and `ready=false`. However, controllers, `kube-proxy`, ingress, service mesh, and external load balancers each have their own update lag.

Therefore:
- The application should flip readiness false when draining starts.
- The server should reject or close new connections per policy.
- Requests arriving during the propagation window must be handled safely.
- Clients need backoff retries and idempotency where appropriate.

### 9.2. preStop Hook

A `preStop` hook runs before the container receives the stop signal from kubelet/runtime during termination. Hook execution time consumes part of the termination grace period.

The hook can:
- Call an internal endpoint to signal draining.
- Instruct the server to stop accepting new requests.
- Wait a short propagation window if justified by measurements.

Do not use `preStop` to execute the entire long shutdown if a JVM shutdown hook will also do that work. Divide cleanly:
- `preStop`: tell the application to start draining.
- `SIGTERM` handler/shutdown coordinator: complete draining and cleanup.

If `preStop` runs too long, remaining time for the JVM shrinks. Avoid long fixed sleeps without measured necessity.

### 9.3. terminationGracePeriodSeconds

This value is the time budget for the container to exit. A common default pod value is 30 seconds if not overridden, though actual manifests must be checked.

Choose the grace period based on:
- p99 drain duration for in-flight requests.
- Time to close servers/listeners.
- Time to shut down executors.
- Time to commit/roll back transactions.
- Time to flush logs/telemetry.
- Time to close client pools and native resources.
- `preStop` hook duration.
- Safety margin.

If required time exceeds the grace period, the process can be force-killed and lose unfinished work.

## 10. SIGTERM and JVM Shutdown Hooks

On Linux, `SIGTERM` is typically the signal requesting process termination. The JVM handles it with a shutdown sequence and runs registered shutdown hooks, unless killed with `SIGKILL` or encountering a fatal termination that precludes cleanup.

### 10.1. Registering a Shutdown Hook

Simple example:

~~~java
public final class Main {
    public static void main(String[] args) {
        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                System.out.println("Shutdown requested");
                // Call lifecycle coordinator to drain and close resources.
            }, "application-shutdown")
        );

        startApplication();
    }
}
~~~

This is illustrative only. Production applications should have a clear single shutdown coordinator, avoiding multiple independent hooks closing interdependent resources concurrently.

### 10.2. Shutdown Hooks Are Not Unbounded Execution Windows

A shutdown hook must:
- Enforce deadlines.
- Log step start/end and duration.
- Avoid waiting indefinitely on a failed dependency.
- Avoid spawning uncontrolled threads.
- Avoid depending on services already closed earlier.
- Handle interruption and exceptions.
- Finish before the grace period expires.

If a hook hangs, the JVM does not automatically abort the hook when the application's desired deadline passes. The platform may ultimately send `SIGKILL` when the grace period expires.

### 10.3. SIGKILL Does Not Run Hooks

`SIGKILL` cannot be caught or ignored. When the runtime sends `SIGKILL`:
- The JVM stops immediately.
- Shutdown hooks do not run.
- Buffered logs may remain unflushed.
- JFR recordings may not dump cleanly.
- Uncommitted transactions may require recovery.
- Temporary files may remain behind.

Therefore, shutdown must tolerate abrupt interruption, and the system needs recovery/idempotency.

### 10.4. Entrypoint Must Forward Signals to the JVM

In a container, Java should be the process receiving stop signals. A shell wrapper can prevent proper signal forwarding if it launches Java as a child process without `exec` or explicit signal forwarding.

Example shell entrypoint:

~~~sh
#!/bin/sh
exec java $JAVA_OPTS -jar /app/service.jar
~~~

Use `exec` to replace the shell process with the JVM. If a wrapper is needed to prepare configuration, the wrapper must forward signals properly and wait on the child process. For containers with multiple processes, consider an appropriate init process to reap children.

Avoid unsafe shell variable concatenation when `JAVA_OPTS` involves complex quoting; production launchers should handle arguments cleanly.

## 11. Workflow for Draining In-Flight Requests

Graceful shutdown is more than exiting the process. It requires stopping new work and giving existing work a chance to complete.

### 11.1. Drain Steps

1. Mark the instance draining and readiness false.
2. Stop accepting new requests at the server or internal ingress.
3. Keep processing already-started requests within the allowed deadline.
4. Stop accepting new tasks into executors/queues.
5. Wait for in-flight requests and background tasks to complete.
6. Cancel tasks exceeding the deadline per policy.
7. Commit or roll back transactions according to semantics.
8. Flush telemetry/logging within a bounded window.
9. Close database/HTTP/message clients and native resources.
10. Exit the JVM.

### 11.2. HTTP Keep-Alive and HTTP/2

Stopping new connections does not automatically block new requests on already-open connections:
- HTTP/1.1 keep-alive can reuse open connections.
- HTTP/2 can multiplex multiple concurrent streams.
- WebSockets and gRPC streams can be long-lived.
- Clients may retry while the endpoint is being removed from the Service.

The server needs a policy to:
- Stop accepting new connections.
- Close idle keep-alive connections.
- Use `GOAWAY` or graceful shutdown semantics for HTTP/2/gRPC when supported by the framework.
- Enforce deadlines on long-lived streams.
- Return appropriate responses if new requests arrive during the drain window.

Do not sever all connections immediately if the goal is to finish in-flight requests. Nor should connections remain alive indefinitely past the grace period.

### 11.3. Background Tasks and Message Consumers

For message consumers:
- Pause polling or fetching new messages.
- Finish in-progress messages within the deadline.
- Commit offsets/acks only after successful processing per semantics.
- Nack/requeue or allow the broker to redeliver when tasks are canceled.
- Ensure handlers are idempotent for safe reprocessing.

For scheduled jobs:
- Do not start new jobs after draining begins.
- Let running jobs finish or checkpoint.
- Persist progress durably for long-running jobs.
- Prevent two instances from running the same job due to rollout overlap without coordination.

### 11.4. ExecutorService Shutdown

A basic Java pattern:

~~~java
executor.shutdown();
if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
    executor.shutdownNow();
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        log.warn("Executor did not terminate before deadline");
    }
}
~~~

Example timeouts must fit inside the overall shutdown budget. `shutdown()` rejects new tasks while waiting for submitted tasks; `shutdownNow()` merely requests interruption of running tasks and returns unstarted tasks. It does not guarantee every task stops immediately.

Tasks must support interruption or cancellation. Do not swallow `InterruptedException`; restore interrupt status or propagate according to contract.

## 12. Virtual Threads During Shutdown

Virtual threads simplify managing many blocking tasks, yet they do not eliminate lifecycle responsibility.

During shutdown:
- Stop submitting new virtual threads.
- Track running and queued tasks.
- Cancel tasks exceeding the deadline.
- Close resources used by tasks in a safe order.
- Ensure interruption is handled properly.
- Avoid keeping the application alive indefinitely via non-terminating tasks or threads.

Daemon/non-daemon semantics of virtual threads and executor ownership must be understood for the API in use. Do not rely on virtual threads being cheap to spawn unbounded tasks or skip cancellation.

If using `Executors.newVirtualThreadPerTaskExecutor()`, close the executor or call `shutdown` per lifecycle. For still-running tasks, use appropriate `awaitTermination`/deadlines and ensure tasks can terminate when dependencies are slow.

## 13. Calculating the Shutdown Budget

Suppose `terminationGracePeriodSeconds` is 60 seconds. An example budget:

| Phase | Illustrative Budget |
|---|---:|
| `preStop` marks drain and propagation | 5 seconds |
| Stop accepting new requests | 2 seconds |
| Drain in-flight requests | 35 seconds |
| Stop consumers/executors | 8 seconds |
| Close clients, telemetry, and resources | 5 seconds |
| Safety margin | 5 seconds |
| Total | 60 seconds |

This is an illustrative breakdown. Phases can overlap in parallel, though you must not add hypothetical times while overlooking the actual critical path.

### 13.1. Deadlines Must Flow Down to Every Step

If total shutdown has deadline $T$:
- Each step needs to know remaining time.
- Do not grant 30-second timeouts to three sequential steps inside a 60-second grace period.
- Do not retry infinitely when a dependency is unresponsive.
- Stop waiting before the platform sends `SIGKILL`.
- Keep a safety margin for the JVM and container runtime.

Use a monotonic deadline (e.g., based on `System.nanoTime`) to compute remaining time, avoiding skew from wall-clock jumps.

### 13.2. Shutdown Must Tolerate Abrupt Restarts

Not every process is guaranteed a graceful shutdown window. Nodes can lose power, the kernel can kill processes, hosts can crash, or runtimes can force-kill.

Resilient design requires:
- Clear transaction boundaries.
- Idempotent message processing.
- Durable checkpoints.
- Leases/locks with expiration.
- Recovery when a process dies mid-flight.
- Never relying solely on shutdown hooks to protect data integrity.

## 14. Rolling Updates and Disruption in Kubernetes

Deployment rollouts can create new pods before old pods stop, or vice versa, depending on strategy.

Common settings:
- `maxSurge`: extra pods allowed during rollout.
- `maxUnavailable`: pods permitted to be unavailable during rollout.
- `minReadySeconds`: duration a pod must stay continuously `Ready` before being considered available.
- `progressDeadlineSeconds`: deadline for tracking rollout progress.
- `PodDisruptionBudget`: limits voluntary disruptions in certain situations.

These values must align with readiness and warm-up behavior. If readiness flips true too early, rollouts can push traffic onto unwarmed pods. If readiness is too slow, rollouts may lack capacity or exceed the progress deadline.

### 14.1. minReadySeconds

`minReadySeconds` requires a pod to remain continuously `Ready` for a set period before the Deployment marks it available. It does not replace a readiness probe and does not warm up the application.

Use it to confirm an instance stays stable after readiness turns true. Pick its value from observed startup error windows or warm-up regressions.

### 14.2. PodDisruptionBudget

PDB protects availability during certain voluntary disruptions, such as node drains or voluntary evictions. It is not protection against node failures, OOM kills, or every kind of rollout.

PDB does not replace:
- Sufficient replica counts.
- Accurate readiness.
- Graceful shutdown.
- Capacity planning.
- Retries and idempotency.

### 14.3. PreStop and Rollout Capacity

If `preStop` waits a long time, old pods still consume resources while new pods have already been created. With high `maxSurge`, rollouts can raise peak memory/CPU usage.

Measure actual warm-up and drain durations, then choose `maxSurge`, `maxUnavailable`, grace period, and resource requests/limits so nodes have capacity for overlap.

## 15. Observing Startup, Readiness, and Shutdown

Do not log only "Application started" or "Shutdown initiated." Measure each stage.

### 15.1. Startup Metrics

- Process start to JVM `main`.
- JVM `main` to HTTP listener.
- Framework initialization duration.
- Dependency initialization duration.
- Cache/model load duration.
- Warm-up duration.
- Time to startup probe success.
- Time to readiness true.
- First request latency and stabilized latency.

### 15.2. Shutdown Metrics

- Termination signal received timestamp.
- Readiness false timestamp.
- Drain started/completed.
- In-flight request count.
- Longest remaining request.
- Executor active/pending tasks.
- Consumer pause and completion.
- Client pool close duration.
- Shutdown hook duration.
- Process exit timestamp.
- Remaining grace period at exit.

### 15.3. JFR and Application Events

JFR can help analyze CPU, allocation, GC, threads, and I/O during startup/warm-up. You can add custom events:
- `StartupPhase`.
- `WarmupTask`.
- `DependencyConnect`.
- `ReadinessTransition`.
- `DrainStarted`.
- `DrainCompleted`.
- `ShutdownResourceClose`.

Events should record bounded duration, phase name, and outcome. Do not log tokens, request bodies, or sensitive data. Check overhead and recording settings on the actual JDK.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Readiness returns success as soon as port listens | Traffic hits unwarmed instances | Mark ready only after critical initialization |
| Liveness checks the database | Restart loop during DB outage | Separate dependency readiness from process liveness |
| No startup probe for slow startup | Liveness restarts app during valid startup | Use startup probe with a measured budget |
| Warm-up lacks a timeout | Pod stays `NotReady` indefinitely | Deadlines, cancellation, and failure policy |
| Simultaneous warm-up across all replicas | Backend/CPU surge | Pacing, rollout limits, and concurrency control |
| `preStop` sleeps too long | Reduces remaining drain time | Short hook, measure propagation, calculate grace budget |
| Relying solely on endpoint removal | Traffic can still reach pod in propagation window | App-level draining and server shutdown |
| Shutdown hook waits indefinitely | Container gets `SIGKILL` | Per-resource deadlines |
| Shell wrapper does not forward signals | JVM does not receive `SIGTERM` cleanly | `exec` JVM or use an appropriate init/forwarder |
| Executor keeps accepting tasks during shutdown | New work prolongs termination | Stop admission before draining |
| Closing DB pool before requests finish | In-flight requests fail | Drain requests first, close clients after |
| Ignoring HTTP/2/gRPC streams | Streams reset or shutdown stalls | `GOAWAY`/graceful shutdown and deadlines |
| Assuming `SIGTERM` always arrives | `SIGKILL`/host failures still happen | Idempotency and durable recovery |

## 17. Example Deployment Sequence

A Java service handling HTTP and message events can use the sequence:

**Startup**
1. Container launches JVM via an `exec` entrypoint.
2. JVM initializes framework and HTTP health listener.
3. Startup probe polls startup endpoint.
4. Application connects to database and broker.
5. Required caches load; warm-up runs with timeout.
6. Readiness flips true.
7. Service begins sending new traffic.

**Operation**
1. Readiness reflects traffic-accepting ability.
2. Liveness tracks internal progress only.
3. Metrics record warm-up, queue wait, dependency health, and latency.
4. If an essential dependency fails, readiness flips false per policy.

**Termination**
1. Pod is marked terminating; endpoint routing starts updating.
2. `preStop` calls internal endpoint to initiate drain.
3. Application flips readiness false and stops accepting new work.
4. Kubelet/runtime sends `SIGTERM`.
5. Shutdown coordinator waits for in-flight requests and messages.
6. Executors and clients close in order.
7. JVM exits before the grace deadline.
8. If process fails to exit on time, runtime may force-kill; recovery handles incomplete work.

## 18. Lifecycle Testing Workflow

1. **Measure startup baseline:** cold start, warm start, time to listener, time to ready, and first-request latency.
2. **Test startup probe:** simulate slow yet valid startup; confirm liveness does not restart prematurely.
3. **Test readiness:** hold warm-up incomplete; confirm pod receives no traffic.
4. **Test dependency outage:** confirm readiness/liveness follow policy with no restart loop.
5. **Test warm-up overload:** roll out multiple replicas; monitor backend connections, CPU, and cache load.
6. **Test drain:** send long requests, start pod deletion, and confirm requests complete within grace period.
7. **Test connection reuse:** verify HTTP keep-alive, HTTP/2, gRPC, or WebSockets if used.
8. **Test background tasks:** confirm consumers stop accepting new work and finish active tasks per policy.
9. **Test SIGTERM:** verify JVM receives signal and shutdown hook/coordinator executes.
10. **Test force kill:** expire deadline in a test environment; verify recovery/idempotency.
11. **Test rollout:** measure available replicas, `maxSurge`, `maxUnavailable`, and peak resources.
12. **Test node drain:** confirm PDB, grace period, and application drain coordinate properly.
13. **Record timeline:** startup, readiness, termination, drain, exit, probes, and events with timestamps.

Do not check only whether the pod enters `Ready` or `Terminated`. Prove that new traffic reaches only ready instances and active requests have a chance to finish within configured bounds.

## 19. Key Takeaways

- Startup probe confirms startup completed; readiness controls traffic; liveness detects a process no longer making progress.
- Readiness failure does not restart a container; sufficient liveness/startup failures can make kubelet restart it.
- Startup probe delays liveness and readiness until the startup probe passes.
- Listening on a port or entering JVM `main` does not mean the application is warmed up and ready.
- Warm-up can involve class loading, static initialization, JIT, connection pools, caches, models, and native libraries.
- JIT warm-up needs representative workloads; there is no need to wait for every method to compile.
- Warm-up must have deadlines, cancellation, and failure policies; avoid overwhelming dependencies simultaneously.
- Readiness checks only essential dependencies per service contract; liveness should not depend on remote services.
- When termination begins, endpoint removal has propagation lag; applications need app-level draining and tolerance for traffic propagation overlap.
- `preStop` executes inside the termination grace period and reduces remaining time for the JVM.
- `SIGTERM` typically triggers JVM shutdown hooks; `SIGKILL` cannot be caught and skips cleanup.
- Container entrypoints should forward signals to the JVM, usually via `exec`.
- Draining must stop admission, finish in-flight requests/tasks, and only then close clients and native resources.
- HTTP keep-alive, HTTP/2, gRPC, WebSockets, and message consumers need protocol-appropriate shutdown semantics.
- Compute `terminationGracePeriodSeconds` from the actual critical path plus a safety margin.
- Rolling updates, `maxSurge`, `maxUnavailable`, `minReadySeconds`, and PDBs must align with warm-up/drain.
- Design idempotency and recovery because graceful shutdown is not guaranteed during host crashes or `SIGKILL`.
- Measure startup, readiness, warm-up, drain, and process exit via metrics/logs/JFR; test with representative workloads.

When deploying Java on an orchestration platform, readiness must accurately reflect traffic readiness, warm-up must finish within a controlled budget, and shutdown must complete within the grace period. Separating these three goals keeps rollouts provisioned with capacity, reduces startup errors, and prevents lost work when containers are replaced or stopped.

## References

- Kubernetes Liveness, Readiness and Startup Probes: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- Kubernetes Pod Lifecycle and termination: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes Container Lifecycle Hooks: https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/
- Kubernetes Deployments and rolling updates: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Kubernetes PodDisruptionBudget: https://kubernetes.io/docs/concepts/workloads/pods/disruptions/
- Java Runtime shutdown hooks: https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Runtime.html
- Java ExecutorService: https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/ExecutorService.html
- Java Flight Recorder: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- JEP 158 — Unified JVM Logging: https://openjdk.org/jeps/158
