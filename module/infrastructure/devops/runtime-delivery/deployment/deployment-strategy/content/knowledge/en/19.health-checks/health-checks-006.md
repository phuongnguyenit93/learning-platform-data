# Evaluating the Impact of Health Checks on Traffic Withdrawal and Admission

**Chapter: Health Checks**

This lesson belongs to module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, focusing on safe deployments on Kubernetes or cloud platforms. Health checks do more than report whether an app is alive or has finished starting up. Check results also determine whether an instance can accept new traffic, gets pulled from a Service/load balancer, allows a rollout to proceed, or gets restarted upon failure.

An overly lenient health check can admit unready Pods into service. An overly strict health check can pull every Pod from traffic or trigger restart loops. Controlling rollouts requires distinguishing startup, readiness, and liveness; knowing where each check runs; measuring state propagation delay to the data plane; and designing warm-up, traffic admission, withdrawal, and connection draining as one unified workflow.

## 1. How Do Health Checks Impact Traffic?

Health checks serve as signals guiding how components handle an instance:

- When an instance **meets traffic admission criteria**, the orchestrator can add it to endpoint lists or mark the target healthy.
- When an instance **is no longer ready**, the orchestrator can stop sending new requests to that instance.
- When an instance **is no longer functioning**, the runtime can restart the container or replace the instance.
- When an instance **is starting up**, the system can wait before beginning other checks or admitting traffic.

Simplified flow:

~~~mermaid
flowchart TD
    A["Container is created"] --> B["Startup check"]
    B -->|Not complete| C["No traffic yet"]
    C --> B
    B -->|Succeeded| D["Readiness check"]
    D -->|Not Ready| E["Accept no new requests"]
    E --> D
    D -->|Ready| F["Service / Load Balancer may select instance"]
    F --> G["Serving traffic"]
    G -->|Readiness fails or drain starts| E
    G -->|Liveness fails| H["Runtime restarts container"]
    H --> B
~~~

Distinguish **traffic withdrawal** from **restarts**. Readiness failure normally only removes the Pod from Ready Service endpoints; it does not restart the container automatically. Liveness failure is what triggers kubelet to restart the container. Startup probes protect slow-initializing apps and delay liveness/readiness until startup succeeds.

## 2. Three Probe Types in Kubernetes

| Probe | Question to Answer | Primary Impact on Failure |
|---|---|---|
| Startup | Has the application finished initializing? | Container restarts if startup fails within limits |
| Readiness | Can the instance accept and handle new requests right now? | Pod is marked unready and typically removed from endpoints serving new traffic |
| Liveness | Is the process still working in a self-recoverable manner? | Kubelet restarts container after configured consecutive failures |

### 2.1. Startup Probe

Startup probes target slow-starting apps, for instance:

- Loading configuration and certificates.
- Restoring local caches or state.
- Creating connection pools.
- Loading models or indexes.
- Running mandatory initialization steps.
- Opening listeners after initialization finishes.

When a startup probe is configured, Kubernetes does not run readiness or liveness probes for that container until the startup probe succeeds. If startup fails within the retry limit, the container restarts.

Startup probes eliminate the need for overly long liveness timeouts just to wait out startup. They also prevent liveness from mistaking legitimate data loading for a hung app.

### 2.2. Readiness Probe

Readiness probes answer whether a Pod can receive new traffic. When it fails, the Pod is marked NotReady; the endpoint controller updates endpoint state so the Service skips that Pod for new traffic once changes reach relevant components.

Readiness is suited for verifying:

- Required initialization is complete.
- Primary listeners and handlers are ready.
- The app is not draining.
- Minimum local state or cache is ready.
- Mandatory dependencies for specific requests are usable, provided checking reflects true serving capability without cascading side effects.

Readiness should not act as a second liveness probe. A transient error in a shared dependency does not necessarily mean the process needs restarting.

### 2.3. Liveness Probe

Liveness probes determine whether the process is stuck or in an unrecoverable state, such as:

- Deadlocked event loop.
- Critical worker threads stopped advancing.
- Process wedged in an internal error state.
- Internal watchdog detects the main processing loop stopped running.

Liveness should not depend directly on databases, caches, or external APIs if faults there cannot be fixed by restarting the process. If the database disconnects and every Pod fails liveness together, Kubernetes may mass-restart Pods while the database remains broken, compounding the outage.

## 3. Readiness, Liveness, and Startup Cannot Substitute for One Another

Suppose an app finished starting up yet briefly loses database connectivity:

- Startup still succeeds because initialization already finished.
- Liveness still succeeds because the process/event loop operates normally.
- Readiness can fail if the app cannot serve any critical request right now; or remain passing if useful fallbacks/degraded modes exist.

Suppose a Pod is draining for a rollout:

- Startup already completed.
- Liveness still succeeds.
- Readiness flips to failure to stop new traffic.
- The app keeps existing requests/connections open until completion or drain deadline.

Suppose a process deadlocks:

- Startup succeeded earlier.
- Readiness may fail if the health handler still responds and detects unservable state.
- Liveness fails so the runtime restarts the process.

| Scenario | Startup | Readiness | Liveness |
|---|---|---|---|
| Loading model for the first time | Not passed | Not running with startup probe | Not running with startup probe |
| Started, operating normally | Passed | Passed | Passed |
| Healthy process currently draining | Passed | Failed | Passed |
| Shared dependency temporarily failing | Passed | Per serving capability/fallback | Usually still passes |
| Event loop hung | Passed earlier | May not respond | Failed |
| Pod has not warmed cache yet | Passed if init complete | May fail if cache is a serving condition | Passed |

## 4. How Kubernetes Updates Endpoints When Readiness Changes

Pod readiness is part of Pod status. The Service controller and EndpointSlice controller use it to update endpoint lists.

When a Pod becomes NotReady:

1. Readiness probe fails enough consecutive times.
2. Pod `Ready` condition becomes `False`.
3. `EndpointSlice` marks the endpoint no longer Ready for new traffic.
4. Data planes like `kube-proxy`, CNI/eBPF dataplanes, Ingress, or service meshes pick up changes via their own mechanisms.
5. New requests stop arriving at that Pod.

This is not an instantaneous synchronized operation across every node and proxy. Delays occur due to probe intervals, thresholds, controller reconciliation, watch propagation, proxy programming, and external load balancer health checks.

Inspection commands:

~~~bash
kubectl get pods -n production -l app=catalog-api
kubectl get endpointslice -n production   -l kubernetes.io/service-name=catalog-api -o yaml
kubectl describe pod -n production <pod-name>
kubectl get events -n production --sort-by=.lastTimestamp
~~~

In `EndpointSlice`, inspect conditions like `Ready`, `Serving`, and `Terminating`. A terminating endpoint may still be marked `Serving` during draining while no longer `Ready` for normal traffic. Handling of terminating endpoints also depends on proxies, Service traffic policies, and dataplanes; verify on your actual cluster.

Readiness false does not close established connections. It controls endpoint selection for new traffic. Connection draining and graceful shutdown must be implemented separately.

## 5. External Load Balancers Have Separate Health Checks

In cloud environments, load balancers may evaluate targets via their own health checks. Target state on the load balancer does not necessarily change simultaneously with Pod Ready.

Multiple layers may exist:

- Kubernetes readiness probes check containers/Pods.
- `EndpointSlice` reflects Service endpoints.
- Ingress controllers or service meshes have endpoint health/ejection logic.
- Cloud load balancers check nodes, NodePorts, or Pod IPs depending on target mode.
- DNS/global traffic managers run regional or endpoint checks.

Example:

~~~mermaid
flowchart TD
    P["Pod readiness"] --> E["EndpointSlice"]
    E --> K["Kubernetes Service dataplane"]
    E --> I["Ingress / Service Mesh"]
    I --> L["Cloud Load Balancer target"]
    L --> C["Client traffic"]
    H["Separate LB health probe"] --> L
~~~

Determine what the load balancer checks:

- Are nodes answering NodePort health checks?
- Are Pod IPs/targets answering directly?
- Does the health endpoint actually test application readiness?
- Does the target group have a deregistration delay or connection draining?
- What are the health thresholds and intervals?
- Are multiple LB/region layers involved?

A target can be Healthy in an external LB even with Pod readiness false if the LB checks only nodes or a different endpoint. Conversely, a Pod can be Ready while the LB target is not yet Healthy due to pending consecutive successes or misconfigured network/ports.

Do not collapse these states into one `Healthy` indicator on dashboards. Show the source and last-updated timestamp for each signal.

## 6. Impact of Probe Intervals and Thresholds

Probes do not detect state changes the instant an application transitions. Reaction time depends on:

- `periodSeconds`: time between probes.
- `timeoutSeconds`: maximum wait per probe.
- `failureThreshold`: consecutive failures before marking failed.
- `successThreshold`: consecutive successes before restoring readiness.
- `initialDelaySeconds`: delay before the first probe.
- Startup probe budget: startup limit before restarting the container.

Readiness example:

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 2
~~~

If the endpoint begins failing right after a passing probe, several probe cycles may elapse before it is marked NotReady. Do not treat `failureThreshold × periodSeconds` as exact clock time because probe schedules, timeouts, scheduling, and controller propagation alter actual timings.

Key notes:

- Readiness can use `successThreshold` > 1 to avoid sending traffic immediately to a flapping endpoint after a single good reply.
- Liveness and startup probes require `successThreshold` = 1.
- Too-short timeouts cause false negatives on busy nodes or CPUs.
- Too-short periods increase health endpoint load and can amplify incidents.
- Too-low failure thresholds cause flapping; too-high thresholds slow detection of broken instances.

Measure the actual duration from deliberately failing readiness until new requests stop hitting the Pod. That is the path's true withdrawal latency.

## 7. Designing Health Check Endpoints

Applications can expose dedicated endpoints:

| Endpoint | Meaning | Appropriate Checks |
|---|---|---|
| `/startup` | Initialization complete | Config loaded, listeners and mandatory components ready |
| `/ready` | Can accept new requests | Not draining, primary handlers can serve, local prerequisites met |
| `/live` | Process can keep running | Event loop/main workers progressing, no deadlock |

Exact URLs are flexible; separating semantics is what matters.

Health endpoints should:

- Return fast with short, predictable timeouts.
- Have minimal reliance on shared resources.
- Avoid heavy queries or data mutations.
- Never expose credentials, connection strings, topology, or sensitive errors.
- Return clear status codes: success when passing, error codes when failing.
- Track probe counts and NotReady reasons separately.
- Avoid complex authentication blocking kubelet/LB calls; restrict access via network or endpoint policies instead.

Do not return 200 just because the process is running. Equally, do not check every dependency on every probe if doing so creates heavy load or cascades.

## 8. Should Readiness Check Databases and Dependencies?

This is an architectural decision with no universal answer.

Readiness may check a dependency if requests cannot be meaningfully processed when it is unavailable. For example, an order-writing API cannot accept requests if the primary database cannot commit. However, if every Pod checks a failing database and turns NotReady together, the Service may have zero endpoints left to return controlled errors or fallbacks.

Consider:

- Is the dependency required for all routes?
- Does the application have degraded mode or cache/fallbacks?
- Is the dependency fault local or system-wide?
- Does failing readiness cut off health/diagnostic endpoints?
- Does probing the dependency add load while it is already overloaded?
- When the dependency recovers, can Pods self-recover without restarting?

A clean pattern is having readiness evaluate overall instance serving capability from monitored/cached state rather than firing fresh queries on every probe. Liveness checks only process progress, never restarting Pods solely over external database disconnects.

If an API serves routes with differing dependencies, a single Pod readiness gate can be too coarse. Splitting services, routes, or traffic classes by capability can avoid pulling an entire Pod from all request types due to an unrelated dependency.

## 9. Traffic Admission: When Does a New Pod Start Receiving Traffic?

When a new Pod starts, admission steps typically include:

1. Container runs and startup probe succeeds.
2. Application completes required initialization.
3. Readiness probe succeeds enough consecutive times.
4. Pod `Ready` condition turns `True`.
5. `EndpointSlice` updates the endpoint as Ready.
6. Service dataplane, Ingress, mesh, or external LB receives updates.
7. Endpoint begins getting selected for new requests.

When traffic actually arrives depends on the path. For internal Services, `kube-proxy` or the dataplane updates endpoints. Cloud LBs also involve target registration and health thresholds. Service mesh proxies may await endpoint updates and apply policies.

### 9.1. Passing Readiness Does Not Guarantee Warm-Up Is Complete

A Pod can pass `/ready` yet lack full capacity to absorb load:

- Cold caches.
- Incomplete JIT compilation.
- Connection pools below target size.
- Partially loaded models/indexes.
- Incomplete background refreshes.
- Unsettled local rate limits or worker pools.

Admitting traffic too early can hit initial requests with high latency or errors. Extra readiness conditions can withhold Ready until warm-up completes, or proxies/LBs can apply slow-start/gradual traffic ramping where supported.

Do not use fixed sleeps instead of real readiness signals. Warm-up needs timeouts, metrics, and completion criteria.

### 9.2. Readiness Gates and `minReadySeconds`

Kubernetes supports readiness gates to inject external controller conditions into a Pod's `Ready` condition—for example, confirming target registration or preparatory steps. A controller must actively update that condition; declaring a gate without a controller leaves the Pod permanently unready.

Deployments offer `minReadySeconds` so Pods must stay Ready continuously before counting as `Available` for rollout progression. This helps rollout controllers verify stability, yet **does not delay traffic admission**: Services can place Pods into endpoints as soon as they become Ready before `minReadySeconds` elapses.

If you need to delay traffic admission, control readiness or traffic routing directly rather than relying on `minReadySeconds`.

## 10. Traffic Withdrawal: When Does a Pod Stop Receiving New Requests?

Pods can be removed from traffic when:

- Readiness probes fail.
- The app proactively enters draining.
- Pod termination begins.
- A controller removes the endpoint from the Service.
- An external LB marks the target unhealthy.
- A service mesh ejects the endpoint via outlier detection.
- Operators adjust routing or rollout policies.

During traffic withdrawal, distinguish three milestones:

1. **Withdrawal decision:** system decides the endpoint should stop getting new requests.
2. **Data-plane convergence:** proxies/LBs/nodes receive the new configuration.
3. **Connection drain complete:** existing requests/connections finish or close per policy.

Readiness false primarily influences endpoint selection for new requests. It does not guarantee existing connections disappear.

A Pod receiving zero new requests may still hold active HTTP keep-alives, WebSockets, gRPC streams, or long-running requests. Applications must stop accepting new streams, complete in-flight work, and close connections before the grace period expires.

## 11. Coordinating Readiness with Graceful Shutdown

A safe shutdown sequence typically follows:

1. Application receives drain signal or Pod gets a deletion timestamp.
2. Application flips readiness to false.
3. `EndpointSlice` and proxies/LBs propagate the change.
4. Application stops accepting new requests; sends `GOAWAY` for HTTP/2/gRPC if needed.
5. In-flight requests finish within the drain window.
6. Workers stop taking new jobs; active jobs finish or checkpoint/ack per policy.
7. Application flushes state and closes connection pools.
8. Process exits before termination grace period ends.

A `preStop` hook can introduce a propagation buffer, though hook execution runs inside the termination grace period. Never assume a fixed sleep guarantees every load balancer stopped sending traffic. Measure real propagation delays and rely on proxy/application drain mechanisms.

Readiness failure does not replace connection draining. Conversely, closing listeners without updating readiness/endpoints lets proxies keep picking the Pod and hitting connection resets.

## 12. Health Checks and Rolling Updates

The Deployment controller uses Pod Ready/Available states to orchestrate rollouts.

Key parameters:

- `maxSurge`: Pods allowed above desired replicas during rollout.
- `maxUnavailable`: Pods allowed unavailable during rollout.
- `minReadySeconds`: continuous Ready time required before counting Available.
- `progressDeadlineSeconds`: time a rollout may stall without progress before reporting progress failure.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  minReadySeconds: 15
  progressDeadlineSeconds: 600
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
          image: registry.example.com/catalog-api:4.8.2
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

In this example, the startup probe grants up to roughly 30 checks spaced 5 seconds apart, plus timeout/scheduling effects. This is illustrative and must match measured startup latency.

With `maxUnavailable` at 0, the rollout waits for new Pods to become Available before scaling down old Pods per policy. If readiness never succeeds, the rollout stalls and stops advancing. If readiness is too permissive, under-provisioned Pods receive traffic while Deployment still marks them Available.

**`minReadySeconds` is not a traffic warm-up delay.** Services can put Pods into endpoints as soon as they become Ready; `minReadySeconds` only governs how Deployment computes Available.

## 13. Overly Strict vs. Overly Lenient Health Checks

| Config / Issue | Impact on Traffic | Possible Consequences |
|---|---|---|
| Overly strict readiness | Pods pulled from endpoints | Capacity drops, zero endpoints left, rollout stalls |
| Overly lenient readiness | Pods receive traffic prematurely | Failed requests, high latency, overload |
| Liveness checks shared dependency | Multiple Pods restart simultaneously on dependency error | Restart storms and slow recovery |
| Probe interval too short | States oscillate rapidly | Endpoint flapping and higher health endpoint load |
| Failure threshold too low | Traffic pulled on brief slowdown | Capacity fluctuates, rollouts disrupted |
| Success threshold too low | Pods rejoin traffic after one good response | Traffic admitted before instance stabilizes |
| Probe timeout too short | Probes time out on busy nodes | False unhealthy |
| Health endpoint runs heavy queries | Probes add load to dependencies | Amplifies ongoing incidents |
| Missing startup probe | Liveness starts too early | Restarts before initialization finishes |
| Missing drain | Endpoints removed yet connections severed | Request resets, stream errors, or duplicate jobs |

Health checks must balance detection speed with stability. Base thresholds on real load and latency rather than default examples alone.

## 14. Impact of Health Checks on Canary and Blue-Green

### 14.1. Canary

Canary requires two signals:

- Pod/target health confirming instances can accept traffic.
- Release/variant metrics confirming the new version actually serves well.

Pod Ready proves only that health checks passed, not positive business outcomes. Canary still requires tracking error rates, latency, saturation, business metrics, and rollback guardrails.

When a Candidate becomes NotReady, traffic routers must stop sending new traffic to it. If the Candidate stays Ready while error rates climb, health endpoints may miss business faults; metric-based analysis and weight-reduction/rollback decisions are needed.

### 14.2. Blue-Green

Blue-Green maintains two environments and shifts traffic between them. Before cutover:

- Green must pass startup/readiness.
- Green's external LB targets and routes must be Healthy.
- Warm-up and synthetic checks must complete.
- Database/API compatibility must allow Green to serve.
- Blue must stay ready throughout the rollback window.

After cutover, if Green loses readiness, routing can switch back to Blue. However, if Green already wrote data in a schema Blue cannot read, rolling traffic back may be unsafe even if Blue targets are Healthy.

Health checks verify technical serving readiness; they do not replace data compatibility checks or rollback readiness.

## 15. Readiness for Workers and Background Jobs

For workers, readiness usually does not correspond to HTTP traffic. It governs whether the worker pulls new jobs from queues.

A draining worker must:

- Stop polling or receiving new messages.
- Complete active jobs or checkpoint.
- Ack/commit only after side effects are safely persisted.
- Renew visibility timeouts/leases while jobs continue running.
- Close consumer connections once zero in-flight jobs remain.

If readiness flips NotReady yet the worker keeps polling the queue, the health signal fails to block new jobs. Integrate readiness/drain state directly with the queue consumer loop.

Worker liveness should verify processing loop progress rather than merely answering HTTP. A worker processing zero messages because the queue is empty is not unhealthy.

## 16. Observing and Measuring Health Check Effectiveness

Dashboards should separate signals by layer:

| Signal | Source | Question |
|---|---|---|
| Startup probe result | Kubelet/Pod status | Has initialization completed? |
| Readiness result | Kubelet/Pod condition | Is the Pod considered Ready? |
| Liveness result/restart count | Kubelet/container status | Did health checks restart the process? |
| `EndpointSlice` Ready/Serving/Terminating | Kubernetes API | How does the Service view endpoints? |
| Proxy endpoint state | Ingress/service mesh | Did proxies receive endpoint updates? |
| LB target health | Cloud LB | Was the target admitted/withdrawn? |
| Active connections/in-flight | Application/proxy | Are requests still running? |
| Traffic share | Access logs/metrics | Which version/Pod actually receives new requests? |
| Warm-up duration | Application metrics | How long until the Pod reaches serving capacity? |
| Withdrawal latency | Correlated timestamps | How long from readiness failure to final new request? |
| Admission latency | Correlated timestamps | How long from readiness success to first request? |

Attach dimensions like cluster, region, service, release ID, Pod, and probe type in logs/traces. In metrics, avoid high-cardinality labels such as request ID or user ID.

### 16.1. Measuring Admission and Withdrawal Latency

Record timestamps:

~~~text
Admission:
  t0 = startup completed
  t1 = readiness first success
  t2 = Pod Ready condition true
  t3 = EndpointSlice endpoint Ready
  t4 = proxy/LB target healthy
  t5 = first production request

Admission latency = t5 - t1

Withdrawal:
  w0 = readiness first failure or drain requested
  w1 = Pod Ready condition false
  w2 = EndpointSlice endpoint no longer Ready
  w3 = proxy/LB stops selecting target
  w4 = last new request received
  w5 = last in-flight connection/request completed

Withdrawal latency = w4 - w0
Drain duration = w5 - w4
~~~

Separate withdrawal latency from drain duration to tell when new requests stopped arriving versus how long existing connections remained open. Seeing Pod `Ready=False` alone does not prove the load balancer stopped sending traffic.

## 17. Runbook for Verifying Health Checks During Rollout

**Step 1 – Map health signals**

- List startup/readiness/liveness probes.
- List Ingress, service mesh, and cloud LB health checks.
- Record endpoints, ports, intervals, timeouts, and thresholds.
- Identify which components actually steer traffic.

**Step 2 – Define semantics**

- Startup reports only initialization completion.
- Readiness reports only ability to take new requests/jobs.
- Liveness reports only whether the process needs restarting or can self-recover.
- Define degraded modes and mandatory dependencies.

**Step 3 – Set probe budgets**

- Choose periods/timeouts/thresholds from measured latency.
- Estimate approximate fault detection and recovery times.
- Check startup budgets and restart behaviors.
- Avoid overly frequent probes or heavy dependency queries.

**Step 4 – Test traffic admission**

- Create a new Pod in staging.
- Observe startup success, readiness success, and Pod Ready.
- Track `EndpointSlice`, proxy, and LB target health.
- Send synthetic requests to capture the first arriving request.
- Check warm-up and slow-start if present.

**Step 5 – Test traffic withdrawal**

- Deliberately fail readiness in staging.
- Record when Pod conditions and `EndpointSlice` change.
- Watch proxies/LBs stop selecting the target.
- Confirm zero new requests reach the Pod.
- Monitor active requests/connections until draining finishes.

**Step 6 – Test liveness and startup**

- Simulate a hung process in a test environment.
- Confirm liveness restarts at the expected time.
- Simulate prolonged startup.
- Confirm the startup probe protects the container from early liveness restarts.
- Verify restarts do not trigger synchronized load bursts.

**Step 7 – Evaluate rollout**

- Run a Rolling Update with chosen `maxSurge`/`maxUnavailable`.
- Verify Pod Ready and Available are interpreted properly.
- Ensure `minReadySeconds` is not misused as a traffic delay.
- Compare admission/withdrawal latency against SLOs.
- Save evidence and adjust policies.

## 18. Lab Exercise: Measuring Health Check Impact on Traffic

Run this in a lab or staging environment using a Deployment with at least three replicas, a Service, Ingress or load balancer, and separate health endpoints. Never intentionally make production unhealthy.

**Step 1 – Establish baseline**

- Create `/startup`, `/ready`, and `/live` with separate semantics.
- Configure probe periods, timeouts, and thresholds.
- Record Ready Pod counts, `EndpointSlice`, and target health.
- Send continuous synthetic traffic to observe distribution.

**Step 2 – Admit a new Pod**

- Spawn a new Pod with controlled warm-up.
- Keep readiness false during warm-up.
- Flip readiness true once initialization completes.
- Record timestamps for Pod Ready, `EndpointSlice` update, LB healthy, and first request.
- Compute admission latency.

**Step 3 – Withdraw a Pod**

- Intentionally flip readiness false.
- Track probe failure counts and Pod NotReady timestamp.
- Observe `EndpointSlice` and proxies/LBs.
- Record the last new request reaching the Pod.
- Compute withdrawal latency.

**Step 4 – Drain connections**

- Open long-lived requests or WebSocket/gRPC streams.
- Start draining the Pod.
- Confirm zero new requests arrive while existing connections finish/close per policy.
- Measure drain duration and SIGTERM-to-exit.

**Step 5 – Test probe failures**

- Inject a shared dependency outage while keeping the process alive.
- Confirm liveness does not restart all Pods just because the dependency failed.
- Observe readiness per degraded-mode policy.
- Recover the dependency and measure time until Pods return to Ready.

**Step 6 – Rolling Update**

- Deploy a new version using `maxSurge`/`maxUnavailable`.
- Observe whether readiness stalls the rollout.
- Confirm new Pods receive traffic only after clearing gates.
- Compare error rates and latency before/after admission.

### Record Sheet

| Item | Result to Record |
|---|---|
| Probe design | Startup/readiness/liveness endpoints and semantics |
| Probe settings | Period, timeout, failure/success thresholds |
| Startup | Initialization duration and restart count |
| Admission | Pod Ready, `EndpointSlice`, LB healthy, first request |
| Withdrawal | Probe failures, NotReady, endpoint update, last new request |
| Draining | Active connections, in-flight requests, drain duration |
| Dependency failure | Readiness behavior and liveness restart behavior |
| Rollout | `maxSurge`, `maxUnavailable`, `minReadySeconds`, and progress |
| Traffic | Request share, error rate, and latency by version |
| Conclusion | Pass / Fail / Inconclusive and required changes |

## 19. Completion Criteria

A system uses health checks to steer traffic safely when the operations team can prove:

- Startup, readiness, and liveness have distinct goals and are not used interchangeably.
- Readiness reflects ability to accept new traffic without cascading over shared dependencies.
- Liveness detects unrecoverable process states without restarting on routine dependency errors.
- Startup probes protect slow-starting apps.
- Probe intervals, timeouts, and thresholds fit real latency.
- `EndpointSlice`, proxies/service meshes, and external LBs are observed independently.
- Pods accept traffic only after required initialization and warm-up complete.
- Pods are pulled from new traffic when unready or draining.
- Existing connections follow drain policies; readiness is not mistaken for closing connections.
- Rolling Updates use readiness/availability properly; `minReadySeconds` is not mistaken for a traffic delay.
- Canary/Blue-Green combine health checks with business metrics and data compatibility.
- Admission latency, withdrawal latency, and drain duration are measured using timestamps.
- Runbooks exist to halt rollouts, restore endpoints, and roll back when guardrails fail.

Health checks are part of the traffic control plane. Startup confirms the application initialized, readiness decides whether an instance can accept new work, and liveness decides whether the process needs restarting. When coordinated with `EndpointSlice`, proxies, load balancers, warm-up, and connection draining, systems admit new versions on time and withdraw faulty versions without unexpected disruption.
