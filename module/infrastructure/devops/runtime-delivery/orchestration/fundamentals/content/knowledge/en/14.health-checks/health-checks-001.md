# Distinguishing a Running Process from an Application Ready to Serve

A container can be running while the application inside it is still unable to handle requests. The process may be alive while loading data, initializing connections, running migrations, hanging on an I/O operation, or losing the ability to serve due to resource exhaustion. If a system only checks whether the container exists, it may send traffic to an unready replica or keep a process that has been stuck for too long.

Kubernetes separates container execution state from workload readiness state through **health probes**. The three main probe types are `startupProbe`, `readinessProbe`, and `livenessProbe`. They answer three different questions: has the application finished starting up, can it currently receive traffic, and does the process need to be restarted.

In the **DevOps Orchestration Fundamentals** module, learners need to understand workload lifecycles, self-healing, and how a cluster maintains desired state. This lesson focuses on distinguishing a running process from an application ready to serve, selecting the right probe for the goal, and understanding the impact of probes on routing, restarts, and rollouts.

## Learning Objectives

After this lesson, learners can:

- Distinguish Pod phase `Running`, running container state, and the `Ready` condition.
- Explain the specific purpose of startup, readiness, and liveness probes.
- Choose the appropriate HTTP, TCP, exec, or gRPC check type for an application.
- Configure timeouts, periods, and success/failure thresholds to avoid false restarts or removing endpoints incorrectly.
- Describe how readiness affects Services, EndpointSlices, and rollouts.
- Diagnose unready Pods, continuous container restarts, or prolonged startups using statuses, Events, and logs.

## 1. A Living Process Does Not Mean a Healthy Application

At the OS level, a process can exist without having exited. At the container level, the runtime can report that the container is running. However, that only confirms the process was able to launch; it does not prove it can serve requests properly.

For example, a web service may have a `Running` container state while:

- Loading a cache or large dataset into memory.
- Not yet connected to a required database or message broker.
- Having opened a port while the worker pool is not yet ready.
- Deadlocked or stuck while processing an internal task.
- Shutting down to finish in-flight requests.

If a Service routes requests to that Pod too early, clients may receive errors even though the Pod is still `Running`. Conversely, if a process is genuinely hung while the container still exists, the system needs to detect it and restart it to recover.

Therefore, three layers of state must be distinguished:

1. **Process/container state:** whether the process has been created, is running, has exited, or is restarting.
2. **Pod phase:** the overall state of the Pod such as `Pending`, `Running`, `Succeeded`, or `Failed`.
3. **Pod conditions and container readiness:** whether the Pod or container meets the conditions to be considered ready.

Pod phase `Running` usually only indicates that the Pod has been assigned to a node and its containers have been created; it is not synonymous with the Pod being Ready. The `READY` column in `kubectl get pods` reflects the number of ready containers out of the total number of containers, while a Pod's `Ready` condition can also depend on readiness gates.

## 2. Three Probes Answer Three Different Questions

| Probe | Question | On failure | Main impact |
|---|---|---|---|
| `startupProbe` | Has the application completed its startup phase? | Kubelet terminates the container after exceeding the failure threshold | Container is restarted according to the Pod's restart policy |
| `readinessProbe` | Can the application currently receive traffic? | Container is not considered Ready | Pod is not eligible to receive normal Service traffic |
| `livenessProbe` | Is the process still operating in a way that can recover in place? | Kubelet terminates the container after exceeding the failure threshold | Container is restarted according to the Pod's restart policy |

```mermaid
flowchart TD
    A[Container starts] --> B{Has startupProbe?}
    B -->|Yes| C[Run startup probe]
    C --> D{Startup succeeded?}
    D -->|Not yet, threshold not exceeded| C
    D -->|Failure threshold exceeded| E[Kubelet restarts container]
    D -->|Yes| F[Start readiness and liveness]
    B -->|No| F
    F --> G[Readiness: eligible to receive traffic?]
    F --> H[Liveness: process still recoverable?]
    G -->|Failed| I[Pod/container not Ready]
    G -->|Succeeded| J[Pod can be Ready if other conditions are met]
    H -->|Failure threshold exceeded| E
    H -->|Succeeded| K[Continue running]
```

When `startupProbe` is declared, kubelet does not run readiness and liveness probes for that container until the startup probe succeeds. This mechanism protects slow-starting applications from being mistakenly judged as hung by the liveness probe.

## 3. Startup Probe: Confirming the Application Has Finished Starting

Some applications require a long and variable startup time depending on data volume or environment. If a liveness probe begins checking too early, it may fail repeatedly and restart the container before the application has a chance to finish starting up.

`startupProbe` solves this case. Kubelet only begins checking readiness and liveness after the startup probe succeeds. If the startup probe fails consecutively up to `failureThreshold`, kubelet terminates the container and applies the Pod's restart policy.

Example:

```yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
```

With `periodSeconds: 5` and `failureThreshold: 30`, the application has roughly 150 seconds of probing time before the startup probe exceeds the failure threshold, depending on when probing begins and the duration of each check. This is a startup budget, not a guarantee that the application will be ready in exactly 150 seconds.

The startup probe should check a condition indicating that startup has completed—for example, the runtime has loaded configuration, completed internal recovery steps, and can begin receiving readiness checks. Do not use an endpoint that always returns success as soon as the web server opens its port if the application still has required initialization steps afterward.

If an application has a short and predictable startup time, a startup probe may not be needed. For slow-starting applications, it avoids setting a very large `initialDelaySeconds` for liveness and readiness.

## 4. Readiness Probe: Confirming Ability to Receive Traffic

`readinessProbe` determines whether a container is ready to serve at the current moment. If readiness fails, the container continues running; kubelet marks the container unready and the Pod may transition its `Ready` condition to false.

For a Service selecting Pods via a selector, the EndpointSlice controller reflects endpoint status. An unready endpoint is normally not selected for new Service traffic. When readiness succeeds again, the endpoint can rejoin serving.

Readiness is suitable for checking:

- The application has finished loading required configuration and data.
- The worker pool or request-handling component is ready.
- The application is still capable of accepting requests according to defined serving conditions.
- A required dependency is in a state where the application can continue serving safely, if the architecture requires it.

Example:

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
```

Do not mechanically put every external dependency into readiness. If a shared database has a brief outage and all Pods report NotReady at the same time, the Service may be left with no endpoints. In some systems, the application can still serve cache reads or return controlled errors when the database is temporarily unreachable. Readiness must reflect actual serving capability and application policy, not just the state of every dependent service.

Readiness is also not a load-based load-balancing tool. It answers whether a Pod is eligible to receive traffic, not which Pod is least loaded. Request distribution is still handled by the Service dataplane or proxy/gateway.

## 5. Liveness Probe: Detecting a Process That Needs Restarting

`livenessProbe` helps kubelet detect situations where a process still exists but is no longer functioning properly and is unlikely to recover on its own. When liveness fails consecutively up to `failureThreshold`, kubelet terminates the container; the container runtime restarts it according to the Pod's `restartPolicy`.

Liveness is suitable for detecting failures such as:

- A deadlock causing the event loop or main worker to stop making progress.
- A process stuck in an internal state from which it cannot self-recover.
- A core application component stopping when restarting is the designed recovery method.

Example:

```yaml
livenessProbe:
  httpGet:
    path: /healthz
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Liveness must check the internal health of the process and respond quickly. If a liveness endpoint checks a database, cache, or external API, a dependency outage can cause all containers to be restarted simultaneously. This creates extra connections, startup load, and pressure on the already failing dependency, leading to a worse recovery loop.

Do not use liveness to check whether a Pod should receive traffic. If the application is still running but temporarily overloaded or not yet ready, readiness is the more appropriate signal. Restarting a container is a heavy action that can lose in-memory state and disrupt in-flight requests.

## 6. Probe Types and How to Choose

Kubernetes supports several ways to execute probes:

| Type | Check mechanism | When appropriate | Limitations |
|---|---|---|---|
| HTTP GET | Sends an HTTP request to a path and port; response codes 200–399 are considered successful | Web/API with a dedicated health endpoint | Endpoint must reflect actual conditions; should not return success merely because the socket is open |
| TCP socket | Attempts to open a TCP connection to a port | TCP services without an HTTP health endpoint | Only proves a connection can be established, not that business logic is working properly |
| Exec | Runs a command inside the container; exit code 0 is success | Applications with an appropriate local check command | Spawns a child process, consumes resources, and depends on tools in the image |
| gRPC | Calls the gRPC Health Checking Protocol on the declared port | gRPC services implementing the standard health service | Server must support the protocol; built-in probe does not provide custom TLS or authentication |

### HTTP probe

HTTP probes are usually well suited for web applications. Separate endpoints should be provided for startup, readiness, and liveness if they represent different conditions. Endpoints must return quickly, enforce timeouts, and avoid executing heavy queries on every call.

### TCP probe

TCP probes are useful for databases or services without an HTTP health endpoint. However, an open port only proves a process is listening; it does not confirm the application has loaded its schema, can process queries, or has sufficient resources.

### Exec probe

Exec probes run a command inside the container. The command must be present in the image and return accurate exit codes. Avoid heavy scripts, complex network queries, or spawning many child processes on a short period.

### gRPC probe

With gRPC, the application can implement the health checking service per the protocol. The probe can specify a service name to distinguish the health of logical services. Check Kubernetes version compatibility and the application's implementation.

## 7. Timing Parameters and Thresholds

Probes have several parameters that directly affect detection speed and the ability to avoid false positives.

| Parameter | Meaning | Notes |
|---|---|---|
| `initialDelaySeconds` | Wait time before starting the probe | If a startup probe is present, readiness/liveness only start after startup succeeds |
| `periodSeconds` | Interval between probe executions | Too short a period can create unnecessary check load |
| `timeoutSeconds` | Maximum time for a single check | Should be enough for normal latency but not overly long |
| `failureThreshold` | Consecutive failures to consider the probe failed | Higher values increase tolerance for jitter but slow detection |
| `successThreshold` | Consecutive successes to consider the probe successful again | Must be 1 for startup and liveness; readiness can be greater than 1 |
| `terminationGracePeriodSeconds` | Time for the container to terminate after kubelet requests stop, if configured for supported probes | Can adjust termination behavior on liveness/startup failure; verify cluster version |

Common default values are `periodSeconds: 10`, `timeoutSeconds: 1`, `failureThreshold: 3`, `successThreshold: 1`, and `initialDelaySeconds: 0`. Do not copy defaults without examining actual response times and application behavior.

A simple estimate for failure detection time is roughly `periodSeconds × failureThreshold`, plus check duration and probe scheduling delay. This is only an operational estimate; start time, timeout duration, jitter, and container state can cause actual results to vary.

For example, a readiness probe running every 5 seconds with `failureThreshold: 3` typically takes several failed cycles before marking the container NotReady. Setting a 1-second period and threshold of 1 means a brief slowdown can remove the Pod from the Service. Setting a 60-second period means a prolonged outage may be detected too late.

## 8. Combining All Three Probes in a Deployment

A practical configuration often uses a startup probe to protect the startup phase, a readiness probe to control traffic reception, and a liveness probe to detect states requiring a restart.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
```

In this example:

1. Kubelet checks `/startupz` every 5 seconds. With a threshold of 30 failures, the application has roughly 150 seconds to finish starting up according to the probe budget.
2. Once startup succeeds, readiness and liveness begin.
3. `/readyz` determines whether the container is eligible to receive traffic. If it fails, the container keeps running but is not Ready.
4. `/healthz` detects process conditions requiring a restart. If it fails consecutively enough times to reach the threshold, kubelet terminates the container and the runtime restarts it.

The endpoints in the example must be implemented in the application with matching semantics. Do not share a single endpoint that merely returns HTTP 200 for all three probes if they need to detect three different conditions.

## 9. How Are Readiness, Services, and Rollouts Connected?

Readiness is not just display information. It directly affects the set of endpoints a Service can use.

```mermaid
sequenceDiagram
    participant K as Kubelet
    participant P as Pod
    participant E as EndpointSlice controller
    participant D as Service dataplane
    K->>P: Readiness probe
    P-->>K: Success / failure
    K->>P: Update container Ready condition
    P-->>E: Pod status changes via API
    E->>D: Update endpoint conditions
    D->>D: Select Ready endpoints for new connections
```

During a rolling update, the Deployment controller may create new Pods, but should not scale down old Pods too early if the new Pods are not yet Ready. Readiness probes provide the signal for the Deployment to evaluate rollout progress. When a new Pod becomes Ready, the new endpoint joins serving; old Pods are then scaled down according to the update strategy.

If the readiness probe is too loose, faulty Pods may be added to the Service and increase request errors. If it is too strict, healthy Pods may be removed from the Service and rollouts may stall. Test readiness endpoints under startup, high load, intermittent dependency, and graceful shutdown scenarios.

## 10. Designing Good Health Check Endpoints

Health endpoints should have clear semantics, short response times, and minimal system impact.

**Startup endpoint** returns success when the application has finished required initialization steps. It does not necessarily have to prove every optional dependency is ready.

**Readiness endpoint** returns success when the instance can accept requests according to its serving contract. If the application can serve partial functionality when a secondary dependency fails, readiness should not exclude the entire Pod solely because of that dependency.

**Liveness endpoint** should reflect internal health that a restart can fix, such as an event loop making progress or the main worker not being deadlocked. Liveness should not depend on a database or external network service.

Some principles:

- Use separate, understandable endpoints with documented semantics.
- Do not run heavy database queries or call multiple external APIs on every probe.
- Set timeouts larger than normal latency yet small enough to detect hangs.
- Account for total load generated by hundreds of Pods probing simultaneously.
- Return meaningful errors and log on the application side when health conditions change.
- Do not include secrets or sensitive internal details in health endpoint responses.
- Do not use probes as a substitute for monitoring, alerting, tracing, or external synthetic tests.

Health probes answer local questions from kubelet's perspective. Monitoring and synthetic tests are needed to check user experience, request flows through gateways, DNS, dependencies, and business behavior.

## 11. Graceful Shutdown and Probes During Pod Termination

When a Deployment replaces a Pod or a node drains, the Pod enters termination. Kubernetes updates endpoint status so new traffic stops being sent to the terminating Pod according to the cluster's update mechanism and timing. The container receives a stop signal, typically `SIGTERM`, and has a grace period to finish work before being forcefully terminated.

The application should:

1. Stop accepting new requests when shutdown begins.
2. Finish or gracefully cancel in-flight requests.
3. Close connections and flush necessary data.
4. Exit before `terminationGracePeriodSeconds` expires.

Readiness can be used to signal that the instance is no longer accepting traffic before the process exits. However, do not rely on a single probe cycle to guarantee the entire network has updated immediately; graceful shutdown and drain timing appropriate for the gateway/load balancer are needed.

Liveness probes should not continue forcing restarts of a container that is cleanly shutting down. Lifecycle, probe, and grace period design must coordinate to avoid killing the process while it is finishing requests or writing data.

## 12. Diagnosing Common Scenarios

| Symptom | Possible meaning | What to check |
|---|---|---|
| Pod `Running` but `0/1 Ready` | Container is running but readiness is not met or Pod readiness gate is not satisfied | `describe pod`, readiness probe, readiness gates, and logs |
| `Startup probe failed` | Application did not finish startup within budget or startup endpoint errored | Startup time, logs, config, and required dependencies |
| `Readiness probe failed` | Instance is not eligible to receive traffic | Endpoint/path/port, load, dependencies, and readiness semantics |
| `Liveness probe failed` | Probe believes the container needs a restart | Logs, thread/event loop, timeout, CPU throttling, and liveness endpoint |
| Container restarts continuously | Startup/liveness failure, application exiting, or OOMKilled | Restart count, exit code, `--previous` logs, and Events |
| Pod Ready but requests still fail | Probe is too shallow or error is in business logic/gateway | Request logs, dependencies, ingress/gateway, and synthetic tests |
| Rollout stuck in `Progressing` | New Pod is not Ready or startup takes longer than expected | Deployment conditions, ReplicaSet, Pod events, and probe settings |
| All replicas NotReady simultaneously | Shared dependency outage or probe overly dependent on external services | Readiness design, dependency health, and endpoint list |

Diagnostic commands:

```bash
kubectl get pods -l app=catalog
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o yaml
kubectl logs <pod-name> -c catalog
kubectl logs <pod-name> -c catalog --previous
kubectl get events --sort-by=.lastTimestamp
kubectl rollout status deployment/catalog
kubectl get endpointslice -l kubernetes.io/service-name=catalog
```

`kubectl describe pod` usually displays Events such as `Unhealthy`, `Killing`, or the reason for container restarts. `--previous` is useful when the current container has restarted and logs from the previous run are still retained by the runtime. Check `lastState`, exit code, restart count, and probe timings to distinguish application bugs from overly sensitive probe configurations.

## 13. Common Probe Configuration Mistakes

**Using liveness to check a database.** When the database loses connectivity, every Pod may be restarted simultaneously. Separate internal health from serving capability and handle dependencies in application design.

**Not using a startup probe for slow-starting applications.** Liveness starting too early can repeatedly restart the application before startup finishes. Use a startup probe with a time budget based on actual measurements.

**Readiness always returning success as soon as the port opens.** The Pod may receive traffic before configuration is loaded or workers are ready. The readiness endpoint must reflect true request-handling capability.

**Timeout too short.** Probes may fail due to CPU throttling or brief latency, causing Pods to be removed or restarted unnecessarily. Measure p95/p99 response times and set timeouts with headroom.

**Probes too heavy or too frequent.** An endpoint querying the database repeatedly can generate self-inflicted load and weaken the system during an incident. Keep checks small, local, and fast.

**Using the same endpoint for every purpose.** Startup, readiness, and liveness have different meanings. If endpoints do not differentiate them, Kubernetes cannot make the right decision for each phase.

**Ignoring readiness gates or sidecars.** A Pod may not be Ready even though the application container is Ready because another container or custom readiness condition is unmet. Inspect all Pod conditions and container statuses.

## 14. Operational Principles

- **Separate the three questions:** startup confirms startup completion, readiness confirms ability to receive traffic, and liveness confirms whether a restart is needed.
- **Use startup probes for long startups:** avoid false liveness conclusions during startup.
- **Readiness reflects serving capability:** use this signal to control endpoints and rollout progress.
- **Liveness only checks failures recoverable by restart:** avoid external service dependencies or heavy business checks.
- **Choose timeouts and thresholds from data:** balance detection speed against false positives.
- **Coordinate with Services and shutdown:** ensure Pods only receive traffic when ready and terminate gracefully.
- **Monitor status alongside logs:** check Pod conditions, container states, restart counts, Events, and EndpointSlices.
- **Use monitoring for a system-wide view:** probes do not replace observing requests, latency, error rates, and user experience.

A living process only tells you that the container has not exited. An application ready to serve must pass readiness conditions; a slow-starting application needs protection via a startup probe; and a stuck process should only be restarted when liveness confirms a failure recoverable by restarting. When all three signals are designed for their intended purpose, Kubernetes can orchestrate endpoints, rollouts, and self-healing without causing unnecessary disruption.
