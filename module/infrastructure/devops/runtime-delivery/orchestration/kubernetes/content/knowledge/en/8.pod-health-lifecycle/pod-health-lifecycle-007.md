# Tuning Probe Delays, Periods, Timeouts, and Failure Thresholds in Kubernetes

## Learning Objectives

Kubernetes uses **probes** to inspect container health and decide **when traffic can be routed** or **when a container needs to be restarted**. An overly sensitive probe can pull healthy apps out of Services or restart them continuously. An overly sluggish probe lets failures linger before Kubernetes reacts. Probe timing parameters must therefore be chosen from real application behavior and operational goals.

This lesson belongs to **Health and Lifecycle**, supporting deploying, updating, monitoring, and troubleshooting Pods, Deployments, and Services on a cluster under the desired-state principle. After this lesson, you will be able to:

1. Distinguish **startup**, **readiness**, and **liveness** probes by purpose and failure consequences.
2. Understand the effects, defaults, and constraints of `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `failureThreshold`, and `successThreshold`.
3. Estimate failure detection and recovery windows, and understand why they are **estimates** rather than hard deadlines.
4. Write a Deployment manifest incorporating all three probes without testing unsuitable conditions across every probe type.
5. Inspect Pod conditions, restart counts, Events, logs, and EndpointSlices to tune probes using evidence.
6. Test changes safely in a lab environment and understand impacts on rollouts, Services, autoscaling, and user experience.

## 1. Three Probe Types: All Check Health, Yet Drive Different Actions

| Probe Type | Core Question | When Consecutive Failures Hit Threshold | When Succeeding |
|---|---|---|---|
| **Startup probe** | Has the app **finished starting up** so other checks can begin? | Kubelet treats container as startup-failed and restarts per applicable policy. | Allows liveness and readiness probes to begin running. |
| **Readiness probe** | Should the container **accept new traffic** right now? | Container marked NotReady; Pod may cease being a ready Service endpoint. **Does not auto-restart** the container. | Container qualifies as Ready if other conditions pass too. |
| **Liveness probe** | Is the container still **healthy enough to remain alive**? | Kubelet terminates and restarts the container per restart policy and termination grace period. | No corrective action required. |

In a typical setup, a Deployment creates Pods with `restartPolicy: Always`. When a liveness or startup probe crosses its failure threshold, the kubelet may restart **the container inside the same Pod**, rather than always creating a new Pod object. On readiness failures, the process can continue running with Pod `phase: Running` and `Ready=False`.

~~~mermaid
flowchart TD
    A["Container starts"]
    S{"Has startupProbe?"}
    ST["Run startup check"]
    SR{"Startup succeeded?"}
    F["Reached failureThreshold<br/>kubelet restarts container"]
    LR["Liveness and readiness permitted to run"]
    L{"Liveness passing?"}
    R{"Readiness passing?"}
    READY["Container Ready<br/>Pod eligible for traffic if other conditions pass"]
    NOT["Container NotReady<br/>Service typically excludes from ready endpoints"]
    A --> S
    S -->|"Yes"| ST --> SR
    SR -->|"Not yet, below threshold"| ST
    SR -->|"Exceeded failure threshold"| F --> A
    SR -->|"Yes"| LR
    S -->|"No"| LR
    LR --> L
    LR --> R
    L -->|"Consecutive failures hit threshold"| F
    L -->|"Passing"| LR
    R -->|"Passing enough times"| READY
    R -->|"Failing past threshold"| NOT
    READY --> R
    NOT --> R
~~~

This diagram illustrates core decisions; liveness and readiness are independent checks, and the kubelet does not execute them in a locked lockstep sequence as drawn. When a startup probe is present, the kubelet **does not execute** liveness/readiness until startup succeeds. This fits applications spending significant time loading configs, warming caches, or initializing runtimes.

**Service note:** readiness failure changes traffic eligibility, after which controllers and dataplanes update endpoints. Updates are not strictly instantaneous, and already-established connections may persist. Probes also do not test external traffic paths outside the cluster.

## 2. Five Parameters to Tune

The fields below sit inside each individual probe block, such as a container's `readinessProbe` or `livenessProbe`.

| Field | Meaning | Default | Valid Constraint |
|---|---|---:|---|
| `initialDelaySeconds` | Seconds to wait after the eligible starting point before the first probe | `0` | Integer ≥ 0 |
| `periodSeconds` | Scheduled interval between probe checks | `10` seconds | Integer ≥ 1 |
| `timeoutSeconds` | Max seconds to wait for a single probe response | `1` second | Integer ≥ 1 |
| `failureThreshold` | Consecutive failed probes needed to mark the probe failed | `3` | Integer ≥ 1 |
| `successThreshold` | Consecutive successful probes needed to transition from failed to passing | `1` | Integer ≥ 1; **must be 1 for liveness/startup** |

These settings are configured per probe. Do not place them at `Pod.spec` or `Deployment.spec` expecting them to apply across every container.

Example readiness probe:

~~~yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  initialDelaySeconds: 5
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
~~~

Meaning: after the eligible starting point, the kubelet schedules checks roughly every 5 seconds; an HTTP probe exceeding 2 seconds counts as failed; two consecutive failures mark the container NotReady; recovering Ready from failure requires two consecutive successes.

**Easy-to-miss detail:** while a container is unready, the kubelet may run readiness probes **faster** than `periodSeconds` to mark Pods ready sooner. Therefore, never treat the multiplications below as exact deadlines. Scheduler, node, runtime, network, and kubelet execution latencies all affect timing.

### 2.1. `initialDelaySeconds`: Delaying the First Check

Use this when an application almost certainly needs a short, relatively predictable startup window before a probe becomes useful. Avoid using huge delays to mask **highly variable** startup times. In that case, prefer `startupProbe` with a budget covering the slowest reasonable valid startup.

When a `startupProbe` exists, liveness and readiness are held back until startup succeeds; their initial delays count after the startup stage completes. Setting a long `initialDelaySeconds` on liveness **alongside** an already long startup probe typically delays real fault detection unnecessarily.

### 2.2. `periodSeconds`: Balancing Sensitivity and Cost

`periodSeconds: 2` detects state changes faster in theory, yet across thousands of Pods it generates substantial HTTP/gRPC requests or exec invocations. `periodSeconds: 30` cuts overhead at the cost of slower reaction during incidents.

Do not pick intervals by gut feel; weigh:

- How fast a Service needs to stop routing to a failing backend.
- Typical duration of CPU throttling spikes or GC pauses.
- Processing cost of the probe endpoint and Pod/container count across the cluster.
- Whether the probe endpoint shares thread pools or overloaded dependencies with live traffic.

### 2.3. `timeoutSeconds`: Catching Hung or Slow Probes

This is the **timeout per probe attempt**, not a Deployment rollout deadline. If `/readyz` normally answers in 100–300 ms but occasionally spikes validly to 1.2 seconds, the 1-second default can produce false negatives. `timeoutSeconds: 2` or `3` may be more realistic, though verify against measured endpoint latencies.

Too short → false failures; too long → slow reaction to genuinely hung processes. If the probe handler blocks on shared app bottlenecks, endlessly raising timeout does not address the root cause.

### 2.4. `failureThreshold`: Tolerance for Transient Blips

`failureThreshold: 1` reacts after a single failed check, fitting ultra-reliable local signals yet risking NotReady flaps or restarts from brief network/CPU glitches. Values of `2`–`3` or higher tolerate brief blips.

- For **readiness**, lower thresholds eject failing backends faster, but can cause EndpointSlice churn if probes jitter.
- For **liveness**, low thresholds risk unnecessary restarts, especially when external dependencies or CPU starvation slow the app.
- For **startup**, failure threshold paired with period defines the startup allowance, especially for slow warm-ups.

A single passing check resets the consecutive failure streak; three scattered failures far apart do not trigger a failure threshold of 3.

### 2.5. `successThreshold`: Avoiding Premature Readiness

This parameter is **especially useful for readiness** when an endpoint can oscillate between OK and failing. For example, `successThreshold: 2` requires two consecutive successes to flip from NotReady back to Ready, reducing rapid endpoint add/remove churn.

For liveness and startup, Kubernetes allows only `successThreshold: 1`. Do not set `successThreshold: 3` on those two; API schema validation will reject object creation/updates.

Raising `successThreshold` carries a cost: a recovered backend takes longer to rejoin traffic rotation. Balance this against availability targets and observed flapping.

## 3. Estimating Detection Time: Understanding the Formula Properly

A common rough rule of thumb is:

\[
\text{Approximate budget} \approx \text{failureThreshold} \times \text{periodSeconds}
\]

This is a **rule of thumb**, not an exact timing guarantee: a probe may fire right at the start of a window, each attempt can block up to `timeoutSeconds`, readiness may run faster than `periodSeconds` while NotReady, and kubelet/controller propagation introduces lag.

### Example A — Startup Taking Up to Roughly One Minute

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 12
~~~

The startup budget is often described as approximately `12 × 5 = 60 seconds` (with variance from scheduling and probe execution duration). If the app takes up to 45 seconds at high percentiles while loading configuration, ~60 seconds is a sensible starting point to test, then verify real timings on slower nodes or during concurrent starts.

Once startup succeeds, **liveness and readiness begin**. This prevents liveness from repeatedly restarting a slow-starting app that is still making valid progress.

### Example B — Liveness With a 20-Second Initial Delay

~~~yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: http
  initialDelaySeconds: 20
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

If **no `startupProbe` is configured** and the endpoint fails immediately from start, checks may occur near 20, 30, and 40 seconds after container start, after which the kubelet handles the failure. If each attempt hangs until timeout, the decision shifts later by response wait times. The kubelet does not guarantee exact execution timestamps.

Conversely, if a fault starts **right after a passing probe**, waiting until the next interval further extends detection time. Therefore, never promise "guaranteed restart in exactly 30 seconds" just from `3 × 10`.

### Example C — Readiness Needing Fast Ejection Yet Stable Recovery

~~~yaml
readinessProbe:
  httpGet:
    path: /health/ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
~~~

Two consecutive failures can mark the backend NotReady. Two consecutive successes are then needed to return to Ready. However, readiness may check faster than `periodSeconds` while NotReady, and Pod status, EndpointSlice, and dataplane updates incur their own lag. **Measure real time-to-remove and time-to-return** rather than relying solely on arithmetic.

### Trade-Off Comparison for the Same Application

| Example Config | Reaction to Continuous Endpoint Failures | Risk |
|---|---|---|
| `period: 2s, failure: 1, timeout: 1s` | Potentially very fast | Overreacts to brief spikes; higher probe overhead. |
| `period: 5s, failure: 2, timeout: 2s` | Moderate | Requires validating tolerance under burst traffic. |
| `period: 10s, failure: 3, timeout: 2s` | Slower, more tolerant | Broken backends stay eligible for traffic longer. |
| `period: 30s, failure: 3, timeout: 5s` | Potentially very slow | Long detection time; unsuitable where fast failover is required. |

These values are **comparative scenarios**, not universal optimal defaults. Results also depend on probe type, startup gating, host load, and application workload.

## 4. Choosing Probe Endpoints per Probe Type

### 4.1. HTTP, TCP, Exec, and gRPC

Kubernetes supports multiple check mechanisms:

| Type | Success Criterion | Suited When | Limitations to Understand |
|---|---|---|---|
| `httpGet` | HTTP status code **200–399** | App exposes an HTTP health endpoint | Handler can return 200 even if real features fail; use distinct endpoints for live/ready/startup. |
| `tcpSocket` | Kubelet completes TCP handshake to port | Checking whether a port is open | TCP handshake does not prove API/DB/functions work. |
| `exec` | Command in container exits with code 0 | Internal check with suitable binary/tool | Spawns a process every check; shell not added automatically unless invoked explicitly. |
| `grpc` | Standard gRPC Health Checking Protocol response | gRPC service implements health checking | Port must be numeric, not named; requires protocol and cluster support. |

Kubelet runs HTTP/TCP/gRPC probes **from the node to the Pod/container endpoint**, bypassing Services rather than acting like an in-cluster Service client. For exec probes, the kubelet runs the command **inside the container**. Consequently, a passing probe does not prove Service DNS, Ingress, LoadBalancers, or external user paths are healthy.

### 4.2. Designing Distinct Meaningful Endpoints

| Illustrative Endpoint | Used For | What It Should Verify |
|---|---|---|
| `/health/startup` | Startup | Mandatory initialization is complete and app can enter steady-state checks. |
| `/health/live` | Liveness | Process is responsive, not permanently wedged, and a restart can reasonably fix it. |
| `/health/ready` | Readiness | Instance is ready for new requests with minimum serving conditions satisfied. |

**Avoid deep dependency checks in liveness.** If an external database or Redis hiccups, restarting every app Pod simultaneously slows recovery, triggers connection storms, and spikes load. Those dependencies usually belong in readiness (with appropriate degradation policies) and application retries/circuit breakers.

**Avoid checking liveness solely via open ports** if a process can keep sockets open while wedged and unable to process requests. Health endpoints should reflect conditions a restart can genuinely recover.

**Avoid heavy probe endpoints.** If `/readyz` runs expensive queries or loads large payloads on each check, hundreds of Pods can overload dependencies themselves. Keep checks fast, steady, and sufficient to verify serving readiness.

### 4.3. Common Pitfalls

- Wrong `httpGet.path` producing HTTP 404 even when the container is healthy.
- App listening only on `127.0.0.1` inside the container while default HTTP probes connect to Pod IP; configure appropriate bind addresses or probe types.
- Confusing manifest `containerPort` with actually opening a socket; the container process must listen on that port.
- Changing images/ports and forgetting to update probe port names.
- Setting TCP probe `host` to a Service DNS name expecting Pod DNS resolution; normally let probes target the container via Pod IP.
- Using `exec` with shell syntax like `&&` or `|` without invoking `sh -c`.
- Sharing one endpoint for both readiness and liveness regardless of cause, turning every dependency blip into restarts.

## 5. Practical Manifest: Nginx Deployment With Three Probes

To see the parameters in action, this example uses Nginx with `/` as a minimal probe endpoint. **In real applications**, define separate endpoints for live/ready/startup; the lab uses `/` only because the default Nginx image already serves an HTTP page there.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: probe-lab
  labels:
    app: web
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 5
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            timeoutSeconds: 2
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 0
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 0
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: probe-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

### Lifecycle Walkthrough

1. The kubelet starts the `nginx` container. Because `startupProbe` is defined, liveness and readiness wait.
2. Startup checks roughly every 2 seconds, permitting up to 15 consecutive failures before kubelet restarts. Roughly `15 × 2 ≈ 30 seconds` serves as an **approximate** startup retry budget.
3. Once startup succeeds, liveness and readiness begin evaluating. Readiness requires two consecutive successes to recover from NotReady; the kubelet may probe faster than scheduled while the container is unready.
4. Once the Pod is Ready, it is eligible for traffic via Service `web` if all other conditions match.
5. The Deployment sets `minReadySeconds: 5`: a Pod must remain continuously Ready for at least ~5 seconds before the Deployment counts it **Available**. Hence `readyReplicas` and `availableReplicas` can differ briefly.
6. `maxUnavailable: 0` and `maxSurge: 1` keep old Pods available while new Pods are not yet ready; this does not guarantee zero downtime if capacity is short, old Pods fail, or the Service/dataplane encounters issues.

Do not assume image tag `nginx:stable` is immutable over time; environments requiring strict reproducibility should pin controlled versions or digests.

## 6. Tuning Probes From Real Measurements

### 6.1. Capture Application Characteristics

Before changing parameters, gather:

- **Cold start durations** under normal load, peak load, slow nodes, and concurrent starts (e.g., 50th/95th/99th percentiles).
- **Live/ready endpoint latency** and timeout/HTTP error rates in normal operation.
- **Duration of transient slowdowns** such as GC pauses, CPU throttling, brief network jitter, or overload.
- **Failure detection budgets:** how quickly a broken backend must leave a Service, and how quickly a wedged container must restart.
- **Restart cost:** cache warm-up time, dropped connections, aborted requests, or startup CPU bursts.
- **Stable recovery criteria:** whether two consecutive successes are needed before re-admitting an endpoint.

No single configuration fits every workload. A fast-recovering stateless API differs vastly from a JVM app with a 90-second cold start or a worker with lengthy checkpoints.

### 6.2. Tune in a Logical Sequence

1. **Choose the right probe type and endpoint semantics:** map which condition belongs to startup, live, and ready.
2. **Set an adequate startup budget:** prefer `startupProbe` when startup varies; measure worst reasonable startup and add headroom rather than killing apps with liveness during normal init.
3. **Set timeout from endpoint latency:** high enough to avoid false timeouts under expected load, low enough to catch hangs.
4. **Set period from desired reaction speed and cost:** cheap probes can run often; expensive or dependency-touching probes should be constrained.
5. **Set failureThreshold to absorb transient blips:** liveness should avoid restarting on a single slow check; readiness can be stricter while avoiding churn.
6. **Set readiness successThreshold if needed:** hold endpoints NotReady until stability is confirmed.
7. **Re-measure after changes:** track time-to-NotReady, time-to-Ready, restart counts, Pod availability, and request error rates.

### 6.3. A Practical Tuning Example

Suppose an app has a 15–50 second cold start, `/health/ready` normally answers in 100 ms but occasionally hits 1.5 seconds, and liveness should not restart on a 4-second GC pause.

| Parameter | Lab Starting Point | Why |
|---|---|---|
| Startup: `periodSeconds` | `5` | Avoids excessive calls to startup endpoint. |
| Startup: `failureThreshold` | `12` | ~60-second budget to validate against real cold starts. |
| Startup: `timeoutSeconds` | `2` | Allows slight response slowness under load. |
| Liveness: `periodSeconds` | `10` | Lower cost and avoids overreacting to brief spikes. |
| Liveness: `timeoutSeconds` | `5` | Survives brief GC pauses; avoid if faster hang detection is required. |
| Liveness: `failureThreshold` | `3` | Requires sustained failures, avoiding single-blip restarts. |
| Readiness: `periodSeconds` | `5` | Faster removal of unhealthy backends. |
| Readiness: `timeoutSeconds` | `2` | Clears the observed 1.5-second latency tail. |
| Readiness: `failureThreshold` / `successThreshold` | `2 / 2` | Balances eviction speed against stable recovery. |

These are **illustrative assumptions**. If real liveness latency is higher, nodes are saturated, or SLOs are tighter, adjust from observed data. Avoid merely raising timeouts to paper over failing backends or under-provisioned resources.

## 7. Hands-On Lab: Intentionally Failing Readiness on a Lab Cluster

**Prerequisites:** a test Kubernetes cluster (kind, minikube, or authorized lab cluster), valid kubeconfig, `kubectl`, and permissions to create/delete namespaces, Deployments, and Services. Steps use a self-created `probe-lab` namespace; never run on production. JSON patch commands use Bash/zsh quoting.

### Step 1 — Confirm Context and Create Namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl create namespace probe-lab
~~~

If you lack permission to create namespaces, use your assigned lab namespace and update manifests/commands accordingly. Verify your context carefully before writing changes.

### Step 2 — Deploy the Workload With Probes

Save the manifest from section 5 as `web.yaml`, then run:

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
kubectl apply -f web.yaml
kubectl -n probe-lab rollout status deployment/web --timeout=180s
kubectl -n probe-lab get deployments,pods,services -o wide
~~~

`kubectl diff` may exit with code `1` when differences exist; that is not necessarily an error. If image pull, scheduling, or probes fail due to cluster conditions, use `describe` and Events to analyze before proceeding.

### Step 3 — Inspect Probe and Endpoint Status

~~~bash
kubectl -n probe-lab get pods -l app=web
kubectl -n probe-lab describe deployment web
kubectl -n probe-lab get endpointslices -l kubernetes.io/service-name=web
~~~

Pick one Pod name from `kubectl get pods` and inspect:

~~~bash
kubectl -n probe-lab describe pod POD_NAME
kubectl -n probe-lab get pod POD_NAME -o yaml
kubectl -n probe-lab logs POD_NAME -c nginx --tail=100
~~~

Observe `Ready`, `ContainersReady`, `containerStatuses.restartCount`, and probe-related Events. Do not equate `STATUS=Running` with the Pod being Ready.

### Step 4 — Test Broken Readiness While Liveness Stays Healthy

Only in the **lab namespace**, change the readiness path from `/` to `/not-found-for-probe`. Default Nginx returns HTTP 404 on missing paths while startup/liveness continue passing on `/`:

~~~bash
kubectl -n probe-lab patch deployment web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/not-found-for-probe"}]'

kubectl -n probe-lab get pods -l app=web --watch
~~~

Patching alters the **Pod template**, so the Deployment creates a new revision/ReplicaSet. With `maxUnavailable: 0`, old Pods stay serving while new Pods remain unready. Thus **do not assume the whole Service loses backends**; inspect each Pod, ReplicaSet, and EndpointSlice.

In another terminal:

~~~bash
kubectl -n probe-lab get replicasets -l app=web
kubectl -n probe-lab get pods -l app=web -o wide
kubectl -n probe-lab get endpointslices -l kubernetes.io/service-name=web
kubectl -n probe-lab get events --sort-by=.lastTimestamp
~~~

**Expected:** new Pods stay `Running` with `READY 0/1`; Events record `Readiness probe failed` with HTTP 404. Liveness keeps passing, so being unready **does not restart the container**. The rollout may stall indefinitely or hit progress deadline exceeded if left unresolved.

### Step 5 — Restore Readiness Configuration

To revert the exact field patched, use an explicit JSON Patch:

~~~bash
kubectl -n probe-lab patch deployment web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/"}]'

kubectl -n probe-lab rollout status deployment/web --timeout=180s
kubectl -n probe-lab get pods -l app=web
kubectl -n probe-lab get endpointslices -l kubernetes.io/service-name=web
~~~

**Why revert with an explicit patch?** With client-side apply, after another actor patches a live object, re-applying the original YAML **may not** revert the field back due to three-way merge semantics. In GitOps/server-side apply workflows, field ownership and sources differ; follow your environment's change process.

Once reverted, watch the new Pods reach Ready, the Deployment complete its rollout, and ready endpoints update. If startup/readiness still fail, inspect Events/logs rather than tuning thresholds blindly.

### Step 6 — Cleanup

Stop `--watch` with Ctrl+C; confirm the namespace contains only your lab resources:

~~~bash
kubectl config current-context
kubectl -n probe-lab get deployments,services,pods
kubectl delete namespace probe-lab
~~~

Deleting a namespace removes all namespaced resources inside it. Never run this if the namespace hosts other people's workloads or data to keep.

## 8. Diagnosing When Probes Make Pods Unready or Restart

### 8.1. Start From Observed Data

Common commands:

~~~bash
kubectl -n probe-lab get pods -o wide
kubectl -n probe-lab describe pod POD_NAME
kubectl -n probe-lab get pod POD_NAME -o yaml
kubectl -n probe-lab logs POD_NAME -c nginx --tail=200
kubectl -n probe-lab logs POD_NAME -c nginx --previous --tail=200
kubectl -n probe-lab get events --sort-by=.lastTimestamp
~~~

`--previous` returns logs only if an earlier container ran and logs remain available; not every situation has previous logs. On multi-container Pods, always pass `-c` to inspect the intended container.

### 8.2. Fault Triage Table

| Symptom | Hypothesis | Next Check |
|---|---|---|
| Pod `Running` yet `Ready=False` | Readiness failing, `successThreshold` not met, or custom readiness gate unmet | `describe pod`, `conditions`, endpoint, and app logs. |
| `Readiness probe failed: HTTP probe failed with statuscode: 404` | Wrong path or missing endpoint | Check `path`, web server routing, and image/version. |
| `Liveness probe failed` then `restartCount` rises | Probe exceeded failure threshold, hung app, or overly tight config | Events, endpoint latency, CPU throttling, OOM, app logs. |
| `Startup probe failed` and container restarts before Ready | Startup too slow or startup endpoint broken | Cold start duration, startup budget, `timeoutSeconds`, init/app logs. |
| `Probe failed: context deadline exceeded` / timeout | Slow endpoint, unstable node/network, timeout too low | Measure response time, resource saturation, probe handler. |
| Pod Ready flaps True/False | Flaky dependency, thresholds too low, heavy probe | Inspect timeline, metrics, endpoint, and events. |
| Pod Ready yet user requests still fail | Shallow probe, Service/Ingress/network fault, or business error | EndpointSlice, DNS, Service port, app metrics, and request logs. |
| Rollout `ProgressDeadlineExceeded` | New replicas failed to become Available in time | `describe deployment`, ReplicaSet, Pod probes, `minReadySeconds`. |
| Pod `Pending` with `FailedScheduling` | Probes haven't run; node/resource/taint/PVC unmet | Scheduling Events, Pod requests/limits, node allocatable. |
| Pod `ImagePullBackOff` | Image not pulled; probes haven't run | Image name, registry/DNS, pull secrets, and Events. |

If TCP/HTTP probes cannot connect, check the IP/port the kubelet targets. Running `curl localhost` from a terminal does not test every node-to-Pod probe condition. Inspect node-to-Pod network paths and cluster security policies when anomalies appear.

### 8.3. Distinguishing Probe Restarts From Other Causes

An increasing `restartCount` does not prove liveness caused it. Containers can be OOMKilled, exit on their own, suffer runtime/node crashes, or restart from startup probes. To pinpoint the cause:

1. Read `status.containerStatuses[*].lastState.terminated.reason` and exit code.
2. Correlate Events containing `Liveness probe failed` or `Startup probe failed` against restart timestamps.
3. Check `logs --previous`, memory/CPU metrics, and Node status.
4. Inspect `resources.limits`, GC pauses, thread pools, dependencies, and probe handler latency.

If the cause is `OOMKilled`, raising `failureThreshold` does nothing for memory limits or memory leaks.

### 8.4. Readiness and Service State

When a Pod loses Ready status, the EndpointSlice controller typically updates its endpoint condition. The Service dataplane uses endpoint states to choose backends, subject to propagation delays and existing connections.

~~~bash
kubectl -n probe-lab get service web -o yaml
kubectl -n probe-lab get endpointslices -l kubernetes.io/service-name=web -o yaml
kubectl -n probe-lab get pods -l app=web --show-labels
~~~

If Pods are Ready yet the Service has no matching backends, inspect **selectors/labels**, `targetPort`, and EndpointSlices; tuning readiness thresholds will not fix a mismatched selector.

## 9. Operational Pitfalls to Avoid

| Pitfall | Better Approach |
|---|---|
| Making both readiness and liveness check every external dependency | Liveness verifies conditions a restart can fix; readiness evaluates traffic eligibility including truly mandatory dependencies. |
| Setting huge `initialDelaySeconds` on every container | Use startup probes when initialization is slow and variable; measure cold starts and grant a realistic budget. |
| Setting `timeoutSeconds: 1` for every workload | Measure health endpoint latency including busy nodes; pick thresholds with headroom. |
| Setting `failureThreshold: 1` on liveness without testing | Allow reasonable tolerance to avoid restarts from transient blips. |
| Setting `successThreshold > 1` on liveness or startup | Both require `successThreshold: 1`; only readiness allows higher values. |
| Treating `failureThreshold × periodSeconds` as an exact deadline | Treat it as an approximation; measure real cluster behavior under load including propagation lag. |
| Using exec probes that run heavy programs every second | Keep checks lightweight and focused; avoid creating probe-induced load. |
| Equating `Running` with `Ready` | Check conditions, containerStatuses, EndpointSlices, and probe Events. |
| Raising thresholds to hide CPU/memory bottlenecks or wrong endpoints | Investigate root causes via logs, metrics, resource limits, and request paths before tuning. |
| Testing restart/NotReady configs directly in production | Practice on lab clusters, review rollout strategy, and prepare a rollback plan. |

## 10. Checklist Before Applying to Real Workloads

- [ ] Distinguished startup, readiness, and liveness semantics based on **application behavior**.
- [ ] Each probe endpoint is lightweight, stable, and returns status/exit codes reflecting true state.
- [ ] `startupProbe` budget covers high-percentile valid startup without masking infinite deadlocks.
- [ ] `timeoutSeconds` is backed by measured latency, including busy-node behavior.
- [ ] `periodSeconds` balances detection speed against probe cost across expected Pod counts.
- [ ] `failureThreshold`/`successThreshold` balance fast backend removal with stable recovery.
- [ ] Measured time-to-NotReady, time-to-Ready, and restarts under simulated fault conditions.
- [ ] Reviewed `minReadySeconds`, `maxUnavailable`, and `maxSurge` for Deployment rollouts.
- [ ] Verified scheduling, image pulls, volumes, and Service selectors before blaming probes.
- [ ] Dashboards/Events/logs distinguish probe failures, OOMKilled, app exits, and node issues.
- [ ] Verified kubeconfig context, namespace, RBAC, and rollback path before deploying.

## 11. Self-Check Questions

1. A readiness probe fails three times in a row on a `Running` Pod. Will the kubelet restart the container? How does the Service typically handle that endpoint?
2. Why can an app with a 50-second cold start be restarted repeatedly by liveness if it lacks a startup probe or adequate delay?
3. Do `periodSeconds: 5` and `failureThreshold: 3` guarantee fault detection at exactly second 15? What factors shift real timing?
4. An app usually returns HTTP health in 100 ms but occasionally takes 1.4 seconds. What is the risk of `timeoutSeconds: 1`?
5. What are the pros and cons of `successThreshold: 2` on readiness when a backend recovers?
6. Why is `successThreshold: 3` invalid on a startup probe?
7. A liveness endpoint queries a database directly and fails during DB overload. Why can restarting every Pod simultaneously worsen the outage?
8. A Deployment sets `minReadySeconds: 10`; new Pods are Ready but not yet Available. How does this affect rollout progress?
9. Changing the readiness path to a 404 route leaves new Pods `Running` yet unready. What commands and data prove liveness is still passing?
10. Why is an external 503 error despite Ready Pods insufficient to conclude `failureThreshold` must be lowered?

**Key takeaway:** tuning probes means tuning **when Kubernetes trusts that a container has started, can accept traffic, or needs restarting**. Use startup to protect initialization, readiness to regulate traffic, and liveness to recover wedged containers. Pick delays/periods/timeouts/thresholds from real measurements, re-measure rollout and Service impacts, and never use probes to mask unresolved application or infrastructure issues.
