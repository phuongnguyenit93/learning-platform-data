# Startup Probes for Applications Requiring Initialization Time

> **Chapter:** Health and Lifecycle  
> **Context:** Kubernetes orchestrates Pods toward desired state, but does not automatically know how long an application needs to load configuration, initialize a JVM, warm caches, build indexes, or finish preparation steps. If `livenessProbe` runs too early, the kubelet can repeatedly restart a process that is still initializing legitimately. **`startupProbe`** solves this by giving the application a bounded window to complete startup before standard readiness/liveness checks take over.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the purpose and behavior of `startupProbe`, `readinessProbe`, and `livenessProbe`.
2. Describe the kubelet's check sequence when a startup probe is configured, including waiting, success, failure, and container restart.
3. Design an endpoint reporting **initialization complete**, avoiding premature success and avoiding conflating startup with every business dependency.
4. Choose `periodSeconds`, `failureThreshold`, `timeoutSeconds`, and other parameters based on actual startup time distributions.
5. Deploy a Deployment with slow startup, inspect it with `kubectl`, and reproduce restarts when the startup window is too short.
6. Distinguish startup issues from image pulls, init containers, scheduling, OOM, application errors, and prolonged readiness failures.
7. Apply startup probes safely with rolling updates, multi-container Pods, Service traffic, HPA, and production operations.

---

## 1. Why Are Slow-Starting Applications Easily Restarted by Mistake?

Suppose a Java API performs these tasks at startup:

1. JVM starts and loads classes.
2. Dependency-injection framework wires beans.
3. Application reads configuration and fetches required information from another system.
4. Connection pools initialize; application warms data or caches.
5. HTTP server binds its port and completes required startup steps.
6. Application becomes ready to accept requests.

A newly created Pod **does not necessarily serve HTTP immediately**. If you configure a liveness check on the HTTP port too early, the outcome may be:

```text
0s     Container starts
5s     Liveness: connection refused
10s    Liveness: connection refused
15s    Liveness: connection refused
        → kubelet concludes container is not alive and restarts it
0s     New process starts over from scratch
...
```

If the application genuinely needs ~40 seconds to open its port, restarting every ~15 seconds ensures it **never reaches readiness**. Over multiple cycles, you will see `CrashLoopBackOff` and rising restarts even though the image, code, and resources may not be broken.

This is a failure caused by **poorly designed lifecycle probes**: liveness is asking "is the application healthy after stabilizing?" while the application is still finishing initialization.

### 1.1. Kubernetes Understands Only the Signals You Configure

The kubelet cannot guess whether an app is "loading", "warming up", or "hung". It executes the probes you declare and acts on their outcomes.

| Observation | Possible Meanings |
| --- | --- |
| TCP port not open yet | App is starting legitimately, hung, crashed, or misconfigured port |
| HTTP 503 | Service not ready yet, dependency error, or actively shedding traffic |
| HTTP 200 | Probe endpoint succeeded; **does not guarantee** end-to-end business logic works |
| Container `Running` | Container process is running; **does not mean** Pod is `Ready` |
| Pod has an IP | Network sandbox created; **does not mean** app endpoint is operational |
| Probe timeout | Could be CPU saturation, slow startup, network, HTTP handler, or too-short timeout |

For the kubelet to respond properly, **the application must expose semantically accurate signals** and operators must set thresholds based on real measurements.

### 1.2. A Startup Probe Is a Bounded "Guard Gate"

`startupProbe` is not meant to extend waiting indefinitely. It gives the application time to start and **prevents liveness/readiness from executing until the startup probe succeeds**. Once the startup probe exceeds its failure threshold, the kubelet terminates the container per probe mechanics and applies the Pod's restart behavior.

**Goal:** prevent false restarts caused by slow startup, **not** ignore genuine startup failures.

---

## 2. The Three Probe Types and How They Coordinate

### 2.1. Startup, Readiness, and Liveness Ask Different Questions

| Probe | Core Question | While Failing / Not Yet Succeeded | Effect |
| --- | --- | --- | --- |
| **`startupProbe`** | "Has the container finished starting up?" | Kubelet keeps retrying within allowed threshold; past threshold it terminates/restarts container per policy | Delays liveness and readiness until startup succeeds |
| **`readinessProbe`** | "Can the container accept new work right now?" | Container `Ready` status is not achieved | May prevent the Pod from being chosen as a ready Service endpoint |
| **`livenessProbe`** | "Is the container stuck badly enough to need a restart?" | After allowed failures, kubelet restarts the container | Recovers certain unresponsive states |

The three probes **do not replace one another**:

- **Startup:** primarily handles the *one-time phase when a container begins running*.
- **Readiness:** can toggle back and forth between passing and failing **throughout the container's lifetime**.
- **Liveness:** should fail only when restarting the container is the right response.

Kubernetes does not verify business logic, transactions, or output quality unless your probe endpoints reflect those issues.

### 2.2. Sequence When `startupProbe` Is Present

```mermaid
flowchart TD
    A["Kubelet starts container"] --> B["Execute startupProbe"]
    B --> C{"Startup succeeded?"}
    C -->|Not yet, retries remaining| D["Wait for next period"]
    D --> B
    C -->|Failed past threshold| E["Terminate container per probe mechanics"]
    E --> F["Restart/backoff per Pod and kubelet"]
    F --> A
    C -->|Yes| G["Stop startupProbe for this run"]
    G --> H["Enable readinessProbe and livenessProbe if configured"]
    H --> I{"Readiness passed?"}
    I -->|Not yet| J["Pod not ready to serve per readiness rules"]
    I -->|Yes| K["Container Ready; Pod evaluates other conditions"]
    J --> H
    K --> H
```

This diagram is simplified; post-startup probes run on their own independent schedules rather than liveness and readiness always firing together at one instant. A new container after a restart must pass the startup probe **all over again from the beginning**.

**Important rule:** Once the startup probe **succeeds**, the kubelet **stops running the startup probe for that container instance**. If the application later becomes temporarily unable to handle traffic, readiness/liveness are the appropriate mechanisms to react.

### 2.3. Reading Along a Timeline

Suppose an application needs ~40 seconds to return HTTP 200 on `/startup`, configured with:

```yaml
startupProbe:
  httpGet:
    path: /startup
    port: 8080
  periodSeconds: 5
  failureThreshold: 12
```

Interpretation:

```text
Container started
   |
   | 0–40s: startupProbe not yet succeeding, kubelet keeps probing
   |        readiness/liveness are not active yet
   |
   | ~40s: /startup returns success
   |        startupProbe ends for this run
   v
Readiness/liveness begin checking on schedule
   |
   +-- /ready succeeds → container may be marked Ready
   |
   +-- /live fails past threshold → kubelet restarts container
```

`12 × 5 = 60 seconds` is a **practical estimate** for the startup budget, **not an exact second-by-second real-time deadline**. `initialDelaySeconds`, first-check timing, `timeoutSeconds`, kubelet scheduling, and probe execution time all affect observed timestamps.

### 2.4. Why Simply Increasing `initialDelaySeconds` on Liveness Isn't Always Optimal

You might try:

```yaml
livenessProbe:
  httpGet:
    path: /live
    port: 8080
  initialDelaySeconds: 60
```

This delays **by wall-clock time** without observing whether the app has actually finished starting. If the app starts in 10 seconds, liveness still waits; if another run needs 90 seconds, liveness may check too early.

With `startupProbe`, you define a **maximum budget** and stop waiting as soon as the startup signal passes. This is the better option for applications with noticeably variable startup times.

Do not set large `initialDelaySeconds` delays on both startup and liveness without understanding the result, as it can unintentionally make failure detection far too slow.

---

## 3. Designing a Startup Endpoint That Reflects Real State

### 3.1. What Should `/startup` Return?

A good startup endpoint returns success once the application has finished the mandatory steps required to transition into its operational phase, such as:

- Required configuration and dependency injection completed.
- Web server and critical processing threads initialized.
- Mandatory initialization tasks **for this process** finished.
- Application is capable of entering normal readiness/liveness checks.

While incomplete, the endpoint should return a **non-success** code or not yet accept connections on the port (depending on architecture). Once startup succeeds, that endpoint generally does not need to measure ongoing state.

**Do not** return HTTP 200 merely because the socket opened if mandatory startup steps are still running and the process cannot transition into operation yet.

### 3.2. Distinguishing Startup From Readiness With Dependencies

Consider an `orders` service with three steps:

1. Load configuration and build the HTTP router.
2. Initialize connection pools/background components.
3. Connect to the database to serve orders.

Several valid designs exist:

- `/startup` succeeds only when **mandatory unskippable initialization steps** finish.
- `/ready` returns success when the API **can reasonably accept new requests**; this may factor in critical dependencies depending on architecture.
- `/live` reflects that the process is alive and able to recover **without restarting**.

If the database briefly drops for 10 seconds, it may be reasonable for `/ready` to fail while `/live` continues succeeding. When connectivity returns, the Pod becomes `Ready` again **without restarting**.

If you make `/live` directly depend on the database, a database outage can restart every Pod simultaneously, increasing recovery load and prolonging the outage. **Liveness should generally be a stable signal focused on process state.**

### 3.3. Do Not Turn Startup Probes Into a Tool for Hiding Bugs

Things that cannot be solved merely by increasing `failureThreshold`:

- `ImagePullBackOff`: container is not running because the image could not be pulled.
- `FailedScheduling`: Pod has not been assigned to a node.
- Init container failure: app container has not started yet.
- `OOMKilled`: insufficient memory during startup.
- Wrong port or path configured: probe always fails even though the app is healthy.
- Deadlock or permanently stuck migration.
- Unrecoverable dependency connection due to wrong credentials.
- `FailedMount`: Pod cannot mount a required volume.

Increasing the startup budget only makes sense when the application **genuinely needs more time** and there is evidence it will finish within an acceptable limit.

### 3.4. Choosing Between HTTP, TCP, Exec, and gRPC

Kubernetes supports different check mechanisms for startup probes.

| Probe Type | Example | When to Use | Points to Watch |
| --- | --- | --- | --- |
| HTTP GET | `httpGet: {path: /startup, port: 8080}` | App has a status-reporting endpoint | Verify port/path and HTTP response semantics |
| TCP socket | `tcpSocket: {port: 8080}` | Opening the port is a meaningful startup signal | TCP connect success does not prove app logic is ready |
| Exec | `exec: {command: [...]}` | State can be evaluated by an in-container script/binary | Command must exist in image; keep timeout reasonable and avoid excessive resource usage |
| gRPC | `grpc: {port: 50051}` | App supports the gRPC Health Checking Protocol | Requires gRPC health endpoint, numeric port, and cluster support |

HTTP example:

```yaml
startupProbe:
  httpGet:
    path: /internal/startup
    port: http
  periodSeconds: 5
  failureThreshold: 24
```

TCP example:

```yaml
startupProbe:
  tcpSocket:
    port: 5432
  periodSeconds: 5
  failureThreshold: 12
```

Exec example:

```yaml
startupProbe:
  exec:
    command:
      - sh
      - -c
      - test -f /run/app-started
  periodSeconds: 5
  failureThreshold: 12
```

gRPC example:

```yaml
startupProbe:
  grpc:
    port: 50051
    service: startup
  periodSeconds: 5
  failureThreshold: 12
```

The snippets above are **configuration fragments**, not standalone Pod manifests. For gRPC, the service name must match how the application implements gRPC health checks; gRPC probes do not support named ports like HTTP probes. Exec may fail on distroless images lacking `sh`; HTTP/gRPC are often more convenient.

**HTTP quirk:** the kubelet treats HTTP response codes 200–399 as success under HTTP probe rules. Therefore, avoid accidentally returning a 302 redirect to a login page if that is not your intended startup signal; use a simple internal endpoint with clear semantics that requires no sensitive data access.

---

## 4. Startup Probe Parameters and Budget Calculation

Sample configuration:

```yaml
startupProbe:
  httpGet:
    path: /startup
    port: http
  initialDelaySeconds: 0
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 24
  successThreshold: 1
```

### 4.1. Parameter Table

| Field | Practical Meaning | Selection Guidance |
| --- | --- | --- |
| `httpGet`/`tcpSocket`/`exec`/`grpc` | Check type and success criterion | Based on how the app signals startup completion |
| `initialDelaySeconds` | Initial delay before the probe becomes active | Often 0 if the probe is lightweight |
| `periodSeconds` | Interval at which the kubelet attempts the probe | 5–10 seconds is a reference range; measure and tune |
| `timeoutSeconds` | Max time to wait for **one probe attempt** before counting it failed | Must suffice under high node load; avoid overly short values |
| `failureThreshold` | Consecutive failures allowed before declaring startup failed | Based on worst-case valid startup time |
| `successThreshold` | Consecutive successes required | Startup and liveness require value 1 |

Not every setting behaves identically across all versions/mechanisms; verify against your cluster's Kubernetes API validation before using special values.

### 4.2. Estimation Formula

Approximate startup budget when no initial delay is configured:

\[
T_{\text{startup}} \approx \text{failureThreshold} \times \text{periodSeconds}
\]

Example:

```text
periodSeconds     = 5
failureThreshold  = 24

Reference budget ≈ 24 × 5 = 120 seconds
```

If `initialDelaySeconds` is non-zero, initial check timing includes that delay. `timeoutSeconds`, first probe timing, and kubelet scheduling also affect it. **Do not treat this formula as a hard real-time deadline** to claim a Pod will be restarted at exactly second 120.

### 4.3. Using Measurements to Choose the Budget

Suppose operations measured 200 recent startups:

| Illustrative Metric | Time |
| --- | ---: |
| P50 | 18s |
| P95 | 43s |
| P99 | 67s |
| Slowest valid run | 76s |
| Max target for valid startup | 90s |

An initial selection:

```yaml
startupProbe:
  httpGet:
    path: /startup
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 18
```

`18 × 5 ≈ 90 seconds` is a reference window. Operations should re-measure when changing images, increasing data warm-up, changing node classes, or altering storage/network conditions. You must also weigh **acceptable failure detection time**: setting 30 minutes could mask genuine initialization errors that need early detection.

### 4.4. Reasonable Budgets Depend on the Application

- Small Go API: startup is usually short; avoid needlessly huge budgets.
- JVM/Spring Boot with many beans, class loading, or JIT warm-up: may need a larger window, especially on CPU-constrained nodes.
- AI application loading models from disk/network: startup can be long and variable; separate downloading, init, and warm-up where possible.
- Services building indexes or reading large datasets: measure against real data.
- Data Jobs: check whether a Job model, init container, or startup probe is appropriate; **do not** use a startup probe to force a long-running Job to complete.

No single parameter set fits every application.

### 4.5. `timeoutSeconds` Is Not Total Startup Time

Suppose `/startup` usually responds in 100 ms but occasionally takes 3 seconds under high CPU load. If `timeoutSeconds: 1`, the kubelet may log `context deadline exceeded` even though the process is nearly done starting up. Inspect actual response times, the probe handler, and node load before raising `failureThreshold`.

Conversely, raising timeout very high can slow detection of a genuinely hung startup. Keep endpoints lightweight without heavy database queries or large data compression on every probe call.

---

## 5. Hands-On Lab: Deployment Simulating Slow Startup

This lab uses a simple Python HTTP server that **intentionally sleeps 35 seconds before opening its port**. The goal is to observe `startupProbe` protecting the application from premature restarts.

> Run on a test cluster where you have permission to create Namespaces, Deployments, and Services. Check `kubectl config current-context` before applying. This image and HTTP server are for educational use, not production security/performance standards.

### 5.1. Full Manifest

Save as `startup-probe-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: startup-probe-lab
  labels:
    purpose: pod-health-training
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: slow-api
  namespace: startup-probe-lab
spec:
  replicas: 1
  revisionHistoryLimit: 3
  progressDeadlineSeconds: 240
  selector:
    matchLabels:
      app: slow-api
  template:
    metadata:
      labels:
        app: slow-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: python:3.12-alpine
          command: ["python", "-u", "-c"]
          args:
            - |
              import os
              import time
              from http.server import BaseHTTPRequestHandler, HTTPServer

              delay = int(os.environ.get("STARTUP_DELAY_SECONDS", "35"))
              print(f"Simulating startup for {delay} seconds", flush=True)
              time.sleep(delay)
              print("Startup complete; binding port 8080", flush=True)

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path in ("/startup", "/ready", "/live"):
                          self.send_response(200)
                          self.send_header("Content-Type", "text/plain")
                          self.end_headers()
                          self.wfile.write(b"ok\n")
                      else:
                          self.send_response(404)
                          self.end_headers()

              HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: STARTUP_DELAY_SECONDS
              value: "35"
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 128Mi
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 12
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: slow-api
  namespace: startup-probe-lab
spec:
  type: ClusterIP
  selector:
    app: slow-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Why does this example fit the lesson goal?**

1. The runtime starts the container, but Python **does not open port 8080 for the first 35 seconds**.
2. The startup probe calls `/startup` roughly every 5 seconds with a failure threshold of 12: an estimated ~60-second window, larger than the 35-second delay.
3. While startup has not succeeded, liveness and readiness do not run; the process has time to finish the delay.
4. Once the HTTP server starts listening, `/startup` returns 200; the kubelet transitions to monitoring `/live` and `/ready`.
5. After readiness passes, the Pod can join as a ready endpoint of the Service.
6. `progressDeadlineSeconds: 240` gives the Deployment more time to observe rollout progress; it **does not replace** startup probe timing/thresholds.

`python:3.12-alpine` is a mutable image tag. In production, use an image built and tested from a trusted source, pinned by digest, running an HTTP server suited to production. This simple HTTP server intentionally omits authentication, persistence, and multi-worker handling.

### 5.2. Before Applying: Check Context and Permissions

```bash
kubectl config current-context
kubectl config get-contexts

kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n startup-probe-lab
kubectl auth can-i create services -n startup-probe-lab
```

Note that the new namespace may not exist yet when running `can-i` against it; this command checks authorization without creating resources. When using a multi-document manifest containing both a Namespace and a Deployment, server-side dry-run may fail if the namespace is not yet persisted. If server-side validation is needed, separate namespace creation or use an existing test namespace.

### 5.3. Deploy and Observe During the First 35 Seconds

```bash
kubectl apply -f startup-probe-demo.yaml
kubectl -n startup-probe-lab get deployment,replicaset,pods,service
kubectl -n startup-probe-lab get pods -w
```

In another terminal:

```bash
kubectl -n startup-probe-lab rollout status deployment/slow-api \
  --timeout=180s
```

A possible observation sequence:

```text
0s     Pod scheduled to node; image pulled, container starts
~5s    Startup probe: connection refused
~10s   Startup probe: connection refused
~20s   Startup probe: connection refused
~35s   Python HTTP server starts listening
~40s   Startup probe: success
~40s+  Readiness and liveness begin; Pod becomes Ready
```

These timestamps are **illustrative only**, not an exact probe schedule. Image pull speed, scheduling, and kubelet scheduling can change real timings.

### 5.4. Inspect Logs and Pod Events

```bash
kubectl -n startup-probe-lab get pods -l app=slow-api -o wide
kubectl -n startup-probe-lab logs deployment/slow-api -c api --timestamps

kubectl -n startup-probe-lab describe deployment slow-api
kubectl -n startup-probe-lab get events --sort-by=.lastTimestamp
```

Retrieve the actual Pod name before inspecting details:

```bash
kubectl -n startup-probe-lab get pods -l app=slow-api
kubectl -n startup-probe-lab describe pod ACTUAL_POD_NAME
```

Application logs show two key lines:

```text
Simulating startup for 35 seconds
Startup complete; binding port 8080
```

Events may show startup probe failures while the port was not yet open. **A few probe failures within the permitted window do not prove a broken Pod**, provided startup eventually succeeds without unwanted container restarts.

### 5.5. Test Access via the Service

Once the Pod is Ready:

```bash
kubectl -n startup-probe-lab get service slow-api
kubectl -n startup-probe-lab get endpointslices \
  -l kubernetes.io/service-name=slow-api

kubectl -n startup-probe-lab port-forward service/slow-api 8080:80
```

In another terminal on the same machine:

```bash
curl -i http://127.0.0.1:8080/ready
curl -i http://127.0.0.1:8080/live
curl -i http://127.0.0.1:8080/startup
```

Expect HTTP 200 and body `ok` after startup. `port-forward` is a temporary debugging tunnel through the Kubernetes API and **does not prove** the service is public, has an Ingress, or has a valid TLS certificate. Stop port-forward with `Ctrl+C`.

### 5.6. Comparing Container Status Before and After Startup

A Pod with `startupProbe` exposes the `started` field in container status. You can read it with:

```bash
kubectl -n startup-probe-lab get pods -l app=slow-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{range .status.containerStatuses[*]}{.name}{" started="}{.started}{" ready="}{.ready}{" restarts="}{.restartCount}{"\n"}{end}{end}'
```

- While the startup probe has not succeeded, the container's `started` field is typically `false`.
- After the startup probe succeeds, `started` becomes `true` for that run.
- `ready` may remain `false` until the readiness probe succeeds.
- `restartCount` increments when a container actually restarts; an individual probe failure **does not equal** a restart.

Exact output details depend on API/runtime versions and observation timing.

---

## 6. Controlled Experiment: Startup Window Too Short

After section 5 succeeds, you can intentionally configure an insufficient threshold to observe the restart loop.

> Perform this only in the lab namespace; changing a probe triggers a new Pod rollout. Keep the original manifest to restore later. Never induce deliberate failures in production.

### 6.1. Adjust Startup Threshold in the Manifest

Change **only** the following section in `startup-probe-demo.yaml`:

```diff
           startupProbe:
             httpGet:
               path: /startup
               port: http
             periodSeconds: 5
             timeoutSeconds: 2
-            failureThreshold: 12
+            failureThreshold: 3
```

The app still requires `STARTUP_DELAY_SECONDS=35`, but the reference window is now only ~15 seconds. A new Pod will typically be terminated and restarted before the HTTP server can bind its port.

```bash
kubectl apply -f startup-probe-demo.yaml
kubectl -n startup-probe-lab get pods -w
```

In another terminal:

```bash
kubectl -n startup-probe-lab get events --sort-by=.lastTimestamp
kubectl -n startup-probe-lab get pods -l app=slow-api -o wide
```

As the new Pod restarts, you may observe `restartCount` climbing and a waiting state with reason `CrashLoopBackOff` during backoff intervals. **Not** every check will display this exact sequence because states change over time.

### 6.2. Verify the Cause Instead of Guessing

```bash
kubectl -n startup-probe-lab get pods -l app=slow-api
kubectl -n startup-probe-lab describe pod ACTUAL_POD_NAME

kubectl -n startup-probe-lab logs ACTUAL_POD_NAME \
  -c api --previous --timestamps
```

Replace `ACTUAL_POD_NAME` with the current Pod name. `--previous` only holds data when a prior container instance existed and logs are still available.

Cross-check:

- Is the probe checking `/startup:8080` as intended?
- Do Events mention startup probe failures?
- Did the process print `Simulating startup for 35 seconds` without printing `Startup complete` before being terminated?
- Did the kubelet restart due to probe thresholds, or did the container exit from another error?
- If `OOMKilled`, `ImagePullBackOff`, or `FailedMount` appears, **the root cause is not simply the startup budget**.

### 6.3. Recover Properly

Set `failureThreshold` back to 12 in the source file and reapply:

```bash
kubectl apply -f startup-probe-demo.yaml
kubectl -n startup-probe-lab rollout status deployment/slow-api \
  --timeout=180s
kubectl -n startup-probe-lab get pods -l app=slow-api
```

If the Deployment still has an old Ready Pod, a rolling update may keep the old Pod running while the new Pod fails; this reduces disruption when strategy and capacity allow. Do not confuse **an old Pod still running** with **the new version rolling out successfully**.

---

## 7. How Startup Probe Differs From `initialDelaySeconds`, Init Containers, and Readiness

### 7.1. `initialDelaySeconds` in Liveness

Liveness-only approach:

```yaml
livenessProbe:
  httpGet:
    path: /live
    port: 8080
  initialDelaySeconds: 60
  periodSeconds: 10
  failureThreshold: 3
```

Liveness must wait at least ~60 seconds before starting checks, even if the application is ready much earlier.

Combined startup + liveness approach:

```yaml
startupProbe:
  httpGet:
    path: /startup
    port: 8080
  periodSeconds: 5
  failureThreshold: 24

livenessProbe:
  httpGet:
    path: /live
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
```

Here, liveness activates **after startup succeeds**, rather than relying solely on a fixed delay. Maximum length is bounded by the startup budget so an indefinitely stuck startup is not hidden.

### 7.2. Init Containers: Work Before the App Container Starts

Standard init containers run **before** app containers and must complete successfully in their declared order. Example:

```yaml
spec:
  initContainers:
    - name: prepare-config
      image: busybox:1.36
      command:
        - sh
        - -c
        - echo configured > /data/configured
      volumeMounts:
        - name: shared
          mountPath: /data
  containers:
    - name: app
      image: example.invalid/app:1.0
      volumeMounts:
        - name: shared
          mountPath: /data
  volumes:
    - name: shared
      emptyDir: {}
```

This example shows structure only; `example.invalid` is a placeholder image. Init containers suit **preparation tasks that run to completion**. Startup probes are for **app containers that are running but have not finished initializing**.

Distinguish clearly:

- While a Pod is still in the init phase, the app container has not started; the app's startup probe cannot run yet.
- If init keeps failing, fix the init container/initialization condition; raising the app startup probe's `failureThreshold` will not help.
- Init containers can run again whenever a new Pod is created; avoid placing non-idempotent data migrations in init containers across every replica.
- Some **native sidecar** patterns use restartable init containers with distinct lifecycles; check your cluster's capabilities and container semantics.

### 7.3. Readiness Can Fail Later Without Restarting

Suppose a container passed startup. Ten minutes later, the database disconnects for 20 seconds:

```text
Startup:   Already succeeded once
Readiness: Can go False → True when dependency recovers
Liveness:  Stays True if process is not stuck
Container: Does not need to restart just for a transient DB outage
```

This is why startup probes do not replace readiness. Startup probes stop checking for the rest of the container run once they succeed.

### 7.4. Startup Is Not a Cross-Service Ordering Mechanism

If `orders` needs `payments` and `database`, `orders`'s startup probe does not ensure those two services are scheduled or open their ports first. Applications need:

- Proper retry/backoff, timeouts, connection pooling, and circuit breakers.
- Readiness reflecting serving capacity when critical dependencies fail.
- Queue/data handling that avoids duplicate processing and transaction errors.
- Independent HA and autoscaling contracts per service.

Do not adopt "always wait 5 minutes for the database before starting" as a blanket rule; how to handle dependencies depends on whether the application **can** operate degraded or reconnect when dependencies appear later.

---

## 8. JVM, Spring Boot, and Long Warm-Up Applications

### 8.1. JVM Context

A Java service may experience longer startup times due to:

- Large classpaths, many dependencies, and framework setup.
- Hibernate/JPA metadata, connection pools, and schema checks.
- Loading certificates/keys or security configs.
- Cache warm-up, initial data reads, local index creation.
- Low CPU limits slowing class loading and initialization.
- Cold nodes, slow networks, or high-latency storage.

Measure startup in a production-like environment, not just a laptop. Overly tight requests/limits can make startup abnormally slow; raising the startup budget without checking CPU throttling only hides the problem.

### 8.2. Separating Endpoints With Spring Boot Actuator

Spring Boot Actuator supports health groups for liveness and readiness when enabled and configured appropriately. Common paths are:

```text
/actuator/health/liveness
/actuator/health/readiness
```

This is **not a guarantee** that every Spring Boot app exposes those exact paths by default: it depends on version, dependencies, management port/context path config, and health probe settings.

For startup, you can:

- Write a dedicated `/internal/startup` endpoint that returns success only after mandatory steps complete.
- Use a sufficiently reliable health signal if the framework supports it and is properly configured.
- Do not assume `/actuator/health/startup` exists by default in every Spring Boot version.

Example Deployment probe section:

```yaml
ports:
  - name: management
    containerPort: 8081

startupProbe:
  httpGet:
    path: /internal/startup
    port: management
  periodSeconds: 5
  timeoutSeconds: 3
  failureThreshold: 36

readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: management
  periodSeconds: 5
  timeoutSeconds: 3
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: management
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3
```

This is a **Pod container spec snippet**, not a complete manifest. Management port 8081 is valid only if the application actually listens there. If an independent management server can stay healthy while the main HTTP server is hung, design readiness to test the actual serving path to avoid "green probe, red app".

### 8.3. When Not to Wait for Every Warm-Up Task Before Passing Startup

Not every warm-up step is mandatory:

- **Mandatory:** cannot handle any request without key configs or primary indexes.
- **Can serve degraded:** cache is cold, yet the API can still serve accurate results from the database with higher latency.
- **Can run in background:** loading optional data, building secondary caches, connecting to non-essential services.

The startup probe should succeed once **essential initialization finishes**. Readiness and metrics govern when full-quality traffic arrives. Making startup wait for non-critical background jobs can slow rollouts or delay Pod replacement during node failures.

### 8.4. Avoiding Repeated Migrations Per Replica

A 5-replica Deployment means 5 Pods can start concurrently. If each Pod runs database migrations without locking/idempotency and blocks startup on them, the system may suffer:

- Schema lock contention.
- Deadlocks or timeouts.
- Abnormally slow startup.
- Simultaneous restarts when the startup budget expires.
- Disruption to the old version still serving during a rolling update.

Consider running migrations via a Job or a separate release step with explicit concurrency control and schema compatibility. Startup probes are not a cluster-wide one-time migration orchestrator.

---

## 9. Rolling Updates, Services, and Availability Budgets

### 9.1. How Does a Startup Probe Affect Rollouts?

When a Deployment updates its image, Kubernetes typically creates new Pods according to the configured strategy. A new Pod may:

1. Be created from the new Pod template.
2. Wait for the scheduler to assign a node and the runtime to pull the image.
3. Run init containers if present.
4. Start the app container.
5. Pass the startup probe.
6. Pass the readiness probe and any other readiness conditions.
7. Count toward `Ready`/`Available` replicas per controller rules.

**Deployment rollout success does not rely on HTTP startup alone.** Passing `startupProbe` merely unlocks normal probes; the app can still fail readiness due to dependencies or business errors.

### 9.2. Three Different Time Budgets

| Mechanism | What Duration Does It Measure? | Effect When Exhausted |
| --- | --- | --- |
| `startupProbe` budget | Time the app container has to pass startup | Kubelet terminates/restarts container after enough failures |
| Deployment `progressDeadlineSeconds` | Time the Deployment waits to observe rollout progress per controller | May set `Progressing=False`, reason `ProgressDeadlineExceeded`; **does not auto-rollback** |
| Pod `terminationGracePeriodSeconds` | Time for graceful termination when a Pod/container stops | After grace period, processes may be force-killed |

These budgets **do not replace one another**. A large `progressDeadlineSeconds` does not stop the kubelet from restarting a container on startup failure. Conversely, a large startup budget does not stop the Deployment from reporting stalled rollout progress if its deadline is unsuitable.

### 9.3. `maxUnavailable`, `maxSurge`, and Old Pods

To reduce disruption:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

This allows creating extra Pods within the surge limit and maintains available Pods per the strategy, **when capacity and conditions permit**. If new Pods take several minutes to start, old Pods may have to stay up longer. However, if the cluster lacks resources for surge, the rollout may slow down or wait for capacity.

On systems with HA requirements:

- Measure P95/P99 startup times on cold nodes with uncached images.
- Consider `minReadySeconds` if a Pod must stay Ready for a period before being counted Available.
- Ensure resource requests/limits are evidence-based.
- Treat PodDisruptionBudget as part of voluntary disruption control, **not** a guarantee against all downtime.
- Measure SLIs/SLOs during and after rollout, not just `kubectl rollout status`.

### 9.4. Services Do Not Know Whether Endpoints Are Business-Valid

Services generally select Pods via labels/EndpointSlices and readiness. While startup has not finished, the container is not considered ready to serve, so the Pod should not receive traffic through normal Service routing.

However:

- A semantically broken `/ready` probe returning 200 can still admit an unready Pod to traffic.
- Direct Pod IP access, port-forwarding, or special endpoint policies do not necessarily match normal Service behavior.
- Settings like `publishNotReadyAddresses` or custom controllers can alter semantics.
- Load balancers/Ingresses introduce their own health checks and update latencies.

Therefore, test the real request path: Client → Ingress/Gateway/Service → Pod → dependency.

---

## 10. Startup Probes in Multi-Container Pods

A Pod can contain an app, a proxy, and helper agents. **Probes are configured at the container level**; there is no single Pod-wide `startupProbe`.

Example:

```yaml
spec:
  containers:
    - name: app
      image: example.invalid/app:1.0
      startupProbe:
        httpGet:
          path: /startup
          port: 8080
        periodSeconds: 5
        failureThreshold: 24
      readinessProbe:
        httpGet:
          path: /ready
          port: 8080
        periodSeconds: 5
    - name: proxy
      image: example.invalid/proxy:1.0
      readinessProbe:
        tcpSocket:
          port: 15000
        periodSeconds: 5
```

This is a **structural illustration snippet**; `example.invalid` is not runnable. Important points:

1. `app`'s startup probe controls only when **container `app`'s** liveness/readiness probes activate.
2. `proxy`'s readiness runs on its own cycle; it does not automatically wait for `app`'s startup probe unless coordinated by design.
3. Pod readiness derives from **container states and applicable readiness conditions**; one unready container can keep the Pod unready.
4. Containers in the same Pod typically share a Pod IP/network namespace; avoid configuring two containers to bind the same address/port.
5. If stricter startup ordering is needed, consider init containers or native sidecars/restartable init containers as supported by the cluster, alongside retries/readiness.

### 10.1. Probing the "Right Container, Right Port"

HTTP/TCP probes executed by the kubelet target the configured Pod address/port directly, rather than routing through a Service. In multi-container Pods, the **shared network namespace** makes "which container owns this port" an application convention. Declaring `containerPort` alone does not enforce which process listens there.

For example, suppose a proxy serves user requests on port 15000 and the app listens on 8080. If `app`'s startup probe checks 15000 and the proxy becomes ready first, the kubelet may conclude **app has started** while the app is still initializing. Pick endpoints and ports carrying the genuine signal of the target container.

### 10.2. Init Containers and Sidecars

- **Standard init containers:** must finish before app containers start. App startup probes cannot run until init completes.
- **Standard sidecars in `containers[]`:** share the app container lifecycle with their own probes.
- **Restartable init/native sidecars:** have distinct startup, readiness, and shutdown rules; check your specific cluster API/schema.
- **Ephemeral containers:** meant for debugging, not as replacements for workload startup probes in production.

In Jobs, avoid infinite helper containers configured as standard app containers if they can prevent Job completion; that is a different lifecycle problem than startup probes.

---

## 11. Troubleshooting When Startup Probes Keep Failing

### 11.1. Evidence-Based Isolation Procedure

When a Pod is not Ready or containers restart:

1. **Has the Pod been assigned a node?** If `Pending` with `FailedScheduling`, check capacity, taints/tolerations, affinity, or volumes before touching probes.
2. **Was the image pulled?** `ErrImagePull`/`ImagePullBackOff` belongs to image/registry/credentials and node networking.
3. **Did init finish?** `Init:CrashLoopBackOff` requires reading init logs/Events.
4. **Did the container start and fail probes?** Read Pod Events, probe path/port/type/timeout, and app logs.
5. **Is there `OOMKilled`, a non-zero exit code, or a panic?** Check memory requests/limits, resource usage, config, and stack traces.
6. **Is the app genuinely starting slowly or stuck?** Compare log timestamps, progress markers, and dependencies.
7. **After startup passes, does readiness succeed?** If startup succeeds yet the Pod stays unready, focus on readiness and dependencies.
8. **Is it happening during a rollout?** Read Deployment conditions, Available replicas, and `progressDeadlineSeconds`.

### 11.2. Observation Commands

```bash
kubectl -n startup-probe-lab get deployment,pods -o wide
kubectl -n startup-probe-lab describe deployment slow-api
kubectl -n startup-probe-lab get events --sort-by=.lastTimestamp

# Pick the actual Pod name:
kubectl -n startup-probe-lab get pods -l app=slow-api
kubectl -n startup-probe-lab describe pod ACTUAL_POD_NAME

# Current and previous container logs (if available)
kubectl -n startup-probe-lab logs ACTUAL_POD_NAME \
  -c api --timestamps --tail=100

kubectl -n startup-probe-lab logs ACTUAL_POD_NAME \
  -c api --previous --timestamps --tail=100
```

If Metrics Server is installed and permissions allow:

```bash
kubectl top pods -n startup-probe-lab
kubectl top nodes
```

`kubectl top` **is not always available**; it depends on the Metrics API. For Java apps, supplement with GC metrics, heap, CPU throttling, startup duration, restart counts, and connection pool metrics from your observability tools.

### 11.3. Symptom → Likely Cause Table

| Symptom | First Suspect | Recommended Action |
| --- | --- | --- |
| `Startup probe failed: connection refused` | HTTP server not open yet, wrong port/bind address, app crashed | Cross-check startup timestamps, port, and command |
| `Startup probe failed: HTTP probe failed with statuscode: 503` | Endpoint not yet permitting startup or dependency unmet | Check endpoint logic and what step is waiting |
| Probe timeout | Slow handler, CPU throttling, overloaded node, or network | Measure latency, inspect `timeoutSeconds` and resources |
| `CrashLoopBackOff` after startup failures | Startup window too short or app genuinely hung | `describe pod`, `logs --previous`, compare startup duration |
| `OOMKilled` | Process exceeded memory limit or node pressure | Check resource limits/usage/heap; do not merely raise probe threshold |
| `ErrImagePull`/`ImagePullBackOff` | Unable to pull image | Check registry, image ref, Secret, and node network |
| `Init:CrashLoopBackOff` | Init script/container failed | Read init logs and Events; do not tune app startup probe |
| Startup passed yet Pod is NotReady | Readiness probe / Pod conditions / dependency | Inspect `containerStatuses`, readiness, and Service endpoints |
| Pod Ready yet user requests fail | Probe lacks semantics, Service/Ingress/app/dependency issue | Test real request path, logs/traces/SLIs |
| Rollout `ProgressDeadlineExceeded` | Deployment not progressing fast enough | Check capacity, startup, readiness, `progressDeadlineSeconds` |
| New Pod never schedules | Insufficient nodes, taints/affinity/quota | Read `FailedScheduling`; do not blame startup probe |
| Startup P99 spikes suddenly after release | Image, config, warm-up, CPU, I/O, dependency | Diff release, runtime metrics, startup profiling |

This table guides **investigation priority**, not definitive conclusions. An HTTP 503 may be legitimate startup behavior or a prolonged app bug; gather evidence from logs/metrics.

### 11.4. Why `CrashLoopBackOff` Is Not a Pod Phase

Kubernetes defines Pod phases such as `Pending`, `Running`, `Succeeded`, `Failed`, and `Unknown`; `CrashLoopBackOff` typically appears as a **container waiting reason** shown by `kubectl get pods`. Read both:

```bash
kubectl -n startup-probe-lab get pod ACTUAL_POD_NAME -o yaml
```

and check:

```text
status.containerStatuses[].state
status.containerStatuses[].lastState
status.containerStatuses[].restartCount
status.containerStatuses[].started
status.containerStatuses[].ready
```

Do not confuse `phase=Running` with `Ready=True`, nor confuse probe failure counts with container restart counts.

---

## 12. Real-World Scenarios and Design Patterns

### 12.1. Spring Boot Takes 80 Seconds on a Cold Node

**Context:** Runs take 15 seconds on a laptop, yet production startup P99 reaches ~80 seconds after node/image changes.

- Set the startup budget based on production distribution, e.g., ~120 seconds, and monitor continuously.
- Measure CPU throttling, heap, GC, class loading, and bean initialization times.
- Use a meaningful HTTP startup endpoint; do not rely solely on TCP port open if the Spring context is not ready yet.
- Configure readiness for request serving; keep liveness independent of short database outages.
- Evaluate Deployment rollout deadlines and availability budgets against replica counts.

**Avoid:** setting liveness 3 × 5 seconds and repeatedly restarting an 80-second app.

### 12.2. AI Inference Service Needs 3 Minutes to Load a Model

**Context:** Container starts, downloads a model from object storage, verifies checksums, loads it into memory, and only then begins serving.

- If downloading the model is a mandatory startup step of the same process, the startup probe can have an appropriately long budget.
- Measure download time, model size, bandwidth, RAM/GPU, and credential errors.
- Consider an init container or volume cache to decouple model fetching where beneficial.
- Readiness should pass only once the model is loaded and ready for inference.
- Liveness must distinguish model loading from process deadlock; the startup probe shields the loading phase beforehand.

**Avoid:** endlessly extending the startup budget if the real error is `OOMKilled` from the model exceeding memory limits.

### 12.3. API With a Flaky Database Dependency

**Context:** The API has already started, then the database temporarily loses connectivity later.

- Startup probe should succeed once mandatory initialization finishes.
- Readiness can become `False` if the API cannot reasonably serve requests.
- Liveness should keep succeeding if the API can retry and recover once the database returns.
- Monitor business errors, circuit breakers, and connection retries.

**Avoid:** restarting all replicas because a liveness endpoint queries an unavailable database; that typically triggers a restart storm.

### 12.4. Startup Probe Succeeds Before the App Is Truly Ready

**Context:** `/startup` returns 200 as soon as the HTTP server binds, while background indexing takes 2 more minutes; `/ready` also returns 200 too soon.

Consequence: the Pod joins Service endpoints and begins receiving failing requests. This is not a Kubernetes bug; the endpoints were defined inaccurately.

How to fix:

- Determine whether indexing is a **mandatory** startup step or only affects part of the functionality.
- If mandatory: delay startup success until it finishes, or keep readiness `False` while unready.
- If partial: consider degraded serving, routing, and appropriate metrics.
- Test live requests during rollouts on cold nodes.

### 12.5. 10-Replica Deployment With 2-Minute Pod Startup

**Context:** Rolling out a new image where each replica needs long warm-up; the cluster has tight capacity.

- With `maxSurge` too high, many new Pods warming up concurrently can contend for CPU/I/O and stretch startup even longer.
- With `maxUnavailable` too high, serving old Pods may drop before new Pods become Ready.
- Evaluate resource requests, surge, quotas, PodDisruptionBudgets, and node autoscaling.
- Use a suitable `progressDeadlineSeconds` and monitor live rollout progress.
- Measure startup latency under concurrent startup waves, not just for a single Pod.

**Avoid:** simply bumping `failureThreshold` while ignoring capacity limits or overloading shared databases/caches simultaneously.

---

## 13. Safe Operations and Pre-Production Testing

### 13.1. Startup Probe Deployment Checklist

| Item | What to Confirm |
| --- | --- |
| **Endpoint** | `/startup` passes only after mandatory initialization, never returning a false 200 |
| **Parameters** | Budget covers P99 valid startup while still bounding hangs |
| **Timeout** | Endpoint is lightweight and `timeoutSeconds` tolerates normal variance |
| **Readiness** | Reflects traffic-handling ability post-startup and across dependency changes |
| **Liveness** | Triggers restarts only when restarting can realistically aid recovery |
| **Resources** | Startup CPU/memory requests/limits avoid OOM and excessive throttling |
| **Init containers** | Setup finishes before app; avoid duplicate migrations |
| **Multi-container** | Probes target the right container/port; Pod readiness reflects full serving path |
| **Rolling update** | Capacity, `maxSurge`, `maxUnavailable`, `progressDeadlineSeconds` aligned |
| **Observability** | Startup milestone logs, duration metrics, Events, restart counts, and alerts |
| **Failure testing** | Test slow startup, persistent 503 endpoint, wrong port, OOM, transient dependency loss |
| **Security** | Health endpoints do not expose secrets, sensitive internals, or admin actions |

### 13.2. Never Attach Side Effects to Probe Calls

Probes run repeatedly. `/startup` **should not**:

- Execute database migrations on every call.
- Send emails, record orders, or mutate transactions.
- Perform unnecessary external API logins.
- Provision cloud resources or mutate configuration.
- Load huge datasets into memory on every check.

A good probe is **fast, lightweight, side-effect-free, and semantically clear**.

### 13.3. Use Measurements Instead of Rules of Thumb

Collect `startup_duration_seconds` (or equivalent metrics) broken down by:

- Image version.
- Node class / CPU architecture.
- Cold start vs. warm start.
- Data/model/cache sizes.
- Rollout concurrency.
- Dependency and I/O health.

If P99 startup spikes unexpectedly, investigate the root cause instead of endlessly bumping thresholds. An abnormally slow startup can signal a regression or unacceptable operational cost.

### 13.4. Interaction With HPA and Node Autoscaling

HPA changes **Pod count**, not how fast an individual container starts. Under sharp load spikes, many slow-starting Pods mean serving capacity lags behind demand. You should:

- Keep enough ready baseline replicas for normal traffic.
- Track time from HPA Pod creation to `Ready`.
- Account for backend load when multiple Pods warm up concurrently.
- Check node autoscaling/quotas if new Pods sit `Pending`.
- Never treat `desired` replicas as ready serving capacity.

Startup probes prevent new Pods from being restarted prematurely, yet **do not replace capacity planning**.

---

## 14. Lab Resource Cleanup

When finished, confirm the context and that the namespace holds only lab resources:

```bash
kubectl config current-context
kubectl -n startup-probe-lab get all
kubectl -n startup-probe-lab get persistentvolumeclaims
```

If the namespace is dedicated solely to the lab and holds nothing to preserve:

```bash
kubectl delete namespace startup-probe-lab
```

This deletes all namespaced resources inside per Kubernetes semantics; `kubectl get all` **does not list every resource type**. Never run this on shared namespaces, staging/production, or anywhere holding important PVCs/Secrets.

---

## 15. Self-Assessment Questions

**1. Why can a Java API needing 60 seconds to start fall into `CrashLoopBackOff` even with a valid image?**

Because a liveness probe is allowed to terminate the container before the API finishes starting up. A startup probe with an adequate budget holds off liveness/readiness during that period.

**2. Once `startupProbe` succeeds, does it keep running periodically to monitor the app?**

Not during that container run. Liveness and readiness take over operational monitoring; after a restart, the startup probe runs again.

**3. If a startup probe fails twice out of a threshold of 12, has the container restarted?**

No. The kubelet keeps probing; only exceeding the configured failure threshold triggers termination/restart. Verify with Events and `restartCount`.

**4. Do `periodSeconds: 5` and `failureThreshold: 18` mean the Pod is guaranteed to be killed at second 90?**

No. Roughly 90 seconds is an estimate; initial delay, probe duration, kubelet scheduling, and other details affect exact timing.

**5. Why can't a startup probe fix `ImagePullBackOff`?**

The container has not started yet, so the kubelet has no running process to probe. Fix the image reference, registry, pull permissions, or node networking.

**6. Why shouldn't liveness query a database across all replicas?**

A brief database outage can restart every container repeatedly, wiping out capacity and adding load. Readiness and application retries are usually better if processes can recover.

**7. Startup succeeded, yet the Pod is `Ready=False`. What should you investigate?**

Readiness endpoints, probe timing, Pod conditions, other containers, dependencies, and readiness gates; do not assume the startup probe is broken.

**8. During rollouts of slow-starting Pods, can `progressDeadlineSeconds` replace `startupProbe`?**

No. Deployment progress deadlines report rollout progress; startup probes govern how the kubelet evaluates container startup.

**9. In a Pod with an app and a proxy, does the app's startup probe delay the proxy's readiness probe?**

Not directly. Probes are configured per container; overall Pod readiness depends on all containers and related conditions.

**10. An HTTP GET `/startup` returns a 302 redirect to a login page—how does the kubelet interpret it?**

HTTP probes treat 2xx–3xx codes as success by rule; this can misrepresent readiness/startup. Design internal health endpoints to return clear status codes without arbitrary redirects.

**11. If a container is `OOMKilled` during warm-up, will increasing `failureThreshold` fix the root cause?**

No. Inspect memory limits, heap, peak usage, node pressure, and optimize startup memory.

**12. Should database migrations run inside the `/startup` handler?**

No. Probes run repeatedly; migrations require dedicated coordination, idempotency, and concurrency control, especially in multi-replica Deployments.

**13. Why might a Service have no ready endpoints while a Pod is already `Running`?**

Pod phase `Running` does not guarantee containers have passed startup/readiness, and Service/EndpointSlice also depend on selectors and readiness.

**14. When is a TCP startup probe insufficient?**

When the application opens its socket early before finishing required initialization. Use HTTP/gRPC/exec with a more meaningful signal.

**15. Which metrics should guide startup budget selection for production?**

P50/P95/P99 startup times, cold starts, node classes, CPU throttling, I/O latency, startup-triggered restarts, Pod creation-to-Ready time, and rollout/SLO impact.

---

## 16. Operational Summary

| Situation | Appropriate Mechanism / Action |
| --- | --- |
| App is initializing legitimately, HTTP port not open yet | `startupProbe` with a data-backed budget |
| Container has started, temporarily unable to accept traffic | `readinessProbe` |
| Process is deadlocked and a restart can recover it | `livenessProbe` with a reliable signal |
| Must run a finite setup step before the app | Init container or appropriate Job |
| Container hasn't pulled image / Pod isn't scheduled | Image pull, scheduler, node, RBAC/storage/network; **do not** tune startup probe |
| App is abnormally slow due to CPU/memory | Sizing, profiling, requests/limits, capacity |
| Slow rollouts as multiple Pods warm up | Strategy, capacity, startup budget, and `progressDeadlineSeconds` |
| Startup passed yet requests still return 500 | Readiness semantics, app logs/traces, dependencies, business tests |
| Multi-container Pod | Per-container probes, aggregated Pod readiness |
| Ongoing health monitoring after startup | Readiness/liveness, not startup probe |

**Conclusion:** A startup probe protects a container's **initialization phase** from being prematurely declared unhealthy by liveness. It helps when startup times are long or variable, but works well only when the endpoint is meaningful and the budget reflects measured data. After startup, readiness governs traffic eligibility and liveness handles restart-recoverable hangs. Designing all three probes consistently alongside resources, rollouts, and dependencies lets Kubernetes maintain desired state **without false restart loops** while still catching genuinely stuck startups.

### References

- [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Roles and interactions of probes.
- [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — Manifest syntax and probe parameters.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Container states, restarts, conditions.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rolling updates and progress deadlines.
- [Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) — Preparation steps before app containers.
- [Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — Sidecars and multi-container Pod lifecycles.
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU and memory requests and limits.
- [Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Service backends, EndpointSlices, and readiness.
