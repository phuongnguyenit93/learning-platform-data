# Ensuring Old and New Versions Remain Compatible While Co-Serving

In a Rolling Update, Kubernetes replaces Pods in batches. Consequently, for a period of time, requests may be handled by both the old version and the new version. Both versions typically share access to the database, cache, message broker, and internal APIs. If they do not understand the same data contract, a new Pod may write data that causes an old Pod to fail on read, or an old consumer may fail to process a message produced by a new producer.

This lesson belongs to the **Rolling Deployment** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. It focuses on designing compatibility between co-serving versions, establishing a safe deployment sequence, governing schemas and messages, using feature flags, checking Kubernetes conditions, and preparing for rollback.

## 1. Why Must Both Versions Be Compatible?

Rolling Update does not replace all Pods at the exact same instant. The controller creates some new Pods, waits for them to become ready, and scales down old Pods according to rollout configuration. During the transition, a Service can distribute requests across both groups of Pods.

```text
Client
  |
  v
Service / Ingress
  |
  +---------------------+
  |                     |
  v                     v
Pod v1 (old)          Pod v2 (new)
  |                     |
  +----------+----------+
             |
             v
      Database / Cache
      Queue / Internal API
```

For example, `v2` renames the `shipping_address` field to `delivery_address`. If a migration drops the old column before `v1` Pods finish terminating, requests still routed to `v1` can fail. If `v2` writes the new address in a format `v1` cannot read, rolling the application back to `v1` can also fail even if the Kubernetes rollback succeeds.

Compatibility must be evaluated across multiple boundaries:

- **Database:** schemas, data types, constraints, default values, write rules, and read logic.
- **API:** requests/responses, required fields, error codes, enums, authentication, and default behaviors.
- **Message/event:** message schemas, field order, versions, producers, and consumers.
- **Cache/session:** cache keys, value structures, sessions, tokens, and shared temporary data.
- **File/object:** formats, names, paths, metadata, and serialization methods.
- **Job/worker:** task payloads, checkpoints, retries, and ability to process messages created by another version.

Kubernetes only orchestrates Pod counts and replacement progress according to the Deployment strategy. It does not automatically verify that `v1` and `v2` are compatible with each other's data or protocols.

## 2. Defining a Compatibility Matrix Before Release

Before deploying, list all versions that may coexist and the contracts they use. Do not test only `v2` against the new schema; test both `v1` against data produced by `v2` and `v2` against legacy data.

| Component | Verification question |
| --- | --- |
| Old app + current schema | Can `v1` continue reading and writing during the rollout? |
| New app + current schema | Can `v2` run before the migration finishes? |
| Old app + data written by new app | Can `v1` read new values or new messages? |
| New app + legacy data | Does `v2` handle unbackfilled rows, null fields, or queued old messages? |
| Old worker + new message | Does the old consumer understand the new payload, or can it avoid receiving it? |
| Rollback + current data state | Can the previous version continue serving safely after `v2` has written data? |

A small compatibility matrix for the delivery address change might look like:

| Combination | Desired outcome | How to ensure |
| --- | --- | --- |
| `v1` + schema A | Works | Current baseline |
| `v1` + schema A+B | Works | Keep column A; column B is additive and optional for `v1` |
| `v2` + schema A+B | Works | `v2` reads old and new data; writes follow transition rules |
| `v1` + new data from `v2` | Works within rollback window | Do not write values `v1` cannot understand; maintain compatible data |
| `v2` + unbackfilled old data | Works | Read with fallback or backfill before requiring new data |

If any combination is unsupported, there must be a mechanism preventing those two versions or components from handling that data concurrently during the relevant phase. For example, keep writing the new format disabled behind a feature flag until all old Pods have left the Service.

## 3. Using Expand–Migrate–Contract for Database Changes

The **expand → migrate → contract** pattern breaks schema changes into small steps to preserve compatibility throughout the release lifecycle.

Suppose the `orders` table currently has a `shipping_address` column, and the team wants to transition to `delivery_address`.

### Step 1 — Expand: Add a Compatible Schema

Add the new column in a way that does not break the old version. For instance, add a nullable column or one with a safe default; keep the old column throughout the transition phase.

```sql
ALTER TABLE orders
ADD COLUMN delivery_address TEXT NULL;
```

This is an example for a database engine supporting that syntax. Check locks, execution time, storage, and impact on large tables before running in production. Even a seemingly simple `ADD COLUMN` can take locks or affect performance depending on the database engine and version.

After the expand step, `v1` continues using `shipping_address`. `v2` can be designed to read `delivery_address` if present, falling back to `shipping_address` otherwise.

### Step 2 — Migrate: Backfill and Reconcile Data

Backfill existing records into the new column in rate-limited batches to avoid sudden load spikes. Illustrative example:

```sql
UPDATE orders
SET delivery_address = shipping_address
WHERE delivery_address IS NULL;
```

For large tables, do not run a full-table update in a single statement during peak hours by default. Batch the updates, monitor locks, replication lag, CPU, I/O, and remaining missing rows. Design the backfill to be safely re-runnable if the job is interrupted.

While both versions are running, agree on write rules. One option is an intermediate release that reads/writes both columns; another is keeping `v2` reading the new column while delaying writes to the new format until all `v1` instances have left service. Which option to choose depends on compatibility, consistency requirements, and rollback needs.

Do not perform ad-hoc dual-writes. If two columns are written in two independent operations, one may succeed while the other fails. Use transactions, retryable synchronization mechanisms, or a canonical source of truth with clear reconciliation.

### Step 3 — Contract: Remove Old Structures

Only drop `shipping_address` after:

- No Pods, workers, jobs, or consumers still read or write the old column.
- New data has been backfilled and reconciled.
- No old version is needed within the rollback window.
- Dashboards and logs show zero access to the old structure over an appropriate observation period.
- Data owners have approved removal and a recovery plan exists if results are wrong.

Contract should usually be a separate change after `v2` stabilizes. Do not bundle dropping the old column into the initial rollout if rolling back to `v1` may still be needed.

```text
Release A: app v1, schema A
       |
       v
Expand: app still uses A, schema A+B
       |
       v
Compatible release: v1/v2 can co-run on A+B
       |
       v
Migrate: backfill, designed dual-read/dual-write, reconcile
       |
       v
Release v2: depends only on B, v1 rollback window expired
       |
       v
Contract: remove A in a separate change
```

## 4. Ensuring Compatibility in Both Read and Write Directions

A change can be read-compatible yet write-incompatible. Check both directions separately.

**Reader compatibility:** a version can read data created by another version. For example, `v2` tolerates old records missing `delivery_address` and falls back to `shipping_address`.

**Writer compatibility:** data written by the new version can still be understood by the old version or current consumers while co-serving. For example, `v2` does not yet write a `DELIVERY_LOCKER` enum value if `v1` only recognizes `HOME` and `PICKUP_POINT`.

Questions to answer during review:

- Can the new field remain nullable during the transition period?
- Do default values preserve the same business meaning for the old version?
- Does a data-type change lose precision or exceed old bounds?
- Are any new enums, statuses, or error codes added that old clients do not recognize?
- Does the old version ignore unknown fields or reject the entire payload?
- When writing data, do transactions ensure related fields update together?
- If a request retries, is the operation idempotent without creating duplicate data?

For JSON APIs, adding an optional field is usually less disruptive than renaming or deleting a field. Still, check whether client validators reject unknown fields. Changing a field from optional to required, changing measurement units, or altering the meaning of an existing value can all be breaking changes even if the field name stays the same.

## 5. Deploying APIs and Microservices in Compatible Order

In multi-service systems, a single release can touch producers, consumers, and clients on different deployment schedules. A useful rule is to **expand understanding first, then emit the new format**.

For example, service A adds a `deliveryWindow` field to the `OrderCreated` event, while service B is the consumer:

1. Deploy consumer B capable of reading both old messages and messages with `deliveryWindow`; if the field is absent, use compatible default behavior.
2. Verify all relevant consumers are updated and no old versions unable to parse the new schema remain.
3. Deploy producer A to start emitting the new field, initially controllable via a feature flag if helpful.
4. Monitor deserialization errors, dead-letter queues, retries, and processing latency.
5. Drop support for the old schema only after the retention/replay window expires and no legacy messages remain to be processed.

For REST/gRPC APIs, the provider service should retain old endpoints and fields for the published compatibility window. Clients should ignore unknown fields when the protocol and libraries allow, and handle unrecognized statuses or enums safely. With gRPC/Protocol Buffers, follow schema compatibility rules and never reuse deleted field numbers.

Do not simultaneously deploy a producer emitting a new schema and a consumer not yet verified to read that schema. In event-driven systems, messages can remain in queues longer than the rollout duration; new consumers must still process old messages after all producers have upgraded.

## 6. Compatibility for Caches, Sessions, Files, and Background Jobs

Databases are not the only place holding cross-version contracts. Check these components as well:

| Component | Risk when two versions co-run | Mitigation |
| --- | --- | --- |
| Cache key/value | `v2` writes a new value format, `v1` fails deserialization | Version cache keys, support reading old/new formats, avoid abrupt format shifts |
| Session/token | New version issues tokens that the old version cannot validate | Maintain validation of old tokens during rollback window; overlap key rotation |
| File/object | New version writes a format unreadable by the old version | Use compatible formats or controlled parallel writes; keep old reader during transition |
| Queue/job | Old worker fails on new payload, or running jobs get interrupted | Upgrade consumers before producers; idempotent retries; store schema version |
| Cron/scheduler | Two versions run the same schedule and create duplicate tasks | Leader election, distributed lock, or designated single scheduler owner |
| Search index | New mapping is incompatible with old queries | Version indices, reindex, and swap aliases after verification |

For caches, flushing the entire cache during rollout can send a burst of load to the database. Account for warm-up, TTLs, namespaces, and backend capacity. For sessions, verify cookies, tokens, signing keys, and lifetimes; if v2 rotates keys, the old version may need to keep verifying the previous key during the rollback window.

For workers, check more than payloads. Examine in-flight tasks during Pod termination, checkpoints, visibility timeouts, retries, and dead-letter queues. A job may be retried after rollout; business operations must prevent duplicate execution.

## 7. Controlling New Behavior with Feature Flags

Feature flags decouple code deployment from behavior activation. A team can deploy `v2` across all Pods while keeping writes in the new schema disabled until confirming no old Pods remain.

Illustrative logic:

```text
if feature_flag("write_delivery_address") is enabled:
    write delivery_address using new contract
else:
    continue writing using legacy-compatible contract
```

When using flags, define:

- Flag owner and who has permission to toggle it.
- Safe default value if the flag service is unreachable.
- Scope of application: global, user segment, tenant, or traffic percentage.
- Metrics confirming behavior after enabling.
- Emergency kill switch and the effect of turning it off on already-written data.
- Cleanup schedule for removing the flag after the transition ends.

Feature flags do not replace schema compatibility. If data has already been written in a new format that the old version cannot read, turning off the flag does not automatically convert existing data back. Also avoid letting flags create too many untestable behavioral combinations.

## 8. Rolling Update Configuration and Health Signals on Kubernetes

Deployment RollingUpdate is typically configured with `maxSurge` and `maxUnavailable`:

- `maxSurge` limits Pods exceeding desired `replicas` during rollout.
- `maxUnavailable` limits Pods allowed to be unavailable during rollout.

Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

With `replicas: 4`, this configuration requests not proactively dropping available Pods below the desired count during rollout and permits creating at most one extra Pod above desired replicas. Sufficient CPU, RAM, quotas, IPs, and node capacity must exist for the surge Pod. `maxUnavailable: 0` does not mean the system is immune to disruption: bad readiness probes, application bugs, insufficient capacity, dependency failures, or severed connections can still cause requests to fail.

`minReadySeconds` requires a Pod to stay Ready for a duration before being considered Available. `progressDeadlineSeconds` sets the time limit before the Deployment reports stalled progress; it does not automatically roll back the version. `terminationGracePeriodSeconds` gives the app time to exit cleanly, but must be coordinated with `preStop` hooks, ingress, and client timeouts.

Monitor rollout using:

```bash
kubectl rollout status deployment/checkout-api -n checkout
kubectl get deployment checkout-api -n checkout
kubectl get pods -n checkout -l app=checkout-api -w
kubectl get endpointslice -n checkout -l kubernetes.io/service-name=checkout-api
kubectl describe deployment checkout-api -n checkout
```

EndpointSlice lets you observe endpoints selected by the Service, yet endpoint status alone does not prove data contract correctness. Measure requests by `version`/`release` and run business checks across the period when both versions serve together.

## 9. Verifying Compatibility Before and During Rollout

A verification suite should include both automated tests and production-like runtime observation:

| Verification layer | Scope | Signals to monitor |
| --- | --- | --- |
| Contract test | Consumer/provider compliance with API/event contracts | Contract tests pass; no breaking fields or enums |
| Migration test | Upgrade schema from old state; read/write with all relevant versions | Migration duration, locks, query errors, null data |
| Compatibility test | `v1` and `v2` running concurrently on the same test schema/data | Deserialization errors, SQL errors, business logic failures |
| Rollback test | Revert app to old version after v2 writes data | Data readability, request success, no lost transactions |
| Synthetic test | Representative read/write flows through Service/Ingress | HTTP status, latency, business result codes |
| Runtime observation | Metrics/logs/traces tagged by release | 5xx, timeouts, p95/p99, restarts, queue lag |

Do not look solely at aggregate error rates. If 10% of requests hitting `v1` fail while `v2` succeeds, aggregate metrics can mask the issue. Tag telemetry with release/version and verify along actual traffic paths.

Conditions that should halt a rollout:

- `v2` fails readiness or restarts repeatedly.
- Schema query errors, message deserialization errors, or contract errors rise.
- p95/p99 latency, timeouts, or 5xx exceed defined thresholds.
- Successful transactions, processed message counts, or reconciliation figures deviate from baseline.
- The old version starts failing after the new version writes data.
- Capacity runs out or the rollout fails to progress within allowed limits.

## 10. Rolling Back When Both Versions Have Written Data

Rollback is safe only if the target version understands the current state of data. Before running `kubectl rollout undo`, determine:

1. Which migrations did `v2` run, and were any destructive?
2. Has `v2` written values, events, or files that `v1` cannot understand?
3. Are old consumers still processing new messages?
4. Can the new behavior be disabled via a feature flag while keeping data consistent?
5. If application rollback is impossible, is a safe roll-forward fix available?

When schemas remain compatible and data does not break the old version, run:

```bash
kubectl rollout history deployment/checkout-api -n checkout
kubectl rollout undo deployment/checkout-api -n checkout
kubectl rollout status deployment/checkout-api -n checkout
```

This command restores the Pod template to the previous revision. It does not reverse database migrations, emitted messages, caches, files, or transactions. If you roll back the application while `v2` continues writing data in another worker, failures can persist. Stop or adjust all related producers/workers according to the runbook.

If new data is incompatible with the old version, prioritize evaluating a roll-forward fix or an intermediate build that reads both formats. Data restoration should only be executed after identifying the restore point, transactions created after that point, and a reconciliation method to avoid losing valid data.

## 11. Practice: Upgrading a Schema During a Rolling Update

**Scenario:** `checkout-api:v1` runs four replicas. The team is releasing `v2`, transitioning from `shipping_address` to `delivery_address`. The system uses PostgreSQL, a Kubernetes Deployment, and a worker reading `OrderUpdated` events.

### Part A — Build the Compatibility Matrix

1. Document the current schema and queries used by `v1`.
2. List legacy records that may lack the new field or contain null values.
3. Define how `v2` reads legacy data and writes so `v1` can still read it.
4. Check whether the worker can read both old and new events.
5. Document the conditions under which rolling back to `v1` becomes unsafe.

### Part B — Expand and Prepare Consumers

1. Add `delivery_address` compatibly while keeping `shipping_address`.
2. Update the worker to read old and new events; run contract tests.
3. Deploy the compatible worker and verify the queue shows no spike in deserialization errors.
4. Backfill data in batches, recording succeeded/failed rows and checking discrepancies.

### Part C — Application Rolling Update

1. Set `maxSurge` and `maxUnavailable` to fit capacity; enable per-release telemetry.
2. Start the `v2` rollout, monitoring Ready Pods and EndpointSlices.
3. While `v1` and `v2` run together, send test read/write requests through the Service.
4. Verify data written by `v2` can be read by `v1`; verify `v2` reads unbackfilled records.
5. Monitor SQL errors, event errors, latency, queue lag, and business outcomes.

### Part D — Controlled Rollback Exercise

In the lab environment, create data using `v2`, then roll the Deployment back to `v1` if the compatibility matrix predicts it is safe. Confirm `v1` reads/writes accurately and no messages are dropped. Next, test an isolated case of new data that `v1` cannot understand; record why application rollback is no longer safe and propose a roll-forward plan.

### Part E — Contract After Compatibility Window

Only after all old Pods/workers are removed, data is reconciled, and the rollback window closes, submit a separate change to stop reading/writing `shipping_address` and subsequently drop the column. Record evidence confirming no consumers still access the old structure.

### Verification Log

| Check | Result to record |
| --- | --- |
| `v1` with schema A+B | Reads/writes succeeded? |
| `v2` with legacy data | Fallback/backfill worked properly? |
| `v1` reading data written by `v2` | Compatible within rollback window? |
| Old consumer with new event | Any deserialization errors or DLQ messages? |
| Rolling Update | Ready Pods, endpoints, rollout duration, and capacity |
| Business observation | 5xx, latency, successful orders, queue lag, and reconciliation |
| Rollback | Can the old version safely read current data? |
| Contract | Evidence that no consumer still depends on old schema? |

## 12. Lab Completion Criteria

Learners complete this lesson when they can:

1. Explain why Rolling Update causes old and new versions to co-serve for a period.
2. Construct a compatibility matrix covering read, write, and rollback paths.
3. Design expand–migrate–contract for database changes, including backfill and reconciliation.
4. Determine producer/consumer deployment order and maintain legacy message readability.
5. Assess risks across caches, sessions, files, APIs, and background jobs.
6. Configure RollingUpdate, readiness, and graceful shutdown properly while understanding parameter limits.
7. Collect per-version metrics and prove rollback safety or explain when to roll forward.
8. Execute the contract phase only after the compatibility window expires with proof no old consumers remain.

Rolling Update preserves availability only when every component can interoperate across all versions coexisting at the same time. Designing compatibility contracts, deployment ordering, and rollback verification is essential for replacing Pods safely.
