# Verifying Integrity and Readability of Backup Copies

In the **Backup and Recovery** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, having a backup file does not mean the Java system can recover data during an incident. A file can exist yet be truncated; decompress cleanly yet miss data; contain complete data yet lack WAL to recover to the desired point; or restore the database successfully while the application fails to log in, read tables, or pass business invariants.

**Verifying integrity and readability of backup copies** requires answering several distinct questions: **does the copy have complete, unaltered bytes; can it be decrypted and decompressed; does it belong to a consistent backup chain; can it restore into a running database; and can the application actually read the required data?**

For Java systems, the final benchmark is not a `RESTORE` command returning exit code 0. It is restoring schema, data, permissions, and persistence protocols so the application resumes operating without violating transactions, idempotency, security boundaries, or committed recovery objectives.

## 1. A copy that "exists" differs from a copy that "restores"

Suppose a PostgreSQL system has a nightly cron job producing `shop-2026-11-22.dump`. The dashboard shows "backup completed" and a file size of 12 GB. That **only proves the job reported completion and data was written**; it does not prove:

- All bytes were written/transferred accurately and remained unaltered afterward.
- The file format and tool version match the restore procedure.
- Decryption keys and compression codecs remain usable.
- The backup contains the exact databases, schemas, tables, roles, and business data requiring protection.
- A physical copy includes the WAL, files, and incremental chain required for recovery.
- The restored database passes structural checks, starts up, and serves queries.
- The Java application account can connect and read/write the required objects.
- The recovery point meets **RPO** and the restore process meets **RTO**.

**Operational principle:** a backup should only be considered **verified recoverable** after passing checks tailored to the backup type, DBMS, application architecture, and data risk.

## 2. Six verification layers from file to business logic

Checks can be organized into progressively stronger layers:

```text
Backup job creates artifact
          |
          v
 [1] Presence and metadata
     Right source, timestamp, size, format?
          |
          v
 [2] Byte integrity
     Checksums/hashes/signatures/manifests match?
          |
          v
 [3] Decryption/decompression/format readability
     Keys, codecs, tool versions available?
          |
          v
 [4] Backup-set completeness
     Base + incrementals + WAL + globals present?
          |
          v
 [5] Restore in an isolated environment
     DB boots, structure/constraints/indexes valid?
          |
          v
 [6] Application and business verification
     Java connects, reads/writes accurately, data reconciles?
          |
          v
  Record evidence, RPO/RTO, readiness decision
```

| Layer | Example check | Proves | Does NOT prove |
| --- | --- | --- | --- |
| 1. Metadata | Check filename, size, schedule, backup job ID. | Artifact was created and located. | Internal data is valid. |
| 2. Byte integrity | SHA-256, manifest, source–target checksum match. | Bytes unchanged relative to trusted reference. | Original contents were valid or complete. |
| 3. Format | Test decryption, decompression, opening archive. | Tool can parse container/structure. | Every table restores and app runs. |
| 4. Backup set | Verify continuous base/incrementals/WAL. | Components required by recovery plan exist. | Full replay will succeed. |
| 5. Restore | Spin up isolated instance, replay, verify structure. | Data can return to a running DBMS. | Business contracts and Java clients work. |
| 6. Business | JDBC smoke tests, invariants, point comparisons. | Critical features work on restored data. | Zero hidden bugs across every table/edge case. |

Never use a Layer 2 check to claim Layer 5 or 6 is done. **Good checksums are useful prerequisites, not recovery tests.**

## 3. Know the backup type before choosing verification checks

An organization may employ multiple backup forms:

| Type | Typical contents | Strengths | Key verification focus |
| --- | --- | --- | --- |
| **Logical dump** | SQL or archive with object definitions and data. | Flexible object restore, portable/comparable schemas. | Archive readability, schema/data restore, roles/extensions, semantics. |
| **Physical/base backup** | Copies of cluster/database files per DBMS mechanics. | Restores entire cluster; often suited to large DBs. | Manifest, file data, WAL, version/architecture, startup test. |
| **Incremental/differential backup** | Only data changed relative to a baseline point. | Saves storage and capture time. | Complete base → incremental chain, ordering, and combine step. |
| **Continuous WAL/redo archive** | Log records to replay after a base backup. | Point-in-time recovery (PITR), tighter RPO than periodic backups alone. | Continuous segments/timelines, decryption, and replay to target. |
| **Volume/snapshot** | Block/volume image at a point in time. | Fast capture where infrastructure supports. | Consistency with DB/WAL, complete volume set, attach/boot capability. |
| **Managed DB backups** | Snapshots/PITR per provider contract. | Provider manages infrastructure steps. | Verify achievable restore points, real restore runs, account/quota limits. |

Concrete examples:

- `pg_dump` normally produces a **logical backup** of one database; a single-database dump omits cluster-wide roles/tablespaces and global config.
- `pg_basebackup` produces a **physical base backup** of a PostgreSQL cluster; recovery depends on format, manifest, WAL, and compatibility.
- Filesystem/volume snapshots **are not automatically safe** if data and WAL spans are captured inconsistently or without DBMS-required coordination.

**Never apply `.dump` checks verbatim to a physical backup directory.** Each type has distinct structure and verification tools.

## 4. Identify "the right copy" using traceable metadata

Before verifying checksums, confirm the artifact originates from the right source. At minimum, store:

- Stable **Backup ID** and backup type (logical/physical/incremental).
- Source system identity, database/cluster, and environment—avoid confusing production with staging.
- Backup start/end timestamps, recoverable data freshness, and timezone.
- PostgreSQL/DBMS version, backup tool version, format/compression/encryption.
- Artifact list, object-store bucket/path, sizes, and checksums/manifests.
- Encryption/KMS key ID (never raw secrets), creator principal, and retention policy.
- For physical/PITR: base backup, incremental dependencies, WAL range, timeline, and recovery point.
- Results of each verification check, verifier tool version, and last restore-test date.

**Illustrative** metadata record, not a mandatory schema:

```yaml
backup_id: shopdb-full-20261122-0100
source_environment: production
source_database: shopdb
backup_type: logical_custom
created_at_utc: "2026-11-22T01:00:00Z"
database_major_version: 17
archive_name: shopdb-full-20261122-0100.dump
archive_size_bytes: 12500000000
checksum_algorithm: sha256
sha256: "<trusted-digest-recorded-separately>"
encryption_key_reference: "kms-key-alias-or-id"
retention_class: daily
verification_status: pending_restore
```

Values in this example illustrate structure only, **not a real backup run**. Metadata must reside where versioning and write permissions are controlled. If an attacker can alter both the backup file and the checksum stored beside it, hash comparison **does not protect against intentional tampering**.

## 5. Checksums, hashes, and signatures: what exactly do they verify?

A checksum/hash like SHA-256 produces a byte fingerprint of an artifact. When rechecked, if the digest differs from a trusted reference, the file may be corrupt, truncated, or altered.

```text
After backup:
  artifact bytes ----> SHA-256 ----> original digest stored securely

After transfer/storage:
  artifact bytes ----> SHA-256 ----> new digest
                                  |
                         match reference?
                         /              \
                       Yes               No
                       |                  |
          bytes match reference     stop / investigate
```

On Linux hosts, you can run:

```bash
# Run where read access to the backup and verification are authorized.
sha256sum /backups/shopdb-full.dump

# If the SHA-256 manifest comes from a trusted source:
sha256sum --check /backups/shopdb-full.sha256
```

On Windows PowerShell:

```powershell
Get-FileHash -LiteralPath 'D:\Backups\shopdb-full.dump' -Algorithm SHA256
```

**Scope of guarantee:**

1. Hashes compare **file bytes**, not whether the file has all tables or a transactionally consistent snapshot.
2. A file could be flawed at creation time; a checksum computed on a broken file will still "match."
3. Hashes do not prove confidentiality. Backups containing sensitive data still require encryption and strict access controls.
4. To resist malicious tampering, you need an **authentic source for manifests/digests**, such as digital signatures or metadata protected by independent permissions/immutability.
5. For multi-file backups, maintain manifests covering the **entire file set** and dependency relationships, not just one large file's hash.

If files are encrypted, specify whether checksums apply to **ciphertext** or **plaintext**. Hashing ciphertext verifies storage/transfer; testing decryption and hashing plaintext additionally verifies content accessibility after decryption. Keeping plaintext on disk is not required to perform the check.

## 6. Compression and encryption: can the copy still decompress and decrypt?

An artifact can keep every byte intact yet remain **unusable** because:

- Access to the KMS key or decryption passphrase was lost.
- The key was deleted/rotated improperly or version metadata is missing.
- Compression codecs/tools are incompatible with the recovery environment.
- Provider-level encryption or multi-part settings are misconfigured in DR.
- Container compression looks intact, yet an inner member is corrupt.

For plain gzip files, you can run:

```bash
# Meaningful only for gzip files, not all .dump formats.
gzip -t /backups/shopdb.sql.gz
```

`gzip -t` detects many stream/CRC corruption errors; it **does not verify that the SQL inside can execute or holds enough business data**.

For encrypted backups, checks should:

1. Use the actual **recovery identity** and decryption permissions, not just the backup creator's permissions.
2. Confirm keys/credentials remain retrievable and KMS region/account policies support DR scenarios.
3. Test-decrypt in an isolated environment using controlled streams to avoid leaving plaintext on shared directories.
4. Parse/decompress the format cleanly, then proceed to deeper checks.
5. Record evidence that **decryption succeeded**, without logging passwords, key material, or customer data.

**Never let restore testing depend on credentials held by one person or a KMS residing inside the very region assumed to be lost.**

## 7. PostgreSQL logical backup: `pg_dump` and `pg_restore`

Example creating a logical backup in custom archive format:

```bash
# Run as a dedicated backup role with appropriate read permissions.
# Connectivity/secrets supplied via deployment mechanism; never embed passwords.
pg_dump --host=db-primary \
        --username=backup_reader \
        --dbname=shopdb \
        --format=custom \
        --file=/backups/shopdb-full.dump
```

`pg_dump` takes a consistent snapshot via its protocol while the database serves concurrent transactions. Yet backup results **depend on dump scope, read privileges, exclude options, format, and object accessibility**.

### Inspecting archive structure without restoring

For custom archives or formats supported by `pg_restore`:

```bash
pg_restore --list /backups/shopdb-full.dump
```

This listing confirms the archive is recognizable and prints its **table of contents (TOC)**: schemas, tables, data sections, sequences, and objects stored per format. This is an **initial check**; it does not prove the entire payload reads cleanly or executes without error on the target database.

Do not confuse two artifact formats:

- `pg_dump --format=custom` → use `pg_restore` to list and restore.
- `pg_dump --format=plain` → plain SQL file typically executed with `psql`; `pg_restore --list` is not for this format.

### Test-restoring a logical dump into an isolated database

In a **test environment**, with an empty database provisioned under proper privileges:

```bash
# Isolated environment: never point at production.
createdb --host=restore-lab --username=restore_operator shopdb_restore

pg_restore --host=restore-lab \
           --username=restore_operator \
           --dbname=shopdb_restore \
           --exit-on-error \
           --no-owner \
           --no-acl \
           /backups/shopdb-full.dump
```

Passing `--no-owner` and `--no-acl` here **only illustrates restoring data/objects in a lab** lacking source roles. They **do not restore the production permission model**. For end-to-end DR validation, **recreate roles/privileges and test using the real runtime identity**, never treating an ACL-stripped restore as sufficient.

For clusters with global objects like roles/tablespaces or extension dependencies, maintain a separate workflow to back up and restore **components omitted from a single-database logical dump**. Some workflows use `pg_dumpall --globals-only`, though that file also carries sensitive privileges/roles and needs matching protection and review. Never execute globals scripts against a running system without reviewing their impact.

**Highlight:** `pg_restore --list` succeeding is very different from `pg_restore --exit-on-error` succeeding, and both still differ from Java completing business workflows post-restore.

## 8. PostgreSQL physical backup: manifest and `pg_verifybackup`

For physical backups, PostgreSQL provides manifest verification. Example using plain format:

```bash
# Run on a backup host/volume with appropriate replication privileges.
# Never reuse a production data directory.
pg_basebackup --host=db-primary \
              --username=backup_operator \
              --pgdata=/backups/base-001 \
              --format=plain \
              --wal-method=stream \
              --progress

# Verify using the tool matching your PostgreSQL version.
pg_verifybackup /backups/base-001
```

When a valid manifest is present, `pg_verifybackup` verifies consistency of the file set listed in the manifest and file checksums; it can also check required WAL within the tool's and configuration's scope. Behavior depends on PostgreSQL version, backup layout, WAL presence, and flags. Consult exact version documentation before interpreting exit codes.

**Critical limitations:**

- Not every file in a cluster is checked as an ordinary file; certain files/directories are excluded by tool rules.
- Manifest verification **does not replace actual startup and crash recovery**.
- If a backup came from another tool or lacks a manifest, do not assume a generic command proves verification.
- Having enough WAL to finish the base backup **differs** from having a full WAL archive for PITR to an arbitrary point hours later.
- If PostgreSQL archives WAL outside the backup directory, verify the WAL chain and test replay through that exact recovery path; checking the base directory alone is insufficient.

**Physical copies must also match the recovery environment**: PostgreSQL major version, CPU architecture/data layout, extensions, configuration, and WAL provisioning. Never drop a physical backup straight into a live data directory to "see if it opens."

## 9. Page checksums differ from backup checksums and manifests

In PostgreSQL you may encounter at least three forms of corruption detection:

| Type | Scope | Detects | Does NOT guarantee |
| --- | --- | --- | --- |
| **Backup file hash** | Bytes of backup file/object. | File differs from reference digest. | Internal DB contents are valid. |
| **Backup manifest/verification** | Backed-up file set and manifest checksums. | Missing/altered files or certain backup-set/WAL issues. | Restore/PITR and business flows will succeed. |
| **Database page checksum** | Data pages checked by the engine per config. | Certain forms of page-level corruption when read/checked. | All objects, logs, files, apps, and backups are flawless. |

PostgreSQL data checksums must be explicitly enabled/configured for a cluster; never assume every system has them on. A cluster without page checksums can still use backup manifest hashes, yet their error-detection scopes **differ**.

Post-restore, consider PostgreSQL version-compatible structural verification utilities for tables/indexes alongside logical data checks. They complement each other yet **never replace use-case testing**.

Never treat "zero checksum errors" as proof that a buggy `UPDATE` didn't corrupt balances: checksums detect byte/page corruption within specific layers, not business rules like "ledger debits and credits must balance."

## 10. WAL and completeness of the point-in-time recovery chain

A recovery request is rarely "give me yesterday's database," and more often **"restore to right before the accidental operation at 14:07."** For PITR, you need:

1. A valid base backup prior to the target time.
2. WAL needed to make the base backup consistent and replay to the target.
3. A **continuous, timeline-accurate** WAL chain per recovery rules.
4. Working restore command/WAL source, decryption permissions, and compatible tooling.
5. Target specified by timestamp, transaction ID, LSN, or supported restore point, verified after restore.

```text
Base backup (t0)
      |
      v
WAL segment A ----> segment B ----> segment C ----> segment D
      |                 |                |              |
      +-----------------+----------------+--------------+
                        chain needed for replay
                                      |
                          Target t3 inside segment C
```

If segment B is missing, having a clean base backup and segments C/D is **not enough** for continuous replay to t3. With incremental backups, you also need every prerequisite incremental before assembling a restorable base.

### Checking WAL requires more than filenames

Reconciliation should inspect:

- Where the backup starts/ends and what WAL range is mandatory.
- All required segments/timeline history files exist with valid checksums/metadata.
- Archive commands do not report false success before durable remote persistence.
- Read access, decryption, and WAL fetch throughput in the DR environment.
- WAL retention does not prune segments still required by an active base backup.
- Whether failovers created new timelines and how procedures target the right branch.

For **final confirmation**, actually restore into an isolated environment and verify the achieved timeline and target. Sequential filenames alone do not prove every WAL record is readable and applicable.

## 11. Testing PITR: hitting the right point, not just starting up

A PITR drill workflow might look like:

1. Choose a verified base backup and a target timestamp inside the available WAL archive window.
2. Spin up an isolated recovery host/cluster with safe recovery settings.
3. Declare the target using your PostgreSQL version's recovery mechanisms.
4. Let the DBMS replay WAL to the target without letting production apps write to this cluster.
5. Verify recovery status and the actual achieved time/point.
6. Query expected data or markers **present before** and **absent after** the target.
7. Save evidence, recovery timings, and encountered errors.

Hypothetical example:

```text
13:55:00  Order #A commits
14:02:00  Payment #B commits
14:07:30  Buggy job accidentally deletes rows
14:10:00  Error detected and isolated

PITR target: before the 14:07:30 delete,
with explicit timezone and transaction/LSN evidence if needed.

Post-restore checks:
  Order #A exists
  Payment #B exists
  Pre-delete data preserved
  Changes committed after target absent per PITR contract
```

**Wall-clock timestamps are not always sharp enough to separate close transactions.** When high precision is needed, locate transaction boundaries/LSNs or reliable markers, accounting for DBMS commit semantics and WAL order.

Never pick "before 14:07" purely because an app log showed that timestamp: service clocks can drift, logs write before/after commit, events arrive late, and transactions may still be open.

## 12. Isolated restore: minimum safety controls

**Restore drills must never impact production.** A production backup can contain:

- Old credentials/service endpoints.
- Unpublished outbox events, pending scheduled jobs.
- Webhook subscriptions and email/SMS configurations.
- Personal data, payment tokens, and access credentials.
- Integration configs capable of calling external APIs.

Therefore, the restore test environment requires:

| Control | Purpose |
| --- | --- |
| **Isolated network / egress deny** | Never accidentally send emails, charge cards, call webhooks, or mutate external systems. |
| **Separate cluster names and DNS** | Never confuse production JDBC URLs with the restore lab. |
| **Dedicated recovery credentials** | Never leave production passwords in test files/directories. |
| **Least-privilege access** | Only the drill team sees real data; actions are audited. |
| **Disable auto-starting consumers/schedulers** | Prevent replaying snapshot outbox events and jobs. |
| **No public endpoints** | Prevent leaking backup data through a test app. |
| **Environment teardown plan** | Scrub temporary data and keys per security policy. |

The right order is **network and permission isolation first → restore → verify data → only start apps with side effects disabled**. Planning to "remember to turn off schedulers after restore" is usually too late: schedulers can fire the instant a process boots.

For sensitive data, consider masking copies shared for development, while **DR recovery drills must verify restoring the real backup format**. Masking must not hide defects in schemas, constraints, or real data types.

## 13. Database readability: structural and system checks

Post-restore, a server answering "ready" is necessary but insufficient. Check:

1. Database accepts connections and runs SQL on the expected version.
2. Key schemas, tables, views, sequences, functions, extensions, and structures are present.
3. Indexes, constraints, foreign keys, and collations meet operational conditions.
4. Roles/permissions can be restored/applied per runbook.
5. Sizes/schemas do not diverge unexpectedly from backup metadata.
6. Representative queries can read large tables or previously failing tables.
7. If data/application-layer encryption is used, critical values decrypt with the right keys.
8. Application dependencies (extensions, custom types, stored procedures) work post-restore.

Example read-only PostgreSQL checks **on the restored lab DB**:

```sql
SELECT current_database(), current_user, version();

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'shop'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;

SELECT extname, extversion
FROM pg_extension
ORDER BY extname;

SELECT COUNT(*) AS orders_restored
FROM shop.orders;
```

`COUNT(*)` checks **readability**, not per-row accuracy. On huge tables, full counts consume heavy I/O/CPU; budget them appropriately in drills and pair with targeted queries and structural checks so tests do not overload the lab.

### "Readable" must be verified from the application's perspective

A DBA logging in as superuser and reading tables does not prove the Java runtime account can read them. Retest using the **actual application role and settings**, covering:

- Required `SELECT`/`INSERT`/`UPDATE` grants under least privilege.
- `search_path`, RLS, and tenant context in the connection pool.
- JDBC driver, data types, timezone, and character encoding.
- Entity/DTO mapping in JPA or repositories.
- Constraints relied upon by use cases.

## 14. JDBC smoke test for restored data

A Java smoke test can open a **read-only** connection to the restore lab and read representative records. Example:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;

public final class RestoreReadSmokeTest {
    public record OrderSnapshot(
            UUID id, String status, long totalCents
    ) {}

    public static OrderSnapshot readOrder(
            String jdbcUrl,
            String username,
            String password,
            UUID expectedOrderId
    ) throws SQLException {
        // Only pass a URL pointing to the isolated restore lab.
        try (Connection connection = DriverManager.getConnection(
                jdbcUrl, username, password)) {
            connection.setReadOnly(true);
            String sql = """
                SELECT id, status, total_cents
                  FROM shop.orders
                 WHERE id = ?
                """;
            try (PreparedStatement statement =
                    connection.prepareStatement(sql)) {
                statement.setObject(1, expectedOrderId);
                try (ResultSet rs = statement.executeQuery()) {
                    if (!rs.next()) {
                        throw new IllegalStateException(
                                "Expected order not present in restore");
                    }
                    return new OrderSnapshot(
                            (UUID) rs.getObject("id"),
                            rs.getString("status"),
                            rs.getLong("total_cents")
                    );
                }
            }
        }
    }
}
```

This is an **illustrative example** using standard JDBC with PostgreSQL UUIDs, not a complete standalone harness. URLs, credentials, and test IDs must come from secure drill configs; never hard-code passwords or log real customer IDs publicly.

What this test confirms:

- The driver connects to the restored database.
- The runtime identity can read the required table and columns.
- An expected row exists and type mapping works.

What remains unproven: every row is right, writes succeed, new transactions commit, RLS across tenants holds, or all invariants pass. Extend with integration tests using fixture/reconciliation checkpoints and write tests **strictly inside the isolated lab**.

## 15. Reconciling business data after restore

A backup can have intact bytes and boot cleanly yet hold **corrupted business data from before the backup ran**. Business checks should verify predefined invariants and checkpoints.

Commerce system examples:

| Invariant or evidence | Check method | Condition |
| --- | --- | --- |
| Non-negative inventory | Query rows where `available < 0`. | Know schema and reservation rules. |
| Single final outcome per request ID | Check unique constraints and logical duplicates. | Stable business identifiers exist. |
| Debits/credits balance in ledger | Aggregate ledger at consistent point. | Avoid context-free materialized balances. |
| Valid order statuses | Compare against state machine and latest events. | State transitions are versioned. |
| Referential integrity | Check foreign keys and intentional orphans. | Related data lies within backup scope. |
| Pre-/post-PITR markers | Verify markers/orders before vs. after target. | Time/timeline boundaries properly defined. |
| Subset row/aggregate counts | Compare against trusted same-timestamp snapshot/reconciliation. | Never compare mistakenly against hours-newer production. |

Example SQL checking restored data:

```sql
-- Example table names only; adapt to your real application schema.
SELECT COUNT(*) AS negative_inventory_rows
FROM shop.inventory
WHERE available < 0;

SELECT COUNT(*) AS invalid_order_states
FROM shop.orders
WHERE status NOT IN ('DRAFT', 'SUBMITTED', 'CANCELLED');

-- Check data against a separately managed set of test markers.
SELECT id, status, total_cents
FROM shop.orders
WHERE id IN (:known_order_ids);
```

On tables with `CHECK` constraints, queries may find zero new errors because constraints blocked bad writes upfront; still valuable to confirm restored data reads cleanly. With legacy imports, previously disabled constraints, or cross-table business rules, deeper checks are needed.

**Never compare row counts from a 01:00 backup against 09:00 production and treat the difference as corruption.** Production may have processed millions of additional transactions. Compare against a checkpoint/snapshot/marker at **the same consistency point**.

## 16. Content accuracy vs. backup-scope completeness

A successful restore can still omit things the application needs:

- Another database in the same system.
- Cluster roles/privileges, tablespaces, extensions, or server configs.
- Blobs or attachments living in object storage outside PostgreSQL.
- Auxiliary service schemas, event logs, idempotency records, or outbox tables.
- Application-level secrets/KMS keys needed to decrypt fields.
- Records in external SaaS/payment providers outside DB backups.

For instance, the Order DB backup is complete, yet invoice images in object storage were deleted without a separate backup. Confirming `orders` is readable **does not restore invoice files**.

A **recovery inventory** should capture:

```text
Business capability: Order Lookup
   |
   +-- Order DB snapshot / WAL
   +-- Roles, schemas, extensions
   +-- Object storage holding documents
   +-- KMS / decryption keys
   +-- Runtime configuration and secrets
   +-- Compatible application / JDBC driver version
   +-- Events / integrations needing post-incident reconciliation
```

**Database backup** and **business-capability recoverability** differ in scope. When a workflow spans multiple data stores, define **cross-system consistency points** and reconciliation plans when stores restore to slightly different times.

## 17. RPO, RTO, and evidence instead of estimates

Two core objectives:

- **RPO (Recovery Point Objective):** acceptable data loss in time. E.g., "at most 15 minutes of confirmed data lost within designed failure scope."
- **RTO (Recovery Time Objective):** allowed duration to restore service to the defined scope and target state.

For example, daily full backups without continuous WAL: even if checksums pass, potential RPO approaches a full day. Conversely, continuous WAL archiving can narrow potential data loss yet **does not guarantee actual RPO** if archiving lags or loses segments.

### Calculating on a hypothetical scenario

Suppose an incident occurs at 15:00. The latest recoverable commit is 14:54, and the application is fully restored at 15:55:

```text
Observed RPO = 15:00 - 14:54 = 6 minutes
Observed RTO = 15:55 - 15:00 = 55 minutes
```

These numbers **are only valid after verifying the actual recovery point**. If WAL exists up to 14:58 yet restore fails to replay past an earlier missing segment, never report RPO = 2 minutes based on the last filename.

RTO must include incident detection, DR activation decision, fetching backups/keys, provisioning hosts, transferring data, replaying WAL, verifying, shifting traffic, and checking the app. Measuring `pg_restore` alone **understates end-to-end recovery time**.

### Breaking down RTO to find bottlenecks

```text
Detection & DR activation    8 min
Provision + fetch artifacts 12 min
Restore/replay              20 min
Business verification       10 min
Traffic cutover              5 min
-------------------------------
Illustrative total          55 min
```

In practice some steps run in parallel depending on tooling and policy. Use **drill-measured durations** rather than summing unverified estimates.

## 18. Automate checks without auto-declaring "safe"

A verification pipeline can be divided into independent jobs:

```text
Backup completed
      |
      +--> A. Inventory artifacts / metadata
      |
      +--> B. SHA/manifest verification
      |
      +--> C. Decryption / decompression / format check
      |
      +--> D. Base + incremental + WAL chain check
      |
      v
Queue restore drill
      |
      +--> E. Restore isolated DB
      +--> F. Structural checks + sample SQL
      +--> G. Java smoke + business invariants
      +--> H. Measure RPO/RTO, retain evidence
      |
      v
Backup recoverability verdict
```

Each stage should emit a clear status:

| Status | Meaning |
| --- | --- |
| `PENDING` | Check has not run yet. |
| `PASS` | Defined criteria for this stage succeeded. |
| `FAIL` | Evidence of failure: checksum mismatch, missing WAL, restore error... |
| `INCONCLUSIVE` | Cannot conclude: lab outage, key temporarily unreachable, missing reconciliation reference... |
| `EXPIRED` | Verification result is older than allowed threshold; new drill needed. |

Never collapse `INCONCLUSIVE` into `PASS` merely because the initial backup job was green. A backup that "passed hash verification" yet **was never restored** should be reported accurately as "hash verified, restore unconfirmed"—not "DR ready."

With frequent daily backups, run hash/manifest checks on every artifact and sample-based periodic restore drills, plus mandatory drills after major engine/codec/key/chain changes. Cadence follows risk and RPO/RTO rather than a single universal calendar.

## 19. Designing an auditable verification report

A drill report should answer **who, what was checked, where, when, and with what outcome**:

```yaml
drill_id: restore-lab-20261122-001
backup_id: shopdb-full-20261122-0100
restore_environment: isolated-restore-lab
backup_type: logical_custom
artifact_integrity: PASS
decryption_test: PASS
format_inspection: PASS
restore_process: PASS
database_startup: PASS
java_read_smoke: PASS
business_invariant_checks: PASS
target_recovery_point: "2026-11-22T01:00:00Z"
observed_recovery_point: "2026-11-22T01:00:00Z"
observed_rto_minutes: 42
review_status: pending_approval
```

This is an **example report structure**; statuses and figures are not real run results. Production pipelines must store clear evidence and logs **without leaking customer data or secrets**, referencing immutable artifacts/manifests and verifier code versions.

At minimum retain:

1. Backup ID and artifact hashes/manifests.
2. Versions/options of creation and restore tools.
3. Base, incremental, and WAL components used.
4. Privileges and identities used for decrypt/restore/read.
5. Exit codes and sanitized error logs.
6. SQL/JDBC read evidence and checked invariants.
7. Achieved restore point, actual RPO/RTO, and variance from targets.
8. Approvers, open issues, and remediation plans.

**Reports must bind to the specific backup set**—never reuse last week's restore result to auto-certify today's newly created backup.

## 20. Protecting copies from corruption or ransomware encryption

Verifiability and recovery also depend on **whether copies survive an incident**. If an attacker can wipe all backups and rewrite manifests, periodic hashing cannot guarantee a clean copy remains.

Common design safeguards:

- Multiple copies across independent failure domains; apply the 3-2-1 rule where appropriate.
- An **offsite/separate-account or administrative-domain** copy without shared delete privileges from production writers.
- Object lock/WORM/immutability with valid retention and protection against early deletion per policy.
- Backup roles with **write-only creation**, verify/restore roles with read/decrypt only; separate delete privileges.
- Manifests or signatures protected from unauthorized modification.
- Controls and alerts on mass deletes, retention changes, and lifecycle policy edits.
- Drills executed **from the real DR-region copy**, not solely from a local path on the backup host.

No immutability control substitutes for encryption-key governance. An intact WORM copy without decryption keys remains unrecoverable.

## 21. Common misconceptions and accurate interpretations

| Misconception | Reality to understand |
| --- | --- |
| "A large backup file means all data is there." | Can still be truncated or missing DBs/objects; verify manifests and restore. |
| "Matching SHA-256 hash means the DB is recoverable." | Hashes only confirm bytes match a trusted reference. |
| "Successful decompression means all tables work." | May still lack schemas, roles, extensions, constraints, or have corrupt logic. |
| "`pg_restore --list` succeeded so restore works." | Listing TOC does not execute objects/data. |
| "`pg_verifybackup` PASS means no need to test recovery." | Manifest/file checks do not replace booting and replay testing. |
| "Having a base backup guarantees PITR to today." | Requires continuous, timeline-accurate WAL up to the target. |
| "WAL archive having the latest segment means no gaps." | Mid-chain segments may be missing or on wrong timelines. |
| "Restoring as superuser reads tables, so Java API works too." | Needs runtime roles, grants, RLS, JDBC driver, schema/extension match. |
| "Restored `COUNT` must equal live production." | The two systems sit at different commit points. |
| "Volume snapshots always produce consistent DB copies." | Must verify coordination across data, logs, and all volumes per DBMS. |
| "Encrypted backups need no testing." | Keys can be lost; ciphertext can corrupt; data can still be wrong. |
| "Restoring DB data makes external workflows accurate too." | Object storage, payment providers, events/secrets have separate recovery scopes. |
| "RTO equals `pg_restore` runtime." | Also includes detection, provisioning, transfer, replay, validation, cutover, and smoke tests. |
| "Restore lab can have open internet to test realistically." | Risks replaying outbox, sending emails, or calling live payment gateways. |
| "One successful restore last year covers all new backups." | Artifacts, schemas, keys, DB versions, and runbooks change over time. |

## 22. Failure-injection test matrix for backup/recovery verification

To verify your pipeline does not report false greens, intentionally create **broken test backups** in an isolated environment. **Never alter or delete real production backups to simulate faults.**

| Scenario | Stage that must catch it | Expected outcome |
| --- | --- | --- |
| Truncate a test backup file | Hash/manifest, archive open, or restore. | `FAIL`, never mark DR ready. |
| Flip one byte in a test artifact | SHA-256/manifest. | Mismatch, halt or investigate. |
| Alter both file and adjacent checksum | Independent manifest/signature validation. | Tampering detected if a trust anchor exists. |
| Missing decryption key | Decryption test. | `FAIL/INCONCLUSIVE` per cause; key-recovery runbook triggered. |
| Missing mid-chain incremental | Chain validation/restore. | Do not advertise dependent restore points. |
| Missing mid-chain WAL segment | WAL chain/PITR replay. | Cannot reach target; report accurate recoverable boundary if determinable. |
| Valid backup from wrong database | Metadata and schema/marker checks. | Wrong source detected. |
| Dump missing a critical table | TOC/schema and SQL smoke checks. | Scope gap reported. |
| Restore missing roles/extensions | Restore logs or Java integration tests. | Configuration error flagged and fixed under control. |
| Java JDBC timezone/column mapping mismatch | Application smoke test. | Application-layer failure reported. |
| Copy predating a valid recent write | Recovery point reconciliation. | Distinguish valid RPO from "unexpected data loss." |
| Restore lab accidentally launches outbox worker | Egress/scheduler isolation test. | Zero side effects escape externally. |
| Key rotated while old copy uses prior key | DR decryption test. | Key history/access covers full retention window. |

Test pipelines must distinguish **a genuinely broken backup** from **temporary lab resource issues**. Never mark PASS without an actual result; report INCONCLUSIVE and reschedule while retaining another verified backup to uphold RPO/RTO.

## 23. Periodic verification runbook

A practical cadence for Java dev/ops teams can be tiered:

### On every backup

1. Verify job completion and artifact arrival at target storage.
2. Record source, backup type, timestamp, version, and dependencies.
3. Verify checksums/manifests using the matching tool.
4. Test reading the container/format without full restore where feasible.
5. Verify independent storage replication and retention status.
6. Alert immediately on missing artifacts, hash mismatches, or broken chains.

### Scheduled recovery drills

1. Select copies by risk tier and **target recovery points**.
2. Spin up isolated environment, verify decryption permissions and fetch artifacts.
3. Restore completely, replaying WAL to target for PITR scenarios.
4. Boot DB and check structure, extensions, schemas, and privileges.
5. Run business queries, reconcile markers, and run Java smoke checks.
6. Record actual timings, RPO/RTO, and evidence.
7. Review failures, assign remediation actions, and retest after fixes.

### After significant changes

Run extra drills when:

- Upgrading PostgreSQL major versions or driver/ORM versions affecting formats/readability.
- Changing backup tools, compression codecs, or encryption/KMS solutions.
- Changing storage buckets, IAM permissions, or DR regions.
- Modifying retention, WAL archiving, or incremental chains.
- Adding critical databases, extensions, object stores, or dependencies.
- Changing role/RLS models, multi-tenant architecture, or schemas holding sensitive data.

Never set a schedule once and forget changes that **break restorability** even while backup files keep accumulating.

## 24. Practice scenario: backup succeeded yet cannot recover to 14:05

Suppose a company sets **15-minute RPO and 60-minute RTO** for a Java ordering service. The system uses PostgreSQL, daily base backups, and WAL archiving for PITR.

At 14:10, a bad operation causes data loss. Operations wants to recover to **14:05**, before the faulty change. The prior night's base backup passes hash verification. However, during replay, the tool reports **a missing WAL segment around 11:30**.

**Layer-by-layer analysis:**

1. **Presence:** base backup exists with right metadata.
2. **Hash:** base artifact matches manifest.
3. **Format:** base backup is readable.
4. **PITR chain:** missing 11:30 WAL; no continuous replay path from base to 14:05.
5. **Restore:** cannot reach the planned 14:05 recovery target.
6. **Business:** no target-compliant instance exists for smoke tests or order reconciliation.

The accurate conclusion is **the base backup verified cleanly, yet the PITR plan is unusable up to the required target**. Never report "backup healthy" in an end-to-end DR sense merely because base hashes match. Search independent copies for the missing WAL, evaluate alternate recovery options per runbook, and report actual RPO rather than assuming compliance.

### Follow-up questions

- If the missing segment is found in another region's object storage, how do you prove it belongs to the right timeline and replays cleanly?
- If the lab restore takes 75 minutes, what should change to meet the 60-minute RTO?
- If the Order DB restores while the Payment Service holds newer records, which transactions need reconciliation?
- If the copy was encrypted with a disabled key, which DR permissions/keys are required?
- What evidence proves the Java app can read orders and run essential SQL?

## 25. Self-check questions

**Q1.** The dump file's SHA-256 matches the stored digest. Can we declare the dump guaranteed restorable?

**No.** Hashes only confirm bytes match a reference; you must open the format, restore, and verify data/application behavior.

**Q2.** `pg_restore --list` reads the TOC. What steps remain necessary?

Test-restore with `pg_restore` into an isolated database, inspect execution errors, check tables/extensions/roles, and run business smoke tests.

**Q3.** A base backup has all files and passes manifest verification, yet lacks WAL archives afterward. Can PITR reach 14:00?

**Not automatically.** Requires a continuous, timeline-accurate WAL chain to the target. Base verification does not replace PITR testing.

**Q4.** Does `pg_verifybackup` PASS prove the Java application can connect and read data?

**No.** Still depends on restore, schema/roles/extensions, drivers, and business logic. Run Java/JDBC smoke tests on the restored DB.

**Q5.** Why not compare `COUNT(*)` in last night's backup directly against live production?

Because production may have processed additional inserts/updates. Compare at the same snapshot/recovery point or use meaningful markers and invariants.

**Q6.** An encrypted backup has unaltered bytes, yet the KMS key is gone. Can it be restored?

**No.** Decryption capability is an independent requirement; manage key retention and access throughout the backup retention period.

**Q7.** Restoring as superuser and reading tables succeeds—does that prove the runtime API will work?

**No.** Runtime roles may lack grants, have different RLS/search paths, or be incompatible with the app. Test using the intended identity and config.

**Q8.** Can a restore lab start production schedulers and consumers to "test realistically"?

**Never let them emit real side effects.** Enforce network isolation, change endpoints/credentials, and disable or mock schedulers, payments, email, webhooks, and outbox relays.

**Q9.** Does RTO equal `pg_restore` execution time?

**No.** It covers detection, activation, provisioning, transfer, replay, verification, and cutover to committed service readiness.

**Q10.** Base backup hashes pass while a WAL segment is missing—how should status be reported?

**Distinguish layers:** base integrity PASS, WAL/PITR chain FAIL or insufficient, target recoverability NOT MET. Never collapse into a misleading single green indicator.

## Conclusion

**Verifying copies does not stop at asking "is the file still there?".** A trustworthy workflow distinguishes **byte integrity**, **decryption and format readability**, **base/incremental/WAL completeness**, **restorability**, and **accurate reading by the Java application**.

In persistence design, retain verifiable metadata and manifests, run isolated restore drills, validate schemas/privileges/JDBC, reconcile data at appropriate recovery points, and measure **actual RPO/RTO**. Only with evidence spanning all of these layers does the team have grounds to trust that a backup copy can turn back into a working system after an incident—rather than sitting as an unusable file in storage.
