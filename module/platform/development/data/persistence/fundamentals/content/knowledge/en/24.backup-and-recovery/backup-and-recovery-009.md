# Practicing Recovery Instead of Only Checking Backup Job Success

## 1. A green backup job does not prove the system can recover

Suppose a Java ordering service runs on PostgreSQL. The dashboard reports last night's backup job as **SUCCESS**, a dump file sits in object storage, and two read replicas are healthy. The next morning, an erroneous `DELETE` commits; replicas rapidly propagate the change. Operations downloads the backup file and discovers:

- The file exists, yet no account holds sufficient privileges to restore the required objects.
- The dump contains orders, yet lacks roles, extensions, and invoice files stored in object storage.
- A physical backup is used for PITR, yet the WAL store is missing a log segment between two points.
- Restore runs, yet takes hours—far exceeding the committed RTO.
- The application connects, yet email jobs and payment consumers accidentally start against the restored data.

At that moment, a **"backup succeeded"** alert only indicates that one portion of creating a copy finished. It **does not prove** the copy has complete data, decrypts cleanly, is consistent, recovers to the right point, and operates within required time bounds.

This is why **restore drills** are essential—periodically rehearsing the entire path from backup artifacts to a system with accurate data and a ready application. This lesson belongs to the **Backup and Recovery** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, connecting durable storage with Java/JDBC, schemas, transactions, replicas, operations, security, and error handling.

> **The success criterion is not "created a backup file," but "proven we can restore accurate data, run the application properly, and meet RPO/RTO targets under the chosen failure scenario."**

## 2. Backup, verify, restore, and recovery are four distinct stages

| Stage | Question | Example evidence |
| --- | --- | --- |
| **Backup** | Was data exported/captured and stored durably? | Job logs, manifest, artifact size and location |
| **Verify backup artifact** | Is the file readable and format-valid? | Checksums, manifest, `pg_restore --list`, `pg_verifybackup` where applicable |
| **Restore** | Can the database or data be rebuilt from artifacts? | Test database starts, import/replay completes |
| **Recovery validation** | Is restored state business-accurate and does the app work? | Constraint checks, operation IDs, API smoke tests, recovery duration |

A successful `pg_restore --list` only shows the tool can parse a logical archive's table of contents. It **does not** guarantee restoring won't fail on permissions, missing extensions, constraint errors, or disk shortfalls. Likewise, valid checksums prove certain bytes did not change since capture—they **do not prove** source data was backed up consistently or completely.

### A restore drill differs from a manual backup check

A planned drill must specify:

1. **Failure scenario**: primary loss, accidental deletion, database corruption, region loss, disabled backup account, or unavailable decryption key.
2. **Desired recovery point**: which snapshot, WAL span, and markers belong to the state to recover.
3. **Target RPO/RTO**: maximum acceptable data loss and maximum acceptable downtime.
4. **Isolated environment**: never overwrite production data, never trigger real payments/emails/webhooks.
5. **Acceptance evidence**: DB health, business checks, API behavior, timings, and discrepancy reports.
6. **Owners and execution privileges**: who initiates, who verifies, who approves cutover, who holds backup key access.

You do not need to break production to rehearse. Simulate faults with synthetic data, restore inside an isolated network, and switch live traffic only under a separately approved procedure.

## 3. Define RPO and RTO before designing the drill

**RPO (Recovery Point Objective)** is the maximum acceptable data loss after an incident, typically measured from the latest recoverable data point to the disruption timestamp. **RTO (Recovery Time Objective)** is the maximum desired time for the service to return to a business-adequate state.

Example:

```text
02:00  Full backup completes
09:30  WAL archiving active
10:00  Order A commits and API returns success
10:10  Order B commits and API returns success
10:15  Mistaken delete commits
10:18  Error detected, write path isolated
10:40  Restored database readable
10:55  API smoke tests, verification, and test cutover finish
```

With only the 02:00 full backup, restoring to it risks losing many valid transactions. With a **base backup and complete WAL chain**, you can aim for a point prior to the 10:15 deletion, preserving far more transactions. Even so, restoring to that point still requires reconciling subsequent valid changes, especially external DB side effects.

If RTO is measured from **error detection** at 10:18 until the API **passes final checks** at 10:55, observed duration is 37 minutes. Measurement boundaries must be defined clearly in the operational contract: some systems measure from incident start rather than detection.

| Objective | What to measure in drills | Common mistakes |
| --- | --- | --- |
| RPO | Which ACKed transactions survive in the restore; which WAL/snapshot point is reached | Looking only at backup filename timestamps |
| RTO | Detection → permissions/files/keys → restore/replay → verification → connection readiness | Counting only `pg_restore` runtime |
| Completeness | Tables, schemas, roles, extensions, object storage, event state | Checking only one main table |
| Correctness | Invariants, business data, transaction markers, external effects | Comparing only total `COUNT(*)` |
| Repeatability | Runbooks, automation, permissions, independent data sources | Only one engineer "knows how to do it" |

**RPO/RTO are targets and measured outcomes**, not inherent properties of "enabling backups" or "having replicas." Drills must also record **failures to meet targets**.

## 4. Clarify what the backup is expected to restore

No single file automatically contains an entire Java system.

| Component | Likely inside DB backup? | What to verify |
| --- | --- | --- |
| Tables and data of one database | Usually in logical dump or matching physical backup | Right database/schema/tables selected? |
| Indexes, constraints, views, functions | Usually in matching logical dump | Rebuilt cleanly at the right version? |
| Roles, logins, cluster-wide grants | Single-DB `pg_dump` is not a cluster backup | Globals and needed secrets exported/reapplied? |
| Extensions and DBMS settings | Some metadata may be included | Target host has compatible extensions, versions, privileges? |
| WAL/transaction logs | Only if corresponding backup/archive mechanism is configured | Complete log chain for PITR? |
| Invoices, images, documents in object storage | Normally **no** | Separate snapshot/version/backup at matching logical point? |
| Kafka/queue offsets, consumed outbox events | May reside in external systems | How to replay/reconcile post-restore? |
| Redis caches, search indexes | Usually derived data | Rebuildable without serving stale values? |
| Encryption keys, TLS, runtime secrets | Should not rely solely on one DB copy | Secure key retrieval plan during crisis? |
| DNS/proxy, Java DataSource config | Usually outside DB | Which endpoint will the app connect to post-recovery? |

**Backup scope** must be documented in recovery materials. In multi-system workflows (DB + object storage + payments), restoring one database **does not** undo sent emails, captured charges, or partner webhooks.

### Backups and read replicas do not replace each other

Replicas continuously replicate changes, so **committed accidental deletes propagate to replicas**. Replicas enable fast failover when the primary dies while data remains valid, yet do not keep multiple independent historical points like a backup/PITR strategy.

**Failover** drills ask: "Does the new candidate have all logs of ACKed commits without split-brain?". **Restore** drills ask: "Can we restore an accurate historical version of data?". Each exercise serves its own objective.

## 5. Designing a safe restore drill

```mermaid
flowchart TD
    A["Select scenario + RPO/RTO"] --> B["Scope data and dependencies"]
    B --> C["Select snapshot / base backup / WAL"]
    C --> D["Verify manifest, permissions, decryption keys"]
    D --> E["Provision isolated restore environment"]
    E --> F["Logical restore or physical + PITR"]
    F --> G{"Database starts and is consistent?"}
    G -->|No| X["Log failure, investigate, update runbook"]
    G -->|Yes| H["Reconcile data, markers, and invariants"]
    H --> I["Java API smoke tests, zero side effects"]
    I --> J["Measure RPO/RTO and report PASS/FAIL"]
    J --> K["Clean up test data safely + update runbook"]
```

Minimum safety guardrails:

- Restore into **separate databases/clusters and storage**, never pointing at a live production instance's data directory.
- Enforce **network isolation**, separate credentials, and separate DNS; never allow real services to hit test endpoints accidentally.
- Disable or block **email, payment, webhook, message-producer, and scheduler workers** in the restored app; permit only designated test endpoints.
- When backups contain personal data, restrict access, encrypt, and purge test copies per policy; never paste dumps in chat/logs.
- Never run `DROP DATABASE`, `pg_restore --clean`, or copy over production data directories following documentation examples.
- Store drill evidence separately: drill ID, timestamps, backup ID, WAL point, DB version, checksums, query outputs, errors, and verifier.

A good restore drill is **concrete enough to observe**, with every destructive step confined to a controlled test environment.

## 6. Test dataset with verification markers

To prove a restore reflects the **right point in time** rather than merely having tables present, create **recovery markers** and invariants in a dedicated test database.

```sql
-- Run only in a dedicated practice database.
CREATE TABLE recovery_probe (
    marker_id TEXT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL CHECK (amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE recovery_probe_items (
    item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    marker_id TEXT NOT NULL REFERENCES recovery_probe(marker_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

BEGIN;
INSERT INTO recovery_probe(marker_id, amount)
VALUES ('BEFORE_BACKUP', 100.00);
INSERT INTO recovery_probe_items(marker_id, quantity)
VALUES ('BEFORE_BACKUP', 2);
COMMIT;
```

After taking the backup, insert the `AFTER_BACKUP` marker, then in a **PITR drill scenario** introduce a controlled bad operation after a recorded interval:

```sql
-- On the TEST database, at clearly coordinated timestamps.
BEGIN;
INSERT INTO recovery_probe(marker_id, amount)
VALUES ('AFTER_BACKUP', 200.00);
COMMIT;

-- After confirming WAL archive covers the point to recover:
BEGIN;
DELETE FROM recovery_probe WHERE marker_id = 'BEFORE_BACKUP';
COMMIT;
```

Expected results depend on **restore type**:

- **Logical dump** captured before `AFTER_BACKUP`: post-restore usually contains only `BEFORE_BACKUP`.
- **PITR to before DELETE, after INSERT**: must contain both `BEFORE_BACKUP` and `AFTER_BACKUP`.
- **Replayed past DELETE**: `BEFORE_BACKUP` is gone, even though physical recovery itself was completely valid.

With real data, supplement with **client-ACKed operation IDs** persisted independently, reliable event markers, and business reconciliations. One marker alone cannot prove every transaction recovered.

## 7. Drill A — PostgreSQL logical backup with `pg_dump`/`pg_restore`

This is the foundational exercise for a single PostgreSQL database. `pg_dump` captures a consistent logical snapshot within its scope; `pg_restore` imports compatible archive formats. Conduct the drill in an **isolated** system using a synthetic source database or authorized data.

### 7.1. Create a traceable backup

```bash
# Run on a host with compatible PostgreSQL tools.
# Host/file names are illustrative, not real addresses.
pg_dump \
  --host=source-db.internal \
  --username=backup_reader \
  --dbname=orders_drill_source \
  --format=custom \
  --file=/secure/backups/orders_drill_2026-11-22.dump
```

Never pass passwords on the command line or in unguarded logged environment variables. Use secret management/`pgpass` with restricted file permissions and TLS per policy.

Store accompanying metadata in a separate inventory: job start/end times, PostgreSQL version, database name, format, size, checksum, source, location, encryption type, retention, and authorized restore principals/automation.

### 7.2. Inspect the archive before restoring

```bash
pg_restore --list /secure/backups/orders_drill_2026-11-22.dump
```

Verify the archive lists key objects—tables, sequences, constraints, functions. **This is only a preliminary check**, not the final assessment.

### 7.3. Prepare an isolated target database

For example, in a **new PostgreSQL test instance**, an admin grants permissions and creates an empty database:

```bash
createdb \
  --host=restore-lab.internal \
  --username=restore_operator \
  orders_drill_restored
```

The target environment needs compatible PostgreSQL version and extensions, sufficient disk, privileges to create objects, and restricted networking. Never reuse a real database or a database name targeted by production apps.

### 7.4. Restore with strict error handling

```bash
pg_restore \
  --host=restore-lab.internal \
  --username=restore_operator \
  --dbname=orders_drill_restored \
  --no-owner \
  --no-privileges \
  --single-transaction \
  --exit-on-error \
  --verbose \
  /secure/backups/orders_drill_2026-11-22.dump
```

Here `--no-owner` and `--no-privileges` allow testing in another system lacking source roles; **that does not prove production authorization restores properly**. For a full-system drill, separately recreate or verify roles/ACLs. `--single-transaction` fits moderately sized logical restores; on very large databases, one long transaction can strain resources. Never combine it with `--jobs` in ways unsupported by `pg_restore`.

If restore errors occur, **never mark PASS** merely because some tables appeared. Log the first error, check versions, extensions, roles, disk space, constraints, and connectivity. After fixing the root cause, rebuild a clean test environment per runbook and rerun rather than patching over partial state.

### 7.5. Verify the database post-restore

```sql
-- Run in orders_drill_restored.
SELECT marker_id, amount
FROM recovery_probe
ORDER BY marker_id;

SELECT COUNT(*) AS orphan_items
FROM recovery_probe_items AS i
LEFT JOIN recovery_probe AS p ON p.marker_id = i.marker_id
WHERE p.marker_id IS NULL;

SELECT COUNT(*) AS invalid_amounts
FROM recovery_probe
WHERE amount IS NULL OR amount < 0;
```

When the dump was captured after `BEFORE_BACKUP` and before `AFTER_BACKUP`, expected output has **`BEFORE_BACKUP` present, `AFTER_BACKUP` absent**, zero orphans, and zero invalid amounts. On production-like datasets, add multi-table checks, business keys, balances, versions, and real operational invariants.

**Note:** a single-database logical dump is not a full PostgreSQL cluster image. Roles, tablespaces, and global objects require separate plans, such as `pg_dumpall --globals-only` when appropriate. `pg_dump` is also not a physical base backup for replaying WAL in PITR.

## 8. Drill B — base backup and physical recoverability

When the goal is faster whole-cluster restoration or **point-in-time recovery (PITR)**, you need appropriate physical backups and accompanying WAL.

Example creating a **plain base backup** from a test source into separate storage:

```bash
pg_basebackup \
  --host=source-db.internal \
  --username=replication_backup \
  --pgdata=/secure/backups/base_drill_2026_11_22 \
  --format=plain \
  --wal-method=stream \
  --progress
```

The destination must be an appropriate backup directory, **not** the running PostgreSQL data directory. The account needs backup/replication privileges per PostgreSQL version rules.

For backups carrying a `backup_manifest` in a supported format, `pg_verifybackup` validates many aspects of the base backup:

```bash
pg_verifybackup /secure/backups/base_drill_2026_11_22
```

`pg_verifybackup` does not replace **starting a server from an actual restore**. Coverage of WAL, archive formats, tablespaces, and environment dependencies varies by backup layout and tool version. A backup can pass manifest checks yet fail due to restore config, permissions, missing extensions, or missing WAL for later PITR points.

### What must be verified in a physical restore?

1. Complete base backup matching the PostgreSQL major version and compatible OS/architecture.
2. Tablespace paths and file permissions suited to the new host.
3. Zero missing WAL needed to complete base-backup recovery.
4. Ability to boot **a test PostgreSQL instance** from the copy using supported procedures.
5. Tables, markers, constraints, and rows read cleanly after recovery.
6. If PITR is required, WAL segments **after the backup point** are available up to the target; `--wal-method=stream` for base backup does not set up continuous WAL archiving for subsequent hours.

Never treat extracting/copying `PGDATA` files as complete recovery. The DB state may need crash recovery or archive recovery; everything must flow through DBMS-supported mechanisms.

## 9. Drill C — PITR prior to a mistakenly committed change

This is the scenario where checking backup job success **cannot substitute**. If a bad delete committed and replicas replayed it, recovery must target a **point before the bad command** using a base backup and complete WAL chain.

### 9.1. Setting up the scenario

On a test PostgreSQL cluster with WAL archiving:

1. Complete base backup B0 safely.
2. Insert marker `AFTER_BACKUP` into `recovery_probe`, commit, and confirm WAL is archivable.
3. Record a reliable checkpoint **right before** running the test deletion; save ID and timestamp/timeline.
4. Execute the authorized test delete, commit, and record the post-command point.
5. Prepare a **separate** restore from B0 using the independently stored WAL archive.

### 9.2. Specifying the recovery target

In a **newly provisioned recovery data directory**, configure archive recovery per your PostgreSQL version's runbook. Conceptual example:

```conf
# Applies only to the isolated restore instance, NEVER production.
restore_command = 'cp /isolated/wal_archive/%f %p'
recovery_target_time = '2026-11-22 09:59:59+07'
recovery_target_action = 'pause'
```

In modern PostgreSQL, creating `recovery.signal` in the test data directory triggers archive recovery as configured. The snippet above **is not a complete server startup runbook**; you must also set data directory permissions, separate network ports, tablespace mappings, and WAL chain access.

The timestamp in the example is valid only if confirmed **after `AFTER_BACKUP` committed and before the test DELETE committed**. Never pick times by guesswork or unsynchronized client clocks. In real systems, use timelines/LSNs, restore points, business markers, and reliable logs to pinpoint the recovery target.

Never set `recovery_target_action = 'promote'` and let apps write immediately before verifying data. Drills should **pause or keep the instance isolated**, confirm the target, and only then decide whether to open test traffic.

### 9.3. PITR verification criteria

After recovery reaches the chosen target, verify:

- Both `BEFORE_BACKUP` and `AFTER_BACKUP` exist.
- The bad `DELETE` was not applied: `BEFORE_BACKUP` remains present.
- Constraints and data relationships hold.
- PostgreSQL starts/reads cleanly in the expected recovery state; check timeline and recovery point, not just table reads.
- Operation IDs ACKed **before the recovery target** are restored within committed bounds.
- Valid transactions **after the recovery target** are listed for reconciliation; never assume they automatically appear in the restored database.

**PITR back in time is not an "undo" button for one isolated change.** It can exclude valid changes from the same post-target interval. When a mistake affects only one table, it is often better to spin up PITR separately, extract the needed rows, and apply a controlled repair transaction to the live system rather than replacing all of production.

## 10. Restore tests must verify data, not just connectivity

`SELECT 1` succeeding only shows PostgreSQL accepts a query. A valid recovery must also preserve business invariants, identities, financial totals, and authorization boundaries.

| Check layer | Example | Why needed |
| --- | --- | --- |
| **Schema shape** | Tables, sequences, indexes, constraints, migration version, extensions | Newer Java code may fail on incomplete schemas |
| **Referential integrity** | Zero order items pointing to non-existent orders | Avoid orphaned records |
| **Data invariants** | Positive quantities, non-negative balances per rules, valid totals | Clean physical restore doesn't erase pre-existing bugs |
| **Transaction markers** | Operation IDs before target present, bad operations absent | Proves recovery point |
| **Checksums/aggregates** | Daily revenue sums, order counts by status, key-set hashes | Catches discrepancies `COUNT(*)` misses |
| **Access permissions** | App role reads/writes required tables; tenant scoping | Prevents superuser tests hiding production failures |
| **Test write capability** | INSERT/UPDATE/ROLLBACK on synthetic data inside restore instance | Confirms transactions, sequences, constraints, grants |
| **Java integration** | Controlled read/write APIs, JDBC/JPA mapping, transactions | DB may boot while the app still fails |
| **Out-of-DB data** | Invoice files, object keys, outbox/offsets | Restores cross-system business boundaries |

### Example invariant verification SQL

```sql
-- Run only on the test restored database.
SELECT COUNT(*) AS orphan_items
FROM recovery_probe_items i
LEFT JOIN recovery_probe p ON p.marker_id = i.marker_id
WHERE p.marker_id IS NULL;

SELECT COUNT(*) AS invalid_probes
FROM recovery_probe
WHERE amount IS NULL OR amount < 0;

SELECT marker_id, amount
FROM recovery_probe
WHERE marker_id IN ('BEFORE_BACKUP', 'AFTER_BACKUP')
ORDER BY marker_id;
```

For large datasets, avoid running heavy verification queries on live production primaries outside allowed windows. In isolated restore environments, you can budget more resources for thorough checks. Expected results should be recorded before running tests to prevent "whatever looks reasonable passes."

## 11. Java/JDBC: automating post-restore smoke tests

The Java persistence layer is not responsible for creating WAL archives, yet it can automate **application-level recovery checks**: connecting to the right environment, reading markers, asserting invariants, and failing loudly on mismatches.

Java 17 example using a `DataSource` pointed at the **test restore database**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Set;
import javax.sql.DataSource;

public final class RestoreSmokeCheck {
    private final DataSource restoreOnlyDataSource;

    public RestoreSmokeCheck(DataSource restoreOnlyDataSource) {
        this.restoreOnlyDataSource = restoreOnlyDataSource;
    }

    public void verifyMarkersAndInvariants(Set<String> expectedMarkers)
            throws SQLException {
        if (expectedMarkers == null || expectedMarkers.isEmpty()) {
            throw new IllegalArgumentException("Missing expected markers");
        }
        try (Connection connection = restoreOnlyDataSource.getConnection()) {
            connection.setReadOnly(true); // Not a network-isolation mechanism.
            for (String marker : expectedMarkers) {
                try (PreparedStatement statement = connection.prepareStatement(
                        "SELECT amount FROM recovery_probe WHERE marker_id = ?")) {
                    statement.setString(1, marker);
                    try (ResultSet rows = statement.executeQuery()) {
                        if (!rows.next()) {
                            throw new IllegalStateException(
                                    "Missing restored marker: " + marker);
                        }
                        if (rows.getBigDecimal(1) == null
                                || rows.getBigDecimal(1).signum() < 0) {
                            throw new IllegalStateException(
                                    "Invalid amount for " + marker);
                        }
                    }
                }
            }

            String orphanSql = """
                    SELECT COUNT(*)
                    FROM recovery_probe_items i
                    LEFT JOIN recovery_probe p ON p.marker_id = i.marker_id
                    WHERE p.marker_id IS NULL
                    """;
            try (PreparedStatement statement =
                         connection.prepareStatement(orphanSql);
                 ResultSet rows = statement.executeQuery()) {
                if (!rows.next() || rows.getLong(1) != 0L) {
                    throw new IllegalStateException("Orphan items after restore");
                }
            }
        }
    }
}
```

This class is an **illustrative smoke check**, not a complete recovery test suite. You must also assert markers that **must NOT appear** after the recovery target, DB privileges, snapshot timestamp, schema, external systems, and real endpoints/transactions.

**Important:** `setReadOnly(true)` is only a JDBC hint/setting per driver and transaction; it **does not** replace read-only roles, network isolation, or avoiding routing to production. Test `DataSource`s must be built separately with verified endpoints before opening connections.

### Why must you boot the right application version?

An archive may restore the schema cleanly, yet the current Java release expects a new column or enum absent in the old backup. During drills:

- Record the **migration version** of restored data.
- Run a Java/JPA/MyBatis/JDBC driver version matching the recovery target's schema, or run forward migrations **on the test copy** via verified procedures.
- Never auto-run destructive migrations the moment a restored DB opens without evaluation.
- Test roles and multi-tenant scoping; running tests as superuser masks production failures.
- Block all external side effects—charges, emails, webhooks, consumers—before running the app against historical data.

## 12. Restoring cross-system application consistency

A single order may touch:

```text
PostgreSQL.orders
  -> PostgreSQL.outbox
  -> message broker
  -> payment provider
  -> object storage: invoice.pdf
  -> search index and cache
```

Restoring PostgreSQL to 09:59 **does not** make the payment provider refund a 10:03 charge, erase sent emails, or rewind consumer offsets. Downstream systems already processed post-target events and cannot roll back with a DB transaction.

Prepare a reconciliation table:

| Post-restore situation | Risk | Mitigation |
| --- | --- | --- |
| Payment captured while order missing in restored DB | Money collected without matching order | Look up by payment/operation ID; reconstruct accurately or refund via approved workflow |
| Outbox reverts to "unsent" | Re-sends event, email, or webhook | Idempotent consumers, inbox dedup, check recipient state |
| Broker offset ahead of restored DB | DB lacks outcomes consumers think are done | Controlled reconciliation and replay |
| Object storage has newer file while DB row is missing | Orphaned file | Reconcile metadata; retain or clean up per retention policy |
| DB row points to missing file | App errors downloading invoice | Restore matching object version or repair reference |
| Cache/search index holds newer data than DB | API serves inconsistent states | Invalidate or rebuild projections from authoritative source |

During drills, **never replay all events to live external systems**. Use sandboxes/mocks or read-only inspection modes to produce discrepancy reports and real-incident action plans.

## 13. Verifying permissions, encryption, and backup independence

A backup can exist yet **fail to recover because decryption keys are gone**. Conversely, if the same service account can delete live data and all backups, admin mistakes or malware can wipe both.

Inspect these layers:

1. **Encryption keys:** can decryption keys be retrieved if primary infrastructure fails; are access controls and emergency key-grant procedures clear?
2. **Account separation:** backup-creation jobs must not inherently hold rights to delete immutable retention; Java runtime accounts must have zero access to historical vaults.
3. **Out-of-failure-domain copies:** at least one copy resides outside the source's host/volume/account/failure region, matching business risk goals.
4. **Retention/immutability:** retain enough recovery points for late-detected errors; never prune old backups before newer ones are verified.
5. **Checksums and manifests:** track file integrity, schedules, versions, and full/incremental/WAL dependencies.
6. **Personal data:** when restoring for tests, enforce restricted access, private networks, short TTLs, and data sanitization per policy; never upload dumps to public systems.
7. **Post-drill cleanup:** explicitly identify which test environments may be deleted; never run wildcard cleanup scripts lacking target checks.

Drills should also test scenarios where **operators lack root or production superuser privileges**. If a procedure only works with overly broad privileges, that is an operational and security gap to fix.

## 14. When to choose failover, logical restore, PITR, or selective data repair?

| Incident | Usually sensible response | Must verify |
| --- | --- | --- |
| Primary lost while data remains valid | **Failover** to an eligible replica | Fencing, ACKed commits, routing, RPO |
| Accidental delete propagated to replicas | **PITR on an isolated copy**, then decide cutover/repair | Recovery target and valid post-point transactions |
| One table corrupted while others keep writing | Restore separately then **selective repair** | FK relationships, newer data, auditing |
| Moving objects across compatible DBs | **Logical backup/restore** or targeted export | Ownership, schemas, extensions, disk space |
| Total cluster loss, no usable replica | **Physical restore** from base + WAL or equivalent tool | Complete artifacts, RTO, permissions, target infra |
| Severe data corruption or malware | **Restore from clean point** in isolated environment | Trusted backup source, keys, blast radius |

Never run a destructive restore straight over production merely because a backup is handy. Often you can **spin up the recovery copy separately, extract accurate records, and apply a repair transaction** to avoid wiping out valid transactions from unaffected users.

## 15. A checklist with PASS/FAIL criteria

A drill should have **objective criteria** defined **before execution**:

| Check item | PASS when | FAIL when |
| --- | --- | --- |
| Source identification | Backup ID, source cluster, format, time, version clearly known | Cannot identify corresponding copy |
| Accessibility | Retrieved all files, WAL, and keys via designated permissions | Requires missing credentials or files absent |
| Integrity | Checksums/manifests valid per tool rules | Corrupt files or broken dependency chain |
| Database restore | Process finishes and server boots per runbook | Restore errors or DB fails to start |
| Data boundary | Markers/operation IDs match recovery target | Pre-target data missing or unexplained discrepancies |
| Invariants | Zero violations of defined rules | Orphans, wrong balances, or constraint drift |
| App compatibility | Java smoke and transaction tests pass in sandbox | App fails on schema, permissions, or config |
| External dependencies | Reconciliation plan covers objects/events/payments | Unclear how to resolve cross-system drift |
| Security | Zero writes to live systems; credentials and data safeguarded | Workers/side effects leak outside sandbox |
| RPO/RTO | Measured numbers fall within committed targets | Exceeds thresholds or unmeasurable |
| Repeatability | Runbook can be executed by another on-call responder | Relies on undocumented tribal steps |

Never use one blanket `SUCCESS` badge to hide that several items were only **PARTIAL**. Reports must document **unmet criteria and business impact**. If external data isn't available to verify, mark `NOT VERIFIED` rather than assuming PASS.

### Sample drill report

```text
Drill ID: RESTORE-2026-11-22-01
Scenario: logical restore after data error (isolated environment)
Source: orders_drill_source, PostgreSQL version [...]
Backup ID: orders_drill_2026-11-22.dump
Target: restore-lab.internal / orders_drill_restored
Recovery point: dump file snapshot
Start: [...]
DB restore completed: [...]
Business + API checks completed: [...]
RPO observed: [...] / RPO target: [...]
RTO observed: [...] / RTO target: [...]
Integrity checks: PASS / FAIL
Schema/permissions checks: PASS / FAIL
Java smoke tests: PASS / FAIL
External reconciliation: PASS / NOT VERIFIED / FAIL
Security isolation: PASS / FAIL
Issues and follow-up owner: [...]
Overall: PASS / PARTIAL / FAIL
```

This is a **document template**, not measured results. Never fabricate timestamps or claim RTO is met without running the full end-to-end procedure.

## 16. Scheduling drills and avoiding "once and done"

A restore drill remains valuable only when repeated after major changes: DB growth, PostgreSQL upgrades, object-storage shifts, secret/KMS rotations, cloud region moves, schema changes, or new downstream integrations.

A scaled program might combine:

- **Daily/automated checks:** did backup jobs run, are manifests/checksums valid, did WAL archiving stall, is retention intact?
- **Periodic sandbox restores:** restore a logical or physical copy, run baseline checks, record real durations.
- **Planned PITR/failover drills:** test accidental deletion, missing WAL, lagging replicas, simulated cutover, and recovery paths.
- **Emergency workflow drills:** rotate operators, simulate unavailable keys, verify runbooks and emergency privilege grants.
- **After every major schema/infra change:** verify current releases can still restore from retained backups.

No single cadence fits every company. Choose frequency by data criticality, change rate, error-detection windows, and compliance rules. **Metadata-only checks** can run more frequently than **full restores**, yet never replace restore drills.

### How to integrate recovery into CI/CD pipelines?

You can add an independent job:

```text
1. Fetch a test backup approved for CI exposure.
2. Provision a PostgreSQL sandbox.
3. Restore the archive.
4. Verify markers, schemas, FKs, and business invariants.
5. Boot the Java application with email/payment/queue disabled.
6. Run API and repository smoke tests.
7. Collect durations/logs, publish report, destroy test environment per policy.
```

Never pull a production backup containing PII straight into public CI or expose it to arbitrary pull-request branches. CI pipelines can use synthetic data; **high-security drills** using real copies should run in dedicated, tightly controlled environments.

## 17. Common errors and troubleshooting failed restores

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| `pg_restore --list` works yet restore fails | Roles, extensions, object dependencies, data/constraints, privileges, disk space | Inspect first error, test on clean target DB, check versions |
| Logical restore lacks users/roles | Single-DB `pg_dump` omits cluster-wide globals | Restore/provision roles under control and test permissions |
| Physical restore missing WAL | Broken archive chain, short retention, wrong `restore_command` | Reconcile backup manifest, archive, timeline, and recovery target |
| Abnormally slow restore | Large volume, low I/O, index builds, WAL replay, under-provisioned host | Measure each phase and bottleneck rather than total time only |
| DB boots yet Java API errors | Schema/migration mismatch, driver, enums, configs, secrets | Match app version, inspect JDBC and sanitized logs |
| Tables exist yet business numbers are wrong | Wrong recovery target, pre-existing bad source data, divergent post-restore logic | Compare markers, operation IDs, business totals, audits |
| Lost recent data after PITR | Rolled back to past point without replaying/reconciling valid transactions | Isolate post-target changes and plan reconciliation |
| Test sent real emails/payments | Failed to isolate external dependencies | Halt test, isolate network/credentials, investigate side effects |
| Restore fails to decrypt | KMS key/secret missing or access denied | Test key access and emergency authorization procedures |
| Drills always pass on tiny DB yet production misses RTO | Scale, storage hardware, and workload differences | Test at near-realistic scale, measure throughput and time-to-ready |

**Never blindly retry restoring onto a partially imported database.** Re-running can cause duplicate tables/rows or muddy state. Depending on the backup tool, use transactional restores or wipe and recreate a clean test environment after fixing the cause.

## 18. Dangerous misconceptions

1. **"Backup job says SUCCESS so restore will definitely succeed."** Files, privileges, environment, and application remain unverified.
2. **"We have read replicas so we don't need restore drills."** Replicas can replicate accidental deletes too.
3. **"Reading the header/manifest is enough."** Valid metadata does not prove data or the app works.
4. **"Having `pg_dump` lets us PITR to any timestamp via WAL replay."** Logical dumps are not physical base backups for PostgreSQL WAL recovery.
5. **"Having a base backup means having all subsequent WAL."** Continuous WAL archiving is required for the desired recovery point.
6. **"Restore succeeded so roles/ACLs are right."** Tests using superuser or skipping owner/privileges hide authorization defects.
7. **"Matching `COUNT(*)` means accurate data."** Rows can change values or drop/duplicate without altering total count.
8. **"PITR before a delete removes only the delete."** Valid post-target transactions also disappear unless reconciled.
9. **"RTO is the runtime of a restore command."** Also includes detection, key access, provisioning, verification, app readiness, and routing.
10. **"Starting the restored app identically to production is the best test."** Risks emitting real emails, charges, or events.
11. **"Encrypted means no need to test key retrieval."** Missing decryption keys render copies useless.
12. **"Testing once is good forever."** DB versions, sizes, schemas, topologies, and permissions evolve.
13. **"Just restore the database; other systems sync automatically."** Queues, object storage, payments, and caches need separate reconciliation.
14. **"One engineer restoring manually means we have a runbook."** Must verify repeatability and execution permissions across other responders.
15. **"Zero SQL errors means data is business-valid."** Restoring to a buggy snapshot still creates a structurally valid database.

## 19. Self-check exercises

**Q1.** Nightly backups report success, yet no data-import test has ever run. Can the system be declared compliant with a 30-minute RTO?

**Q2.** A `pg_dump -Fc` was taken on PostgreSQL. `pg_restore --list` succeeds, yet real restore fails due to a missing extension. What did the initial check prove, and what step was missed?

**Q3.** Base backup at 02:00, WAL archived continuously until 09:00, then broke. Accidental deletion commits at 10:30. Can recovery to 10:29 be asserted?

**Q4.** A primary and two replicas all applied a wrong `DELETE`. Should we promote a replica to rescue deleted rows, or find a recovery point before the bad command?

**Q5.** PITR to 09:59 drops a 10:00 error, yet at 10:05 a valid payment was settled by the partner. Can all apps simply switch to the 09:59 DB and ignore the payment?

**Q6.** A test restore runs as superuser and strips all object privileges; later the production API using a service role hits `permission denied`. Which drill criterion was omitted?

**Q7.** A backup passes checksums yet lacks the KMS key to decrypt. Can it be marked PASS because the artifact is intact?

**Q8.** Two restored tables match source `COUNT(*)` values, yet total payment amounts diverge. Should recovery be declared successful?

**Q9.** A restore boots on the production network with live consumer and webhook configs. What risk arises and what must change?

**Q10.** A Java app creates an order on the primary, reads immediately from a lagging replica, and gets 404. Does this prove the backup is wrong?

**Q11.** A team measures RTO solely by `pg_restore` runtime, omitting VM creation, privilege grants, API tests, and DNS switches. Why is that number misleading?

**Q12.** In the lab, marker `BEFORE_BACKUP` is present while `AFTER_BACKUP` is absent in a PITR intended to recover after `AFTER_BACKUP`. How should you proceed?

**Q13.** A system runs daily logical backups, WAL archiving, and periodic physical backups. Why must drills test both logical restores and PITR separately?

**Q14.** Backups live in the same administrative account and region as the primary. Do they reliably protect against ransomware or regional loss?

**Q15.** Post-restore, queue offsets show event E was processed, yet E's output row is gone from the DB. Should E be automatically reprocessed without checks?

**Answer hints:**

1. **No.** You only have evidence the backup job ran, without measuring end-to-end recovery to application readiness.
2. `--list` only parses archive metadata; actual restore, extension/role/schema checks, and app execution were missing.
3. **No.** PITR to that point requires complete WAL; investigate the gap or pick an alternate plan.
4. You need **backup/PITR or a trusted historical source**, since replicas replicated the deletion.
5. **No.** Reconcile and preserve/reconstruct valid post-target transactions without double charging.
6. Missing verification of real **roles, ACLs, and service accounts**, plus security configuration.
7. **No.** An undecryptable artifact does not meet recovery goals.
8. **No.** Row counts do not guarantee accurate values or business invariants.
9. Can emit live side effects, corrupt data, and cause duplicates; isolate networking/credentials/workers.
10. **No.** That reflects replication lag and unguaranteed read-your-writes, distinct from backups.
11. RTO must include detection, provisioning, restore, verification, reconnection, and service readiness.
12. Not PASS: inspect recovery target, WAL archive, timeline, marker commit point, and replay steps.
13. Both recovery paths carry distinct artifacts, risks, and limits; logical restore does not prove PITR and vice versa.
14. **No.** Failure domains and privileges are unseparated; implement independent/immutable/segmented policies per risk.
15. **No.** Reconcile idempotency, recipient state, and business data before replaying to avoid duplicate side effects.

## Conclusion

**A successful backup job is a necessary condition, not final proof of recoverability.** Only by actually rebuilding the database, recovering to the exact transaction point, verifying schemas/privileges/invariants, running the Java app in an isolated environment, and timing from incident to readiness do you learn whether the backup design meets real needs.

In **DATA_PERSISTENCE_FUNDAMENTALS**, a reliable recovery program unites **logical/physical backups, WAL/PITR, retention and failure-domain isolation, repeatable runbooks, measured RPO/RTO results, data correctness tests, and reconciliation of out-of-DB side effects**. Drills must run periodically and after major changes; the goal is not hoarding backup files, but **preserving the ability to return the system to an accurate, servable state during a real incident**.
