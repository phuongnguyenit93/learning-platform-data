# Preventing Probes From Causing Restart Loops When Dependencies Fail

An API running on Kubernetes depends on a database, authentication service, or message broker. When an external dependency suffers an outage, the API can still accept HTTP requests and serve partial functionality. Yet if the API's **`livenessProbe`** endpoint queries the database on every check and returns an error whenever the database disconnects, the kubelet may repeatedly **restart the container**. Across many Pods simultaneously, this creates massive connection load when the database recovers, prolonging and amplifying the outage.

The solution is designing each of the three probe types according to its true purpose: **startup** to verify the app finished initializing, **liveness** to decide whether a container must restart due to an unrecoverable internal failure, and **readiness** to decide whether the Pod should accept new traffic. A probe should never turn a transient dependency failure into a signal saying "this process must die."

This lesson belongs to the **Health and Lifecycle** chapter in the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, linking directly to deploying, updating, monitoring, and troubleshooting Kubernetes workloads. It connects to Pods, Deployments, Services, networking, scheduling, storage, RBAC, and autoscaling under **desired state** and safe operating principles.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish liveness, readiness, and startup probes by **the action the kubelet takes** when a probe fails.
- Explain why liveness depending on a database, Redis, Kafka, or external API can trigger **restart loops** and cascading failures.
- Design **/livez**, **/readyz**, and **/startupz** endpoints with proper check scopes, timeouts, and low overhead.
- Deliberately tune **initialDelaySeconds**, **periodSeconds**, **timeoutSeconds**, **failureThreshold**, **successThreshold**, and startupProbe.
- Distinguish **container restart**, **Pod Ready=False**, **Pod phase**, and **controller Pod replacement**.
- Use `kubectl` to inspect `restartCount`, Pod conditions, EndpointSlices, events, and logs to separate probe failures from OOMKilled, app bugs, or node issues.
- Practice simulating a transient dependency failure where the Pod stops receiving traffic via readiness while **`restartCount` stays unchanged** because liveness keeps passing.

## 2. Probes Are Signals Guiding Kubelet Decisions

**The kubelet** on each node runs container probes configured in the Pod spec. Probes typically reach the app via **HTTP**, **TCP socket**, **exec**, or **gRPC**. They are not a general-purpose check across every external system connected to a service.

| Probe | Question to Answer | When Failing Past Threshold | Purpose |
| --- | --- | --- | --- |
| **livenessProbe** | Is the process/container healthy enough, or hung beyond self-recovery? | Kubelet **restarts the container** per restart mechanics | Recover internal failures needing a restart |
| **readinessProbe** | Is this Pod eligible for new traffic right now? | Container **is not restarted for readiness**; Ready becomes false and endpoint is excluded from normal Service traffic | Regulate traffic / availability |
| **startupProbe** | Has the app completed initial startup? | After consecutive failures up to threshold, kubelet **restarts the container** | Allow bounded slow startup without liveness interference |

When **`startupProbe`** is defined, the kubelet waits for it to succeed before running liveness/readiness probes. Afterward, the remaining probes run on their own schedules. Startup probes protect slow initialization; they **should not be used for ongoing database checks**.

~~~mermaid
flowchart TD
    A["Container created and starts running"] --> B{"Has startupProbe?"}
    B -->|Yes| C{"Has startup probe succeeded?"}
    C -->|Not yet, below threshold| C
    C -->|Failed to threshold| R["Kubelet restarts container"]
    C -->|Succeeded| D["Liveness and readiness active"]
    B -->|No| D
    D --> L{"Liveness failed past threshold?"}
    L -->|Yes| R
    L -->|No| N{"Readiness passed?"}
    N -->|Yes| Y["Container can be Ready"]
    N -->|No| Z["Container NotReady; no restart for readiness alone"]
~~~

This diagram illustrates probe decision paths. **Pod Ready** also depends on any sibling containers, readiness gates if present, and Pod conditions; a single container returning HTTP 200 does not guarantee the entire Pod is ready.

### 2.1. Which States Change When a Probe Fails?

- **Readiness fails:** **ContainersReady** and **Ready** may flip false; Services/EndpointSlices reflect unready endpoints accordingly. The kubelet never restarts a container solely over readiness results.
- **Liveness fails:** kubelet stops and restarts the container per Pod `restartPolicy`; **containerID** and **restartCount** can change, while **Pod UID usually stays the same**.
- **Startup fails to threshold:** kubelet restarts the container per policy. After restarting, startup is evaluated again.
- **App exits on its own or hits OOMKilled:** containers can restart even with no `livenessProbe`; inspect **Last State**, exit code, and reason to tell them apart.

**CrashLoopBackOff** is a waiting/backoff state during repeated container restarts; it is **not** an independent Pod phase. A Pod can report phase Running while a container is NotReady or waiting to restart.

## 3. Anti-Example: Database-Dependent Liveness Causing a Restart Loop

Suppose an API exposes:

~~~text
GET /health
  1. Check HTTP server responds
  2. SELECT 1 against PostgreSQL
  3. PING Redis
  4. Call external auth API
  => If any step fails, return HTTP 503
~~~

And the Pod sets:

~~~yaml
livenessProbe:
  httpGet:
    path: /health
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 1
  failureThreshold: 3
~~~

When PostgreSQL drops connectivity:

1. **/health** returns 503 even though the API process is running fine and capable of reconnecting.
2. After consecutive failures hit the threshold, the kubelet deems the container unalive and restarts it.
3. The API must start up, rebuild connection pools, and reload config, reducing serving capacity.
4. Across many similarly configured Pods, all restart around the same time; when PostgreSQL recovers, a stampede of fresh connection initialization makes the outage worse.
5. Restarts continue if the dependency stays broken or overloaded; monitoring shows climbing `restartCount`, waiting/backoff states, and Services lacking Ready endpoints.

~~~mermaid
flowchart LR
    DB["Database temporary failure"] --> H["Liveness checks DB and returns 503"]
    H --> K["Kubelet restarts API container"]
    K --> S["API restarts and rebuilds connection pool"]
    S --> P["Load spikes, latency climbs"]
    P --> DB
~~~

**The root cause** is coupling a recoverable dependency glitch to restarting the API process. Kubernetes obeyed the declared manifest; the probe misrepresented operational intent.

How to change course: when a database temporarily drops, the app needs **retry with backoff**, timeouts, circuit breakers, or appropriate functional errors. Flip **readiness=false** only if the Pod itself cannot acceptably serve **incoming requests**; never fail **liveness** just because a database hiccuped.

## 4. Designing Three Endpoints With Three Distinct Responsibilities

An effective pattern:

~~~text
/livez     -> HTTP 200 when process is alive and able to self-recover
/readyz    -> HTTP 200 when Pod is fit to accept new requests
/startupz  -> HTTP 200 once minimum initialization has completed
~~~

### 4.1. Liveness: Check Internal Conditions

Liveness should reflect failures that **restarting the container can actually fix**, such as a deadlocked event loop or wedged internal component. If a process dies outright, the kubelet detects container termination without needing a liveness probe.

**Avoid** making liveness directly depend on:

- Remote PostgreSQL, MySQL, Redis, or message brokers.
- Public DNS, the Internet, or third-party APIs.
- End-to-end business workflow validation.
- Heavy queries, full table scans, or fanning out across every microservice.
- Another workload that might be rolling out, scaling, or temporarily unready.

Liveness must respond **quickly, cheaply, and without adding load**. It should inspect a reliable internal signal separating "app needs a restart" from "app is waiting on dependency recovery." If you lack a clear signal that restarts resolve, consider **omitting `livenessProbe` initially**, relying on process exits and `restartPolicy`, and adding liveness later once backed by real telemetry.

### 4.2. Readiness: Ability to Take New Traffic

Readiness is ideal for pulling a Pod from the serving pool when:

- The app has not finished loading config or warming required caches.
- The Pod is overloaded and needs brief backpressure.
- The app is draining before shutdown.
- A **truly essential** dependency for most Service requests is down and no graceful degradation applies.

However, not **every** dependency glitch should make readiness false. If an API can still serve cached data, read-only endpoints, or independent routes, turning all Pods NotReady when one shared service fails can wipe out **all remaining working features** behind the Service.

| Scenario | Liveness | Readiness | Rationale |
| --- | --- | --- | --- |
| Temporary DB outage; API retries and still serves some paths | Pass | Depends on serving policy and acceptable degradation | Restarting the API does not fix the DB |
| All main requests require DB; unable to serve | Pass | Can Fail | Stop taking unserviceable traffic while recovering |
| Secondary feature like email notification fails | Pass | Usually Pass if core API works | Do not take down the whole API over a non-essential dependency |
| App starting up, config not loaded yet | Pass or skipped if startupProbe exists | Fail | Not ready for traffic yet |
| Process stuck unrecoverably, detectable by liveness | Fail | Usually Fail | Restart may restore service |
| CPU spike slows `/readyz` response | Avoid false negatives | Can temporarily Fail | Tune load and probe thresholds carefully |

Readiness only governs **traffic routed via readiness mechanics**; it does not block every possible connection to the Pod, stop the process, or halt background tasks. On special Services using **`publishNotReadyAddresses`**, or non-standard external routing, unready endpoint behavior differs and must be checked separately.

### 4.3. Startup: Granting a Reasonable Initialization Window

A Java app may take dozens of seconds to load classes, start its runtime, and warm up. If liveness checks too soon, the kubelet restarts it before startup finishes. Add `startupProbe`:

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 24
~~~

This provides an **approximate startup budget of 24 × 5 = 120 seconds**, before accounting precisely for lag, timeouts, and scheduling jitter. Once `startupProbe` passes, liveness and readiness begin running normally.

**Never use `startupProbe` to "wait for the database forever."** If startup strictly depends on a DB, implement bounded retries or independent re-initialization. Stretching the startup window indefinitely masks real startup hangs and stalls rollouts for long periods.

## 5. Probe Configuration and Threshold Selection

Example for an HTTP API listening on port 8080:

~~~yaml
ports:
  - name: http
    containerPort: 8080
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 24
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
~~~

This is a **container spec snippet**, not a standalone Pod manifest.

| Field | Meaning | How to Reason When Choosing |
| --- | --- | --- |
| **initialDelaySeconds** | Delay before starting that probe | Helpful for simple fixed delays; `startupProbe` handles variable startups better |
| **periodSeconds** | Scheduled check interval | Avoid checking so often it creates load; balance detection speed vs. cost |
| **timeoutSeconds** | Max wait per single probe | Fit normal latency plus variance; avoid 1s default if app gets busy |
| **failureThreshold** | Consecutive failures before failing | Liveness needs tolerance for transient glitches |
| **successThreshold** | Consecutive successes to recover | Can exceed 1 on readiness to curb flapping; must be 1 on liveness/startup |
| **terminationGracePeriodSeconds** | Graceful termination time at Pod level or on supported probes | Shapes container stop when restarting; never turns readiness into restart |

Defaults and minimums are enforced by the API. Probe-level fields and features can vary by Kubernetes version; always verify against your active API server.

### 5.1. Estimating Detection Time

If liveness specifies:

~~~yaml
periodSeconds: 10
timeoutSeconds: 2
failureThreshold: 3
~~~

The kubelet normally needs **3 consecutive failures**. You can estimate roughly across periods, yet never claim "it will restart at exactly 30 seconds": when the fault happens relative to the probe cycle, timeout waits, node load, and kubelet loops all shift timing.

An overly small **`timeoutSeconds`** combined with CPU throttling or GC pauses causes false positives; multiple Pods restarting together further spike node CPU. Aim for sensitivity that catches real deadlocks without killing apps over harmless slowdowns.

### 5.2. Hysteresis With Readiness

**`successThreshold: 2`** requires two consecutive passes to return to Ready after failing; this dampens Ready/NotReady oscillation when a dependency jitters. However, it also delays the Pod taking traffic again. Measure flip frequency, SLOs, and recovery latency instead of blindly cranking `successThreshold` high.

Liveness uses the opposite side: **`failureThreshold`** high enough to avoid false restarts. Never expect readiness to restart a deadlocked process; readiness only steers traffic.

## 6. When Probes Use HTTP, TCP, Exec, or gRPC

| Mechanism | When Appropriate | Primary Risk |
| --- | --- | --- |
| **httpGet** | App exposes clear HTTP health endpoints | Endpoint checks wrong dependencies, unexpected redirects, timeouts |
| **tcpSocket** | Only need to confirm TCP port accepts connections | TCP accept does not prove app handles requests properly |
| **exec** | App lacks endpoints and needs a simple local check | Spawning processes periodically adds overhead; scripts can block or miss binaries |
| **grpc** | App implements gRPC Health Checking Protocol | Must configure numeric port/health service and cluster version support; not arbitrary gRPC calls |

For HTTP probes, status codes **200–399** succeed; 400 and above fail. App probes **do not traverse Services**: the kubelet typically hits the Pod IP and configured port directly, so never route liveness through Service DNS or load balancers if measuring internal container health.

TCP probes test only connection establishment, not app correctness. Exec probes can burn notable resources if spawning shells, `curl`, and multi-service queries every few seconds. gRPC probes require implementing the standard health check service, not just any RPC method.

**Never add heavy authentication or external identity calls to `/livez`.** Restrict health endpoint reachability per your cluster network/security model, keeping endpoints simple and free of sensitive data.

## 7. Choosing the Right Signal When a Dependency Fails

Evaluate serving capability from the perspective of **Pod behavior** and **dependency criticality**.

### 7.1. Database Is a Mandatory Dependency

If the API needs the database for nearly every request with no fallback, when the DB drops:

- **/livez** still returns OK while the API runtime stays healthy and able to reconnect.
- **/readyz** can return 503 if the API cannot fulfill its core service.
- The app must use retries with backoff, connection pools, and circuit breakers to recover.
- Kubelet does not restart on readiness, while EndpointSlice/Service temporarily stop routing normal traffic there.
- If every Pod goes NotReady, the Service has zero Ready endpoints: accept this as intentional unavailability or build fallback behavior instead of faking Ready status.

### 7.2. Non-Mandatory Dependency

If the service sends emails, secondary analytics, or logs to an external service:

- Never fail liveness over secondary dependency errors.
- Readiness can still pass while the core API path remains functional.
- Reflect failures via metrics, logs, tracing, retry queues, or per-feature status.
- Apply timeouts and bulkheads so a slow dependency cannot exhaust API threads/connections.

### 7.3. Multiple APIs Served From One Pod

A single `/readyz` reflects Pod-wide status for Service routing—it cannot express that `/reports` is broken while `/catalog` works. Options include:

- Splitting services with distinct serving needs into independent Deployments/Services.
- Using degraded mode, cache fallbacks, or route-specific errors.
- Keeping readiness true if most Service traffic still meets SLOs while reporting errors for the broken feature.
- Defining criticality explicitly rather than asking whether every dependency "is up".

**Readiness is not a full end-to-end system test.** If every Pod probes a shared dependency too often, health checks themselves can overload that dependency.

## 8. Avoiding Failure Cascades: Retries, Backoff, Circuit Breakers, and Load Shedding

Fixing probes is essential, though not sufficient on its own to prevent cascading failures. When dependencies fail:

1. **Timeouts:** cap connection/query waits; prevent requests hanging indefinitely.
2. **Retries with backoff and jitter:** prevent all Pods retrying simultaneously; avoid retry storms.
3. **Circuit breakers:** stop calling failing dependencies for a cooldown period, then probe recovery carefully.
4. **Bulkheads/concurrency limits:** isolate thread/connection pools per feature so one slow dependency doesn't starve the entire API.
5. **Caching/fallbacks:** where business rules permit, return last known good data or an explicit degraded response.
6. **Cheap health endpoints:** derive readiness from telemetry gathered during real traffic rather than firing hundreds of extra DB queries from probes.

~~~mermaid
flowchart TD
    A["Dependency fails"] --> B["App applies timeout + circuit breaker"]
    B --> C{"Can Pod still serve core functionality?"}
    C -->|Yes / acceptable degradation| R["Readiness can stay True"]
    C -->|No| NR["Readiness False; stop taking normal traffic"]
    R --> L["Liveness True as process can recover"]
    NR --> L
    L --> W["Retry with backoff; dependency recovers"]
    W --> S["App recovers; readiness re-evaluated"]
~~~

Liveness should fail only on **internal errors that restarting is expected to cure**, such as a truly wedged event loop. Never push generic dependency errors onto liveness, as it is the heaviest reset switch.

### 8.1. Using Cached Dependency Health Responsibly

If readiness truly must reflect database health, avoid running multiple live queries on every kubelet ping. Instead consider:

- Connection pool state or health signals maintained by an internal background worker.
- A lightweight probe with tight timeouts and reasonable frequency.
- Short-lived caching with rate-limited probing during outages.
- Thresholds/hysteresis to curb readiness flapping.

Caching too long, however, makes readiness stale. Balance **signal freshness**, **traffic ejection/return speed**, and **dependency load**. Explicitly define behavior when cached checks expire.

## 9. Why `startupProbe` Saves Liveness Yet Cannot Cure Dependency Outages

An app may need 90 seconds to build initial indexes or warm up the JVM. If liveness fires at 5 seconds with short timeouts, kubelet keeps restarting it before initialization completes. **`startupProbe`** provides an initial window long enough for startup to finish.

Yet if **the database is down for 30 minutes**, extending `startupProbe` to 30 minutes only delays restart decisions—it does not bring the database back. If the app can finish local startup without the DB and reconnect later, let startup track process initialization while readiness governs traffic policy.

| Symptom | Appropriate Adjustment |
| --- | --- |
| Slow yet steady app startup | Use `startupProbe` with reasonable thresholds |
| Process deadlocked after starting | Liveness checking reliable internal progress |
| Temporary database outage | Retry/backoff/circuit breaker; readiness as needed |
| Pod not warmed up for traffic yet | Fail readiness until warm-up completes |
| Liveness timing out under CPU throttling | Check resources, probe cost, and timeout; do not blindly raise thresholds |
| Only 1 of 5 features lost due to secondary service | Consider degraded mode and targeted metrics rather than NotReady |

## 10. Lab: Dependency Failure Fails Readiness Without Restarting Container

This self-contained lab uses a **Python HTTP server** simulating an API. `/tmp/dependency-down` acts as a fault-injection switch: when present, `/readyz` returns 503 while `/livez` keeps returning 200. This is a **probe behavior verification model**, not production health logic.

**Prerequisites:** a test cluster, configured `kubectl`, and permissions to create a namespace/Deployment/Service or use an assigned lab namespace. Nodes must pull demo image `python:3.12-slim`. Never run experiments against production workloads.

### Step 1 — Confirm Context and Create Namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace probe-lab
kubectl auth can-i create deployments -n probe-lab
kubectl auth can-i create services -n probe-lab
~~~

If `probe-lab` already exists, use it only if dedicated to this exercise. If lacking create permissions, use your assigned lab namespace and update **`metadata.namespace`** and **`-n`** flags accordingly.

### Step 2 — Save Lab Manifest

Save the following as **`probe-demo.yaml`**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: probe-demo
  namespace: probe-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: probe-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: probe-demo
    spec:
      terminationGracePeriodSeconds: 20
      containers:
        - name: demo
          image: python:3.12-slim
          command: ["python", "-u", "-c"]
          args:
            - |
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
              from pathlib import Path

              marker = Path("/tmp/dependency-down")

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path == "/livez":
                          status = 200
                      elif self.path == "/readyz":
                          status = 503 if marker.exists() else 200
                      else:
                          status = 404
                      self.send_response(status)
                      self.send_header("Content-Type", "text/plain")
                      self.end_headers()
                      self.wfile.write(b"ok\n" if status == 200 else b"unavailable\n")

                  def log_message(self, format, *args):
                      pass

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 30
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
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 2
          resources:
            requests:
              cpu: 25m
              memory: 64Mi
            limits:
              memory: 256Mi
          volumeMounts:
            - name: runtime-state
              mountPath: /tmp
      volumes:
        - name: runtime-state
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: probe-demo
  namespace: probe-lab
spec:
  selector:
    app.kubernetes.io/name: probe-demo
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

In this lab:

- **startupProbe** waits for the HTTP server to start accepting initial requests.
- **livenessProbe** checks only `/livez`, independent of the simulated fault flag.
- **readinessProbe** checks `/readyz`, returning 503 when the marker exists.
- The container keeps the marker inside an **`emptyDir`**. No real database is needed, avoiding impacting other services.
- The Service lets you inspect EndpointSlice readiness updates.

### Step 3 — Validate and Create Resources

~~~bash
kubectl apply --dry-run=server -f probe-demo.yaml
kubectl apply -f probe-demo.yaml
kubectl -n probe-lab rollout status deployment/probe-demo --timeout=120s
kubectl -n probe-lab get pods -l 'app.kubernetes.io/name=probe-demo' -o wide
~~~

**`--dry-run=server`** checks schema, RBAC, and admission without saving objects; it does not run Python or test HTTP responses. Once deployed, container and Pod Ready statuses update as probes execute.

### Step 4 — Record Initial UID and Restart Count

~~~bash
kubectl -n probe-lab get pods -l 'app.kubernetes.io/name=probe-demo' \
  -o jsonpath='{range .items[*]}{.metadata.name}{" UID="}{.metadata.uid}{" RESTARTS="}{.status.containerStatuses[0].restartCount}{"\n"}{end}'

kubectl -n probe-lab get endpointslices \
  -l 'kubernetes.io/service-name=probe-demo' \
  -o yaml
~~~

Record **UID**, **restartCount**, Pod Ready, and **EndpointSlice conditions.ready**. On a freshly started replica, `restartCount` should be **0** unless unrelated errors occurred. If already > 0, inspect Events and Last State before proceeding.

### Step 5 — Simulate Dependency Outage

Create the marker inside the container:

~~~bash
kubectl -n probe-lab exec deployment/probe-demo -- touch /tmp/dependency-down
~~~

After a couple of readinessProbe cycles, inspect:

~~~bash
kubectl -n probe-lab get pods -l 'app.kubernetes.io/name=probe-demo'
kubectl -n probe-lab describe deployment probe-demo
kubectl -n probe-lab get endpointslices \
  -l 'kubernetes.io/service-name=probe-demo' \
  -o yaml
kubectl -n probe-lab get events --sort-by=.metadata.creationTimestamp
~~~

Expected results during simulated dependency outage:

- **readinessProbe** receives HTTP 503 and the Pod becomes **NotReady** after `failureThreshold`.
- **EndpointSlice** still lists the endpoint with **`ready=false`**; normal Service traffic skips unready endpoints.
- **livenessProbe** keeps passing because `/livez` returns 200; kubelet **does not restart the container on readiness failure**.
- **Pod UID stays unchanged** and **`restartCount` does not increase due to the simulated fault**, barring any unrelated errors.

Confirm the restart count again:

~~~bash
kubectl -n probe-lab get pods -l 'app.kubernetes.io/name=probe-demo' \
  -o jsonpath='{range .items[*]}{.metadata.name}{" RESTARTS="}{.status.containerStatuses[0].restartCount}{"\n"}{end}'
~~~

If restarts increased, inspect **`describe pod`**, **Last State**, and Events to check for OOM, real liveness errors, crashes, or Pod replacements—never blindly blame the marker.

### Step 6 — Simulate Dependency Recovery

~~~bash
kubectl -n probe-lab exec deployment/probe-demo -- rm -f /tmp/dependency-down
kubectl -n probe-lab wait --for=condition=Ready pod \
  -l 'app.kubernetes.io/name=probe-demo' --timeout=120s
kubectl -n probe-lab get endpointslices \
  -l 'kubernetes.io/service-name=probe-demo' -o yaml
~~~

Readiness requires the configured consecutive passes. Then the Pod turns Ready again and its endpoint becomes eligible for traffic. **It remains the exact same Pod object with the original UID**—this is readiness recovery, not a rollout creating a new Pod.

### Step 7 — Lab Cleanup

~~~bash
kubectl -n probe-lab delete -f probe-demo.yaml
~~~

Delete namespace **`probe-lab`** only if you created it specifically for this lesson and confirmed no one else's resources live there.

## 11. Real-World Dilemma: Losing the Database Should Not Always Make Every Pod NotReady

Suppose there are three API Pods:

~~~text
API Pod A --\
API Pod B ----> PostgreSQL (currently failing)
API Pod C --/
~~~

If all three Pods require PostgreSQL in readiness and fail, the Service ends up with zero Ready endpoints. That can be right if the API cannot serve any requests at all without PostgreSQL. Yet if the API also serves independent functionality, flipping all Pods NotReady can **take down working features for users**.

A good design answers:

1. Which requests through this Service truly require PostgreSQL?
2. When PostgreSQL fails, can the app serve cached data or an explicit degraded state?
3. Should read-only APIs and write APIs be split into separate Services/Deployments?
4. Can per-request timeouts and circuit breakers handle failures better than global `readiness=false`?
5. Will flapping Ready/NotReady dump concentrated load onto the remaining Ready Pods?
6. When PostgreSQL returns, will every Pod rebuilding pools simultaneously overload it?

**Choosing `readiness=false` for dependency faults** is a traffic-routing policy decision. **Choosing `liveness=false`** asks the kubelet to restart the process. Never tie both decisions to one catch-all system health endpoint.

## 12. Probes and Deployment Rollouts

Suppose a Deployment with two replicas rolls out using **`maxUnavailable: 0`**. If the new version's `readinessProbe` points to the wrong port, new Pods stay unready; the Deployment cannot reach desired available replicas, and the rollout slows or hits its progress deadline. Liveness, meanwhile, doesn't necessarily fail.

Example Deployment snippet:

~~~yaml
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
~~~

This is an **illustrative snippet**, missing several fields of a complete Deployment. Updating **`spec.template`** causes the controller to spawn new Pods and wait for availability per rollout strategy; liveness failures trigger container restarts, while readiness failures prevent Pods from counting as Available.

Never "fix" a slow rollout by deleting `readinessProbe` to force Pods Ready falsely. Inspect:

~~~bash
kubectl -n production rollout status deployment/api --timeout=180s
kubectl -n production describe deployment api
kubectl -n production get pods -l app=api -o wide
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

If a rollout stalls because of a shared dependency outage, decide whether to pause, roll back, or run in degraded mode. A **liveness restart loop** only makes rollout recovery harder.

### 12.1. terminationGracePeriodSeconds and Shutdown

When containers stop during rollouts or liveness restarts, the app may need time to stop taking new requests, complete active requests, and close connections. Match **`terminationGracePeriodSeconds`** and signal handling to real graceful shutdown needs.

**Readiness failure** regulates traffic admission, not restarts. **Termination** governs container shutdown. Design both properly to avoid cutting requests abruptly during Deployment updates.

## 13. Effects of HPA, Node Pressure, and Networking

### 13.1. HPA Cannot Fix Misconfigured Probes

Horizontal Pod Autoscaler (HPA) scales replicas based on metrics. If every new Pod fails liveness over a shared broken database, adding replicas just spawns more Pods restarting together. HPA cannot fix health endpoint logic or dependency handling.

When readiness fails, fewer Ready endpoints remain; surviving Ready Pods absorb higher traffic, potentially triggering probe timeouts and pushing even more Pods NotReady. Size resource requests/limits, concurrency caps, autoscaling, circuit breakers, and headroom together.

### 13.2. CPU Throttling, Memory Pressure, and False Positives

Even a minimal **`/livez`** endpoint can time out if the process freezes during heavy GC pauses, severe CPU throttling, or node overload. In some runtimes, that signals a need to optimize or scale resources rather than immediately restarting.

Inspect together:

- **`kubectl top pods/nodes`** when Metrics Server is available.
- CPU requests/limits, memory usage, and **`OOMKilled`**.
- Container restart history, exit codes, `lastState`, and Events.
- Health endpoint latency compared to `timeoutSeconds`.
- Frequency of Pod Ready flips, real 5xx error rates, and request latency.

A timed-out liveness probe is insufficient on its own to diagnose a deadlocked process. Inspect resource pressure and Events before tweaking thresholds.

### 13.3. NetworkPolicies and Services Are Not Required Probe Paths

Standard HTTP probes run from the kubelet to **Pod IP + port**, rather than calling Service DNS and load-balancing across endpoints. Making `/livez` call the app's own Service DNS or a dependent Service pulls networking/dependency failures straight into restart decisions.

Network policies, service meshes, sidecar proxies, and CNI plugins can affect probe traffic. With service meshes, check how probe rewriting/interception works and avoid letting an unready sidecar proxy fail your app's liveness probe.

## 14. Observing and Identifying Restart Causes

### 14.1. Reading restartCount, state, and lastState

~~~bash
kubectl -n production get pods -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get pod <pod-name> -o yaml
kubectl -n production logs <pod-name> -c api --previous
~~~

In YAML/status, examine:

~~~yaml
status:
  containerStatuses:
    - name: api
      ready: false
      restartCount: 5
      state:
        waiting:
          reason: CrashLoopBackOff
      lastState:
        terminated:
          reason: Error
          exitCode: 137
~~~

This is an illustrative example; **`exitCode 137` does not automatically prove `OOMKilled`**. Check **`reason`**, Events, node pressure, and logs. If a container has never run previously, **`--previous`** naturally has no logs.

### 14.2. Distinguishing Signals

| Signal | Likely Possibility | Evidence to Inspect |
| --- | --- | --- |
| **Unhealthy: Liveness probe failed** then **Killing container** | Kubelet restarted due to liveness | Pod Events, timing between probe failure and restart |
| **Readiness probe failed** with steady restartCount | Pod lost readiness, container stayed alive | Pod conditions, EndpointSlice conditions |
| **Startup probe failed** then restart | Startup exceeded allowed budget | Startup duration, command, logs, `failureThreshold` |
| **OOMKilled** | Container hit memory limit or OOM condition | `lastState.reason`, memory limits, node metrics |
| **CrashLoopBackOff** without liveness failures | Process exited on its own, bad command, missing config | Exit code, `logs --previous`, events |
| Pod **Pending** | Scheduling, PVC, image pull, or resources | Describe Pod, scheduler/runtime events; probes haven't run yet |
| Pod Ready yet user requests fail | Probe does not cover real serving path or dependency failed | App metrics, traces, Service/Ingress/networking |
| Pods NotReady simultaneously cluster-wide | Shared dependency, config, or infrastructure fault | Timelines, dependency metrics, network health |
| Restarts rise after rollout time | New image, probes, startup timing, or capacity shortage | Diff Pod template, rollout history, Events |

**Pod UID** separates in-place container restarts from controller Pod replacements. If the UID changed, you are looking at a fresh Pod object; if UID stayed identical while `restartCount` climbed, the container restarted inside the existing Pod.

### 14.3. Tracing Events and Logs Chronologically

A concise workflow:

1. Check **`kubectl describe pod`** to spot liveness/readiness/startup or OOM events.
2. Align timestamps against database/Redis/broker dashboards and rollout windows.
3. Compare Pod UID, `restartCount`, and `lastState` to see whether the container restarted or the Pod was replaced.
4. Inspect probe path, port, timeout, `failureThreshold`, and startup duration.
5. If every Pod fails together, inspect shared dependencies/infrastructure before triggering mass restarts.
6. Test probe changes in a test namespace, observing Ready, EndpointSlices, and request success.

Never spam **`kubectl delete pod`** as a remedy for broken liveness configs. Controllers spawn new Pods with the same broken probe configuration, so the failure immediately repeats.

## 15. Anti-Patterns and Fixes

| Anti-Pattern | Harm | Better Redesign |
| --- | --- | --- |
| **`/livez`** runs `SELECT 1` on DB every check | DB outage restarts entire API fleet | Liveness checks process; handle dependencies via readiness/retries per policy |
| **`/livez`** calls third-party APIs | Internet blip causes cluster-wide restarts | Remove external dependencies from liveness |
| Sharing one **`/health`** endpoint across all three probes | Every glitch causes restarts | Split startup, liveness, and readiness by kubelet action |
| `timeoutSeconds` far smaller than runtime/GC latency | False positives and restarts under high load | Measure probe latency; tune timeout and resources |
| Very short `periodSeconds` with heavy probe queries | Self-inflicted load on app and dependencies | Lightweight probes, sensible caching, moderate intervals |
| No `startupProbe` for slow-warming apps | Killed before startup finishes | Add `startupProbe` with a bounded budget |
| Readiness always checks every minor dependency | Core API traffic dropped when minor feature fails | Model real serving capacity or split Services |
| Readiness always true even when unable to serve | Routes live traffic into broken backends | Tie readiness to genuine serving ability |
| Mass force-rollouts/restarts during DB outage | Adds startup load and cuts capacity further | Isolate cause, retry/backoff, adjust probes safely |
| Treating readiness failure as a dead app process | Confuses health with traffic readiness | Inspect liveness, container state, and logs separately |

## 16. Operational Checklist Before Releasing Probe Changes

Before applying probe edits to live workloads, verify:

1. **Does liveness failure mean a restart can realistically recover the process?** If not, remove that dependency from liveness.
2. **Does readiness failure mean the Pod should stop receiving new traffic?** Consider core routes, degraded mode, and remaining endpoints.
3. **Does the startup window** cover realistic p95/p99 startup without hiding real startup hangs?
4. **Are probes fast and cheap?** Do they trigger bulk queries or fan out to external services?
5. **Do failure/success thresholds** prevent flapping from brief timeouts or transient network blips?
6. **During a shared dependency outage**, could multiple Pods cause a connection or retry storm?
7. **Are Pod UID, restartCount, Ready condition, and EndpointSlices** tracked in dashboards and alerts?
8. **What is the source of desired state** (GitOps/Helm/Deployment)? Will a controller overwrite manual patches?
9. **Do readiness, rollout strategy, and termination** coordinate cleanly without dropping live requests?
10. **Have controlled dependency fault drills** been run in non-user-facing environments?

To deploy safely, edit the **Pod template** in your Deployment source and review diff/dry-run before rolling out:

~~~bash
kubectl config current-context
kubectl -n production get deployment api -o yaml
kubectl diff -f deployment.yaml
kubectl apply --dry-run=server -f deployment.yaml
~~~

Once approved per environment change controls, apply and observe:

~~~bash
kubectl apply -f deployment.yaml
kubectl -n production rollout status deployment/api --timeout=180s
kubectl -n production get pods -l app=api
kubectl -n production get endpointslices \
  -l 'kubernetes.io/service-name=api' -o yaml
~~~

A passing **server dry-run** only verifies API server schema/policy acceptance; it does not prove health endpoints are semantically sound or dependency outages behave well. Test live applications under slow, failing, and recovering dependencies.

## 17. Self-Check Questions

1. Why can a database-calling liveness endpoint restart many Pods simultaneously during a DB outage, and why do restarts fail to fix the root cause?
2. How does kubelet behavior differ when **`readinessProbe`** fails versus when **`livenessProbe`** fails?
3. How does `startupProbe` protect slow-starting Java apps, and why shouldn't it wait indefinitely for dependencies?
4. When the database drops yet the app can still return cached data, how should you design readiness?
5. Why is **`periodSeconds × failureThreshold`** only an estimate rather than an exact detection timer?
6. Why does **`successThreshold > 1`** help readiness yet cannot be used the same way for liveness?
7. If a Pod is NotReady while `restartCount` stays flat, which conditions/endpoints should you inspect instead of hunting restart causes?
8. During Deployment rollouts, why track Pod UIDs to avoid confusing Pod replacement with container restarts?
9. A container gets **`OOMKilled`** and restarts repeatedly despite having no `livenessProbe`. Where should you look for the cause?
10. With ten Pods firing heavy DB health checks every few seconds, what cascading risks can emerge?
11. Why isn't a Service having zero Ready endpoints during a dependency outage enough to blame kubelet or kube-apiserver bugs?
12. Design a lab procedure proving a dependency outage fails readiness while liveness stays passing and Pod UID/`restartCount` remain unchanged.

**Key takeaway:** **Liveness tests restart-worthy failures, readiness governs traffic eligibility, and startup shields initialization.** Dependency failures should rarely become liveness failures. During outages, prioritize timeouts/retries/backoff, circuit breakers, degraded modes, and accurate readiness signals; verify outcomes via logs, Events, Pod conditions, `restartCount`, and EndpointSlices instead of endlessly restarting containers.
