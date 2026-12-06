# Understanding the Mechanism of Stopping the Old Version Before Starting the New Version

Recreate is a deployment strategy based on the principle of **stopping all workloads of the old version first, and only then creating workloads for the new version**. During the transition period, the service may have no Pods or instances ready to receive requests. Therefore, Recreate typically introduces intentional downtime; in return, its operation is relatively simple, it does not require keeping two versions of the same Deployment serving simultaneously, and it usually requires fewer additional resources than parallel-running approaches.

This strategy is suitable when the application cannot run two versions simultaneously, needs exclusive access to a resource, or when the organization has accepted a maintenance window. Operators must estimate stop, startup, health check, and recovery times; at the same time, they must verify that data remains usable if it becomes necessary to revert to the old version.

## Learning Objectives

After this lesson, learners will be able to:

1. Accurately describe the sequence of stopping the old version and creating the new version in Recreate.
2. Explain why Recreate typically causes downtime and how to estimate the outage duration.
3. Configure `strategy.type: Recreate` in a Kubernetes Deployment and monitor the rollout process.
4. Prepare readiness/health checks, graceful shutdown, data compatibility, and a rollback plan.
5. Identify suitable scenarios and cases where Recreate should not be used.

## 1. How Does Recreate Work?

Suppose the `orders-api` service is running three Pods of version `v1`. When updating the Pod template to `v2`, Recreate follows this general sequence:

1. The controller begins terminating the Pods belonging to the old ReplicaSet.
2. The old Pods terminate according to the shutdown procedure and configured grace period.
3. Once the old Pods have been deleted, the Deployment begins creating Pods from the `v2` template.
4. The new Pods are scheduled, pull the image if needed, start their containers, and perform health checks.
5. When a new Pod reaches the Ready state, the Service can add that Pod to the endpoint list serving traffic.

```text
Time       ─────────────────────────────────────────────────────>

Version v1     [Pod 1 serving] [Pod 2 serving] [Pod 3 serving]
               [stop Pod 1]    [stop Pod 2]    [stop Pod 3]

Endpoint       [healthy endpoints left] [no v1 endpoints left]
                                        |<-- downtime -->|

Version v2                                        [New Pod starts]
                                                  [startup/health check]
                                                  [Ready and serving]
```

During the period when no healthy old endpoints remain and new endpoints are not yet ready, requests may be rejected, time out, or wait at an upstream layer. When downtime actually begins depends on when the last old endpoint stops receiving traffic; when it ends depends on when new endpoints are published and routing components update.

### 1.1. Recreate in Kubernetes Deployment

Kubernetes Deployment supports Recreate via the `spec.strategy.type` field:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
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
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
```

When the Pod template changes, the Deployment controller stops the Pods of the old ReplicaSet before creating Pods for the new version. During that time, the Deployment's number of ready Pods can drop to 0. Recreate does not use the `maxSurge` and `maxUnavailable` parameters; those two parameters belong to the RollingUpdate strategy.

An important point to understand accurately: Recreate applies to the process of replacing the Pod template of that specific Deployment. It does not stop every other workload in the namespace or cluster. Another Deployment, Job, CronJob, or external system may still run related versions or processes. If the requirement is that strictly no two processes access the same resource, workloads and actors outside the Deployment must also be controlled.

### 1.2. Pod Lifecycle Sequence and Wait Times

When a Pod is deleted, Kubernetes marks the Pod as terminating, runs lifecycle hooks if present, and sends a termination signal to the process inside the container. The process should handle `SIGTERM`, stop accepting new requests, complete or close in-flight connections, and exit within the grace period. If the process does not terminate in time, the container may be forcibly killed.

`terminationGracePeriodSeconds` defines the time allowed for graceful termination. The `preStop` hook, if configured, runs within this grace period. A grace period that is too short may cut off in-flight requests; one that is too long may delay resource release and increase downtime before new Pods are created. Actual shutdown time should be measured to set an appropriate value.

When a new Pod is created, the `Running` state does not yet mean the application is ready. The image may need to be pulled, and the application may need to load configuration, open database connections, warm caches, or complete startup. The readiness probe should only report success when the application can actually handle valid requests.

## 2. Downtime and Resources in Recreate

### 2.1. Estimating Outage Duration

A practical way to estimate is to break down the transition time into components:

\[
T_{outage} \approx T_{stop} + T_{schedule} + T_{startup} + T_{ready} + T_{routing}
\]

Where:

- `T_stop`: time to drain, finish in-flight requests, and stop old Pods.
- `T_schedule`: time for Kubernetes to find suitable nodes and allocate new Pods.
- `T_startup`: time to pull the image, initialize containers, and start the application.
- `T_ready`: time for probes and dependency checks to confirm the application is ready.
- `T_routing`: time for the Service, proxy, or load balancer to update endpoints and start forwarding requests to new Pods.

This formula is only a planning model. Some phases may overlap or depend on the platform; measurements must be taken on the actual system. With Recreate, no old Pods of the Deployment continue serving while new Pods start up, so wait times after the old version stops usually manifest directly as downtime.

For example, if stopping old Pods takes 15 seconds, scheduling and startup take 35 seconds, readiness checks take 10 seconds, and routing updates take 5 seconds, the estimated outage duration is about 65 seconds. Collect measurements across multiple deployments and use conservative figures when planning maintenance windows.

### 2.2. Resource Requirements

Recreate generally reduces the need to run two versions of the same Deployment in parallel. With three old Pods and three new Pods, the system does not need to keep six Pods of those two versions active at the same time during the update phase. However, note that:

- Old Pods may still consume CPU, memory, and node resources during graceful shutdown.
- New Pods still need sufficient capacity to be scheduled after the old Pods terminate.
- Large images, insufficient node capacity, or quota limits can significantly increase `T_schedule` and `T_startup`.
- If other workloads are competing for resources, stopping old Pods does not guarantee that new Pods will be scheduled immediately.
- Recreate does not eliminate the need for capacity headroom for normal operations, autoscaling, daemons, or shared workloads.

Therefore, Recreate typically requires fewer extra resources during rollout than Blue-Green, but in exchange it requires accepting a service gap and depends on how quickly the new version is provisioned.

### 2.3. Key Trade-offs

| Criterion | Characteristics of Recreate |
| --- | --- |
| Downtime | Usually present; lasts from when the old version stops serving until the new version is Ready and receives traffic |
| Additional resources | Typically lower than running two versions of the same workload in parallel |
| Two versions simultaneously | The Deployment does not create the new version until old Pods are stopped per the Recreate process |
| Complexity | Simple configuration; requires clear maintenance, verification, and recovery procedures |
| Blast radius | Can affect the entire service if the new version fails to start or fails health checks |
| Rollback | Can redeploy the old template, but usually causes another outage |

## 3. When Should and Shouldn't You Use Recreate?

### 3.1. Suitable Cases

Recreate is a reasonable candidate when one or more of the following conditions are true:

- The application only supports one active version at a time—for example, incompatibility between versions due to internal protocols or shared file structures.
- The process requires exclusive access to a resource such as a device, file lock, local write directory, or a singleton task; the scope of exclusivity must be verified before relying on Recreate.
- The organization already has a maintenance window and downtime is within acceptable limits.
- The service has few users or can be switched to read-only, a queue, or a maintenance page during the transition.
- Development, test, demo environments, or internal workloads that do not require continuous availability.
- Constrained resources make running two versions simultaneously infeasible, while users accept the downtime.

### 3.2. Cases to Consider Other Strategies

Do not choose Recreate if:

- The service has high availability requirements and no approved downtime window.
- Transactional APIs or critical processing flows lack queuing, safe retries, or outage notifications.
- New startup time is long, requires complex warm-up, or external dependencies are frequently unstable.
- Recovery time cannot be guaranteed within the maintenance window limit.
- Rollback requires immediate reversion, but the old version is incompatible with new data.

In these cases, Rolling Update may be suitable if both versions are compatible when running simultaneously; Blue-Green if the entire new environment needs to be verified and spare capacity is available; Canary if traffic needs to be shifted gradually and routing/metrics support it. The final choice must still be based on downtime requirements, capacity, risk, and data.

### 3.3. Recreate Is Not a System-Wide Resource Locking Mechanism

Recreate enforces the sequence of replacing the Pod template within a single Deployment according to the selected strategy. It does not automatically guarantee that only one process exists across the entire cluster or entire system. For example:

- A CronJob may launch the same program while the Deployment is changing versions.
- Another Deployment may still access the same database or file share.
- A process outside Kubernetes may hold a lock or run a migration.
- An old Pod may not have exited yet if shutdown takes a long time or gets stuck in terminating state.

If the application requires true exclusivity, additionally use distributed locks, leases, leader election, or resource-layer constraints; define behavior on connection loss and lock expiration. Do not treat `strategy: Recreate` as a distributed lock.

## 4. Configuring Recreate with Appropriate Health Checks and Shutdown

The following manifest illustrates a Deployment with three replicas, Recreate, startup/readiness/liveness probes, and graceful termination:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  strategy:
    type: Recreate
  minReadySeconds: 5
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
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
          image: registry.example.com/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

Key fields:

- `strategy.type: Recreate`: stops Pods of the old version before creating Pods for the new template.
- `minReadySeconds`: requires new Pods to remain Ready for a sufficient duration before the Deployment considers them Available.
- `progressDeadlineSeconds`: time limit a Deployment is allowed to make no progress before reporting a rollout failure condition. Kubernetes does not automatically roll back just because the deadline is exceeded.
- `revisionHistoryLimit`: number of old ReplicaSets retained for rollout history; does not replace storing the images and configurations needed for recovery.
- `terminationGracePeriodSeconds`: duration allowed for the application to terminate gracefully when a Pod is deleted.
- `startupProbe`: gives the application time to start up; while the startup probe has not succeeded, liveness and readiness probes do not begin normal periodic checks.
- `readinessProbe`: determines whether the Pod is ready to receive traffic.
- `livenessProbe`: detects a stuck process that needs a restart; liveness should not be used to check transient dependencies that the application cannot self-recover from.

The endpoints `/health/startup`, `/ready`, and `/health/live` are examples. The application must implement the appropriate behavior for each endpoint; do not copy the configuration if the endpoints do not exist or return results that do not reflect actual health.

A Service can route to Ready Pods via the matching selector:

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
```

During the period when there are no Ready Pods, the Service has no ready endpoints for the application. Proper probe configuration helps the Service stop sending traffic to unhealthy Pods, but it does not create a standby version during Recreate.

## 5. Preparing Shutdown and Protecting In-Flight Requests

### 5.1. Graceful Shutdown

The application should handle the termination signal in a controlled sequence:

1. Receive `SIGTERM` when the container is being stopped.
2. Stop accepting new requests or work.
3. Allow in-flight requests to complete within the allotted time limit.
4. Close connection pools, flush necessary data, and release locks.
5. Exit before `terminationGracePeriodSeconds` expires.

If the application does not support graceful shutdown, Pod deletion can cut off in-flight requests or leave tasks incomplete. Test with long-running requests, streams, WebSockets, queue consumers, and background tasks—not just short HTTP requests.

### 5.2. Readiness and Liveness Serve Different Purposes

Readiness determines whether a Pod can receive requests. When a Pod is not Ready or is terminating, the endpoint controller removes the Pod from the relevant serving endpoints. Liveness determines whether a process is stuck to the point of needing a restart. Startup probes protect slow-starting applications from being checked by liveness too early.

A common misconfiguration is readiness returning success as soon as the process opens a port, even though the application has not yet connected to the database or finished loading configuration. In that case, traffic can arrive too early. Conversely, readiness depending on every external service can cause all Pods to become NotReady simultaneously when one dependency briefly flakes. Define readiness based on actual ability to serve requests and how the system handles failed dependencies.

### 5.3. Queue and Retry Considerations

If clients call the API during downtime, define the expected behavior:

- Return a retryable error with backoff and jitter.
- Enqueue work before calling the service undergoing maintenance.
- Return a maintenance page or clear temporary status.
- Use idempotency keys to avoid creating duplicate transactions when clients retry.

Retrying too quickly can cause a load spike as soon as the service starts up. Queues also need capacity limits, retention periods, and dead-letter/failed-message handling policies. Recreate does not solve these issues on its own; they are part of system resilience design.

## 6. Data, Migrations, and Rollback

### 6.1. Stopping the Old Version Does Not Make Data Safe Automatically

Because Recreate does not actively run two versions in the same Deployment simultaneously, some runtime compatibility conflicts can be avoided. However, the database and persistent data remain across the entire release process. A flawed migration can cause the new version to fail on startup or prevent the old version from running again.

Before deploying, determine:

- Does the migration change schemas, indexes, constraints, data types, or permissions?
- Is a backup needed, and has restore capability been tested?
- Can the migration be safely re-run if the job is interrupted?
- Can data written by the new version be read by the old version?
- Have any messages, events, caches, or files changed format?
- If the schema cannot be rolled back, is there an approved forward-fix or data recovery plan?

### 6.2. Expand, Migrate, Contract

Even when Recreate does not run two versions simultaneously, an expand-then-contract schema path still helps reduce risk:

1. **Expand:** add new structures while the current application can still operate.
2. **Migrate:** transition the application and data to the new structures; verify data and consumers.
3. **Contract:** remove old structures only after confirming no dependents remain and the rollback window has ended.

If the application is genuinely incompatible with an intermediate schema, a dedicated migration procedure with its own window and careful recoverability assessment is required. Do not run irreversible migrations before having a verified backup/restore and an approved decision.

### 6.3. Recreate Rollback

If the new version fails health checks or smoke tests, the Deployment can be reverted to a previous revision:

```bash
kubectl -n production rollout history deployment/orders-api
kubectl -n production rollout undo deployment/orders-api
kubectl -n production rollout status deployment/orders-api --timeout=300s
```

Monitor Pods and re-verify the service:

```bash
kubectl -n production get pods -l app=orders-api
kubectl -n production get endpoints orders-api
kubectl -n production describe deployment orders-api
```

The `rollout undo` command replaces the Pod template back to the previous revision. With Recreate, rolling back also stops the new-version Pods before starting the old Pods, so additional downtime may occur. Workload rollback does not automatically reverse database migrations, emitted messages, committed transactions, or side effects on external systems.

If the old ReplicaSet is no longer in history, the old image is no longer accessible, or dependent configurations have changed, the rollback command may fail to return the service to a working state. Store image digests, manifests, configurations, and migrations corresponding to each release.

### 6.4. Rollback or Forward-Fix?

Rollback is suitable when the old version is still safe and compatible with current data. Forward-fix may be more appropriate when a migration is irreversible but the bug can be fixed quickly with a new version. The decision must be based on data state, blast radius, and recovery time—not merely on whether `rollout undo` can execute.

## 7. Hands-On Recreate Deployment on Kubernetes

### 7.1. Before You Begin

In a lab environment or a cluster approved for testing:

1. Confirm the correct cluster and namespace.
2. Check the current Deployment, replica count, image, and Pod status.
3. Identify the new and old version images; ensure both can be pulled.
4. Check readiness/startup probes and shutdown duration.
5. Define the downtime window and observers.
6. Prepare smoke tests, metrics, and rollback commands.

Initial observation commands:

```bash
kubectl config current-context
kubectl -n production get deployment orders-api
kubectl -n production get pods -l app=orders-api -o wide
kubectl -n production get service orders-api
```

### 7.2. Updating the Version

After confirming the Change ID and release window, update the image:

```bash
kubectl -n production set image deployment/orders-api api=registry.example.com/orders-api:2.4.0
kubectl -n production rollout status deployment/orders-api --timeout=600s
```

During the rollout, watch old Pods terminate and new Pods get created:

```bash
kubectl -n production get pods -l app=orders-api -w
```

Do not treat a successful `set image` command as proof that the new version is serving. Verify that the rollout completes, Pods are Ready, the Service has endpoints, and smoke tests pass through the actual access path.

### 7.3. Post-Release Verification

Minimum checks:

- The Deployment reaches the desired replica count and has no incomplete rollout.
- New Pods are Ready, without repeated restarts or image/config errors.
- The Service has healthy endpoints.
- Smoke tests for critical flows pass.
- Error rate, latency, resources, and dependencies remain within thresholds.
- Logs show no migration, permission, or connection-loss errors.

Supporting commands:

```bash
kubectl -n production rollout status deployment/orders-api
kubectl -n production get deployment orders-api
kubectl -n production get pods -l app=orders-api
kubectl -n production get endpoints orders-api
kubectl -n production rollout history deployment/orders-api
```

If issues occur, pause further changes, assess data state, and trigger rollback or forward-fix per the approved runbook.

## 8. Recreate on Cloud Platforms

Exact names and mechanisms vary across platforms. The Recreate equivalent is usually **stop-first replacement**: stopping the old group of instances or tasks, and only then creating the new group of instances/tasks from the new image or revision. When applying this, verify whether the platform truly waits for old workloads to finish before creating new workloads or defaults to parallel replacement.

Components to check on cloud platforms:

- **Compute/service scheduler:** instance/task replacement policy, drain time, and concurrent workload limits.
- **Load balancer:** when instances are removed from the target pool, deregistration delay, and health checks.
- **Network/DNS:** route update time, DNS caching, and persistent connections.
- **Storage:** whether volumes detach/attach safely, file locks, and data ownership.
- **Secrets/config:** whether secret versions, environment variables, and configurations match the approved artifact.
- **Monitoring:** dashboards, logs, alerts, and per-revision metrics to confirm the new version is operating.

Do not infer behavior solely from labels like "replace" or "recreate" in the cloud UI. Read the service's rollout policy, test in staging, and measure whether old instances still receive traffic when new instances begin running.

## 9. Operational Scenarios

### Scenario A — Internal Application with a Maintenance Window

A reporting tool is only used during business hours. The operations team can perform maintenance at 22:00, and users accept up to five minutes of downtime. The new version requires changing a library that is incompatible when running in parallel.

**Analysis:** Recreate can be suitable if measured stop, startup, and smoke test times are under five minutes. Notify users, prepare the old image, verify data, and leave a buffer for rollback. If measured time exceeds the limit, choose a different time slot or redesign the application.

### Scenario B — API Service Requiring Continuous Operation

An API handles transactions all day, clients lack safe retries, and the SLA does not allow downtime during releases.

**Analysis:** Recreate is unsuitable because it creates a period with no serving endpoints. Rolling Update may be an option if the two versions are compatible; Blue-Green or Canary may fit when traffic control is needed and capacity/routing are available. Graceful shutdown and data must be verified regardless of the strategy used.

### Scenario C — Application Using an Exclusive Resource

An internal process writes to a device or file share that allows only one writer at a time. Running two versions simultaneously could corrupt data.

**Analysis:** Recreate reduces the chance of two Pods belonging to the Deployment running concurrently during a template change, but you must verify that the old Pod has actually released the device/file lock before the new process starts. If processes exist outside the Deployment, a separate locking or exclusivity coordination mechanism is required.

### Scenario D — New Version Starts Up but Is Not Ready

After Recreate stops the old version, new Pods repeatedly restart because they cannot connect to the database. `rollout status` times out.

**Analysis:** Do not continue waiting indefinitely. Check events, logs, secrets, network policies, and database status; determine whether the failure is due to configuration or migration. If the old version is data-compatible and recoverable, execute rollback per the runbook. Record the downtime duration and root cause to adjust readiness, pre-release checks, or capacity.

## 10. Recreate Checklist

### Pre-Deployment

- [ ] Downtime is approved and an appropriate maintenance/change window exists.
- [ ] New and old images are accessible; artifacts have been tested.
- [ ] Deployment, namespace, cluster, and selectors are confirmed accurate.
- [ ] Capacity is sufficient to schedule the new version after old Pods stop.
- [ ] Startup/readiness/liveness probes accurately reflect application state.
- [ ] Application handles SIGTERM and in-flight requests; grace period has been measured.
- [ ] Migrations, backup/restore, and data compatibility have been assessed.
- [ ] Smoke tests, dashboards, alerts, on-call personnel, and rollback plan are ready.

### During Deployment

- [ ] Confirm the correct image and Change ID before acting.
- [ ] Watch old Pods terminate and new Pods get created.
- [ ] Monitor scheduling, startup, readiness, restarts, and events.
- [ ] Do not skip health checks just to finish the rollout within the window.
- [ ] If criteria are not met, stop and decide on rollback/forward-fix per the runbook.

### Post-Deployment

- [ ] Deployment completes and all desired replicas are Ready.
- [ ] Service has healthy endpoints; smoke tests succeed.
- [ ] Metrics, logs, and business KPIs are within thresholds.
- [ ] Record actual downtime, image digest, results, and any deviations.
- [ ] Confirm the old version can be restored or clearly document conditions preventing rollback.

## 11. Practice Exercises

### Exercise 1 — Calculating Downtime

A Deployment has four Pods. Maximum stop time for old Pods is 12 seconds, scheduling and image pull take 18 seconds, startup takes 20 seconds, readiness takes 8 seconds, and routing updates take 4 seconds. Estimate downtime using the lesson's model. If the change window only allows 45 seconds of downtime, would you choose Recreate?

**Hint:** sum the intervals assuming no overlap for a conservative estimate. Compare against the 45-second limit, then add measurement variance and a rollback buffer. Do not rely on a single test run.

### Exercise 2 — Choosing Probes

An application takes 90 seconds to load configuration and connect to the database. After opening its port, it still cannot create orders for the next 20 seconds. Define what startup, readiness, and liveness should reflect.

**Hint:** startup gives the application time to boot; readiness succeeds only when it can handle order-creation requests per serving conditions; liveness focuses on whether the process is hung, avoiding restarts solely because the database is temporarily unreachable.

### Exercise 3 — Assessing Rollback Capability

Version `v2` runs a migration changing the data type of the `amount` column. Afterward, `v2` fails and the team wants to bring `v1` back using `kubectl rollout undo`. List the conditions that must be verified before rolling back.

**Hint:** check whether `v1` can read the current schema and data; whether the migration is reversible; whether backup/restore is verified; and whether transactions written in the new format need conversion. Rolling back the Pod template does not automatically fix the schema.

### Exercise 4 — Does Recreate Guarantee Exclusivity?

The `worker` Deployment uses Recreate, but another CronJob also launches the same binary and accesses the same file share. Can you guarantee only one writer exists?

**Hint:** no. Recreate only coordinates Pods belonging to the Deployment being updated; the CronJob is a separate workload. Additional locks/leases or exclusivity coordination are needed, along with verification that the old writer has released the resource.

## Key Takeaways

- Recreate stops old Pods of a Deployment before creating new Pods when the Pod template changes.
- The period with no Ready endpoints typically creates downtime; shutdown, scheduling, startup, health check, and routing times must be accounted for.
- Recreate typically requires fewer parallel-running resources, but requires capacity to launch the new version after the old version terminates.
- Readiness, startup probes, and graceful shutdown make transitions predictable; they do not eliminate Recreate downtime.
- Recreate is not a distributed lock and does not control workloads outside the Deployment being updated.
- `kubectl rollout undo` can revert the Pod template to an old revision, but does not undo data changes; a Recreate rollback can also cause additional downtime.
- Choose Recreate only when downtime is acceptable, recovery time has been measured, and clear data handling and rollback plans are in place.
