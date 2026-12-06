# Maintaining Compatibility When Multiple Application Versions Access Shared Data

During a Kubernetes deployment, Pods of old and new versions typically coexist for a period of time. The Deployment creates new Pods, waits for them to become Ready, and gradually scales down old Pods. Meanwhile, both versions may read from and write to the same database, cache, object storage, or message broker. Old workers and CronJobs may also keep running after the API has been updated.

If the new version changes the schema or data format in a way the old version does not understand, the rollout can fail even though every Pod is `Running`. For instance, new code might write a status value unrecognized by old code, rename a column while old Pods still query it, or write files in a new format while old workers only read the old format.

To deploy safely, application changes and data changes must be coordinated across multiple steps. The standard principle is **expand first, switch later, contract last** (expand-and-contract). During the transition window, old and new versions must both understand existing data as well as data written by the other version.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, this topic connects rolling updates, workload lifecycles, Jobs/workers, and data management. The objective is for learners to design schemas, migrations, and data contracts that tolerate multiple versions operating concurrently, even when rollouts pause or require rollback.

## 1. Why do multiple versions access data simultaneously?

An application on a cluster typically comprises multiple workload types:

- API Deployments serving user requests.
- Worker Deployments consuming messages from queues.
- One-off Jobs running backfills or batch processing.
- CronJobs running periodically for reconciliation, aggregation, or cleanup.
- Other consumers belonging to different services reading the same events or databases.

When updating a Deployment, only Pods belonging to that Deployment are gradually replaced. Workers, previously created Jobs, other consumers, or external clients may still run older versions. Furthermore, a rollout does not replace all Pods instantaneously.

~~~mermaid
flowchart TD
    C["Client requests"] --> S["Kubernetes Service"]
    S --> O["API Pods v1"]
    S --> N["API Pods v2"]
    O --> DB[("Shared database")]
    N --> DB
    W1["Worker v1"] --> DB
    W2["Worker v2"] --> DB
    J["Migration / batch Job"] --> DB
    DB --> Q[("Message broker")]
    Q --> W1
    Q --> W2
~~~

During the transition, API v1, API v2, and workers can all access the same data. Therefore, a migration that works solely with new code can still break old code.

### Compatibility has multiple dimensions

When evaluating a change, ask:

1. Can the old version read data written by the new version?
2. Can the new version read old data that has not yet been converted?
3. Can both versions write simultaneously without overwriting or losing updates?
4. Do old workers, Jobs, and consumers understand the new schema or events?
5. If binaries are rolled back, can the old version keep working with data created by the new version?

Testing only the new application against the new database is insufficient. Data states during the transition period must also be tested.

## 2. The reader and writer compatibility model

A useful way to reason about compatibility is separating read capability from write capability.

| Component | Question to answer |
|---|---|
| Old reader | Can it read both old data and new data? |
| New reader | Can it read old, un-backfilled data? |
| Old writer | Does it continue writing a format the new reader understands? |
| New writer | Does it write a format the old reader still understands? |

For example, the old application uses column `full_name`. The new application wants to switch to `display_name`.

- If a migration drops `full_name` immediately, the old application fails on queries.
- If the new application writes only `display_name` while the old application still reads `full_name`, the old version may display empty or stale values.
- If old writers remain after backfill and only update `full_name`, `display_name` can quickly go stale.

Compatibility must cover both read time and write time, not just table structure at deployment time.

### Backward and forward compatibility

- **Backward compatibility:** new code can read or process data created in the old format.
- **Forward compatibility:** old code can ignore or safely process data created in the new format.

With JSON or events, forward compatibility typically requires consumers to ignore unknown fields and not assume objects contain only a fixed set of fields. With databases, old code usually cannot ignore a dropped column or a new enum value if application logic uses exhaustive switch statements.

An additive change like adding a nullable column is usually easier to keep compatible than a destructive change like dropping a column, changing types, or altering the semantics of a live field.

## 3. Expand-and-contract: expand first, contract later

Expand-and-contract breaks a major change into multiple small releases. Each release keeps running versions able to continue accessing data.

Typical phases:

1. **Expand:** add new structures without removing old structures.
2. **Deploy compatibility:** release code that understands both old and new structures; write both formats when needed.
3. **Backfill:** convert legacy data in retryable batches.
4. **Switch reads:** move readers to the new structure after verifying data.
5. **Stop legacy writes:** ensure all writers have stopped updating the old structure.
6. **Contract:** in a later release, remove the old structure once no workload depends on it.

~~~mermaid
flowchart TD
    A["Schema v1 only"] --> B["Expand: add schema v2"]
    B --> C["Deploy bridge code"]
    C --> D["Backfill and verify"]
    D --> E["Switch reads to v2"]
    E --> F["Stop writes to v1"]
    F --> G["Contract: remove v1"]
~~~

Not every change requires six completely separate releases. However, each phase must have clear completion criteria and be safely stoppable. For high-risk changes, splitting across multiple releases limits blast radius and preserves a rollback path.

### Why not change schema and code simultaneously?

Kubernetes does not update all replicas atomically. During a rollout, some requests still hit old Pods. Old workers may be processing messages. An already created Job may still be running. If a migration destroys schema structures before all old workloads stop, they will access structures that no longer exist.

Expand-and-contract creates a window during which both old and new code can operate against a shared schema. Only after verifying no old readers or writers remain is legacy compatibility removed.

## 4. Example: safely renaming a column

Suppose the `customer` table currently has column `full_name`. The new version wants to use `display_name`.

### Step 1: Expand schema

Add the new column while keeping the old column:

~~~sql
ALTER TABLE customer
ADD COLUMN display_name TEXT;
~~~

This is an additive change. Old code continues querying and writing `full_name` normally. The new column can remain `NULL` during the transition.

For large tables, check lock duration and DDL impact specific to your database engine. Never run a migration that could hold a long table lock during peak traffic without testing it first on data of similar scale.

### Step 2: Deploy bridge version

The bridge version still treats `full_name` as the primary read source, but updates both columns in the same transaction when writing:

~~~sql
UPDATE customer
SET full_name = :name,
    display_name = :name
WHERE customer_id = :customer_id;
~~~

While the bridge version and old version coexist, the old version can still write `full_name` without updating `display_name`. Because the bridge still reads `full_name`, it does not yet depend on the new column that could be stale. Once all old Pods, workers, and Jobs have been replaced, every active writer populates both columns.

If old writers cannot be guaranteed to stop or external writers exist outside the cluster, add a temporary database synchronization mechanism (such as a well-designed, tested trigger with a removal plan) or keep legacy read logic until old write sources are confirmed gone.

### Step 3: Backfill legacy data

Migrate data in batches. Illustrative statement:

~~~sql
UPDATE customer
SET display_name = full_name
WHERE display_name IS NULL
  AND customer_id > :last_id
  AND customer_id <= :next_id;
~~~

ID range filtering chunks the work. The `display_name IS NULL` condition ensures re-runs do not overwrite newer values written by the bridge version. For large datasets, save checkpoints after each committed batch and rate-limit to avoid overloading the database.

If records can be modified concurrently, define an authoritative precedence rule. Never let a backfill overwrite a newer change. You can use a version column, `updated_at`, or specific comparison predicates; timestamps are only suitable if time sources and update semantics are sufficiently reliable.

### Step 4: Verify

Count missing rows and compare values:

~~~sql
SELECT COUNT(*)
FROM customer
WHERE display_name IS NULL;

SELECT customer_id, full_name, display_name
FROM customer
WHERE display_name IS DISTINCT FROM full_name
LIMIT 100;
~~~

These two queries only apply if both columns are expected to match at this stage. If transformation rules normalize or alter semantics, compare using the exact transformation expression rather than direct string equality.

### Step 5: Switch reads

Once backfill completes and all writers update both columns, deploy the version that reads `display_name`. During rollout, the bridge version still writes both columns, so new readers and the bridge version remain compatible.

~~~sql
SELECT customer_id, display_name
FROM customer
WHERE customer_id = :customer_id;
~~~

If a rollback to the bridge version is needed, `full_name` is still being updated so old code continues working.

### Step 6: Stop legacy writes and contract

Once all workloads run the version reading and writing the new schema, deploy the version that writes only `display_name`. Wait until no Pods, workers, CronJobs, consumers, operational scripts, or clients reference `full_name`. Only then drop the old column in a separate migration:

~~~sql
ALTER TABLE customer
DROP COLUMN full_name;
~~~

This is a destructive step and must happen only after confirming legacy dependencies are gone. Returning to a very old binary after this step would require a data-restoring migration or another compatible release; simply rolling back the Deployment does not restore a dropped column.

## 5. Dual reads and dual writes need explicit rules

Dual reads and dual writes are transition techniques, not default solutions for every schema change.

### Dual read

The application reads the new value if present, otherwise falls back to the old value:

~~~sql
SELECT COALESCE(display_name, full_name) AS effective_name
FROM customer
WHERE customer_id = :customer_id;
~~~

This helps when new data is not yet fully backfilled. However, if an old writer updates only `full_name` when `display_name` already has a value, the expression above will keep reading the old new-column value and ignore the newer update. Therefore, dual reads prioritizing the new column are only safe when old writers are no longer writing or legacy writes are synced.

### Dual write

Write both old and new structures within the same transaction if they reside in the same database:

~~~sql
BEGIN;

UPDATE customer
SET full_name = :name,
    display_name = :name
WHERE customer_id = :customer_id;

COMMIT;
~~~

If either update fails, the transaction rolls back both. Never perform two separate writes and assume both always succeed together.

If the two write targets belong to different systems, local transactions cannot guarantee both commit together. In that case, use an outbox, saga, idempotent retries, and reconciliation.

### Avoid prolonged dual writes

Dual writes add complexity:

- The two fields can drift if a non-compliant writer exists.
- Every writer must follow the dual-update rule.
- Code and schemas must maintain dual compatibility paths longer.
- Rollbacks must determine which field is authoritative.

Set exit criteria to end dual writes and remove legacy branches once no dependent consumers remain.

## 6. Changing data types and semantics

Renaming columns is not the only source of incompatibility. Changing data types, precision, or field meaning can also cause old versions to misinterpret data.

### Changing data types

For example, moving `amount` from an integer storing whole currency units to a decimal storing fractional currency units. Do not change type and meaning in a single deploy.

A safe path:

1. Add a new column with clearly defined type and unit.
2. Deploy code able to read both old and new columns.
3. Write new data using agreed conversion rules.
4. Backfill old values with tested conversions.
5. Compare sums, min/max, row counts, and edge cases.
6. Switch readers to the new column.
7. Stop writing the old column and drop it after dependencies end.

Never change units from dollars to cents or seconds to milliseconds while keeping the same field name. Names and schemas must reflect units, or the contract must be versioned.

### Adding enum values

Old code may use exhaustive switch/case statements and crash when encountering a new status. For example, order status adds `RETURN_REQUESTED`.

Safe sequence:

1. Deploy old/new readers able to handle or safely ignore the new status per policy.
2. Confirm all consumers support that status.
3. Only then allow writers to emit the new status.
4. Monitor parse errors and unknown status counts.

With PostgreSQL enum types, adding values is easier than removing or renaming them. If statuses change frequently, a lookup table or text with application-level validation can be more flexible, though compatibility rules still apply.

### Nulls, defaults, and data semantics

Adding a nullable column can expose new code to `NULL` in legacy rows. Determine:

- Does `NULL` mean unknown, uncomputed, not applicable, or empty?
- Is a default value accurate for all legacy records?
- Does new code handle `NULL` during backfill?
- When can a `NOT NULL` constraint safely be added?

Do not replace `NULL` with synthetic placeholder values like empty strings or `0` if those carry distinct business meanings.

## 7. Compatibility with JSON, messages, and event schemas

Databases are not the only place multiple versions access shared data. Messages can sit in queues for hours or days. Old consumers may read events produced by a newly rolled-out producer.

### Additive changes

Usually safer when:

- Adding optional fields.
- Keeping existing field names and meanings unchanged.
- Defining clear defaults or fallback rules.
- Consumers ignore unknown fields.
- Producers do not require old consumers to understand the new field to finish processing.

Example old event:

~~~json
{
  "eventId": "evt-2048",
  "orderId": "ord-42",
  "status": "PAID"
}
~~~

New event adding `currency`:

~~~json
{
  "eventId": "evt-2048",
  "orderId": "ord-42",
  "status": "PAID",
  "currency": "VND"
}
~~~

Old consumers can ignore `currency` if their logic does not require it. New consumers need a fallback or defined handling for old events lacking `currency`.

### Breaking changes

Renaming fields, changing types, deleting fields, changing semantics, or altering nested structures can break old consumers. Options include:

- Using a new event version.
- Maintaining two topics/contracts during transition.
- Having new consumers read both v1 and v2.
- Switching producers only after consumers support v2.
- Monitoring consumer lag and message retention before retiring v1.

Schema registries and compatibility checks can prevent producers from publishing schemas that violate policy. However, they do not replace business logic testing and do not guarantee consumers actually process the fields correctly.

### Events already sitting in queues

A new consumer may receive messages produced several versions earlier. Therefore, do not delete legacy parsers merely because the producer rollout finished. Remove v1 support only after:

- The queue holds no remaining v1 messages.
- DLQs and replay stores hold no v1 events needing processing.
- No old producers remain.
- Consumer groups and replay jobs have been verified.

## 8. Caches, sessions, and filesystem data

Caches can cause compatibility bugs even when the database schema is sound.

### Cache keys and serialized values

Old and new versions may read the same key while serializing objects in different structures. If v2 writes a new payload and v1 reads it, v1 may fail to parse or misread it.

Options:

- Version cache keys, e.g., `customer:v2:42`.
- Use schemas with optional fields and tolerant readers.
- Accept cache misses and repopulate from the source of truth.
- Dual-read during transition, bounded in duration.

TTL alone is not a complete compatibility mechanism. If old keys outlive the rollout, the new version can encounter old payloads; if new keys are written before old Pods stop, the old version can encounter new payloads.

### Sessions and tokens

Shared session stores must maintain schema compatibility between old and new versions. When adding fields, preserve defaults or fallbacks for old sessions. For major structural changes, version the session payload and support reading both versions during transition.

Never store sessions solely in Pod RAM if requests may route to other replicas or Pods may be replaced.

### Files and object storage

If old workers read file format v1 while new workers write v2, keep readers compatible or write to new object keys/versions. Store `formatVersion` metadata, use converters, and delete old files only after all consumers have migrated.

Never overwrite shared files with a new format if old processes still need to read them. Use immutable/versioned object keys and a pointer record that can be switched in a controlled manner.

## 9. Large data migrations: batching and resumability

Backfilling millions of records in a single large transaction can hold locks for a long time, generate heavy WAL/undo logs, increase replication lag, and degrade online requests. Split migrations into checkpointed batches.

A backfill worker can:

1. Read an ID range or partition.
2. Transform data according to deterministic rules.
3. Write results using conditional updates.
4. Commit the batch.
5. Persist the checkpoint after commit.
6. Advance to the next batch.

~~~mermaid
flowchart TD
    A["Read checkpoint"] --> B["Fetch next ID range"]
    B --> C["Transform records"]
    C --> D["Conditional update"]
    D --> E["Commit batch"]
    E --> F["Persist checkpoint"]
    F --> G{"More records?"}
    G -->|"Yes"| B
    G -->|"No"| H["Verify completion"]
~~~

### Migrations must be idempotent

If a worker crashes after committing a batch but before saving the checkpoint, that batch may run again. Conditional updates, unique keys, and deterministic transformations ensure re-runs do not corrupt data.

Never persist a checkpoint before a batch's side effects commit. If the checkpoint advances early, a new worker could skip untransformed records.

### Load throttling

- Limit batch size and concurrent worker count.
- Monitor CPU, I/O, lock wait, replication lag, and query latency.
- Pause backfills if system load exceeds thresholds.
- Ensure proper indexing for locating un-migrated records.
- Avoid massive update bursts that cause table bloat or hurt vacuuming.
- Test migrations on a dataset copy of similar scale before production.

With PostgreSQL, operations like `CREATE INDEX CONCURRENTLY` have special semantics and do not run inside regular transaction blocks. Consult documentation for your exact database version before choosing an online DDL approach.

## 10. Controlling concurrent writes across versions

Even when schemas are compatible, two versions can update the same record simultaneously. If both read the same value and write back, the later write can overwrite the earlier one.

### Optimistic concurrency

Use a version column for conditional updates:

~~~sql
UPDATE customer
SET display_name = :new_name,
    version = version + 1
WHERE customer_id = :customer_id
  AND version = :expected_version;
~~~

If zero rows are updated, the record was modified or no longer exists. The application must re-read and decide whether to retry, merge, or return a conflict.

The version column must be respected by every writer version. If an old writer updates data without checking/incrementing `version`, optimistic concurrency may fail to detect that update.

### Atomic updates and constraints

For counters or quantities, use atomic database updates rather than reading into RAM and writing back:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

Check the affected row count to verify sufficient stock. `CHECK` constraints can also be added so the database enforces invariants even while multiple application versions write concurrently.

### Transactions and update ordering

If a change spans multiple tables, use transactions to preserve database invariants. Choose an appropriate isolation level and define how deadlocks and serialization failures are handled. Never assume the order requests reach Pods equals commit order at the database.

If business logic requires ordering per account, order, or aggregate, use an authoritative sequence/version and validate it on write.

## 11. Kubernetes rollouts and coexistence windows

Deployment `RollingUpdate` lets old and new Pods run concurrently. `maxSurge` and `maxUnavailable` control extra Pods and unavailable Pods during updates, but do not create a database transaction.

For example, three replicas with `maxSurge: 1` and `maxUnavailable: 0` can keep three Ready Pods if the cluster has capacity and new Pods pass readiness. During this interval, v1 and v2 code can both process requests.

### Readiness does not verify schema compatibility

A readiness probe only indicates the Pod can receive traffic according to checks declared by the application. A Pod can be Ready while writing data that old workers cannot read. Contract tests and metrics are required to verify data compatibility.

### Account for workers and Jobs

When evaluating "are all old versions gone?", check:

- API Deployments and all old ReplicaSets.
- Worker Deployments/StatefulSets.
- Running Jobs or created Jobs that have not started yet.
- CronJobs and runs spawned from old templates.
- Consumer groups, connectors, or other services reading the same queue.
- Operational scripts and internal tools.

Disappearing old API Pods does not mean all old processes have stopped. Jobs can outlive an API rollout.

### Migration Jobs

Kubernetes Jobs can run migrations, provided permissions and concurrency are controlled. Avoid having every API Pod run the same migration on startup unless the migration has robust locking/serialization. A dedicated pipeline or migration Job usually makes ordering easier to control.

A migration Job should:

- Use an image pinned by version/digest.
- Have minimum required database privileges.
- Have appropriate timeouts and retries.
- Emit traceable logs/checkpoints.
- Use advisory locks or atomic claim mechanisms if two runs could overlap.
- Separate destructive DDL from new code deployment steps.

## 12. Rolling back after the schema has moved forward

Application rollback is not data rollback. Once the new version writes data using the new schema, the old binary may not understand those values.

### Preserving backward readability

During transition:

- Keep old columns and continue updating them as long as the old binary might still be launched.
- Do not emit new enum values before all old readers can handle them.
- Keep parsers for both old and new events.
- Retain old file formats or converters throughout the rollback window.
- Contract only after the rollback window closes and verification passes.

### Rollback or forward-fix?

| Situation | Potentially appropriate approach |
|---|---|
| New Pods fail, but schema only had additive expansion | Roll back binary to a compatible version |
| New data written, while old column is still dual-written | Can roll back to the bridge version |
| Old column already dropped | Needs a restorative migration or releasing new code compatible with current schema |
| v2 events emitted and old consumers fail to understand | Halt v2 producers, update consumers, or adapt events via a bridge |
| Data transformed incorrectly | Restore from backup/ledger or run a reconciled corrective migration |

Before contracting, establish exactly when the rollback window closes. If operations require the ability to revert to the old binary for 24 hours, do not drop the old column immediately after rollout succeeds.

## 13. Testing the compatibility matrix

Testing a single version against the new schema is not enough. Test the combinations that actually occur during rollout.

| Reader | Writer | Test question |
|---|---|---|
| v1 | v1 | Does existing behavior still work? |
| v1 | v2 | Does the old reader understand newly written data? |
| v2 | v1 | Does the new reader handle legacy or un-backfilled data? |
| v2 | v2 | Does the new version work properly after full cutover? |
| rollback v1 | data written by v2 | Can the binary be rolled back without read/write failures? |

Tests should include:

1. Running integration tests against the pre-migration schema and post-expand schema.
2. Contract testing the old reader with payloads created by the new writer.
3. Contract testing the new reader with legacy, un-backfilled data.
4. Rolling out v2 while v1 still handles requests and worker jobs.
5. Pausing a rollout midway and either resuming or rolling back.
6. Running backfills concurrently with requests updating records.
7. Replaying old events from queues and DLQs.
8. Running the migration Job twice to verify idempotency and locking.
9. Testing backup restore and verifying readability with expected versions.
10. Monitoring parse errors, `NULL`s, constraints, lock waits, and replication lag.

### N-1 and N+1 testing

Beyond testing v1 and v2, test version N-1 against the new schema and version N+1 against data produced by the current version. This catches overly tight migrations that block rollbacks or the next release.

## 14. Observability during transition

Migrations and rollouts require metrics to know when to advance phases.

| Metric | Signal to watch |
|---|---|
| Replicas by image/version | Are any old Pods or workers still running? |
| Request error rate | Are there parse errors, missing column errors, or constraint failures? |
| Database lock wait | Is DDL/backfill blocking requests? |
| Query latency | Is the migration slowing online queries? |
| Backfill progress | How many records remain un-migrated? |
| Data mismatch count | Are there inconsistencies between old and new data? |
| Consumer lag | Are old messages still queued for processing? |
| Unknown enum/schema count | Are consumers encountering unrecognized new values? |
| Cache miss/deserialization errors | Are payload conflicts occurring across versions? |
| Rollback readiness | Are the schema and data needed by the old binary still intact? |

Logs should record application version, migration version, correlation ID, and error category. Do not log sensitive payloads or secrets while debugging schemas.

## 15. Release workflow for data changes

A reference workflow:

1. **Inventory:** find every reader/writer of affected tables, events, caches, or files—including APIs, workers, Jobs, CronJobs, and external services.
2. **Design:** build the compatibility matrix and define the authoritative data source per phase.
3. **Expand:** add new columns, tables, fields, or event versions additively.
4. **Deploy bridge:** release code that reads old data and writes according to compatibility rules.
5. **Backfill:** migrate data in batches with checkpoints, safe retries, and load throttling.
6. **Verify:** compare row counts, checksums, invariants, and edge cases.
7. **Switch:** move readers to the new structure; monitor metrics and keep the rollback path open.
8. **Drain old versions:** confirm no old Pods, workers, Jobs, CronJobs, or consumers remain.
9. **Stop legacy writes:** stop updating legacy schemas/formats and observe for an additional period.
10. **Contract:** drop old structures in a separate migration after the rollback window closes.

Each phase should have stop conditions and a resumption plan. Never bundle large backfills, reader cutover, and column drops into the same deployment step.

## 16. Common misconceptions

**"Deployment rollouts replace all Pods at once."** `RollingUpdate` replaces Pods progressively; old and new versions can coexist and access data during the transition.

**"Adding a column is safe so old code does not need checking."** Adding columns is generally less disruptive than dropping them, but old code can still fail if constraints, defaults, or triggers alter write behavior.

**"Once backfill finishes, the old column can be dropped."** Old writers may keep updating the old column after backfill. Confirm all writers have moved and no data drift remains.

**"Dual read solves every case automatically."** If readers prefer the new column while old writers update only the old column, the new data can go stale. Clear authoritative rules and writer synchronization are required.

**"Dual writes are always atomic."** Only when both writes happen in the same transactional store. Writing across two independent systems requires an outbox, saga, or reconciliation.

**"A passing readiness probe means data is compatible."** Readiness only reflects serving checks coded into the application; it does not prove readers and writers across versions understand the same schema.

**"Rolling back the binary restores the database."** Deployment rollbacks do not undo committed migrations or side effects. Backward-compatible schemas, corrective migrations, or data restoration are needed.

**"Old CronJobs disappear automatically when the API rollout finishes."** Already created Jobs and scheduled workers may still use old images or logic. Inventory and drain them before contracting.

## 17. Checklist before changing a schema or data contract

| Question | Required condition |
|---|---|
| Who reads and writes this data? | List of APIs, workers, Jobs, CronJobs, consumers, and external clients |
| Can old versions read new data? | Contract tests or tolerant-reader rules |
| Can new versions read old data? | Fallback/backfill and `NULL` handling |
| Can concurrent writes across versions cause drift? | Atomic dual-write, controlled triggers, or clear authoritative source |
| Can the backfill be re-run? | Idempotent updates and post-commit checkpoints |
| Can the binary be rolled back? | Schema and data stay compatible throughout the rollback window |
| When can old structures be removed? | After all legacy writers/readers have stopped and been verified |
| Can drift be detected? | Metrics, data comparison, logs, and reconciliation |
| Has it been tested at near-production scale? | Tested DDL, locks, latency, and replication lag |

## 18. Self-check

1. Why can v1 and v2 Pods access the database concurrently during a rolling update?
2. Distinguish backward compatibility from forward compatibility using a reader/writer example.
3. Why should a new column be added before deploying code that uses it?
4. In the column-renaming example, why does the bridge version continue reading the old column while v1 is still running?
5. Why must backfills persist checkpoints after commit and support re-execution?
6. When can dual writes inside a single transaction guarantee atomicity, and when is an outbox or saga needed?
7. Why might a new reader prioritizing the new column read stale data if old writers still update the old column?
8. Why wait for old workers, Jobs, and CronJobs to finish before dropping the old schema?
9. An event adds a new enum value. In what order should consumers and producers be deployed?
10. Why does rolling back a Deployment not automatically restore migrated data?

Maintaining compatibility when multiple application versions access shared data requires coordinating code, schemas, events, and workload lifecycles. Expand the schema first, deploy bridge code, run resumable backfills, verify data, switch readers, and contract only once all legacy readers and writers have stopped. This approach lets Kubernetes roll out, scale, and self-heal while data preserves its meaning for every active version.
