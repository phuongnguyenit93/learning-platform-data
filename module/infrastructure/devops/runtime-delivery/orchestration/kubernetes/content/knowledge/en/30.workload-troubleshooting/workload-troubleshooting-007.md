# Probe Failures, Slow-Starting Applications, and Restart Loops in Kubernetes

In Kubernetes, a container can be **running yet not ready to serve traffic**, or **repeatedly restarted even when the process never exited on its own**. The three mechanisms—`startupProbe`, `readinessProbe`, and `livenessProbe`—help kubelet detect those states. Choosing the wrong probe type, hitting the wrong endpoint, or setting unsuitable timing thresholds can turn the self-healing mechanism itself into the cause of an outage.

This lesson belongs to the **Workload Troubleshooting** section of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** track. The focus is on tracing symptoms across Pods, Deployments, Services, Events, and logs, pinpointing the real root cause, updating manifests safely, and verifying the workload returns to its desired state.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

- Distinguish Pod `Running`, container `Ready`, `CrashLoopBackOff`, and the reasons behind container restarts.
- Explain accurately what `startupProbe`, `readinessProbe`, and `livenessProbe` do and how they interact.
- Use `kubectl describe`, `kubectl logs --previous`, Events, container statuses, and EndpointSlices to trace probe failures.
- Design timeouts suited to slow-starting applications; separate liveness, readiness, and startup health checks.
- Update a Deployment, monitor the rollout, assess Service impact, and recognize when a rollback is required.

## 2. Understand the Mechanism Before Diagnosing

### 2.1. Desired State vs. Observed State

A Deployment declares desired state—for example, two replicas running an application release. The Deployment controller creates or replaces Pods to match that count; kubelet on each node runs the containers and executes declared probes.

Easily confused states:

| Observation | Actual Meaning |
| --- | --- |
| Pod in phase `Running` | The Pod is bound to a node and has containers running, starting, or restarting; **does not guarantee the app can serve requests**. |
| `READY` column shows `0/1` | The container is not yet marked Ready; typically still initializing or failing its readiness probe. |
| `RESTARTS` column increases | The container was restarted; check `lastState`, exit reason, probes, and Events to find out why. |
| `CrashLoopBackOff` | Kubelet is delaying the next restart attempt after repeated container exits or restarts. This is a container waiting/backoff state, not a separate Pod phase. |
| Deployment `AVAILABLE` is low | Fewer Pods than desired meet availability requirements; may stem from readiness, `minReadySeconds`, or other issues. |
| Service returns errors or has no backends | Inspect Pod readiness, selectors, and EndpointSlices; a Service cannot make an unhealthy app healthy. |

A single Pod can persist while its container restarts multiple times. Conversely, when a Deployment replaces a Pod entirely, it creates a new Pod with a new name and UID. Always correlate **Pod UID, creation timestamp, restart count, and rollout**, rather than concluding from a single `kubectl get pods` snapshot.

### 2.2. Three Probe Types and Consequences of Failure

| Probe | Question It Answers | After Failing Threshold | When to Use |
| --- | --- | --- | --- |
| `startupProbe` | Has the app completed minimum startup initialization? | Kubelet restarts the container. Until it succeeds, liveness and readiness do not run. | Cold starts, cache loading, prolonged migrations/init, variable boot times. |
| `readinessProbe` | Can the app handle requests **right now**? | Container keeps running; Pod is marked NotReady and excluded from normal Service ready endpoints. | App still warming up, temporarily overloaded, or missing an essential serving dependency. |
| `livenessProbe` | Is the app wedged such that a restart is needed to recover? | Kubelet restarts the container subject to restart policy and termination grace. | Detecting process deadlocks or unrecoverable states. |

Key takeaway: **readiness failures alone do not increment restart count**. If you see both readiness failures and restarts, look for liveness/startup failures, process self-exits, OOM, or other events.

When a `startupProbe` is defined, liveness and readiness wait until startup succeeds. The startup probe's job is to clear initialization **each time the container starts**; once it passes, readiness and liveness operate independently. Passing startup **does not automatically mean** the Pod is Ready.

```mermaid
flowchart TD
    A[Container starts] --> B{Has startupProbe?}
    B -->|Yes| C{Startup passes?}
    C -->|No| D{Failure threshold reached?}
    D -->|No| C
    D -->|Yes| R[Restart container]
    C -->|Yes| E[Run readiness and liveness]
    B -->|No| E
    E --> F{Readiness passes?}
    F -->|No| G[Pod NotReady]
    F -->|Yes| H[Pod can become Ready]
    E --> I{Liveness fails threshold?}
    I -->|Yes| R
    R --> A
```

### 2.3. How Probes Check Containers

Kubernetes supports these common handlers:

- `httpGet`: kubelet sends an HTTP request to the **Pod's IP address** and configured port; HTTP codes from `200` up to `400` count as success. Verify the right `path`, `port`, `scheme`, and Host/headers when virtual hosts or TLS are involved.
- `tcpSocket`: succeeds if a TCP connection opens to the port. It confirms a listener exists, **not** that the API handles requests properly.
- `exec`: runs a command inside the container; exit code `0` succeeds. The binary must exist in the image, finish quickly, and avoid heavy load.
- `grpc`: uses the gRPC Health Checking Protocol, requiring the app to implement the health service; the `port` field for gRPC probes takes a numeric port, not a named port.

Kubelet HTTP/TCP probes bypass the Service `ClusterIP`. A successful `curl localhost` inside the container does not prove kubelet can reach `PodIP:port`, especially if the process only binds to `127.0.0.1`.

### 2.4. Timing Parameters You Must Understand

| Parameter | Meaning | Common Default |
| --- | --- | --- |
| `initialDelaySeconds` | Wait time after container start before the probe begins running. | `0` |
| `periodSeconds` | Expected interval between probe executions. | `10` seconds |
| `timeoutSeconds` | Max duration for one probe before counting as failed. | `1` second |
| `failureThreshold` | Consecutive failures required before applying the probe's action. | `3` |
| `successThreshold` | Consecutive successes required to transition back to healthy after failing. | `1`; must be `1` for liveness and startup |

With `startupProbe.periodSeconds: 5` and `failureThreshold: 24`, the startup budget is **roughly 120 seconds** (24 × 5), not an exact 120-second guarantee. Start timing, probe execution latency, timeouts, and kubelet scheduling can shift real cutoffs. Pick thresholds from measured cold-start times under load, not one local dev run.

Lowering `periodSeconds` speeds up detection at the cost of higher health-check frequency. Setting `timeoutSeconds` too wide can mask a genuinely hung app; setting it too tight triggers false positives under CPU throttling or heavy node load.

## 3. Identifying Symptoms and Initial Isolation

### 3.1. Ordered Diagnostic Command Set

In these examples, replace `NS` with the namespace, `POD` with the Pod name, `APP` with the container name, `DEPLOY` with the Deployment, and `SVC` with the actual Service. Start with read-only commands and record the investigation timestamp to align with logs:

```bash
kubectl get deployment,pod -n NS -o wide
kubectl get pod POD -n NS -o yaml
kubectl describe pod POD -n NS
kubectl get events -n NS --sort-by=.metadata.creationTimestamp
```

In `kubectl describe pod`, cross-check these sections:

- `Containers / State`: is it `Running`, `Waiting`, or `Terminated`?
- `Last State / Reason / Exit Code / Finished At`: why and when did the previous container terminate?
- `Restart Count`: is the number increasing across observations?
- `Liveness / Readiness / Startup`: do the **currently applied** endpoints, ports, and thresholds match expectations?
- `Conditions` and `Events`: `Ready=False`, `ContainersReady=False`, `Unhealthy`, `Killing`, `BackOff`, `OOMKilled`, or mount/image errors?

Next, read logs for **both the current and immediately preceding runs**:

```bash
kubectl logs POD -n NS -c APP --timestamps --tail=200
kubectl logs POD -n NS -c APP --previous --timestamps --tail=200
```

`--previous` is especially valuable for fast-restarting containers, though it errors if no prior instance remains to read. Events also have a retention limit and can expire; an absent Event does not mean an incident never happened.

To watch state transitions:

```bash
kubectl get pod -n NS -w
kubectl rollout status deployment/DEPLOY -n NS --timeout=180s
kubectl get endpointslice -n NS -l kubernetes.io/service-name=SVC
```

`kubectl rollout status` reflects rollout progress and does not replace checking application error rates. Using `kubectl top pod -n NS --containers` requires a Metrics API provider in the cluster, typically Metrics Server.

### 3.2. Quick Reasoning Table

| Observed Symptom | Priority Hypothesis | Evidence to Look For |
| --- | --- | --- |
| `Running 0/1`, `RESTARTS 0` | Readiness failing or still initializing | `Readiness probe failed`, response code, `Pod Ready=False`, endpoint conditions. |
| `RESTARTS` rising with `Liveness probe failed` | Liveness too sensitive, wrong endpoint, or app genuinely hung | `Unhealthy`/`Killing` Events, health endpoint latency, pre-restart logs. |
| `RESTARTS` rising right at boot, `Startup probe failed` | Startup exceeds budget or startup probe misconfigured | Time from `Started` to error, listen port, route, and startup duration. |
| `CrashLoopBackOff`, `Last State: Error` | Process self-exited, missing config, bad entrypoint, or kubelet kill | Exit code, `--previous` logs, Events; **insufficient basis to blame probes yet**. |
| `Last State: OOMKilled` | Exceeded memory limit | Limits, memory usage, heap, logs, and OOM timestamps. |
| `ImagePullBackOff` / `ErrImagePull` | Failed to pull image | Image name/tag, registry, credentials, and Events; probes have not run. |
| `readiness` passes yet Service cannot reach Pod | Wrong selector/`targetPort`/EndpointSlice/networking | Labels, Service spec, EndpointSlice, request path. |
| Pod names keep changing during rollout | Deployment/ReplicaSet is spawning new Pods | `kubectl describe deployment`, ReplicaSets, rollout history, rather than one Pod's restarts. |

## 4. Diagnosing Common Probe Messages

### 4.1. `connection refused`

Example Event:

```text
Readiness probe failed: Get "http://10.2.1.8:8080/readyz":
dial tcp 10.2.1.8:8080: connect: connection refused
```

The connection to the port was refused at probe time. Common possibilities:

1. The application has not opened its listener yet; inspect logs and startup timestamps.
2. The probe points to the wrong port, port name, or `containerPort` does not match the port the app actually listens on.
3. The app binds only to `127.0.0.1`; kubelet connects to the Pod IP and gets rejected. Serving ports normally need to bind `0.0.0.0`.
4. The container exited before the listener came up; the root cause sits in logs/exit code.

Do not rush to raise `failureThreshold` before verifying the listening port and bind address.

### 4.2. `HTTP probe failed with statuscode: 404/401/503`

- `404`: wrong `path`, base path, virtual host, or route not registered by the app.
- `401/403`: the probe endpoint unexpectedly enforces authentication/authorization. Expose an internal health route without sensitive tokens.
- `503`: the app actively reports not ready, which may be **proper** readiness behavior; check the reason in logs/metrics.
- `500`: handler or dependency error; inspect what the health check evaluates.

Do not share the same endpoint checking databases, caches, and queues for both readiness and liveness: a shared database outage could **restart every replica simultaneously**, prolonging recovery. Liveness should reflect whether the process needs a restart to recover; readiness can reflect the minimum conditions required to serve traffic.

### 4.3. `context deadline exceeded` or Timeouts

The probe did not respond fast enough. Check whether the handler performs expensive work, the event loop/thread pool is blocked, CPU is throttled, GC pauses are long, the node is overloaded, ports/TLS work properly, and `timeoutSeconds` is adequate for normal health checks.

Do not lazily blame "slow network". An app can serve live traffic fine while its health handler blocks on a dependency query; conversely, a lightweight health handler can time out if the entire app is resource-starved.

### 4.4. `CrashLoopBackOff` Does Not Automatically Mean a Bad Probe

Workflow for investigating a restart:

1. Read `Last State: Terminated`, `Reason`, `Exit Code`, and `Finished At`.
2. Correlate that timestamp with `Unhealthy`/`Killing` Events; if a probe failed right before `Killing`, the probe likely triggered the restart.
3. If `OOMKilled`, focus on memory, limits, and application behavior.
4. If `Error` or nonzero exit code with no probe Events, read `--previous` logs for exceptions, missing config, dependency errors, permissions, or command/entrypoint issues.
5. If new Pods are replacing old Pods, inspect rollout and Deployment/ReplicaSet history; that is controller orchestration, not in-Pod container restarts.

Exit code `137` commonly relates to `SIGKILL` but **is not enough to prove OOM** without `Reason: OOMKilled` and corroborating evidence. Automatic restarts also depend on the Pod's `restartPolicy`; for Pods managed by a Deployment, the applied policy is `Always`.

## 5. End-to-End Investigation Workflow

### Step 1: Confirm Symptoms and Scope of Impact

Record the workload name, namespace, desired/ready replicas, release deployment time, failing Pods, and whether traffic/HTTP 5xx is rising. Compare failing Pods against healthy Pods in the same Deployment. If failures cluster on one node, also inspect scheduling, resources, and node conditions.

### Step 2: Separate "Not Ready" from "Restarting"

- `READY` drops while `RESTARTS` stays flat: start with readiness, app readiness conditions, and EndpointSlices.
- `RESTARTS` rises: inspect `lastState`, probe Events, OOM, and `--previous` logs.
- No Pod created / image pull failing: resolve scheduling, image, secret, or volume errors before looking at probes.

### Step 3: Compare the Manifest Against Application Behavior

Read probe values **from the live Pod** because an updated Deployment may not have rolled out to every Pod yet. Check simultaneously:

- Is the actual endpoint `/livez`, `/readyz`, or `/health`? Which HTTP codes does it return in each state?
- Which port and bind address does the app listen on? Does `httpGet.port` match the right port name or number?
- How long do normal and worst-case boots take? Are there data loading, schema migrations, dependency handshakes, or warm-up steps?
- Can readiness transition from pass to fail and back? Does liveness depend on external infrastructure?

If the image includes a shell/HTTP client, you can probe directly inside the container:

```bash
kubectl exec -n NS POD -c APP -- sh -c 'wget -S -O - http://127.0.0.1:8080/livez'
```

This only works when `sh` and `wget` exist in the image; distroless images usually lack them. If needed, use a debug/ephemeral container per cluster permissions and policy to test from the **Pod network namespace**, then compare against probes targeting the Pod IP. Avoid bloating production images with debug tools solely for troubleshooting.

### Step 4: Inspect the Service Path When Readiness Fails

```bash
kubectl get service SVC -n NS -o yaml
kubectl get pod -n NS --show-labels
kubectl get endpointslice -n NS -l kubernetes.io/service-name=SVC -o yaml
```

A Service selects matching Pods via `selector`; `targetPort` must match the app port. EndpointSlice tracks endpoint state, where `conditions.ready` indicates whether the endpoint is ready for normal Service routing. A NotReady Pod can still appear in EndpointSlice marked unready. Do not claim "endpoints disappeared" merely because the Service stops routing traffic to the Pod.

Behavior across NetworkPolicies/CNI and node-to-Pod traffic can vary by environment. Verify with real evidence before concluding a network policy blocks probes. A successful `kubectl port-forward` connection likewise does not prove the kubelet → Pod IP path works.

### Step 5: Fix the Root Cause and Roll Out Under Control

Prioritize fixing endpoints, bind ports, boot exceptions, missing config, or resource starvation first. If the issue is genuinely slow startup, add a `startupProbe` with an adequate budget; if readiness misfires during warm-up, fix how the app reports readiness. Tune timeouts/thresholds using measurements, then deploy via your environment's workflow.

When a rollout fails and impacts users, consider inspecting and rolling back:

```bash
kubectl describe deployment DEPLOY -n NS
kubectl rollout history deployment/DEPLOY -n NS
kubectl rollout undo deployment/DEPLOY -n NS
```

Only run `rollout undo` after identifying the target revision and evaluating impact; rolling back restores the previous revision, not broken external config/infra shared by both releases.

### Step 6: Prove Recovery

After the change, observe all of the following together:

- Pods transition to Ready, available replicas reach the desired count, and the rollout finishes.
- Restart counts **stop climbing** over a sufficiently long observation window; do not settle for one `Running` glance.
- No new probe failure Events appear, and corresponding boot errors disappear from logs.
- EndpointSlices contain ready endpoints and the Service handles real requests.
- Startup latency, health endpoint latency, CPU/memory, and app error rates remain within acceptable thresholds.

## 6. Example Deployment: Separating Startup, Readiness, and Liveness

Suppose `inventory-api` takes up to 90 seconds to initialize its cache. The app implements three routes with distinct semantics:

- `GET /startupz` returns `200` once baseline initialization finishes, and a non-success status beforehand.
- `GET /readyz` returns `200` when the API can accept requests; may return `503` while temporarily unable to serve.
- `GET /livez` returns `200` as long as the process is alive and not in an unrecoverable state.

Illustrative manifest (`registry.example.com/team/inventory-api:1.0.0` is a **placeholder**; substitute an image actually implementing the routes above):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/inventory-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: inventory-api
spec:
  selector:
    app: inventory-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Explanation of design choices:**

1. The `startupProbe` budget is around 120 seconds, exceeding the 90-second cold start with margin. During that window, readiness and liveness remain paused.
2. Once startup passes, readiness governs whether the Pod receives traffic. `successThreshold: 2` requires two consecutive successes after an unready period, dampening flapping during recovery.
3. Liveness probes a lightweight route without querying every external dependency. Three consecutive failures at 10-second intervals trigger a restart; exact timing depends on probe schedule and timeouts.
4. Probe ports use the name `http`, matching the named `containerPort`. Service `targetPort: http` uses the same name, reducing port-number mismatch bugs.
5. `requests` and `limits` are illustrative values; calibrate them using observed CPU/memory usage. CPU throttling or OOM can also cause probe failures.

Example commands in an existing namespace:

```bash
kubectl apply -n demo -f inventory-api.yaml
kubectl rollout status -n demo deployment/inventory-api --timeout=180s
kubectl get pod -n demo -l app=inventory-api -w
kubectl get endpointslice -n demo -l kubernetes.io/service-name=inventory-api
```

Save the manifest as `inventory-api.yaml` and substitute the image, endpoints, resources, and namespace for your environment before running. With the placeholder image unchanged, Pods cannot pull and the test **will fail to run**.

## 7. Four Practical Scenarios

### Scenario A: App Takes 75 Seconds to Boot, Yet Liveness Kills It Around 30 Seconds

**Symptoms:** `RESTARTS` climbs, logs always stop at "loading model/cache", Events show liveness failure followed by `Killing`. The app never gets far enough to open its liveness route.

**Cause:** Liveness kicks in too early, mistaking valid boot work for a wedged process. The restart loop ensures initialization never has enough effective time to finish.

**Remediation:** Add a startup probe targeting a route reflecting initialization completion; set `failureThreshold × periodSeconds` large enough for worst-case cold start plus margin; keep liveness to catch failures *after* boot. If startup still blows past the budget, investigate why boot slowed down rather than raising limits endlessly.

**Verification:** Time to startup completion stays inside budget; readiness transitions to Ready; restarts stop climbing during normal cold starts.

### Scenario B: Readiness Returns 503, Pod Keeps Running Without Restarts

**Symptoms:** `Running 0/1`, `RESTARTS 0`, Events report readiness returning `503`, Service lacks ready backends.

**Possible causes:** App has not finished warming up, connection pool is exhausted, or a mandatory dependency is temporarily unavailable. This may be readiness doing its job properly—shielding an unready Pod from traffic.

**Remediation:** Read the reason for 503 in logs/metrics, restore the dependency, or fix readiness logic. Keep liveness decoupled from recoverable dependency failures. If all replicas go NotReady due to one shared dependency, evaluate graceful degradation rather than mass restarts.

**Verification:** Readiness stabilizes, ready endpoints return, and requests through the Service succeed.

### Scenario C: Intermittent Timeouts Under Peak Load

**Symptoms:** `context deadline exceeded` Events appear during peak hours; some Pods lose readiness and liveness occasionally triggers restarts. Often accompanied by CPU throttling, GC pauses, or node overload.

**Possible causes:** Health endpoint contends for resources with heavy requests; `timeoutSeconds: 1` is too tight for operating conditions; or the app itself is saturated.

**Remediation:** Measure health endpoint latency; check CPU requests/limits, memory, GC, thread pools, node resources, and dependencies. Keep the health handler cheap and size timeouts/thresholds from latency distributions; never use higher timeouts to mask performance regressions.

**Verification:** Probes stop flapping under representative load, real requests meet latency/SLO targets, and restart counts stay flat.

### Scenario D: `CrashLoopBackOff` Due to OOM Rather Than Probes

**Symptoms:** `Last State: Terminated`, `Reason: OOMKilled`, restarts rise; probe Events may not appear at all.

**Cause:** The process exceeded its memory limit or encountered memory pressure and was killed. Raising `initialDelaySeconds` does not address the root cause.

**Remediation:** Inspect memory limits/requests, memory graphs, leaks, heap/caching, and traffic peaks. Adjust memory or code once backed by evidence, then monitor across multiple load cycles.

**Verification:** `OOMKilled` stops recurring, memory stabilizes, and readiness/liveness stay healthy.

## 8. Health Check Design Principles to Prevent Recurrence

### 8.1. Each Endpoint Should Have a Clear Contract

| Endpoint | What to Check | What to Avoid |
| --- | --- | --- |
| `/livez` | Whether the process can keep functioning and self-recover; fast, deterministic handler. | Querying external DBs/queues/HTTP services just to test if they are online. |
| `/readyz` | Whether the Pod meets prerequisites to serve routed requests right now. | Waiting on non-essential side systems; slow or expensive work on every probe. |
| `/startupz` | Whether config loading, listeners, caches/models, or mandatory init finished. | Returning `200` prematurely before critical startup steps complete. |

Not every application needs three separate URL paths, but the **semantics of the three probes must stay intact**. Sharing one endpoint between `startupProbe` and `livenessProbe` can be reasonable if that endpoint only succeeds once initialization genuinely completes.

### 8.2. Size Thresholds from Data, Not Guesswork

Measure at least cold-start time under load and with large caches/datasets; health endpoint latency during peak traffic; self-recovery time from transient blips; and restart/readiness transition frequency. Then:

- Startup: allow enough time for legitimate initialization while still catching stuck boots.
- Readiness: pull Pods out of traffic promptly when unable to serve, while avoiding flapping on minor blips.
- Liveness: restart only with strong evidence the process is unlikely to recover on its own; tolerate normal GC pauses/throttling.

`initialDelaySeconds` works well for short, predictable startups. For long or variable cold starts, `startupProbe` expresses the transition from "initializing" to "ready for liveness/readiness" much more cleanly.

### 8.3. Safe Operations When Modifying Probes

Changing probes alters kubelet's automated remediation behavior and can impact availability across the entire Deployment. Before rolling out, verify the manifest and endpoints against the matching app version; review `maxUnavailable`, `maxSurge`, and `progressDeadlineSeconds` per service fault tolerance. A Deployment exceeding `progressDeadlineSeconds` reports stalled progress—it **does not automatically roll back by default**.

Do not let health endpoints leak internal details; avoid returning stack traces, secrets, or detailed dependency info in probe responses. Use controlled logs/metrics for investigation. If authentication or special TLS is enabled on endpoints, verify the chosen probe mechanism actually supports that access pattern.

## 9. Self-Check Exercise

**Context:** A Deployment has 3 replicas. After a new release, `kubectl get pods` reports two Pods `Running 0/1` with zero restarts and one Pod in `CrashLoopBackOff` with `RESTARTS 6`. Readiness hits `/readyz`, liveness hits `/health`, and no startup probe is configured. The app takes 65–85 seconds to initialize after deploy.

Follow this sequence:

1. Use `describe pod` and `logs --previous` on the restarting Pod; look for `Killing` Events, `lastState`, and pre-termination logs. Do not assert a cause without evidence.
2. On the two `Running 0/1` Pods, check what code `readinessProbe` returns, whether the container opened its listener, and how EndpointSlice marks them.
3. If logs and Events confirm liveness kills before boot completes, propose a `startupProbe` budgeted above 85 seconds plus margin, targeting an endpoint that truly reflects startup completion.
4. If `/readyz` returns `503` due to a dependency, determine whether that dependency is mandatory for current requests; do not blindly move it into liveness.
5. After rolling out the fix, prove all 3 Pods are Ready, ready endpoints are populated, restarts stop increasing, and real requests succeed.

**Self-assessment questions:**

- Why does raising readiness `failureThreshold` alone not resolve `CrashLoopBackOff`?
- When can `startupProbe` pass while the Pod stays NotReady?
- Why can `curl localhost:8080` succeed while kubelet's HTTP probe gets `connection refused`?
- If all replicas fail readiness simultaneously because the database is down, what happens to traffic through the Service?
- What evidence separates a liveness restart, process self-exit, and `OOMKilled`?

**Reference answers:** Readiness does not restart containers; startup can finish while request-serving prerequisites remain unmet; kubelet probes the Pod IP rather than loopback; the Service loses normal ready backends when every Pod is NotReady; restart causes must be determined from `lastState`, Events, and previous-run logs.

## 10. Field Incident Checklist

- [ ] Identify namespace, Deployment, Pod/container, timestamp, and scope of impact.
- [ ] Separate `Running/Ready`, `CrashLoopBackOff`, newly replaced Pods, and container restarts.
- [ ] Capture `describe`, Events, `lastState`, `restartCount`, current logs, and `--previous`.
- [ ] Cross-check `startupProbe`, `readinessProbe`, and `livenessProbe` against actual endpoints/ports.
- [ ] Inspect cold-start duration, health endpoint latency, CPU/memory, OOMs, and dependencies.
- [ ] When Service gets no traffic, verify selector, `targetPort`, and `EndpointSlice.conditions.ready`.
- [ ] Fix root cause; derive startup budget and thresholds from operational metrics.
- [ ] Roll out/roll back under control; confirm Ready replicas, stable restarts, ready endpoints, and passing requests.

**Remember:** Kubernetes maintains desired state via controllers and kubelet, yet decisions on "alive", "ready", and "started" depend on the health-check contract provided by the application. Accurate diagnosis combines signals across **probes + container lifecycle + logs + Events + Service networking + resources**, then verifies via live workload behavior after the fix.
