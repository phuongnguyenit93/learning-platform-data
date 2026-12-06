# Estimating Downtime from Shutdown, Startup, and Readiness Checks

## 1. The Downtime Problem When Using Recreate

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary across downtime requirements, resources, and risk levels. This lesson dives into Recreate: when all Pods of the old version are stopped before Pods of the new version are created, the operations team must estimate the duration during which the service has no ready endpoints.

Recreate fits certain applications that must avoid running two versions concurrently—such as a process allowing only one instance to hold an exclusive lock or an application with compatibility limits under parallel execution. In exchange, during version transition, the Deployment does not keep old Pods alive to serve requests. Therefore, downtime must be budgeted, measured in a test environment, and checked against SLOs or maintenance windows.

After this lesson, learners will be able to:

1. Describe the sequence from when a Deployment begins replacing the old version until the new version receives requests.
2. Distinguish shutdown time, wait time for new Pods to be scheduled, startup time, and readiness time.
3. Calculate an expected downtime duration from empirical measurements while recognizing overlapping intervals to avoid double-counting.
4. Configure appropriate health probes and graceful shutdown on Kubernetes.
5. Measure downtime using continuous requests, Pod states, EndpointSlices, and timestamped logs.
6. Estimate rollback duration and assess the impact of data changes.

## 2. What Sequence Does Recreate Follow?

With a Deployment using the Recreate strategy, Kubernetes stops the Deployment's current Pods before creating Pods for the new ReplicaSet. This strategy ensures Pods belonging to the old and new versions of that specific Deployment do not run concurrently during the update. It does not automatically control other workloads, such as CronJobs, workers from another Deployment, or processes outside the cluster.

For example, the `catalog` Deployment currently has three Pods of version 1.4.2. When updating to 1.5.0, all three old Pods are terminated; only after the old Pod group has stopped is the new ReplicaSet scaled up to create Pods for the new version. During the transition, the Service may have no Ready endpoints left to accept requests.

~~~mermaid
flowchart TD
    A["Begin Deployment update"] --> B["Stop old-version Pods"]
    B --> C["Stop accepting new requests and drain connections"]
    C --> D["Application completes shutdown"]
    D --> E["Old Pods terminated"]
    E --> F["Scheduler selects nodes for new Pods"]
    F --> G["Pull image, run init containers"]
    G --> H["Application starts up"]
    H --> I["Startup probe succeeds"]
    I --> J["Readiness probe succeeds"]
    J --> K["EndpointSlice and routing paths update"]
    K --> L["New version receives requests"]
~~~

Each phase has distinct operational significance:

| Phase | What Happens? | Signals to Observe |
|---|---|---|
| Begin update | Deployment receives new Pod template and orchestrates ReplicaSets | Revision, Deployment events |
| Stop serving old version | Pods marked terminating; readiness or endpoints change; app drains connections | Pod conditions, EndpointSlice, requests |
| Shutdown | Hooks and application process handle termination signal within grace period | Shutdown logs, time Pod disappears |
| Wait for old version to terminate | Recreate does not scale up the new ReplicaSet while old Pods remain during the update flow | Remaining old Pod count |
| Prepare new Pods | Scheduler, image pull, init containers, and runtime setup | Pod Pending, events, container state |
| Startup and checks | Application starts, startup probe then readiness probe | Application logs, probe conditions |
| Route restoration | Ready Pods added to EndpointSlice; proxy or load balancer updates backends | EndpointSlice, ingress/gateway, requests |
| Rollout completion | New replicas reach Available state per Deployment configuration | `kubectl rollout status` command, Available replicas |

**User-perceived downtime** is the duration during which requests cannot be served according to selected criteria. It does not necessarily equal the execution time of the update command or how long rollout status waits to complete. A service may resume accepting requests as soon as the first Pod becomes Ready, while remaining Pods are still starting. If the SLO requires at least two replicas before considering the service recovered, measure until reaching that two-replica threshold.

## 3. Estimating Old Pod Shutdown Time

### 3.1. Stopping New Requests and Endpoint Removal

When a Pod begins terminating, Kubernetes updates the Pod status and EndpointSlice. Readiness no longer passes or the endpoint is marked unready, causing routing components to stop sending new requests to the Pod once the change propagates.

Updating EndpointSlices and propagating to kube-proxy, ingress controllers, gateways, or load balancers incurs latency. Existing connections may also persist. Therefore, check both new and in-flight requests, especially for HTTP keep-alive, WebSocket, gRPC streaming, or long-running tasks.

Applications should implement a drain mechanism: stop accepting new work, reject or redirect new requests cleanly, and then finish in-flight requests. If the readiness endpoint proactively switches to unready upon receiving a shutdown signal, removing the Pod from routing can happen earlier.

### 3.2. preStop, SIGTERM, and terminationGracePeriodSeconds

When a Pod is deleted, kubelet starts the container termination sequence. If a `preStop` lifecycle hook exists, it executes before the runtime sends the normal termination signal to the process. The container then typically receives SIGTERM. The application must handle SIGTERM to stop accepting new work, drain connections, and exit cleanly.

`terminationGracePeriodSeconds` is the total grace period allotted for Pod termination. The timer starts before running `preStop`; time consumed by the hook comes out of this grace period. If the process has not terminated when the deadline expires, the runtime may send SIGKILL. The default value is typically 30 seconds if unspecified.

Do not add `preStop` duration and `terminationGracePeriodSeconds` as two independent budgets. The hook consumes a portion of the grace period. For example, if the grace period is 30 seconds and the hook takes 5 seconds, the process has the remaining time within that same window to handle SIGTERM and exit.

| Component | Question When Measuring | How to Reduce Time or Risk |
|---|---|---|
| Endpoint removal | How long before new requests stop reaching the Pod? | Readiness reflects true serving capability; measure route convergence time |
| Connection draining | How long do in-flight requests take to finish? | Set reasonable request timeouts; support graceful shutdown |
| preStop | What does the hook do and how long does it take? | Keep only truly necessary steps; avoid fixed sleeps without justification |
| SIGTERM handling | How long does the application take to stop cleanly? | Catch SIGTERM, stop accepting new work, close connections, flush essential data |
| Grace period | Is the deadline enough for the longest shutdown path? | Measure p95/p99 shutdown and set a deadline with safety margin |
| Pod termination | When do old Pods disappear? | Track Pod conditions, deletion timestamps, and kubelet events |

An old Pod may take longer than expected if processing a long request, waiting on workers, flushing buffers, closing database connections, or hitting shutdown errors. With multiple replicas, the time Recreate waits for the old group to terminate is usually governed by the slowest-terminating Pod, not the sum of individual Pods if they stop concurrently.

### 3.3. Do Not Use Liveness in Place of Readiness

The three probe types have distinct responsibilities:

- **Startup probe** determines whether the application has started enough to begin other probes. While the startup probe has not succeeded, liveness and readiness probes do not run.
- **Readiness probe** determines whether the container can receive requests. When readiness fails, the Pod is not considered a ready serving endpoint.
- **Liveness probe** detects a hung or unrecoverable process; consecutive failures can trigger container restarts.

Readiness failure does not restart the container. Liveness failure can increase recovery time because the container must restart. Do not make liveness depend on an external service like a database in a way that turns a database outage into continuous restarts of all Pods. The readiness endpoint may check essential dependencies required to serve requests, but should be designed to avoid generating excessive check load.

## 4. Estimating New Version Startup Time

Once old Pods terminate, the new ReplicaSet scales up. Total time until new Pods can serve requests depends on several components.

### 4.1. Scheduling and Image Pull

The scheduler must find nodes satisfying CPU/RAM requests, affinity, taints/tolerations, topology, and other constraints. If no suitable node exists, Pods stay in Pending state. If the cluster autoscaler must add nodes, node provisioning time can become a major portion of downtime.

After scheduling, the node may need to pull the image. Image size, registry speed, network, image cache, and concurrent pull limits all affect timing. Images already present on the node typically start faster than newly pulled images, but warm-cache cases should not be the sole assumption for production.

Factors to measure:

- Time from Pod creation until a node is assigned.
- Time to pull the image or use cached layers.
- Init container execution time.
- Volume mount, configuration retrieval, and initial connection setup time.
- CPU/RAM shortages, quotas, or per-node Pod limits.

### 4.2. Application Startup and Warm-Up

A container in the Running state does not guarantee the application is ready. The application may need to load configuration, initialize caches, open connection pools, load models, read local data, or perform warm-up.

Distinguish between:

- **Process started:** the process is running.
- **Application initialized:** the application has completed essential initialization.
- **Ready to serve:** the application can accept requests as required.

The startup probe should give the application sufficient time to boot before liveness begins evaluating. If probes are configured too aggressively, a slow-starting application may be restarted repeatedly and never achieve readiness.

### 4.3. Readiness and Routing Path Updates

Once the startup probe succeeds, the readiness probe begins checking per configuration. When readiness passes, Kubernetes updates the appropriate endpoints. Proxies, ingress controllers, gateways, or load balancers may take additional time to pick up the new backends.

Do not conclude the service has recovered solely because Pods are Running or Ready. Send requests through the exact user access path to confirm the Service/Gateway has routed traffic and the application returns valid responses.

### 4.4. minReadySeconds and Rollout Completion

A Deployment's `minReadySeconds` is the duration a new Pod must remain continuously Ready before being counted as Available. This parameter affects the Available state and when the rollout is reported complete; it is not a delay timer before adding the Pod to Service endpoints after readiness passes.

`progressDeadlineSeconds` sets how long a Deployment is allowed to make no progress before reporting `ProgressDeadlineExceeded`. It does not trigger automatic rollback and is not a maximum downtime limit.

## 5. Downtime Estimation Formula

First, agree on the start and end points of the measurement.

- **T_old_last_routeable:** the timestamp when the last old endpoint stops receiving new requests along the measured access path.
- **T_new_first_routeable:** the timestamp when the first new endpoint receives a successful request via that access path.
- **Measured downtime:** the difference between these two timestamps if positive.

~~~text
Downtime = max(0, T_new_first_routeable - T_old_last_routeable)
~~~

With Recreate, after the last old endpoint stops serving, the Deployment must still wait for old Pods to terminate, then create new Pods, start up, and wait for readiness and route convergence. A practical estimate can be written as:

~~~text
D_estimate ≈ T_old_termination_remaining
           + T_new_scheduling_and_image_pull
           + T_init_and_application_startup
           + T_readiness_detection
           + T_new_route_convergence
           + Safety_margin
~~~

This is an estimation model, not a fixed Kubernetes formula. Components may overlap depending on the system and measurement method. For example, EndpointSlice may update while the application is draining; if the shutdown measurement already includes drain time, do not add that interval again. With multiple old Pods stopping in parallel, use the termination time of the last Pod to finish. With multiple new Pods starting in parallel, full-capacity recovery usually depends on the slowest Pod or the number of scheduling waves caused by capacity constraints.

Record three separate metrics:

| Metric | Definition | Answers |
|---|---|---|
| Time to first endpoint | From when the last old endpoint stops serving until the first new endpoint receives requests | When can requests start succeeding again? |
| Time to required capacity | Timestamp when Ready endpoints reach the defined serving threshold, e.g., 2/3 replicas | When does the system meet minimum SLO capacity? |
| Rollout completion time | From update start until the Deployment reports rollout complete | When is the release finished according to Kubernetes state? |

### 5.1. Downtime Calculation Example

Suppose measurements in staging show:

| Component | Measured Time |
|---|---:|
| Old Pods terminate after the last endpoint stops receiving requests | 12 seconds |
| Scheduler and image pull for new Pod group | 18 seconds |
| Init container and application startup | 22 seconds |
| Waiting for readiness probe to pass | 6 seconds |
| Endpoints and gateway update to new routes | 4 seconds |
| Safety margin | 15 seconds |

Estimate:

~~~text
D_estimate = 12 + 18 + 22 + 6 + 4 + 15
           = 77 seconds
~~~

In this example, the team should budget roughly 77 seconds for the outage assuming the stages after old endpoints stop serving occur sequentially. If measurements reveal overlapping intervals, calibrate the model using actual timestamps. Do not commit to the single fastest deployment run; use multiple runs, inspect p50/p95/p99, and select a buffer based on service criticality.

### 5.2. Measuring Sufficient Replicas and Serving Capacity

If the application has three replicas and the SLO requires at least two Ready endpoints, recovery time is not when the first Pod becomes Ready. Measure when the second Ready endpoint can successfully handle requests. If Pods start in parallel, time to threshold is usually close to when the second Pod is ready; if resources are constrained and Pods are scheduled in waves, the duration can be longer.

When calculating full capacity, record when all new replicas are Ready and Available. Do not add `minReadySeconds` to the downtime for the first request; include it only in the rollout completion metric if it affects when the Deployment is reported Available.

## 6. Recreate Deployment Configuration Example

The following manifest illustrates a `catalog` application with three replicas, an image referenced by digest, and all three probes. Replace the placeholder digest with the real artifact digest before applying.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  labels:
    app: catalog
spec:
  replicas: 3
  strategy:
    type: Recreate
  minReadySeconds: 10
  progressDeadlineSeconds: 300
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
        - name: app
          image: registry.example.com/catalog@sha256:REPLACE_WITH_FULL_DIGEST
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
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

In this example:

- `strategy.type: Recreate` selects the behavior of stopping the old Pod group before creating the new group.
- `terminationGracePeriodSeconds: 30` allocates up to 30 seconds for Pod termination; the application must handle SIGTERM within this limit.
- `startupProbe` gives the application time to boot. With a 5-second period and failure threshold of 24, the check window is approximately up to 120 seconds, depending on response times and kubelet probe scheduling.
- `readinessProbe` confirms the application can accept requests. This endpoint should reflect real serving state.
- `livenessProbe` detects a stuck process; do not turn transient dependency errors into restart loops.
- `minReadySeconds: 10` requires Pods to remain continuously Ready for 10 seconds before being counted as Available in the Deployment.
- `progressDeadlineSeconds: 300` causes the Deployment to report stalled progress if the deadline is exceeded; it does not auto-rollback.

If the application needs to drain before exiting, a `preStop` hook or in-app shutdown mechanism can be added. Measure total hook and SIGTERM handling time within the same grace period. Do not put a long sleep command just to wait for endpoint updates without proving the routing infrastructure requires it.

## 7. Measuring Downtime in Kubernetes

### 7.1. Preparation Before Updating

Use a test namespace, a Service pointing to the `catalog` Deployment, and a client sending continuous requests. Ensure responses include version information to distinguish whether requests were served by the old or new version.

Record the baseline before deploying:

~~~bash
kubectl get deployment catalog
kubectl get pods -l app=catalog -o wide
kubectl get endpointslices -l kubernetes.io/service-name=catalog
kubectl rollout history deployment/catalog
~~~

Verify that readiness probes work properly and old endpoints are receiving requests. Record the old digest/image, Ready replica count, available resources, and database state.

### 7.2. Sending Continuous Requests

From a machine that can reach the Service or ingress, run a request loop and save timestamps, HTTP status codes, and response times:

~~~bash
SERVICE_URL="http://catalog.example.test/"
OUT="recreate-requests.log"

while true; do
  printf '%s ' "$(date -Is)" >> "$OUT"
  curl -sS -o /dev/null \
    -w 'status=%{http_code} total=%{time_total}\n' \
    --max-time 3 "$SERVICE_URL" >> "$OUT" 2>&1 \
    || printf 'request_failed\n' >> "$OUT"
  sleep 0.2
done
~~~

The URL path must go through the exact Service, ingress, or gateway that users hit. Calling Pod IPs directly may skip real route convergence time. Sleep intervals and timeouts must match the lab's request rate and SLO.

### 7.3. Observing Pods and EndpointSlices

Open separate terminals to watch Pod and endpoint states:

~~~bash
kubectl get pods -l app=catalog -w
~~~

~~~bash
kubectl get endpointslices \
  -l kubernetes.io/service-name=catalog -w
~~~

Start updating to the prepared image:

~~~bash
kubectl set image deployment/catalog \
  app=registry.example.com/catalog@sha256:REPLACE_WITH_NEW_FULL_DIGEST
~~~

Monitor rollout status:

~~~bash
kubectl rollout status deployment/catalog --timeout=5m
kubectl get deployment catalog
kubectl get pods -l app=catalog -o wide
~~~

Stop the request loop after measurement completes. Correlate request logs with Pod events, EndpointSlices, and application logs. Record the milestones:

1. Update command starts.
2. Last old endpoint stops receiving requests.
3. Last old Pod terminates.
4. First new Pod is created and assigned a node.
5. New container starts running.
6. Startup probe succeeds.
7. Readiness probe succeeds.
8. New endpoint appears and first request succeeds.
9. All new replicas are Ready/Available and rollout completes.

Not every milestone appears in the same log. You may need to combine client timestamps, Kubernetes events, application logs, and gateway metrics. Synchronize clocks across machines and observability systems so calculations are not skewed.

## 8. Factors That Make Downtime Longer Than Expected

| Factor | Symptom | How to Check or Handle |
|---|---|---|
| Slow shutdown | Old Pods stay in Terminating for long | Check preStop, SIGTERM handler, long requests, and grace period |
| Large image or slow registry | New Pods stay in ContainerCreating for long | Measure image pulls, shrink unnecessary layers, check cache and registry network |
| Insufficient resources | New Pods Pending | Check requests, quotas, node capacity, and autoscaler |
| Slow init container | Main container hasn't started yet | Time each init container, optimize migrations or prep tasks |
| Overly strict startup probe | Container restarts before finishing startup | Adjust period, timeout, and failure threshold based on measurements |
| Misconfigured readiness probe | App is running but excluded from endpoints | Check endpoint, dependencies, and return conditions |
| Long warm-up | Probe passes but real requests are slow or fail | Add appropriate warm-up before marking Ready |
| Slow endpoint/gateway convergence | Pod is Ready but clients still fail | Observe EndpointSlice, controllers, and load balancers |
| Long-lived connections | Old requests persist or drop abruptly | Design draining, timeouts, and graceful shutdown |
| Synchronous migration at startup | New Pods wait or contend for data locks | Separate migrations from startup if suitable; design migrations with predictable duration and compatibility |

A deployment on a node with a warm image cache can be much faster than pulling an image for the first time. When budgeting downtime, measure cold-cache or new-node scenarios, high load, and constrained resources as well. If production relies on an autoscaler, include new-node readiness time in reasonable worst-case scenarios.

## 9. Rollback Also Causes Downtime with Recreate

With Recreate, rolling back to the old image is still a version replacement. The Deployment must stop the current Pod group before recreating Pods of the previous revision; thus the service can remain interrupted. Estimate rollback using the same shutdown, scheduling, startup, and readiness model.

Inspect history and trigger undo:

~~~bash
kubectl rollout history deployment/catalog
kubectl rollout undo deployment/catalog
kubectl rollout status deployment/catalog --timeout=5m
~~~

If specific image digests are used, the Deployment can be updated back to the old digest saved in the release record. After rollback, verify the image reference, Ready Pod count, endpoints, and real requests. Do not rely on an overwritable tag to identify the previous version.

Application rollback does not automatically undo written data or database migrations. If the new version altered schemas, APIs, events, or data, verify whether the old version can still operate. For schema changes, prefer the expand–migrate–contract workflow: expand compatible schema first, transition data and code in a controlled manner, and delete old structures only after the rollback window ends.

Before releasing, record:

- Digest and configuration of the current version.
- Expected rollback duration and rehearsed rollback duration.
- Rollback trigger conditions, decision-maker, and recovery verification method.
- Migrations run, potentially affected data, and separate recovery plan.

## 10. When Is Recreate Downtime Acceptable?

Recreate can be a suitable choice when:

- The application or operational workflow does not allow two versions to run concurrently.
- An approved maintenance window exists and users accept the interruption.
- The service can stop safely without losing in-flight work or has mechanisms to save/resume work.
- Shutdown, startup, and readiness times have been measured; total downtime fits within the allowed budget.
- A rehearsed rollback plan exists and data is compatible with the old version.

Do not choose Recreate for an API requiring continuous availability just because the manifest is simple. If the SLO does not permit an endpoint gap, evaluate Rolling Update, Blue-Green, or Canary depending on parallel-execution capability, resources, and traffic orchestration. Recreate also does not resolve external resource exclusivity on its own; locks, database migrations, and other workloads must be designed separately.

## 11. Practice Lab: Estimating and Verifying Downtime

### Objective

Use a three-replica demo application to measure downtime when updating from v1 to v2 via Recreate, then rehearse a rollback. Execute in a test namespace with a continuous request generator and permissions to inspect Pods/EndpointSlices.

### Tasks

1. Record baseline: Ready replica count, image digest, resources, response times, and endpoint state.
2. Confirm startup, readiness, and liveness probes accurately reflect three distinct states.
3. Log continuous requests through a user-like access path.
4. Update to v2 using the Recreate strategy.
5. Record timestamps for shutdown, old Pods terminating, new Pods starting, readiness, and first successful request.
6. Calculate actual downtime and compare against the estimate.
7. Repeat under cold image cache or slower startup conditions to observe variance.
8. Roll back to the v1 digest, re-measure downtime, and confirm data remains compatible.
9. Write observations on maximum plausible downtime and required safety margin.

### Measurement Table

| Milestone | Timestamp | Elapsed Since Previous Milestone |
|---|---|---:|
| Update starts |  |  |
| Last old endpoint stops serving |  |  |
| Last old Pod terminates |  |  |
| New Pod scheduled |  |  |
| Image pull and init complete |  |  |
| Application startup complete |  |  |
| Readiness succeeds |  |  |
| First new request succeeds |  |  |
| Required Ready replicas reached |  |  |
| Rollout complete |  |  |

### Analysis Questions

- Which segment consumed the most time: shutdown, scheduling/pull, startup, readiness, or routing?
- Are any intervals being double-counted in the estimate?
- Did requests start succeeding when the first Pod became Ready or when minimum replicas were ready? Does that satisfy the SLO?
- If the image is uncached or nodes must autoscale, how does downtime change?
- If in-flight requests exceed the grace period, what do users experience?
- Does rollback take the same time as release? What factors make the two measurements differ?
- Do database migrations or data written by v2 allow reverting to v1?

### Completion Criteria

- A timeline exists with timestamps from both the client and Kubernetes.
- Time to first endpoint and time to required capacity are calculated.
- Roles of startup, readiness, liveness, and minReadySeconds are explained.
- Estimates include a safety margin based on multiple measurements, not a single favorable run.
- Rollback is rehearsed and endpoints, requests, artifacts, and data compatibility are verified.

## 12. Pre-Recreate Checklist

- [ ] Downtime budget defined per SLO or maintenance window.
- [ ] Old Pod drain and shutdown times measured.
- [ ] `terminationGracePeriodSeconds` suffices for the actual shutdown path.
- [ ] `preStop` does not consume too much of the grace period.
- [ ] Application handles SIGTERM and completes in-flight requests.
- [ ] Sufficient CPU/RAM, quotas, and node capacity exist to create the new Pod group.
- [ ] Image is pullable; cold-cache scenarios have been considered.
- [ ] Startup probe allows appropriate boot time.
- [ ] Readiness probe reflects real request-serving capability.
- [ ] EndpointSlice and actual access paths have been tested.
- [ ] Logs/metrics exist to distinguish old and new versions.
- [ ] Previous digest, config, and release history have been saved.
- [ ] Migrations and rollback data compatibility have been checked.
- [ ] Release and rollback have been rehearsed with downtime measurements.

## 13. Self-Assessment

Learners complete the lesson when they can clearly explain why Recreate produces an outage gap, identify the stages contributing to downtime, and use data to estimate recovery time. It is necessary to distinguish when the first request succeeds from when all replicas are ready, understand probe limitations, and know how to verify the actual routing path.

**Mistakes to avoid:** double-counting `preStop` with termination grace period; assuming a Running container is ready; using liveness instead of readiness; treating `minReadySeconds` as a wait time before receiving traffic; equating rollout completion with downtime without defining serving criteria; or assuming an image rollback undoes migrations and data changes.

The final deliverable is a downtime estimation table containing measurements for shutdown, scheduling/image pull, startup, readiness, and routing, plus a safety margin and rollback rehearsal evidence. From there, the team can decide whether Recreate meets service requirements or another deployment strategy is needed.
