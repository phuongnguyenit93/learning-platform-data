# Managing Old and New Replicas Coexisting During Transitions

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, application updates on a cluster typically happen incrementally. When a Deployment performs a rolling update, new-version Pods are created while some old-version Pods are still running. During this period, both versions can simultaneously receive requests, read/write the same database, process the same message queue, or communicate with other services.

Version coexistence is a transitional state that must be designed in advance. The new version must be compatible with data and protocols used by the old version; the old version must also tolerate changes introduced by the new version. Otherwise, a rollout can produce errors even when every Pod is Running and Ready. A safe strategy requires coordinating deployment order, API/schema compatibility, traffic shifting, graceful shutdown, observability, and rollback readiness.

## 1. Why Do Old and New Versions Coexist?

Deployments typically update Pods in steps rather than stopping the entire application and restarting it. With `RollingUpdate`, the controller can create new Pods first, wait for them to become Ready, and then scale down old Pods. For a period of time, the old ReplicaSet and the new ReplicaSet both have Pods.

Overlap preserves capacity and reduces downtime, but creates version skew: instances of the same service are not all running the same version. During this window:

- Clients may send two consecutive requests to two different versions.
- New Pods may read data written by old Pods and vice versa.
- Old consumers may read messages emitted by new producers.
- Long-running jobs or workers may continue running the old image while the API has moved to the new image.
- Connections, sessions, or streams created by the old version may persist after new Pods begin receiving traffic.

Therefore, new Pods being Ready is not enough to conclude the entire system has finished updating. Compatibility must be verified across every communication and data boundary.

## 2. Deployment Patterns with an Overlap Phase

| Strategy | Traffic Shifting Mechanism | Coexistence Characteristics |
|---|---|---|
| Rolling update | Deployment replaces Pods in batches; Service continues selecting Ready endpoints | Two ReplicaSets may serve traffic simultaneously during rollout |
| Blue-green | Prepares the new environment in parallel, then switches selector or routing to the new environment | Two groups can run independently; traffic shifts in one step or in stages |
| Canary | Sends a portion of traffic to the new version, then gradually increases the share | Both versions intentionally receive traffic to evaluate behavior |
| Recreate | Stops old Pods before creating new Pods | Reduces overlap duration, but may cause downtime; does not automatically resolve data compatibility |

Rolling update is the common default Deployment strategy. Blue-green and canary generally require configuring Services, Ingress/Gateway, a service mesh, or an additional rollout controller. A basic Kubernetes Service selects endpoints by selector and does not provide percentage-based weighted traffic splitting. Splitting 5%, 10%, or 50% of traffic requires a routing mechanism that supports it.

## 3. Conditions for Two Versions to Operate Together

Before a rollout, list every contract shared by the old and new versions:

- **HTTP/gRPC APIs:** field names, data types, error codes, semantics, and default behaviors.
- **Database schemas:** tables, columns, indexes, constraints, data types, and stored procedures.
- **Message schemas:** topics, queues, event names, fields, and serialization formats.
- **Caches:** key formats, value structures, TTLs, and invalidation methods.
- **Sessions/state:** cookies, tokens, session records, distributed locks, and in-progress workflows.
- **File/object storage:** file names, formats, metadata, and read/write patterns.
- **Configuration/secrets:** variable names, file paths, credentials, and access permissions.
- **Background jobs:** schedules, idempotency, leader election, and concurrent execution safety.

Two versions are compatible when each version can properly handle the data and messages produced by the other during the overlap window. Do not verify only container startup; test bidirectional communication and data state when versions are mixed.

## 4. Backward Compatibility and Forward Compatibility

**Backward compatibility** during a rollout generally means the new version can still read/understand old-format data or requests. For example, a new API still accepts an old field in requests.

**Forward compatibility** means the old version can safely ignore or handle new data it does not recognize. For example, the old version ignores a new optional JSON field rather than rejecting the entire message.

During the overlap period, check both directions:

| Component Pair | Requirement to Ensure |
|---|---|
| Old client → new API | New API still understands old requests, or clients are upgraded first |
| New client → old API | New client does not send fields/operations the old API rejects while old endpoints remain |
| Old app ↔ new database | New schema retains old structures needed by the old app |
| New app ↔ old database | New app does not yet depend on columns/indexes/constraints not yet deployed |
| New producer → old consumer | New messages remain readable by old consumers, or consumers are upgraded first |
| Old producer → new consumer | New consumer still handles old events remaining in the queue |

A practical rule is to roll out changes additively first: add optional fields or endpoints, retain old behavior during the transition window, and drop old structures only after confirming all consumers have migrated.

## 5. Database Migrations Using Expand-and-Contract

Databases are a frequent source of severe failures when old and new versions coexist. If a new version renames or drops a column as soon as the rollout starts, old Pods can keep querying the removed column and fail.

The expand-and-contract model splits schema changes into small steps:

1. **Expand:** add new structures without breaking existing structures.
2. **Deploy compatible code:** the new application version can read/write compatibly with both old and new schemas.
3. **Migrate data:** backfill existing data into the new structure and verify completeness.
4. **Switch usage:** switch the application to read/write the new structure.
5. **Verify:** confirm no old version or consumer still depends on the old structure.
6. **Contract:** drop the old column, index, table, or code path in a later release.

For example, suppose column `customer_name` needs to become `display_name`. Do not rename or drop `customer_name` in the same release as the new application.

~~~~sql
-- Expand phase: add new column, keep old column
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);

-- Batch backfill in a controlled migration/job
UPDATE customers
SET display_name = customer_name
WHERE display_name IS NULL;
~~~~

The new application can temporarily write both columns while old versions write only `customer_name`. Ensure write ordering and synchronization mechanisms do not produce divergent values. One option is a trigger or controlled backfill job; another is deploying an intermediate dual-write version. Once all old writers are gone and data is synchronized, the application switches to `display_name`; dropping `customer_name` occurs in a separate release.

Dual-write carries the risk of succeeding on one column while failing on the other, or two writers writing values in different orders. Define the canonical source of truth, transaction boundaries, reconciliation methods, and drift-detection metrics. Do not use dual-write without a plan for partial failures.

## 6. Ordering Migrations and Application Releases

A generally safe sequence for schema changes is:

| Phase | Database | Application |
|---|---|---|
| 1. Prepare | Add new structure, keep old structure | Old version continues operating |
| 2. Compatible release | Old and new schemas coexist | New version understands both |
| 3. Backfill | Sync data to new structure | Code may dual-read or dual-write per plan |
| 4. Switch usage | Verify new data is complete | New version switches to new structure |
| 5. Remove old consumers | Keep old schema for a safety buffer | No old Pods/jobs/workers use old structure |
| 6. Contract | Drop old structure | New version uses only new structure |

Migrations must be safely re-runnable or track progress. Avoid running destructive migrations on startup of every Pod because multiple replicas may execute migrations concurrently. Use a controlled migration job or pipeline with locking and clear status visibility.

## 7. API and Message Contracts During Overlap

With REST/JSON, adding optional fields is generally much less risky than deleting or changing the type of active fields. Old clients can ignore new fields; new APIs can continue accepting old fields during the transition period.

Old response example:

~~~~json
{
  "id": "ord-123",
  "customer_name": "An"
}
~~~~

A new response can add a field without immediately removing the old one:

~~~~json
{
  "id": "ord-123",
  "customer_name": "An",
  "display_name": "An"
}
~~~~

Remove `customer_name` only after every client has migrated to `display_name` and no old consumers remain. For gRPC/protobuf, follow field number compatibility rules, reserve deleted field numbers/names, and avoid reusing field numbers. In event-driven architectures, new consumers should handle older events still sitting in queues; new producers should emit new schemas only after consumers are ready.

A safe strategy for producers/consumers is generally upgrading consumers first, then producers. When new consumers understand both old and new schemas, older queued messages continue to be processed while producers begin emitting the new schema.

## 8. Rolling Updates with maxSurge and maxUnavailable

Deployment `RollingUpdate` lets you control how many extra new Pods can be created and how many Pods can be temporarily unavailable:

- `maxSurge`: the number of Pods above the desired replica count permitted to exist during a rollout.
- `maxUnavailable`: the maximum number of Pods allowed to be unavailable during the rollout.

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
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
          image: ghcr.io/example/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 2
~~~~

With four replicas, a `maxSurge` of 1 allows at most one Pod above the desired count during the update; a `maxUnavailable` of 0 requires the Deployment to keep the desired number of Available Pods per rollout rules. This configuration requires capacity for the surge Pod. If nodes lack CPU/memory or quota, new Pods may remain Pending and the rollout stalls.

`maxUnavailable` and `maxSurge` can be integers or percentages. When using percentages, Kubernetes rounds each field per its own rule: `maxSurge` rounds up and `maxUnavailable` rounds down. For small replica counts, compute actual Pod numbers explicitly rather than just reading percentages.

## 9. Readiness Determines When the New Version Receives Traffic

New Pods should not be added to a Service merely because the container process opened a port. Readiness should verify real request-serving conditions: configuration loaded, connection pools ready, compatible schema, and the application is not draining.

When readiness succeeds, the Pod's endpoint can be added to the EndpointSlice in a ready state. Service/Ingress/Gateway can then route new requests to the Pod. When an old Pod is marked terminating or NotReady, the endpoint is updated to stop receiving normal traffic; however, open connections may remain active for some time.

Readiness should reflect the new version's ability to serve, not just database reachability. If the new application requires a schema column that has not been migrated yet, readiness can fail and halt the rollout. This is a useful signal for catching misordered deployments before removing old versions.

Do not let old-version readiness fail merely because a new schema structure was added. Expand migrations must preserve compatibility with the old version until the rollout finishes.

## 10. Graceful Shutdown and Draining the Old Version

When a Deployment scales down old Pods, those Pods enter `Terminating`. The application needs to stop accepting new requests, finish in-flight requests/transactions, and close connections before the termination grace period expires.

A typical shutdown sequence includes:

1. Receive termination signal or initiate drain.
2. Mark readiness false to stop receiving new traffic.
3. Stop accepting new jobs/messages or pause consumer fetching.
4. Wait for active requests, transactions, and streams to finish within allowed limits.
5. Commit/ack processed messages; allow unprocessed messages to be retried.
6. Close connection pools, clients, and listeners.
7. Exit before `terminationGracePeriodSeconds` expires.

Configuration example:

~~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: 8080
~~~~

The `/internal/drain` endpoint is application-provided logic. It can activate drain mode, make readiness return false, and reject new work. Coordinate `preStop` duration, EndpointSlice propagation, proxy connection draining, and SIGTERM timing. If `preStop` consumes nearly the entire grace period, the application has little time left to complete shutdown.

An open TCP connection or WebSocket cannot be migrated from an old Pod to a new Pod. Clients must reconnect; the application must store session state outside the Pod or provide cursors/resume tokens when streams need to resume.

## 11. Blue-Green: Two Independent Workload Groups

Blue-green creates two running environments:

- Blue is the current version receiving traffic.
- Green is the new version deployed and verified before switching traffic.

Two Deployments with different labels and one Service selecting the active group can be used. For example:

~~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: storefront
spec:
  selector:
    app: storefront
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~~

The Blue and Green Deployments need matching labels. Once Green passes testing, update the Service selector to `track: green`. Changing the selector shifts traffic to new endpoints as the control plane and data plane converge; it is not an instantaneous switch for every already-open connection. Some requests may still reach the old backend during propagation/draining.

Blue-green requires capacity to run both groups concurrently and must maintain schema compatibility for both. If sharing a database, Green must not execute destructive migrations that prevent Blue from operating during a rollback window.

## 12. Canary: Gradually Increasing Traffic to the New Version

Canary sends a small portion of traffic to the new version before expanding. An illustrative sequence:

1. Deploy one or a small percentage of new Pods.
2. Configure routing so a portion of requests goes to canary.
3. Monitor error rate, latency, saturation, and business metrics.
4. Increase traffic share in stages—for example, 5%, 10%, 25%, 50%, then 100%.
5. Halt or roll back if metrics breach thresholds.

A default Kubernetes Service has no weight field to split traffic ratios between two Pod groups. Canary typically requires an Ingress/Gateway controller, service mesh, or progressive delivery controller supporting weighted routing. Specific configuration depends on the implementation.

Canary requires grouping metrics by version/track for comparison. Looking only at aggregate error rates can let errors in 5% of traffic be masked by 95% stable traffic from the old version. Inspect both overall metrics and per-version metrics.

## 13. Feature Flags Decouple Deploy from Release

Deploying puts new code onto an environment; releasing enables a new capability for users. Feature flags allow deploying code while keeping new functionality disabled or enabled only for a small group.

During the overlap period:

- New code can run while the feature flag remains off.
- Enable only for internal users or a canary cohort.
- Expand scope gradually after metrics stabilize.
- Turn off the flag quickly on errors without rebuilding images.

Feature flags require owners, cleanup deadlines, and safe default states. Stale uncleaned flags create complex code branches that are hard to test. Do not use a flag to hide an incompatible schema migration or allow two versions to write data under conflicting rules.

## 14. Rollback While Two Versions Coexist

Application rollback does not always equate to full system recovery. If the new version already wrote data in a new format, the old version may fail to read it. If a migration dropped an old column, rolling back the binary can break the application.

Before rollout, determine:

- Is the old version compatible with the schema after the expand step?
- Can the new version run with data written by the old version?
- Can feature flags be disabled without losing data?
- Can traffic switch back to the Blue group or old ReplicaSet?
- Are there any irreversible migrations?
- If data format changed, is there a forward-fix or restore plan?

Prefer additive and backward-compatible migrations so binary rollback remains safe. Once a contract migration has executed, simple rollback to the old image is usually impossible; you may need to release a new fix compatible with the current schema or recover data via a dedicated procedure.

## 15. Commands to Track Rollouts

~~~~bash
# View Deployment progress
kubectl rollout status deployment/orders-api -n shop

# View revision history
kubectl rollout history deployment/orders-api -n shop

# View old and new ReplicaSets
kubectl get replicasets -n shop -l app=orders-api

# View Pods, version labels, and nodes
kubectl get pods -n shop -l app=orders-api --show-labels -o wide

# Pause rollout if the Deployment is still progressing
kubectl rollout pause deployment/orders-api -n shop

# Resume rollout
kubectl rollout resume deployment/orders-api -n shop

# Revert to previous revision if rollback is safe
kubectl rollout undo deployment/orders-api -n shop

# View conditions and reasons for slow rollout
kubectl describe deployment orders-api -n shop

# View endpoints published by the Service
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders-api -o yaml
~~~~

`rollout pause`/`resume` controls Deployment rollout progression; it does not freeze the whole application or changes from other controllers. `rollout undo` changes the Pod template back to a prior revision; it does not automatically revert database migrations, emitted messages, written files, or external side effects. Roll back only after verifying data compatibility and business state.

## 16. Observing Old and New Versions

During the overlap window, monitor by version, not just by Deployment name:

| Signal | Question |
|---|---|
| Request rate by version | Is traffic distributed at the expected ratio? |
| Error rate by version | Does the new version have more errors than the old one? |
| p95/p99 latency by version | Is the new version slower or causing tail latency? |
| Ready/available replicas by ReplicaSet | Are enough new Pods ready and stable? |
| Database connections/user/version | Are old Pods still using old principals or old schemas? |
| Query/schema errors | Are any consumers using changed fields/tables out of order? |
| Message lag and deserialization errors | Can old and new consumers read each other's messages? |
| Active connections/streams | Are connections still pinned to old Pods? |
| Job/worker version | Are long tasks or CronJobs still running the old image? |
| Business outcomes | Did checkout, order completion, or task completion rates change? |

Attach version, build ID, or deployment track to metrics and traces. Do not put sensitive information into labels. Define canary stop thresholds prior to release—for example, error rate or p99 latency breaching thresholds over a sufficiently large observation window.

## 17. Risks When Two Versions Write Data Concurrently

When two versions operate concurrently, risks go beyond schema reads. Two versions may apply different business rules and write inconsistent values.

Examples:

- The old version writes order status as `paid`; the new version uses an additional `settled` status.
- Old workers process messages with at-least-once semantics, while new workers assume messages arrive only once.
- Two versions generate cache keys in different formats and overwrite each other's entries.
- One version records currency in old units, while the new version uses new units.
- Two versions run the same scheduled job or singleton consumer concurrently.

Before overlap, define the source of truth, conversion rules, idempotency keys, version fields, and handling of legacy data. If semantics cannot coexist compatibly, separate traffic streams or schedule a maintenance window instead of letting both versions write simultaneously.

## 18. Background Workers and CronJobs Need Separate Plans

API Pods typically rotate via rolling updates, but workers may be executing long jobs or holding leases. When a new image deploys, old workers may continue until completion or shutdown. You must:

- Stop fetching new messages/jobs when draining starts.
- Acknowledge messages after successful processing; incomplete messages must be retried.
- Design idempotent handlers to prevent duplicate side effects.
- Keep message schemas compatible as long as old messages remain in queues.
- Control concurrency between old and new workers.
- Use leader election/leases or distributed locks if only one worker may run a singleton task.

A CronJob can create a new scheduled Job while an old Job is still running if its concurrency policy permits. `Forbid` prevents creating a new Job while the previous one remains active per controller management; `Replace` can replace the running Job. These policies do not inherently guarantee two versions never run concurrently if the old Job came from an earlier template or external workers exist. Verify actual schedules and runtimes.

## 19. StatefulSets and Ordered Updates

StatefulSets typically update in reverse ordinal order under the default `RollingUpdate`, waiting for each prior Pod to become Ready before proceeding to the next Pod. This works well for stateful applications but can lengthen rollouts if one member fails to become Ready.

Points to note:

- Pods have stable ordinal identities; a replacement Pod gets a new UID while reusing the same name.
- Each replica may attach its own PVC; schemas or data formats on volumes must remain compatible across old and new versions.
- Database membership, replication protocols, and quorum must be managed by the application or operator.
- Do not update all members simultaneously if a database requires maintaining quorum.
- `partition` in StatefulSet rolling updates can limit which ordinals are updated; understand the ordering and intent before modifying it.

The `OnDelete` update strategy requires operators to delete Pods manually so the StatefulSet recreates them from the new template; it allows manual ordering control but requires strict tracking procedures.

## 20. PDBs Do Not Replace Rollout Strategies

`PodDisruptionBudget` limits voluntary disruptions through the Eviction API, such as node drains. A PDB is not a tool to govern Deployment rolling update ordering and does not replace `maxSurge`/`maxUnavailable`.

Deployment rolling updates are governed by the Deployment's strategy. PDBs primarily apply to voluntary evictions; they do not prevent node crashes, liveness restarts, or all Pod deletions. Design PDBs and rollout strategies toward shared availability goals while understanding each mechanism's scope.

## 21. Pre-Rollout Checklist

- Are the exact image/tag and build ID of the new version identified?
- Are the two versions API- and protocol-compatible during the overlap window?
- Do schema migrations follow expand-and-contract without dropping old structures prematurely?
- Can producers and consumers read each other's messages?
- Are cache keys, sessions, tokens, and file formats compatible?
- Do long-running jobs/workers and CronJobs have dedicated drain and versioning plans?
- Does readiness accurately check the new version's ability to serve?
- Do `maxSurge`/`maxUnavailable` fit capacity and SLOs?
- Are resource quotas, node capacity, and storage sufficient for both new and old Pods?
- Are per-version metrics and stop/rollback thresholds defined upfront?
- Is binary rollback safe against data written by the new version?
- Are there clear criteria to verify no old consumers remain before contracting the schema?

## 22. Real-World Scenario: Changing a Schema While the API Keeps Serving

An order system has four API Pods running version 2.3.0. The team needs to migrate from column `customer_name` to `display_name` without stopping the service.

First, a DBA adds `display_name` while keeping `customer_name`. An intermediate version 2.4.0 is deployed; its code reads both old and new columns and writes using the chosen compatibility strategy. The rolling update creates 2.4.0 Pods while 2.3.0 Pods keep serving. Because the old schema remains intact, old Pods do not fail.

Once all API Pods have moved to 2.4.0, the team backfills and reconciles the data. Workers, CronJobs, and legacy consumers are checked as well. Version 2.5.0 switches to reading `display_name` as the primary source while keeping a fallback during a safety window. Once metrics confirm no queries or writers still use `customer_name`, the team deploys the contract migration to drop the old column.

If 2.4.0 had failed, the binary could have been rolled back to 2.3.0 because the old schema remained present. Once `customer_name` is dropped, rolling back to 2.3.0 would fail; at that stage, a forward-fix or planned schema/data recovery would be required.

## 23. Key Takeaways

- Rolling updates create overlap between old and new Pods to maintain capacity; both versions can receive traffic and access data concurrently.
- Overlap creates version skew; verify compatibility across APIs, schemas, messages, caches, sessions, files, and background jobs.
- Expand-and-contract adds new structures first, transitions code and data, and removes old structures only after no old consumers remain.
- Readiness determines when new Pods can receive traffic; graceful shutdown lets old Pods stop accepting new work and drain in-flight tasks.
- `maxSurge` and `maxUnavailable` control new/old Pod counts during rolling updates; surge requires capacity.
- Blue-green runs two groups in parallel and switches routing; canary shifts traffic incrementally to evaluate the new version.
- A basic Kubernetes Service does not split weighted traffic on its own; use Gateway, Ingress controllers, or a service mesh.
- Deployment rollback does not automatically undo database migrations, emitted messages, or external side effects.
- Workers, CronJobs, streams, and StatefulSets require dedicated overlap procedures—do not update only the API Deployment.
- Contract schemas and retire legacy compatibility paths only after verifying every Pod, worker, job, and consumer has migrated.

By deliberately managing the period when old and new replicas coexist, operators can update incrementally while keeping services online, minimizing compatibility errors, and preserving safe rollback paths.
