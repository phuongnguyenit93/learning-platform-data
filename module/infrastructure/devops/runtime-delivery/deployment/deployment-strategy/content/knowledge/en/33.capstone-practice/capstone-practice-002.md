# Executing Recreate with a Maintenance Window and Verifying Downtime Duration

## 1. Capstone Objectives

This capstone simulates a production service upgrade using the **Recreate** strategy within an announced maintenance window. Learners plan downtime, prepare the release and data, place the service into maintenance mode, stop all old workloads, start the new version, verify health, and reopen traffic.

The exercise focuses on Recreate with a Kubernetes Deployment and extends the equivalent procedure to VMs/cloud server groups. Learners must prove actual disruption duration using timestamps and evidence, compare it against the downtime budget, handle window overruns, and rehearse rollback.

After this capstone, learners can:

- Explain why Recreate creates a gap between stopping the old workload and starting the new workload.
- Distinguish application downtime, single-instance downtime, and maintenance window duration.
- Build a timeline, downtime budget, buffer, and go/no-go criteria.
- Prepare artifacts, configurations, database, backups, traffic routing, and the rollback target.
- Execute Recreate in the proper sequence on Kubernetes or VMs/cloud.
- Verify startup, readiness, dependencies, synthetic transactions, and business flows.
- Record actual downtime, causes of variance, and improvement actions.
- Explain trade-offs among Recreate, Rolling Update, Blue-Green, and Canary.

## 2. Exercise Context

An Orders API service runs on Kubernetes, receives traffic via an Ingress/Load Balancer, and writes data to a shared database.

| Attribute | Simulated Value |
| --- | --- |
| Service | orders-api |
| Namespace | production |
| Current version | v2.7.4 |
| Target version | v2.8.0 |
| Old artifact | image digest sha256:old... |
| New artifact | image digest sha256:new... |
| Replicas | 3 |
| Database | Shared PostgreSQL |
| Traffic | HTTP API via Ingress/Load Balancer |
| Background work | Queue consumer processing OrderCreated |
| Maintenance window | 30 minutes |
| Downtime objective | No more than 20 minutes |
| Rollback target | v2.7.4 and previous config revision |

Values are simulated data. In a real environment, replace them with the service's measured release ID, image digests, capacity, SLOs, and migration duration.

**Scenario:** release v2.8.0 upgrades the runtime and modifies several Orders queries. Operations selects Recreate because planned downtime is acceptable, they want to replace all instances with the same image/configuration revision simultaneously, and there is no need to maintain two application pools concurrently. The maintenance window is announced in advance.

## 3. How Does Recreate Work?

Recreate is a strategy that replaces the entire old workload with the new workload. With a Kubernetes Deployment, when the Pod template changes and the strategy is Recreate, the Deployment controller terminates old Pods before creating new Pods for the new ReplicaSet.

~~~mermaid
flowchart TD
    A[Service v2.7.4 serving] --> B[Put endpoint into maintenance]
    B --> C[Drain requests and stop background work]
    C --> D[Terminate all old Pods]
    D --> E[Gap: no Pods serving]
    E --> F[Create v2.8.0 Pods]
    F --> G[Startup and readiness checks]
    G --> H[Synthetic and business smoke tests]
    H --> I[Restore endpoint]
    I --> J[Service v2.8.0 serving]
~~~

Key points:

- Old Pods of the Deployment are terminated before new Pods are created.
- There is no overlap phase between two ReplicaSets of that Deployment as in Rolling Update.
- During the transition, the Deployment may have no Pods ready to serve.
- Startup time, migrations, readiness, and routing all contribute to downtime.
- Rolling back with Recreate also requires stopping the new workload before recreating the old workload, which can introduce an additional disruption window.

Recreate does not automatically put the entire system into maintenance. It only controls the lifecycle of the workload belonging to that Deployment. Ingress, database, queues, scheduled jobs, and other services may continue running unless coordinated separately.

### 3.1. How Recreate Differs from RollingUpdate on Kubernetes

Configuration example:

~~~yaml
spec:
  strategy:
    type: Recreate
~~~

With Recreate, do not configure `maxSurge` or `maxUnavailable`; those parameters belong to RollingUpdate. Do not assume the Deployment will keep some old Pods serving while new Pods start up.

Recreate applies to Kubernetes Deployments. StatefulSets have their own update strategies; do not convert a StatefulSet to a Recreate Deployment or infer identical behavior.

### 3.2. Recreate Does Not Always Mean Whole-System Downtime

If the system has another independent service, a static maintenance page, a failover region, or a standby endpoint, users may still receive a controlled response. Even so, the replaced Orders API functionality still experiences an interval where business operations cannot execute.

In this capstone, business downtime is measured from when the endpoint stops accepting business requests until the first valid business request is served again. Smoke tests and business verification are recorded as separate milestones so the moment traffic resumes is not confused with the moment the release is verified.

## 4. Quick Comparison of the Four Deployment Strategies

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Replacement method | Stop entire old version, then create new version | Replace instances in batches | Create new pool in parallel, then shift traffic | Route part of traffic to candidate, then ramp up |
| Downtime | Has a disruption gap if no standby serving path exists | Usually low if capacity/readiness suffice | Can be near-zero with clean cutover | Usually no need to stop all traffic |
| Overlap resources | Low | Low to moderate | High, often requiring two pools | Scales with candidate size |
| Version coexistence | No within the same Deployment during replacement | Yes | Yes | Yes |
| Observation before full exposure | Limited; mainly pre-open endpoint tests | Observe during rollout | Test Green before cutover | Observe candidate under real traffic |
| Rollback | Recreate old version; often incurs downtime again | Roll back in batches | Switch traffic back to old pool if still ready | Set candidate traffic to 0 |
| Primary risks | Extended downtime, startup/migration failure | Version skew and capacity during rollout | Data/session incompatibility and overlap cost | Unrepresentative sample or missing gate signals |

Recreate is suitable when downtime can be scheduled and the cost of running two versions in parallel is unjustified. Never choose Recreate solely for simple configuration; you must prove the maintenance window is long enough and have a data recovery plan.

## 5. Defining Downtime and the Downtime Budget

### 5.1. Selecting Measurement Milestones Before Deployment

To compare plan against actuals, standardize these milestones:

- **T_last_good:** timestamp when the last business request was served successfully before maintenance.
- **T_maintenance_on:** timestamp when the endpoint starts returning a maintenance response or rejecting business requests.
- **T_new_ready:** timestamp when the new workload reaches readiness.
- **T_route_open:** timestamp when the endpoint resumes accepting business traffic.
- **T_first_good:** timestamp of the first successful business request after release.
- **T_verified:** timestamp when smoke tests and business verification complete.

In this capstone, user-perceived downtime is calculated from `T_maintenance_on` to `T_first_good`. The duration from maintenance start to `T_verified` is also recorded separately because an endpoint may reopen before verification completes.

If the service's SLI defines availability differently, use that exact SLI for reporting. Do not change definitions after seeing actual results.

### 5.2. Estimation Formula

If stages run sequentially:

```text
Planned downtime =
    traffic drain / maintenance activation
  + old workload shutdown
  + database migration (if inside downtime)
  + new workload provision and startup
  + readiness and dependency checks
  + route registration / traffic reopen
  + first successful business request
```

If some stages run in parallel, downtime depends on the critical path: take the total duration of the longest dependency chain rather than mechanically summing all durations.

**Downtime budget** is the maximum acceptable disruption. **Maintenance window** is the scheduled timeframe, which may include pre-checks, downtime, verification, and buffer. The two values are not identical.

### 5.3. Example Downtime Budget

| Stage | Estimated Duration | Counted in Downtime? |
| --- | ---: | --- |
| Enable maintenance and drain traffic | 2 minutes | Yes |
| Stop queue consumers and old workload | 1 minute | Yes |
| Rehearsed migration | 4 minutes | Yes |
| Create new Pods, pull image, startup | 5 minutes | Yes |
| Readiness and dependency checks | 2 minutes | Yes |
| Register endpoints and reopen traffic | 1 minute | Yes |
| Synthetic/business smoke test | 2 minutes | After route opens; still part of recovery verification |
| Operational buffer | 5 minutes | Not expected execution time |

Estimated downtime to the first successful request is around 15 minutes. Including verification completion, it is around 17 minutes. Against a 20-minute objective, there are 3 minutes of reserve in the downtime budget and a 5-minute buffer in the 30-minute maintenance window.

Do not substitute sample table values for measurements. Measure image pull, startup, migration, drain, and health checks in a production-equivalent environment.

## 6. Go/No-Go Criteria and Stop Conditions

Before opening the maintenance window, clearly define:

**Go when:**

- Change is approved for the right service, environment, and artifact digest.
- Rollback target and old image/config remain available.
- Backup/snapshot or data recovery plan is verified.
- Migration has been dry-run on representative data and fits within budget.
- Cloud quotas, node capacity, image registry, and dependencies are ready.
- Health checks, synthetic tests, and the maintenance route have been tested.
- Coordinator, executor, and verifier roles are assigned.

**No-go or halt promotion when:**

- Artifact digest does not match approval.
- Backup is incomplete or lacks restore proof.
- Migration duration exceeds budget or introduces dangerous locks.
- Database/dependency is in a degraded state.
- Image pull or startup on staging exceeded expected duration.
- Post-migration rollback path is undefined.
- Remaining maintenance window is insufficient for recovery and verification.

Once the old workload is stopped, deciding to proceed or roll back must depend on data compatibility and remaining time. Never reopen traffic just to beat the end of the maintenance window if business smoke tests have not passed.

## 7. Pre-Maintenance Window Preparation

### 7.1. Locking Down Release Identity

Record:

- Service, namespace, cluster/account, region, and owner.
- Source commit SHA.
- Image tag and immutable digest.
- Config/Helm values revision.
- Database migration version.
- Secret reference/version (do not record secret values).
- Release ID and deployment ID.
- Current version and rollback target.

Do not record only a tag like `latest`; tags can point to a different image later.

### 7.2. Verifying Artifacts and Configuration

- Verify the image digest exists in the registry.
- Check signature/provenance if used by the organization.
- Confirm runtime, ports, probes, and resource requests/limits.
- Check env vars, config maps, and secret references.
- Check service account, RBAC, network policies, and certificates.
- Verify startup does not rely on manual steps outside the runbook.

### 7.3. Checking Database and Data

- Determine whether the migration is additive, compatible, or destructive.
- Measure migration duration on near-production data volume.
- Inspect locks, transaction duration, index builds, and replication lag.
- Confirm old code can run against the post-migration schema if rollback is needed.
- Identify backup/snapshot, timestamp, retention, and who is authorized to restore.
- Prepare data reconciliation if non-rollbackable operations exist.

Recreate does not make migrations safe on its own. If a migration drops columns or changes semantics, the old binary may fail after rollback. Prefer expand-contract: add new structures, deploy compatible code, backfill, and contract only after the rollback window closes.

### 7.4. Checking Queues and Background Jobs

Identify which producers, consumers, schedulers, and cron jobs may run while the API is stopped:

- Pause consumers using a safe mechanism.
- Do not purge queues to reduce backlog.
- Confirm received/in-flight messages finish or retry properly.
- Ensure duplicate schedulers/workers do not run unexpectedly.
- Record backlog, oldest message age, and checkpoints before stopping.
- Have a plan to resume and drain backlog after release.

If the API stops while producers still emit events, ensure events are durably stored and consumers will process them once the service is ready.

## 8. Preparing Maintenance Mode and Traffic Drain

### 8.1. Announcement and Maintenance Response

Announce start/end times, affected services, alternative functionality, and update channels. On the ingress/load balancer, return a maintenance page or appropriate HTTP status code rather than letting clients hit repeated connection resets.

Distinguish between:

- Public endpoints returning a maintenance response.
- Internal health endpoints remaining accessible for operators to inspect status.
- Monitoring/synthetic probes configured to understand the maintenance window, avoiding false alerts while still detecting unexpected failures.

### 8.2. Draining Requests and Connections

Before terminating workloads:

1. Stop accepting new requests or route them to the maintenance backend.
2. Wait for in-flight requests to complete within the drain timeout.
3. Monitor active connections, long-lived sessions, and in-flight requests.
4. Stop background schedulers/consumers per runbook.
5. Record rejected or retried requests for reconciliation.

Termination grace period helps processes shut down cleanly within the configured limit, but does not guarantee every request succeeds. Client timeouts and retry policies must also align to prevent duplicate requests.

## 9. Example Kubernetes Deployment Using Recreate

Abbreviated manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
  labels:
    app: orders-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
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
        release: v2-8-0
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: orders-api
          image: registry.example.internal/orders-api@sha256:new...
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

This is a learning example. Replace image digest, probe paths, resource sizing, and namespace with real configurations. Do not put plaintext secrets into manifests.

### 9.1. Role of Probes

- Startup probe gives the application enough time to start; during this time, liveness should not restart the container.
- Readiness probe determines whether the Pod is eligible to receive traffic via the Service.
- Liveness probe detects hung processes requiring restart.

Readiness does not replace synthetic business tests. A `/health/ready` endpoint can return 200 even when critical payment or database queries fail if the app does not check that dependency.

### 9.2. Limitations of the Manifest

A Deployment manifest does not automatically configure a maintenance page, stop producers, drain queues, back up the database, or grant approvals. These tasks must reside in the runbook/pipeline and be verified separately.

## 10. Pre-Change Kubernetes Inspection Commands

Execute in the approved cluster/context and namespace:

~~~bash
# Confirm context and namespace
kubectl config current-context
kubectl get namespace production

# Record Deployment state and rollout history
kubectl get deployment orders-api -n production -o wide
kubectl describe deployment orders-api -n production
kubectl rollout history deployment/orders-api -n production

# Inspect Pods, ReplicaSets, and running images
kubectl get pods -n production -l app=orders-api -o wide
kubectl get rs -n production -l app=orders-api
kubectl get deployment orders-api -n production -o yaml

# Inspect Service and EndpointSlice
kubectl get service orders-api -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api

# Inspect recent events
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Save outputs or references to the deployment record per policy. Do not share outputs potentially containing sensitive information in public channels.

### 10.1. Verifying the Old Release

Record replica count, Pod UIDs, image digests, config revisions, nodes/zones, and readiness. Verify all Pods belong to the old release; if drift or Pods running another image exist, stop to investigate.

### 10.2. Checking Cluster Capacity

Confirm nodes have sufficient CPU/memory to recreate 3 new Pods, the image registry is reachable, quotas are not exhausted, and the scheduler can place Pods. Recreate does not need capacity for two ReplicaSets serving concurrently, but still needs capacity to create all new Pods after old ones terminate.

## 11. Sample 30-Minute Deployment Timeline

| Relative Milestone | Action | Gate |
| --- | --- | --- |
| T-30 min | Confirm approver, incident bridge, owner, and change ID | Approval valid |
| T-20 min | Check backup, artifact, migration, capacity, and rollback target | Preflight PASS |
| T-10 min | Announce maintenance, check maintenance route and synthetic monitors | Maintenance path ready |
| T+00 | Switch ingress/LB to maintenance response | New business requests do not reach old Pods |
| T+02 | Drain requests, stop consumers/schedulers as planned | In-flight requests handled |
| T+03 | Start migration if migration falls inside the downtime window | Migration gate PASS |
| T+07 | Update Pod template with Recreate | Old Pods begin terminating |
| T+08 | Confirm no old Pods remain | No old version receiving traffic |
| T+08 to T+13 | New Pods created and starting up | Startup/Readiness PASS |
| T+13 to T+15 | Dependency and synthetic tests | Business smoke PASS |
| T+15 | Register targets and reopen traffic | Ingress/LB health PASS |
| T+15 to T+17 | Monitor SLIs, business KPIs, and queues | No regressions |
| T+17 | Close maintenance and update status | Service owner confirms |
| T+17 to T+30 | Buffer and enhanced monitoring | Do not retire rollback evidence |

Milestones are a sample plan, not a commitment. If migration or startup runs long, the coordinator must update the ETA and decide based on the downtime budget.

## 12. Executing Recreate on Kubernetes

### Step 1 – Open the Change and Lock Initial State

Record change ID, release ID, commit SHA, image digest, config revision, migration version, approver, executor, and rollback target. Confirm the maintenance window is open and no conflicting change freeze is active.

### Step 2 – Enable Maintenance Mode

Switch the public route to the maintenance backend or enable ingress/gateway maintenance mode. Verify externally that business requests receive the expected maintenance response. Keep administrative paths and internal health checks available for monitoring.

### Step 3 – Drain and Stop Background Work

Wait for in-flight requests to finish. Stop consumers/schedulers according to queue semantics. Record backlog, in-flight count, and checkpoints. Confirm no singleton jobs remain running on the old workload.

### Step 4 – Execute the Approved Migration

Run the migration job per runbook, recording migration ID and start/end times. Check locks, row counts, schema version, and replication lag. If the migration exceeds budget or throws errors, stop and assess rollback/data recovery before proceeding.

### Step 5 – Apply the New Pod Template

Update image digest/config revision in the Deployment configured with Recreate. Example:

~~~bash
kubectl apply -f deploy/orders-api.yaml
kubectl rollout status deployment/orders-api -n production --timeout=8m
~~~

The Deployment controller terminates old Pods before creating new Pods under Recreate. Watch ReplicaSets and Pods by release label; confirm old Pods have terminated and new Pods are being created.

### Step 6 – Verify Startup and Readiness

~~~bash
kubectl get deployment orders-api -n production -o wide
kubectl get pods -n production -l app=orders-api -o wide
kubectl describe pods -n production -l app=orders-api
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Confirm:

- Desired replicas equal 3.
- Updated/available replicas reach 3.
- New Pods use the exact image digest and config revision.
- Startup/readiness probes pass continuously.
- No CrashLoopBackOff, ImagePullBackOff, or OOMKilled.
- EndpointSlice reflects target readiness conditions; only targets with Ready condition are placed into normal Service traffic flow.

If new Pods are not Ready yet, do not reopen business traffic merely because the scheduled time elapsed.

### Step 7 – Run Synthetic and Business Smoke Tests

Execute controlled tests:

- GET internal health/version endpoint.
- Read a prepared test order.
- Create a synthetic order with a dedicated idempotency key in an appropriate environment.
- Check database writes/reads and emitted events.
- Check dependencies such as pricing/inventory.
- Confirm no unintended real payments, emails, or shipments are triggered.

Record request IDs, test run IDs, and results. Clean up synthetic data per test policy.

### Step 8 – Reopen Traffic

Only when health, smoke, and business gates pass:

1. Add new targets to the backend pool if not automatic.
2. Confirm load balancer health.
3. Switch routes away from the maintenance response.
4. Send a set of verification requests.
5. Monitor error rate, p95/p99, database, queues, and business KPIs.
6. Close maintenance upon service owner confirmation.

## 13. Equivalent Recreate Execution on VMs/Cloud

On VMs or server groups, Recreate is typically emulated by stopping the old instance group and creating new instances from a pinned image/template. API names and exact step order vary by platform.

General procedure:

1. Record image ID, application artifact digest, launch template revision, and config revision.
2. Switch load balancer to maintenance response or detach old backends.
3. Drain connections and stop background work.
4. Stop/terminate the old VM group as planned.
5. Run the approved migration.
6. Provision new VMs from the machine image/template revision.
7. Bootstrap, fetch secret references, register monitoring agents.
8. Wait for application health and synthetic tests.
9. Register new backends, verify target health, then reopen traffic.
10. Retain old images/artifacts and release records through the rollback window.

Do not delete old images or snapshots before the rollback window closes. If using an autoscaling group or managed instance group, check whether the controller might recreate old instances due to desired capacity or an un-updated template.

## 14. Post-Release Health Checks

Health verification should be multi-layered:

| Layer | Check | Passing Condition |
| --- | --- | --- |
| Infrastructure | Nodes/VMs, CPU, memory, disk, network | No saturation or system errors |
| Process | Container/process startup | No abnormal crashes/restarts |
| Startup | Initialization complete | Startup probe passes |
| Readiness | Capable of receiving requests | All new targets Ready |
| Dependency | DB, cache, queue, other services | Required connections and operations succeed |
| Synthetic | Representative business requests | Test flow succeeds |
| Business | Order completion, payment state, inventory consistency | No invariant violations |
| SLO | Error rate, latency, availability | Within guardrails |

Monitor for at least one bake window after reopening traffic. Recreate lacks candidate traffic observation before cutover, so smoke testing and tight monitoring immediately upon traffic return are essential.

### 14.1. Monitoring Queues After Reopening Traffic

Resume consumers in the defined order and concurrency. Watch backlog, oldest message age, retry rate, DLQ, and duplicates. Do not abruptly raise concurrency if the database just underwent migration or is still warming up.

### 14.2. Monitoring Business State

Check that newly created orders have valid states, no missing events, no duplicate side effects, and can be read by downstream consumers. HTTP 200 is not sufficient to declare a release successful.

## 15. Measuring Actual Downtime

After completion, fill in actual timestamps:

| Milestone | UTC Timestamp | Evidence |
| --- | --- | --- |
| T_last_good |  | Access log/SLI |
| T_maintenance_on |  | Ingress/LB config event |
| T_old_pods_terminated |  | Kubernetes events/audit |
| T_migration_start/end |  | Migration log |
| T_new_pods_ready |  | Deployment/Pod conditions |
| T_route_open |  | LB/Ingress event |
| T_first_good |  | Request log/synthetic |
| T_verified |  | Smoke/business test report |

Calculate:

```text
User-visible downtime = T_first_good - T_maintenance_on
Verification duration = T_verified - T_route_open
Total recovery duration = T_verified - T_maintenance_on
Budget variance = Actual downtime - Planned downtime
Window remaining = Window end - T_verified
```

If multiple regions or endpoints exist, measure each region and report both worst-case and median. Do not take Pod Ready time alone as downtime end; endpoints might not yet be routed or business flows might still fail.

### 15.1. Variance Analysis

If actuals exceed the plan, break down:

- Longer drain due to long-lived requests/connections.
- Slow migration due to locks, indexes, or large data volumes.
- Slow image pull or scheduling.
- Startup probe/readiness requiring more time.
- Unready dependencies or connection pool warm-up.
- Load balancer health check having long intervals/thresholds.
- Smoke tests or business verification detecting errors.

Do not shorten health checks or skip smoke tests just to make downtime numbers look better. Fix bottlenecks through measurement and verified changes.

## 16. Rollback When Recreate Fails

Rollback must be prepared before stopping the old workload. With Recreate, rolling back to the old image is another workload replacement: new Pods are terminated before old Pods are recreated, so additional downtime may occur.

### 16.1. Rollback Triggers

Example criteria:

- Insufficient Ready Pods before the rollback decision deadline.
- CrashLoopBackOff or startup failures exceed threshold.
- Synthetic/business tests fail.
- Error rate/latency exceed SLO guardrails.
- Database migration prevents the new code from serving safely.
- Dependencies or data integrity are impacted.

Specific thresholds must be agreed upon in the change plan.

### 16.2. Rollback Sequence

1. Keep maintenance mode enabled to prevent business requests from hitting an unstable workload.
2. Capture Pod states, logs, migration state, and database state before making further changes.
3. Verify whether post-migration schema/data remain compatible with v2.7.4.
4. If compatible, apply the old manifest pinned with the previous image/config revision.
5. Wait for Recreate to rebuild all old Pods and pass readiness.
6. Run smoke/business tests on the old version.
7. Reopen traffic once gates pass.
8. Inspect queues, events, retries, and side effects.
9. Record rollback duration and the incident/change record.

Example of reapplying a saved manifest:

~~~bash
kubectl apply -f deploy/orders-api-v2.7.4.yaml
kubectl rollout status deployment/orders-api -n production --timeout=8m
kubectl get pods -n production -l app=orders-api -o wide
~~~

`kubectl rollout undo` may be used if revision history and configuration permit, but actual image/config/migration state must still be verified. Reapplying an explicitly pinned old manifest is often easier to audit. Neither method automatically rolls back database data.

### 16.3. When Binary Rollback Is Unsafe

If the migration dropped columns or altered data semantics, old code may fail to read the new schema. In that case:

- Do not automatically run destructive down migrations.
- Consider rolling forward with a compatible patch.
- Use feature flags or adapters if possible.
- Restore from backup only after understanding RPO, data created after the backup, and the replay procedure.
- Reconcile event/payment/order side effects before reopening traffic.

Deployment rollback and data rollback are two distinct decisions.

## 17. Closing the Maintenance Window

Close maintenance only when:

- Business endpoints are working and target health is stable.
- All business smoke tests pass.
- Error rate/latency are within guardrails.
- Database migration and replication state are verified.
- Queue consumers/schedulers have resumed as planned.
- Backlog is draining or within normal bounds.
- No duplicates or data invariant violations exist.
- Rollback target and release evidence remain retained per policy.
- Service owner/incident commander confirms.

Send the maintenance completion notice, recording actual downtime, release status, and any incidents. If unmet, update the ETA and extend maintenance or trigger rollback per approved criteria.

## 18. Common Mistakes in the Recreate Capstone

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Not measuring drain time | Downtime exceeds plan | Measure active requests/connections before maintenance |
| Using image tags instead of digests | Unable to reproduce exact old version | Pin image digests and config revisions |
| Stopping API but forgetting queue consumers | Jobs hit dependencies mid-migration | Inventory and pause/resume workers |
| Running destructive migrations too early | Old code rollback becomes incompatible | Expand-contract and test old code/new schema |
| Reopening traffic as soon as Pods are Running | Requests fail before app is Ready | Startup/readiness probes and smoke tests |
| Putting all dependency checks in liveness | Restart loops on transient dependency blips | Separate startup, readiness, and liveness |
| Not retaining old artifacts/configs | Rollback cannot be recreated | Retain release bundle during rollback window |
| No tested maintenance route | Users see connection resets | Test maintenance backend before the window |
| Not checking EndpointSlice/target health | Traffic goes to unready targets | Verify routing after reopening |
| Measuring downtime up to Pod Ready | Under-reports real disruption | Measure up to first successful business request |
| Skipping verification due to window expiry | Broken release reaches production | Include buffer and go/no-go deadline |

## 19. Phased Capstone Exercises

### Phase A – Planning

1. Record release ID, old/new image digests, and config revisions.
2. Define downtime objective and maintenance window.
3. Draw the dependency graph for Orders API, database, queue, inventory, and pricing.
4. Estimate each stage in the downtime budget.
5. Define go/no-go criteria, rollback triggers, and decision makers.

**Deliverable:** change plan, downtime budget, and dependency map.

### Phase B – Preflight

1. Check image digests, configs, probes, and resource requests.
2. Check backups/snapshots and test restore in an appropriate environment.
3. Run migration rehearsal and measure duration.
4. Check cloud/Kubernetes capacity, quotas, and registry.
5. Check maintenance route, drain timeout, and queue pause/resume.
6. Finalize rollback manifest and compatibility matrix.

**Deliverable:** preflight checklist with evidence for each item.

### Phase C – Maintenance and Recreate

1. Enable maintenance response.
2. Drain requests and connections.
3. Pause background consumers/schedulers.
4. Run the approved migration.
5. Update Deployment using Recreate strategy and the new image digest.
6. Confirm old Pods terminated before new Pods became Ready.

**Deliverable:** deployment timeline and before/after resource states.

### Phase D – Verification and Traffic Reopening

1. Wait for all replicas to become Ready.
2. Verify image/config revision.
3. Run dependency, synthetic, and business smoke tests.
4. Register backends and reopen traffic.
5. Monitor SLIs/SLOs, database, queues, and business KPIs.

**Deliverable:** health report, smoke test report, and traffic reopen timestamp.

### Phase E – Rollback Rehearsal

In a lab environment, simulate candidate failing readiness or failing business smoke tests:

1. Maintain maintenance mode.
2. Check data compatibility.
3. Choose rollback or roll-forward based on schema state.
4. If rollback is safe, apply the old manifest and wait for Recreate.
5. Run smoke tests and reopen traffic.
6. Measure rollback duration and record evidence.

**Deliverable:** rollback decision record, rollback timeline, and verification.

### Phase F – Results Report

1. Calculate actual downtime and budget variance.
2. Analyze which stage took the longest.
3. Highlight differences between planned and actual timelines.
4. Record errors, root causes, and contributing factors.
5. Propose verifiable optimizations.

**Deliverable:** capstone report with timeline, metrics, evidence, and corrective actions.

## 20. Result Recording Dataset

Learners can use the following table in their report:

| Category | Fields to Record |
| --- | --- |
| Change | Change ID, approver, executor, maintenance window |
| Release | Old/new release ID, commit SHA, image digest, config revision |
| Database | Schema version, migration ID, backup/snapshot reference |
| Traffic | Maintenance start, drain complete, route open, target health |
| Kubernetes | Deployment revision, old/new ReplicaSet, Pod UIDs, readiness |
| Queue | Consumer state, backlog, oldest age, retry/DLQ |
| Verification | Startup, readiness, synthetic, business smoke results |
| Timing | T_last_good, T_maintenance_on, T_first_good, T_verified |
| Recovery | Rollback trigger, decision, target, duration, data reconciliation |
| Learning | Root cause, contributing factors, action owner, due date, verification |

Do not record secrets or sensitive payloads in the report. Use IDs/references to an access-controlled evidence system.

## 21. Evaluation Criteria

| Criterion | Points | Evidence |
| --- | ---: | --- |
| Accurately explain Recreate and differences from Rolling Update | 10 | Diagram and lifecycle description |
| Reasonable downtime budget and timeline | 15 | Formula, critical path, buffer |
| Preflight, approvals, artifacts, and backups | 15 | Checklist with evidence |
| Maintenance, drain, and stopping background work | 10 | Timeline and queue state |
| Execute Recreate in proper sequence | 15 | Old workload terminated before new workload Ready |
| Health, smoke, and business verification | 10 | Test report and metrics |
| Rollback/data compatibility | 15 | Decision record and rollback verification |
| Actual downtime report and lessons learned | 10 | Timestamps, variance, and corrective actions |

**Failing conditions:** reopening traffic while workload is not Ready; unknown artifact digest; no rollback target; potentially data-destructive migration without a recovery plan; or reporting downtime without timestamps/evidence.

## 22. End-of-Capstone Checklist

### Before Maintenance

- [ ] Change approved for the right environment and artifact digest.
- [ ] Downtime objective, maintenance window, and buffer defined.
- [ ] Old/new images, configs, and migration revisions pinned.
- [ ] Backup/restore and rollback target verified.
- [ ] Database compatibility and migration duration tested.
- [ ] Queues, schedulers, producers, and consumers have pause/resume plans.
- [ ] Capacity, quotas, registry, and dependencies checked.
- [ ] Maintenance route, health probes, and smoke tests tested.

### During Recreate

- [ ] Maintenance response enabled and verified.
- [ ] Requests/connections drained.
- [ ] Background work stopped safely.
- [ ] Migration executed as planned with logs.
- [ ] Old Pods terminated before new Pods created/Ready.
- [ ] New Pods run the exact image digest/config revision.
- [ ] Readiness, dependency, and synthetic checks passed.

### Reopening Traffic and Closing

- [ ] Load balancer/Service routes normal traffic only to healthy/Ready targets.
- [ ] Business smoke tests passed.
- [ ] Error rate, latency, database, and queues are stable.
- [ ] Consumers/schedulers resumed in a controlled manner.
- [ ] `T_first_good` and `T_verified` recorded.
- [ ] Actual downtime compared against budget.
- [ ] Rollback target/evidence retained for the rollback window.
- [ ] Change record and closing notice updated.

### After Capstone

- [ ] Timeline includes UTC timestamps, sources, and actors.
- [ ] Variance and bottleneck analysis included.
- [ ] Rollback decision/rehearsal and data compatibility evidence included.
- [ ] Corrective actions have owners, due dates, and verification.
- [ ] Lessons learned captured to decide next time between Recreate and other strategies.

**Remember:** Recreate replaces all old workloads before creating new workloads, so it requires a maintenance window with a clear downtime budget. Success is not merely new Pods Running; you must prove traffic has returned, business flows work, data is consistent, and actual disruption duration stays within the agreed objective.
