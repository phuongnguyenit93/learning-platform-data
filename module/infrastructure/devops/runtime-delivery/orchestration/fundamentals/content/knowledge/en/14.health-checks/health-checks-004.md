# Choosing Appropriate Periods, Timeouts, and Failure Thresholds

Kubernetes uses probes to inspect container state and decide when a workload may receive traffic or needs to be restarted. Configuring a probe is not just picking a URL that returns HTTP 200. The check interval, timeout, consecutive failure count, and application startup time determine how fast the system detects incidents, how well it tolerates brief fluctuations, and whether it accidentally restarts an application that is still working.

If a probe is too sensitive, a traffic spike or brief latency can repeatedly mark a Pod unready or restart it. If a probe is too slow, the system may keep sending requests to a broken Pod for an extended time. Proper configuration must be grounded in actual application behavior, startup duration, normal latency, dependency handling, and workload recovery objectives.

## Three Probe Types and the Decisions They Control

Kubernetes provides three main probe types. They can use the same check mechanism, yet carry different operational meanings.

| Probe | Question | When failing consecutively up to threshold |
|---|---|---|
| `startupProbe` | Has the application finished starting up? | Kubelet terminates the container; subsequent behavior follows the Pod's `restartPolicy`. |
| `readinessProbe` | Can the application currently accept new requests? | Container/Pod is marked unready; endpoint is no longer considered a normal Ready backend. The container is not restarted solely for readiness failure. |
| `livenessProbe` | Is the process still operating per the application's liveness criteria? | Kubelet terminates the container; for workloads with a matching restart policy, the container is restarted. |

These three questions do not replace each other. An application may have finished starting up while still unable to connect to a database; in that case startup has succeeded while readiness may still fail. An application may temporarily stop serving requests due to overload while the process remains healthy; readiness should remove it from backends, whereas liveness should not restart it merely for high load.

```mermaid
flowchart TD
    A[Container starts running] --> B[startupProbe]
    B -->|Not yet succeeded| C[Keep checking within startup budget]
    C -->|Exceeds failureThreshold| D[Terminate container and handle per restartPolicy]
    C -->|Succeeded| E[Startup complete]
    E --> F[readinessProbe]
    E --> G[livenessProbe]
    F -->|Succeeded| H[Pod can receive traffic if other conditions are also met]
    F -->|Failed enough times| I[Pod not Ready; stop receiving new traffic via normal Service]
    G -->|Succeeded| J[Continue running]
    G -->|Failed enough times| D
```

### Startup probe: protecting a slow startup phase

Some applications need time to load data, decrypt configuration, restore caches, run migrations, or synchronize initial state. If a liveness probe begins too early, kubelet may conclude the application is hung and restart it before startup finishes. Continuous restarts prevent the application from ever having enough time to become ready.

`startupProbe` is designed for this phase. When declared, kubelet does not run liveness and readiness probes until the startup probe succeeds. If the startup probe fails `failureThreshold` times, kubelet terminates the container. As a result, a wider startup budget can be granted while keeping the liveness probe tight for normal operation.

For example, an application normally starts in 40 seconds but sometimes needs up to 150 seconds with a cold cache. You can use a startup probe with a 5-second period and a failure threshold of 36, creating a budget of roughly 180 seconds. This value should be verified against real startup measurements with reasonable headroom.

### Readiness probe: controlling traffic reception

A readiness probe determines whether a container can serve new requests. When the probe fails enough times to reach the threshold, the Pod is marked unready. EndpointSlice reflects the endpoint status; the normal data plane stops sending new traffic to that backend.

Readiness can fail when an application is initializing caches, draining, hitting concurrency limits, or losing an essential dependency that prevents requests from completing. When the application recovers and the probe succeeds `successThreshold` times, the Pod can return to Ready status.

Readiness does not restart containers. This is crucial when handling overload: removing the Pod from traffic can help it recover, whereas continuous restarts can make matters worse.

### Liveness probe: detecting a process that needs restarting

A liveness probe detects states from which the application cannot self-recover if it keeps running, such as a deadlocked event loop, a stuck process, or a worker no longer processing work even though the container still exists.

When liveness fails consecutively enough times to reach the threshold, kubelet terminates the container. With Deployments typically using `restartPolicy: Always`, the container is restarted. Restarting can clear a stuck state, but it also loses in-memory data and generates additional startup load.

Do not use liveness to check every external dependency. If a shared database or API suffers a disruption, all Pods may fail liveness and restart simultaneously. That triggers unnecessary restarts, increases load on the troubled dependency, and prolongs recovery time. Use readiness to express serving capability when an important dependency is unavailable; reserve liveness for internal conditions that a restart can actually fix.

## Timing Parameters and Thresholds

Probes can declare the following primary check parameters. `terminationGracePeriodSeconds` is the container termination duration; it can be set in the Pod spec and, on supported Kubernetes versions, overridden at the liveness/startup probe level.

| Parameter | Default | Meaning |
|---|---:|---|
| `initialDelaySeconds` | `0` | Seconds to wait after the container starts before executing the probe. |
| `periodSeconds` | `10` | Target interval between probes. |
| `timeoutSeconds` | `1` | Maximum time to wait for a single probe to finish; exceeding it counts as failure. |
| `successThreshold` | `1` | Consecutive successes required for the probe to be considered successful after a failed state. |
| `failureThreshold` | `3` | Consecutive failures before the probe is considered failed. |
| `terminationGracePeriodSeconds` | Per Pod if not overridden | Time allowed for the container to terminate before forced stop after startup/liveness failure; probe-level override applies only to startup and liveness, not readiness. |

Timing parameters are in seconds. `periodSeconds`, `timeoutSeconds`, `successThreshold`, and `failureThreshold` must be positive integers. `successThreshold` for startup and liveness must be `1`; readiness can use a larger value to avoid bringing a Pod back into traffic after a single transient passing check.

`initialDelaySeconds` is the initial wait time, not the probe timeout. `timeoutSeconds` bounds the duration of each individual check. `periodSeconds` controls check frequency. `failureThreshold` and `successThreshold` filter consecutive results to avoid reacting to a single isolated error.

When `startupProbe` is present, liveness and readiness only start after the startup probe succeeds. The initial delay for those two probes is measured from after startup completes. Therefore, a startup probe is usually a clearer way to handle slow-starting applications than setting a very large `initialDelaySeconds` on liveness.

## Estimating Failure Detection Time

Suppose a probe has `periodSeconds = P`, `timeoutSeconds = T`, and `failureThreshold = F`. After the application begins failing, kubelet needs to observe F consecutive failures. Detection time depends on when the failure occurs relative to the next probe, how long each probe takes to finish, and node scheduling.

For initial planning, detection time can be approximated roughly as:

\[
T_{detect} \approx (F-1)P + T \quad \text{to roughly} \quad FP + T
\]

This is a practical estimation range, not an exact timing guarantee from kubelet. A failure may occur right before or right after a probe; a probe may return an error early or wait until timeout. Restart time also includes `terminationGracePeriodSeconds`, container creation time, and backoff if the container keeps failing.

For example, with `periodSeconds: 10`, `timeoutSeconds: 2`, and `failureThreshold: 3`, a liveness failure may be detected after roughly 22 to 32 seconds, plus container termination and restart time. Setting `failureThreshold: 1` reacts faster but is also more sensitive to transient errors.

For a startup probe, the startup budget is typically estimated near `failureThreshold × periodSeconds`, plus any initial delay and final probe completion time. For example, `periodSeconds: 5` and `failureThreshold: 36` yield a budget of roughly 180 seconds. Do not use this formula as a substitute for testing; measure startup time under realistic load and data conditions.

Readiness experiences similar latency when removing an endpoint or returning it to the backend pool. If you need to stop receiving traffic quickly when the application starts draining, you can combine application readiness state with `preStop` and `terminationGracePeriodSeconds` to allow time for closing open connections.

## Choosing Timeout Based on Normal Latency

An overly low `timeoutSeconds` can generate false positives when a node is busy, CPU is throttled, the application is running garbage collection, or the health handler is briefly slow. An overly high timeout prolongs detection when a process is genuinely hung.

To choose a timeout:

1. Measure the health handler's response time under normal conditions and high load.
2. Check p95/p99 latency, runtime pause times, and CPU throttling effects.
3. Choose a timeout larger than normal latency with safety margin, yet small enough to detect hangs within the target time.
4. Verify the handler does not run heavy queries or wait on dependencies longer than the timeout.
5. Observe probe timeout counts in production and adjust based on data.

For example, if the health endpoint normally responds under 50 ms and p99 stays below 300 ms under high load, `timeoutSeconds: 1` may be sufficient. If the application experiences longer pauses, find the root cause before arbitrarily increasing the timeout. Probes should be lightweight, time-bounded, and avoid adding noticeable load to an already overloaded system.

## Choosing Period and Failure Threshold for Detection Goals

`periodSeconds` determines check frequency. Short periods detect failures faster but increase how often the handler is called and can cause many Pods to check the same dependency simultaneously. Long periods reduce overhead but extend how long a Pod remains in an unsuitable state before kubelet reacts.

`failureThreshold` governs patience with consecutive errors. High values tolerate brief failures or network jitter; low values react quickly but easily mistake transient glitches for sustained failures.

Do not optimize solely for detection speed. Balance:

- Impact if a failing Pod continues receiving traffic.
- The application's ability to self-recover without restarting.
- Acceptable time to remove a Pod from a Service.
- Load generated by probes when there are many replicas.
- Likelihood that a shared error causes all replicas to fail together.
- Time to restart and synchronize data after a restart.

For readiness, a `successThreshold` greater than 1 can require the application to stay consistently healthy across multiple checks before resuming traffic. This reduces endpoint flapping when an application is unstable, though it slows traffic recovery. For liveness and startup, `successThreshold` must be 1.

## Choosing the Right Probe Handler Type

Kubernetes supports multiple ways of checking:

| Handler | How it works | When appropriate | Limitations to note |
|---|---|---|---|
| `httpGet` | Sends HTTP GET to container address and port. Status codes from 200 to below 400 count as success. | APIs or applications with dedicated health endpoints. | Handler must be lightweight; HTTP check does not prove all business logic works. |
| `tcpSocket` | Attempts to open a TCP connection to the port. | Services without an HTTP endpoint needing confirmation that the port accepts connections. | An open port does not prove the application handles requests properly or has synced data. |
| `exec` | Runs a command in the container; exit code `0` is success. | Applications with internal check tools or custom protocols. | Spawns a child process on every check; heavy scripts can raise CPU and fail if binaries are missing. |
| `grpc` | Calls gRPC Health Checking Protocol on the specified port. | Applications implementing the standard gRPC health service. | Health service must be enabled; native probe has configuration limits, e.g. port must be numeric and lacks custom TLS/auth like a full client. |

HTTP probe example:

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
```

HTTP probes send requests to the Pod/container address on the node, not through the Service's ClusterIP. Therefore, probes do not test the entire path from client through DNS, Ingress, load balancer, and Service. If end-to-end access testing is needed, use synthetic monitoring or separate external tests.

TCP probe example:

```yaml
livenessProbe:
  tcpSocket:
    port: 5432
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

This probe only confirms a TCP connection can be opened to port `5432`. A database can accept TCP while not yet finished with recovery or unable to process queries. For databases, use specialized health checks or a readiness endpoint reflecting actual serving capability.

Exec probe example:

```yaml
readinessProbe:
  exec:
    command:
      - /app/bin/healthcheck
      - --mode=ready
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 2
```

The `/app/bin/healthcheck` binary must exist in the image, execute quickly, and return clear exit codes. Avoid shell scripts that call multiple services or print configuration containing credentials to stdout/stderr.

## Designing Meaningful Health Endpoints

For an HTTP service, endpoints can be separated by purpose:

- `/startupz`: returns success when required initialization is complete.
- `/livez`: returns success when the process can continue operating; does not check every external service.
- `/readyz`: returns success when the instance can accept the types of requests the Service distributes.

You are not required to use these exact names; what matters is that each endpoint has consistent semantics. A liveness endpoint should not wait on a database or external API if the application can self-recover when the dependency returns. A readiness endpoint can consider essential dependencies, but avoid making every replica go unready simultaneously due to a flaky shared dependency if the application can still serve partial functionality.

Health handlers should:

- Return fast, stable, time-bounded results.
- Not perform write queries or mutate data state.
- Not log tokens, connection strings, or credentials.
- Not depend on a heavy processing path that can become congested like business requests.
- Distinguish process state, serving capability, and dependency state.
- Return appropriate errors when the instance is draining or has not finished bootstrapping.

If using the same endpoint for liveness and readiness, clearly determine whether endpoint failure should genuinely restart the container or only stop receiving traffic. Separating endpoints usually expresses policy more clearly.

## Configuration Example with Startup, Liveness, and Readiness

The example below illustrates a slow-starting API, followed by relatively sensitive liveness and readiness requiring two consecutive successes before accepting traffic:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: registry.example.com/catalog/api:v2.1.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
```

Explanation of choices:

- The startup probe has a budget of roughly 180 seconds to tolerate slow startup; liveness and readiness do not run until startup succeeds.
- Liveness checks every 10 seconds, times out at 2 seconds, and requires three consecutive failures before terminating the container.
- Readiness checks every 5 seconds with a 2-second timeout; two consecutive successes return the Pod to ready state after a failure.
- The Pod has 30 seconds to terminate gracefully when stopped. The application must handle the termination signal, stop accepting new work, and close connections within this window.

This is an illustrative configuration, not a default template to copy for every application. Replace endpoints, durations, and thresholds based on workload measurements. If actual startup can exceed 180 seconds, increase the budget or optimize startup; if it typically finishes in a few seconds, there is no need to keep such high thresholds.

## Choosing Parameters by Workload Type

### Stateless HTTP API

Stateless APIs usually start fast. A startup probe may be unnecessary if startup time is short and consistent; however, still use one if loading models, warming caches, or running prolonged initialization. Readiness should check whether the instance can accept requests. Liveness should detect stuck event loops or worker threads without depending on all external APIs.

A readiness period of 3–5 seconds may fit services needing fast backend removal; liveness at 10–15 seconds with several consecutive failures is typically less hair-trigger. These numbers are starting points for testing and must reflect timing goals and real load.

### Queue-processing worker

Workers may not open an HTTP port. You can use an exec probe or gRPC health service. Readiness should reflect whether the worker can accept more jobs, such as not draining, not exceeding internal quotas, or not losing broker connectivity. Liveness should check that the processing loop is making progress, avoiding checking a specific job that may run for a long time.

If jobs have long execution times, do not tie probe timeouts to job duration. Health checks should measure worker state, heartbeats, or event loop progress; jobs have their own timeout and retry policies.

### Databases and stateful workloads

Databases can take considerable time for log recovery, WAL replay, or replica synchronization. The startup probe should have a budget matching the largest expected dataset. Readiness should only succeed when the instance can serve its role—for example, primary accepting writes or replica synced sufficiently for read queries.

Liveness should not fail solely due to replication lag or temporary loss of connectivity to a peer if the database process can still recover. Restarting a database while storage is slow can lengthen recovery and increase I/O load. Use database or operator health checks to separate process health, member health, and query-handling capability.

## Avoiding False Positives and Restart Loops

False positives happen when a probe reports failure even though the application is not in a state requiring restart or removal from traffic. Some causes:

- Timeout too short for latency during CPU throttling or runtime pauses.
- Health handler querying a flaky database or external service.
- Probe running a heavy command, depending on a binary missing from the image, or lacking permissions.
- `failureThreshold` too low, treating a transient glitch as a sustained outage.
- Multiple Pods probing a dependency on a short period, adding load to the dependency.
- Readiness reflecting too many optional dependencies, removing the entire backend when only a secondary feature fails.

If liveness is too sensitive, the container can restart continuously and show `CrashLoopBackOff`. When that happens, do not just raise `failureThreshold` mechanically. Inspect logs, events, CPU/memory, startup duration, and why the health endpoint failed. If the application is genuinely deadlocked, raising the threshold only delays recovery.

For shared dependency outages, readiness can remove some or all Pods depending on the application's serving capability. Liveness should continue reflecting internal health. Combine timeouts, circuit breakers, bounded retries, and backoff at the application layer to prevent request storms when the dependency returns.

## Combining Probes with Shutdown and Rollouts

When a Pod is deleted or replaced during a rollout, Kubernetes sends a termination signal to the container and runs the shutdown procedure. The application needs to stop accepting new requests, handle or reject new work, finish open requests, and close connections before `terminationGracePeriodSeconds` expires.

Readiness can transition to failing when the application begins draining so the endpoint stops receiving new traffic. A `preStop` hook can assist the drain sequence, though hook execution time also counts within the termination grace period. Do not put a long sleep in a hook without accounting for it in the termination budget.

Probes do not replace `PodDisruptionBudget` or rollout strategies. PDB limits certain voluntary disruptions; readiness reflects individual Pod serving capability; `maxUnavailable` and `maxSurge` control Deployment rollouts. Coordinate them to avoid updating too many replicas simultaneously.

## Diagnosing Probe Failures

When a Pod is unready or a container restarts, start with status and events:

```bash
# View Pod restart state and readiness
kubectl get pods -n production -o wide

# View detailed probes, conditions, and events
kubectl describe pod <pod-name> -n production

# View current container logs
kubectl logs <pod-name> -n production

# View previous run logs if the container restarted
kubectl logs <pod-name> -n production --previous

# View recent events in the namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

Read events to distinguish `Startup probe failed`, `Readiness probe failed`, and `Liveness probe failed`. Then verify:

1. Does the probe endpoint or command exist in the image at the right port/path?
2. Does the application bind to an address/port reachable by kubelet?
3. Is the timeout shorter than normal latency or pause duration?
4. Does the probe depend on a database, DNS, or external API?
5. Is the startup budget sufficient for actual startup data and load?
6. Is the container experiencing OOMKilled, CPU throttling, or resource shortages?
7. Does the application handle graceful shutdown within the termination grace period?

If you need to inspect probe configuration without outputting Secret values, extract only the liveness/readiness/startup sections from the Pod spec using an approved tool. Avoid sharing full Pod YAML if manifests contain literal credentials or sensitive details.

When HTTP probes fail, check application logs and endpoint status from inside the container or using approved debugging tools. Remember that probes run from kubelet to the Pod, while client access traverses Service/Ingress; those two paths can yield different results.

## Production Probe Tuning Workflow

Do not choose parameters based solely on examples. Tune them using the following process:

1. **Define semantics:** clearly specify criteria for startup completion, live instance, and traffic-receiving instance.
2. **Measure baseline:** gather startup durations, health endpoint latency, pause durations, CPU throttling, and transient errors.
3. **Set detection budget:** determine maximum acceptable time for readiness to remove a Pod or liveness to detect a deadlock.
4. **Select period and timeout:** use normal and high-load measurements with headroom.
5. **Select failure/success thresholds:** decide brief error tolerance and stability required before returning a Pod to traffic.
6. **Test failure scenarios:** simulate slow startup, hung endpoints, lost dependencies, CPU throttling, and shutdown.
7. **Monitor after rollout:** watch probe failures, restart counts, time to Ready, rollout duration, and request error rates.
8. **Adjust under control:** modify one parameter group at a time and compare before/after results.

Useful metrics include probe failure counts by type, restart count, time from Pod creation to Ready, recovery time after restart, p95/p99 of health handlers, and ratio of unready endpoints. Avoid putting sensitive data in metric labels or logs when tracking probes.

## Key Takeaways

Startup probes protect the startup phase; readiness probes determine whether a Pod receives new traffic; liveness probes detect processes that need to be restarted. `periodSeconds` governs check frequency, `timeoutSeconds` caps the duration of a single check, and `failureThreshold` and `successThreshold` define the consecutive results required before changing state.

Use startup probes for slow-starting applications, keep liveness focused on internal conditions recoverable via restart, and design readiness around actual serving capability. Select periods, timeouts, and thresholds from measurements and recovery goals; test false positives, dependencies, shutdown, and rollouts before broad adoption.
