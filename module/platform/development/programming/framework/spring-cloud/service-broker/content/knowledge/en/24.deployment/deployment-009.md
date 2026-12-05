# Rolling Upgrades and Data Schema Compatibility

## 1. Why Does a Service Broker Need Safe Rolling Upgrades?

A service broker typically runs multiple replicas to remain available when a Pod or node fails. During an upgrade, old and new versions may coexist for a period of time. Kubernetes creates new Pods incrementally, waits for them to become ready, and only then scales down old Pods. This is a *rolling upgrade*.

The hardest problem is not just keeping HTTP endpoints alive. Replicas share access to the broker database, operation store, message queue, secret references, and provider resource mappings. If the new version changes the schema in a way the old version does not understand, the two versions can overwrite data or process the same operation inconsistently.

With the `SPRING_CLOUD_SERVICE_BROKER` module, compatibility must be maintained across:

- Concurrent versions of the Spring Cloud Service Broker application.
- The database schema that those versions concurrently read and write.
- Operations and worker messages created by the previous version but processed by the new version.
- OSB API requests/responses used by Cloud Foundry, Kubernetes integrations, or platform clients.
- Catalogs, service IDs, plan IDs, bindings, and service instances existing before the upgrade.

The goal is for the new version to begin serving without breaking the old version during the transition window. Breaking schema or contract changes are performed only after no old components depend on the previous structure.

## 2. Compatibility Layers to Guarantee

Broker upgrades involve multiple compatibility layers, not just the database schema.

| Layer | Question to Answer |
|---|---|
| HTTP/OSB API | Does the new version keep supporting the routes, headers, status codes, and responses the platform expects? |
| Catalog | Do published service IDs, plan IDs, and capabilities remain stable? |
| Database schema | Can the old version read/write the schema after migration? Can the new version read legacy data? |
| Operation records | Can new workers process operations created by the old version? |
| Queue/event payloads | Can new consumers read old messages, and might old consumers encounter new messages? |
| Provider mappings | Are existing resource IDs, credential references, and state preserved? |
| Configuration/secrets | Can old and new Pods use configuration/credentials during the transition? |

A rolling deployment is safe only when every shared layer stays compatible while versions coexist. For instance, if API responses stay compatible yet new workers cannot parse legacy operation payloads, active provisioning operations can get stuck after an upgrade.

## 3. The Expand–Migrate–Contract Pattern

A standard pattern for changing a database without disrupting the application is **Expand–Migrate–Contract**. Instead of changing schema and code in a single step, split the change into compatible stages.

1. **Expand:** add new structures without breaking existing code, such as adding nullable columns or new tables.
2. **Migrate:** deploy code capable of reading both old and new data, dual-writing if needed, and backfilling historical data.
3. **Switch:** shift the read path to the new structure once data is verified.
4. **Contract:** drop unused columns/tables/formats only after no old versions or old consumers remain.

```mermaid
flowchart LR
    A[Release A: old schema]
    B[Expand: add new schema]
    C[Release B: read old + new, write compatibly]
    D[Backfill and verify]
    E[Switch: read new schema]
    F[Release C: remove old schema dependency]
    G[Contract: drop old schema]
    A --> B --> C --> D --> E --> F --> G
```

Example renaming the `provider_id` column to `provider_resource_id`:

- The first release adds `provider_resource_id` while keeping `provider_id`.
- New code reads `provider_resource_id` if present, falling back to `provider_id` if not.
- During the transition, write both columns or use a consistent synchronization mechanism.
- Backfill `provider_resource_id` from `provider_id` in batches.
- Verify no valid rows are missing the new column.
- Switch all code to the new column.
- After all old replicas, workers, and operational tools are gone, a subsequent release drops `provider_id`.

Never rename or drop columns in the same release while old code is still running. Direct renames usually cause the old version's SQL statements to fail immediately once the migration completes.

## 4. Example of a Safe Database Migration

Suppose the `service_instance` table currently stores the provider resource ID in column `provider_id`. The new version wants to rename it to `provider_resource_id` for clarity.

### 4.1. Schema Expansion Release

The migration only adds the new column:

```sql
ALTER TABLE service_instance
    ADD COLUMN provider_resource_id VARCHAR(255);
```

At this point, old code still reads and writes `provider_id`. Because the new column is nullable, inserts from old code succeed without error.

If a large index is needed on PostgreSQL, evaluate `CREATE INDEX CONCURRENTLY` to minimize write locks. This command has specific constraints and cannot run inside a regular transaction block; verify how your migration tool executes it before using it.

### 4.2. Transitional Code Reading Both Columns

Example Java domain mapping:

```java
String providerResourceId = row.getProviderResourceId();
if (providerResourceId == null || providerResourceId.isBlank()) {
    providerResourceId = row.getProviderId();
}
```

This is transitional logic. On writes, both columns can be updated within the same transaction:

```sql
UPDATE service_instance
SET provider_id = :resourceId,
    provider_resource_id = :resourceId
WHERE id = :instanceId;
```

If multiple writers or old workers exist, ensure old writers cannot leave the new column stale. You can use a temporary sync trigger, dual-writes from all upgraded writers, or another controlled mechanism. Do not assume only the HTTP application writes to the database; workers, scheduled jobs, and operational scripts may write as well.

### 4.3. Backfilling Historical Data

Run backfills in batches to avoid huge transactions:

```sql
UPDATE service_instance
SET provider_resource_id = provider_id
WHERE provider_resource_id IS NULL
  AND provider_id IS NOT NULL;
```

For large tables, paginate by primary key or use a checkpointed batch job. Monitor lock wait times, WAL/replication lag, and database load. Backfills must be idempotent so they can be rerun after failures.

### 4.4. Verification Before Contracting

```sql
SELECT COUNT(*)
FROM service_instance
WHERE provider_id IS NOT NULL
  AND provider_resource_id IS NULL;
```

The result must be 0 under the system's data validity rules. Also compare values across both columns, inspect application logs, and confirm all code paths read the new column.

Only in a later release, once no code or tooling uses `provider_id`, drop the old column:

```sql
ALTER TABLE service_instance
    DROP COLUMN provider_id;
```

Do not run the contract step in the same deployment as the expand step if you still need the ability to roll back to the previous version.

## 5. N and N-1 Compatibility in Rolling Deployments

During a rolling upgrade, version N (new) and version N-1 (old) may coexist. Therefore, new code must be compatible with the schema and data used by old code, and the new schema must not break old code.

| Component | Requirement While N-1 and N Coexist |
|---|---|
| Database | Retain old columns/tables; new structures are additive and safely nullable/defaulted. |
| Application reads | New code understands old data; never assume all rows are already backfilled. |
| Application writes | New code does not write formats that old code cannot read. |
| Workers | New workers can read operations/messages created by the previous version. |
| Event consumers | New messages must not be sent to old consumers if payloads are incompatible. |
| API | Responses and behavior continue satisfying the contract used by the platform. |
| Config | New settings have defaults or are rolled out cleanly before code depends on them. |

A practical rule: release N first expands compatibility, release N+1 switches completely to the new structure, and release N+2 removes the old structure. The exact release count can vary, but the principle is to avoid breaking changes while rollback capability is still required.

## 6. Operation Store and Worker Compatibility

A service broker typically persists operations to support `202 Accepted` and `last_operation`. During a rolling upgrade, an operation may be created by an old Pod and processed by a new worker, or created by a new Pod while an old Pod still reads it during polling.

Operation records should have an explicit schema, for example:

```text
operation
  operation_id
  instance_id
  binding_id
  operation_type
  state
  payload_version
  payload
  current_step
  retry_count
  created_at
  updated_at
```

`payload_version` allows workers to identify the payload format. When changing the operation structure:

- Keep parsers for older payload versions as long as legacy operations still exist.
- Emit the new payload version only after all consumers can read it.
- Do not remove old fields until no remaining operations or old workers need them.
- Retain terminal operations long enough for platform polling, auditing, and troubleshooting.
- Test both operations created before the upgrade and operations created after the upgrade.

Do not store Java serialized objects tied to class names/versions in databases or queues without a compatibility strategy. JSON with optional fields and `payload_version` is generally easier to evolve, though enums, field types, and semantics still require discipline.

### 6.1. Workers Running Concurrently Across Versions

When workers on both old and new Pods consume the same queue, ensure:

- Messages are claimed using appropriate visibility timeouts, leases, or consumer groups.
- One operation is not inadvertently executed by two workers concurrently.
- New workers understand legacy payloads.
- Old workers do not receive new payloads if they cannot parse the format.
- Retry and dead-letter policies do not drop operations.
- State transitions use optimistic locking or compare-and-set so old workers cannot overwrite newer state.

If old consumers cannot be guaranteed to read new messages, enable producers to emit the new payload only after all consumers have been upgraded. Use feature flags or a capability registry to control when the format switches.

## 7. OSB API and Catalog Compatibility

Rolling upgrades must not inadvertently break the contract relied upon by Cloud Foundry or platform clients.

Principles:

- Preserve existing OSB API routes and published methods.
- Do not change the meaning of HTTP statuses, error codes, or response fields in ways older platforms misunderstand.
- Keep `service_id` and `plan_id` stable for existing instances.
- Do not remove service offerings/plans currently in use without a migration/retirement policy.
- Preserve retrieve, update, bind, unbind, and deprovision support for instances created by older versions.
- When adding response fields, ensure platform clients can ignore unknown fields per contract.
- When adding catalog capabilities such as async, bindings retrievable, or instances retrievable, publish them only once the implementation is live on every replica.

For example, adding new metadata or capabilities to the catalog should follow a safe sequence:

1. Deploy code supporting the capability across all replicas.
2. Verify routes and behavior work across all versions.
3. Only then advertise the capability in the catalog.

Do not advertise `instances_retrievable: true` while some replicas in a rolling deployment have not yet implemented `getServiceInstance()`. The platform could route a GET to an old replica and receive inconsistent errors.

Similarly, do not delete a plan ID merely because the plan is no longer sold for new instances. Existing instances still need deprovisioning and possibly retrieve/update per policy. You can stop new provisioning while retaining lifecycle management for existing instances.

## 8. Configuring Kubernetes Deployments for Rolling Updates

Kubernetes Deployments support the `RollingUpdate` strategy. `maxSurge` defines how many Pods can exceed the desired replica count during an update; `maxUnavailable` defines how many Pods can be unavailable relative to the desired count.

Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-broker
  namespace: platform-services
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: service-broker
  template:
    metadata:
      labels:
        app: service-broker
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: broker
          image: registry.example.com/service-broker:2.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

With `maxUnavailable: 0`, Kubernetes keeps ready Pods at or above the desired replica count during the rollout, provided the cluster has capacity to schedule the surge Pod and the new Pod passes readiness. A `maxSurge: 1` setting requires corresponding spare cluster capacity.

Readiness means more than just the process opening a port. The broker should report Ready only when it can safely handle requests, reach mandatory dependencies, and has fully loaded its configuration. Do not make readiness depend on every optional provider if a single transient provider error would stop the entire broker from accepting requests.

Liveness answers whether the process needs a restart; do not use liveness to check all remote dependencies. If a provider outage causes liveness to fail, Kubernetes can endlessly restart all Pods without resolving the outage.

## 9. Graceful Shutdown and Handling In-Flight Requests

During a rolling upgrade, old Pods are terminated after new Pods become ready. The broker must stop accepting new requests cleanly and finish or hand off in-flight work.

Key guarantees:

1. The Pod receives the termination signal and flips readiness to unready.
2. Endpoints stop receiving new requests after the Pod leaves Service endpoints.
3. In-flight HTTP requests have time to complete within the termination grace period.
4. Workers do not lose operations when the process stops.
5. Worker leases/locks are released or expire so another Pod can resume.
6. Unprocessed messages are returned to the queue or redelivered by the queue.
7. Never mark an operation `SUCCEEDED` unless provider side effects have been verified and persisted.

Spring Boot supports graceful shutdown for embedded servers. Example configuration:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s
```

Kubernetes `terminationGracePeriodSeconds` must exceed the expected shutdown duration plus an adequate buffer. If the grace period expires, the process may be killed before finishing. Workers must be designed to resume after a restart rather than relying on a single thread staying alive until completion.

If a worker processes an operation longer than the shutdown grace period, stop claiming new operations, finish the current step if safe or persist a checkpoint, and release the lease. Never hold distributed locks indefinitely.

## 10. Migration Jobs and Deployment Ordering

Avoid letting every replica run breaking schema migrations on startup. In a rolling deployment, multiple Pods may boot nearly simultaneously; concurrent migrations can contend on locks or run multiple times.

A common workflow:

1. Build the artifact and run migration compatibility tests.
2. Execute the expand migration via a controlled job or release step.
3. Verify the schema and indexes are ready.
4. Deploy the new application version via rolling update.
5. Monitor readiness, error rates, operation latency, and worker backlogs.
6. Run independent batch backfills if needed.
7. Switch reads/writes to the new schema once verified.
8. In a later release, run the contract migration to drop old structures.

Conceptual Kubernetes Job example:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: service-broker-schema-expand-2026-11
  namespace: platform-services
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/service-broker:2.4.0
          command: ["java", "-jar", "app.jar", "--spring.flyway.enabled=true", "--app.migration-only=true"]
```

This is an illustrative manifest; the application must provide an actual migration-only profile/entrypoint that does not start the HTTP server or workers inside the Job. Never run the full broker deployment as a migration job unless the command is explicitly designed for it.

If using Flyway or Liquibase, configure migration locking and version history appropriately. Migrations must execute once per release workflow; do not assume a Kubernetes Job alone guarantees no duplicate runs from operator retries or pipeline reruns.

## 11. Backfilling Large Datasets Without Disruption

Backfilling millions of operations or instances can stress database load, locks, and replication lag. Separate backfills from DDL migrations:

- Run in small batches using checkpoints or key ranges.
- Support pause/resume and idempotent reruns.
- Never hold a single long-running transaction across the entire table.
- Monitor CPU, I/O, lock waits, WAL, and replication lag.
- Throttle throughput so provisioning and polling are unaffected.
- Reconcile processed row counts against remaining rows.
- Switch the read path only after the backfill meets explicit completion criteria.

Example batch logic:

```text
last_id = checkpoint
repeat:
    rows = load next 500 rows where id > last_id
    if rows empty: stop
    map legacy fields to new fields
    update only rows still needing migration
    commit batch
    save checkpoint = max(rows.id)
```

If the application continues writing data while the backfill runs, use dual-writes or a reconciliation pass so newly written rows are not missed. After backfilling, run validation queries and compare totals against business invariants.

## 12. Message Queue and Event Schema Compatibility

A broker may use a queue to dispatch provisioning, binding, unbind, or deprovision work. A rolling upgrade can put new producers and old consumers in operation together.

Payloads should carry a schema version:

```json
{
  "event_type": "PROVISION_SERVICE_INSTANCE",
  "schema_version": 2,
  "operation_id": "op-1001",
  "instance_id": "inst-1001",
  "service_id": "postgresql",
  "plan_id": "isolated",
  "parameters": {
    "storage_gb": 100
  }
}
```

Payload evolution rules:

- Add optional fields before consumers depend on them.
- Never change the data type of an existing field within the same schema version.
- Never reuse an old field name with a new meaning.
- Consumers ignore unknown fields when permitted by the contract.
- Retain parsers for older versions while legacy messages remain in queues or DLQs.
- For incompatible changes, introduce a new version and deploy supporting consumers before producers emit the new version.

Do not purge queues, topics, or dead-letter messages during a rollout. Old messages may represent valid operations that still need processing or recovery.

## 13. Catalog, Plan, and Configuration Rollouts

The catalog is the contract the platform reads to discover which services/plans and capabilities the broker offers. During a rolling upgrade, replicas should return consistent catalogs.

Certain changes must be sequenced carefully:

| Change | Safe Sequence |
|---|---|
| Adding a new capability | Deploy the implementation across all replicas, test the route, then advertise the capability. |
| Adding a new plan | Deploy provider strategy/config first, verify all replicas load the config, then publish the plan. |
| Retiring an old plan | Block new provisioning first; preserve management/deprovisioning for existing instances. |
| Changing service/plan IDs | Avoid changing IDs referenced by existing instances; use planned migration/aliases if truly required. |
| Changing parameter schemas | Accept the old format during transition; validate the new format under explicit capability/version rules. |
| Changing dashboard URLs or config | Deploy compatible configuration and verify both old and new Pods before removing old values. |

If new configuration must exist before code, roll out the configuration first. If new configuration could break old code, use a new key and enable it only after all old Pods have been replaced. Feature flags decouple code deployment timing from behavior activation.

## 14. Application and Migration Rollbacks

Rolling back an image does not automatically roll back the database schema. This is why expand-contract must be designed upfront.

During the expand phase:

- You can roll back the application to the previous version because the old schema remains intact.
- There is no need to drop new columns when rolling back code.
- New data can remain while old code ignores it.

During the contract phase:

- Once old columns are dropped, the old image may no longer run.
- Do not expect `flyway undo` or reverse migrations to restore lost data.
- Usually you must roll forward with a compatible fix rather than rolling back the schema.

Before every release, determine:

1. Does the old image run on the post-migration schema?
2. Can the new code read records created by the old code?
3. Can old workers read new messages?
4. Can the application roll back without restoring the schema?
5. What data becomes unrecoverable once the contract migration runs?

Backups and point-in-time recovery are data-protection layers, not instant rollback tools for every migration. Restoring a database can lose newer changes made after the backup timestamp and requires reconciling corresponding provider resources.

## 15. Compatibility Testing Before Rollout

A release should test a version matrix rather than running tests only with the latest schema and latest code.

| Application | Schema | Objective |
|---|---|---|
| N-1 | Old schema | Pre-migration baseline. |
| N-1 | Expanded schema | Verify old code does not break after the expand step. |
| N | Expanded schema | Verify new code works on the expanded schema. |
| N | Unbackfilled legacy data | Verify fallback/read compatibility. |
| N | Backfilled data | Verify the new read path. |
| N and N-1 running together | Expanded schema | Verify rolling coexistence. |
| Worker N | Operation payload N-1 | Verify new workers handle legacy operations. |
| Consumer N-1 | Message N | Run only if backward compatibility is guaranteed; otherwise verify producers do not emit new messages before consumers upgrade. |

Required tests include:

- Migration tests starting from a database snapshot of the previous version.
- Integration tests running old code against the expanded schema.
- Integration tests running new code against unbackfilled records.
- Dual-write tests verifying both columns stay in sync.
- Backfill tests verifying rerunnability and checkpoint resumption.
- Worker tests reading legacy operation records and queue payloads.
- API contract and catalog consistency tests across replicas.
- Rolling deployment tests covering readiness and graceful shutdown.
- Application rollback tests during the expand phase.
- Contract migration verification only when no old consumers remain.

## 16. Monitoring Rollouts and Abort Criteria

During rollout, monitor both Kubernetes metrics and broker business metrics:

| Signal | What to Watch For |
|---|---|
| Ready replicas | Failing to reach desired replicas or new Pods repeatedly failing readiness. |
| HTTP 5xx/latency | Spikes after shifting partial traffic to the new version. |
| OSB 4xx | Potential unintended changes in catalog, plans, parameters, or authentication behavior. |
| Operation age | `IN_PROGRESS` operations aging abnormally. |
| Worker backlog | Growing queue lag or consumers failing to process legacy messages. |
| Database locks/latency | Migrations or backfills impacting production requests. |
| Provider error rate | New version calling providers with wrong APIs or wrong credentials. |
| Reconciliation drift | Instances, bindings, or resource mappings drifting out of sync. |

Define rollout abort thresholds before deploying, such as readiness failures, 5xx exceeding thresholds, rapidly growing pending operations, or prolonged database locks. When thresholds breach, pause the rollout to investigate; do not continue replacing old Pods while new Pods are unstable.

With Kubernetes, use rollout status/history to track progress:

```bash
kubectl rollout status deployment/service-broker -n platform-services
kubectl rollout history deployment/service-broker -n platform-services
kubectl get pods -n platform-services -l app=service-broker
```

`kubectl rollout undo` can restore a previous Deployment revision, but it is safe only if schemas, configs, queue payloads, and operation records remain compatible with the old image.

## 17. Example Practical Upgrade Plan

Suppose broker version `2.3` uses column `provider_id`; version `2.4` needs column `provider_resource_id` and adds `payload_version` to operations.

### Phase A — Preparation

- Build `2.4` without deploying yet.
- Run migration compatibility tests against a sanitized snapshot of the production database.
- Verify `2.3` runs cleanly after the expand migration.
- Verify `2.4` workers can read operation payloads created by `2.3`.
- Prepare metrics dashboards, alerts, and the rollback plan.

### Phase B — Expand

- Add nullable `provider_resource_id`.
- Add `payload_version` with a default or compatible value.
- Do not drop `provider_id` or change the payload producer yet.
- Verify `2.3` Pods continue operating normally.

### Phase C — Rolling Deploy

- Deploy `2.4` with `maxUnavailable: 0` and readiness probes.
- `2.4` workers read both old and new payload versions.
- During coexistence, code writes data compatible with both versions.
- Monitor requests, operations, queues, and the database.

### Phase D — Migrate and Switch

- Backfill `provider_resource_id` in batches.
- Reconcile data and resource mappings.
- Switch reads to the new column while retaining the fallback in the transitional release.
- Enable producers to emit the new operation payload version after all consumers are compatible.

### Phase E — Contract in a Later Release

- Confirm no Pods, workers, or scripts still use `provider_id`.
- Confirm no messages or operations still need the old parser.
- Drop the old column and remove fallback code in a separate release.
- Monitor post-migration behavior and retain backups per retention policy.

## 18. Common Pitfalls During Rolling Upgrades

- **Renaming/dropping columns immediately:** old Pods still running fail queries right after migration.
- **Testing only new code against the new schema:** misses old Pods reading the expanded schema or new Pods reading legacy data.
- **Running migrations on every replica:** multiple Pods contend on migration locks or trigger side effects concurrently.
- **Backfilling in one large transaction:** causes locks, replication lag, and degrades broker requests.
- **Unversioned worker payloads:** new workers cannot parse legacy operations after deployment.
- **Producers emitting new messages too early:** old consumers receive unparseable payloads.
- **Deleting plan/service IDs:** existing instances can no longer be retrieved, updated, or deprovisioned cleanly.
- **Shallow readiness checks:** new Pods take traffic before schemas, configs, or dependencies are ready.
- **Non-graceful shutdown:** requests or worker operations are cut off mid-flight.
- **Rolling back images while forgetting the schema:** the old image is incompatible with already-contracted migrations.
- **Treating PDB as the only safeguard:** PodDisruptionBudget primarily governs voluntary evictions; it does not replace `maxUnavailable`, readiness, and Deployment rolling strategies.
- **Dropping operation history:** the platform polls older operations after the broker already deleted the record or parser.

## 19. Production Checklist

1. Inventory all writers and readers of the database, queues, operation store, and resource mappings.
2. Design migrations following Expand–Migrate–Contract.
3. Verify N-1 operates cleanly on the expanded schema.
4. Verify N reads unbackfilled legacy data.
5. Version operation/event payloads whenever structures change.
6. Deploy compatible consumers before producers emit new formats.
7. Preserve service IDs, plan IDs, and OSB contracts for existing instances.
8. Run migrations once through a controlled release job.
9. Backfill in batches with checkpoints, retries, and metrics.
10. Configure rolling updates, readiness, liveness, and proper capacity.
11. Enable graceful shutdown and design resumable workers.
12. Define rollout abort criteria and monitor HTTP, operations, queues, DB, and providers.
13. Verify rollback images remain compatible with the current schema and config.
14. Contract only after no old Pods, workers, messages, or tools still depend on legacy structures.
15. Maintain backups, audit trails, and operation retention per policy.

## 20. Key Principles to Remember

- Rolling upgrades create a window where old and new versions run concurrently; all shared schemas and contracts must stay compatible during that window.
- Expand–Migrate–Contract breaks disruptive changes into controllable releases.
- Schemas should expand additively first; dropping or renaming legacy structures happens only in the contract phase.
- New code must read old data; old code must keep working on the expanded schema.
- Operation records and queue payloads need versioning so new workers can process older work.
- Keep OSB routes, service IDs, plan IDs, and capabilities consistent throughout the rollout.
- Kubernetes readiness, rolling strategies, and graceful shutdown protect traffic; worker persistence protects long-running work.
- Migrations and backfills must be controlled, idempotent, and resumable.
- Application rollback does not equal schema rollback; after a contract migration, rolling forward or planned data recovery is usually required.
- Remove legacy schemas, message formats, and catalog entries only after verifying no consumer or instance still needs them.

## References

- [Kubernetes Deployments – Rolling updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-update-deployment): `maxSurge`, `maxUnavailable`, and how Deployments replace Pods.
- [Kubernetes Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): distinguishing liveness, readiness, and startup probes.
- [Kubernetes Pod lifecycle – termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination): stop signals and graceful termination periods.
- [Spring Boot – Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): configuring shutdown for embedded web servers.
- [Flyway – Versioned migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/versioned-migrations): managing versioned migrations and history.
- [Open Service Broker API v2.17](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md): catalog and service instance/binding contract compatibility during upgrades.
