# Diagnosing Overly Sensitive Health Checks Causing Cascading Disruptions

Probes in Kubernetes tell kubelet and controllers whether a container has finished starting up, can continue running, and is ready to receive traffic. When probes are designed too sensitively, a brief latency spike, garbage collection pause, CPU throttling, or transient dependency hiccup can be interpreted as a broken application. The result is continuous container restarts, Pods flapping in and out of Services, or stalled rollouts.

A failing probe does not always have the same impact. **Liveness** and **startup** can cause kubelet to restart the container after consecutive failures reach the threshold. **Readiness** only marks the container/Pod unready for normal Service traffic; it does not restart the container on its own. If all three probes share one endpoint or check too many dependencies, a minor glitch can cascade into a workload-wide outage.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to recognize overly sensitive probes, read restart and readiness signals accurately, assess impacts on Services and rollouts, and tune probes to real application behavior.

## 1. Three Probe Types Answer Three Different Questions

Kubernetes provides three probe types. Each probe has its own goal and action.

| Probe | Question | When consecutive failures reach threshold |
|---|---|---|
| **startupProbe** | Has the application finished starting up? | Kubelet terminates the container; the container is restarted per restartPolicy. |
| **livenessProbe** | Can the process continue operating? | Kubelet terminates the container; the container is restarted per restartPolicy. |
| **readinessProbe** | Can the container/Pod currently accept requests? | Marked unready; Service traffic endpoints are updated. Does not restart the container on its own. |

~~~mermaid
flowchart TD
    A["Container starts running"] --> B{"Has startupProbe?"}
    B -->|"Yes"| C["Run startupProbe"]
    B -->|"No"| D["Can run readiness and liveness"]
    C --> E{"Startup succeeded?"}
    E -->|"Not yet, within threshold"| C
    E -->|"Failed enough times"| F["Kubelet terminates and restarts container"]
    E -->|"Yes"| G["Start readiness and liveness"]
    D --> H["Readiness: accept traffic?"]
    G --> H
    G --> I["Liveness: process still active?"]
    H --> J["EndpointSlice / Service reflects ready state"]
    I --> K{"Liveness failed enough times?"}
    K -->|"Yes"| F
    K -->|"No"| I
~~~

A helpful mnemonic:

- Startup protects the startup phase.
- Liveness detects stuck or unrecoverable processes.
- Readiness decides whether to send new requests to the Pod right now.

Do not use liveness to represent every reason an application cannot serve yet. If a database temporarily loses connectivity, the application may be unready while its process remains alive and able to recover once the database returns. Restarting all replicas while a dependency is failing can make matters worse.

## 2. How Are Probes Executed?

Probes are configured per container within a Pod. Kubelet performs checks periodically and tracks consecutive successes or failures. Key parameters:

| Field | Common default | Meaning |
|---|---:|---|
| **initialDelaySeconds** | 0 seconds | Wait time before starting the probe. |
| **periodSeconds** | 10 seconds | Interval between probes. |
| **timeoutSeconds** | 1 second | Maximum time to wait for a single probe to complete. |
| **failureThreshold** | 3 | Consecutive failures to consider the probe failed. |
| **successThreshold** | 1 | Consecutive successes to transition back to successful status. |

successThreshold must be 1 for startupProbe and livenessProbe. ReadinessProbe can set values greater than 1 to require multiple consecutive successes before returning the Pod to service.

Default values are not suitable for every application. For example, a 1-second timeout can be too short for heavy-starting apps, JVMs with long pauses, or containers frequently experiencing CPU throttling. Conversely, overly long timeouts and sparse periods can leave the system slow to detect a genuinely hung process.

### 2.1. Estimating time before a probe is considered failed

For periodic probes, you can estimate the failure detection window from periodSeconds, timeoutSeconds, and failureThreshold. For instance, if a probe runs every 10 seconds, waits up to 2 seconds each time, and requires 3 consecutive failures, the system takes multiple cycles to conclude failure. Exact timing also depends on check start time, probe execution duration, and kubelet scheduling.

For startupProbe, failureThreshold × periodSeconds is commonly used as an estimate of the startup budget. Example:

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 30
~~~

This configuration gives the application an approximately 300-second startup window before startupProbe is considered failed, depending on actual execution scheduling. While startupProbe has not yet succeeded, readinessProbe and livenessProbe are not executed. This prevents liveness from restarting an application merely because it needs a long initialization phase.

### 2.2. Probe types

Kubernetes supports common check types:

- **HTTP GET:** kubelet calls an HTTP endpoint; a success response in the 200–399 status code range counts as a passing probe.
- **TCP socket:** kubelet attempts to establish a TCP connection to the configured address and port. This verifies a listener accepts connections, not that business logic works properly.
- **Exec:** kubelet runs a command inside the container; exit code 0 is success. Heavy scripts or spawning many processes can increase load.
- **gRPC:** kubelet calls the gRPC server's health checking protocol on the configured port. The application must implement the matching health checking protocol.

Choose the probe type based on the application's observability capabilities. HTTP endpoints are usually easy to operate for APIs; gRPC probes fit when applications already implement the health protocol; TCP only fits when the goal is confirming a listener is open.

## 3. Signs of Overly Sensitive Probes

Overly sensitive probes commonly appear through one or more signs:

- Restart counts climb even though the application occasionally serves successfully.
- Pods toggle Ready/NotReady rapidly over short periods.
- Many containers restart around the same time under high cluster load.
- Deployment rollouts stall because new Pods fail to stay Ready long enough.
- EndpointSlices continuously add and remove endpoints.
- CPU spikes after every restart wave as applications rebuild caches, connection pools, or runtimes.
- Logs show frequent probe timeouts without matching application errors.
- Dependencies become even more overloaded after multiple replicas restart or reconnect together.

| Symptom | Likely mechanism | Impact |
|---|---|---|
| Short liveness timeout | Probe misses response during a GC pause or CPU throttling. | Container is restarted even though the process could self-recover. |
| Overly low readiness threshold | A few slow responses mark the Pod NotReady. | Traffic shifts onto fewer Pods, increasing load on remaining replicas. |
| Overly short startup budget | Application is marked failed before finishing initialization. | Restart loops; rollouts cannot advance. |
| Probe checking external dependencies | Slow database or external API fails probes across many Pods. | All replicas may restart or drop from the Service simultaneously. |
| Overly heavy probe handler | Every check executes a query or resource-heavy task. | Probe itself adds load and triggers more timeouts. |
| Overly long timeout | Probe takes a long time to confirm a real failure. | Slow detection; hung containers linger or Pods remain NotReady longer. |

A failing probe does not by itself prove the application is broken. Correlate probe timestamps, CPU/memory, restart counts, dependency status, logs, and endpoint status.

## 4. Why Can Overly Sensitive Probes Cause Cascading Disruptions?

### 4.1. Restart storms reduce serving capacity

Suppose a Deployment has six replicas. A liveness endpoint runs a database check with a 1-second timeout. The database slows down for a few seconds; probes time out across the board. Upon reaching failureThreshold, kubelet restarts multiple containers.

During restarts:

- Those Pods are temporarily unable to serve.
- Applications must reinitialize runtimes, caches, and connection pools.
- New containers open fresh connections to the database simultaneously.
- The already slow database gets hit with another wave of connections and initialization queries.
- Remaining Pods receive higher traffic, easily overload, and fail their probes too.

This is a negative feedback loop. A slow dependency makes the application restart; restarting adds load onto the dependency; rising load keeps failing probes.

~~~mermaid
flowchart TD
    A["Database slows down"] --> B["Liveness probe checking database times out"]
    B --> C["Multiple containers get restarted"]
    C --> D["Caches and connection pools reinitialize"]
    D --> E["Database receives extra connections and queries"]
    E --> F["Database becomes even more overloaded"]
    F --> B
~~~

Liveness should check the process's own ability to keep operating. If the process can recover once the database returns, do not restart it solely because the database is slow.

### 4.2. Readiness flapping concentrates traffic onto remaining replicas

Readiness probes do not restart containers, yet they can repeatedly add and remove Pods from serving endpoints. When multiple Pods become NotReady together, fewer healthy endpoints remain. Traffic concentrates onto those endpoints, driving up latency and potentially failing their readiness probes as well.

For example, a Deployment has four replicas, yet an overly short readiness timeout drops three Pods from the Service during a CPU throttling spike. The single remaining Pod absorbs most traffic, raising queue depth and latency. If the last Pod's probe times out too, the Service may be left with zero ready endpoints.

Readiness must reflect capacity for new traffic while tolerating brief jitter via thresholds. Use successThreshold greater than 1 to avoid bringing a Pod back too soon after a single passing check; failureThreshold must also be high enough not to drop a Pod from a lone outlier slowdown.

### 4.3. Rollouts stall or availability drops

Deployments generally wait for new Pods to become Ready before scaling down old Pods under a rolling update strategy. If probes are overly sensitive, new Pods may keep toggling NotReady or restarting. Then:

- updatedReplicas may increase while availableReplicas fails to reach target.
- Rollouts make no progress and may hit progressDeadlineSeconds.
- Old Pods continue running longer than expected.
- If maxUnavailable permits reduced availability, serving endpoint counts can fall below normal.

Readiness is a key part of rollouts. A misconfigured probe can cause a good release to be judged unready or a faulty release to be put into service prematurely.

### 4.4. Single dependency error spreads across multiple workloads

When multiple services share one database, DNS resolver, or external API, placing that dependency in each service's liveness probe allows a single-point error to trigger mass restarts across services. Workloads lose caches, open new connections, and retry in unison, placing heavier load on the dependent system.

Do not let a shared dependency decide liveness for every application. Readiness can reflect essential dependencies when an application truly cannot handle requests without them, though you should consider degraded modes, caches, queues, or fallbacks.

## 5. Designing Health Endpoints with Proper Semantics

An application should provide separate endpoints for startup, readiness, and liveness if their semantics differ. Endpoints do not strictly have to run completely different logic, yet each endpoint's contract must be clear.

| Example endpoint | Answers | Should check | Should avoid |
|---|---|---|---|
| /startupz | Has foundational application initialization completed? | Config loading, creating needed structures, opening listeners, initializing mandatory components. | Waiting on all background tasks unneeded for first requests or deep-checking every dependency. |
| /readyz | Can the Pod accept more requests right now? | Initialization status, request acceptance capacity, needed internal resources, and truly mandatory dependencies. | Unbounded deep queries to multiple external systems on every probe. |
| /livez | Is the process still capable of continuing operation? | Event loop responsiveness, core workers not deadlocked, unrecoverable internal state. | Checking databases, message brokers, or external APIs merely because they are slow. |

### 5.1. Liveness should focus on the process

A good liveness endpoint typically:

- Is served locally by the application process.
- Has very low cost and stable response time.
- Does not create transactions or run database queries.
- Does not fan out across multiple dependencies.
- Returns failure when the process is genuinely stuck or unable to continue processing.
- Has sufficient timeout and thresholds to tolerate brief jitter.

Do not make liveness overly "smart." If the endpoint checks every dependency, it can turn a temporary flaw in another system into a restart command for the application itself.

### 5.2. Readiness can check dependencies within limits

Readiness answers whether the application can accept new traffic. Some dependencies may be mandatory. For example, an API cannot process any requests if the primary database is completely unreachable. In that case, readiness can reflect database connectivity, using short timeouts, cached check state, or bounded checking mechanisms.

Consider:

- Can the application serve partial functionality when a dependency fails?
- Are there caches or queues to keep accepting work?
- Will one dependency failure make all replicas NotReady simultaneously?
- Do readiness checks add extra load onto the dependency?
- Is there hysteresis or thresholding to prevent continuous state flipping?

If all replicas query a database every few seconds, probes can generate significant background query load. In large clusters, avoid probe fan-out and favor internal signals updated in a controlled manner.

### 5.3. Startup should allow realistic initialization time

Startup probes help applications with long or variable startup durations. Instead of setting large initialDelaySeconds everywhere, use startupProbe with a period and failureThreshold reflecting the maximum acceptable duration.

Startup should verify the application is ready to enter the readiness/liveness phase. If the application has long migration steps or needs to load large data, separate mandatory initialization tasks from background work that can finish after the Pod begins serving.

Do not increase the startup budget indefinitely to mask startup bugs. If an application cannot finish within its expected window, check logs, dependencies, image, configuration, and resources.

## 6. Probe Configuration Example Avoiding Restarts on Slow Dependencies

An API can declare separate startup, readiness, and liveness probes:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: example/catalog-api:2.1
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
            timeoutSeconds: 3
            failureThreshold: 3
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
~~~

This is an illustrative configuration; values must be tuned to startup times, endpoint latency, load, and application availability objectives.

- Startup probe runs every 5 seconds with a 2-second timeout and requires 36 consecutive failures to conclude startup failed. The startup window is roughly 180 seconds.
- Readiness probe requires two consecutive successes before returning the Pod to Ready. Three consecutive failures mark the Pod unready.
- Liveness probe checks the process every 10 seconds and allows three consecutive failures before kubelet restarts the container.
- Readiness and liveness do not share an endpoint so they can reflect two different states.

The /livez endpoint in this example does not check the database. /readyz can inspect application state and essential dependencies in a bounded way. If the database is slow yet the application can keep serving cache reads or enter degraded mode, readiness should reflect that capability instead of automatically removing all Pods.

## 7. Choosing Timeouts and Thresholds Based on Data

Do not pick timeouts by guesswork or copy them from another workload. Measure probe endpoint response times under conditions such as:

- Normal and peak load.
- CPU throttling or contended nodes.
- Garbage collection or runtime pauses.
- Cold startup after image pull.
- Slow or disconnected dependencies.
- Node drains or concurrent rollouts.

If p99 of the liveness endpoint under valid load is 1.5 seconds, a 1-second timeout can trigger false failures. However, raising the timeout to 30 seconds can also make a genuinely hung process wait too long before restarting. Set the timeout above normal latency with safety margin, yet aligned with failure detection goals.

### 7.1. Tuning individual parameters

| Parameter | When too low | When too high |
|---|---|---|
| timeoutSeconds | A single slow response counts as failure. | Slow detection of hung processes; probes can hold resources longer. |
| periodSeconds | Probes run frequently, adding load and catching brief fluctuations. | Slow failure detection and slow readiness updates. |
| failureThreshold | A few transient errors trigger restarts or NotReady. | Real outages persist longer before remediation. |
| successThreshold (readiness) | Pod may flap back to Ready after a single success. | Pod recovers more slowly before receiving traffic. |
| initialDelaySeconds | Probe starts before the application can respond. | Delays startup failure detection if startupProbe is not used. |

Changing one parameter at a time helps pinpoint which factor causes false failures. After each change, track restart counts, Pod Ready, endpoint counts, latency, and rollout duration.

### 7.2. Hysteresis and avoiding flapping

Hysteresis means not flipping state too easily when a signal fluctuates around a threshold. In probes, failureThreshold and successThreshold form a simple hysteresis mechanism:

- Require multiple consecutive failures before switching to NotReady or restarting.
- Optionally require multiple consecutive successes before switching back to Ready.

For readiness, successThreshold greater than 1 reduces flapping. Avoid setting thresholds overly high when fast traffic recovery is needed. The goal is balancing stability and responsiveness.

## 8. How Probes, Services, and Rollouts Interact

When readiness fails, the Pod is not considered Ready and its endpoint is normally excluded from regular Service traffic. EndpointSlice reflects endpoint status. Once readiness recovers, the endpoint can be restored.

When liveness or startup reaches the failure threshold, kubelet terminates the container. For Pods managed by a Deployment, restartPolicy is Always, so kubelet tries restarting the container within the same Pod. If the Pod is deleted or no longer exists, ReplicaSet can create a replacement Pod to maintain replica counts.

~~~mermaid
sequenceDiagram
    participant K as Kubelet
    participant P as Pod / Container
    participant A as Kubernetes API server
    participant C as EndpointSlice controller
    participant E as EndpointSlice
    participant S as Service traffic
    K->>P: Run readiness probe
    P-->>K: Timeout or failure
    K->>A: Update Pod status condition
    A-->>C: Notify Pod status change
    C->>E: Update endpoint condition
    E-->>S: Endpoint excluded from normal traffic
    K->>P: Run liveness probe
    P-->>K: Consecutive failures reach threshold
    K->>P: Terminate and restart container
    K->>P: Probe again once container runs
~~~

### 8.1. Faulty readiness can leave a Service with no endpoints

If a readiness endpoint checks a failing dependency and every replica turns NotReady, the Service can end up with zero serving endpoints. Service DNS may still resolve the ClusterIP; the issue lies in the ready backend pool.

When encountering this state, inspect:

~~~bash
kubectl get pods -n production -l app=catalog-api
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=catalog-api -o wide
kubectl describe service catalog-api -n production
~~~

Count Ready endpoints and compare against Pod conditions. Do not check only Pod phase Running; Running does not mean Ready.

### 8.2. Faulty liveness can cause mass restarts

If liveness checks a database or external endpoint outside the cluster, a shared outage can make many Pods restart together. After fixing probes, monitor:

~~~bash
kubectl get pods -n production -l app=catalog-api -w
kubectl get pods -n production -l app=catalog-api \
  -o custom-columns=NAME:.metadata.name,RESTARTS:.status.containerStatuses[*].restartCount,READY:.status.containerStatuses[*].ready
kubectl get events -n production --sort-by=.lastTimestamp
~~~

If restart counts climb in waves, correlate timestamps with CPU throttling, memory pressure, dependency latency, and probe events. Simultaneous restart waves usually point to a shared cause rather than random independent container errors.

### 8.3. Readiness affects rollouts, while PDB does not fix probes

Deployments use readiness to evaluate whether new Pods can serve. If readiness is overly sensitive, rollouts may never achieve enough available replicas and stall.

PodDisruptionBudget limits certain voluntary disruptions via the Eviction API. PDB does not prevent kubelet from restarting containers due to failed liveness/startup probes and cannot fix a broken readiness endpoint. Do not use PDB as a substitute for proper probes.

## 9. Step-by-Step Diagnosis of Overly Sensitive Probes

When Pods restart or remain repeatedly NotReady, gather evidence before raising timeouts or deleting Pods.

### Step 1: Identify which probe failed

~~~bash
kubectl describe pod <pod-name> -n production
~~~

In Events, look for messages such as:

- Liveness probe failed
- Readiness probe failed
- Startup probe failed
- Back-off restarting failed container

Read the exact container name and probe type. If only readiness failed, restart count may not increase.

### Step 2: Inspect container status and previous run

~~~bash
kubectl get pod <pod-name> -n production -o yaml
kubectl logs <pod-name> -n production -c api --previous
~~~

Check restartCount, lastState, reason, exitCode, startedAt, and finishedAt. `--previous` logs are helpful when the container restarted and prior logs are still retained by the runtime.

If reason is OOMKilled, investigate memory usage and limits; do not blame every restart on liveness probes merely because they occurred closely in time.

### Step 3: Compare probe config against response times

Check timeoutSeconds, periodSeconds, failureThreshold, successThreshold, initialDelaySeconds, and startupProbe. Measure the probe endpoint from inside the Pod or using a method equivalent to kubelet's check.

If the endpoint only slows down during CPU throttling, inspect CPU limits and throttling metrics. If it slows during GC pauses, check runtime metrics and pause durations. If it slows due to a dependency, verify whether that dependency truly belongs in liveness.

### Step 4: Inspect readiness and Service endpoints

~~~bash
kubectl get pods -n production -o wide
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=<service-name> -o yaml
~~~

Identify Ready Pod counts, serving endpoints, and when endpoints were excluded. If all Pods go NotReady together, look for shared dependencies or node conditions before fixing individual Pods.

### Step 5: Check rollout and availability

~~~bash
kubectl rollout status deployment/<deployment-name> -n production
kubectl describe deployment <deployment-name> -n production
kubectl get replicasets -n production -l app=<app-label>
~~~

Compare updatedReplicas, readyReplicas, availableReplicas, Deployment conditions, and events. If new Pods are not Ready, inspect probes alongside startup logs. If rollouts scale down old Pods too early, check maxUnavailable, maxSurge, and minReadySeconds configuration.

### Step 6: Look for shared causes in nodes or dependencies

- Node CPU pressure, memory pressure, or disk pressure.
- CPU throttling and container resource limits.
- Slow databases, DNS, message brokers, or external APIs.
- NetworkPolicy, CNI, or Service endpoint changes.
- Probe handlers running overly heavy queries or tasks.
- Multiple workloads sharing one health check endpoint or dependency.

After identifying root cause, tune probes and/or application resources, then observe over a representative load window to confirm false failures dropped while real failures are still caught.

## 10. Incident Example: Liveness Querying Database Causes a Restart Storm

A Deployment has eight replicas. Its liveness endpoint /health runs a SELECT 1 query against the database with a 1-second timeout. The database hits high load for 5 seconds. All Pods can experience three consecutive probe timeouts.

Consequences:

1. Kubelet restarts containers across multiple Pods.
2. Each new container opens a connection pool and loads caches.
3. The database receives a simultaneous wave of new connections.
4. Pods are NotReady during startup; traffic concentrates on remaining replicas.
5. The database and remaining Pods endure rising load.
6. Liveness fails again, repeating the cycle.

Appropriate remediation:

- Separate /livez from /readyz.
- /livez checks only whether the process can continue operating.
- /readyz reflects traffic eligibility, optionally using dependency status updated with bounded timeouts and frequency.
- Cap connection pools to prevent reconnect storms.
- Enforce timeouts and bounded retries on database requests.
- Tune readiness thresholds to avoid flapping during brief database latency swings.
- Monitor database connection counts, probe latency, restart counts, and endpoint counts after changes.

If the database truly cannot serve any requests, readiness can remove Pods from the Service to avoid continuously returning errors. Restarting processes, however, will not heal the database; it only launches fresh processes connecting to the same failing dependency.

## 11. Design Principles to Avoid Cascading Disruptions

1. **Define three states separately:** startup complete, able to keep running, and ready for traffic.
2. **Keep external dependencies out of liveness:** unless the application cannot self-recover without that dependency and restarting has been explicitly evaluated.
3. **Keep probes lightweight:** do not run heavy queries, fan out to many services, or allocate new resources per probe.
4. **Set timeouts from measurements:** measure endpoint p95/p99 under load and include safety margin.
5. **Use startupProbe for long startups:** do not use liveness to force faster startup.
6. **Prevent readiness flapping:** choose appropriate failureThreshold and successThreshold; watch endpoint churn.
7. **Spread risk:** avoid having all replicas depend on a single probe endpoint or dependency capable of causing simultaneous failures.
8. **Bound connection pools:** restarts and scaling must not exceed dependency connection capacity.
9. **Verify rollouts:** ensure readiness, maxSurge, maxUnavailable, and minReadySeconds match replica counts.
10. **Monitor post-change results:** restart counts, availability, endpoint counts, latency, error rates, and rollout times.

There is no single optimal probe preset for all applications. The goal is detecting genuine failures fast enough without turning brief fluctuations into actions that break serving capacity.

## 12. Common Misconceptions

- **"Every failed probe restarts the container."** Only startup and liveness can trigger restarts after exceeding failureThreshold; readiness only affects ready status.
- **"Liveness must check the database to verify the app is healthy."** A slow database does not mean the process is stuck; putting dependencies in liveness can trigger a restart storm.
- **"Readiness failure means the Pod stopped."** The container can still be Running; the Pod is simply not considered Ready for normal traffic.
- **"Increasing timeout as high as possible is safer."** Overly high timeouts delay real failure detection and can hold requests/probes open longer.
- **"Startup probe is just initialDelaySeconds."** Startup probes actively check startup progress and use thresholds; while not yet successful, liveness/readiness do not run.
- **"PodDisruptionBudget prevents all disruptions."** PDB applies to certain voluntary disruptions via the Eviction API; it does not block liveness restarts or unplanned outages.
- **"Pod Running means the Service can send traffic."** Readiness and EndpointSlices decide whether an endpoint serves normal traffic.
- **"Probe handlers can run arbitrary deep checks."** Heavy probes can generate self-inflicted load and slow down the system.
- **"Frequent restarts are good self-healing."** Restarts only help when a process can recover after relaunching; dependency or configuration errors typically persist.

## 13. Self-Check Questions

1. What different questions do startupProbe, livenessProbe, and readinessProbe answer?
2. Why does readiness failure not restart a container yet can still disrupt service?
3. How do failureThreshold, periodSeconds, and timeoutSeconds combine to determine when a probe is considered failed?
4. Why does startupProbe prevent restarting slow-starting applications?
5. When a database slows down, what sequence of events can a liveness probe checking the database trigger?
6. How does readiness successThreshold help reduce flapping?
7. Why can multiple Pods going NotReady together overload remaining replicas?
8. Does PodDisruptionBudget prevent kubelet from restarting containers on liveness failure?
9. When a Pod restarts, which fields and events should be inspected to determine the cause?
10. How can you verify after relaxing probes that the system still catches genuine failures?

Probes are workload lifecycle control signals, so overly sensitive configurations can create the very outages they are meant to prevent. Startup protects initialization, liveness identifies processes unable to continue operating, and readiness governs traffic reception. When endpoints are lightweight with clear semantics and data-backed timeouts/thresholds, clusters can remove genuinely unready Pods without turning brief slowdowns into restart storms or cascading disruptions.
