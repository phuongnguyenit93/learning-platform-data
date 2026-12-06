# Evaluating Pros, Limitations, and Data Risks of Recreate

## 1. What Is Recreate?

**Recreate** is a deployment strategy that replaces the entire current Pod group with a Pod group of the new version. For a Kubernetes Deployment, when the Pod template changes and the strategy is set to Recreate, the Deployment controller deletes Pods of the old ReplicaSet before creating Pods for the new ReplicaSet. During the transition, the service may have no Ready Pods to receive requests.

Basic flow:

~~~mermaid
flowchart TD
    A[Version v1 serving] --> B[Stop accepting new requests]
    B --> C[Drain and terminate v1 Pods]
    C --> D[No Ready endpoints remain]
    D --> E[Create v2 Pods]
    E --> F[Startup and readiness checks]
    F --> G{Are v2 Pods ready?}
    G -- Not yet --> H[Keep traffic closed and handle errors]
    H --> F
    G -- Yes --> I[Service adds v2 endpoints to serve]
    I --> J[Verify smoke tests and telemetry]
~~~

The key point is that Recreate creates an **intentional outage window** to prevent two versions belonging to the same Deployment from serving concurrently during an update. It is not a gradual traffic-shifting mechanism. When the old group stops and the new group is not yet Ready, the Service usually has no corresponding backend endpoints and users may see 503 errors, timeouts, or a maintenance page.

Recreate is a strategy type of Kubernetes Deployment. Do not assume that StatefulSet, DaemonSet, or every cloud service supports a configuration field with the exact same name and semantics. On other platforms, an equivalent stop-and-start model can be implemented by stopping the old group, creating the new group, and opening traffic after verification.

## 2. How Does Recreate Work on Kubernetes?

### 2.1. Deployment Behavior

Deployment has two common strategies: RollingUpdate and Recreate. With Recreate:

- When the Pod template changes, the controller terminates old Pods belonging to the Deployment first.
- Only after old Pods are deleted does the controller create Pods using the new template.
- There is no rollout phase where the controller actively maintains two ReplicaSets with partial Pod counts for gradual transition like Rolling Update.
- Old Pods may require time to terminate per the termination grace period; new Pods still need scheduling, image pulling, startup, and passing readiness probes.
- The Service selector usually stays unchanged; during the period with no Ready endpoints, requests have no application backend to process them.

`maxSurge` and `maxUnavailable` belong to the RollingUpdate strategy and do not give Recreate the ability to retain old Pods while creating new ones. Nor does a PodDisruptionBudget turn Recreate into a zero-downtime deployment: PDB mainly governs voluntary eviction requests, whereas rollouts are managed by the Deployment controller per the Deployment strategy. Therefore, account for the zero-endpoint interval in maintenance planning.

Recreate does not mean every process stops within the same millisecond. Pods may need to drain in-flight requests, run `preStop` hooks, and terminate processes. Thus, outage duration depends on old Pod termination time, new Pod provisioning capability, and health check times.

### 2.2. Sample Deployment Manifest

The manifest below illustrates an `orders` service with three replicas. Image names, ConfigMaps, Secrets, and health endpoints are examples and must be replaced with real resources.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: prod
spec:
  replicas: 3
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 300
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
        app-version: v2
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders
          image: registry.example.com/orders:2.0.0
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-config-v2
            - secretRef:
                name: orders-secret-v2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
~~~

The Service must select the right application label. The `app-version` label can be used to observe versions, while the example Service selector still selects `app=orders`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: prod
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

During Recreate, the Service object still exists but may have no Ready endpoints. Check EndpointSlice to confirm actual state; do not infer the application is serving merely because the Service object exists.

### 2.3. Monitoring the Rollout

The following commands inspect status in the `prod` namespace:

~~~bash
kubectl -n prod apply -f deployment.yaml
kubectl -n prod rollout status deployment/orders --timeout=5m
kubectl -n prod rollout history deployment/orders
kubectl -n prod get deployment orders
kubectl -n prod get replicasets -l app=orders
kubectl -n prod get pods -l app=orders -o wide
kubectl -n prod get endpointslice -l kubernetes.io/service-name=orders
kubectl -n prod describe deployment orders
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

If new Pods fail to come up, inspect Pod events, image pull, scheduling, Secrets/ConfigMaps, runtime permissions, networking, probes, and application logs. Running status does not prove a Pod is ready for requests; check the Ready condition and Service endpoints.

## 3. Pros of Recreate

### 3.1. Easy-to-Understand Operations

The version replacement workflow has a clear order: stop the old group, initialize the new group, verify, and open serving. For small systems or environments with maintenance windows, this sequence is easy to explain, document, and rehearse. Operators do not need to orchestrate multi-step traffic weight increases across Pod groups inside the same Deployment.

### 3.2. Avoids Two Versions of the Same Deployment Serving Simultaneously

Rolling Update can leave v1 and v2 Pods serving requests concurrently for a period. Recreate eliminates the overlap managed by that Deployment itself. This helps when the application does not support running two versions concurrently, such as:

- Two versions sharing a local data directory with incompatible formats.
- An application holding in-memory state without cross-version synchronization.
- An exclusive process needing a lock or allowing only one instance to run a task at a time.
- Internal protocol changes preventing v1 and v2 from serving the same endpoint together.

However, accurately define the scope of overlap elimination. Recreate controls only Pods belonging to the Deployment being updated. Another consumer, cron job, another service, old client, or workload in another cluster can still interact with the database and APIs during the same time.

### 3.3. Reduces Need to Run Two Application Groups in Parallel

Because it does not keep old and new Pod groups alive simultaneously, Recreate generally requires fewer additional application resources than Blue-Green and fewer than Rolling Update with `maxSurge`. Once old Pods terminate, their resources are freed for the new group.

This is useful when clusters have CPU/memory constraints or cloud quotas insufficient for two full groups. Still, sufficient resources must exist to create and run the new group; stopping old Pods does not fix node shortages, IP exhaustion, quota limits, or Pods failing scheduling constraints.

### 3.4. Suitable for Services Tolerating Downtime

Recreate can suit:

- Development, test, sandbox, or demo environments.
- Internal services with an agreed maintenance window.
- Workers that can pause if queues retain work and consumers restart safely.
- Simple applications without continuous-availability requirements and with short startup/verification workflows.
- Changes where running old and new versions concurrently poses major risks while downtime is acceptable.

Do not choose Recreate solely for configuration simplicity. Weigh downtime costs, recoverability, and user impact against the resource costs of other strategies.

## 4. Limitations and Operational Costs

### 4.1. Downtime Is a Characteristic of the Strategy

Between when the old group stops and the new group becomes Ready, the service may process no requests. Outage duration can be estimated as:

[
T_{down} approx T_{stop} + T_{schedule/pull} + T_{startup} + T_{ready} + T_{route}
]

Where:

- (T_{stop}): time to drain requests, run `preStop`, and terminate old Pods.
- (T_{schedule/pull}): time for the scheduler to find suitable nodes and nodes to pull images.
- (T_{startup}): time for the process and dependency clients to start.
- (T_{ready}): time for readiness checks and necessary warm-up.
- (T_{route}): time for endpoints/gateways/load balancers to recognize new backends.

This is a stage-based estimation model; some activities may overlap. Measure using data from prior releases rather than promising a fixed number. If maximum allowed downtime is lower than actual startup and verification time, Recreate does not meet requirements.

### 4.2. No Standby Backend from the Deployment Itself

During the transition, the Service may have no endpoints. Users may see errors, rejected requests, or timeouts. If write requests arrive during maintenance, design one of these approaches:

- Display a maintenance page or controlled retryable response.
- Enqueue requests into a durable queue at a layer independent of the stopped app.
- Temporarily lock write operations while allowing reads from another system if the architecture supports it.
- Use a gateway to serve maintenance notices and rate-limit retries to avoid a traffic surge upon reopening.

Do not let clients retry aggressively without bounds. When the service comes back online, a retry storm can overload the database or newly started application.

### 4.3. Lower Resource Needs, Not Zero

Recreate reduces overlap between two application groups, yet other resources still need headroom:

- CPU/memory to run enough new replicas and sidecars.
- Node capacity, Pod IPs, volume attachments, storage, and quotas to create Pods.
- Database, queue, cache, and external service connections when new Pods boot concurrently.
- Resources for migrations, cache warm-up, background jobs, and post-deploy sync tasks.

If all new Pods start at once, the database may experience a connection burst. Control pool sizes, startup concurrency, retry/backoff, and warm-up duration.

### 4.4. Rollback Also Causes Additional Downtime

If v2 fails to work, reverting to v1 via Recreate means stopping the v2 group, then creating the v1 group and waiting for readiness. During this interval, the service remains interrupted. Therefore, establish rollback duration, old artifacts, old configurations, and data compatibility conditions upfront.

Kubernetes stores Pod template revision history in the Deployment if revision history is retained, but history is not a backup of the database or external configuration. If a migration broke v1's ability to run, a workload rollback command is insufficient to restore the system.

## 5. Data Risks: What Recreate Does Not Solve

### 5.1. Stopping Pods Does Not Revert Data to Old State

Pods are application processes; databases, object storage, queues, and external services have independent lifecycles. When v1 stops, data written by v1 remains. When v2 starts, it can read or mutate that data. If v2 writes a new format, v1 may fail to understand the data upon rollback.

Example: v2 adds an order status `DELIVERY_SCHEDULED`. While v2 runs, some orders are recorded with that new status. If reverting to v1 where old code only accepts `NEW`, `PAID`, and `SHIPPED`, v1 may fail when reading those orders. Not having v1 and v2 Pods running concurrently does not eliminate data compatibility issues over time.

### 5.2. Schema Migrations May Be Irreversible

High-risk changes include:

- Dropping or directly renaming columns/tables when the old application might still need them.
- Changing data types in ways that lose information or truncate values.
- Adding `NOT NULL`/constraints when existing data does not satisfy them.
- Converting enums or states the previous version does not understand.
- Merging/splitting tables and changing keys so old code cannot query them.
- Large backfills causing locks, high load, or full storage.

A migration statement succeeding does not prove data correctness. Check row counts, null counts, uniqueness, foreign keys, out-of-range values, monetary totals, or appropriate business invariants.

### 5.3. External Side Effects Persist

The application may have sent emails, called payment gateways, emitted events, created invoices, or pushed data to external systems. Stopping Pods does not revoke those side effects. If redeploying or rolling back and rerunning tasks, idempotency keys, deduplication, and reconciliation are needed to prevent duplicate processing.

For queues:

- Stop consumers cleanly and wait for in-flight messages to finish or return to the queue.
- Do not commit offsets/ACK before durable processing succeeds.
- Verify whether messages emitted by v2 are compatible with v1 consumers.
- Check backlog and processing throughput after restarting.

For periodic workers, prevent two job runs concurrently, handle locks, and verify checkpoint state so work is neither skipped nor duplicated.

### 5.4. Persistent Volumes Do Not Replace Backups

A PersistentVolume can preserve data across Pod lifecycles if configured and used properly. However:

- Data on ephemeral storage or container filesystems can be lost when Pods are replaced.
- A PVC/PV may survive while its data is still corrupted by a bad migration or buggy application writes.
- Snapshots must be checked for database-level consistency and restore capability.
- Backups need defined timestamps, retention, access permissions, encryption, and accountable owners.

Before risky changes, define RPO (maximum acceptable data loss) and RTO (target recovery time). Rehearse restores or point-in-time recovery in an appropriate environment; do not wait for a production outage to test your first backup.

## 6. Safe Recreate Deployment Workflow

### 6.1. Before Stopping the Old Version

1. **Lock release details:** record image digest, build ID, config revision, namespace/cluster, migration revision, and accountable owner.
2. **Confirm downtime window:** communicate schedule, affected services, maintenance page, dependent parties, and incident channel.
3. **Check permissions:** verify deployer has permission to update Deployment; v2 runtime identity can read Secrets and reach dependencies.
4. **Check capacity:** confirm sufficient CPU/memory requests, suitable nodes, quotas, Pod IPs, volumes, and connection budgets.
5. **Check artifacts/configs:** image is pullable; ConfigMap/Secret match the right revision; endpoints, certificates, and feature flags are valid.
6. **Check data:** assess migrations, backup/restore, data compatibility, queues, jobs, and side effects.
7. **Check rollback:** ensure old image/config remain available; decide rollback vs. roll forward if schema changed.
8. **Rehearse health gates:** readiness, smoke tests, and dashboards work before starting the release window.

### 6.2. Close Traffic and Terminate Old Application

Before stopping:

- Switch gateway to maintenance page or block new write requests as planned.
- Stop pulling new messages if workers must be drained.
- Wait for in-flight requests to complete within the time limit.
- Flush necessary data/telemetry and close connections safely.
- Confirm no exclusive jobs or transactions remain running.

Graceful shutdown must be designed in the application. `preStop` hooks can help coordinate draining, but do not replace the application handling `SIGTERM` and completing requests. If processing exceeds the termination grace period, the process may be killed mid-flight.

### 6.3. Migrations and Data Checks

Run migrations in a controlled step, typically via a pipeline or dedicated Job with an appropriately privileged identity. Avoid having all replicas run migrations concurrently at startup. If migrations require locks, use safe locking with timeouts; verify schema version after running.

If migrations are not backward-compatible, explicitly recognize that code rollback may no longer be viable. In that case, a verified restore procedure or roll-forward plan must exist. Do not delete backups or old data until the verification window finishes.

### 6.4. Starting the New Version

1. Apply the Pod template with the approved image digest and config revision.
2. Monitor scheduling, image pull, startup probe, and readiness probe.
3. Confirm enough replicas are Ready and the Service has new endpoints.
4. Run smoke tests through the actual access path, checking both safe reads and writes.
5. Observe logs, error rate, latency, database, queues, and business metrics.
6. Reopen traffic or disable the maintenance page only when health gates pass.

### 6.5. Monitoring After Opening Service

In the initial phase, observe:

- Desired/available/ready replica counts and restart counts.
- HTTP 5xx, timeouts, p95/p99 latency, and request success rate.
- Business success rate, duplicate transactions, failed records, or violated invariants.
- Database connections, locks, slow queries, replication lag, and migration progress.
- Queue lag, dead-letter queues, retries, job checkpoints, and integration errors.
- CPU/memory, throttling, OOMKilled, cache hit rate, and warm-up time.

A rollout reporting success only confirms the controller met progress conditions; the operations team must still verify business logic and data correctness.

## 7. Rollback and Data Recovery

### 7.1. Deployment Rollback

View history and revert to the previous Pod template:

~~~bash
kubectl -n prod rollout history deployment/orders
kubectl -n prod rollout history deployment/orders --revision=2
kubectl -n prod rollout undo deployment/orders
kubectl -n prod rollout status deployment/orders --timeout=5m
~~~

If a specific revision is needed, verify that revision first before specifying it via `--to-revision`. The `undo` command creates a new rollout change; with Recreate, the current Pod group is stopped before the old revision's Pod group is recreated. Thus rollback still incurs downtime.

In GitOps environments, changes must be reflected in the desired-state source; running imperative commands directly while Git still describes v2 may cause the controller to revert the system back to v2.

### 7.2. Application Rollback Is Not Data Rollback

Distinguish three actions:

| Action | What It Restores | What It Does Not Automatically Restore |
| --- | --- | --- |
| Deployment rollback | Application Pod template/image | Schemas, records, queues, events, and side effects |
| Configuration rollback | ConfigMap/Secret/feature flags by revision | Written data and revoked external credentials |
| Database restore | Database state per backup/PITR | Emails, payments, messages, or changes in external systems; newer data after restore point may be lost |

If data written by v2 is valid yet unparseable by v1, releasing a forward fix may be better than restoring an old image. If a restore is unavoidable, evaluate RPO, data created after the restore point, and reconciliation workflows with external systems.

### 7.3. Deciding Rollback vs. Roll Forward

| Situation | Typically Appropriate Action |
| --- | --- |
| v2 fails before writing new data; schema still compatible with v1 | Deployment rollback to v1 is possible |
| v2 config is wrong, and both v1/v2 code support old revision | Restore configuration or turn off feature flag, then re-verify |
| v2 already wrote new values v1 cannot understand | Stop v2 traffic; assess data and prioritize forward fix or controlled data conversion |
| Migration destroyed data or dropped structures needed by v1 | Needs RPO-assessed restore or roll forward; Deployment undo is insufficient |
| External side effects occurred | Reconcile, compensate, or run idempotent jobs; deleting Pods alone cannot reverse impact |

### 7.4. Expand–Migrate–Contract Remains Valuable

Even when Recreate avoids running v1/v2 concurrently within one Deployment, Expand–Migrate–Contract still lowers risk:

- **Expand:** add new structures without breaking old data and dependents.
- **Migrate:** convert/backfill data in batches, repeatable with invariant checks.
- **Contract:** remove old columns, APIs, or formats once no clients, jobs, consumers, or rollback paths depend on them.

If the system genuinely has a maintenance window and all consumers are stopped, bolder changes can run inside that window. However, understand impacts, backups, and recovery paths; Recreate does not magically make destructive migrations safe.

## 8. Comparing Recreate with Other Strategies

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Downtime | Has an outage window during group replacement | Can be very low with sufficient replicas and readiness | Usually very low upon successful route switch | Usually very low during gradual traffic shift |
| Application resources | Usually lower because two groups aren't kept together | Needs headroom per `maxSurge` | High, often nearly two full groups | Needs canary group plus capacity for stable |
| Two versions serving traffic concurrently | Not actively maintained in the same Deployment | Can happen | Can coexist, though route selects one group | Intentionally splits traffic between two groups |
| Orchestration complexity | Low | Moderate | Higher due to managing two environments and routing | Higher due to weighted routing and signal analysis |
| Data compatibility risk | Still exists across time, other clients/workers, and rollback | High while old/new Pods coexist | Two groups may share data | Canary may write data affecting the entire system |
| Rollback | Stop v2 then start v1; more downtime | Roll out previous revision | Switch route back to old group if still ready | Shift weight back to stable if data permits |
| Best fit | Services accepting downtime or unable to run parallel versions | Mixed-compatible services needing continuous updates | Services needing full new-group validation before cutover | Services needing impact measurement on a traffic slice |

Recreate is simple and avoids overlap, trading off against downtime. If SLOs demand continuous availability, evaluate Rolling Update, Blue-Green, or Canary alongside data compatibility and resources. If Recreate is forced because the application cannot run two versions, turn downtime into a controlled maintenance window with a clear request-handling plan.

## 9. When Should and Shouldn't You Choose Recreate?

**Consider Recreate when:**

- Downtime is accepted and a clear maintenance window exists.
- The service is small, internal, or outside continuous transactional flows.
- The application cannot run two versions simultaneously due to state or exclusive resources.
- Cluster/cloud lacks resources for two application groups and adding capacity is uneconomical.
- Stop, migration, startup, verification, and recovery workflows have been rehearsed.

**Do not choose Recreate when:**

- The service has an SLO requiring near-zero downtime or continuous transaction processing.
- Downtime causes revenue loss, dropped requests, or customer SLA breaches.
- The application starts slowly, needs heavy warm-up, or depends on fragile services.
- Verified backups/restores are lacking or new data is incompatible with the old version.
- Queues, cron jobs, or consumers cannot be safely stopped/drained.
- No maintenance page, retry/queue mechanism, or on-call staff exist during the deploy window.

## 10. Practice Lab: Releasing `orders` v1 to v2 with Recreate

**Context:** The `orders` service runs three replicas on Kubernetes. v2 changes order-processing logic and requires a new data column. Learners must assess downtime, stop the workload cleanly, deploy the new version, verify data, and rehearse rollback.

### Part A – Pre-Deployment Assessment

1. Record image digests and config revisions of v1/v2.
2. Identify SLO, maximum downtime limit, and maintenance window.
3. Inspect Service, Deployment, endpoint health, database, queues, and related jobs.
4. Calculate Pod stop, image pull, startup, and readiness times from test deployments.
5. Determine whether migrations are v1-compatible; prepare backup/PITR and restore/roll-forward plans.

**Outputs to record:** justification for choosing Recreate, projected downtime, approver, affected dependencies, and NO-GO criteria.

### Part B – Stop and Startup Rehearsal

1. Deploy Recreate in a lab namespace.
2. Enable the maintenance page or block new write requests.
3. Monitor v1 Pod termination, grace period, and Ready endpoint count.
4. Deploy the v2 image with matching ConfigMap/Secret revisions.
5. Monitor scheduling, image pull, startup/readiness, and new endpoints.
6. Run safe read/write smoke tests before opening traffic.

**Outputs to record:** start timestamp, timestamp when no endpoints remain, v2 Ready timestamp, traffic-open timestamp, and total measured downtime.

### Part C – Data and Side-Effect Verification

1. Verify schema revision after migration.
2. Compare row counts, order statuses, null counts, and business invariants.
3. Check queue lag, failed messages, incomplete tasks, and job checkpoints.
4. Verify idempotency to avoid duplicate orders on client retries.
5. Confirm whether data written by v2 can be read by v1 or requires rolling forward.

### Part D – Failure and Recovery Rehearsal

1. In the lab environment, simulate v2 failing readiness or smoke tests.
2. Keep traffic closed and gather events/logs/metrics.
3. Test rolling back the Deployment to revision v1.
4. Measure rollback downtime and check whether v1 can read the current schema/data.
5. If data is incompatible, describe the roll-forward or restore plan and potential data loss per RPO.

**Completion criteria:** learners can explain why Recreate causes downtime; estimate outage duration; demonstrate draining, health checks, and traffic reopening; distinguish application rollback from data recovery; and make a reasoned decision between rollback and roll forward.

## 11. Pre-, During-, and Post-Release Recreate Checklist

### Pre-Release

- [ ] SLO and downtime approved; maintenance window and notifications prepared.
- [ ] Cluster/namespace, image digest, ConfigMap/Secret, and identity confirmed.
- [ ] Quotas, node capacity, Pod IPs, volumes, and dependency capacity checked.
- [ ] Maintenance page, blocking new requests, retries, and queue handling planned.
- [ ] Request draining, SIGTERM handling, and termination grace period planned.
- [ ] Migrations assessed; backup/restore and RPO/RTO clarified.
- [ ] Old image/config ready; rollback/roll-forward rehearsed.

### During Release

- [ ] Close traffic or switch to maintenance as planned.
- [ ] Stop consumers/jobs and drain requests properly.
- [ ] Confirm old Pods terminated and migrations completed.
- [ ] Monitor scheduling, image pull, startup, readiness, and endpoints.
- [ ] Run smoke tests before opening traffic.

### Post-Release

- [ ] Desired replicas Ready and Service has accurate endpoints.
- [ ] Live requests succeed; latency and error rate meet SLO.
- [ ] Data, queues, jobs, and side effects reconciled.
- [ ] Dashboards/logs/traces tagged with exact release version and config revision.
- [ ] Record actual downtime, encountered errors, and lessons for the next deployment.

**Takeaway:** Recreate replaces an entire Pod group in a simple sequence and prevents two versions of the same Deployment from serving together. In exchange, the service experiences an outage window and rollback also requires restarting the old group. Most importantly, stopping Pods does not undo written data, schema migrations, or external side effects. Choose Recreate only when downtime is acceptable, data has protective guardrails, and recovery procedures have been verified.
