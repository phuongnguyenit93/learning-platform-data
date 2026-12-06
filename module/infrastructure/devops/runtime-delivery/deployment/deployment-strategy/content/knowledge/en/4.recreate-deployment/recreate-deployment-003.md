# Identifying Cases That Tolerate Outages or Cannot Run Two Versions

> **Chapter: Recreate Deployment.** In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observability, ensuring data compatibility, and rolling back on Kubernetes or cloud platforms. This lesson helps identify when **Recreate is the right choice because the system can tolerate a maintenance window or cannot let two versions operate simultaneously**, while planning so the outage is predictable and controlled.

## 1. What Is Recreate?

Recreate is a Kubernetes Deployment strategy in which Pods belonging to the current version are scaled down to 0 before the Deployment creates Pods for the new version. During a rollout under this strategy, Kubernetes terminates the old Pod group first and only then initializes the new Pod group. Consequently, the service may have no ready Pods for a period of time.

Example with a three-replica Deployment:

```text
Before release
  v1: [Pod A] [Pod B] [Pod C]       Traffic -> v1

Stopping old version phase
  v1: [terminating] [terminating] [terminating]
  v2: not created yet
  Traffic -> no ready backends

Starting new version phase
  v1: 0 Pods
  v2: [Starting] [Starting] [Starting]
  Traffic -> waiting for readiness

After new version is ready
  v1: 0 Pods
  v2: [Ready] [Ready] [Ready]       Traffic -> v2
```

In a Deployment manifest, this choice is declared via:

```yaml
spec:
  strategy:
    type: Recreate
```

Kubernetes does not actively keep old Pods serving while new Pods start up as Rolling Update does. Recreate therefore **accepts an outage gap at the workload layer**. The outage duration users actually observe also depends on how Services, Ingress, load balancers, DNS, client retries, and maintenance pages are configured.

Recreate is not a command to delete the entire cluster and recreate it. The Deployment still manages ReplicaSets, revisions, and rollout status. Nor does it automatically back up databases, handle migrations, protect in-flight transactions, or restore data when the new version fails.

## 2. When Should You Choose Recreate?

Choose Recreate when there is at least one clear technical or operational reason making concurrent execution of two versions unsuitable, and the organization has accepted downtime within a defined window.

### 2.1. The Application Is Incompatible When Two Versions Run Simultaneously

Some applications have state or internal protocols not designed for concurrent access by different versions:

- Two versions share a local data file with different formats; concurrent writes can corrupt the file.
- The new version changes internal protocols or message structures in a way the old version cannot read.
- A process uses in-memory singleton state or a leader mechanism without fencing, causing two concurrent versions to process duplicate work.
- The application supports only one active version due to library, runtime, or vendor constraints.

In these cases, Recreate ensures the old Pod group is stopped before the new Pod group is created during the Deployment rollout. However, if the system has multiple independent workers, schedulers, or services sharing state, changing the strategy of one Deployment alone is not enough to guarantee the whole system does not run two versions.

### 2.2. A Resource or Device Allows Only One Process Group to Use It

For example:

- A process requires exclusive access to a hardware device or connection port.
- An application uses a software license limited to one active instance.
- A task requires an exclusive lock on an external system.
- A workload attaches to a storage resource with special attach/detach rules or access permissions.

Recreate can reduce the likelihood of old and new versions contending for the resource. However, the actual resource lifecycle must be verified: whether old Pods have terminated, processes have released locks, volumes have detached, and devices are ready for the new process.

Do not assume that `ReadWriteOnce` means strictly one Pod can mount the volume. In Kubernetes, this access mode primarily restricts read-write access per node; multiple Pods on the same node can still use the volume depending on the driver. If single-Pod exclusivity is required, consider `ReadWriteOncePod` when supported by the CSI driver and cluster, and verify the storage backend's rules.

### 2.3. Insufficient Resources to Run Two Versions Simultaneously

A small node or cluster may lack enough CPU/RAM to run the new Pod group while the old group still occupies resources. Rolling Update with `maxSurge` may fail to schedule new Pods; Blue-Green needs to maintain two workload groups, consuming even more resources.

Recreate frees the old group's resources before creating the new group, thus typically reducing additional resource requirements during rollout. In exchange, the service must wait for the new group to be scheduled, pull images, start up, and pass readiness checks. If nodes lack enough resources even for the new group, Recreate will also fail.

### 2.4. An Approved Maintenance Window Exists

Recreate is typically suitable for:

- Internal tools used only during business hours that can undergo maintenance at night.
- Scheduled reporting/batch systems that can pause between cycles.
- Less critical services whose SLO allows a budgeted amount of downtime.
- Legacy applications that cannot be immediately modified to support rolling deployments.

Affected users, start/end times, communication methods, and request behavior during the maintenance window must be clearly defined. "It only takes a few minutes" is not an acceptance criterion without measurements.

### 2.5. Preference for Simple Operations with Fewer Orchestration Components

Recreate does not need proportional traffic routing like Canary and does not need to keep two environments running in parallel like Blue-Green. For small systems with few users that can undergo maintenance, a simple workflow can reduce operational overhead.

However, rollout simplicity does not equal low overall risk. A startup error, unpullable image, or prolonged migration will push downtime beyond the window. Pre-release checks and a recovery plan are still required.

## 3. When Should You Not Choose Recreate?

| Service Condition | Why Recreate Is Unsuitable |
| --- | --- |
| Public API must continue accepting requests throughout the release | A period with no Ready backends can cause requests to fail or time out |
| System has very strict SLOs and insufficient error budget for projected downtime | A single rollout could exhaust the error budget |
| No maintenance window exists and users do not tolerate interruptions | There is no time to stop the entire old version |
| Restarts take a long time or require lengthy cache warm-up | The service gap is prolonged |
| Running tasks cannot be safely stopped | Risk of data loss, duplicate processing, or corrupted work |
| No recovery plan exists if migrations alter data | Application rollback may not restore functionality |
| System needs traffic-percentage rollout and small-group observation first | Recreate shifts the workload to the new version after a stop phase, not as a Canary mechanism |

If zero interruption is required, prioritize designing versions to be compatible during a transition period, then consider Rolling Update, Blue-Green, or Canary. If two versions truly cannot run concurrently, change the architecture or negotiate a maintenance window; no Recreate configuration simultaneously prevents concurrent execution and guarantees a standby backend during transition.

## 4. Assessing Downtime Before Deciding

Downtime should be measured from the perspective of business flows. With Recreate, it can be estimated as:

```text
Expected downtime =
    drain and stop time for old version
  + resource wait / volume attach time
  + image pull time (if not cached on node)
  + application startup time
  + readiness and warm-up time
  + endpoint / load balancer update time
  + transaction verification time before reopening traffic
```

This is a planning model, not an exact guaranteed formula. Some tasks may overlap or be pre-staged; actual numbers must come from logs, metrics, and external testing.

### 4.1. Maintenance Window Calculation Example

Suppose a service has the following stop and startup times:

| Stage | Expected Duration |
| --- | ---: |
| Complete in-flight requests and stop old Pods | 30 seconds |
| Schedule, attach volumes, and pull image | 45 seconds |
| Process startup | 40 seconds |
| Readiness and warm-up | 35 seconds |
| Routing update and smoke testing | 20 seconds |
| **Total expected time** | **170 seconds (2 minutes 50 seconds)** |

The operations team should not announce a window of just 2 minutes 50 seconds. A buffer must be added for node resource contention, slow registries, slow volume detachment, slow-starting dependencies, and rollback execution. A 10-minute window could be planned based on test data, but the figure must be calibrated using percentiles and actual rehearsals.

Measure at minimum:

- When the old version's last business request succeeded.
- When the old version stopped receiving new requests.
- When the new Pods first became Ready.
- When the new version's first business request succeeded.
- When error rate and latency returned within normal thresholds.

If Pods became Ready at 10:05 but the first order-creation transaction succeeded at 10:07, business downtime ended at 10:07. Do not treat Pod Ready time alone as the recovery milestone.

### 4.2. Checking Against SLO and Error Budget

If an availability SLO is calculated over a 30-day period, reference downtime budgets are:

| SLO | 30-Day Downtime Budget |
| --- | ---: |
| 99.5% | 3 hours 36 minutes |
| 99.9% | 43 minutes 12 seconds |
| 99.95% | 21 minutes 36 seconds |
| 99.99% | About 4 minutes 19 seconds |

For example, a service with a 99.9% SLO has already consumed 30 minutes of error budget due to a prior incident. If a planned Recreate requires 5 minutes of downtime plus a buffer for rollback, the team must check the remaining budget before approval.

These figures apply only to time-based availability SLOs over a 30-day window. If the SLI is calculated by successful requests, error budget must be calculated by eligible request counts; it cannot be converted directly into minutes when traffic varies by hour.

## 5. Comparing Recreate with Other Strategies

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Two versions running simultaneously | Avoids overlap within the Deployment rollout | Has a coexistence phase | Two environments coexist | Stable and experimental versions coexist |
| Downtime | Has a service gap | Can be near-zero with enough replicas and readiness | Can switch with near-zero interruption | Can be near-zero interruption |
| Additional resources | Low, no active surge | Scales by `maxSurge` | High, usually requires two environments | Scales by Canary size and orchestration system |
| Blast radius on new version failure | Can affect the entire service during recovery | Grows gradually with new Pods | Can have large impact after cutover; switch back if still compatible | Can be limited to the Canary traffic cohort |
| Complexity | Low to moderate | Moderate | Moderate to high | High |
| Key requirement | Tolerates downtime, no overlap needed | Compatible versions and capacity | Can run in parallel, switchable routing | Traffic splitting and per-version metrics |

Recreate is usually appropriate when "cannot run two versions simultaneously" is a genuine constraint. If resource scarcity is the only concern, compare the cost of downtime against the cost of adding nodes or reducing `maxSurge`. For critical services, buying extra capacity can be much cheaper than transaction failures during downtime.

## 6. Conditions to Verify Before Using Recreate

### 6.1. Confirm Downtime Is Acceptable

Document clearly:

- SLO/SLA and remaining error budget.
- Maximum maintenance duration and buffer.
- Affected users, APIs, or features.
- Rules for whether in-flight requests are completed, retried, or canceled.
- Who approves, who monitors on-call, and who decides on rollback.
- How a maintenance page or retryable response is presented to clients.

Do not assume the load balancer will automatically show a maintenance page. When a Service has no Ready endpoints left, some gateways return 503, others return 502 or time out. If a user-friendly notice is required, a maintenance response must be configured at a layer that operates independently of the stopped workload.

### 6.2. Verify Safe Application Shutdown

The application must handle SIGTERM and stop accepting new work before the process exits. For HTTP servers, stop accepting new requests, finish in-flight requests within the allowed limit, close connections, and flush logs. For workers, complete or return messages to the queue according to system semantics.

Kubernetes uses `terminationGracePeriodSeconds` to limit how long it waits for a Pod to terminate. If the process does not stop within this period, kubelet may send SIGKILL. Choosing too short a value can lose work; choosing too long extends the maintenance window. A `preStop` hook, if present, consumes time from the same grace period.

### 6.3. Check Dependencies and Startup

Before stopping the old version, confirm:

- The new image exists in the registry with the exact digest and nodes can pull it.
- Secrets, ConfigMaps, service accounts, and access permissions are ready.
- Databases, queues, DNS, and dependent services can serve the new version.
- Resource requests/limits fit node capacity.
- The startup probe allows enough time for normal application startup.
- The readiness probe returns success only when the application can genuinely handle business requests.
- Smoke tests exist using a user-like access path.

A readiness probe does not replace transaction testing. If the readiness endpoint only checks that the process is alive, a Pod can become Ready while unable to connect to the database or perform business logic.

### 6.4. Check Data and Migrations

Recreate avoids running two application versions simultaneously during rollout, but does not automatically make the database compatible. Before releasing:

1. Identify which migrations must run and how long they lock/hold tables.
2. Assess whether migrations can run while the application is stopped or need pre-preparation steps.
3. Identify backups/snapshots, RPO, and recovery time.
4. Check whether the old version can read the post-migration schema if rollback is needed.
5. If migrations are irreversible, prepare an approved forward-fix or data recovery plan.

If the new version drops a column needed by the old version, rolling back the old image will not restore the lost column. Recreate does not turn destructive migrations into safe ones.

### 6.5. Check Resources and Storage

Confirm the cluster has enough resources for all new replicas after old Pods stop. Check quotas, node selectors, affinity, taints/tolerations, topology spread, image pull secrets, and storage attachment. If the workload uses PVCs, account for detach/attach time and access permissions.

For exclusive resources or locks outside Kubernetes, fencing/lease mechanisms are needed to ensure the old version genuinely loses write access before the new version takes over. Relying solely on a Pod showing `Terminating` or disappearing from the list does not guarantee external systems have released the resource.

## 7. Configuring a Recreate Deployment on Kubernetes

The example below deploys three replicas of `orders-api`. Images, endpoints, and thresholds are illustrative; replace them with values from the actual system.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 600
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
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
              memory: 512Mi
```

Key fields:

- `strategy.type: Recreate`: instructs the Deployment to stop the current Pod group before creating the new Pod group during rollout.
- `replicas: 3`: after rollout, the controller targets three Pods; during the stop phase there may be zero Ready Pods.
- `revisionHistoryLimit`: retains a number of old ReplicaSets to support history inspection and rollback; this is not an image or database backup.
- `progressDeadlineSeconds`: time limit a Deployment is considered progressing before reporting a progress failure condition. It does not auto-rollback.
- `terminationGracePeriodSeconds`: gives the application time to process shutdown.
- `startupProbe`: for slow-starting applications.
- `readinessProbe`: controls when a Pod is considered ready to receive traffic.
- `livenessProbe`: detects a stuck process needing restart. Do not turn transient dependency failures into restart loops by checking too many external services in liveness.

Do not declare `maxSurge` or `maxUnavailable` in the Recreate strategy; those two fields belong to RollingUpdate configuration.

The Service can maintain a stable selector:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

During the phase with no matching Ready Pods, the Service's EndpointSlice will have no ready backends for new traffic. Upstream Ingress or gateways may return errors depending on configuration. If a maintenance page is needed, serve that response at the gateway/CDN or an independent backend.

### 7.1. What Configuration Does Not Guarantee by Itself

- `terminationGracePeriodSeconds` does not make an application shut down gracefully; the code must handle the termination signal.
- `readinessProbe` does not automatically test all business logic; the endpoint must accurately reflect serving capability.
- `progressDeadlineSeconds` does not automatically restore the previous version.
- `revisionHistoryLimit` does not guarantee the old image remains in the registry or the database can be rolled back.
- PodDisruptionBudget mainly controls voluntary evictions via the Eviction API; it is not a mechanism to prevent the Deployment controller from executing a Recreate rollout per the declared strategy.
- Recreate on a Deployment is not an exclusivity guarantee for all other workloads accessing the same database, volume, queue, or device.

If the workload is actually a stateful service, choose an appropriate controller and update mechanism. StatefulSet has its own `updateStrategy` such as `RollingUpdate` or `OnDelete`; Deployment's `strategy.type: Recreate` cannot be put on a StatefulSet. For singleton stateful workloads, separate stop/start, storage, and fencing procedures must be designed.

## 8. Controlled Recreate Release Workflow

### Phase A — Preparation

1. Lock down the release ID, source commit, and image digest.
2. Verify the image can be pulled on the cluster and production configuration exists.
3. Review migrations, backups, schema compatibility, and data plans.
4. Measure startup/health check times of the new version in staging.
5. Check capacity, PVCs, quotas, and dependencies.
6. Finalize the maintenance window, on-call staff, notifications, and rollback criteria.
7. Save the current release along with image/config revisions for recovery.

### Phase B — Start Maintenance Window

1. Announce or enable maintenance response at the gateway if needed.
2. Stop accepting new work; drain connections and workers per application design.
3. Confirm critical tasks have completed or been put into a retryable state.
4. Record baseline error rate, latency, and data state before making changes.

### Phase C — Execute Rollout

Apply the reviewed manifest:

```bash
kubectl apply -f orders-api-deployment.yaml
kubectl rollout status deployment/orders-api -n production --timeout=10m
kubectl get deployment,replicaset,pods -n production -l app=orders-api -o wide
```

Observe:

- Old Pods have terminated and exclusive resources have been released.
- New Pods are scheduled on suitable nodes.
- Image pull succeeds and containers start without crash looping.
- Startup and readiness probes pass.
- Ready replica count reaches target.
- Service/EndpointSlice and Ingress pick up the new backends.

If the rollout exceeds expected duration, do not open traffic just because Pods have been created. Inspect Events, Pod conditions, image pulls, volume attachments, resource pressure, and application logs.

### Phase D — Business Verification and End Maintenance

1. Run smoke tests through the real access path.
2. Execute a safe test transaction; verify results and data.
3. Monitor error rate, latency, saturation, queue lag, and logs.
4. Confirm critical features work.
5. Disable the maintenance response only when acceptance criteria pass.
6. Record actual downtime, results, and release ID.

## 9. Rollback When the New Version Fails

For a Deployment, inspect history and revisions:

```bash
kubectl rollout history deployment/orders-api -n production
kubectl describe deployment/orders-api -n production
```

If the previous version has been verified as compatible with the current data state, revert the Pod template:

```bash
kubectl rollout undo deployment/orders-api -n production
kubectl rollout status deployment/orders-api -n production --timeout=10m
kubectl get pods -n production -l app=orders-api -o wide
```

Roll back to a specific revision:

```bash
kubectl rollout history deployment/orders-api -n production
kubectl rollout undo deployment/orders-api -n production --to-revision=3
```

Recreate also applies when rolling back templates: new-version Pods will be stopped before old-revision Pods are recreated. Therefore, rollback can introduce an additional downtime period. Include this time in RTO and the maintenance window.

### 9.1. When Must You Not Immediately Roll Back the Application?

Do not simply run `rollout undo` when:

- Migrations deleted/altered data that the old version does not understand.
- The new version emitted events/messages in an incompatible schema.
- Old secrets or credentials have been revoked.
- The old image has been deleted from the registry or is no longer permitted to pull.
- The old version contains a severe security flaw or its dependencies have been decommissioned.

In these cases, choose forward-fix, data restoration, or an approved incident response procedure. Rolling back application code does not mean rolling back the database. Before releasing, know which conditions permit reverting and which force fixing forward.

## 10. Real-World Scenarios for Decision Making

### Scenario A — Internal Desktop Gateway Application

An internal service has one Deployment and is only used during working hours. The new version changes the format of a shared cache file; concurrent access by both versions could corrupt data. The operations team has a 15-minute maintenance window at night and can clear/rebuild the cache.

**Assessment:** Recreate is suitable if stop, initialization, and cache warm-up fit within the 15-minute window. Before deploying, drain requests, ensure no old processes are using the file, save needed cache or confirm it can be regenerated, and verify transactions after startup.

### Scenario B — Public Payment API

The API has a 99.99% SLO, serves 24/7, and cannot stop accepting transactions. The new version only fixes fee calculation logic and is backward-compatible with current schemas and messages.

**Assessment:** Recreate is unsuitable because expected downtime may exceed the error budget. Rolling Update or Canary is more suitable if capacity, readiness, and per-version observability are adequate. Compatibility testing is required before release.

### Scenario C — Worker with an Exclusive License

A file-processing worker requires a license that permits only one active instance. Work can pause for 5 minutes, a queue holds messages, and the worker supports graceful shutdown. Old and new versions must not hold the license simultaneously.

**Assessment:** Recreate may be suitable. Stop accepting messages, wait for the worker to finish or return messages to the queue, confirm the license has been released, and then launch the new version. Verify idempotency to safely handle redelivered messages.

### Scenario D — Singleton Service Using a PVC

A workload has only one Pod and writes to a volume. The team thinks choosing Recreate will guarantee the volume is never written to by two Pods simultaneously.

**Assessment:** Insufficient basis. Access mode, CSI driver, attach/detach rules, and clean file closure by the application must be verified. If per-Pod exclusivity is required, consider `ReadWriteOncePod` when supported and use data-layer fencing/locks. If this is a stateful workload, evaluate StatefulSet or an appropriate controller rather than mechanically applying Deployment.

## 11. Practice Exercise: Planning a Recreate Deployment

### Context

An internal reporting management application has three replicas on Kubernetes. The new version changes the local cache structure. Two versions cannot share the cache; the application can stop for up to 10 minutes at night. The cluster lacks resources to run six Pods, but has enough resources to run three Pods after the old group stops.

Staging test data:

| Stage | Measured Time |
| --- | ---: |
| Drain and stop old Pods | 25 seconds |
| Schedule and pull image | 40 seconds |
| Application startup | 55 seconds |
| Readiness and cache warm-up | 70 seconds |
| Smoke test | 30 seconds |

### Tasks

1. Identify why Rolling Update risks being unsuitable.
2. Calculate expected time from starting to stop old Pods until smoke tests complete.
3. Propose a buffer for the 10-minute maintenance window.
4. List checks that must complete before stopping the old Pod group.
5. Choose appropriate probes and graceful shutdown duration.
6. Write criteria for reopening traffic after the new version is Ready.
7. Define rollback conditions and expected rollback time.

### Solution Hints

Total time from staging measurements is 220 seconds (3 minutes 40 seconds). The 10-minute window leaves 6 minutes 20 seconds for variance and recovery operations; the team still needs to verify the actual time distribution across multiple runs. Rolling Update is unsuitable if concurrent cache access by two versions could corrupt data and the cluster lacks capacity for surge. Recreate can be chosen because downtime is approved and the old group must stop before the new group starts.

Before releasing, confirm the cache can be cleared/recreated, in-flight requests are drained, the new image/config is ready, nodes have sufficient resources, and a recovery plan exists. Open traffic only when enough replicas are Ready, smoke tests pass, and business transactions have no errors. If the new version fails, revert before data/cache is incompatibly altered; if irreversible changes occurred, use an approved forward-fix or recovery plan.

## 12. Decision and Operational Checklist

| Question | Required Evidence |
| --- | --- |
| Is there a real reason two versions cannot run concurrently? | Documentation on cache, schema, locks, licenses, devices, or protocols |
| Do users accept downtime? | SLO/SLA, error budget, maintenance window approval |
| Is the window long enough? | Measurements of drain, scheduling, startup, readiness, warm-up, smoke tests, and rollback |
| Does the app stop safely? | SIGTERM handling, graceful shutdown, worker drain, idempotency |
| Are resources ready? | Node capacity, quotas, images, PVCs, and dependencies |
| Is the new configuration valid? | Image digest, ConfigMap, Secret references, reviewed manifest |
| Is data recoverable? | Migration plan, backups, RPO, schema compatibility, forward-fix |
| Can the new version be verified working? | Readiness, smoke tests, and business metrics |
| Can you roll back? | Old artifacts/configs, release ID, compatible data, rollback time |
| Is someone accountable? | On-call engineer, traffic stop/open decision-maker, notification channel |

Choose Recreate only when key questions have answers and downtime stays within acceptable limits. If that cannot be proven, do not start the rollout yet.

## Key Takeaways

Recreate is a reasonable choice when an organization **accepts a planned outage window** or the application has real constraints preventing two versions from operating simultaneously. This strategy saves surge resources and keeps the rollout procedure simple, but downtime can include stop time, scheduling, image pull, startup, readiness, warm-up, and business verification.

Before using it, prove three things: the reason against parallel execution is real; downtime and rollback fit within the approved budget; data and resources can hand over safely between old and new versions. Kubernetes can orchestrate Pod stop/create ordering, while correctness of the application, database, and recovery procedures must still be designed and verified separately.
