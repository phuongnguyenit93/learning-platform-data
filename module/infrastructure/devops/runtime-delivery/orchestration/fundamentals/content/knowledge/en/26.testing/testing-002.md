# Testing Startup, Readiness, Graceful Shutdown, and Replacement Behavior

A Kubernetes workload does not just need to run after a Pod is created. It must also start within an acceptable window, receive traffic only when genuinely ready, stop without dropping in-flight requests or work, and recover properly when a Pod is replaced. These behaviors must be tested as part of workload quality because they govern reliability during rollouts, scaling, node drains, and incidents.

Lifecycle testing requires inspecting both the application and the control plane. The application must respond properly to startup, readiness, and liveness probes, handle `SIGTERM`, and drain work; Kubernetes must update Pod conditions, EndpointSlices, and controller state as expected. Merely checking that a Pod transitions to `Running` is insufficient to confirm the service can safely accept traffic.

## 1. Scope of Lifecycle Testing

A complete test suite should answer four questions:

1. **Startup:** Do the container and application finish startup within the allowed budget? When startup is slow or fails, do probes handle it properly?
2. **Readiness:** Does the Pod receive traffic only when the application meets serving conditions? When a dependency or essential capability fails, does the Pod leave the Ready endpoint set appropriately?
3. **Graceful shutdown:** When a Pod is deleted, rolled out, or drained from a node, does the application stop accepting new work, finish in-flight requests, and exit within the grace period?
4. **Replacement:** When a container restarts or a Pod is replaced, does the controller maintain replica count, identity, and data according to the workload type?

These scenarios arise across many operations:

| Operation | Behavior to Verify |
| --- | --- |
| New Deployment creation | Startup probe gives the app time to initialize; Pod becomes Ready only after conditions are met |
| Rolling update | New Pods become Ready before old Pods are reduced according to rollout strategy |
| Scale up/down | New Pods receive traffic after becoming ready; scaled-down Pods shut down cleanly |
| Node drain | Pods are evicted according to disruption policies and complete shutdown |
| Container crash | Kubelet restarts the container per restart policy; application recovers |
| Pod deletion/eviction | Controller creates a replacement Pod; new Pod gets a new UID and becomes Ready |
| StatefulSet replacement | Ordinal and volume identity are preserved per StatefulSet semantics |
| Job retry | New attempt does not create duplicate side effects and can resume from checkpoint |

## 2. Distinguishing Startup, Readiness, and Liveness

The three probes serve different purposes. Misusing a probe can cause restart storms or send traffic to an unready application.

| Probe | Question | On Failure |
| --- | --- | --- |
| `startupProbe` | Has the application finished its startup phase? | Kubelet keeps retrying within budget; if exceeded, the container is restarted |
| `readinessProbe` | Can the container accept new requests/work? | The Pod is not considered Ready for Services to send normal traffic |
| `livenessProbe` | Is the process still functioning in a way that a restart can fix? | Kubelet restarts the container |

When `startupProbe` is configured, kubelet holds off running readiness and liveness probes for that container until the startup probe succeeds. This allows slow-starting applications time to initialize without being prematurely killed by liveness probes.

Readiness failure does not directly restart the container. It changes the Pod's ready status and affects inclusion in traffic-serving endpoints. Liveness failure is what triggers container restarts. Consecutive startup probe failures exceeding the threshold also lead to a restart.

### 2.1. Probe Parameters

| Field | Meaning | How to Test |
| --- | --- | --- |
| `initialDelaySeconds` | Wait time before the first probe | Confirm probes do not start too early before the app can respond |
| `periodSeconds` | Interval between probes | Measure how quickly state changes are detected |
| `timeoutSeconds` | Maximum duration for one probe | Test a slow-responding endpoint |
| `failureThreshold` | Consecutive failures before marking the probe failed | Test transient vs. prolonged failures |
| `successThreshold` | Consecutive successes to recover; readiness may use values > 1 | Confirm a Pod does not flap back to Ready on a single transient success |

For startup and liveness probes, `successThreshold` must be `1`. Choose parameters based on actual startup duration and jitter; never set probes so sensitive that a brief CPU spike restarts the container.

### 2.2. Designing Probe Endpoints

A web application often exposes dedicated endpoints:

- `/startupz`: the process has completed initialization required to begin serving.
- `/readyz`: the application can handle primary operations right now.
- `/livez`: the process is making progress and is not deadlocked or in an unrecoverable state.
- `/drain`: an internal endpoint to request stopping new requests before termination.

Endpoint names are conventions. What matters is that each endpoint has a clear contract and is tested independently.

Avoid making liveness depend on a database, identity provider, or external shared service if restarting the Pod cannot fix that outage. If the database loses connectivity, all Pods failing liveness could restart simultaneously, wiping caches and adding load when the dependency recovers.

Readiness can factor in critical dependencies, but consider functionality carefully. If recommendations fail while the API can still create orders, marking the whole Pod `NotReady` may be unnecessary. You can disable the secondary feature or return a controlled degraded response.

### 2.3. Readiness and EndpointSlice

Services route traffic to matching endpoints. `EndpointSlice` reflects backends and conditions such as `ready`, `serving`, and `terminating`.

When a Pod is no longer Ready, normal endpoints are excluded from receiving new traffic. When a Pod is terminating, EndpointSlice may retain the endpoint entry with `terminating=true`; `ready` is treated as false for compatibility, while `serving` can indicate the endpoint is still serving during drain. Actual behavior also depends on proxies, ingress, service mesh, and how consumers interpret these conditions.

Therefore, readiness testing should not just curl `/readyz`. Inspect EndpointSlices and send requests through the Service/gateway to verify traffic actually stops reaching unready Pods.

If `readinessGates` are used, the Pod must also satisfy extra conditions updated by the corresponding controller. A container can be Ready while the Pod remains unready if a readiness gate is not satisfied.

## 3. Testing Slow Startup and Failed Startup

### 3.1. Slow but Valid Startup

Goal: confirm the application can take longer than typical liveness thresholds to initialize without being prematurely restarted.

Scenario:

1. Configure a lab app to wait for data loading or initialization for a known duration.
2. Declare a `startupProbe` with a sufficient budget.
3. Declare readiness and liveness probes per their own contracts.
4. Create the Pod and record creation time, container start time, startup probe success, and Ready time.
5. Verify the container does not restart while startup stays within budget.
6. Verify the Pod becomes Ready only after both startup and readiness succeed.

Expected results:

- The Pod can be in `Running` phase while not yet Ready during initialization.
- Startup probe continues checking without liveness interfering before startup succeeds.
- Container does not restart when startup finishes within budget.
- Pod appears as a Ready backend only after readiness succeeds.

### 3.2. Startup Exceeding Budget

Scenario:

1. Configure the lab app to never return success on `/startupz`, or intentionally delay startup beyond the budget.
2. Set `failureThreshold` and `periodSeconds` small enough to observe in the lab.
3. Watch `Unhealthy` events, container termination, and restart count.

Expected results:

- Container is restarted after consecutive startup probe failures reach the threshold.
- Pod is not added to Ready endpoints.
- `restartCount` increments within the same Pod object if kubelet restarts that container.
- Logs and termination reasons distinguish startup timeout from the app exiting on its own.

Do not test by generating load or killing processes in production. Use a lab namespace and limit Pod counts.

## 4. Testing Readiness When Dependencies Change

Readiness must reflect serving capability, not merely whether the process is alive.

Scenario:

1. Deploy two or more replicas of the API.
2. Verify all Pods are Ready and the Service has endpoints.
3. Cause one replica to fail readiness while keeping its process running.
4. Check the Pod `Ready=False` condition and verify EndpointSlice does not select that Pod as a normal Ready endpoint.
5. Send requests through the Service and verify new requests reach the remaining Ready replicas.
6. Restore the readiness endpoint and confirm the Pod returns to Ready only after configured consecutive probe successes.

Expected results:

- Readiness failure does not restart the container.
- Ready endpoint count decreases accordingly.
- Healthy replicas continue serving traffic.
- Upon recovery, the Pod returns to endpoints once readiness succeeds.

### 4.1. Testing a Secondary Dependency Failure

If the API serves multiple features, simulate failure of a secondary dependency such as recommendations or analytics. Verify:

- Core functionality keeps working if business rules permit.
- The secondary feature falls back or is disabled independently.
- Readiness does not take down the entire Pod if core capabilities remain safe to serve.
- Metrics and logs reflect the degraded dependency.

### 4.2. Testing a Critical Dependency Failure

Simulate primary write database failure in the lab environment. Verify the API refuses write operations when correctness cannot be guaranteed. Readiness may transition to false if no core operations can be served. Liveness must still reflect internal process health and must not restart continuously simply because the database is down.

## 5. Testing Liveness and Self-Recovery

Liveness should detect unrecoverable process states, such as a wedged event loop or internal worker stalling. A single failed request or dependency timeout should not automatically be treated as a dead process.

Lab scenario:

1. Start the app with the liveness endpoint returning success.
2. Trigger a simulated deadlock state causing the liveness endpoint to fail.
3. Observe `Unhealthy` events, container termination, and restart.
4. Verify the restarted run restores the endpoint and the Pod becomes Ready again.
5. Induce an external dependency failure while keeping the process responsive; confirm liveness does not trigger useless restarts.

Evaluate:

- Time from fault onset to restart.
- Number of restarts within a window.
- Time from restart to Ready.
- Whether a restart storm occurs across replicas.
- Whether in-flight requests or work are lost.

If liveness fails too early or too often, increase `timeoutSeconds`/`failureThreshold` after identifying the root cause. Do not loosen thresholds just to mask a persistently hanging application.

## 6. Pod Deletion Lifecycle: `preStop`, `SIGTERM`, and Grace Period

When a Pod is deleted, Kubernetes begins termination. The API object receives a `deletionTimestamp` and grace period deadline. The EndpointSlice controller updates endpoint state; kubelet on the node executes lifecycle hooks and stops containers.

For containers with a `preStop` hook, kubelet runs the hook before sending the stop signal to the main process. By default, the process receives `SIGTERM`; if the grace period expires, a still-running process may receive `SIGKILL`. `preStop` consumes time inside `terminationGracePeriodSeconds`, not in addition to it.

EndpointSlice updates and node-level termination happen asynchronously. Never assume all proxies stop sending traffic the instant the hook begins. Applications must coordinate readiness/drain and tolerate a brief window of arriving traffic.

### 6.1. What Should the Application Do on `SIGTERM`?

An HTTP or gRPC server typically needs to:

1. Mark draining state so readiness returns false.
2. Stop accepting new requests/connections.
3. Stop pulling messages or claiming new work from queues.
4. Finish in-flight requests within a bounded timeout.
5. Commit or checkpoint completed work; never mark work done before side effects are confirmed.
6. Close connection pools, consumers, and listeners.
7. Flush necessary logs, traces, and metrics.
8. Exit the process before the grace period expires.

For workers, ensure in-flight messages are acknowledged only after commit, or returned to the queue for retry. Never ack before work is durable if message loss must be avoided.

### 6.2. `preStop` and `terminationGracePeriodSeconds`

Example Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lifecycle-api
  namespace: lifecycle-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lifecycle-api
  template:
    metadata:
      labels:
        app: lifecycle-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/labs/lifecycle-api:v1
          ports:
            - name: http
              containerPort: 8080
          lifecycle:
            preStop:
              httpGet:
                path: /drain
                port: http
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 3
            failureThreshold: 20
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
~~~

The `/drain` endpoint in the example represents logic implemented by the application: switching readiness to false, stopping new work, and initiating controlled shutdown. Do not configure this hypothetical endpoint if the application has not implemented that contract.

The default Pod `terminationGracePeriodSeconds` is typically 30 seconds if unspecified. Choose a duration based on the longest request/job that must finish, drain time, flush, and connection closure. If the grace period is too short, processes may be hit with `SIGKILL` before finishing; if too long, rollouts or node drains stretch out.

### 6.3. Ordering and Propagation Delays to Test

When a Pod is deleted, several actions happen nearly concurrently:

- API server marks the Pod terminating.
- EndpointSlice updates endpoint conditions.
- Kubelet starts `preStop` if configured.
- The application transitions readiness/draining via hook or signal.
- After the hook, kubelet sends the stop signal.
- The container runtime terminates the container; if timed out, the process is killed.

Because controllers and proxies update asynchronously, tests must observe both endpoints and actual requests. Do not measure only `preStop` duration; measure the timestamp of the last request arriving at the Pod and when the last request completes.

## 7. Testing Graceful Shutdown with In-Flight Requests

Scenario:

1. Create a lab API with an endpoint taking a long request duration, e.g., 10 seconds.
2. Send a request and keep it in flight.
3. While the request is still running, delete the Pod or start a rollout.
4. Watch `deletionTimestamp`, EndpointSlice conditions, `/drain` logs, `SIGTERM`, and process exit time.
5. Verify the client receives a complete response or an explicitly retryable error; never a false success response when the transaction did not commit.
6. Verify the container exits before the grace period expires.

Expected results:

- The Pod stops accepting new requests during drain.
- In-flight requests complete within the allocated budget.
- New requests are not continuously routed to a stopped process.
- The process exits cleanly before the deadline.
- Replacement Pod becomes Ready and continues serving.

Also test a request lasting longer than the grace period. Verify behavior when the process is forcibly killed: data must not be falsely recorded as complete, and clients must have a safe retry mechanism.

## 8. Testing Deployment Rollout and Pod Replacement

A Deployment manages ReplicaSets; a ReplicaSet maintains the desired Pod count. During a rolling update, the Deployment creates Pods from the new template and scales down old Pods according to `maxSurge` and `maxUnavailable`.

### 8.1. Conditions to Verify

- New Pods use the exact expected image/config revision.
- New Pods are not considered Ready before the readiness probe passes.
- With `maxUnavailable: 0`, the rollout maintains available Pods per Deployment semantics and has sufficient capacity for surge.
- Old Pods begin shutting down gracefully.
- EndpointSlice shifts traffic away from terminating/unready endpoints.
- Old ReplicaSet scales down according to the rollout strategy.
- Rollout is considered complete only when the Deployment reaches desired available conditions.

Example configuration:

~~~yaml
spec:
  replicas: 3
  minReadySeconds: 5
  progressDeadlineSeconds: 180
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

`minReadySeconds` requires a Pod to remain Ready long enough before being counted as Available. `progressDeadlineSeconds` detects stalled rollouts; it does not automatically roll back a Deployment.

### 8.2. Distinguishing Restart from Replacement

| Scenario | Pod UID | `restartCount` | Who Creates the Next Run? |
| --- | --- | --- | --- |
| Container in Pod restarts | Preserved | Increments on that Pod | Kubelet per `restartPolicy` |
| Pod is deleted and Deployment creates a new Pod | New UID | New Pod starts at 0 | ReplicaSet/Deployment controller |
| Job creates a retry Pod | New UID when Job creates another Pod | New Pod starts at 0 | Job controller |
| StatefulSet recreates Pod with same ordinal | New UID | New Pod starts at 0 | StatefulSet controller |

Tests must record Pod UID, owner reference, container restart count, and ReplicaSet revision. Looking only at restart count can miss cases where a workload is continuously having its Pods replaced.

## 9. Testing StatefulSet Replacement

A StatefulSet provides stable ordinal identities and per-ordinal volume claims. When a Pod is replaced, the new Pod has a new UID but typically keeps the ordinal name and can re-mount the corresponding PVC per configuration.

Tests must verify:

- Ordinal Pods are recreated in the order specified by the update strategy.
- The new Pod attaches/mounts the exact PVC for that ordinal.
- Data persists after Pod deletion and recreation.
- The application restores membership/replication before reporting Ready.
- Two processes never write to the same volume or assume leader role simultaneously if unsupported by the app.
- Shutdown and startup respect quorum/replication protocols.

StatefulSet defaults to `OrderedReady` pod management and `RollingUpdate` update strategy, though configuration can vary. Do not infer update order solely from a workload being a StatefulSet; read `podManagementPolicy`, `updateStrategy`, and `partition` if present.

PVC retention policies and PV reclaim policies affect data lifecycle. Do not delete PVCs during tests whose sole goal is Pod replacement. Use synthetic data and appropriate snapshots/backups in the lab.

## 10. Testing Disruptions and Node Drain

Node drain simulates maintenance or moving workloads off a node. `kubectl drain` typically cordons the node and requests Pod eviction via the Eviction API. A PodDisruptionBudget (PDB) can block voluntary evictions if available Pods would fall below the allowed budget.

PDB protects certain voluntary disruptions via the Eviction API. It does not govern Deployment rolling updates and does not prevent all disruptions such as node crashes or direct Pod deletion via normal API calls.

### 10.1. PDB Example

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: lifecycle-api
  namespace: lifecycle-lab
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: lifecycle-api
~~~

With two healthy replicas, the PDB allows one voluntary disruption under current conditions. If only one Pod is Ready, subsequent evictions may be blocked until the workload recovers.

### 10.2. Node Drain Scenario

1. Deploy multiple replicas and confirm the PDB selector matches the right Pods.
2. Check the Ready Pod count and `disruptionsAllowed`.
3. Select a lab node hosting a workload Pod.
4. Perform the drain following the test cluster runbook.
5. Watch eviction, `preStop`, `SIGTERM`, Pod replacement, and readiness.
6. Confirm the PDB allows or blocks eviction according to remaining replicas.
7. Uncordon the node after testing if it is needed again.

Never drain production nodes without a change window and recovery plan. Check DaemonSets, local storage, static Pods, and unmanaged Pods before draining.

## 11. Testing Jobs and Workers During Replacement

For Jobs, a Pod may restart in-place or the Job controller may create a retry Pod depending on `restartPolicy` and failure state. Applications must tolerate the same unit of work being executed again.

Worker tests:

- Submit a message/job with an idempotency key.
- Start processing and stop the Pod before commit.
- Confirm the message is retried or returned to the queue.
- Stop the Pod after commit but before ack.
- Confirm the retry execution does not produce duplicate side effects.
- Check checkpoints, lease expiry, and fencing if multiple workers can claim the same partition.

Upon receiving `SIGTERM`, workers should stop claiming new jobs, finish current work within allowed time or save a checkpoint, and exit. If work cannot finish, let the queue/job system retry per designed semantics.

## 12. Lifecycle Test Matrix

The matrix below standardizes inputs, actions, and expected outcomes:

| Group | Test Condition | Expected Result |
| --- | --- | --- |
| Normal startup | App initializes within budget | Startup passes, then readiness passes; no restarts |
| Slow startup | App needs longer than liveness delay | Startup probe protects initialization |
| Startup failure | Startup endpoint fails past threshold | Container restarts; Pod not Ready |
| Readiness failure | Process alive but core function not ready | Pod NotReady, container does not restart |
| Secondary dependency failure | A secondary feature is unavailable | Core features keep serving if policy allows |
| Liveness failure | Simulated process deadlock | Container restarts and recovers |
| `SIGTERM` | Pod deleted while idle | Drains, closes listeners, exits cleanly |
| In-flight request | Pod deleted while request is running | Request completes within grace period or fails retryably |
| Grace period expired | Process fails to exit before deadline | Forcibly terminated; data not falsely marked complete |
| Deployment rollout | New image applied | New Pods Ready, traffic shifts smoothly, old Pods stop cleanly |
| Pod replacement | Delete a controller-managed Pod | New UID, replica recovers, endpoints Ready |
| Node drain | Evict Pod via Eviction API | PDB respected, workload replaced, clean shutdown |
| StatefulSet replacement | Delete an ordinal Pod | Ordinal/PVC reused properly, data consistent |
| Job retry | Pod stopped mid-work | Retry/checkpoint/idempotency avoids lost or duplicate side effects |

Each test should record timestamps, Pod UID, owner, node, image digest, events, logs, endpoint state, and business operation outcome. This enables before/after comparisons when tuning probes or grace periods.

## 13. Automating Tests

### 13.1. Pre-Deploy Manifest Checks

~~~bash
# Check syntax/rendering with project tooling
kustomize build deploy/overlays/test

# Ask the API server to check schema and admission without persisting objects
kubectl apply --dry-run=server -f deploy/overlays/test/
~~~

Server-side dry-run verifies whether the API server accepts objects at check time, but does not prove Pods can schedule, images can be pulled, or the app functions.

### 13.2. Watching Rollout and Pod State

~~~bash
kubectl rollout status deployment/lifecycle-api \
  -n lifecycle-lab --timeout=3m

kubectl get pods -n lifecycle-lab -o wide -w

kubectl get events -n lifecycle-lab \
  --sort-by=.metadata.creationTimestamp

kubectl get endpointslice -n lifecycle-lab \
  -l kubernetes.io/service-name=lifecycle-api -o yaml
~~~

### 13.3. Inspecting Termination and Restarts

~~~bash
kubectl describe pod <pod-name> -n lifecycle-lab

kubectl get pod <pod-name> -n lifecycle-lab -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" state="}{.state}{" last="}{.lastState}{"\n"}{end}'

kubectl logs <pod-name> -n lifecycle-lab \
  -c api --previous
~~~

Save application logs before and during shutdown to confirm `/drain`, `SIGTERM`, request completion, and process exit. Logs should include timestamps and release/test IDs for correlation with Pod events.

### 13.4. Testing Live Service Traffic

Send continuous requests through the Service during rollouts or Pod deletions. Record:

- Request success/error rate.
- p50/p95/p99 latency.
- Count of reset or timed-out requests.
- Backend Pod handling each request if the test app returns Pod name.
- Timestamps when endpoints transition Ready/terminating.

The goal is verifying client experience rather than solely API object state.

## 14. Pass/Fail Evaluation Criteria

Set criteria before running tests:

| Criterion | Example Passing Condition |
| --- | --- |
| Startup | p95 Pod creation-to-Ready stays within release threshold |
| Readiness | No new requests routed to Pod after NotReady beyond accepted propagation window |
| Liveness | Recoverable internal faults detected within budget; external dependency outages do not trigger restart storms |
| Shutdown | Process exits before grace period; in-flight requests complete or produce clear retryable outcome |
| Rollout | Sufficient replicas remain available per strategy; error rate stays within SLO |
| Replacement | Controller creates new Pod, workload becomes Ready, and data/identity adhere to semantics |
| Disruption | PDB permits/blocks evictions accurately based on healthy Pods and runbook |
| Worker | No lost work and no duplicate side effects when Pods stop at test checkpoints |

Thresholds must align with SLOs and workload type. A 2-minute startup for a batch worker may be normal; a latency-sensitive API may require shorter budgets.

## 15. Common Testing Mistakes

- **Waiting only for Pod Running.** Running does not prove a Pod is Ready or able to serve traffic.
- **Using the same endpoint for all three probes.** Each probe has a distinct purpose; a dependency outage can make liveness restart every Pod.
- **Setting startup thresholds too low.** Validly starting apps get caught in restart loops.
- **Readiness returning success before the app can safely take requests.** Traffic enters Pods still warming up or missing dependencies.
- **Assuming readiness false instantly blocks all traffic.** EndpointSlice and proxy propagation have delays and must be tested with live requests.
- **Using only `preStop: sleep`.** Sleep does not drain requests, stop consumers, or ensure the process handles `SIGTERM` properly.
- **Not counting `preStop` inside the grace period.** The hook exhausts the budget and the process gets `SIGKILL` before shutdown completes.
- **Not testing in-flight requests.** A Pod may stop cleanly while idle yet drop long requests in production.
- **Confusing restart with replacement.** Restart count and Pod UID are different; observe both.
- **Thinking PDB governs Deployment rollouts.** PDB primarily protects voluntary evictions via the Eviction API.
- **Ignoring EndpointSlice.** Pod conditions may change while the traffic path has its own propagation lag.
- **Testing StatefulSet like a Deployment.** Ignores ordinals, PVCs, quorum, and update ordering.
- **Stopping a worker after ack before commit.** Work can be lost if the Pod is replaced between the two steps.
- **Using production for unplanned kill/drain tests.** Can cause outages outside the test scope.

## 16. Runbook When Lifecycle Tests Fail

### 16.1. Startup Probe Repeatedly Fails

1. Inspect current and previous container logs.
2. Determine whether the app hasn't finished initializing or the startup endpoint is wrong.
3. Measure image pull, init container, and application initialization durations.
4. Check CPU/memory throttling, dependency timeouts, and configuration.
5. Adjust the startup budget from measured data; do not simply raise thresholds to mask deadlocks.

### 16.2. Pod Ready Yet Requests Fail

1. Call the Pod directly and through the Service to separate application issues from routing.
2. Check whether the readiness endpoint reflects actual functionality.
3. Check EndpointSlice `ready`, `serving`, and `terminating` fields.
4. Check ingress/proxy/service mesh and propagation delays.
5. Correlate dependencies, logs, traces, and business metrics.

### 16.3. Pod Receives `SIGKILL` During Shutdown

1. Check `terminationGracePeriodSeconds` and `preStop` duration.
2. Verify whether the process receives `SIGTERM`.
3. Inspect drain logs, in-flight requests, and worker checkpoints.
4. Measure p95/p99 shutdown duration.
5. Tune graceful shutdown or grace period; retest with long requests.

### 16.4. Pod Replaced Yet Workload Does Not Recover

1. Identify owner controller and desired replica count.
2. Check whether the new Pod is Pending, failing startup, or failing readiness.
3. Check image/config/Secret, PVC, and node placement.
4. For StatefulSets, verify ordinal/PVC/quorum.
5. For Jobs, check `backoffLimit`, `activeDeadlineSeconds`, and idempotency.
6. Confirm endpoints and business operations after the replacement is Ready.

## 17. Comprehensive Practice Exercises

### Exercise 1: Build an App with Three Probes

Deploy a lab API exposing `/startupz`, `/readyz`, and `/livez`. Add configuration modes to delay startup, fail readiness, or fail liveness. Create a Deployment and record Pod states and Events.

Answer: How does each probe affect the container or endpoints?

### Exercise 2: Drain an In-Flight Request

Create an endpoint handling 10–15 second requests. Send a request and delete the Pod. Implement `/drain` in `preStop` and handle `SIGTERM`. Measure request completion time, when the endpoint leaves the Service, and process exit time.

Answer: Which intervals must the grace period cover?

### Exercise 3: Zero-Downtime Rolling Update

Create a three-replica Deployment with `maxUnavailable: 0` and `maxSurge: 1`. Send continuous traffic while updating the image. Verify new Pods become Ready before old Pods scale down and check the error rate.

### Exercise 4: Node Drain and PDB

Create a PDB with `minAvailable: 1` for a two-replica workload. Drain a lab node hosting one Pod. Observe eviction, replacement, and PDB `disruptionsAllowed`. Test when only one Pod is Ready to see eviction blocked.

### Exercise 5: StatefulSet Replacement

Create a lab StatefulSet with per-ordinal PVCs. Write synthetic data to the volume, delete a Pod, and verify the new Pod gets a different UID yet mounts the same claim with data intact.

### Exercise 6: Safe Worker Retry

Create a Job or worker processing messages with idempotency keys. Stop the Pod before commit and after commit/before ack. Confirm no work is lost and no duplicate side effects occur.

## 18. Pre-Release Workload Checklist

- [ ] Do startup, readiness, and liveness have separate contracts and tests?
- [ ] Does the startup probe have sufficient budget for cold starts, image/init containers, and initialization?
- [ ] Does readiness accurately reflect capacity to receive real traffic?
- [ ] Does liveness avoid depending on shared external dependencies beyond self-recovery?
- [ ] Were EndpointSlices and Service traffic verified when readiness changes?
- [ ] Does the application handle `SIGTERM` and stop accepting new work?
- [ ] Does `preStop` perform real draining rather than just sleeping?
- [ ] Is `terminationGracePeriodSeconds` enough for hooks, in-flight requests, and cleanup?
- [ ] Does the process exit before the deadline and flush necessary data/telemetry?
- [ ] Do Deployment rollouts preserve availability according to the strategy?
- [ ] Are container restarts distinguished from Pod replacements via UID/owner?
- [ ] Do StatefulSets preserve ordinals, PVCs, and quorum by design?
- [ ] Do Jobs/workers implement appropriate checkpointing, retries, and idempotency?
- [ ] Are PDBs properly understood during node drains and voluntary evictions?
- [ ] Is continuous request traffic tested during rollouts and shutdowns?
- [ ] Are timestamps, Events, logs, Pod UIDs, image digests, and business test results archived?
- [ ] Is failure injection confined to safe environments and scope?

Learners master this topic when they can design and run tests proving an application starts cleanly, receives traffic only when ready, stops gracefully within time budgets, and recovers accurately when Pods or containers are replaced. Results must be verified across all three layers: Kubernetes state, process behavior, and user request/job outcomes.
