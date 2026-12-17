# Resource Initialization in Dependency Order

When an application starts up, many runtime resources must be created and activated: configuration, credentials, connection pools, HTTP clients, repositories, caches, schedulers, message consumers, and request listeners. These resources have dependency relationships. A repository needs an active database pool; a service needs repositories; a consumer needs services and a connection to the broker; an HTTP listener should only accept traffic once required components are ready.

Dependency-ordered initialization helps an application avoid half-ready states, hard-to-trace startup errors, and resource leaks when a step fails. This is part of runtime resource management: every resource must have a clear start time, readiness condition, lifecycle owner, and reclamation mechanism.

After this lesson, learners can:

- Identify dependency relationships between resources in an application.
- Order initialization steps validly and detect missing or cyclic dependencies.
- Separate object creation from resource allocation and activation.
- Reclaim already-initialized resources when startup fails.
- Open traffic once the system is ready and coordinate that order with graceful shutdown.

## 1. Why Does Initialization Order Matter?

A resource often requires one or more other resources before it can operate. For example:

| Resource | Common dependencies | Condition before transitioning to ready state |
|---|---|---|
| Secret provider | Platform configuration, workload identity | Required secrets are read and the provider source is authenticated |
| Database connection pool | Database configuration, secret containing credentials, network | Test connection succeeds and pool size is bounded |
| Repository | Database pool | Minimal data access operations can be executed |
| Data-seeded cache | Repository | Required data is read and loaded, or a valid empty-cache mode is established |
| Business service | Repositories and other required dependencies | Dependencies are verified and service initialization is complete |
| Message consumer | Broker client, handler/service, subscription configuration | Can connect and only starts receiving messages when the handler is ready |
| HTTP listener | Business services, routing, middleware | Can accept requests without calling unready dependencies |

If a repository is initialized before the database pool, the application may fail immediately upon repository creation or hold an unusable object. If the HTTP listener is opened too early, a load balancer may send requests to the application while caches or services are still initializing. If a consumer receives messages before its handler is ready, messages may fail, trigger unnecessary retries, or be processed incorrectly.

Not every component needs to wait on every other. Minimal logging and metric collectors can be set up early to observe the startup process itself. Two independent HTTP clients can initialize in parallel if they do not share an unready resource. Therefore, the goal is to follow actual dependencies rather than imposing a rigid sequential chain on all components.

## 2. Modeling Dependencies as a Graph

Represent each resource or initialization step as a node. An edge `A → B` means `B` requires `A` to complete before starting. From this graph, the system can determine a valid order using topological sort.

For example, an application with a database, cache, message consumer, and HTTP API:

```mermaid
flowchart TD
    C[Validated configuration] --> S[Secret provider]
    C --> M[Metrics and tracing]
    S --> D[Database connection pool]
    D --> R[Repositories]
    R --> W[Required cache warm-up]
    R --> B[Business services]
    W --> B
    B --> Q[Message consumers]
    B --> H[HTTP listener]
```

In this graph, configuration is validated before creating the secret provider and metrics. The database pool needs credentials; repositories need the pool; business services need repositories and required cache data. Consumers and the HTTP listener are only activated after business services are ready.

When declaring dependencies, distinguish between two types:

- **Required dependency:** if missing or unready, the dependent resource cannot function properly. For example, a repository depends on the database pool.
- **Optional dependency:** the application can operate with degraded functionality or controlled defaults. For example, an acceleration cache can be warmed up after the HTTP API is ready if the service supports reading directly from the database in the meantime.

Do not mark a dependency as optional merely to make startup faster. Clearly define behavior when the dependency is absent, wait time limits, and how to recover when the dependency becomes available again. Degraded state must also be exposed through health checks and metrics.

A valid dependency graph must satisfy three conditions:

1. Every referenced dependency must have a node in the graph. For external dependencies, add an adapter/health check step to the graph to verify it before dependent resources start.
2. The graph has no cycles. If `A` needs `B`, `B` needs `C`, and `C` needs `A`, no valid sequential initialization order exists.
3. Dependencies are declared explicitly enough. If a service needs a database and a broker, both dependencies must appear in the lifecycle configuration rather than being implicitly created inside `start()`.

## 3. Startup Phases

An easily operable startup process is typically divided into phases. Names and number of phases may vary by architecture, but each phase needs inputs, completion criteria, and a time limit.

### 3.1. Establishing Minimal Observability

Initialize basic logging, record version identifiers, instance ID, and a startup timer. These components must work early enough to record errors from subsequent steps. If full logging configuration cannot be loaded yet, a fallback output such as standard error should still be available.

Do not log secrets, tokens, passwords, or connection strings containing sensitive information. When reporting connection errors, log the dependency type, a redacted endpoint, and an appropriate error code.

### 3.2. Reading and Validating Configuration

Load configuration from designated sources, merge default values, and validate correctness before allocating heavy resources. Check fields such as hostname, port, timeouts, pool sizes, thread limits, certificate paths, and queue/topic names.

Fail early with messages clearly identifying the invalid configuration field. For example, `maxPoolSize` smaller than `minPoolSize` is a configuration error; do not wait until database pool initialization to detect it.

### 3.3. Creating Foundational Dependencies

Initialize the secret provider, credential provider, metrics/tracing, shared executors, or other foundational components according to the dependency graph. Set bounds for each resource type at creation time: maximum threads, maximum connections, queue sizes, timeouts, and allocation wait times.

Do not create unbounded thread pools or connection pools. A valid startup configuration must fit within the CPU, memory, file descriptor, and connection budgets of the process or container.

### 3.4. Initializing and Verifying I/O Resources

Create the database pool, HTTP clients, broker clients, object storage clients, or required sockets. Distinguish client object creation from live connection verification: a constructor may merely store configuration, whereas `start()` or a health probe performs DNS lookup, TLS handshake, or opens connections.

Every I/O operation during startup needs a finite timeout. Retries should only apply to transient errors and must have backoff, jitter, and a maximum total wait time. Authentication errors, misconfigurations, or missing permissions are generally not resolved by continuous retrying.

### 3.5. Verifying Data and Building the Application Layer

Once foundational resources are ready, verify the schema or data version required by the application, create repositories and services, and load required cache data. If a cache is solely an acceleration layer, you may choose to start in cold-cache mode and warm up in the background; this choice must be explicitly supported in the service design.

Schema changes should have a dedicated coordination mechanism, such as a migration job with appropriate permissions and coordination locks. Do not let every instance simultaneously run migrations just because they start together. If the application requires migrations to finish before serving traffic, startup must wait for the migration check result or a compatible schema state.

### 3.6. Activating Background Work and Opening Traffic

Create schedulers, register subscriptions, and prepare consumers in a paused state if supported by the library. Only begin receiving messages once handlers, repositories, and required dependencies are ready. Similarly, only allow the HTTP listener to accept traffic once routing, middleware, and business services are complete.

Finally, transition readiness to ready. Liveness and readiness serve different purposes: liveness indicates the process is still running; readiness indicates the instance can accept new work. An application undergoing startup may be alive but not yet ready.

## 4. Coordinating Order with a Startup Coordinator

In systems with many resources, do not let each component guess when to initialize its dependencies. A startup coordinator can accept a list of resources, validate the graph, compute a topological order, call `start()`, and reclaim resources whose initialization was attempted if a step fails.

The example below illustrates how to organize this in Java. Each resource publishes its name and set of direct dependencies. `stop()` is designed to be safe when called after a partial `start()` failure; this allows the coordinator to clean up even the resource that just raised an error.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.Deque;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class StartupCoordinator {
    public interface ManagedResource {
        String name();
        Set<String> dependencies();
        void start() throws Exception;
        // Must be idempotent and safe after partial initialization.
        void stop() throws Exception;
    }

    public List<ManagedResource> startAll(
            Collection<? extends ManagedResource> resources) throws Exception {
        List<ManagedResource> order = topologicalOrder(resources);
        List<ManagedResource> attempted = new ArrayList<>();

        try {
            for (ManagedResource resource : order) {
                // Include the current resource so partial allocation is cleaned up.
                attempted.add(resource);
                resource.start();
            }
            return Collections.unmodifiableList(new ArrayList<>(attempted));
        } catch (Exception startupFailure) {
            stopInReverseOrder(attempted, startupFailure);
            throw startupFailure;
        }
    }

    public void stopAll(List<ManagedResource> started) throws Exception {
        Exception firstFailure = null;

        for (int i = started.size() - 1; i >= 0; i--) {
            try {
                started.get(i).stop();
            } catch (Exception stopFailure) {
                if (firstFailure == null) {
                    firstFailure = stopFailure;
                } else {
                    firstFailure.addSuppressed(stopFailure);
                }
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
    }

    private List<ManagedResource> topologicalOrder(
            Collection<? extends ManagedResource> resources) {
        Map<String, ManagedResource> byName = new LinkedHashMap<>();

        for (ManagedResource resource : resources) {
            if (byName.putIfAbsent(resource.name(), resource) != null) {
                throw new IllegalStateException(
                        "Duplicate resource name: " + resource.name());
            }
        }

        Map<String, Integer> pendingDependencies = new HashMap<>();
        Map<String, List<String>> dependents = new HashMap<>();

        for (ManagedResource resource : byName.values()) {
            Set<String> dependencies = resource.dependencies();
            pendingDependencies.put(resource.name(), dependencies.size());

            for (String dependency : dependencies) {
                if (!byName.containsKey(dependency)) {
                    throw new IllegalStateException(
                            "Missing dependency " + dependency
                                    + " required by " + resource.name());
                }
                dependents.computeIfAbsent(
                        dependency, ignored -> new ArrayList<>())
                        .add(resource.name());
            }
        }

        Deque<String> ready = new ArrayDeque<>();
        for (String name : byName.keySet()) {
            if (pendingDependencies.get(name) == 0) {
                ready.addLast(name);
            }
        }

        List<ManagedResource> ordered = new ArrayList<>();
        while (!ready.isEmpty()) {
            String name = ready.removeFirst();
            ordered.add(byName.get(name));

            for (String dependent : dependents.getOrDefault(
                    name, Collections.<String>emptyList())) {
                int remaining = pendingDependencies.get(dependent) - 1;
                pendingDependencies.put(dependent, remaining);
                if (remaining == 0) {
                    ready.addLast(dependent);
                }
            }
        }

        if (ordered.size() != byName.size()) {
            throw new IllegalStateException(
                    "Dependency cycle detected in startup resources");
        }
        return ordered;
    }

    private void stopInReverseOrder(
            List<ManagedResource> attempted, Exception startupFailure) {
        for (int i = attempted.size() - 1; i >= 0; i--) {
            try {
                attempted.get(i).stop();
            } catch (Exception cleanupFailure) {
                startupFailure.addSuppressed(cleanupFailure);
            }
        }
    }
}
```

The coordinator above performs critical checks:

- Resource names must be unique.
- Every dependency must exist in the coordinated list.
- The topological algorithm detects cycles if not all nodes can be ordered.
- When startup fails, the coordinator calls `stop()` in reverse order on the resources whose initialization was attempted. Cleanup errors are attached to the startup error using `addSuppressed()` so the original cause is not masked.
- When the application runs normally, the initialized list is retained so `stopAll()` can reclaim resources in reverse order.

This is a skeleton illustrating a synchronous lifecycle. In real applications, add per-step timeouts, state logging, duration metrics, and appropriate retry policies. If `start()` executes asynchronously, the coordinator must wait for completion before marking the resource ready. Creating a `Future` or submitting a task to an executor must not be treated as successful initialization.

The `ManagedResource` contract is also crucial. `start()` must produce a clear outcome: complete and ready, or throw an error. `stop()` must be idempotent, bounded by a timeout, and able to handle uninitialized, partially initialized, or already stopped states. If a class cannot satisfy this contract, it must roll back its internal allocations itself before returning an error.

## 5. Parallel Initialization of Independent Resources

Topological sorting produces a valid order, but not every step must run sequentially. Nodes at the same dependency level can initialize in parallel. For instance, once configuration is validated, a metrics exporter and an independent HTTP client can start concurrently.

Only enable parallelism when the following conditions are met:

- Resources do not depend on each other and do not contend on an unprotected mutable object.
- Concurrent startup tasks are bounded to avoid spikes in threads, sockets, or connections.
- Each task has a deadline; the coordinator has rules for waiting, cancelling, and reclaiming when a task fails.
- When one branch fails, branches that succeeded or are partially allocating are all stopped safely.
- Log ordering and error details are clear enough to identify which resource failed, even when multiple steps run concurrently.

Do not parallelize by submitting all tasks to an unbounded executor. Doing so can cause startup to spawn many threads or connections simultaneously, overloading CPU, heap, file descriptors, or the database right when the system needs to stabilize.

## 6. Handling Errors During Startup

When a resource fails to initialize, deciding whether to continue or stop depends on how critical it is.

**Required dependency:** halt startup, keep readiness false, and roll back resources whose initialization was attempted in reverse order. Record the root error along with cleanup errors. Do not open listeners or consume messages in this state.

**Optional dependency:** continue only if the application has a designed and tested degraded mode. For example, an optional cache can start empty; the service must tolerate cache misses and must not assume data is loaded. The degraded state needs metrics, logs, and health details so operations can observe it.

Classify errors before retrying:

| Error type | Appropriate handling |
|---|---|
| Misconfiguration, missing required field | Stop immediately and identify the invalid field |
| Invalid credentials or insufficient permissions | Stop or wait for configuration intervention; avoid infinite retries |
| Transiently unavailable DNS, network, or dependency | Retry with backoff, jitter, and an overall deadline |
| Quota exceeded or rejected due to overload | Slow down retry rate, inspect limits and policies on the dependency side |
| Dependency returns an incompatible schema version | Stop startup and handle migration/compatibility |
| Cleanup failure | Continue cleaning up remaining resources, record each error, and preserve the original startup error |

Do not retry indefinitely during startup. A process repeatedly creating connection pools and failing can further overload the dependency. The startup deadline must fit within the startup window permitted by the deployment platform; if the deadline is exceeded, the process needs to exit or transition to an observable failed state.

## 7. Coordinating Startup with Graceful Shutdown

If `A` must run before `B`, `B` must normally stop before `A`. This is the dependency reversal rule: services stop before repositories; repositories stop before the database pool; consumers stop before the handlers they invoke.

A typical shutdown sequence:

1. Transition readiness to false so the platform stops sending new traffic.
2. Stop accepting new requests and begin draining in-flight requests.
3. Pause consumers, stop receiving new messages, and complete or safely handle messages currently in progress.
4. Stop schedulers and background tasks that may generate additional work.
5. Stop business services, caches, and repositories in reverse dependency order.
6. Close HTTP clients, broker clients, database pools, executors, and foundational resources.
7. Flush remaining logs/telemetry and close exporters last.

These steps must share a single shutdown deadline. If each component waits for its own long timeout, total stop time may exceed the container or process manager grace period. When the deadline expires, the system needs a policy to force-close remaining resources and record clearly which step did not finish.

`stop()` should be safe when called multiple times. Some platforms may send multiple stop signals or invoke cleanup after a failed startup. A shutdown hook should only be a last line of defense; the application still needs a lifecycle coordinator to actively stop intake, drain, and close resources in order.

## 8. Recovery After Restart or Failure

Not every stop runs cleanup. A process can be killed, a container reclaimed, or a host can lose power. Therefore, startup correctness must not depend on the previous instance having called `stop()` successfully.

When restarting:

- Recreate in-memory resources from current configuration and dependencies; do not assume objects, threads, or sockets from the previous instance still exist.
- Verify durable state such as schema, leases, distributed locks, consumer offsets, and checkpoints according to each system's protocol.
- Design operations to be safely repeatable. For write operations or message processing, use idempotency keys, transactions, or appropriate deduplication mechanisms.
- Only resume receiving messages after the consumer has restored necessary state and handlers are ready.
- Keep readiness false until required dependencies are verified.
- Use backoff with jitter so multiple instances restarting together do not simultaneously overwhelm the database, broker, or external services.

If the application uses distributed locks or leases, verify that the old lease has expired or been validly handed over before resuming exclusive work. Do not rely on an in-memory variable in the new process to conclude that the old instance has released distributed resources.

## 9. Observing and Measuring Startup

Each resource should have clear lifecycle states, such as `NOT_STARTED`, `STARTING`, `READY`, `FAILED`, `STOPPING`, and `STOPPED`. State transitions must be recorded consistently so logs and metrics do not contradict each other.

Signals to monitor include:

- Duration of each step and total startup time.
- Which resource takes longest to initialize or fails most frequently.
- Retry counts, wait times, and dependency error types.
- Counts of threads, connections, sockets, and memory allocated during startup.
- Drain and shutdown duration, and count of in-flight requests/messages when stopping begins.
- Timestamp when readiness becomes true and duration the instance spends in a degraded state.

Logs should include resource name, before/after states, duration, attempt, and error code. A correlation ID can be used for the entire startup run to link events together. Do not put credentials or sensitive data into metric labels because they may be widely stored and indexed.

Example structured log:

```json
{
  "event": "runtime.resource.start.failed",
  "resource": "database-pool",
  "phase": "infrastructure",
  "duration_ms": 3000,
  "attempt": 2,
  "error_type": "ConnectionTimeout",
  "startup_id": "startup-7f31"
}
```

The values above only illustrate event structure. In real systems, do not write passwords, tokens, or full connection strings into `error` or `resource` fields.

## 10. Common Design Mistakes

- **Initializing in constructors:** constructors both create objects and open sockets or database connections, hiding dependencies and making rollback difficult. Separate object configuration/creation from `start()` operations that can fail.
- **Hidden dependencies:** a service creates a database client internally so the coordinator does not know the order and cannot manage the lifecycle. Declare dependencies explicitly and pass them into the service.
- **Opening ports too early:** listeners accept requests while dependencies are unready. Use a readiness gate or only bind/accept traffic in the final phase.
- **Failing to roll back:** a mid-startup step fails while already-opened pools, executors, and sockets remain alive. Maintain the list of resources whose initialization was attempted and clean them up in reverse order.
- **Non-idempotent cleanup:** calling `stop()` a second time throws an error or closes another resource by mistake. Design lifecycle states and close operations to be safe under repetition.
- **Unbounded retries:** startup drags on indefinitely and continuously loads the dependency. Set timeouts, backoff, jitter, and an overall deadline.
- **Unbounded parallel initialization:** multiple pools and clients allocate simultaneously, exhausting CPU, heap, sockets, or quotas. Bound concurrency and resource budgets.
- **Treating liveness as readiness:** the process is alive but not yet able to serve requests. Separate the two health checks and only flip readiness after required dependencies are ready.

## 11. Design Verification Checklist

Before taking a startup flow to production, verify:

- [ ] Every resource has a name, lifecycle owner, and declared dependencies.
- [ ] There are no missing dependencies or cycles in the graph.
- [ ] Configuration is validated before allocating heavy resources.
- [ ] All pools, executors, queues, and clients have bounds and timeouts.
- [ ] Required dependencies are verified before readiness transitions to true.
- [ ] Optional dependencies have clear degraded behavior and observability signals.
- [ ] Failed startup rolls back resources in reverse order and preserves the root error.
- [ ] `stop()` is idempotent and handles partially initialized resources.
- [ ] Shutdown stops admitting new work, drains in-flight work, and honors a shared deadline.
- [ ] Restarts do not depend on the previous instance's cleanup and verify durable state.
- [ ] Logs/metrics exist for per-step duration, retries, states, and errors.

A practical test should intentionally make the database or broker unavailable, provide invalid credentials, introduce a dependency cycle, and force a resource to fail after partial allocation. Observe whether the application keeps readiness false, reports the true cause, reclaims opened resources, and restarts successfully when the dependency recovers. This verifies that dependency ordering and resource lifecycles work properly on both success and failure paths.
