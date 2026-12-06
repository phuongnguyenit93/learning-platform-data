# Maintaining Compatibility When Old and New Versions Share Data

## Learning Objectives

After this lesson, you will be able to:

- Explain why during **rolling deployments**, blue–green, canary, and rollback operations, V1 and V2 processes can **concurrently read and write the same data source**, even though each container is an isolated runtime instance.
- Distinguish **read compatibility**, **write compatibility**, **schema compatibility**, **protocol compatibility**, and **semantic compatibility** of data.
- Design a **compatibility matrix** for V1/V2 reader-writer pairs and identify preconditions for safe rollback.
- Apply **expand → migrate/backfill → switch traffic → contract** to database schemas, API/event contracts, and file formats.
- Analyze benefits and risks of **dual-read**, **dual-write**, source-of-truth precedence, synchronizing two fields, and legacy writes during transition windows.
- Manage changes involving **nullable/default columns**, constraints, indexes, schema migrations, locks, checkpointed backfills, and feature flags.
- Mitigate risks across JSON/Protobuf events, queue consumers, session/cache formats, idempotency, and multi-version concurrency.
- Distinguish **named volumes/bind mounts** from data consistency: Docker mounting the same path does not mean a database supports concurrent writers or a shared filesystem supports safe locking.
- Build release gates with contract tests, mixed-version tests, data integrity checks, monitoring, staged rollouts, and rollback drills.
- Practice on **Docker Compose + Python SQLite**: initialize a V1 schema, expand it so V1 and V2 both read/write, run interleaved traffic, roll back to V1 image, and verify data remains accessible.
- Recognize the limits of `docker compose up`, `docker service rollback`, and backup restores: **container/image rollback does not undo database migrations or committed writes**.
- Author a schema incompatibility incident runbook covering data preservation, single-writer control, backups, and roll-forward vs. rollback decisions.

## 1. Context: Deployments Usually Have a Mixed-Version Window

Suppose service `order-api` runs 6 replicas of V1. CI rolls out V2 in small batches:

~~~text
Before rollout: V1 V1 V1 V1 V1 V1
Batch 1:        V2 V1 V1 V1 V1 V1
Batch 2:        V2 V2 V1 V1 V1 V1
Batch 3:        V2 V2 V2 V1 V1 V1
...
After rollout:  V2 V2 V2 V2 V2 V2
~~~

All instances may connect to the **same database**, Redis, object storage, or message broker. During the mixed window, V1 and V2 **are not updated simultaneously in code logic**.

If V2 writes a structure V1 cannot read, users can hit errors **while the rollout is still underway**, before all replicas upgrade.

### Rollback Scenario

~~~text
V2 deploy -> changes data schema -> bug appears -> Docker rolls back to V1 image
                                                          |
                                                          v
                                                V1 must still read
                                                data written by V2
~~~

**Core point:** For rollback to work cleanly, it is not enough that **image V1 remains in the registry**; **current data must also remain within a contract V1 understands**.

## 2. "Sharing Data" Has Multiple Meanings

| Shared Data Source | Example | Risk During V1/V2 Mix |
| --- | --- | --- |
| **Relational database** | PostgreSQL, MySQL, lab SQLite. | Schema/constraint/type changes break legacy SQL; migration locks. |
| **Document database** | MongoDB documents with new fields. | Old reader fails to parse new fields/enums in JSON documents. |
| **Event stream** | Kafka topics, outbox events. | Old consumer hits new event type/version; log replay issues. |
| **Job queue** | V1/V2 workers pulling the same queue. | New job payloads, duplicate execution, idempotency gaps. |
| **Shared files/volume** | CSV/JSON files, PDFs, file-based state. | V2 writes new format, V1 fails to parse; locking/races. |
| **Cache** | Redis keys, serialized sessions. | V2 writes new format while V1 fetches the same key. |
| **Object storage** | Object keys and metadata. | V1 misreads new schema or deletes objects erroneously. |
| **Network API** | V1/V2 calling the same downstream service. | Request/response contract changes. |

Docker images, containers, overlay networks, named volumes, and Compose are **deployment mechanisms**. Data compatibility depends on **application/data contracts** across those layers; Docker does not validate migrations automatically.

## 3. Four Dimensions of Compatibility to Verify

A safe deployment requires more than "JSON parses without throwing."

| Dimension | Question | Failure Example |
| --- | --- | --- |
| **Read** | Can V1 read data written by V2? Can V2 read V1 data? | V2 writes new enum `PAUSED`, V1 only knows `NEW`/`DONE`. |
| **Write** | Do writers preserve fields other readers still require? | V2 stops populating column `name` while V1 still reads it. |
| **Schema/interface** | Are column/field types, nullability, constraints, and serialization compatible? | Renaming/dropping a column breaks legacy SQL queries. |
| **Semantic** | Does a field retain the exact same business meaning? | `amount` shifts from VND to cents while staying an integer. |

V2 being able to **read** V1 records does not automatically mean V1 can read records **written by V2**.

### Semantic Incompatibility Example

~~~json
{"amount": 100000, "currency": "VND"}
~~~

If V2 changes `amount` to smaller units or alters rounding conventions without changing the contract, data stays integer-typed yet readers miscalculate. **Never equate "valid schema" with "business safety."**

## 4. Backward Compatibility and Forward Compatibility

Terminology varies across ecosystems, so specify **reader/writer** roles clearly:

- **Backward-readable:** New reader V2 can process stored V1 data.
- **Forward-readable:** Old reader V1 can process data produced by V2 within the support window.
- **Write compatibility:** Each version's writer maintains fields still needed by surviving readers.
- **Bidirectional mixed-version compatibility:** Required V1/V2 read-write pairs all succeed during overlap.

### Compatibility Matrix

| Data Producer (Writer) | Reader V1 | Reader V2 |
| --- | --- | --- |
| **Writer V1** | Must PASS (baseline). | Must PASS so V2 can read existing data during rollout. |
| **Writer V2** | **Must PASS** during overlap/rollback window. | Must PASS for new functionality. |

If the **Writer V2 → Reader V1** cell fails, rolling back to V1 after V2 has written records may show "rollback succeeded" at container level while **business operations break**.

### Not Every Combination Needs to Remain Forever

Organizations can explicitly **close the rollback window** after completing a breaking migration. Once closed, document that V1 rollback is **no longer safe** and rely on roll-forward or data recovery plans instead. Never imply infinite rollback capability.

## 5. Timeline of a Release with Shared Data

~~~mermaid
flowchart LR
    PRE["V1 only<br/>schema S1"] --> EX["Expand schema<br/>S1 + optional fields"]
    EX --> MIX["Mixed V1/V2<br/>both read and write"]
    MIX --> BACK["Backfill data<br/>idempotent, measured"]
    BACK --> CUT["Switch reads and writers<br/>feature flags/gates"]
    CUT --> VERIFY["Prove no V1 consumers<br/>rollback window closed"]
    VERIFY --> CONTRACT["Contract schema<br/>remove legacy fields"]
~~~

**Expand** and **contract** typically belong to **two separate releases or phases**. Separating them ensures:

- V1 keeps running while the schema expands.
- V2 has time to read and write compatibly.
- Backfills run at controlled rates without choking the DB.
- If a V2 bug surfaces, the app can roll back without breaking V1's schema.
- Legacy fields are removed only once every dependent reader/writer is gone.

This is the **expand–migrate–contract** mindset, not an automatic Docker flag.

## 6. Why Is "Changing Schema and App in the Same Deploy" Risky?

Suppose V1 queries:

~~~sql
SELECT id, customer_name FROM orders;
~~~

V2 renames the column:

~~~sql
ALTER TABLE orders RENAME COLUMN customer_name TO buyer_name;
~~~

If the DDL runs **before every V1 instance stops**, V1 queries fail. If the DDL runs after V2 starts, V2 fails. Rolling back the image will not revert the DDL.

### Safer Expansion Approach

1. Add `buyer_name` as **nullable** (or with a safe default) without dropping `customer_name`.
2. Keep populating `customer_name` as long as V1 survives.
3. Teach V2 to read both fields under a consistent precedence rule.
4. Backfill legacy rows in checkpointed batches.
5. Confirm all writers and readers moved to the new contract.
6. Only then drop/rename the legacy column in the **contract phase**.

**No single SQL pattern is lock-free across every database engine.** Locking, DDL, concurrency, and constraint semantics differ across PostgreSQL, MySQL, SQLite, and versions.

## 7. Generally Safer Schema Changes

| Change | Compatibility Risk | Conditions |
| --- | --- | --- |
| Add nullable column | Usually low. | Readers select explicit columns; no `SELECT *` or positional mapping. |
| Add column with default | Low to moderate. | Default and DDL avoid unacceptable locks/table rewrites. |
| Add new table | Usually low. | Does not disturb existing data/contracts. |
| Add index | Usually supported; watch locking/time. | Use engine's online/concurrent syntax. |
| Add enum value | Can **break** V1 despite minimal schema change. | V1 must handle unknown enum values gracefully. |
| Change nullable → NOT NULL | Can break old writers. | All writers supply the field or DB supplies default; backfill complete. |
| Change column data type | High risk. | Requires staged migration and transitional read/write code. |
| Drop/rename column | High risk. | Zero V1 readers/writers remain needing that column. |
| Change field semantics | Very high risk even if type stays same. | Versioned contract and evidenced migration. |

**Adding a column is not completely "free":** ORMs mapping by column position, triggers, raw `INSERT INTO t VALUES (...)`, or `SELECT *` serializers can still break. Always list **explicit columns** in SQL to support schema evolution.

## 8. Setting Defaults and Nullability Without Breaking Old Writers

A V1 writer may execute:

~~~sql
INSERT INTO orders (id, customer_name) VALUES (?, ?);
~~~

If V2's migration adds:

~~~sql
ALTER TABLE orders ADD COLUMN customer_note TEXT NULL;
~~~

V1 still inserts rows cleanly with `customer_note` nullable. V2 reads it and treats `NULL` as "no note."

By contrast, adding:

~~~sql
-- Counterexample when V1 does not supply the new required field:
ALTER TABLE orders ADD COLUMN customer_note TEXT NOT NULL;
~~~

Depending on the DB/DDL, this statement fails immediately or leaves a schema where V1 inserts fail for omitting a required column without a default. **Never add `NOT NULL` or strict constraints while non-compliant legacy writers remain active.**

### A Default Is Not Always a Valid Business Value

Supplying `''`, `0`, or `UNKNOWN` just to satisfy DDL does not make that value semantically valid. Distinguish `NULL` ("unknown/unset") from meaningful domain values.

## 9. Beware of `SELECT *` and Positional Mapping

Legacy code:

~~~python
row = cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
order_id, customer_name = row
~~~

After `ADD COLUMN customer_note`, rows have **three columns** → unpacking into two variables crashes even though SQL succeeded.

Schema-evolution-friendly code:

~~~python
row = cursor.execute(
    "SELECT id, customer_name FROM orders WHERE id = ?",
    (order_id,),
).fetchone()
~~~

For writers:

~~~sql
-- Safer when columns may be added later:
INSERT INTO orders (id, customer_name) VALUES (?, ?);
~~~

Never write `INSERT INTO orders VALUES (?, ?)` on evolvable tables. In ORMs, check how entity mappings and generated SQL handle unknown columns during migrations.

## 10. Renaming a Field: Dual-Read Alone Is Not Enough, nor Is Naive Dual-Write

Suppose V1 uses `name` and V2 moves to `display_name`.

### Stages

~~~text
S1: name
S2 expanded: name + display_name
V1 readers/writers: use name
V2 readers:         resolve compatibly per explicit rule
V2 writers:         write both name and display_name in one transaction
S3 contract:        drop name once V1 is gone
~~~

A V2 update might run:

~~~sql
UPDATE users
SET name = :new_name, display_name = :new_name
WHERE id = :id;
~~~

**The hidden trap:** V1 continues updating **only `name`**, leaving `display_name` with an older value → the two columns diverge. If V2 reads `COALESCE(display_name, name)`, it favors the stale `display_name`.

### Three Options Depending on System Constraints

1. **Keep `name` as source of truth during overlap:** V2 still reads `name` while dual-writing `display_name`, then backfills and switches read authority after V1 retires.
2. **DB trigger/central writer** keeps both fields synced across all writers—must benchmark latency, locks, recursion, and migration ownership.
3. **Staged cutover:** retire V1 first, run a final backfill, then switch V2 to read `display_name` behind a gate preventing V1 from returning.

**Never pick dual-read fallback order casually.** Explicitly define source of truth, conflict resolution, and **old-writer** behavior.

## 11. Dual-Write Risks Partial Success

If V2 updates two separate stores:

~~~text
Write database A -> succeeds
Write cache/event store B -> fails
~~~

there is no shared ACID transaction across two plain API calls. Design appropriately:

- Same database: update columns/tables in a single transaction where feasible.
- Separate services/queues: transactional outbox, idempotent consumers, retries, and compensation.
- Reconciliation jobs to detect and repair divergence.
- Metrics such as `dual_write_failure` / outbox lag to detect drift during migration.
- Switch readers to the new store only after completeness evidence passes.

**Never call two sequential writes an "atomic dual-write."** Use a proven transaction/consistency model.

## 12. Backfill: Migrating Historical Data While Serving Live Traffic

Backfilling populates or transforms existing rows for the new schema, for instance:

~~~sql
-- Conceptual illustration, not a production script to run as-is.
UPDATE users
SET display_name = name
WHERE display_name IS NULL;
~~~

On tiny tables this may work simply. With tens of millions of rows and live V1 writers:

- One giant transaction can hold locks and spike WAL/replication lag.
- If V1 updates `name` mid-backfill, `display_name` goes stale.
- Retries must not overwrite newer valid updates.
- Backfills require checkpoints, batch sizing, bounded retries, and idempotency.

### Safer Procedure

1. Capture baseline data quality/counts and take a consistent backup/snapshot.
2. Process batches using primary-key/keyset pagination rather than unbounded `OFFSET`.
3. Update with preconditions/CAS/version checks or clear authority rules.
4. Track processed/error/lag metrics and support pause/resume.
5. Once old writers retire, run final reconciliation and verify invariants.
6. Switch read authority only after data-quality gates pass.

**Never design a migration that deletes legacy data while both versions still read it.**

## 13. Contract Phase: The Most Dangerous Step If V1 Rollback Might Still Be Needed

`Contract` removes legacy structures:

- Drop `name` or finalize renaming to `display_name`.
- Drop backward-compatibility columns/tables.
- Remove parsers for old event versions.
- Change file formats in ways legacy tools cannot read.
- Switch Redis key/session namespaces and purge old keys.

**Preconditions before contracting** go beyond "V2 finished deploying":

- Zero active V1 replicas, background workers, batch jobs, scheduled tasks, or old cron jobs remain.
- Queues/replay logs within retention contain no messages targeting V1 schemas/consumers.
- Confirmed no legacy mobile/third-party clients still depend on the old contract where applicable.
- V1 rollback policy closed/updated; image retention and runbooks match.
- New data verified complete, reconciled, and backup/restore tested.

If a V1 weekly job wakes up seven days later, it can **break new data logic** even though V2's initial rollout looked spotless.

## 14. Versioned Data Contracts: Not Every Change Needs a Rename

Messages can carry `schema_version` or `event_version`:

~~~json
{
  "event_type": "order.updated",
  "event_version": 1,
  "event_id": "event-42",
  "order_id": "order-7",
  "status": "PAID"
}
~~~

V2 wants to add a field:

~~~json
{
  "event_type": "order.updated",
  "event_version": 1,
  "event_id": "event-43",
  "order_id": "order-7",
  "status": "PAID",
  "delivery_eta": null
}
~~~

If V1's schema **ignores unknown fields** and does not treat `delivery_eta` as mandatory, both records fit the same contract version. If V1's parser **rejects unknown fields**, even an additive field breaks compatibility.

### When to Bump the Major/Event Version?

- Changing the meaning of `status`/`amount` or measurement units.
- Dropping/renaming a required field old readers expect.
- Altering nesting or cardinality in ways old parsers reject.
- Changing encoding/serialization conventions without fallback.

**Never bump `event_version` and hope old consumers magically understand it.** Provide routing, parser branches, translators, or version-specific topics/queues.

## 15. JSON/Avro/Protobuf: Field-Addition Tolerance Depends on the Parser

| Format/Protocol | Rules to Verify |
| --- | --- |
| JSON | Do readers ignore unknown fields? Require all known fields? Handle `null`/new enums? |
| Protobuf | Preserve field numbers, never reuse deleted numbers, check wire types/`oneof`/presence. |
| Avro | Writer/reader schema resolution, field defaults, union evolution, schema registry compatibility mode. |
| CSV | Adding columns breaks positional or column-count-based parsers. |
| XML | XSD/namespaces/versioning, handling unknown elements. |
| Custom binary | Magic header/version bytes, checksums/lengths, skipping unknown sections. |

### Protobuf Caution

Never change the meaning or reuse a field number for another type/purpose. Mark retired numbers/names as `reserved` where appropriate and test with real serialized binaries across versions.

### JSON Enum Caution

An old parser may tolerate unknown object keys yet **crash on unknown enum values**. For instance, `status="PAUSED"` needs a safe fallback or versioned contract—never map it arbitrarily to `COMPLETED`.

## 16. Message Queues: New Data Can Reach Old Consumers

During a rolling worker update:

~~~text
Producer V2 --[job-v2 payload]--> Queue
                                    |
                     +--------------+-----------+
                     |                          |
               Consumer V1                 Consumer V2
~~~

In competing-consumer queues, **any eligible worker can pull the new job**. V1 may fail to parse messages produced by V2.

### Compatibility Strategies

- Keep shared message schemas compatible until all V1 consumers retire.
- Include `schema_version` and compatibility handlers.
- Separate queues/topics by version where clear boundaries and accurate routing exist.
- Use consumer groups/blue–green with controlled traffic draining.
- Test replaying both old and new events; retention often outlives deployment overlap.

**Never set unbounded queue retries when V1 hits an unrecognized message.** That creates poison-message loops, DLQ churn, and starves valid jobs.

## 17. Idempotency When V1/V2 and Rollbacks Coexist

If V2 processes a job and crashes before ACKing, the queue **redelivers** it—possibly to V1. If both versions execute non-idempotent side effects:

- Notifications fire twice.
- Payments charge twice.
- Records overwrite out of order.
- Duplicate audit events appear.

### Safe Processing Contract

1. Every business operation uses an idempotency key stable across retries and versions.
2. Database enforces unique constraints or a transactional inbox/outbox keyed by business identity.
3. Consumers verify processed status in the **same transaction** as data changes where feasible.
4. State transitions enforce preconditions rather than blind `UPDATE ... WHERE id=?`.
5. V1 and V2 agree on how idempotency keys and event IDs are interpreted.

**Rolling updates do not give applications exactly-once semantics.** Orchestrators manage tasks/containers; delivery, retries, and business effects remain application responsibilities.

## 18. Caches and Sessions: Often-Overlooked Shared Data

V1 may store in Redis:

~~~text
Key: session:user-123
Value: {"name":"Lan","roles":["user"]}
~~~

V2 changes the format:

~~~text
Key: session:user-123
Value: {"subject":{"id":"user-123"},"permissions":{"role":"user"}}
~~~

If V1 and V2 share `session:user-123`, V1 can hit parse errors or falsely invalidate active user sessions mid-rollout.

### Mitigation Options

- **Versioned cache keys:** `session:v1:*` and `session:v2:*` with transition handling.
- **Compatible value schemas:** additive optional fields, keeping old keys during overlap.
- **Reader fallbacks:** distinguish formats via explicit version/headers.
- **Safe cache invalidation:** plan around logout/session disruption, TTLs, and rollbacks.
- **Avoid serializing raw internal object classes** when V1/V2 change class structure.

Being able to flush/rebuild a cache does not make wiping all live production sessions harmless. Evaluate user impact and auth/session security.

## 19. File Formats on Named Volumes and Bind Mounts

Container V1 writes JSON to `/data/state.json`; V2 reads/writes the same file via a named volume. If V2 changes representation from:

~~~json
{
  "format_version": 1,
  "records": [
    {"id": 1, "name": "item-A"}
  ]
}
~~~

to:

~~~json
{
  "format_version": 2,
  "items_by_id": {
    "1": {"display_name": "item-A"}
  }
}
~~~

V1 breaks if its parser expects `records[]`. **Sharing a mount path does not mean two binaries share the same data contract.**

### Recommendations

1. Include `format_version`/magic headers and validate before parsing.
2. Let V2 read the legacy format during overlap.
3. Before V2 writes the new format, verify no V1 readers remain or maintain a dual-format bridge.
4. Keep backups/snapshots and checksums when migrating files.
5. Never overwrite the original file in place while V1 still needs it; use staging files or versioned paths.

**Never run an in-place file migration that destroys the old format during an unrecoverable rollout.**

## 20. File Locking and Atomicity: Shared Volumes Do Not Provide Concurrency Control

If two containers open the same file for writing:

~~~text
V1 reads revision=10 ─────── writes revision=11
V2    reads revision=10 ───────── writes revision=11 from different content
~~~

a **lost update** occurs. Default named volumes usually map to ordinary host filesystems; Docker **provides neither transactions nor distributed locking** for application files.

### Single-File Write Safeguards

- Write to a temp file on the same filesystem, `fsync` as needed, and perform an **atomic rename/replace** per filesystem semantics.
- Use OS/file locks if the filesystem supports them and all writers obey them.
- Track revision numbers / optimistic concurrency (compare-and-swap) to detect lost updates.
- Keep formats readable by V1/V2; avoid truncating in place mid-write.
- On network filesystems, verify **locking, rename, cache consistency**, and failure semantics—never assume local Linux behavior.

**Atomic rename solves only partial writes**, not stale reads, lost updates, or multi-writer business conflicts.

## 21. Databases on Volumes: Never Open Two Independent DB Engines on One Data Directory

Docker Compose/Swarm makes it easy to mount the same named volume into two containers:

~~~yaml
services:
  db_old:
    image: postgres:VERSION_OLD
    volumes:
      - pgdata:/var/lib/postgresql/data

  db_new:
    image: postgres:VERSION_NEW
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
~~~

This is a **dangerous counterexample**—do not run it. Two PostgreSQL servers must never write concurrently to **one data directory** simply because they mount the same volume. Major-version DB upgrades require dedicated migration tools/replication and format validation.

### Common Safe Pattern

~~~text
App V1 ──┐
         ├─ TCP/database protocol ──> single valid DB service
App V2 ──┘                              |
                                       +-- DB-managed data volume
~~~

**Here V1/V2 are application containers**, not two database engines opening shared data files. Databases provide transactions, locks, isolation, and schema migrations to coordinate multiple clients.

### Exceptions Still Require Explicit Verification

Some databases or storage engines support clustering/replication/sharding via **dedicated HA protocols**. Never assume two containers mounting a volume form a safe cluster.

## 22. Docker Swarm and Storage Locality

Swarm can schedule V1 and V2 tasks onto different nodes. With Docker's default `local` volume driver, the same volume name on two nodes **does not share the same bytes**.

~~~text
Node A: local volume app-data -> dataset A
Node B: local volume app-data -> dataset B

Swarm reschedules task from A to B:
  app sees completely different data despite the same mount name.
~~~

### Requirements for Shared State

- Use a network-accessible managed/HA database service or an appropriate storage plugin.
- When file volumes are unavoidable, enforce node placement/affinity and verified shared filesystem semantics.
- Inspect `docker service ps`, `docker service inspect`, volume drivers/options, and app data paths.
- Never treat rolling updates or rescheduling as **automatic volume migration**.
- Manage backups, snapshots, failover, and fencing to prevent split-brain.

**Both data contract compatibility and pointing to the right storage backend must hold.** A compatible schema does no good if a new task lands on an empty storage source.

## 23. Database Concurrency Control: Optimistic Locking

Two versions updating the same record:

~~~text
V1 reads balance = 100, row_version = 7
V2 reads balance = 100, row_version = 7
V2 writes balance = 90, row_version = 8
V1 tries to write balance = 105 based on stale read
~~~

If V1 updates unconditionally, it silently overwrites V2's change. Optimistic concurrency catches this:

~~~sql
UPDATE accounts
SET balance = :new_balance,
    row_version = row_version + 1
WHERE id = :id
  AND row_version = :expected_version;
~~~

If affected rows = 0, the app reloads and decides to retry, merge, or surface a conflict per business logic; **never retry infinitely** or overwrite blindly.

### Caution

This illustrates **synchronized record updates**, not full financial ledger design. Monetary/ledger systems need strict invariants, transaction isolation, decimal precision, and auditing.

Both V1 and V2 must honor the **same concurrency protocol**. If only V2 checks `row_version` while V1 writes unconditionally, optimistic locking **does not fully protect** against lost updates.

## 24. Migration Ownership: One Coordinator for Schema Changes

Common mistake: every replica runs migrations on startup:

~~~text
Replica V2-A startup -> ALTER TABLE ...
Replica V2-B startup -> ALTER TABLE ...
Replica V2-C startup -> ALTER TABLE ...
~~~

Concurrent schema changes risk race conditions, lock contention, deadlocks, startup failures, or out-of-order execution.

### Better Organization

- Dedicated CI/CD migration job or a **reliable leader/lock mechanism**.
- Migration framework tracking a **schema version table**, checksums, and DB-backed locks.
- Migrations reviewed and applied **before V2 app rollout** when the expand phase requires it.
- Retries checked for **idempotency** and applied state.
- Single migration owner; V1/V2 app startups never run destructive DDL.

**Never use a homebrew `migration.lock` file on a Docker volume as a multi-host distributed lock** without verifying filesystem/consistency guarantees.

## 25. DDL and Transactions Are Database-Engine-Dependent

| Migration Task | Risk |
| --- | --- |
| Add nullable column | Usually fast; depending on engine/version, still acquires metadata/table locks. |
| Add index | Can block writers; many DBs offer online/concurrent syntax. |
| Rewrite column type | Often forces full table rewrite with heavy I/O and locks. |
| Add `NOT NULL` | Requires backfill and verifying all live writers populate it. |
| Rename/drop column | Breaks old readers/writers; data rollback is not automatic. |
| Large backfill | WAL/redo spikes, replication lag, transaction bloat. |
| Dual-write triggers | Extra write latency, recursion/consistency hazards. |

Never assume every DDL statement is transactional or lock-free: **PostgreSQL, MySQL, SQLite, and their versions** behave differently.

### Pre-DDL Release Gate

1. Identify exact DB engine/version, table size, peak traffic, and replication state.
2. Evaluate locking/online DDL options and true rollback feasibility.
3. Have a consistent backup/snapshot with restore tested in isolation.
4. Benchmark/dry-run against representative data volumes.
5. Monitor migration progress, DB load, and query latency.
6. Never run a destructive `ALTER TABLE` in production just to "see if Swarm rollback rescues it."

## 26. Feature Flags: Unlocking Features After Data Is Ready

V2 can deploy with **the feature disabled** so new readers/writers stay inactive initially:

~~~text
T0: Deploy V2 code, NEW_FORMAT_WRITE=false
T1: Expanded schema verified
T2: Backfill legacy records, measure quality
T3: Read-from-new in canary with fallback
T4: Write-new/dual-write per reviewed protocol
T5: All V1 instances retired
T6: Remove compatibility code in a later release
~~~

### Mitigating Toggle Risks

- Every flag needs a clear **owner, expiry, and kill-switch behavior**.
- When disabled, V2 must still write V1-readable data if rollback remains open.
- Avoid toggling flags mid-transaction in ways that leave partial state.
- Record flag states in release records/runbooks to reproduce bugs.
- Test both ON and OFF states against real persisted schemas.

**Turning a flag "off" does not undo data already written.** Records/events created under the new format persist and may need reconciliation.

## 27. Canaries and Phased Rollouts

Docker Swarm offers `update-parallelism`/`update-delay`, whereas standalone Compose recreates services rather than acting as a full canary engine. Regardless of tooling:

~~~text
1. Apply additive schema migration
2. Smoke test V1 against expanded schema
3. Deploy V2 (new-write feature flag OFF)
4. Route a small % of traffic to V2 where infra supports it
5. Verify old/new reads/writes on representative records
6. Expand V2 traffic while watching errors and data invariants
7. Retire V1 and delayed/background workers
8. Backfill/reconcile, close rollback window by approval
9. Contract schema in a later release
~~~

### Do Not Confuse Replica Count with Traffic Share

One V2 replica out of 10 does not necessarily receive 10% of requests. Sticky sessions, LB hashing, routing rules, and request durations skew distribution.

For precise canary traffic control, use a load balancer, proxy, service mesh, or metric-gated release controller; **Swarm update policies do not evaluate business SLOs**.

## 28. `start-first` and Overlap: Compatibility Becomes Mandatory

Swarm:

```yaml
deploy:
  update_config:
    parallelism: 1
    order: start-first
    failure_action: rollback
```

`start-first` starts the new task before stopping the old task (when resources/ports permit), creating an explicit **V1/V2 overlap**. That improves availability while making data compatibility critical.

`stop-first` avoids overlap within **a single replica slot**, yet across multiple replicas, V1 and V2 still coexist between batches.

**Never pick `stop-first` to "dodge" schema compatibility** if you have multiple replicas, background workers, or older external clients.

### For Stateful Applications

`start-first` can create two concurrent writers. If a DB or file format requires an exclusive writer or non-idempotent side effects, enforce singleton leadership, lock fencing, and explicit handoff protocols.

## 29. Healthchecks, Readiness, and Data Contracts

A `RUNNING` or `healthy` task does not prove schema compatibility. For example, V1's health endpoint:

~~~text
GET /health -> 200
~~~

succeeds while the business query:

~~~sql
SELECT customer_name FROM orders;
~~~

fails after V2 dropped the column. The healthcheck missed the data contract.

### Health Design

| Probe | Example | Limitation |
| --- | --- | --- |
| Liveness | Process alive, event loop responds. | Misses schema incompatibilities. |
| Readiness | Connects to DB, runs minimal safe schema/version check. | Must avoid destructive queries or DB overload. |
| Synthetic business test | Reads/writes an isolated test record via controlled API. | Can create side effects; must clean up and protect data. |
| Data invariant monitor | Row counts, valid statuses, dual-write divergence. | Needs baselines, sampling, and consistency awareness. |

**Never let healthchecks run migrations or mutate production data.** Swarm lacks full Kubernetes-style readiness probe gating; combine external routing/metrics with update windows.

## 30. Container/Image Rollback Differs from Data Rollback

~~~mermaid
flowchart TD
    INC["V2 causes errors"] --> Q{"Can V1 safely read/write<br/>current schema/data?"}
    Q -->|"Yes, tested"| R["Roll back service image/config to V1<br/>per rollout policy"]
    Q -->|"No / unsure"| S["Stop data-breaking changes,<br/>incident & data owner triage"]
    R --> V["Verify data invariants + SLO"]
    S --> T{"Safe compatible<br/>fix-forward plan exists?"}
    T -->|"Yes"| F["Fix-forward V2 or hotfix"]
    T -->|"No"| B["Approved database-native<br/>recovery/restore plan"]
    F --> V
    B --> V
~~~

### What Docker Can Roll Back

- Compose: apply previous image/config in a new deploy, recreating containers.
- Swarm: `docker service rollback` reverts to the **previous service specification** (when available) per rollback policy.
- Host storage: Docker volumes **retain bytes already written**; reverting the image does not revert those bytes.

### What Docker Does Not Automatically Do

- Undo data migrations/DDL.
- Restore deleted rows/files.
- Reverse payment charges, emails, or ACKed jobs.
- Fix message formats already published to queues.
- Resolve divergence between dual-written schemas.
- Validate post-rollback business consistency.

**Rolling back can fix a code bug while worsening data corruption** if V1 violates new invariants. When unsure, freeze changes and evaluate fix-forward vs. data recovery.

## 31. Pin Image Digests and Track Migration Versions in Release Records

Traceability for data-changing rollouts requires more than `app:stable`:

~~~yaml
# Illustrates an internal release record, not a Docker Compose schema.
service: order-api
release: "2.3.0"
source_revision: "FULL_GIT_COMMIT_ID"
image_ref: "registry.example.org/team/order-api@sha256:ACTUAL_DIGEST"
data_contract:
  schema_before: "S1"
  schema_after_expand: "S2-additive"
  minimum_reader_version: "1.x"
  supports_rollback_to: "1.9.x"
  contract_cleanup_not_before: "approved-release-gate"
deployment:
  environment: staging
  owner: team-orders
  migration_job_id: "MIGRATION_RUN_ID"
  backfill_state: pending
~~~

`ACTUAL_DIGEST`, `FULL_GIT_COMMIT_ID`, and `MIGRATION_RUN_ID` are **placeholders**. A registry digest pins the image artifact, yet does not reveal which schema version currently sits in the database.

### Useful Release Ledger Fields

Record:

- Image digests (V1/V2), source revisions, environment, and timestamps.
- Migration IDs/checksums and DB engine version.
- Data contract version and compatibility matrix PASS/FAIL.
- Feature flag states and traffic gate decisions.
- Backup/snapshot IDs and restore test evidence as needed.
- SLO and data-invariant check outcomes.

**Rollback plans require both halves:** the old artifact remains available **and** the active data contract still permits it to run.

## 32. CI/CD Compatibility Gates Before Deployment

### Minimum Matrix

| Test Condition | Purpose |
| --- | --- |
| V1 + schema S1 | Baseline non-regression. |
| V1 + additive schema S2 | V1 survives the expand migration. |
| V2 + data created by V1 | V2 reads legacy data. |
| V2 writer → V1 reader | Rollback and overlap safety. |
| V1 writer → V2 reader | Old instances still writing during mixed rollout. |
| V1/V2 concurrency | Catch races, lost updates, locks, dual-write drift. |
| V2 rollback → V1 + S2 | Revert code **without reverting DB schema**. |
| Delayed V1 job/queue consumer | Legacy jobs do not crash on new contracts. |
| V2 + new fields enabled | Isolate features enabled only after retire gate. |
| Backup/restore drill | Recovery option when data is no longer backward-compatible. |

### Pipeline Structure

~~~text
Build V1/V2 test images by pinned digest
         |
         v
Create ephemeral test database with S1 + representative fixtures
         |
         v
Apply additive migration S1 -> S2
         |
         v
Run V1/V2 matrix reads + writes + concurrency tests
         |
         v
Simulate rollback V2 -> V1 against SAME database state
         |
         v
Schema contract checks + business invariants
         |
         v
Approve progressive deployment with observability
~~~

CI does not run against production databases; use ephemeral test DBs with synthetic or properly anonymized datasets on matching DB engine versions.

### Recommended Hard Gate

If **V1 cannot read data written by V2** while policy still requires V1 rollback, **FAIL** the deployment or disable the new-format write flag until the rollback window closes.

## 33. Lab A — Goal, Scope, and Safety Warnings

This lab simulates two app versions V1 and V2 accessing a shared **SQLite database file** on a Docker named volume. V1 knows only the `name` column; V2 expands the schema with a nullable `note` column, reads legacy rows, and writes the new field.

~~~text
Local Docker Compose:
  v1 image ─────┐
                ├─ /data/items.db -> named volume compat006demo_data
  v2 image ─────┘

Lab sequence: V1 write -> expand -> V2 read/write -> V1 read/write -> V2 read
~~~

**Important:** These are **two application images**, not two concurrent SQLite server processes sharing a file. Each one-shot command opens SQLite, runs one operation, and exits. **Do not run concurrent writer processes in this lab**; steps execute sequentially to verify the schema contract.

### Prerequisites

- Authorized lab Docker Engine/Desktop running **Linux containers**.
- Docker Compose plugin supporting `docker compose build` and `docker compose run`.
- Ability to pull `python:3.12-alpine` with adequate disk space.
- Docker context is **not production or a shared remote environment**.
- Uses only Docker's default **local named volume** on one Engine/host—never NFS or distributed filesystems.
- Project name `compat006demo` and image tags `compat006demo:v1`/`:v2` do not collide with existing workloads.
- No real databases, tokens, host bind mounts, published ports, or runtime container networking.
- Delete volumes only after confirming it is strictly the **lab volume with dummy data**; never run global prunes.

### Explicit Limitations

SQLite is used because it ships in Python's standard library and suffices to demonstrate `ALTER TABLE ADD COLUMN`. **Do not infer that SQLite on a network share or multi-host volume is safe for concurrent writers.** Production PostgreSQL/MySQL have distinct locking, DDL, and backup semantics requiring engine-specific tests.

## 34. Lab B — Directory Structure and Dockerfile

Create your own directory:

~~~text
compat006-lab/
├── Dockerfile
├── app_v1.py
├── app_v2.py
├── compose.yaml
└── .dockerignore
~~~

These files are **sample content for you to create** in your own lab workspace.

### `Dockerfile`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

ARG APP_VERSION=1
ENV PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY app_v${APP_VERSION}.py /app/app.py

# Create directory owned by image user 10001.
# Marker ensures Docker populates an empty named volume from the image.
RUN mkdir -p /data \
    && printf 'volume-owner=compat006demo\n' > /data/.lab-marker \
    && chown -R 10001:10001 /data /app

USER 10001:10001
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["read"]
~~~

**Explanation:** Build arg `APP_VERSION` picks **either the V1 or V2 script**, building two distinct images. Both run as non-root UID 10001; Docker's default volume copy-up initializes an empty named volume with `/data` permissions and the marker. Neither V1 nor V2 initializes the DB implicitly; you run `init` intentionally.

### `.dockerignore`

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.db
*.db-*
secrets/
output/
~~~

**Never use `COPY . .`**: the Dockerfile copies only the version-specific script and excludes local DBs/secrets.

## 35. Lab C — `app_v1.py`: Aware Only of the Legacy Schema

~~~python
import argparse
import json
import os
import sqlite3


DB_PATH = "/data/items.db"

parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["init", "read", "write", "schema"])
parser.add_argument("--name", default="")
args = parser.parse_args()

if args.action != "init" and not os.path.isfile(DB_PATH):
    raise SystemExit("Database missing: refuse to create implicit empty DB")

with sqlite3.connect(DB_PATH, timeout=10) as db:
    db.execute("PRAGMA busy_timeout = 10000")

    if args.action == "init":
        db.execute(
            "CREATE TABLE IF NOT EXISTS items ("
            "id INTEGER PRIMARY KEY, "
            "name TEXT NOT NULL)"
        )
        print("schema=v1 initialized")

    elif args.action == "write":
        if not args.name:
            raise SystemExit("--name must not be empty")
        db.execute(
            "INSERT INTO items (name) VALUES (?)",
            (args.name,),
        )
        print(json.dumps({"writer": "v1", "name": args.name}))

    elif args.action == "read":
        for item_id, name in db.execute(
            "SELECT id, name FROM items ORDER BY id"
        ):
            print(json.dumps(
                {"reader": "v1", "id": item_id, "name": name}
            ))

    elif args.action == "schema":
        columns = [row[1] for row in db.execute("PRAGMA table_info(items)")]
        print(json.dumps({"reader": "v1", "columns": columns}))
~~~

### Key Design Details of the Legacy Script

- V1 always queries an **explicit column list**: `SELECT id, name`.
- On write, V1 supplies only `name`.
- V1 has no knowledge of `note` and does not depend on its absence.
- SQLite's connection context commits writes automatically unless an exception occurs.
- `read`/`schema` refuse to silently initialize an empty DB by checking file existence first.

This **enables V1 to keep working** after V2 adds a nullable column. Using `SELECT *` with two-variable unpacking would have broken V1.

## 36. Lab D — `app_v2.py`: Expand and Write Compatibly

~~~python
import argparse
import json
import os
import sqlite3


DB_PATH = "/data/items.db"

parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["expand", "read", "write", "schema"])
parser.add_argument("--name", default="")
parser.add_argument("--note", default=None)
args = parser.parse_args()

if not os.path.isfile(DB_PATH):
    raise SystemExit("Database missing: initialize with V1 first")

with sqlite3.connect(DB_PATH, timeout=10) as db:
    db.execute("PRAGMA busy_timeout = 10000")

    if args.action == "expand":
        columns = {
            row[1] for row in db.execute("PRAGMA table_info(items)")
        }
        if "note" not in columns:
            db.execute("ALTER TABLE items ADD COLUMN note TEXT")
            print("schema=s2 expanded")
        else:
            print("schema=s2 already expanded")

    elif args.action == "write":
        if not args.name:
            raise SystemExit("--name must not be empty")
        db.execute(
            "INSERT INTO items (name, note) VALUES (?, ?)",
            (args.name, args.note),
        )
        print(json.dumps(
            {"writer": "v2", "name": args.name, "note": args.note}
        ))

    elif args.action == "read":
        for item_id, name, note in db.execute(
            "SELECT id, name, note FROM items ORDER BY id"
        ):
            print(json.dumps(
                {"reader": "v2", "id": item_id, "name": name, "note": note}
            ))

    elif args.action == "schema":
        columns = [row[1] for row in db.execute("PRAGMA table_info(items)")]
        print(json.dumps({"reader": "v2", "columns": columns}))
~~~

### Intentional Design of V2

- `expand` checks for the column first so re-running in the lab avoids duplicate-column errors. **Never treat check-then-DDL as concurrency-safe**: this lab has a single migration runner.
- V2 **keeps `name`** and populates it in every new row.
- V2 handles `note=NULL` on rows written by V1.
- V1 reads rows created by V2 because `name` is still supplied.
- No destructive `DROP COLUMN` appears anywhere in the script.

**This illustrates an additive schema**, without requiring dual-writes for a field rename. Renaming/dual-writing (Section 10) is harder and needs explicit source-of-truth rules.

## 37. Lab E — Compose Defining Two Images and One Named Volume

`compose.yaml`:

~~~yaml
name: compat006demo

services:
  v1:
    build:
      context: .
      args:
        APP_VERSION: "1"
    image: compat006demo:v1
    network_mode: none
    read_only: true
    volumes:
      - type: volume
        source: data
        target: /data
    command: ["read"]

  v2:
    build:
      context: .
      args:
        APP_VERSION: "2"
    image: compat006demo:v2
    network_mode: none
    read_only: true
    volumes:
      - type: volume
        source: data
        target: /data
    command: ["read"]

volumes:
  data:
~~~

**Each service uses a version-specific image.** `docker compose run --rm v1 ...` or `v2 ...` creates a **one-shot task container** and removes it afterward while keeping named volume `compat006demo_data`.

### Why This Lab Config Is Safer

- No published ports, no container networking (`network_mode: none`).
- Container root filesystem is read-only; only named volume `/data` is writable.
- Processes run non-root per Dockerfile.
- No host bind mounts or `/var/run/docker.sock`.
- Never deletes the volume automatically on exit.

This demonstrates **data contract compatibility**, not that production SQLite fits concurrent writers or provides HA.

## 38. Lab F — Preflight and Build

Inside `compat006-lab`:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker compose version
docker image ls compat006demo
docker volume ls
docker compose config
~~~

If `compat006demo_data` or matching image tags already exist and are **not owned by you**, stop and change the project prefix and image names **before building**. Never run `docker volume rm` just to free up a name.

Build both images:

~~~bash
docker compose build v1 v2
docker image inspect --format '{{.Config.Labels}}' compat006demo:v1
docker image ls compat006demo
~~~

This Dockerfile sets no OCI labels; `inspect` merely shows any actual image metadata present rather than acting as a test gate. **The key check is that both images build cleanly.**

### Inspect Planned Mount Configuration

~~~bash
docker compose config
~~~

The Compose model displays the logical volume key `data`. Once a container runs, Docker runtime names the volume using the project prefix—typically `compat006demo_data`. Verify via `docker volume ls`/`docker volume inspect` instead of guessing from names.

## 39. Lab G — Initialize Schema V1 and Write Legacy Data

Run all commands below **sequentially**, never running two writer containers at once:

~~~bash
docker compose run --rm v1 init
docker compose run --rm v1 schema
docker compose run --rm v1 write --name legacy-item
docker compose run --rm v1 read
~~~

### Expected Output (Abbreviated)

~~~text
schema=v1 initialized
{"reader":"v1","columns":["id","name"]}
{"writer":"v1","name":"legacy-item"}
{"reader":"v1","id":1,"name":"legacy-item"}
~~~

The ID may differ if the lab volume already held earlier rows—which is why **volume-ownership preflight** matters.

### Explanation

- `init` creates `/data/items.db` and table `items(id,name)`.
- `write` inserts only the two known columns.
- The named volume persists the file across separate one-shot containers.
- V1 `read` confirms the record survived after `--rm` removed the writer container.

If you hit `unable to open database file` or permission denied, **never use `chmod -R 777` or `privileged`**. Check the image user, named volume ownership, rootless/user-namespace mappings, and possible name collisions with older volumes.

## 40. Lab H — Expand Schema via a Single Migration Runner

Only after V1 `init` succeeds:

~~~bash
docker compose run --rm v2 expand
docker compose run --rm v2 schema
docker compose run --rm v1 schema
~~~

### Illustrative Output

~~~text
schema=s2 expanded
{"reader":"v2","columns":["id","name","note"]}
{"reader":"v1","columns":["id","name","note"]}
~~~

V1 **sees the new column metadata** via `PRAGMA`, yet its code never references it in read/write SQL.

### Three Key Pieces of Evidence

1. The database now holds schema `S2` including `note TEXT NULL`.
2. V1 image **was not rebuilt** and can still access the `S2` database.
3. V2 can query the new schema without recreating the named volume.

**Migrations act on the database**, not automatically when Docker swaps an image. Every environment needs a migration owner and synchronization plan.

## 41. Lab I — V1 and V2 Reading/Writing Interleaved

Now test all four cells of the compatibility matrix on the **same database state**:

~~~bash
# New reader reads legacy data.
docker compose run --rm v2 read

# New writer populates both old fields and optional new field.
docker compose run --rm v2 write \
  --name modern-item \
  --note "generated by V2"

# Old reader reads the record written by V2.
docker compose run --rm v1 read

# Old writer still writes records under old schema.
docker compose run --rm v1 write --name old-writer-during-overlap

# New reader reads all three record types.
docker compose run --rm v2 read
~~~

### Expected Outcomes

~~~text
reader=v2: legacy-item, note=null
writer=v2: modern-item, note="generated by V2"
reader=v1: legacy-item and modern-item
writer=v1: old-writer-during-overlap
reader=v2: legacy-item, modern-item, old-writer-during-overlap
~~~

This is a **logical summary**; real output consists of JSON lines with IDs/names/notes. When V1 inserts a row post-expand, its `note` is `null` and V2 must handle it.

### Learner Result Matrix

| Data Producer (Writer) | Reader V1 | Reader V2 |
| --- | --- | --- |
| V1 creates `legacy-item` | PASS if readable | PASS if readable post-expand |
| V2 creates `modern-item` | PASS if `name` readable | PASS if both `name` and `note` readable |
| V1 creates `old-writer-during-overlap` | PASS | PASS, `note=null` |

**Never use sequential lab runs as proof of multi-writer concurrency safety on network volumes.** This checks schema contracts on fixture data; production requires engine-specific race and concurrency tests.

## 42. Lab J — Roll Back App to V1 Without Reverting Schema

After V2 has written a row with `note`, **do not run a column-dropping migration**. Simply run V1 again:

~~~bash
docker compose run --rm v1 read
docker compose run --rm v1 write --name after-rollback
docker compose run --rm v1 read
~~~

### What Happens

- V1 reads all rows via `SELECT id,name`.
- V1 keeps inserting `name` while `note` remains nullable.
- The database **remains on schema S2**; rollback here reverts **process/application code to V1**, not the schema back to S1.

### Confirm the Schema Stayed Expanded

~~~bash
docker compose run --rm v2 schema
docker compose run --rm v2 read
~~~

`note` still exists and V2's prior data remains intact. **If V1 can read data yet fails to write**, rollback does not meet mixed-version requirements.

### Not an Automated Compose Rollback Command

Running `docker compose run --rm v1 ...` only **simulates V1 returning**. It does not run a full deployment rollback/traffic-switching system. In production, the deployment controller reverts the image/digest via a controlled plan and then verifies the data contract as shown here.

## 43. Lab K — Volume Inspection and Verified Cleanup

### Final Evidence Collection

~~~bash
docker compose config
docker volume inspect compat006demo_data
docker ps -a --filter volume=compat006demo_data
docker compose run --rm v1 read
docker compose run --rm v2 read
~~~

Then, once sure you are in the right lab project:

~~~bash
docker compose down
~~~

Normal `docker compose down` **preserves named volumes** when `-v` is omitted. To verify persistence yourself (if you still want to keep the data):

~~~bash
docker volume inspect compat006demo_data
docker compose run --rm v1 read
~~~

### Remove Lab Data Only If Authorized

Once verified `compat006demo_data` is your **dummy-data** volume, unused by any other container, and no longer needed as evidence, clean up by explicit name:

~~~bash
docker compose down
docker ps -a --filter volume=compat006demo_data
docker volume inspect compat006demo_data
docker volume rm compat006demo_data
~~~

**Never run `docker compose down -v` or `docker volume prune` reflexively**, especially where a Compose project may hold valuable data. `docker volume rm` above **deletes data**—run it only on the verified lab volume.

If both image tags belong strictly to this lab and no containers reference them:

~~~bash
docker image rm compat006demo:v1 compat006demo:v2
~~~

**Never force-delete with `-f` or `docker image prune -a`** on conflicts; check references first.

### Saving Lab Results

Write a separate report **outside the database volume** recording Compose version, image IDs, schema columns, compatibility matrix outcomes, and any errors seen. Never copy a live DB file while open and call it a safe backup.

## 44. Case Study: Migration Drops a Column Before V1 Retires

### Context

An app runs 8 V1 replicas. The V2 pipeline runs:

~~~sql
ALTER TABLE users DROP COLUMN username;
~~~

before deploying V2 code that reads `display_name`. Several V1 replicas are still serving requests and querying `username`.

### Symptoms

~~~text
Migration job: Success
Docker rollout: 3/8 replicas updated
Old V1 tasks: SQL error "column username does not exist"
HTTP requests: 500s spiking on old instances
~~~

### Root Cause

The schema contract broke **before legacy readers were retired**. Docker manages task/replica lifecycles, yet cannot stop DDL from breaking active SQL queries.

### Remediation

1. Identify how far the migration progressed and which writers remain active.
2. Halt any further contract/destructive migrations.
3. Evaluate restoring the column or fixing code forward per DB/runbook—never fabricate lost column data.
4. If backups/snapshots exist, evaluate a controlled restore and assess data loss.
5. Split future releases into expand → verify V1 → roll out V2 → contract post-retire gate.

**Lesson:** Migration job exit 0 does not mean **the data model is compatible with every live application version**.

## 45. Case Study: Dual-Writing Two Columns While V1 Makes the New Value Stale

### Context

V1 updates only `name`. V2 starts dual-writing `name` and `display_name` while preferring to read `display_name`:

~~~text
T1: V2 writes name="An", display_name="An"
T2: V1 writes name="Binh", display_name stays "An"
T3: V2 reads display_name="An" -> stale data
~~~

This is **data divergence** even though every SQL update succeeded.

### Mistake

Testing only that both columns exist and V2 inserts work, while ignoring **old-writer updates during overlap**.

### Protocol Fix

- During overlap, keep `name` as source of truth for reads in both V1 and V2.
- V2 dual-writes on write; if V1 updates occur, DB triggers/layers or reconciliation must address divergence per plan.
- Once all V1 writers retire, backfill `display_name` from authoritative `name`.
- Switch V2 reads to `display_name` only after verifying data quality and closing the V1 rollback window.

**Lesson:** Dual-writes need a **source of truth and conflict strategy**, not just an extra SQL assignment.

## 46. Case Study: Legacy Queue Worker Receives a New Message Version

V2 publishes:

~~~json
{
  "event_type": "order.fulfillment",
  "event_version": 2,
  "fulfillment_mode": "PICKUP_LOCKER"
}
~~~

Consumer V1 only understands `DELIVERY` or `PICKUP_STORE`. When `PICKUP_LOCKER` reaches V1, V1 throws a parse exception and retries endlessly.

### Impact

- Queue backlog grows and customer orders stall.
- DLQ fills if max retries are configured.
- Rolling back V2 image does not delete messages already queued.
- A resurrected V1 worker post-rollback still encounters the new messages.

### Solution

1. V2 producer emits the old schema during overlap or uses versioned routing.
2. Upgrade V1 consumers beforehand to tolerate new enums where feasible.
3. Enforce dead-letter handling, max retries, and poison-message alerts.
4. Use idempotency keys so replays avoid duplicate side effects.
5. On rollback, verify consumers can handle the entire remaining backlog.

**Never restart containers endlessly with `--force`**; data contract mismatches are never fixed by rescheduling the same binary.

## 47. Case Study: Redis Session Format Changes Between Blue and Green

At a moment in time:

~~~text
Green V2 writes: session:user-42 (format V2)
Blue V1 reads:   session:user-42 (expects format V1)
Result:          parse error or sudden logouts
~~~

### Lower-Risk Rollout

- Wrap sessions in an envelope with `format_version` and backward-compatible optional fields.
- Or namespace keys (`session:v1:`/`session:v2:`) and plan user session transition.
- If cookies are signed/encrypted, ensure key rotation/version decoding spans the overlap window.
- Measure login failures/session invalidations before widening traffic.
- Never treat purging the cache as harmless: it can force mass user logouts.

**Lesson:** Sessions are a **persistent shared contract** across deployments, even when Redis is called a "cache."

## 48. Case Study: Swarm Reschedules onto Another Node with a Local Volume

V1 ran on Node A using named volume `app-data` holding state files. A Swarm rolling update places V2 on Node B with the same volume name.

~~~text
Node A: app-data -> files from V1
Node B: app-data -> new/empty local volume
V2:     reads and sees no data
~~~

### Analysis

This is **not** a schema incompatibility; the two tasks are looking at **two distinct storage instances**. A local volume name is not a global cluster identity.

### Fix

- Identify node and volume driver using `docker service ps`/`docker volume inspect` on each Engine.
- Use a shared storage solution suited to the workload, or enforce placement constraints with backups/recovery.
- For databases, connect via database protocol to a proper DB service rather than opening database files from app tasks across nodes.
- Test failover/node rescheduling in staging; never accept "matching mount name" as proof of data identity.

**Lesson:** Data compatibility must pair with **storage identity** and consistency semantics.

## 49. Incident Runbook: V2 Wrote Data V1 Cannot Read

~~~mermaid
flowchart TD
    A["Alert: V1 parse/SQL errors after V2 deploy"] --> B["Identify service, image digest, schema, and affected data"]
    B --> C{"Is V2 still writing<br/>the new format?"}
    C -->|"Yes"| D["Hold rollout/feature flag/traffic<br/>per operator authority"]
    C -->|"No"| E["Diagnose read/write compatibility"]
    D --> E
    E --> F{"Can we fix-forward compatibly<br/>without losing data?"}
    F -->|"Yes"| G["Hotfix/adapter/supplemental migration<br/>in staging then roll out"]
    F -->|"No / unsure"| H["DB owner/incident commander<br/>backup & recovery assessment"]
    G --> I["Verify SLO, invariants, backlog"]
    H --> J["Decide restore/replay/compensate<br/>per recovery objectives"]
    J --> I
~~~

### Priority Steps

1. **Confirm the real incident:** Docker context, app versions, image digests, rollout state, DB schema version, error timestamps.
2. **Stop the bleeding:** pause rollout, disable the new-format feature flag, or restrict writers per runbook—without blindly shutting down the DB service.
3. **Preserve evidence:** logs, migration history/checksums, DB metrics, anonymized sample records, queue offsets, snapshot metadata.
4. **Classify:** V1 SQL schema error, parse error, stale dual-write, permission/storage mismatch, or data corruption?
5. **Assess rollback safety:** Can V1 read/write all remaining data? Is any migration safely reversible? Are there new writes to reconcile?
6. **Decide:** rolling forward with an adapter/hotfix is often safer if V1's schema was broken; restore DB only under an approved data-loss/recovery plan.
7. **Final verification:** representative reads/writes, data integrity, backlog, business outcomes, availability, and zero lingering legacy writers.

### Two Harmful Reflexes to Avoid

- **Restoring an old backup over a live database** without accounting for valid new transactions → causes data loss.
- **Immediately rolling back the service image** after a contracting migration dropped a column → V1 crashes harder, extending downtime.

Distinguish **recovery point objective (RPO)** and **recovery time objective (RTO)** from rolling rollback capability; recovery choices must fit data obligations, not just how fast an image swaps.

## 50. Symptom-Based Troubleshooting Table

| Symptom | Hypothesis to Check | Evidence / Action |
| --- | --- | --- |
| V1 SQL `column does not exist` after V2 deploy | Field needed by V1 was dropped/renamed. | Migration ledger and V1 SQL queries; fix forward / DB recovery. |
| V1 insert fails with `NOT NULL` | New required column lacks a default. | Schema/constraints, old writer SQL; expand first next time. |
| V1 fails to parse new record | Unknown field/enum/version. | Real serialized payload, parser policy, contract tests. |
| V2 reads unexpected nulls on legacy rows | New column not backfilled / missing default. | Data quality checks, nullable handling. |
| V2 still reads old name post-backfill | V1 updated old source after backfill ran. | Source-of-truth policy, divergence metrics. |
| `dual_write_failure` spikes | Two writes non-transactional or downstream down. | Transaction/outbox/retry/reconciliation. |
| Queue backlog grows post-deploy | Poison messages, event-version mismatch. | DLQ, consumer errors, schema registry. |
| Processed job count doubles | Replay/overlap lacks idempotency. | Idempotency keys, unique constraints, audit. |
| Users logged out during rollout | Session value or cookie format changed. | Session keys/TTL/cookie signing versions. |
| DB migration runs multiple times | Every app replica migrates or retries non-idempotently. | Migration lock/table/checksums, single owner. |
| `ALTER TABLE` spikes DB latency | Lock/table rewrite/index build on large table. | DB lock/replication metrics, migration scheduling. |
| Swarm rollback reports completed yet API 500s | V1 incompatible with changed schema/data. | App logs, database schema, smoke tests. |
| Compose V1 sees missing records | Wrong volume/DB URL/data path mounted. | `docker compose config`, `docker inspect .Mounts`. |
| App on Node B sees empty volume | Local volume did not move from Node A. | Node placement, volume driver/storage source. |
| JSON file truncated/incomplete | Concurrent writers/partial write lacking atomicity. | File lock/protocol, filesystem errors, backups. |
| Cannot recover because V1 image deleted | Missing registry retention/rollback artifact. | CI release record, pinned digests, registry availability. |
| Unit tests pass yet mixed rollout fails | Tested only one binary/schema pair. | Compatibility matrix + mixed-version integration tests. |
| V2 healthy yet data invariant wrong | Healthcheck ignores business contracts. | Synthetic queries, data-integrity metrics. |
| V1 client reads V2 format from object store | Format migration overwrote same key. | Versioned object keys/read policy. |
| V1 Protobuf parser misassigns field | Reused field number/meaning. | Schema version/descriptor review, binary tests. |
| New reader gets stale cached value | Cross-version cache invalidation mismatch. | Cache key versions, TTL, source of truth. |
| Unclear which migrations ran | Missing schema ledger/checksum/release ID. | Migration framework audit, metadata records. |
| Rollback executed yet V2 messages persist | Queue retention exceeds overlap window. | DLQ/topic offsets/consumer compatibility. |
| SQLite lab reports permission denied | Named volume ownership/user mapping. | Verify image/volume ownership; never `chmod 777`. |
| Lab V2 reports no such column `note` | `expand` wasn't run or wrong volume mounted. | `v1 schema`, `v2 expand`, inspect volume. |

### Recommended Diagnostic Order

1. Right artifact/runtime and **right data source**?
2. Current schema version, migration ledger, and sample payload?
3. Which version **reads** and which version **writes** the failing data?
4. Are any unretired V1 tasks, background jobs, or legacy consumers still active?
5. Are there partial writes, concurrency races, or idempotency gaps?
6. Is rolling back the image **data-safe** right now?
7. Do we need a forward fix, compensation, or database-native recovery?
8. Afterward, do the compatibility matrix and data invariants PASS?

## 51. Observability While V1 and V2 Coexist

Signals should be **sliced by application version and data contract version**:

| Metric/Trace | Purpose | When to Halt Rollout |
| --- | --- | --- |
| `request_errors_by_version` | Isolates V1 vs. V2 errors. | New errors spike beyond SLO. |
| `db_query_error_by_version` | Detects schema mismatches. | Unknown-column/constraint errors rise. |
| `data_format_parse_failure` | Shows which reader rejects which payload. | Any V2 payload V1 cannot handle within rollback window. |
| `dual_write_mismatch_count` | Detects divergence between two representations. | Exceeds threshold or grows steadily. |
| `backfill_progress/lag` | Tracks data migration completion. | Lag exceeds transition window or backlog climbs. |
| `queue_dlq_depth` | Catches poison messages and retry loops. | Spikes alongside new release/event version. |
| `idempotency_conflicts` | Tracks duplicate processing and recovery. | Unusual side-effect spikes. |
| `session_decode_errors` | User impact from session format changes. | Sudden rise post-canary switch. |
| `old_writer_active_count` | Confirms all V1 writers retired. | **Never contract** while old writers remain. |
| `migration_lock_waits` | Detects DDL/blocking migrations. | Latency/availability breaches SLO. |
| `data_invariant_violations` | Business integrity checks. | Critical invariant breaks even with HTTP 200. |

### Label Enough Without Cardinality Explosion

Attach labels such as `app_version`, `data_contract_version`, `environment`, and `service`. **Never place user IDs, order IDs, tokens, or raw payloads** into high-cardinality metric labels. Use access-controlled, retention-bound logs/traces for individual IDs.

### Three Questions for the Release Dashboard

1. Which V1/V2 processes are reading and writing the data source?
2. Are any new records/contracts **unreadable by the rollback target**?
3. Has the rollback window genuinely closed, or do legacy jobs/consumers linger?

## 52. Highest-Value Tests Before Contracting

Do not test only that `ALTER TABLE` exits zero. Essential checks include:

### A. Structural Compatibility Against Real Shapes

- Fixtures with `NULL`, empty strings, unknown enums, and rows from earlier schema versions.
- Legacy rows missing optional fields or using older date formats.
- Money calculations, timezones, locale/precision, and semantic invariants.
- Large records, malformed payloads, and graceful error handling.

### B. Overlap Compatibility

- V1 reading records from writer V2.
- V2 reading records from writer V1.
- V1 writing mid-backfill before V2 reads.
- V1/V2 updating the same record with conflict detection.
- Idempotent retries, message replays, and DLQ handling.
- Rollback after V2 has performed **real writes** into the test DB.

### C. Recovery Drills

- V1 rollback against **expanded schema S2**, without reverting the DB to S1.
- Running a held/delayed V1 worker.
- Restoring a staging snapshot and checking checksums/counts/invariants.
- Rolling forward a fix when V1 rollback is no longer safe.
- Reviewing cleanup/contract migrations only after the retire gate truly passes.

**Testing aims not to claim "everything is compatible" from one happy path, but to gather solid evidence across key risks and explicitly document what remains untested.**

## 53. Self-Check Questions

**Q1.** Why can a rolling update cause V1 and V2 to read/write the database concurrently?

*Hint:* Replicas/tasks replace in batches, and legacy background jobs/consumers may remain active.

**Q2.** Does V2 reading V1 records guarantee safe rollback to V1?

*Hint:* No. V1 must read/write **data created by V2**.

**Q3.** Which cell in the compatibility matrix is critical for V1 rollback?

*Hint:* Writer V2 → Reader V1.

**Q4.** Why is adding `TEXT NULL` usually safer for old writers than `TEXT NOT NULL` without a default?

*Hint:* V1 writers unaware of the new column can still insert rows.

**Q5.** Why can `SELECT *` break V1 after `ADD COLUMN`?

*Hint:* Positional unpacking/column-count assumptions change.

**Q6.** Is V2 dual-writing `name` and `display_name` enough while V1 still updates `name`?

*Hint:* No. V1 updates leave `display_name` stale.

**Q7.** What are the steps of expand–migrate–contract?

*Hint:* Add compatible structures, migrate data/readers, and remove legacy structures after the retire gate.

**Q8.** Should you drop the old column immediately once 100% of HTTP replicas are on V2?

*Hint:* Not necessarily; check workers, cron jobs, old consumers, and the rollback window.

**Q9.** Why can dual-writing two services leave partial state?

*Hint:* Two separate API calls lack a shared ACID transaction.

**Q10.** What should a V1 consumer do upon hitting a new enum value in a queue?

*Hint:* Use compatible contracts/versioned routing, semantic fallbacks, or DLQ—avoid infinite retries.

**Q11.** Can Redis caches ignore compatibility because keys have TTLs?

*Hint:* No. Active sessions and cached values overlap during rollouts and cause errors.

**Q12.** Do two app containers mounting a SQLite file guarantee safe concurrent writes?

*Hint:* No; verify engine, locking, and filesystem semantics—the lab runs sequentially.

**Q13.** Why must two PostgreSQL containers never open the same data directory read-write?

*Hint:* Shared data-directory locking is not an HA cluster mechanism; use DB-native replication/clustering.

**Q14.** Do Swarm local volumes named `data` on Node A and Node B share the same bytes?

*Hint:* No; local volumes are host-scoped.

**Q15.** What goes wrong when every replica runs migrations on startup?

*Hint:* Races, lock contention, and duplicate DDL; enforce a single migration owner/lock.

**Q16.** Does `start-first` mean the old version stopped before the new version writes data?

*Hint:* No; it creates overlap.

**Q17.** Does `docker service rollback` revert SQLite/PostgreSQL schemas?

*Hint:* No. It restores the service specification without undoing data writes or DDL.

**Q18.** V2 wrote data V1 cannot read; is rolling back immediately to V1 image safe?

*Hint:* Not yet. Evaluate contracts, fix-forward, or recovery strategies first.

**Q19.** In the lab, V2 adds nullable `note`; why can V1 still insert rows?

*Hint:* V1 executes `INSERT INTO items(name) ...` and `note` is optional.

**Q20.** Lab V1 runs `SELECT id,name`; why can it still read rows with `note`?

*Hint:* V1 selects only known columns; extra columns do not break its mapping.

**Q21.** `docker compose run --rm` removes the one-shot container; is the named volume lost?

*Hint:* Named volumes persist unless explicitly removed.

**Q22.** What is the risk of running `docker compose down -v` on a project with a real DB?

*Hint:* Project-managed named/anonymous volumes can be deleted; never use it during troubleshooting.

**Q23.** Does a migration exiting with code 0 mean V1 rollback is safe?

*Hint:* No. Run the compatibility matrix and test data semantics.

**Q24.** Why record both the pinned image digest and schema version in the same release record?

*Hint:* One identifies the code artifact, the other identifies the data contract the code must understand.

## 54. Safe Deployment Checklist for Shared Data

- [ ] Confirmed exact service/Engine/cluster and all shared data sources.
- [ ] Inventoried all V1/V2 readers and writers: HTTP, workers, schedulers, batch jobs, and mobile/third-party clients where applicable.
- [ ] Documented read/write/schema/semantic contracts for both versions.
- [ ] Tested the Writer V1/V2 × Reader V1/V2 compatibility matrix.
- [ ] Calculated the mixed-version overlap and rollback support windows.
- [ ] Never drop or rename legacy columns before all old readers/writers retire.
- [ ] Verified impact on legacy writers before adding nullable/default fields.
- [ ] Checked ORMs/queries for `SELECT *` or positional mapping traps before adding columns.
- [ ] Migrations reviewed with a version ledger, checksums, and locking as needed.
- [ ] Migrations run once from a controlled job/owner, never concurrently across every replica.
- [ ] DDL/online schema changes tested against the real DB engine and version.
- [ ] Backfills use batching/chunking, checkpoints, retries, progress metrics, and pause/resume.
- [ ] Clear source of truth defined for dual-written fields.
- [ ] Old-writer updates cannot silently make newer fields stale.
- [ ] Cross-system dual-writes use outbox, idempotency, and reconciliation.
- [ ] Legacy consumers handle new events compatibly or via versioned queues/topics.
- [ ] Retry caps and DLQ handling configured for poison messages.
- [ ] V1 and V2 share the same idempotency and concurrency strategy on shared records.
- [ ] Cache/session formats, TTLs, and namespaces compatible during traffic overlap.
- [ ] File formats versioned with appropriate write atomicity and locking.
- [ ] Never run two independent DB servers against the same data directory if unsupported.
- [ ] If using local Swarm volumes, explicit placement/storage plans exist.
- [ ] Each rollout stage verifies synthetic traffic and data-invariant checks.
- [ ] Healthchecks never run destructive migrations.
- [ ] Feature flags have rollout plans, audits, and known data side effects.
- [ ] Never assume `start-first` guarantees zero downtime or zero data races.
- [ ] Consistent backups/snapshots exist and have passed restore drills.
- [ ] Rollback plan verifies **V1 read/write compatibility on S2 data**.
- [ ] When V1 rollback is unsafe, an approved fix-forward/recovery plan exists.
- [ ] Container/image references pinned by digest with old artifacts retained for rollback.
- [ ] Release records link image digests, migration IDs, and data contract versions.
- [ ] Pipeline never triggers contract schema cleanup automatically before the retire gate.
- [ ] Verified no hidden V1 writers/cron/queue consumers remain before contracting.
- [ ] Logs/metrics separate app version, data contract, and parse/schema errors.
- [ ] On alerts, preserve evidence and halt data-breaking writes instead of restoring blindly.
- [ ] Tested replay/rollback after V2 actually wrote records to the test DB.
- [ ] Lab uses local Docker context, dummy data, no published ports, and no real secrets.
- [ ] Cleanup targets only verified lab resources; never run `volume prune` or `down -v` on critical systems.

## 55. Summary

In Docker, **upgrading a container version does not upgrade data atomically or reversibly**. Rolling updates, canaries, blue–green deployments, Compose recreations, and Swarm rollbacks can all leave V1 and V2 reading and writing the same database, queue, cache, or volume concurrently. Every release therefore needs an explicit **reader–writer compatibility contract**, not just standalone V2 tests.

A safe sequence is **expand schema compatibly → verify V1 still works → deploy V2 → mixed read/write → backfill/reconcile → retire V1 and legacy jobs → close rollback window → contract in a later phase**. In particular, renaming fields via dual-writes must account for **old-writer updates** and a clear source of truth; otherwise new fields go stale without any SQL errors.

**Rolling back a Docker image or service spec does not roll back databases, files, or external side effects.** Once V2 data exceeds what V1 understands, evaluate fix-forward, compensation, or database-native recovery—never run down-migrations or restores blindly. Compatibility also cannot rescue tasks scheduled onto the wrong storage backend or competing writers lacking concurrency control.

In the lab, two V1/V2 images sharing a SQLite named volume showed how an **additive** schema change (nullable `note`) lets V1 and V2 interleave reads and writes and lets V1 resume **without reverting the schema**. This sequential exercise validates data contracts; production still requires concurrency and HA testing.

Key takeaway: **deployment stability = exact code version + sound data contract + exact storage identity + verified migration/rollback + business observability**.

## Official References

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, lifecycles, mounts, persistence, and copy-up.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths, obscured data, permissions, and caveats.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): named volume definitions, external scope, and lifecycles.
- [Docker CLI — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off commands, `--rm`, and service configuration.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): named volumes and `-v` behavior.
- [Docker Docs — Swarm rolling updates](https://docs.docker.com/engine/swarm/swarm-tutorial/rolling-update/): batched service task rollouts, delays, and failure behavior.
- [Docker Docs — Deploy services to Swarm](https://docs.docker.com/engine/swarm/services/): `start-first`/`stop-first`, health, rollback, and task lifecycles.
- [Docker CLI — docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): reverts service specification, does not restore databases.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): image identities and metadata.
- [SQLite Documentation — ALTER TABLE](https://www.sqlite.org/lang_altertable.html): `ADD COLUMN`, schema evolution, and constraints.
- [SQLite Documentation — Transaction](https://www.sqlite.org/lang_transaction.html): transactions, locking, and multi-reader/single-writer behavior.
- [SQLite Documentation — How To Corrupt Your Database Files](https://www.sqlite.org/howtocorrupt.html): locking, filesystem/network storage risks, and backups.
- [PostgreSQL Documentation — ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html): locking/DDL semantics and column changes in PostgreSQL.
- [PostgreSQL Documentation — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): database concurrency and schema migration locks.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/): event streams, consumer groups, and delivery/replay.
- [Protocol Buffers — Updating a message type](https://protobuf.dev/programming-guides/proto3/#updating): field numbers, reserved fields, and compatibility.
- [Confluent Schema Registry — Schema Evolution and Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html): backward/forward/full schema compatibility modes.
- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): idempotency, retries, and side effects.
