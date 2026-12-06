# Preventing Restart Loops Caused by Overly Sensitive Checks

Health checks help deployment platforms recognize whether an application has started, can accept traffic, or is still operating normally. However, if checks run too frequently, use timeouts that are too short, or bundle every dependency into one endpoint, a temporary delay can cause the platform to mark the application unhealthy and restart it continuously. Restarting wastes initialization time, increases load on dependencies, and can turn a minor glitch into a widespread outage.

This phenomenon often appears when an application needs time for warm-up, cache loading, lightweight migrations, connection pool setup, or waiting on a dependent service. If the liveness probe fails during that phase, the orchestrator can terminate the process before the application finishes becoming ready. After repeated failures, the workload can enter a recurring restart state, such as `CrashLoopBackOff` in Kubernetes.

To prevent this, clearly distinguish **startup**, **readiness**, and **liveness**, design each check for its exact purpose, set thresholds from measured startup times, and inspect failure causes before raising restart counts.

## 1. Distinguishing the three health check types

Three common probe types address three distinct questions. Never use a single endpoint to answer all of them.

| Check type | Question | On failure, what does the platform typically do? |
|---|---|---|
| Startup probe | Has the application finished its startup phase? | Keep waiting and re-checking; if failure threshold is exceeded, the workload may be restarted |
| Readiness probe | Can the instance accept new traffic right now? | Stop sending traffic to that instance; the process keeps running |
| Liveness probe | Is the process still in a state that can self-recover and keep operating? | Restart the container or process per platform policy |

**Startup** protects applications with long or variable startup durations across runs. While the startup probe has not succeeded, readiness and liveness probes are normally held off under Kubernetes' startup gate configuration. This prevents liveness from evaluating the application too early.

**Readiness** controls traffic intake. An instance that has not finished loading caches or temporarily cannot serve requests can report unready without needing a restart. Once conditions recover, the instance can return to ready state.

**Liveness** aims to detect stuck or unrecoverable process states, such as a deadlocked event loop or a main processing loop that stops progressing. Liveness should not fail solely because an external dependency is temporarily slow or disconnected.

## 2. Why overly sensitive health checks cause restart loops

A probe can fail for many reasons that do not mean the process is broken:

- The application has not finished warming up or is still loading initial data.
- The JVM, runtime, or framework needs time for JIT, module loading, and connection pool creation.
- CPU or I/O is briefly busy.
- Probe timeout is shorter than normal latency under load.
- The health endpoint depends on a slow database, cache, or external API.
- The probe issues overly heavy requests, deep queries, or side-effecting operations.
- Many replicas run probes simultaneously and add load to the application itself.
- A low `failureThreshold` treats a few transient glitches as a fatal failure.

When liveness fails consecutively, the platform restarts the process. Restarting triggers warm-up, connection opening, cache loading, and initial load all over again. If the dependency is still slow, the newly started application can keep failing before warm-up completes. The loop repeats and the workload never reaches a stable serving state.

```mermaid
flowchart TD
    A[Application starts initializing] --> B[Warm-up and connect dependencies]
    B --> C[Liveness probe runs too early]
    C --> D[Probe times out or fails]
    D --> E[Platform restarts process]
    E --> F[Re-warm and add extra load]
    F --> G{Did app become ready in time?}
    G -->|No| C
    G -->|Yes| H[Serve normally]
```

Restart loops do more than reduce availability for a single replica. If multiple replicas restart together, total service capacity drops sharply. Surviving replicas must absorb extra traffic, increasing latency and making their own probes more likely to fail.

## 3. Assigning the right responsibility to each endpoint

Clear endpoint design helps the platform take the appropriate action.

### Startup endpoint

The startup endpoint reports that the application has completed mandatory steps for the process to continue running. Steps may include loading configuration, initializing in-memory data structures, loading models, or completing required warm-up.

This endpoint does not necessarily have to check every external dependency. If the application can start and continue retrying database connections harmlessly, temporary database unavailability should not automatically cause startup to fail indefinitely.

### Readiness endpoint

The readiness endpoint returns success when the instance can receive the traffic types it is responsible for. If the service needs the database for read/write requests, readiness can examine connection pool state or lightweight query capability. If a dependency not mandatory for all requests fails, readiness need not mark the entire service unready.

Readiness can reflect states such as draining before stop, loading caches, or temporarily pausing work intake. When readiness fails, the process stays alive and can self-recover.

### Liveness endpoint

The liveness endpoint should check core conditions showing the process can keep operating. For example, the event loop is progressing, critical threads are not deadlocked, or the main processing loop still responds.

Liveness should be lightweight, fast, minimally dependent, and side-effect free. Avoid running heavy database queries, calling third-party APIs, sending messages, or checking an entire dependency chain on every probe. If the database briefly goes down while the process can still retry and recover, restarting the entire service can worsen the situation.

## 4. Choosing timeouts, intervals, and failure thresholds from data

Probe parameters should be chosen from measured startup durations and operational characteristics, not a single default applied to every application.

| Parameter | Meaning | Considerations |
|---|---|---|
| Initial delay | Wait time before the first check in configs without a startup probe | Must cover expected startup phase; startup probes are usually better when startup times vary widely |
| Period | Interval between checks | Too short increases load and reacts to noise; too long slows real failure detection |
| Timeout | Maximum wait for one probe | Must exceed normal latency with safety margin, yet not be so long as to delay failure detection |
| Failure threshold | Consecutive failures before marking unhealthy | Raising it tolerates transient glitches, yet lengthens failure detection time |
| Success threshold | Consecutive successes to confirm recovery on probes supporting this parameter | Useful to avoid re-enabling traffic after a single unstable success |
| Termination grace period | Time allowed for the process to stop orderly before forced termination | Needs enough time to drain requests, close connections, and complete allowed work |

For example, if startup takes 45 to 90 seconds depending on the run, starting liveness after 10 seconds with a 1-second timeout and failure threshold of 3 virtually guarantees restarts before startup finishes. A startup probe with a sufficient budget can protect the warm-up window before activating readiness and liveness.

Do not arbitrarily inflate every timeout or threshold. Overly wide thresholds can leave a truly hung process running for a long time. Measure startup time distribution, endpoint latency, recovery time, and load behavior; then pick a failure detection budget matching service requirements.

## 5. Using a startup probe to protect the startup phase

In Kubernetes, startup probes are designed for applications requiring long startup durations. When a startup probe is configured, kubelet waits for it to succeed before starting liveness and readiness probes. If the startup probe fails consecutively past `failureThreshold`, the container is restarted.

Illustrative configuration example:

```yaml
containers:
  - name: orders-api
    image: registry.example.com/orders-api:2.5.0
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /health/ready
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 2
    livenessProbe:
      httpGet:
        path: /health/live
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
```

In this example, the startup probe checks every 5 seconds and allows up to 30 consecutive failures. The startup budget is roughly 150 seconds based on check interval, though exact timing depends on timeouts and probe scheduling. Numbers are only illustrative; replace them with measurements from the application.

A startup probe does not replace readiness or liveness. It only protects the startup phase. Once startup succeeds, readiness still decides whether the instance receives traffic, and liveness continues detecting unrecoverable process states.

## 6. Avoiding external dependencies in liveness

A common design flaw is having `/health` query the database, call cache, message broker, identity provider, and external APIs, returning success only when all respond. When that endpoint serves as liveness, an outage in one dependency can make the entire application restart.

Distinguish:

- **Process health:** can the process continue running and doing work?
- **Dependency health:** are the services the application needs operating?
- **Service readiness:** can the instance serve the expected request types?

Dependency status can be exposed on a separate diagnostic endpoint or in metrics, but not every dependency error should restart the process by default. For example, if the database disconnects for 20 seconds and the connection pool can reconnect, liveness should keep succeeding while readiness can temporarily fail if the application cannot serve database-backed requests.

For optional dependencies, readiness can keep succeeding if core features still work. For mandatory dependencies, readiness can fail to stop traffic while liveness keeps succeeding so the process has a chance to retry. When the dependency recovers, readiness returns to success and the instance resumes receiving traffic.

## 7. Keeping probes lightweight without adding load

Probes are called repeatedly across every replica. An overly heavy health endpoint can become a major load source, especially with many workloads or clusters.

Probe design should follow these principles:

- Respond quickly with a clear time bound.
- Do not run large queries, table scans, external API calls, or side-effecting work.
- Avoid opening new connections to dependencies on every probe if connection pool state or lightweight internal checks suffice.
- Do not log an info-level line on every probe when frequency is high; use metrics or sampled logs where appropriate.
- Do not let health endpoints wait on locks or thread pools that can be congested by business requests.
- Separate health handling paths from resources exhaustible by request load, if architecture allows.
- Protect detailed diagnostic endpoints; expose only minimal info required by platform probes.

Probes should not return fake success when the process truly cannot function. The goal is distinguishing process failure from temporary dependency failures and keeping measurement itself from amplifying incidents.

## 8. Handling shutdown and rollouts to avoid unnecessary restarts

Restart loops can also occur when processes lack sufficient shutdown time or are evaluated by probes while draining. Upon receiving a stop signal, the application should fail readiness to stop accepting new traffic, finish in-flight requests, close connections, and exit within the grace period.

Typical stop sequence:

1. Receive shutdown signal from the platform.
2. Mark instance unready to stop receiving new traffic.
3. Stop accepting new requests or messages.
4. Complete or hand off in-flight work within allowed limits.
5. Close connection pools, listeners, and runtime resources.
6. Exit before the termination grace period expires.

If liveness keeps failing during shutdown, the platform may forcibly terminate the process before work finishes. Applications and probes must distinguish a stopping state from a hung state.

During rolling updates, set `maxUnavailable`, `maxSurge`, or equivalents appropriately for capacity. If all replicas are replaced too quickly or readiness is checked improperly, the service can lose all serving capacity. Good probes must support safe rollout progression, not merely decide restarts.

## 9. Reading restart loop symptoms and finding root cause

When a workload restarts repeatedly, do not immediately raise `failureThreshold`. First determine whether the process exited from an application crash, was `OOMKilled`, was killed by a probe, or was affected by another mechanism.

Data to inspect:

- Restart count and when restarts began climbing.
- Exit code, termination reason, and status of the previous run.
- Orchestrator events, including probe failure messages and container kills.
- Logs from the previous startup attempt, not just the current process logs.
- Time from process start to the first failed probe.
- CPU, memory, I/O, thread/worker pools, and connection pools during startup.
- Latency and availability of dependent databases, caches, queues, or APIs.
- Differences between failing instances and healthy instances.

In Kubernetes, common inspection commands include:

```bash
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous
kubectl get pod <pod-name> -n <namespace> -o wide
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

`--previous` retrieves logs from the most recently terminated container. Events and `describe` can indicate liveness/startup probe failures, `OOMKilled`, or other errors. Commands are illustrative; substitute actual Pod names and namespaces.

## 10. Tuning probes by root cause rather than masking failures

After identifying the root cause, pick the matching change:

| Cause | Remediation |
|---|---|
| Warm-up longer than expected | Add a startup probe or raise startup budget based on measurements |
| Health endpoint slow from querying dependencies | Split endpoints; move dependency checks to readiness or suitable telemetry |
| Timeout below normal latency | Measure latency percentiles and adjust timeout with safety margin |
| Transient glitches causing consecutive failures | Tune period/failure threshold reasonably and investigate transient failure cause |
| Thread/event loop genuinely stuck | Fix deadlock or resource bottleneck; keep liveness to catch unrecoverable states |
| OOM or insufficient CPU/memory | Adjust requests/limits, profile, and lower resource usage; do not just raise probe thresholds |
| Dependency disconnected | Improve retry/backoff, timeouts, and circuit breakers; avoid restarting whole process |
| Incomplete shutdown | Fix graceful shutdown, readiness drain, and termination grace period |

Raising timeouts or thresholds is only one part of tuning. If an application is deadlocked, letting probes wait longer only delays detection. If a memory leak causes OOM, a longer startup probe does not address the root cause. Every probe change should be verified under production-like startup and load conditions.

## 11. Observing health and alerting early

Probes are just one signal. To know whether an application is approaching a restart loop, combine platform metrics and application metrics.

Useful signals:

- Restart count per Pod/container and rate of restart increase.
- Startup/readiness/liveness probe failure counts.
- Time from process start to startup success.
- Health endpoint latency distribution.
- Ready replicas compared to desired replicas.
- `OOMKilled`, exit codes, and termination reasons.
- CPU throttling, memory working set, file descriptors, and thread count.
- Dependency connection errors, retry rates, and queue lag.
- Request error rates, latency, and traffic shifted away from instances.

Alerts should detect abnormal trends, such as rapidly rising restarts, startup durations exceeding budget, or sustained low ready replica counts. Avoid severe paging for a single isolated probe failure if the platform self-recovers and the service continues meeting SLOs.

## 12. Example: API needing warm-up with temporarily slow database

Suppose `catalog-api` needs around 70 seconds to load an index into memory. The database occasionally takes 15 seconds to accept connections after maintenance. The old setup used a single `/health` endpoint executing a database query, configured as liveness with a 1-second timeout, 5-second period, and failure threshold of 3.

During a startup, the endpoint failed while the index was unready or the database was not yet accepting connections. After a few probes, the orchestrator restarted the container. The application had to reload the index from scratch and open new connections to the database, prolonging the outage.

Redesigned:

- `/health/startup` succeeds only after mandatory configuration and index are ready.
- `/health/ready` checks whether the instance can serve catalog requests; if the mandatory database cannot yet connect, readiness temporarily fails.
- `/health/live` checks that the event loop and main process remain responsive without calling the database.
- Connection pool retries with bounded backoff; dependency failures emit controlled metrics and logs.
- Startup budget is set from warm-up duration measured across multiple runs, accounting for load and environment variance.

With this design, the application is allowed to finish warm-up, receives no traffic before ready, and is not restarted solely because the database is briefly slow. If the event loop genuinely stalls, liveness still detects it and triggers a restart.

## 13. Health check design checklist

Before deploying probes to the target environment, verify:

- [ ] Startup, readiness, and liveness have distinct purposes without conflating their actions.
- [ ] Startup budget covers actual startup time under representative load and environment conditions.
- [ ] Readiness reflects ability to receive traffic and can fail without restarting the process.
- [ ] Liveness checks only unrecoverable process conditions.
- [ ] Liveness does not depend directly on every database, cache, or external API.
- [ ] Probes are lightweight, have timeouts, and produce no side effects or significant load.
- [ ] Period, timeout, failure threshold, and success threshold are derived from measured data.
- [ ] Graceful shutdown and termination grace period suffice to drain valid requests/work.
- [ ] Metrics exist for probe failures, restart counts, startup duration, and replica readiness.
- [ ] Slow dependencies, CPU/memory pressure, and rollouts have been tested in a representative environment.
- [ ] Runbooks explain how to inspect events, previous logs, and termination reasons when restart loops happen.
- [ ] Probe adjustments do not merely mask application bugs or resource shortages.

## 14. Common mistakes

- **Using one endpoint for both readiness and liveness:** slow dependencies can restart processes that could still self-recover.
- **Starting liveness as soon as the process starts:** applications still warming up are marked unhealthy.
- **Setting timeouts too short:** minor latency fluctuations trigger consecutive probe failures.
- **Checking every dependency in liveness:** a database incident restarts the entire service and increases load on the database.
- **Probes executing heavy queries:** health checks add load and worsen congestion.
- **Raising thresholds without investigating:** real bugs like deadlocks or OOM are detected later.
- **Ignoring logs from the previous run:** misses the reason the container terminated.
- **Not separating readiness from liveness during shutdown:** draining instances may be forcibly restarted.
- **Not testing under load:** configurations that work in development prove too sensitive in production.

A good health check system must tell the platform when to wait, when to stop sending traffic, and when a restart is genuinely needed. When each probe has the right responsibility, thresholds are data-driven, and health is continuously observed, applications can survive warm-up and transient dependency errors without falling into restart loops while still catching real failures needing intervention.
