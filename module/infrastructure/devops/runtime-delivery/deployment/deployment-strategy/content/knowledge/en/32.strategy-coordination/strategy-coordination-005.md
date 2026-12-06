# Planned Recreate Strategy for Changes Without Multi-Version Support

Within the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, Recreate is the appropriate deployment strategy when the old version and new version cannot run concurrently for a period of time. This situation commonly arises with incompatible internal protocol changes, database schema changes that break the old version's ability to read/write, runtime or library upgrades involving incompatible shared state, or transitions of a component that permits only a single active version.

Recreate stops Pods of the old version before creating new Pods. In exchange, the service incurs an intentional period of interruption. Therefore, choosing Recreate must come with a downtime plan, traffic controls, stopping producers/consumers, completing or draining in-flight work, backing up and migrating data, deploying the new version, verifying health, and only then reopening traffic. If downtime cannot be accepted, reconsider the change design to support multi-version compatibility or introduce another isolation boundary.

This lesson helps learners recognize scenarios that genuinely require Recreate, distinguish compatibility constraints from operational preferences, plan measurable downtime, execute rollouts on Kubernetes, protect data and side effects, establish rollback/roll-forward criteria, and organize rehearsals prior to production execution.

## 1. Why do changes lack multi-version support?

In many rollout strategies, old and new versions coexist temporarily. This is safe only when both versions can read/write data together, communicate with each other, and handle active state.

A change lacking multi-version support can occur when:

- The new version changes a wire protocol the old version cannot parse, or vice versa.
- A database migration alters data types, renames/drops columns, or changes semantics so the old binary fails immediately on query.
- Both versions share files/state/locks with incompatible formats or algorithms.
- A runtime/native library upgrade prevents extensions or shared memory from coexisting.
- Encryption/signing format changes prevent one version from reading tokens or ciphertext created by the other.
- Only one leader/worker may execute a task type, and two active versions would produce duplicate side effects.
- Downstream devices, agents, or protocols allow only one client/server version active at a time.

For example: `orders-api:v3` stores `amount` as integer cents, whereas `v4` changes the field to decimal with new semantics and removes legacy format parsing. If `v3` keeps running after migration converts data to the new format, requests hitting old Pods may fail or write corrupted data. If `v4` runs before migration, it likewise may fail to read the current schema. When a compatibility window cannot be built, you must stop old workloads, migrate data under control, and then start new workloads.

### 1.1. Do not choose Recreate merely for simplicity

Allowing old/new coexistence generally improves availability and rollback. Before choosing Recreate, verify:

1. Can expand-contract migration allow old/new to operate together?
2. Can a new API/protocol version be added while retaining the old endpoint?
3. Can dual-read/dual-write run during a controlled phase?
4. Can the candidate be isolated to a separate database, queue, or namespace before cutover?
5. Can state be translated through a compatibility adapter?

If a safe compatible path exists, Rolling Update, Blue-Green, or Canary usually reduces downtime and cutover risk. Choose Recreate once simultaneous execution is proven impossible and downtime is accepted, measured, communicated, and rehearsed.

## 2. Identifying incompatibility and assessing impact scope

Not every schema or API change forces Recreate. Distinguish additive changes from breaking changes.

| Change | Multi-version compatible? | Typical approach |
|---|---|---|
| Add nullable column or optional field | Usually yes, if old code ignores new fields and new code handles missing data | Expand migration, gradual deploy |
| Add new endpoint/API version | Usually yes if old endpoint remains | Versioned API, route by client |
| Add enum value | Depends on whether clients handle unknown values | Check tolerant reader; may require ordered rollout |
| Rename or drop a column used by old code | Usually no without a compatibility layer | Expand-contract, or Recreate if maintaining both is impossible |
| Change data type with different semantics | Usually no if old/new read and write directly | Controlled backfill/transform; Recreate when dual-format is impossible |
| Message schema change breaking old consumers | No if new producer sends formats old consumers cannot read | Versioned topic/schema or ordered stop of producer-consumer |
| Change encryption/signing format | Possibly no if old keys/formats are dropped immediately | Overlapping key rotation or planned cutover |
| Change singleton job/leader protocol | Possibly no if concurrent runs cause split-brain/duplicates | Quiesce, fence old leader, hand over, then start new |

### 2.1. Build a compatibility matrix

Before deciding, build a matrix mapping binaries to data/protocol states:

| Binary | Current schema | Post-migration schema | Old message | New message |
|---|---|---|---|---|
| Old | Pass | Fail | Pass | Fail |
| New | Fail | Pass | Fail | Pass |

If the real matrix matches this example, old and new cannot concurrently handle post-migration data or new messages. Recreate may be necessary, yet the pause between stopping old and starting new must still be planned.

### 2.2. Identify everything that must stop

More than just the main API Deployment may need to stop. Check dependent components:

- Workers/background jobs reading or writing the same schema.
- Queue/stream consumers that could receive new messages during migration.
- CronJobs or scheduled tasks that could trigger mid-cutover.
- Admin tools, batch processes, data pipelines, and integration services.
- Replicas, read models, cache warmers, CDC connectors, or search indexers.
- Older clients/agents still sending requests using the prior protocol.

A Recreate that stops only API Pods while leaving old workers running against a new schema will still corrupt data. The stop scope must encompass every incompatible writer/reader, not only the workload named in the Deployment.

## 3. How does Recreate work on Kubernetes?

Kubernetes Deployment supports `strategy.type: Recreate`. When the Pod template changes, the Deployment controller scales old ReplicaSets down to 0 first, then scales up the new ReplicaSet. There is no intentional period where old and new Pods run concurrently as in Rolling Update.

```mermaid
flowchart TD
    A[Stable version serving] --> B[Enter maintenance / block new traffic]
    B --> C[Drain requests and stop producers / workers]
    C --> D[Scale down old ReplicaSet]
    D --> E[Confirm old processes have stopped]
    E --> F[Run backup / migration / state conversion]
    F --> G[Scale up new ReplicaSet]
    G --> H[Startup and readiness checks]
    H --> I{Health and data pass?}
    I -->|No| J[Keep traffic closed, execute rollback or roll-forward]
    I -->|Yes| K[Open traffic and monitor]
    K --> L[Complete release]
```

Recreate avoids overlapping Pods across ReplicaSet revisions within a Deployment. It does not automatically:

- Block incoming requests at the ingress/API gateway.
- Stop workers, CronJobs, or workloads outside the Deployment.
- Ensure in-flight requests finish before Pods terminate.
- Execute database migrations in the proper order.
- Back up or automatically restore data.
- Ensure external clients stop using the old protocol.
- Automatically roll back if the Deployment stalls.

These steps must be orchestrated by a runbook, pipeline, or release controller.

### 3.1. Recreate and downtime

Actual downtime is more than just new Pod startup time. It can be modeled as:

\[
T_{downtime}=T_{quiesce}+T_{terminate}+T_{migration}+T_{startup}+T_{health}+T_{route}
\]

Where:

- `T_quiesce`: stop accepting new requests/jobs and drain in-flight work.
- `T_terminate`: graceful shutdown and confirmation old processes stopped.
- `T_migration`: backup/checkpoint, schema/data transformation, and validation.
- `T_startup`: scheduling, image pull, init containers, and application startup.
- `T_health`: readiness and smoke tests.
- `T_route`: reopening traffic and ingress/gateway/DNS propagation if applicable.

This is a planning budget. Some tasks can run in parallel prior to the maintenance window, but dependent steps must preserve strict ordering. Measure p50/p95/p99 timings from rehearsals rather than summing theoretical estimates.

## 4. When is Recreate a reasonable choice?

Recreate is appropriate when all of the following hold:

- Old and new genuinely cannot run together or share state concurrently.
- No simple, safe, tested compatibility path exists.
- Downtime is acceptable under the SLO/SLA or maintenance window.
- All relevant producers/consumers/writers can be stopped.
- A clear backup, migration plan, validation, and rollback/roll-forward decision exist.
- Clients can be drained, served a maintenance response, or safely retry.
- An owner, approver, start/end times, and abort conditions are established.

Do not use Recreate if the system strictly requires zero downtime without an alternate serving mechanism, if migration cannot finish within allowed downtime, or if data cannot be recovered after a breaking migration.

## 5. Planning downtime and maintenance windows

### 5.1. Define a downtime budget

Set downtime targets based on SLOs, business calendars, and dependencies. Example:

| Phase | Example budget | Completion criteria |
|---|---:|---|
| Quiesce and drain | 2 minutes | No new requests/jobs; in-flight drops to 0 or approved threshold |
| Shutdown old workload | 1 minute | Old Pods terminated; old processes/leaders inactive |
| Backup/checkpoint | 3 minutes | Backup/snapshot or checkpoint confirmed |
| Data migration | 5 minutes | Migration exits 0 and validation passes |
| Start new workload | 2 minutes | New Pods start and startup probes pass |
| Readiness/smoke test | 2 minutes | Enough replicas Available and smoke/business checks pass |
| Reopen traffic | 1 minute | Router/gateway picks up new config and synthetic requests succeed |
| Total budget | 16 minutes | Includes buffer derived from rehearsal results |

Figures above are examples. Real migrations can take much longer; if they cannot fit within the downtime budget, optimize the migration or redesign compatibility before scheduling.

### 5.2. Notification and coordination

The maintenance plan must record:

- Affected services, endpoints, regions, and callers.
- Planned start/end times, timezone, and maintenance response.
- Suspended operations: checkout, write APIs, queue consumers, scheduled jobs.
- Coordinator, operators, database owner, and approver.
- Status communication channels and window extension criteria.
- Abort conditions, rollback/roll-forward, and escalation paths.

If clients auto-retry, configure retry budgets/backoff and idempotency to prevent a retry storm when traffic reopens. Do not let thousands of clients retry simultaneously post-maintenance.

### 5.3. Measuring actual downtime

Measure with external synthetic requests and ingress/gateway metrics. Record timestamps for:

1. Traffic blocking begins.
2. Last request successfully served by the old version.
3. Last old process stops.
4. Migration starts and finishes.
5. First new version becomes Ready/Available.
6. First successful request after traffic reopens.
7. System returns to normal SLOs.

Distinguish "a Pod is Ready" from "customers can use the service." Routes may still be in maintenance mode or propagating after Pods report Ready.

## 6. Quiescing traffic and stopping in-flight work

Before stopping the old version, prevent new work from entering and safely handle in-flight work.

### 6.1. HTTP/API

- Put the ingress/gateway into maintenance mode or return 503/maintenance responses with an appropriate `Retry-After`.
- Block new write requests prior to running migrations.
- If a read-only mode exists, identify which routes remain servable under the current schema.
- Drain active connections and in-flight requests; enforce bounded timeouts.
- Confirm load balancers no longer send requests to old Pods.
- Verify client retries/idempotency to prevent duplicates from interrupted requests.

Scaling the Deployment to 0 alone does not guarantee users receive a controlled maintenance response. Without blocking at the ingress first, requests may suffer connection resets/502s while Pods disappear.

### 6.2. Queues and background workers

- Pause producers or route messages to appropriate buffers/queues.
- Stop consumers from pulling new messages.
- Wait for in-flight messages to complete or checkpoint safely.
- Check visibility timeouts, leases, offsets, and retry state.
- Record queue depth, oldest message age, and in-flight message counts.
- Run migrations only once no old workers remain writing incompatible schemas/formats.

If producers cannot be stopped, provide buffering and safe message retention during the migration window. Never purge queues or reset offsets just to make a rollout "clean."

### 6.3. CronJobs and scheduled tasks

Suspend CronJobs or external schedulers before the migration window; verify no jobs are currently running. After the new version stabilizes, re-enable schedules and verify no runs were missed or duplicated.

## 7. Graceful shutdown and confirming old processes stopped

Kubernetes sends SIGTERM to containers upon Pod termination and waits `terminationGracePeriodSeconds` before sending SIGKILL if processes have not exited. A `preStop` hook can initiate draining, though hook execution time counts against the grace period.

Example configuration:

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
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        version: v4
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/orders-api:v4.0.0
          ports:
            - name: http
              containerPort: 8080
          lifecycle:
            preStop:
              exec:
                command: ["/app/drain", "--timeout=40s"]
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
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 1Gi
```

The `/app/drain` command is an illustrative application-provided executable; Kubernetes does not include it by default. The application must handle SIGTERM, stop accepting new work, complete or checkpoint in-flight work, and exit within the grace period. `preStop` does not replace shutdown logic inside the application.

### 7.1. Verifying old processes have stopped

For workloads with leaders or singleton workers, checking Pod phase `Terminating` is insufficient. Verify:

- Old Pods are gone or containers have exited.
- Process/leader leases are released or old fencing tokens invalidated.
- No external workers outside the cluster are using old credentials/schemas.
- Connections to databases/queues from old identities are closed.
- No legacy scheduled jobs or non-Kubernetes processes remain.

If strict exclusion of old writers is required, use fencing/leases/version epochs at the data layer or service control plane. Avoid relying purely on fixed sleep intervals.

## 8. Backup, migration, and data verification

### 8.1. Choosing the right backup

Backups must be restorable within allowable time and data-loss limits. Verify:

- Snapshots/database backups are transactionally consistent.
- WAL/binlog/point-in-time recovery is enabled and tested.
- File/object stores and databases require synchronized snapshots or not.
- Encryption keys/credentials for restoration are available and controlled.
- Backups have been tested for restoration recently.
- Actual RPO/RTO meets requirements.

A log line reading "backup succeeded" does not prove a backup can be restored. For destructive migrations, verify the restore path or maintain a snapshot/clone for rehearsal.

### 8.2. Running migrations once, under control

Never let every new Pod run destructive migrations inside an init container. When multiple replicas start simultaneously, migrations may run concurrently, contend for locks, or abort mid-way. Use a dedicated Job or migration runner with explicit locking/ownership:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-schema-migration-v4
  namespace: production
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 900
  template:
    spec:
      restartPolicy: Never
      serviceAccountName: orders-migration
      containers:
        - name: migrate
          image: registry.example.com/orders-migrator@sha256:0123456789abcdef
          args: ["migrate", "--target", "v4"]
          envFrom:
            - secretRef:
                name: orders-migration-credential
```

This Job illustrates structure only. Configure resource requests/limits, secret providers, database locks, timeouts, auditing, and environment policies. The migration runner must check the current schema version, prevent accidental re-runs, and return clear exit codes.

### 8.3. Can the migration resume or not?

Long migrations should maintain checkpoints and clear states:

- `PENDING`: not yet started.
- `RUNNING`: transforming data.
- `SUCCEEDED`: completed and validation passed.
- `FAILED_SAFE`: stopped at a safe checkpoint; resumable.
- `FAILED_UNSAFE`: data state indeterminate; requires investigation/restore.

Never re-run a migration without knowing whether it is idempotent. If a migration is non-resumable, rehearsals and backup/restore plans are even more vital.

### 8.4. Post-migration verification

Do not check only for Job exit 0. Verify:

- Schema versions, constraints, and indexes are accurate.
- Row counts, checksums, aggregates, and business invariants.
- Null/duplicate/orphan records within the modified scope.
- Referential integrity and partitioned data.
- Read/write tests against the new version.
- Message/event schemas and consumer compatibility.
- Encryption/signing/key versions if changed.

If validation fails, keep traffic closed. Do not open the new application merely because the migration process finished.

## 9. Deploying Recreate on Kubernetes

A Deployment can declare:

```yaml
spec:
  strategy:
    type: Recreate
```

When the Pod template is updated, the controller terminates Pods in the old ReplicaSet before scaling up the new ReplicaSet. `maxSurge` and `maxUnavailable` are RollingUpdate parameters; they do not govern Recreate.

Observation commands:

```bash
# View strategy and replica counts
kubectl get deployment orders-api -n production -o wide

# View status, conditions, events, and ReplicaSets
kubectl describe deployment orders-api -n production

# Follow deploying revision
kubectl rollout status deployment/orders-api -n production --timeout=10m

# View Pods and nodes
kubectl get pods -n production -l app=orders-api -o wide

# View historical ReplicaSets
kubectl get rs -n production -l app=orders-api -o wide

# View recent events
kubectl get events -n production --sort-by=.lastTimestamp
```

`kubectl rollout status --timeout` is a client-side wait timeout. If it times out, the Deployment may still continue. Inspect the `Progressing` condition and `ProgressDeadlineExceeded` to determine if the rollout has stalled.

### 9.1. Recreate does not inject migrations between versions

`strategy: Recreate` controls only Pod replacement order: stop old ReplicaSet, then create new ReplicaSet Pods. It provides no hook to run a database migration after old Pods stop and before new Pods start. If a migration must run in that gap, the release pipeline/orchestrator must break cutover into separate steps:

1. Block traffic and stop producers/consumers/CronJobs per runbook.
2. Suspend HPA/GitOps automatic replica reconciliation per environment procedure.
3. Scale Deployment to 0 and wait for old Pods to disappear.
4. Run the migration Job once, wait for completion, and verify data.
5. Update Pod template to the new artifact and restore desired replicas.
6. Wait for new Pods to become Ready/Available, run smoke tests, then reopen traffic.

Illustrative commands after the maintenance gate is enabled and the owner has confirmed scope:

```bash
# Stop old workload
kubectl scale deployment/orders-api -n production --replicas=0

# Wait for old workload Pods to disappear; confirm label selector before running
kubectl get pods -n production -l app=orders-api -w

# Run the reviewed migration Job stored in release artifacts
kubectl apply -f orders-schema-migration-v4.yaml
kubectl wait -n production --for=condition=complete job/orders-schema-migration-v4 --timeout=15m
kubectl logs -n production job/orders-schema-migration-v4

# After validation passes, apply the new version manifest with desired replicas
kubectl apply -f orders-api-v4.yaml
kubectl rollout status deployment/orders-api -n production --timeout=10m
```

The commands above are a reference sequence, not an automated script with all guardrails. `kubectl get pods -w` requires an operator to verify zero old Pods remain; pipelines should use machine-readable checks rather than manual observation alone. The `orders-api-v4.yaml` manifest must contain the new Pod template and desired replica count. Never apply an old manifest while waiting for migration if it would scale the workload back up.

If HPA continues controlling the Deployment, it may scale Pods up mid-migration; if GitOps keeps reconciling replicas or the old manifest, it may undo scaling to 0. Use supported pause/suspend mechanisms on autoscalers and GitOps controllers, record initial configs, and restore/verify them post-cutover. Never rely on `kubectl scale` alone when another controller owns replica counts.

### 9.2. Notes on PDB

PodDisruptionBudgets primarily protect against voluntary evictions via the eviction API, such as node drains. A PDB does not force a Recreate Deployment to keep old Pods running during a rollout. With Recreate, the Deployment actively scales the old ReplicaSet to 0 per strategy; PDBs do not replace maintenance gates or traffic draining.

### 9.3. HPA and Recreate

HPA may continue modifying desired replica counts during a Deployment rollout. Determine whether HPA should remain active, be held at a safe bound, or be suspended per release procedure. If HPA scales up during a Recreate version transition, it does not eliminate downtime because the old ReplicaSet must still stop before the new ReplicaSet starts. Avoid letting both GitOps and HPA overwrite `spec.replicas`.

## 10. Recommended cutover sequence

A planned Recreate sequence can include these phases:

| Phase | Action | Gate to proceed |
|---|---|---|
| Prepare | Verify artifacts, configs, backups, migrations, capacity, owners, and rollback plan | All preflight checks pass |
| Announce | Enable maintenance mode, notify clients and operators | New traffic blocked or handled per maintenance policy |
| Quiesce | Stop producers, consumers, CronJobs, and write paths | No new work enters migration scope |
| Drain | Complete/checkpoint requests, jobs, transactions, and messages | In-flight count reaches 0 or approved threshold |
| Stop old | Scale down old workloads and confirm old processes/leaders stopped | Zero old writers/consumers active |
| Backup/migrate | Take checkpoint/backup, run migration and validation | Data invariants met; migration state `SUCCEEDED` |
| Start new | Update Pod template and scale new ReplicaSet | Startup probes pass; Pods Ready/Available |
| Verify | Smoke, integration, business, security, and dependency checks | Error/latency/business guardrails pass |
| Reopen | Open traffic, producers, and consumers in order | Synthetic requests succeed; queues/traffic stable |
| Observe | Monitor release during post-cutover window | SLOs and business metrics remain stable |

Do not restart producers and consumers simultaneously if message production and processing depend on schema order. For instance, new consumers must be ready before producers emit the new message format.

## 11. Rollback when a migration is incompatible

With Recreate, rollback is not simply scaling old Pods back up. If a migration altered schemas or data in a way the old binary cannot read, restarting the old image can break the system immediately.

Before choosing rollback, answer:

- Has migration started? Has it committed transactions or altered multiple batches?
- Does the new schema still retain data/fields the old version requires?
- Can data newly written by the new version be read by the old version?
- Have new messages been published to queues/topics?
- Are there external side effects such as payments, emails, shipments, or webhooks?
- Are backups/snapshots available, and is restore time within RTO?
- Is there a rehearsed reverse migration, or is a roll-forward needed?

### 11.1. Three recovery paths

| Path | When appropriate | Risks/conditions |
|---|---|---|
| Binary + schema rollback | Tested reverse migration exists and new data can convert back to old format | May lose data or require extra downtime; reverse migration is not always feasible |
| Restore backup/snapshot | Data state cannot be recovered via reverse migration and RPO allows | May lose writes after snapshot; must verify consistency and restore time |
| Roll-forward hotfix | New data cannot safely revert or migration is irreversible | Must fix issues moving forward, keep traffic closed/limited, and test thoroughly |

### 11.2. Limitations of `kubectl rollout undo`

`kubectl rollout undo deployment/orders-api` reverts the Pod template to the prior revision. It does not undo database migrations, queue messages, external side effects, secret rotations, or cloud resource changes. Use it only after confirming the old binary is compatible with the current state.

If the old binary is incompatible, do not restart it just to "see if it works." Hold maintenance mode and evaluate restore or roll-forward. For financial/order data, reconcile and audit before reopening traffic.

## 12. Comparing Recreate with Rolling Update, Blue-Green, and Canary

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Old/new coexist | No within same Deployment rollout | Yes | Yes, across two environments | Yes |
| Downtime | Intentional pause if no fallback serving layer | Potentially zero with good readiness/capacity | Potentially very low with fast cutover | Potentially very low while stable keeps serving |
| Resources | No simultaneous old/new surge in Deployment; still needs capacity to start new | Needs surge capacity | Typically needs nearly two full workload sets | Needs stable plus candidate and headroom |
| Suits breaking changes | Yes, when old/new cannot coexist | Unsuitable when old/new cannot coexist | Only if Green runs separately and data/side effects are isolated | Only if candidate handles a slice of traffic without conflicting with stable |
| Rollback | Complex if migration is irreversible | Fast for binaries if schema is compatible | Switch route back to Blue if data is compatible | Set candidate weight to 0 if side effects permit |
| Blast radius | Entire service during downtime/cutover | By batch, with mixed-version risk | All traffic post-cutover | Bounded by candidate exposure |
| Key condition | Downtime accepted; planned migration and shutdown | Old/new compatible and enough capacity | Two independent environments, route switch, and data compatibility | Versioned metrics, traffic splitting, and guardrails |

Blue-Green or Canary do not automatically solve breaking database migrations if two versions write to an incompatible shared database. They are safe only when data state and side effects are isolated or compatible. If Green uses a separate database, data cutover and write synchronization remain challenges to solve.

## 13. Practical example: Orders API breaking schema change

Suppose `orders-api:v3` uses `orders.amount_cents` and `orders-api:v4` uses `orders.total_amount` with decimal semantics. Binary v3 does not know the new column; binary v4 no longer reads the old column. Worker v3 also writes to `amount_cents`.

**Step 1 — Verify incompatibility.** The test matrix shows v3 fails against the new schema and v4 fails against the old schema. Expand-contract cannot be completed in the current release because legacy mapping libraries were removed and no dual-write path was tested.

**Step 2 — Lock scope.** List the API Deployment, worker Deployment, CronJobs, admin tools, and producers that read/write the `orders` table. Do not stop only the API.

**Step 3 — Rehearse.** Restore a snapshot into staging, run the migration, and time it. Test row counts/checksums, decimal conversions, rounding, nulls, and reconciliation against order totals.

**Step 4 — Begin maintenance.** Gateway returns a maintenance response for write APIs; producers stop publishing; workers stop pulling new messages and finish in-flight messages. Queues retain unprocessed messages.

**Step 5 — Stop old workloads.** Scale down API/worker v3, suspend CronJobs, and confirm no old processes hold database connections or leader leases.

**Step 6 — Backup and migrate.** Take a snapshot/checkpoint, run the migration Job once, verify schema version, transform data, and validate aggregates/invariants.

**Step 7 — Start v4.** Deploy Recreate for API and worker v4 in dependency order; wait for startup/readiness, run smoke tests, and test reads/writes on migrated data.

**Step 8 — Reopen traffic under control.** Open read/write APIs, then enable producers and workers in the defined order. Monitor queue age, error rates, payment/order completion, and duplicates.

**Step 9 — If something fails.** If the migration has not discarded the old format and a reverse migration is tested, recover per runbook. If data is irreversible, keep maintenance mode and roll forward a hotfix or restore snapshot within RPO; never blindly run v3 against the v4 schema.

## 14. Pre-production rehearsal

A rehearsal must cover both the happy path and failure paths:

1. Run preflight checking artifact digests, configs, migration versions, backups, and dependencies.
2. Enable maintenance mode and verify clients receive expected responses.
3. Stop producers/consumers/CronJobs and measure drain times.
4. Terminate old Pods, checking SIGTERM/`preStop` and grace periods.
5. Run migration on a production-like data copy.
6. Intentionally fail the migration mid-checkpoint to validate resume/restore plans.
7. Start the new version with a startup delay or readiness failure to verify traffic remains held.
8. Run smoke/business tests and validate data.
9. Open traffic, producers, and consumers; measure recovery time.
10. Test rollback/roll-forward in staging and document limitations.

Rehearsals must measure actual RTO, per-step durations, queue backlog volume, potential data loss, and reliance on manual actions. Never rehearse only the happy path.

## 15. Anti-patterns to avoid

- **Choosing Recreate because it is easy to configure:** without proving old/new cannot be compatible.
- **Stopping only the API Deployment:** old workers, CronJobs, or batches keep writing data.
- **Scaling to 0 without blocking ingress:** users suffer unplanned connection resets/502s.
- **Not draining in-flight work:** transactions/messages get truncated or duplicated.
- **Running migration in every Pod's init container:** multiple Pods run migrations concurrently.
- **Not testing backup restores:** backups exist yet cannot restore within RTO.
- **Opening traffic as soon as Pods are Ready:** schema, business invariants, and downstream dependencies remain unverified.
- **Starting producers before new consumers:** new message formats reach old consumers.
- **Assuming PDBs protect Recreate:** PDBs do not retain old ReplicaSets during Deployment rollouts.
- **Assuming `rollout undo` reverts databases:** binary rollback is not data rollback.
- **Ignoring HPA/GitOps:** desired replicas/configs get overwritten by other controllers mid-cutover.
- **Missing owner and abort criteria:** downtime drags on without clear decisions.

## 16. Checklist for selecting and executing Recreate

### Before choosing the strategy

- [ ] Compatibility matrix covers old/new binaries, schemas, messages, and state.
- [ ] Expand-contract, versioned APIs, dual-read/write, and isolated Blue-Green have been evaluated.
- [ ] Technical reason forcing old/new incompatibility is clearly identified.
- [ ] Downtime fits within SLO/SLA or an approved maintenance window.
- [ ] All APIs, workers, CronJobs, producers, and consumers that must stop are identified.

### Before cutover

- [ ] Artifact digest, config revision, and migration version are locked.
- [ ] Backup/snapshot and restore path have been tested.
- [ ] Migration has an owner, lock, timeout, checkpoint, and validation.
- [ ] Maintenance response and ingress gate have been tested.
- [ ] Client retry/backoff/idempotency are verified.
- [ ] Queues, transactions, leader leases, and in-flight jobs have drain procedures.
- [ ] Graceful shutdown and termination grace periods have sufficient duration.
- [ ] Operator, database owner, approver, and abort criteria are assigned.

### During cutover

- [ ] Block new traffic and stop producers/consumers/CronJobs in order.
- [ ] Confirm old processes/writers/leaders have completely stopped.
- [ ] Run backup/checkpoint and migration once.
- [ ] Verify schema, row counts, checksums, and business invariants.
- [ ] Start new version; startup probes and readiness pass.
- [ ] Run smoke, integration, and business verification before opening traffic.
- [ ] Open traffic and workers in dependency order.
- [ ] Monitor errors, latency, queue age, and business outcomes.

### After cutover

- [ ] Measure actual downtime and compare against budget.
- [ ] Confirm no old processes or credentials remain active.
- [ ] Verify queue backlog drains with zero duplicate/lost messages.
- [ ] Record release decision, migration ID, artifact digest, and evidence.
- [ ] Revoke maintenance mode, temporary permissions, and test resources per plan.
- [ ] Update runbooks with actual timings and rehearsal lessons.

Recreate is an intentional choice for truly incompatible multi-version changes. Its value lies in preventing old and new from accessing incompatible state simultaneously; in return, teams must manage downtime and cutover as a controlled workflow. Prove incompatibility, stop all old writers/consumers, drain work, back up and run validated migrations, start the new version, and open traffic only when both health and data pass. Always prepare data rollback or roll-forward separately, because reverting to an old image does not restore schemas and side effects.
