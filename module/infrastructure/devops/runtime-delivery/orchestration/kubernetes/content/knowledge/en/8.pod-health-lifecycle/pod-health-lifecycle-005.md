# Liveness Probes and the Impact of Container Restarts

A process may **still exist while no longer performing useful work**: deadlocked, stuck in an infinite loop, stopped answering requests, or unable to progress after an internal fault. Kubernetes provides a **liveness probe** so the kubelet on a node can detect when a container needs to be restarted. Once the probe fails the configured number of times, the kubelet requests stopping the container; whether it starts again follows the Pod's restart policy.

However, restarting is not a cure-all. An overly sensitive liveness probe can repeatedly kill an application during slow startup or heavy load, shrinking the pool of ready Pods, dropping in-flight requests, and trapping the system in a restart loop. Understanding **which conditions warrant a restart**, **what the kubelet executes**, and **how applications must prepare** is fundamental to safe operations.

Within the **Health and Lifecycle** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, this lesson connects probes to Pods, Deployments, Services, networking, scheduling, monitoring, and cluster troubleshooting under the **desired state** principle.

After this lesson, you will be able to:

- Explain the differences among `livenessProbe`, `readinessProbe`, and `startupProbe`.
- Configure liveness with HTTP, TCP, exec, or gRPC according to application capabilities.
- Explain `failureThreshold`, `periodSeconds`, and `timeoutSeconds` mechanics and how thresholds affect behavior.
- Analyze the consequences of a restart on PIDs, memory, connections, requests, ephemeral data, and Pod/Service status.
- Distinguish liveness failures from OOMKilled, startup errors, image pulls, and scheduling via Events, logs, and `restartCount`.
- Practice observing a healthy Pod alongside a Pod with a misconfigured liveness probe in a dedicated test namespace.

## 1. Why Can a Running Container Still Be Unhealthy?

Process liveness and serving ability are two different concepts:

| Scenario | Process Still Running? | Able to Serve Usefully? | Is Liveness the Right Choice? |
| --- | --- | --- | --- |
| API processing requests normally | Yes | Yes | Probe should return success |
| API responding slowly due to traffic spike, yet will recover | Yes | Possibly slow | Avoid thresholds that trigger cascading restarts |
| Worker threads permanently deadlocked | Yes | No | Liveness failure can trigger recovery |
| Unable to reach database for a few seconds | Yes | Temporarily unready | Should usually be reflected in readiness; avoid direct DB dependency in liveness |
| App starting up, warming cache/migrations slowly | Yes | Not yet | Use a startup probe or suitable buffer |
| Main process exited due to error | No | No | Kubelet detects process exit; liveness not needed to notice |
| Container ran out of memory and was OOMKilled | Yes before kill | No after kill | Address memory usage/limits, not just liveness thresholds |

**A liveness probe** answers a narrow question: **"Does this container need to be restarted to have a chance to recover?"** Do not turn it into a check across every downstream dependency.

For instance, if liveness on every payment Pod requires a database response, one database hiccup can cause **every payment Pod to restart at once**. Pods lose local caches, drop connections, and restart together, amplifying the outage. When an app can reconnect on its own, readiness should reflect temporary unavailability while liveness continues reporting the process is alive.

## 2. Comparing Liveness, Readiness, and Startup Probes

All three probes are executed on the node by the **kubelet**, yet their outcomes drive different actions.

| Probe | Question | On Consecutive Failures | Direct Impact |
| --- | --- | --- | --- |
| **Liveness** | Is the process healthy enough to keep running on its own? | Kubelet restarts the container per Pod policy and mechanisms | May cut requests, lose in-process state, increment `restartCount` |
| **Readiness** | Can the container accept traffic right now? | Container marked NotReady; for normal Services, endpoint is excluded from serving | Does not by itself trigger container restart |
| **Startup** | Has the application finished its startup phase? | Kubelet restarts the container if startup threshold is exceeded | While startup has not passed, liveness and readiness do not run normally |

### 2.1. Milestones in the Startup Lifecycle

```mermaid
flowchart TD
    A["Pod assigned to node"] --> B["Kubelet starts container"]
    B --> C{"Has startupProbe?"}
    C -- "Yes" --> D["Run startup check"]
    D -- "Not yet passing, retries left" --> D
    D -- "Failed past threshold" --> R["Stop/restart container per policy"]
    D -- "Succeeded" --> E["Enable liveness and readiness"]
    C -- "No" --> E
    E --> F{"Liveness succeeded?"}
    F -- "No, reached failureThreshold" --> R
    F -- "Yes" --> G["Container continues running"]
    G --> H{"Readiness succeeded?"}
    H -- "Yes" --> I["Pod can become Ready when other conditions pass"]
    H -- "No" --> J["NotReady, does not auto-restart"]
    I --> E
    J --> E
    R --> B
```

This is a conceptual diagram, not a synchronous execution schedule: probes run on independent periods, and admitting Pods to Service endpoints flows through controllers and the dataplane. Exact event ordering can vary.

**Having no probe** does not mean Kubernetes knows your app is healthy. If a container stays running without a readiness probe, the kubelet typically treats it as Ready right after starting; the Service can then send traffic even if the app cannot handle requests yet.

### 2.2. When Should You Combine All Three?

Suppose an API needs ~90 seconds to load models/configuration and occasionally suffers unrecoverable hangs during long runs:

1. **Startup probe** grants a realistic startup budget so liveness does not kill the app prematurely.
2. **Readiness probe** tests request readiness: while unready, standard Service routing withholds new requests.
3. **Liveness probe** tests a lightweight, local indicator of process deadlock, triggering restarts only when restarting can resolve the issue.

Multiple probes can share one health endpoint path **only when the semantics truly match**. In production apps, many teams separate paths such as `/health/live` and `/health/ready` so liveness never depends on things only readiness cares about.

## 3. How Does the Kubelet Perform Liveness Checks?

Kubernetes supports these common mechanisms under `containers[].livenessProbe`:

| Mechanism | What Does Kubelet Check? | Best Suited For | Common Design Mistakes |
| --- | --- | --- | --- |
| `httpGet` | Sends HTTP request to Pod IP, configured port/path; HTTP 2xx–3xx counts as success | HTTP/HTTPS services with lightweight endpoints | Endpoint checks external database or requires user auth |
| `tcpSocket` | Attempts TCP connection to Pod IP and port | TCP servers without an HTTP health endpoint | Port stays open while app logic is deadlocked |
| `exec` | Runs command inside container; exit code 0 means success | Internal processes with a fast local check command | Command relies on a shell missing from image or consumes high CPU |
| `grpc` | Calls gRPC Health Checking protocol on numeric Pod port | gRPC servers implementing standard health service | Confused with plain HTTP/2 or gRPC server lacks health service |

### 3.1. HTTP Liveness

```yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
    scheme: HTTP
  initialDelaySeconds: 10
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

The kubelet connects to the Pod IP on port 8080, requests `/health/live`, and evaluates the response. HTTP 200 succeeds; 503 typically fails. Codes in the 3xx range also count as success for HTTP probes under Kubernetes rules; if the app redirects to a login page, probe results may not reflect your intent. HTTP probes **do not traverse a Kubernetes Service** to pick another Pod.

Avoid requiring end-user auth tokens on `/health/live` when the kubelet has no clean way to supply them. Custom headers can be added via `httpHeaders`, but avoid placing sensitive credentials in manifests if safer alternatives exist. Liveness endpoints should generally stay focused on local process state.

### 3.2. TCP Liveness

```yaml
livenessProbe:
  tcpSocket:
    port: 6379
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

If the kubelet opens a TCP connection, the check passes. Yet a port in `LISTEN` state **does not prove the application can process useful requests**. TCP probes fit workloads lacking HTTP health endpoints, provided you understand the signal's limits.

### 3.3. Exec Liveness

```yaml
livenessProbe:
  exec:
    command:
      - /usr/local/bin/check-health
      - --mode
      - liveness
  periodSeconds: 15
  timeoutSeconds: 3
```

The binary must exist inside the container and exit 0 on success; non-zero exits fail. Kubernetes does not automatically wrap commands in a shell; if you specify `command: ["/bin/sh", "-c", "..."]`, the image must contain a shell. Heavy commands, large disk reads, or external service calls waste resources and cause false failures under load.

### 3.4. gRPC Liveness

```yaml
livenessProbe:
  grpc:
    port: 50051
    service: liveness
  periodSeconds: 10
  timeoutSeconds: 2
```

The server must implement the **gRPC Health Checking Protocol**; simply running a gRPC server does not make health probes work. `service` names the specific health check target if supported, not a URL path. gRPC probes require a **numeric port** rather than a named port, and built-in probes do not support custom hostnames or full gRPC client TLS auth parameters. Where TLS or special checks are needed, design the health endpoint and verify cluster support.

## 4. Understanding Timing Parameters and Failure Thresholds

A `livenessProbe` commonly includes:

| Field | Typical Default | Meaning |
| --- | --- | --- |
| `initialDelaySeconds` | 0 | Wait time after container start before first liveness check, when no startup probe delays it |
| `periodSeconds` | 10 | Scheduled interval between probe checks |
| `timeoutSeconds` | 1 | Maximum duration for one probe attempt to succeed |
| `failureThreshold` | 3 | Consecutive failures before declaring a liveness failure |
| `successThreshold` | 1 | Consecutive successes required; **liveness and startup require value 1** |
| `terminationGracePeriodSeconds` | Inherited from Pod if unset on probe | Grace period when kubelet stops the container due to probe failure (where supported) |

Example:

```yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
  initialDelaySeconds: 20
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Suppose the container starts at `t=0`; checks may occur **roughly** starting at `t=20s` and every `10s` afterward. If the first three checks fail consecutively, the kubelet may decide to restart around `t=40s`, followed by container termination time and backoff. **Do not treat this math as an exact second-by-second schedule**: real timing depends on probe duration, kubelet loops, node latency, and scheduling order.

### 4.1. Sizing Startup Budgets for Slow-Starting Apps

Suppose an app can take up to nearly 150 seconds to load initial data. An illustrative config:

```yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
readinessProbe:
  httpGet:
    path: /health/ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
```

With `startupProbe`, maximum startup wait is commonly **estimated** as `failureThreshold × periodSeconds = 36 × 5 = 180 seconds` before being deemed continuously failing. This estimate helps set a time budget, though exact restart moments are not strictly guaranteed. While the startup probe has not passed, liveness/readiness do not run normally; once startup passes, liveness takes over long-term monitoring.

**Do not simply set a huge `initialDelaySeconds` to hide erratic startup times.** A startup probe explicitly models the startup phase, completes early when ready, and hands off cleanly to liveness/readiness.

### 4.2. Picking Thresholds From Real Measurements

Measure:

- Startup duration `p50/p95/p99` under normal and high node load.
- Health endpoint latency during GC pauses, slow I/O, or CPU throttling.
- Time the application needs to recover from temporary disconnects or congestion.
- Blast radius of a restart: losing caches, dropping transactions, or restarting a stateless worker.

Setting `timeoutSeconds` too low, `periodSeconds` too short, or `failureThreshold` too small can cause timeouts under high load and trigger mass restarts. Setting thresholds too high slows detection of genuine deadlocks. Balance **time to detect failures** against **risk of false restarts** quantitatively.

## 5. What Does the Kubelet Do When Liveness Fails?

Main sequence:

1. Kubelet runs the probe per configuration and records pass/fail.
2. Once consecutive failures reach `failureThreshold`, the kubelet marks the container **not live** and requests its termination.
3. If `preStop` is configured and applicable, the kubelet executes the hook during termination. The runtime sends a stop signal to the container's main process and waits for the grace period; if it does not exit in time, it may be force-killed.
4. Kubelet may start a **new container in the same Pod** depending on `restartPolicy`. If failures repeat, the kubelet increases wait times via exponential backoff.
5. Kubelet updates `containerStatuses` and Events via the API server; operators observe rising `restartCount` and container `Last State`.

```mermaid
sequenceDiagram
    participant APP as Container app
    participant K as Kubelet
    participant CRI as Container runtime
    participant API as Kubernetes API
    K->>APP: Liveness probe
    APP-->>K: Fail or timeout
    K->>APP: Next probe
    APP-->>K: Fail past threshold
    K->>CRI: Request container termination
    CRI-->>APP: Termination signal/grace period
    CRI-->>K: Old container exits
    K->>CRI: Start new container (if restartPolicy permits)
    CRI-->>K: New container status
    K->>API: Events / containerStatuses / restartCount
```

Arrows depict the logical model. Internal operations across kubelet, runtime, and network plugins vary by cluster; not every restart completes instantaneously after a probe fails.

### 5.1. Restarting a Container Is Not Creating a New Pod

When liveness restarts a container:

- **The Pod object usually keeps its name, UID, namespace, and node**, because the container is recreated inside the existing Pod. The container's `restartCount` increments.
- **The old process PID and memory disappear.** Open TCP connections, in-flight requests, in-process caches, and RAM-only work can be dropped or lost.
- **Other containers in the same Pod do not necessarily restart** when only one container fails liveness. However, sidecars and the app may feel indirect effects on shared connections, files, or resources.
- **Pod-mounted volumes** behave differently from the container writable layer: data on appropriate volumes can survive a container restart. Do not assume all files are durable; `emptyDir` is bound to the Pod lifecycle, while PVCs depend on storage backends and settings.
- **Pod IP usually stays the same when only an app container restarts inside the same sandbox**, yet never program against that assumption; if the Pod sandbox is recreated or the Pod is replaced, the IP can change.

When a **Pod is deleted or a node fails**, controllers such as ReplicaSet/Deployment create a **new Pod** with a different UID, potentially on another node. That differs from an in-place container restart. Distinguish them when reading dashboards and logs.

### 5.2. RestartPolicy and CrashLoopBackOff

A Pod's `restartPolicy` can be `Always`, `OnFailure`, or `Never`. Long-running Pods managed by **Deployments** use `Always`; the kubelet tries to restart stopped containers, including those killed by liveness failures. For Jobs or other Pods, restarts depend on the policy and how the container exited.

`CrashLoopBackOff` is **not a value of `Pod.status.phase`**. It is a waiting reason/status typically shown in the `STATUS` column of `kubectl get pods` when a container keeps restarting and the kubelet waits before retrying. Inspect `Last State` and Events to identify the actual cause: liveness failure, non-zero exit code, OOMKilled, or something else.

Do not assume a `Running` Pod has never restarted: it may be running a fresh container after dozens of restarts. Check **`RESTARTS`**, `restartCount`, Events, and previous logs.

### 5.3. How Restart Loops Affect Deployments and Services

Suppose a Deployment has three Pods, each taking 1/3 of traffic. When one Pod suffers a liveness failure:

1. That container terminates and becomes temporarily unavailable, reducing effective capacity.
2. Readiness and endpoint conditions control whether the Service keeps selecting the Pod; EndpointSlice/dataplane updates happen asynchronously.
3. In-flight requests may fail; clients/gateways may need to retry if operations are safe to retry.
4. The container starts again, re-initializes dependencies/caches, passes startup if present, and returns to Ready before taking normal traffic.

If **all replicas** share a liveness check tied to a failing external service, they can all restart around the same time. This breaks availability even when the Deployment maintains `replicas: 3`. Declared replicas **do not guarantee** Ready replicas.

## 6. Designing Semantically Sound Liveness Endpoints

A good liveness endpoint is **fast, stable, local, and reflects failures that a restart can fix**.

| Design Question | Recommendation |
| --- | --- |
| What should the response rely on? | Internal heartbeats, event-loop/worker progress, or deadlock indicators updated by the app |
| Should it call external databases/brokers? | Generally avoid: external outages cause cluster-wide restarts; reflect traffic readiness in readiness instead |
| What if the server is busy yet still processing? | Avoid failing due to temporary load spikes; measure latency and tune timeouts |
| Can the endpoint have side effects? | Keep it idempotent; never create transactions or write data on each probe |
| Should it require end-user authentication? | Design kubelet access per security policy; avoid putting Secrets in URLs/logs |
| Can startup occasionally take longer? | Combine with a startup probe to avoid killing the app before initialization finishes |
| Does the app shut down safely? | Handle SIGTERM/graceful shutdown, finish in-flight requests/jobs, flush needed state |

**Logical example:** an HTTP server runs an internal watchdog updating a timestamp whenever the main work loop progresses. `/health/live` returns 200 while progress stays within bounds; if the main worker deadlocks for too long, it returns 500 so the kubelet restarts it. Meanwhile, `/health/ready` checks current ability to accept requests, such as initialization status and serving health. Heavy dependencies should stay out of `/health/live`.

Liveness does not replace service-quality monitoring: **returning 200 does not prove low latency, valid data, or zero business errors**. Pair it with metrics, logs, traces, alerts, and end-to-end tests.

## 7. Hands-On Lab: Comparing a Healthy Pod and a Pod Restarting From Bad Liveness

Practice on a cluster with `kubectl`, permissions to create namespaces/Pods in a training environment, and worker nodes able to pull public nginx images. Never run broken probe examples against production workloads. This exercise creates two standalone Pods in namespace `liveness-lab`.

### 7.1. Create an Isolated Namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace liveness-lab
kubectl auth can-i create pods -n liveness-lab
```

If `liveness-lab` already exists or belongs to someone else, pick your own authorized namespace name and substitute it consistently below. Do not delete resources outside the lab's scope.

### 7.2. Create Manifest `liveness-lab.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-healthy
  labels:
    app: liveness-lab
    case: healthy
spec:
  containers:
    - name: nginx
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
      startupProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
        failureThreshold: 12
      livenessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
---
apiVersion: v1
kind: Pod
metadata:
  name: web-unhealthy
  labels:
    app: liveness-lab
    case: unhealthy
spec:
  containers:
    - name: nginx
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
      startupProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
        failureThreshold: 12
      livenessProbe:
        httpGet:
          path: /missing-liveness-endpoint
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 3
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
```

The first Pod hits `/`, which default nginx serves with 200. The second intentionally points `livenessProbe` at a non-existent path so default nginx returns 404, while `readinessProbe` still uses `/`. **This is an intentionally broken config for the lab namespace only**.

When `web-unhealthy` starts:

- Startup probe generally passes on `/`.
- Readiness may briefly succeed.
- Liveness hits `/missing-liveness-endpoint`, gets 404 three times in a row, and triggers a restart.
- Left running, the container restarts repeatedly, `restartCount` climbs, and `CrashLoopBackOff` can appear.

Note that repeated restarts **do not prove nginx itself is broken**; they are the result of a bad probe path.

### 7.3. Apply and Observe

```bash
# Validate schema/admission on the server without persisting
kubectl -n liveness-lab apply --dry-run=server -f liveness-lab.yaml

# Create both Pods
kubectl -n liveness-lab apply -f liveness-lab.yaml

# Observe differences in READY, STATUS, and RESTARTS
kubectl -n liveness-lab get pods -o wide

# Watch status continuously; press Ctrl+C to stop
kubectl -n liveness-lab get pods -w
```

No single fixed line of output is guaranteed; image pull speed, scheduling, probe intervals, and backoff depend on the environment. **What to look for:** `web-healthy` stays at stable `RESTARTS` (usually 0), while `web-unhealthy` climbs in `RESTARTS` with Events recording liveness failures.

### 7.4. Inspect Evidence for the Restart Cause

```bash
# View Pod Events and container status
kubectl -n liveness-lab describe pod web-unhealthy

# Inspect restartCount, current state, and previous termination state
kubectl -n liveness-lab get pod web-unhealthy \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{"\n"}{.state}{"\n"}{.lastState}{"\n"}{end}'

# View namespace events sorted chronologically
kubectl -n liveness-lab get events \
  --sort-by=.metadata.creationTimestamp

# Inspect current and previous container logs if available
kubectl -n liveness-lab logs web-unhealthy -c nginx
kubectl -n liveness-lab logs web-unhealthy -c nginx --previous
```

In `describe pod`, look for events resembling `Liveness probe failed: HTTP probe failed with statuscode: 404` and `Container nginx failed liveness probe, will be restarted`. Exact wording varies by kubelet version. `--previous` holds logs only if the container has already restarted and the runtime retains logs.

For nginx, logs may show requests to the probed path returning 404; never guess the cause from exit code alone. `Exit Code` reflects how the runtime terminated the container; combine **Events and Last State** to reach a conclusion.

### 7.5. Fix Liveness and Confirm Restarts Stop

**Existing Pods do not allow freely updating `livenessProbe` in place across all operations**; for this lab, the clear fix is updating the path in `liveness-lab.yaml` from:

```yaml
livenessProbe:
  httpGet:
    path: /missing-liveness-endpoint
    port: http
```

to:

```yaml
livenessProbe:
  httpGet:
    path: /
    port: http
```

Then delete **only the broken lab Pod** and reapply the manifest:

```bash
kubectl -n liveness-lab delete pod web-unhealthy
kubectl -n liveness-lab apply -f liveness-lab.yaml
kubectl -n liveness-lab get pods -w
```

On the new Pod, `restartCount` starts fresh; therefore **do not interpret the counter returning to 0 as the old Pod recovering**. Production systems usually run via **Deployments**, where you edit `spec.template.spec.containers[].livenessProbe` and perform a controlled rollout instead of deleting Pods manually.

### 7.6. Cleanup

```bash
kubectl -n liveness-lab delete -f liveness-lab.yaml
```

Delete the namespace only if **you created it specifically for this exercise** and verified no other resources/data exist there:

```bash
kubectl delete namespace liveness-lab
```

## 8. Impact of Restarts on Data and Availability

A liveness failure is a runtime change, yet its effects ripple out to users and other components.

| Component | Impact of Restart | Design Mitigation |
| --- | --- | --- |
| In-flight HTTP requests | May be severed mid-flight, returning errors/timeouts | Graceful shutdown, readiness withholding new requests, sensible timeouts/retries |
| Long-lived TCP/WebSocket/gRPC connections | Dropped; clients must reconnect | Reconnect backoff, resume or checkpointing if protocol supports |
| In-RAM state | Lost along with the process | Store critical state in durable systems; keep services stateless where appropriate |
| Jobs or queue consumers | May be killed mid-processing | Idempotency, ack after durable completion, retries, deduplication |
| Local caches | Process cache wiped; longer warm-up | Capacity headroom, tailored startup/readiness |
| Files in container writable layer | Not preserved when a new container starts | Use volumes/PVCs when needed; understand `emptyDir` lifecycle |
| Other Pods | Higher load when one Pod loses capacity | Multiple replicas, node distribution, autoscaling/capacity, traffic monitoring |
| Observability metrics | `restartCount` rises; process uptime resets | Track container ID, Pod UID, Events, and historical logs |

### 8.1. Graceful Shutdown Does Not Guarantee Zero Dropped Requests

When a container terminates, the kubelet and runtime run container termination with a **grace period**. Apps should catch stop signals, refuse new work, finish in-flight work where possible, and close connections cleanly. However:

- If the process ignores stop signals, it can be force-killed when the grace period expires.
- Network endpoints and dataplanes take time to converge; requests may still arrive at a stopping Pod during transition.
- Tasks longer than the grace period get interrupted; use checkpoints or retry/idempotency mechanisms.

For example, a Pod template may set:

```yaml
spec:
  terminationGracePeriodSeconds: 40
  containers:
    - name: app
      image: registry.example.com/example/app:1.0
      livenessProbe:
        httpGet:
          path: /health/live
          port: 8080
        periodSeconds: 10
        failureThreshold: 3
```

This is a **Pod spec snippet** with a hypothetical image. `terminationGracePeriodSeconds` caps the Pod's normal termination window. Some versions support probe-specific grace periods; check your target cluster's API/schema. Setting grace periods too long can also slow recovery if a process is genuinely deadlocked.

### 8.2. Liveness and Rolling Updates

In Deployments, image/template updates require new Pods to reach Ready for safe rollouts respecting `maxSurge`, `maxUnavailable`, and related settings. If liveness is configured too aggressively:

1. New Pods start and get killed before becoming ready.
2. The Deployment falls short of desired Available replicas.
3. Rollouts stall, hit `progressDeadlineSeconds`, or report `ProgressDeadlineExceeded`.
4. Simply raising replica counts without fixing the probe creates even more restarting containers and extra cluster load.

Inspect events at the **Deployment, ReplicaSet, and Pod** levels rather than watching `kubectl rollout status` alone.

## 9. Distinguishing Liveness Restarts From Other Causes

| Symptom | Typical Evidence | Reasonable Conclusion |
| --- | --- | --- |
| Liveness endpoint returns 500/404/timeout repeatedly | `Unhealthy`, `Killing` from liveness in `kubectl describe pod` | Check endpoint, port, thresholds, load, and health logic |
| `CrashLoopBackOff` with no liveness failure events | `Last State: Terminated`, non-zero exit code, error logs | Process likely crashing from command/config/bug |
| `Last State: OOMKilled` | Exit reason `OOMKilled`, memory limit/usage | Inspect app, memory limits/requests, memory leaks |
| `ImagePullBackOff` | Image pull/registry/auth/TLS Events | Container hasn't started; liveness is not the cause |
| Pod `Pending` with `FailedScheduling` | Resource/taint/affinity/volume Events | Scheduler hasn't placed Pod; hasn't reached liveness yet |
| Pod `Running` yet `READY 0/1` without restarts | Readiness failing, liveness succeeding | Not serving traffic; check readiness/app dependencies |
| Restarts spike after rollout | New Pods have changed image/config/probes or startup time | Compare revisions, startup duration, and probe thresholds |
| Multiple Pods restart simultaneously | Events show shared dependency timeouts or cluster resource pressure | Look for common cause instead of treating each Pod independently |

### 9.1. Ordered Debugging Commands

```bash
# Verify cluster and namespace before inspecting
kubectl config current-context
kubectl -n liveness-lab get pods -o wide

# Read events for a specific Pod
kubectl -n liveness-lab describe pod web-unhealthy
kubectl -n liveness-lab get events \
  --sort-by=.metadata.creationTimestamp

# Inspect probe config and status via JSONPath
kubectl -n liveness-lab get pod web-unhealthy \
  -o jsonpath='{.spec.containers[0].livenessProbe}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}{.status.containerStatuses[0].lastState}{"\n"}'

# Current and previous logs, if retained by runtime
kubectl -n liveness-lab logs web-unhealthy -c nginx
kubectl -n liveness-lab logs web-unhealthy -c nginx --previous
```

For real Deployments, add:

```bash
# Replace <namespace> and <deployment-name> with actual values
kubectl -n <namespace> describe deployment <deployment-name>
kubectl -n <namespace> get replicasets
kubectl -n <namespace> rollout status deployment/<deployment-name>
```

Angle-bracketed names are **placeholders**; do not run them literally in the shell. To view live metrics if Metrics Server or a compatible pipeline is present:

```bash
kubectl -n liveness-lab top pod
```

`kubectl top` gives only a point-in-time snapshot, not historical dashboards. When investigating intermittent restarts, combine time-series metrics, app logs, kubelet/CRI logs (if permitted), actual manifests, and rollout events.

### 9.2. Three Diagnostic Scenarios

**Scenario A — Container restarts every few dozen seconds.** Events log HTTP liveness returning 404, yet the app serves 200 on `/`. Direct cause is **wrong probe path**. Update the path to the real health endpoint, roll out new Pods, and watch `restartCount` and Ready Pods.

**Scenario B — After a database glitch, every API Pod restarts.** If liveness queries the database and treats unreachable DB as "dead", one dependency blip causes cascading restarts. When the app can auto-reconnect, move dependency checks to readiness or proper recovery handling and keep liveness scoped to the local process. Then simulate DB loss in a test environment.

**Scenario C — New Pods restart before finishing startup.** Normal startup takes 90–120 seconds, while liveness begins after 10 seconds and fails three times every 10 seconds. Pods get restarted before finishing initialization. Add a startup probe with a sufficient budget and measure actual startup times; do not try fixing this by merely increasing `replicas`.

## 10. Operational Checklist Before Enabling Liveness in Production

1. **Confirm restartable symptoms:** target deadlocks, unrecoverable hangs, or local faults that restarting fixes.
2. **Keep endpoints lightweight and independent:** avoid heavy I/O, direct external database calls, and recoverable load conditions.
3. **Separate probe roles:** readiness controls traffic intake; startup protects initialization; liveness triggers restarts.
4. **Measure thresholds realistically:** collect startup durations and endpoint latency under high load to size `periodSeconds`/`timeoutSeconds`/`failureThreshold`.
5. **Prepare termination handling:** handle stop signals, in-flight requests, job retries, and idempotency rather than guessing grace periods.
6. **Provision replica and capacity headroom:** factor in restart time, warm-up, and node capacity; probe failures can drop Ready endpoints simultaneously.
7. **Verify rollouts:** test releases in staging, watching `restartCount`, readiness, rollouts, HTTP error rates, and latency.
8. **Restrict access and sensitive data:** health endpoints must never expose credentials or overly detailed internal state to the Internet; apply appropriate network policies.
9. **Retain long-term telemetry:** track restart metrics and alert on abnormal spikes; Kubernetes Events expire quickly, so historical observability is needed for production.
10. **Practice failure drills:** simulate congestion, slow startup, and dependency outages in safe environments to confirm probes recover workloads as intended.

## 11. Self-Check Questions

1. An app still has a live process but is deadlocked. Why can liveness help? When does restarting make things worse?
2. Does a failing readiness probe automatically restart the container? How does it affect the Service?
3. What problem does a startup probe solve that simply raising replica counts cannot?
4. With `periodSeconds: 5` and `failureThreshold: 4`, how is the failure window before kubelet action estimated? Is it an exact wall-clock timer?
5. HTTP liveness repeatedly gets 404 while main traffic gets 200. Where could the fault lie?
6. Does an in-place container restart inside a Pod necessarily create a new Pod object and UID? What state is guaranteed lost when a process exits?
7. Why is `CrashLoopBackOff` insufficient to blame liveness as the root cause?
8. A Pod has `Last State: OOMKilled`. Does raising liveness `failureThreshold` fix the root issue?
9. Why can checking a database inside liveness across all replicas take down an entire Deployment's availability at once?
10. How do you distinguish a container restart from a new Pod created by a Deployment after an old Pod was deleted?
11. What risks arise for WebSockets or queue consumers when the kubelet restarts a container?

**Hints:** (1) Restarting can break deadlocks, yet can also amplify transient faults. (2) No; readiness affects `Ready` and serving endpoints. (3) Blocks liveness/readiness during slow startup until startup succeeds. (4) Estimated around `4 × 5 = 20 seconds` for consecutive failures; actual timing varies with first probe timing and environment. (5) Wrong probe path/port or mismatched endpoint. (6) No; process/PID/RAM and connections are lost while the Pod can keep its UID. (7) CrashLoopBackOff only indicates retries/backoff; check Events, Last State, and logs. (8) No; investigate memory. (9) Shared dependency failure triggers simultaneous restarts. (10) Compare Pod UID/container ID/restartCount and ownerReferences. (11) Dropped connections, unacknowledged work; requires reconnect/retry/idempotency.

**Key takeaway:** **Liveness decides when the kubelet should restart a container, readiness decides traffic eligibility, and startup protects initialization.** Good liveness detects **unrecoverable** process failures, uses thresholds grounded in real data, and works together with shutdown, retries, monitoring, and Deployment rollouts to preserve desired state without causing extra downtime.
