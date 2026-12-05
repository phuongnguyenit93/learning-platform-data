# Backup, Restore, and Schema Evolution of the Data Store

The data store is where a service broker keeps the information required to manage resource lifecycles: service instances, bindings, normalized parameters, provider resource identifiers, running operations, responses already returned to the platform, and mappings to secrets. If the data store is lost or unreadable after an incident, the broker may not know which resource belongs to which instance, which credentials must be revoked, or which operations must continue.

Therefore, backup and restore are part of broker operational design. Schema changes must also be rolled out in a controlled manner so newer application versions can still read older data, running workers do not fail, and deprovision actions can still locate previously created provider resources. In `SPRING_CLOUD_SERVICE_BROKER`, you must protect consistency across broker data, the secret store, the queue/outbox, and actual provider resources.

## 1. Why does a broker need a backup and restore strategy?

A broker typically holds state that the platform does not fully store on its behalf. For example, the platform knows `service_instance_id=inst-42`, but only the broker knows that this instance maps to database `db-7c91` in a specific account, region, and plan. The broker may also store operation IDs, provider job IDs, binding principals, and secret references. If these mappings are lost, the resources still exist at the provider, yet the broker no longer has enough information to manage them.

Common consequences of data loss:

- **Unable to update or deprovision the right resource:** the broker loses the provider resource ID, account, or region.
- **Credentials remain valid without mapping:** the broker does not know which principal to revoke during unbind.
- **Stuck operations:** operation records and outbox are out of sync, so workers do not know which work to resume.
- **Inconsistent state:** the broker reports an instance does not exist even though the provider still holds the resource, or reports `AVAILABLE` even though the resource is gone.
- **Loss of history and auditability:** impossible to explain who requested a change, which configuration was applied, or how a previous retry ended.
- **Unable to recover secrets:** the database holds a secret reference while the secret store lost the corresponding version, or vice versa.

Backups are not only meant to restore application data after a disk failure. They must enable the broker to safely and reconcilably regain control over external resources.

## 2. Defining the scope of data to protect

Before selecting backup tools, catalog the data sources that make up broker state.

| Component | Critical data | Purpose during recovery |
|---|---|---|
| Broker database | Instance, binding, operation, provider mapping, configuration snapshot | Continue managing service lifecycles |
| Outbox/inbox | Pending events, received messages, deduplication keys | Avoid dropping or duplicating work |
| Secret manager | Credentials, tokens, key references, secret versions | Restore bind/unbind and provider call capabilities |
| Deployment config | Provider account mappings, endpoints, feature flags, encryption key references | Start the application in the right environment |
| Queue/event system | Unprocessed messages, retention, and consumer offsets if needed | Resume background task processing |
| Artifacts/schema migrations | Application version, migration scripts, schema version | Run matching code against restored data |
| Required audit and logs | Administrative events, plan/configuration changes | Investigate and satisfy retention requirements |

Not every component needs to be backed up the same way. Queues can be configured for durable message retention; the database outbox can serve as the source of truth for replaying events; logs can live in a separate system. Clearly identify which components are sources of truth and which can be regenerated.

### Distinguishing broker data from provider resources

Backing up the broker database does not automatically back up the databases the broker provisioned for customers. The two scopes have different owners, retention, and recovery goals:

- **Broker control data:** mappings, configurations, operations, and binding records managed by the broker.
- **Customer service data:** actual data inside PostgreSQL, Redis, object storage, or resources provisioned by the broker.

The broker may call the provider to enable backups for customer resources, but that is a separate service capability. Backing up the broker's data store does not replace backing up customer resources; conversely, restoring a customer database does not restore the broker's management mappings.

## 3. Setting RPO and RTO targets

Two metrics turn recovery requirements into technical policy:

- **RPO (Recovery Point Objective):** the maximum acceptable amount of data loss, typically expressed in time. A 15-minute RPO means that during an incident, the latest recoverable data can lag by at most around 15 minutes.
- **RTO (Recovery Time Objective):** the target duration to restore the service to an operational state. A 2-hour RTO means the recovery procedure must bring the broker back online within 2 hours.

Illustrative example:

| Data | Target RPO | Target RTO | Rationale |
|---|---:|---:|---|
| Instance/binding/provider mapping | 5–15 minutes | 1–2 hours | Losing mappings can cost the broker control over resources |
| Operations and outbox | 1–5 minutes or log-based recovery | 1 hour | Must resume operations and avoid dropping jobs |
| Secrets and key material | Per policy, near-zero loss of active versions | 1–2 hours | Losing secrets can make bindings or provider access unrecoverable |
| Audit history | Per retention requirements | Per business requirements | Supports investigation and reconciliation |

These numbers are examples only. Operations teams must set targets based on instance count, operation throughput, customer impact, database capabilities, and infrastructure cost. RPO/RTO must be verified via restore drills; a frequent backup schedule alone does not prove targets are met.

## 4. Data store backup methods

### Logical backup

Logical backups export data at the schema/table/record level, such as `pg_dump` for PostgreSQL. It is useful when migrating data across database versions, selecting partial schemas, or inspecting data. Restores can be slow for large databases and must preserve restoration order for constraints, indexes, sequences, and extensions.

### Physical backup

Physical backups copy data files or volume snapshots in a database-supported manner. For PostgreSQL, tools like pgBackRest or WAL-G coordinate base backups and WAL archives for consistent recovery. This approach usually suits large databases requiring PITR, but must follow database version compatibility, storage layout, and the tool's recovery procedures.

### Snapshots from managed database services

If the broker uses a managed database, the vendor may provide automated snapshots, backup retention, and point-in-time recovery. Verify whether snapshots include databases, roles, extensions, encryption keys, and required settings. A data volume snapshot does not necessarily include every external database configuration.

### Replication does not replace backups

Replication maintains a near-real-time copy and shortens failover time when a node fails. However, logic bugs, accidental deletions, or ransomware encryption are replicated to replicas too. Therefore, independent backups, retention, and the ability to restore to a point in time before an incident are still mandatory.

| Method | Strengths | Limitations to note |
|---|---|---|
| Logical dump | Flexible, easy to move/select tables | Restores can be slow; must handle schemas/sequences/extensions |
| Physical/base backup | Efficient recovery for large databases | Dependent on version and recovery workflow |
| WAL/PITR | Recovers to a specific point in time | Requires valid base backups and continuous WAL archiving |
| Managed snapshot | Easy integration with cloud services | Dependent on provider capabilities and retention |
| Replica | Reduces downtime on node failure | Does not protect against logic errors or accidental deletes |

## 5. Backups consistent with running operations

The broker may be processing provisions or updates while a backup runs. If a database snapshot captures an operation record at one instant while the outbox/queue reflects another instant, restored data can be inconsistent.

Example:

1. Transaction creating `PROVISIONING` instance and outbox event commits.
2. Publisher sends the message to the queue.
3. Worker calls provider, and provider creates the resource.
4. Backup captures the database before the provider resource ID is saved.
5. On restore, the broker sees an operation needing processing without knowing the provider already created the resource.

This situation does not necessarily cause data loss if the worker has an idempotency key or provider resource tag for reconciliation. However, the design must proactively bridge the gap between database and provider.

Principles:

- Back up the database using mechanisms that guarantee database transaction consistency.
- Keep operation IDs, request fingerprints, outbox events, and provider references within the same consistent backup scope.
- Use transactions/outbox so operation state and job emission intent are recorded atomically in the database.
- Workers must be idempotent and able to query the provider before recreating resources after recovery.
- Do not treat the queue as the sole data source if messages can be regenerated from the outbox.
- Record the exact snapshot timestamp, WAL position/LSN, or checkpoint per the database tool to aid verification.

Do not halt the entire broker for every backup if the database supports consistent online backups. If snapshotting multiple systems without a shared transaction, define synchronization points, checkpoints, or a brief pause on accepting new operations.

## 6. Point-in-time recovery (PITR)

PITR allows restoring a database to a point in time right before an error occurred, such as immediately before a migration accidentally dropped a column or an admin action deleted a mapping record.

With PostgreSQL, PITR typically relies on a base backup and a continuous WAL stream. General workflow:

1. Select the most recent valid base backup.
2. Confirm that WAL archives cover the desired recovery window.
3. Restore the base backup into an isolated environment.
4. Configure recovery target time or target LSN.
5. Replay WAL up to the exact stop point.
6. Start the database in recovered state and verify data.
7. Reconcile operations that occurred after the recovery point before letting the broker accept requests.

An illustrative configuration for modern PostgreSQL can use `recovery_target_time` in `postgresql.conf`/`postgresql.auto.conf` alongside an appropriate `restore_command`. Syntax and file locations vary by version; consult documentation for your exact PostgreSQL version and chosen backup tool.

PITR cannot automatically recover secrets deleted in the secret manager, messages lost in queues, or provider resources deleted after the recovery point. Related systems must have compatible retention and recovery points.

## 7. Protecting backups and secrets

Backups typically contain tenant IDs, provider resource IDs, endpoints, configurations, and operation history. If they contain secrets or credentials, sensitivity is even higher than ordinary operational data.

Basic requirements:

- Encrypt backups in transit and at rest; manage encryption keys separately from the backup store.
- Restrict backup/restore permissions by dedicated roles; do not allow every operations account to read backups.
- Use immutable backups or object locks where appropriate to reduce deletion/tampering risks from compromised accounts.
- Store copies in a separate failure domain or account; consider cross-region copies if DR requires it.
- Verify checksums/integrity and alert when backup jobs fail.
- Never include secrets in backup filenames, logs, or manifests.
- Audit backup creation, downloads, decryption, and restores.
- Verify access permissions and key rotation capabilities; backups encrypted with a lost key may be unrecoverable.

### Restoring the secret store

If the broker database stores `secret_ref` while the secret manager operates separately, backups of both systems must coordinate. Store secret versions/references so after restore the broker can fetch the exact credentials. If the secret store cannot recover the exact version, you may need to rotate credentials at the provider and update binding records under a controlled workflow.

Do not back up secrets by exporting plaintext into the same directory as the database dump. Use the secret manager's supported backup feature or encrypted exports with separate keys, restricted access, and rehearsed restore procedures.

## 8. Safe restore workflow

Restoring is more than running a dump import command. The broker must be brought back to a state where it can manage resources without creating duplicates or revoking the wrong resources.

A general workflow:

1. **Declare incident and choose recovery point:** determine failure scope, target RPO, and the last trustworthy point in time.
2. **Isolate writes:** stop old replicas or workers from continuing to write to the database/queue being recovered.
3. **Restore data infrastructure:** create target database/cluster, restore backup, and replay WAL if using PITR.
4. **Restore secrets/configuration:** ensure keys, secret references, provider account mappings, and endpoints match.
5. **Verify schema:** verify migration version and compatibility with the broker artifact to run.
6. **Start in restricted mode:** keep provision/update/deprovision traffic closed; run read-only inspections and health checks.
7. **Reconcile:** compare instances, bindings, operations, and provider resources; identify work requiring continuation or repair.
8. **Recover queue/outbox:** replay missing events using idempotency keys; avoid concurrent processing of the same operation by old and new workers.
9. **Open traffic in a controlled manner:** enable workers and endpoints in order; monitor errors and latency.
10. **Record post-mortem:** log restore timestamp, backup ID, WAL target, data lost within RPO, and reconciliation actions.

Do not let workers run before the database, secrets, and provider credentials are ready. If a worker picks up a job while unable to read mappings, it can create duplicate resources or record incorrect states.

## 9. Reconciling with the provider after restore

The database is restored to a past point in time, while the provider may have continued changing after that point. For example, a database created after the PITR point still exists at the provider without a record in the broker. Conversely, the broker holds an `AVAILABLE` record while the resource was deleted after the backup timestamp.

Therefore, post-restore reconciliation is required:

- List instances and provider resource mappings in the broker database.
- Query the provider by resource ID, account, region, or broker-managed tags.
- Find provider resources carrying tag `broker-instance-id` without a corresponding mapping.
- Compare binding principals with binding records to uncover orphaned credentials.
- Inspect `IN_PROGRESS` operations and corresponding provider operation IDs.
- Do not auto-delete unrecognized resources; place them into an inspection state or an approved orphan cleanup process.
- Record reconciliation findings and execute repairs per discrepancy type.

When the broker database is restored backward in time, you cannot assume actions after that timestamp never occurred at the provider. Idempotency keys, resource tags, and provider operation references help establish reality. If the provider supports neither tag search nor status queries, maintain auxiliary logs/audits outside the main database to support recovery.

## 10. Designing safe schema changes

Data store schemas evolve when products add fields, change relationships, introduce new operation tables, or adjust how configurations are stored. A hazardous migration can prevent older broker versions from starting, break running workers' writes, or make application rollbacks incompatible with the database.

Every schema change should be evaluated across these dimensions:

- Can the new application version read legacy data?
- Can the old application version still run during a rolling deployment?
- Can workers and API replicas coexist during deployment?
- Will code rollback still work after the migration has run?
- Can backups/PITR restore to a schema understood by the recovery artifact?
- Does the migration lock large tables or cause downtime exceeding RTO?

### Expand–migrate–contract

For incompatible changes, split them into multiple phases:

1. **Expand:** add new columns/tables in a way that does not break old code; do not remove old structures yet.
2. **Deploy compatible code:** new code reads both old and new structures; dual-write if necessary.
3. **Migrate data:** backfill data in batches with checkpoints and retry support.
4. **Switch reads/writes:** switch the application to the new structure, monitoring data and errors.
5. **Contract:** only after all old code has stopped running and data is verified, drop old columns/tables in a later release.

```mermaid
flowchart LR
    A[Old schema] --> B[Expand: add new structure]
    B --> C[Code compatible with old and new]
    C --> D[Backfill data]
    D --> E[Switch reads/writes to new schema]
    E --> F[Monitor and verify]
    F --> G[Contract: drop old structure]
```

Do not merge expand and contract into a single migration if rolling deployments or rollbacks are required. An intermediate release lets old and new code coexist during the transition window.

## 11. Managing migrations with Flyway or Liquibase

Spring Boot can integrate Flyway or Liquibase to version schemas. Pick one tool as the primary migration manager for a database; avoid having two tools mutate the schema without strict coordination.

Flyway migration example:

```sql
-- V12__add_provider_resource_version.sql
ALTER TABLE provider_resource
    ADD COLUMN provider_version VARCHAR(128);
```

This is a relatively safe expand migration because it adds a nullable column. New code can read `null` for old records and write values for new resources. Only after data is backfilled and code has fully transitioned should you consider adding required constraints or dropping old fields.

Spring Boot configuration example:

```yaml
spring:
  flyway:
    enabled: true
    locations: classpath:db/migration
    validate-on-migrate: true
```

Do not run destructive migrations arbitrarily in an `ApplicationRunner` or service constructor. Use a migration tool with versioning, checksums, execution history, and dedicated database privileges. For production, evaluate migrations prior to deployment, especially operations that rewrite tables, build large indexes, or change column types.

## 12. Backfilling data with batches and checkpoints

When adding a new field such as `provider_account_id`, legacy records may need values derived from existing configuration or provider mappings. Backfills should run in batches rather than updating an entire large table inside one long transaction.

A batch process:

1. Select a slice of records ordered by an increasing key or partition.
2. Read a bounded count, e.g., 500–2,000 records per batch depending on load.
3. Compute the new value from verified data.
4. Update conditionally so newer changes are not overwritten.
5. Commit the batch and persist a checkpoint.
6. Record counts of succeeded, skipped, and errored records.
7. Retry failed batches from the checkpoint without duplicate updates.
8. Reconcile counts and completeness before switching the application to read the new field.

Do not fill in fake defaults merely to satisfy `NOT NULL`. If provider account or region cannot be inferred from legacy data, keep an `UNKNOWN`/`NEEDS_RECONCILIATION` status and resolve it separately instead of assigning a default account that could cause deleting the wrong resource.

## 13. Application compatibility during rolling deployments

In Kubernetes or Cloud Foundry, replicas running different versions can coexist during deployment. The schema must support both old and new versions until the rollout completes.

Example of adding `provider_resource_ref` to replace `provider_resource_id`:

- Release A: add the new column; old code keeps using the old column.
- Release B: code writes both columns, reads the new column if present, and falls back to the old column.
- Backfill: copy old data to the new column and verify.
- Release C: code reads/writes only the new column; the old column can still remain for a while.
- Release D: drop the old column after the rollback window closes.

When running multiple workers, ensure older workers do not overwrite new data in the old format. Use optimistic locking/version fields, feature flags, or deploy compatible workers before enabling producers to emit new message formats.

Messages in queues are also a form of schema. If a job payload changes, older consumers may fail to parse new messages. Version events, keep backward-compatible fields, and deploy consumers that understand the new format before producers emit new messages.

## 14. Application rollback and schema rollback

Rolling back code does not mean rolling back the database. After a migration has added data or new code has written to new columns, running a reverse migration can lose data or prevent older code from reading it.

Prefer forward-compatible migrations:

- Expand migrations do not delete legacy data.
- New code can operate against both pre- and post-migration schemas during transitions where feasible.
- On code rollback, the schema retains expanded structures so the older version keeps working.
- Contract the schema only when certain no rollback to a version using old structures is needed.
- For irreversible data changes, prepare backups/PITR and forward-fix procedures instead of assuming `down` migrations can run safely.

If restoring the database from backup, run the exact application artifact compatible with the restored schema before resuming migrations. Never boot the latest version against an older schema if it expects columns or constraints that do not yet exist.

## 15. Automated backup and restore testing

A successful backup job only shows the tool created a copy; it does not prove the copy can be restored. Periodically verify:

- Backups complete with valid checksums/integrity.
- WAL/archives or logs required for PITR have no gaps.
- Backups decrypt with available keys.
- Restoring into an isolated environment succeeds.
- Post-restore schema version is identified accurately.
- Counts and relationships of instance/binding/operation/provider mappings are reasonable.
- Secret references can be fetched or have a rotation plan.
- Compatible application instances can start and run read-only queries.
- Reconciliation inspects the provider without creating or deleting unintended resources.

Run restore drills on a schedule, such as monthly or quarterly depending on criticality and RPO/RTO. Drills should log actual elapsed time, recovered data point, discovered issues, and recovery duration. Re-test the procedure after every major schema change or backup tool change.

## 16. Example broker recovery runbook

A concise runbook can be structured as follows:

| Phase | Action | Exit criteria |
|---|---|---|
| 1. Contain | Pause mutating traffic and stop old workers | No more uncontrolled writes |
| 2. Assess | Select backup/PITR target, determine expected RPO | Recovery point approved |
| 3. Restore | Restore database, WAL, secrets/config, and queue/outbox | Essential data sources ready |
| 4. Validate | Check schema, constraints, counts, references, and decryption | Data is readable and links are valid |
| 5. Reconcile | Reconcile provider resources, bindings, and operations | Discrepancies classified with repair plan |
| 6. Resume | Start workers, open endpoints step by step | Broker handles new requests safely |
| 7. Observe | Monitor errors, backlogs, stuck operations, and orphan resources | System stable over observation window |
| 8. Record | Log backup ID, target time, actual RPO/RTO, and decisions | Recovery report and follow-up actions recorded |

During recovery, enable maintenance or read-only mode for catalog/diagnostic endpoints if the architecture supports it. Do not accept provision/update/deprovision before mappings are verified, as new mutations can corrupt state being recovered.

## 17. Organizing backup and migration config in Spring

Spring Boot manages datasource connections and can integrate Flyway/Liquibase, while database backups are normally handled by the database engine, managed database service, or operations tooling. Do not write a Java bean that copies data files of a running database itself.

A basic datasource configuration:

```yaml
spring:
  datasource:
    url: ${BROKER_DB_URL}
    username: ${BROKER_DB_USERNAME}
    password: ${BROKER_DB_PASSWORD}
  flyway:
    enabled: true
    locations: classpath:db/migration
```

Connection details come from a secret manager or platform-protected environment variables. Backup jobs should be managed outside the broker's request lifecycle, with least privilege and dedicated credentials. If using a managed database, configure retention/PITR in the provider's control plane and feed backup status into monitoring.

The application can expose readiness checks for database and secret dependencies. However, readiness checks must never automatically run restores or destructive migrations. Startup migrations must be controlled to prevent multiple replicas from applying incompatible schema changes concurrently.

## 18. Coordinating backups with outbox, queue, and workers

A broker may use a transactional outbox in the database alongside a separate message queue. When restoring the database to time T, the queue may hold messages published after T. If a worker processes such a message while the database lacks the corresponding operation record, it may fail to find the job or act erroneously.

Management techniques:

- Treat the database outbox as a regenerable job source; publishers emit only unmarked records.
- Use event IDs and operation IDs to deduplicate messages at consumers.
- After restore, pause consumers, inspect queue offsets/retention, and reconcile messages with operation records.
- For messages lacking operation records due to backward restore, route them to dead-letter or reconciliation instead of processing blindly.
- For operation records with unpublished outbox entries, the publisher replays them with idempotency keys.
- Never delete outbox rows before verifying retention policies and recoverability requirements are satisfied.

If the queue supports snapshot/restore, synchronize it with the database checkpoint. Otherwise, design consumers to tolerate duplicate, stale, and orphaned messages.

## 19. Common mistakes in backup, restore, and migration

**Backing up only the database while forgetting the secret store:** records hold secret references, yet credentials cannot be retrieved. Coordinate backups and secret keys/versions.

**Treating a replica as a backup:** accidental deletes or corruption get replicated. Maintain independent backups and PITR.

**Not testing restores:** backup files exist, yet fail to decrypt or lack WAL segments. Run periodic restore drills.

**Restoring the DB and immediately starting workers:** workers process messages mismatched with restored data. Pause consumers, validate, and reconcile first.

**Dropping old columns immediately upon deploying new code:** older replicas or rollbacks cannot function. Use expand–migrate–contract.

**Backfilling in one massive transaction:** locks tables for a long time, bloats WAL, and causes downtime. Run checkpointed batches and monitor load.

**Setting fake defaults for missing provider IDs:** can make the broker operate on the wrong account or resource. Keep a reconciliation-required state.

**Not checking message compatibility:** older worker versions fail to parse new events. Version payloads and deploy consumers before producers.

**Restoring old data while forgetting the provider moved ahead:** the broker trusts state in the backup without checking actual resources. Run reconciliation before opening mutating operations.

## 20. Testing backup, restore, and schema strategies

Maintain the following tests:

| Test | What to verify |
|---|---|
| Periodic backup | Artifact, checksum, timestamp, and retention are valid |
| Full restore | Database is restored and a compatible application starts cleanly |
| PITR | Restores to exact target time/LSN and post-target data does not appear |
| Secret recovery | Secret references and key versions can be retrieved or rotated safely |
| Operation recovery | Operations/outbox resume or reconcile cleanly without duplicate resources |
| Provider reconciliation | Mappings match real resources; orphans are safely classified |
| Expand migration | Old and new code coexist during rollout |
| Backfill retry | Re-running batches neither corrupts nor duplicates data |
| Contract migration | Old structures dropped only after no consumers rely on them |
| Application rollback | Older code still runs against the expanded schema |
| Queue recovery | Duplicate/stale/orphan messages are handled per policy |
| RPO/RTO drill | Recovery time and data recovery point meet set targets |

Run restore tests in isolated environments, never pointing provider adapters at production without strict controls. When rehearsing reconciliation, prefer report-only mode before permitting automated repairs or cleanups.

## 21. Operational checklist

Before taking a broker to production, operations teams must confirm:

- [ ] Cataloged database, outbox, queue, secrets, configuration, and audit data.
- [ ] Agreed on RPO/RTO with numbers backed by restore drills.
- [ ] Backups are encrypted, integrity-checked, and stored outside the primary failure domain.
- [ ] WAL/PITR or snapshot policies meet recovery targets.
- [ ] Secrets and encryption keys have dedicated backup/rotation/recovery plans.
- [ ] Restore runbook exists with assigned operator permissions.
- [ ] Workers/consumers can be paused and restarted in a controlled manner.
- [ ] Post-restore reconciliation verifies provider resources and bindings.
- [ ] Migrations are versioned, reviewed, and rolled out via expand–migrate–contract when needed.
- [ ] Backfills have batching, checkpoints, retries, and metrics.
- [ ] Queue events have versioning and idempotency/deduplication.
- [ ] Alerts exist for failed backups, WAL gaps, restore failures, schema drift, and stuck operations.

## 22. Implementation sequence for a service broker

When building a data strategy for `SPRING_CLOUD_SERVICE_BROKER`, follow this sequence:

1. Identify which data is the source of truth and which system owns each data type.
2. Set RPO/RTO for instance/binding mappings, operations, secrets, and audits.
3. Choose logical/physical backups, snapshots, and PITR suited to the database engine.
4. Set up encryption, retention, immutable copies, and restore permissions.
5. Write a restore runbook covering worker isolation, secret recovery, schema checks, and provider reconciliation.
6. Manage schemas with Flyway or Liquibase and review migrations prior to release.
7. Use expand–migrate–contract for changes that could impact old code or running workers.
8. Run backfills in checkpointed batches and verify data.
9. Test restore, PITR, queue recovery, provider reconciliation, and application rollback.
10. Document drill results, update RPO/RTO, and refine the runbook after every incident or major change.

A broker can only resume managing resources after an incident when mappings, operations, configuration, and secrets are recovered together consistently enough to reconcile with the provider. Backups restore the data store to a point in time; reconciliation confirms external reality; controlled migrations keep the application reading and writing across versions. These three pieces must be designed together for a service broker to operate sustainably.
