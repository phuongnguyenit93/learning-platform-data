# Backup/Restore Drill or Rebuilding Derived Data in NoSQL

## 1. Integrated Practice: Having a Backup File Does Not Mean You Can Recover

A Java system stores orders in NoSQL while maintaining an `orders_by_customer` table and a search index to serve the UI. One day, two incidents happen:

- **Incident A — loss of source data:** an operator mistake drops the source collection. The team has last night's backup, yet has never verified whether it can be restored using current accounts, encryption keys, and software versions.
- **Incident B — corrupted derived data:** the source is intact, but a buggy CDC consumer caused the search index to miss orders, hold stale statuses, and even display deleted orders. Restoring the canonical database does not fix this; you must **rebuild the projection** from the authoritative source.

These two drills are related, not identical:

```text
BRANCH A: RECOVER SOURCE OF TRUTH

       Backup + recovery metadata
                  |
                  v
          Isolated restore target
                  |
                  v
        Validate data and invariants
                  |
                  v
          Prove RTO, RPO, security


BRANCH B: REBUILD DERIVED DATA

        Authoritative NoSQL source
             |             |
         Snapshot       Change history
             |             |
             +------v------+
                    |
             Rebuild worker
                    |
                    v
            New projection/index
                    |
                    v
          Verify + guarded cutover
```

In the **Integrated Practice** chapter of the **NoSQL Database** module, you can perform **either branch** or run both and compare them. The common foundation is defining the data boundary, using authorized sources/identities, injecting failures safely, gathering evidence, and verifying the **actual served state**, not merely that a command exited zero.

> **Backup/restore recovers a data source to a defined recovery point; rebuilding derived data regenerates a disposable or corrupted representation from the authoritative source. Neither is complete until data, indexes, access controls, and critical invariants are verified.**

## 2. Learning Outcomes

After this lesson, you should be able to:

1. Choose between restoring the source and rebuilding the projection based on **which store is actually lost or wrong**.
2. Distinguish logical backups, physical/volume snapshots, point-in-time recovery (PITR), change logs, and derived data.
3. Define **RPO, RTO, consistency boundary, source identity, and data scope**.
4. Design an **isolated** restore target that never accidentally overwrites live production environments.
5. Use synthetic data to build a fixture containing updates, deletes, tenants, revisions, indexes, and dependencies.
6. Create a backup, restore into a separate target, and verify records, checksums/canonical data, indexes, and business invariants.
7. Design snapshot + CDC/outbox capture without gaps between the baseline and replay.
8. Build a projection with deterministic IDs, source revisions, idempotent replay, tombstones, and durable checkpoints.
9. Rehearse a crash after sink commit before checkpointing, handle ambiguous outcomes, and run reconciliation checks.
10. Measure duration, freshness, service availability, recovery completeness, and data drift.
11. Produce a recovery runbook, cutover/rollback plan, security controls, and an auditable drill report.

## 3. Safety Scope: Start in the Lab

**Never run the commands below directly against production.** Restoring, dropping a collection, or switching an alias on the wrong target can cause data loss or an outage. This workshop uses **two isolated test MongoDB containers** or an equivalent sandboxed NoSQL environment with synthetic data.

### Mandatory Safety Rules

- Use **synthetic** tenants, order IDs, emails, and amounts; never export real customer data to personal machines.
- Isolate **source lab**, **restore lab**, and all production credentials; prefer identities scoped strictly to the test database.
- Approve scope, owner, time window, permitted impact, and abort conditions before simulating any real outage.
- Never restore over a live serving database/namespace; restore into a **separate target and verify before promoting**.
- Never use wildcard drops or `--drop` outside verified lab environments.
- Never print passwords, tokens, KMS material, raw PII, or full database dumps to console/chat.
- Bound CPU/I/O/QPS, output size, and drill duration.
- Record the exercise `runId` and artifact locations to clean up precisely when finished.

### No Docker or Insufficient Permissions?

You can still complete the design work and Branch B using the **standalone Java 17 in-memory fixture** without touching live services. The Docker/MongoDB steps are one illustrative path, not a prerequisite for mastering the principles.

## 4. Choosing a Branch by Failure Type

| Scenario | Primary path | Why? |
|---|---|---|
| Source collection accidentally dropped | Backup restore / PITR | Authoritative source was lost |
| One replica died, majority source healthy | Engine replica recovery | Full cluster restore not necessarily needed |
| Search index corrupted/missing | Rebuild index from source + changes | Projections can be regenerated |
| Redis cache flushed | Controlled cache warm-up/rebuild | Cache is not source of truth |
| CDC consumer missed events | Replay/reconcile; resnapshot if history expired | Repair projection and checkpoint |
| Source backup snapshots expired | Restore oldest valid backup or escalate blocker | Missing source history cannot be fabricated |
| Writes ACKed after backup timestamp | PITR/log replay or accept RPO per policy | Single backup predates latest writes |
| Source corrupted by application bug | Find last-known-good point + selective repair | Restoring latest backup preserves corruption |
| Both source and projection damaged | Recover authority first, then rebuild derived | Never treat damaged projection as authority |

**Decision point:** If any data exists solely in a projection with no source or event history capable of regenerating it, it is **not truly rebuildable derived data**. Fix data ownership and backup coverage first.

## 5. Four Timestamps You Must Define

An exercise:

```text
T0  Last verified backup completed
T1  Source receives acknowledged write W11
T2  Source becomes unavailable or data is corrupted
T3  Isolated restore can serve validated reads
T4  Production routing/cutover is completed
```

Each milestone carries a distinct meaning:

**Recovery point:** the recoverable data state at T0 or a log position after T0.

**RPO (Recovery Point Objective):** acceptable data loss relative to the incident, expressed as time or acknowledged business effects. You must define **what counts as a committed write**.

**RTO (Recovery Time Objective):** time to restore service within agreed bounds—not merely when the restore utility finishes extracting files.

**Derived data freshness:** time from source commit until client queries against an index/cache observe the updated state.

### Measurement Example

```text
T0 = 09:00  backup captures source data
T1 = 09:15  source confirms 500 later writes
T2 = 09:20  source lost
T3 = 09:55  restore and validation finished
T4 = 10:05  traffic safely routed to recovered service
```

With only backup T0, 09:00 is the recovery point; **the 500 writes after T0 are absent from the restore**. The calendar gap is 20 minutes, while true business RPO depends on the lost acknowledged writes. If service safely resumes at T4, one measure of end-to-end recovery time is 45 minutes, not the 35 minutes of restore work up to T3.

These numbers are instructional examples, not benchmarks.

## 6. Types of Backups in NoSQL

| Mechanism | Typical contents | Must verify |
|---|---|---|
| Logical export/dump | Documents/records and some metadata/indexes per tool | Snapshot consistency, types, tool/version compatibility |
| Filesystem/volume snapshot | Data files at snapshot time | Quiesce/crash consistency, WAL/journal, cluster topology |
| Managed provider backup | Provider snapshots / PITR | Retention, IAM/KMS, target account/region, quotas |
| Base snapshot + log replay | State at snapshot plus subsequent changes | Continuous log coverage, ordering, recovery point |
| Replication | Live copy receiving updates | Does not protect against accidental deletes/corruption |
| CDC event stream | Record changes for replay | Retention, omissions, completeness, schemas |

### Replication Is Not Backup

If an operator accidentally deletes a record, that delete replicates quickly. A cluster with three healthy replicas can still **lack the version of data you need to recover**.

### Having a Backup Does Not Mean Restore Works

An archive can exist yet be unusable because:

- It is corrupted or missing chunks.
- Decrypt permissions are unavailable.
- Restore tool versions are incompatible.
- The snapshot depends on a deleted log segment.
- The standby region lacks capacity.
- Indexes, schemas, configs, or IAM policies are missing.
- Data restores, yet the app cannot authenticate or query properly.

A restore drill must prove **end-to-end recoverability**.

## 7. What Is Derived Data?

An architecture:

```text
                  Authoritative orders
                (one write authority)
                         |
                         v
                  Durable outbox / CDC
                         |
            +------------+-----------+
            |            |           |
            v            v           v
      Search index   Customer view  Analytics table
      (derived)      (derived)      (derived)
```

The source might store:

```json
{
  "_id": "T01#O001",
  "tenantId": "T01",
  "orderId": "O001",
  "customerId": "C001",
  "status": "PAID",
  "amountMinor": 125000,
  "sourceRevision": 4,
  "deleted": false
}
```

The projection `orders_by_customer` might store:

```json
{
  "_id": "T01#C001#O001",
  "tenantId": "T01",
  "customerId": "C001",
  "orderId": "O001",
  "status": "PAID",
  "sourceRevision": 4
}
```

When a projection goes wrong, we **do not fix it by treating the projection as the source**. Instead, rebuild from the source and store version/identity metadata to detect stale events.

## 8. Shared Setup: Define the Contract Before Running

Sample goal specification (values illustrative only):

```yaml
drill:
  run_id: "NOSQL-DR-589"
  environment: "isolated-local-lab"
  source_authority: "orders source"
  allowed_data: "synthetic-only"
  expected:
    no_cross_tenant_records: true
    exact_required_order_ids: true
    no_duplicate_logical_orders: true
    deletes_not_resurrected: true
    projection_matches_authoritative_revision: true
  recovery:
    target: "separate isolated instance"
    backup_boundary: "recorded explicitly"
    log_coverage: "checked if PITR required"
  stop_conditions:
    unexpected_target: true
    authorization_failure: true
    integrity_mismatch: true
    resource_budget_exceeded: true
```

This is a custom descriptive schema, **not a configuration file for MongoDB or a chaos tool**.

## 9. Fixture Dataset and Invariant Table

A compact dataset should exercise:

- Two tenants `T01` and `T02` to test **zero cross-tenant reads**.
- Two customers inside `T01` to test partitioning/routing.
- Orders in `NEW`, `PAID`, and `CANCELED` to test filtering/sorting.
- One **soft-deleted / tombstone** entity.
- Monotonically increasing source revisions.
- One update occurring **after the backup** to measure the recovery point.
- One duplicated or out-of-order event to test rebuild safety.

Example:

| ID | Tenant | Customer | Status | Revision | Deleted |
|---|---|---|---|---:|---|
| O001 | T01 | C001 | PAID | 4 | false |
| O002 | T01 | C001 | NEW | 2 | false |
| O003 | T01 | C002 | CANCELED | 3 | false |
| O004 | T02 | C003 | PAID | 1 | false |
| O005 | T01 | C001 | CANCELED | 5 | true |

### Invariants to Prove

1. Each composite ID `(tenantId,orderId)` identifies a single logical order.
2. Visible records exclude `deleted=true`, while tombstones/versions prevent resurrection.
3. Source revisions never decrease during replay.
4. Record counts and key sets at the recovery boundary match the fixture exactly.
5. Customer projections contain only orders belonging to that exact tenant/customer.
6. Retrying a chunk or event never duplicates state.
7. Service recovery is declared only once indexes, routing, and authz are healthy.

## 10. Two-Branch Workflow Diagram

```text
          Define requirements / safety boundary
                         |
                         v
              Build synthetic fixture
                         |
                 +-------+-------+
                 |               |
                 v               v
          Backup / restore    Derived rebuild
                 |               |
        Backup checkpoint    Snapshot boundary
                 |               |
           Archive export    Baseline import
                 |               |
       Isolated target read   Event replay
                 |               |
            Verify data      Verify projection
                 |               |
                 +-------+-------+
                         |
                         v
             Fault recovery rehearsal
                         |
                         v
              Evidence + runbook + ADR
```

You can execute Branch A first for **source recovery proof**, then Branch B to see firsthand that a healthy source **does not automatically mean read models are healthy**.

---

# Part I — Branch A: NoSQL Source Backup and Restore Drill

## 11. Branch A Goal and PASS Criteria

Problem statement:

> Create a logical backup from a MongoDB source **quiesced during the dump**, restore it into an isolated target MongoDB instance, prove that records at the recovery point are exact, and explicitly identify post-recovery-point writes **absent from the backup**.

### PASS Conditions

- An archive is produced with traceable checksum and metadata.
- Restore succeeds into a target **distinct from source** without overwriting live data.
- Composite keys, source revisions, deleted flags, and monetary amounts at the target match the backup-boundary fixture.
- Indexes required by the API are verified, not just raw documents.
- Post-backup writes are recognized as **not included in the backup**, never misdiagnosed as an import failure.
- Record drill timing, recovery point, tool versions, permissions, and remaining steps for production readiness.
- Zero real data used; zero external blast radius.

### FAIL / INCONCLUSIVE Conditions

| Condition | Verdict |
|---|---|
| Restore is missing a record inside the backup boundary | Integrity FAIL |
| Post-backup write absent at target | Expected RPO gap; not a restore bug by itself |
| Archive checksum disagrees with manifest | FAIL; do not trust the archive |
| Command succeeded but targeted wrong namespace | Procedural FAIL |
| Cannot determine which records the backup covered | INCONCLUSIVE |
| Target responds 200 without verifying indexes/permissions | Insufficient evidence for end-to-end PASS |

## 12. Preparing the Environment

You need:

- Docker Engine/Desktop with permission to run containers **in a lab only**.
- MongoDB shell `mongosh`, `mongodump`, and `mongorestore` available in the image or installed at a compatible version.
- Sufficient disk space for the archive and restored database.
- Java 17 if running Branch B as a standalone program.
- PowerShell, Bash, or an equivalent shell. Commands below use Docker CLI; PowerShell-specific commands are noted explicitly.

### Create Two Separate Containers

```powershell
docker volume create nosql589-source-data
docker volume create nosql589-target-data

docker run -d `
  --name nosql589-source `
  -p 127.0.0.1:27027:27017 `
  -v nosql589-source-data:/data/db `
  mongo:7.0

docker run -d `
  --name nosql589-target `
  -p 127.0.0.1:27028:27017 `
  -v nosql589-target-data:/data/db `
  mongo:7.0
```

PowerShell uses backticks for line continuation. On Bash/Linux, put each `docker run` on one line or use backslashes instead of backticks.

### Security Limitations

These two containers run **without authentication enabled for local study**, so use them only on a trusted workstation/environment with host ports **bound to 127.0.0.1**—never carry this configuration into production or shared networks. Production requires TLS/authentication, network policies, and least privilege. Containers can reach each other over the Docker bridge; do not treat this example as sufficient security isolation for sensitive data.

### Verify the Environment

```powershell
docker ps --filter "name=nosql589-"

docker exec nosql589-source mongosh --quiet --eval "db.adminCommand({ping:1})"
docker exec nosql589-target mongosh --quiet --eval "db.adminCommand({ping:1})"

docker exec nosql589-source mongodump --version
docker exec nosql589-target mongorestore --version
```

If the image lacks the proper version of MongoDB Database Tools or commands are unavailable, **pause the command lab** and install compatible tools via approved channels; never replace them with a script copying live open database files.

## 13. Generate the Fixture With Mongosh

Open the source shell:

```powershell
docker exec -it nosql589-source mongosh --quiet
```

Inside `mongosh`, run:

```javascript
const lab = db.getSiblingDB("nosql589_source");

lab.orders.insertMany([
  {
    _id: "T01#O001",
    labRunId: "NOSQL-DR-589",
    tenantId: "T01",
    orderId: "O001",
    customerId: "C001",
    status: "PAID",
    amountMinor: 125000,
    sourceRevision: 4,
    deleted: false,
    createdAt: ISODate("2026-11-01T09:00:00Z")
  },
  {
    _id: "T01#O002",
    labRunId: "NOSQL-DR-589",
    tenantId: "T01",
    orderId: "O002",
    customerId: "C001",
    status: "NEW",
    amountMinor: 40000,
    sourceRevision: 2,
    deleted: false,
    createdAt: ISODate("2026-11-02T09:00:00Z")
  },
  {
    _id: "T01#O003",
    labRunId: "NOSQL-DR-589",
    tenantId: "T01",
    orderId: "O003",
    customerId: "C002",
    status: "CANCELED",
    amountMinor: 70000,
    sourceRevision: 3,
    deleted: false,
    createdAt: ISODate("2026-11-03T09:00:00Z")
  },
  {
    _id: "T02#O004",
    labRunId: "NOSQL-DR-589",
    tenantId: "T02",
    orderId: "O004",
    customerId: "C003",
    status: "PAID",
    amountMinor: 90000,
    sourceRevision: 1,
    deleted: false,
    createdAt: ISODate("2026-11-04T09:00:00Z")
  },
  {
    _id: "T01#O005",
    labRunId: "NOSQL-DR-589",
    tenantId: "T01",
    orderId: "O005",
    customerId: "C001",
    status: "CANCELED",
    amountMinor: 30000,
    sourceRevision: 5,
    deleted: true,
    createdAt: ISODate("2026-11-05T09:00:00Z")
  }
]);

lab.orders.createIndex(
  {tenantId: 1, customerId: 1, createdAt: -1, _id: 1},
  {name: "tenant_customer_recent"}
);
```

### Verify the Fixture Before Backup

```javascript
lab.orders.countDocuments({labRunId: "NOSQL-DR-589"});

lab.orders.find(
  {labRunId: "NOSQL-DR-589"},
  {_id: 1, tenantId: 1, customerId: 1,
   status: 1, amountMinor: 1, sourceRevision: 1, deleted: 1}
).sort({_id: 1}).toArray();

lab.orders.getIndexes();
```

Expect **5 documents** and the index `tenant_customer_recent`. All records here are synthetic fixtures with no real payments or customers.

### If the Fixture Was Already Run Before

`insertMany` will report duplicate keys; **never delete data from any non-lab namespace** to rerun. Start a fresh run/database name, or continue only after confirming the existing documents match the current drill fixture. This avoids ambiguous delete commands on a source store.

## 14. Record the Backup Boundary

In this local lab, the source **receives no concurrent writes during the dump**. Log:

```text
runId                 NOSQL-DR-589
sourceIdentity        nosql589-source / nosql589_source
fixtureVersion        1
documentCount         5
expectedIDs           T01#O001..O005 (with exact tenant list)
sourceRevisionMap     O001=4,O002=2,O003=3,O004=1,O005=5
deletedTombstones     T01#O005
indexNames            _id_,tenant_customer_recent
backupType            logical dump with application writes quiesced
backupStart/end       record actual timestamps
```

### Why Not Call This an Online Consistent Snapshot?

`mongodump` scans collections while running. If writes continue concurrently without coordinated topology/transaction snapshot semantics, a plain logical dump can mix records from different points in time. **Stopping writes in the lab** makes the boundary unambiguous.

In production, follow the documented consistent backup/PITR procedure for your **actual topology** (replica set, sharded cluster, managed service). Never conclude from a standalone lab that dumping while production writes are active is automatically snapshot-consistent.

## 15. Create a Logical Backup and Save a Minimal Manifest

Exit mongosh (`.exit`), and run in PowerShell:

```powershell
docker exec nosql589-source mongodump `
  --db nosql589_source `
  --archive=/tmp/nosql589.archive `
  --gzip

docker cp nosql589-source:/tmp/nosql589.archive ./nosql589.archive

Get-Item -LiteralPath ./nosql589.archive
Get-FileHash -LiteralPath ./nosql589.archive -Algorithm SHA256
```

### Understanding the Output

- `mongodump` produces a logical BSON archive for the selected namespaces.
- `--gzip` compresses the archive stream; it does not encrypt sensitive data.
- `Get-FileHash` computes the SHA-256 digest of **the current archive bytes**.

**Never place archives containing production PII on unauthorized disks or paths.** Here the file contains synthetic records only.

### External Manifest Record

```yaml
runId: "NOSQL-DR-589"
backupType: "logical-mongodump"
sourceCluster: "nosql589-source"
sourceNamespace: "nosql589_source.orders"
sourceWriteFreeze: true
backupStartUtc: "<record actual UTC>"
backupEndUtc: "<record actual UTC>"
toolVersion: "<mongodump --version>"
archiveFile: "nosql589.archive"
archiveSha256: "<actual command output>"
expectedCount: 5
expectedIndex: "tenant_customer_recent"
expectedRevisionMap: "recorded separately in controlled metadata"
```

Never fill in a fabricated hash and claim verification. In production, protect manifests against tampering using signed/authenticated metadata, immutable object versions, and audit logs.

## 16. Integrity and Authenticity Are Two Separate Questions

When transferring the archive to a restore host, recompute SHA-256 and compare against the manifest:

```powershell
Get-FileHash -LiteralPath ./nosql589.archive -Algorithm SHA256
```

**Hash matches:** the archive bytes match the digest stored in a trusted manifest.

**Hash mismatch:** the artifact may be corrupt or altered; halt restore, investigate provenance, and fetch a clean copy.

**Hash matches a manifest modified by an attacker:** a raw checksum alone cannot prove provenance. Production requires IAM controls, encryption, object versioning, and clear trust boundaries.

### A File Hash Does Not Prove Business Correctness

An archive can be byte-intact yet captured after logic corruption occurred. The drill must still verify keys, source revisions, indexes, and business invariants.

## 17. Simulate Losing Source Access Without Destroying Data

After taking the backup, apply **two post-recovery-point writes** (in the source lab only):

```powershell
docker exec -it nosql589-source mongosh --quiet
```

Inside mongosh:

```javascript
const labAfterBackup = db.getSiblingDB("nosql589_source");

labAfterBackup.orders.updateOne(
  {_id: "T01#O001", sourceRevision: 4},
  {$set: {status: "SHIPPED", sourceRevision: 5}}
);

labAfterBackup.orders.insertOne({
  _id: "T01#O006",
  labRunId: "NOSQL-DR-589",
  tenantId: "T01",
  orderId: "O006",
  customerId: "C001",
  status: "NEW",
  amountMinor: 65000,
  sourceRevision: 1,
  deleted: false,
  createdAt: ISODate("2026-11-06T09:00:00Z")
});
```

Confirm the update returned `matchedCount=1` and the insert was acknowledged. If the script runs again against the wrong session/version, **do not treat a failed or duplicate second attempt as success**. With synthetic records, creating a clean new run is always safer than patching corrupted fixture state.

Exit the shell and simulate a source access outage:

```powershell
docker stop nosql589-source
```

This only stops the lab container; it **does not delete the volume or simulate physical disk loss**. Depending on your drill goal, you can skip stopping the source—restoring into a separate target already proves archive independence.

### Prediction Before Restore

- The archive captured O001 at revision **4** and **contains no O006**.
- The source before stopping held O001 at revision **5** plus O006.
- Restoring only the archive should leave the target at the **recovery point**, not the final pre-outage source state.

This demonstrates an **RPO gap** when logs/PITR are absent, not a restore bug dropping data that had been backed up.

## 18. Restore Into an Isolated Target

In PowerShell:

```powershell
docker cp ./nosql589.archive nosql589-target:/tmp/nosql589.archive

docker exec nosql589-target mongorestore `
  --archive=/tmp/nosql589.archive `
  --gzip `
  --nsFrom="nosql589_source.*" `
  --nsTo="nosql589_restored.*"
```

### Key Points to Record

- `nosql589-target` is a separate container from the source.
- Source namespace `nosql589_source` is remapped to `nosql589_restored` to avoid collisions even inside the lab.
- The example **omits `--drop`**, assuming the target namespace is empty.
- This restores a **logical dump** without replaying post-backup writes.
- Record actual start/end timestamps and exit code of the restore command.

### Before Using on Another System

Check `--nsFrom`/`--nsTo` behavior, namespace patterns, and index restoration against your installed MongoDB Database Tools version. If re-restoring into an already populated target, pause and design a **new target generation** rather than blindly adding `--drop`.

## 19. Verify Target Data

```powershell
docker exec -it nosql589-target mongosh --quiet
```

Inside mongosh:

```javascript
const recovered = db.getSiblingDB("nosql589_restored");

recovered.orders.countDocuments({});

recovered.orders.find(
  {},
  {_id:1, tenantId:1, customerId:1,
   status:1, amountMinor:1, sourceRevision:1, deleted:1}
).sort({_id:1}).toArray();

recovered.orders.findOne({_id: "T01#O001"});
recovered.orders.findOne({_id: "T01#O006"});
recovered.orders.getIndexes();
```

### Expectations

| Assertion | Outcome |
|---|---|
| Total records at backup boundary | 5 |
| O001 status | `PAID` |
| O001 revision | 4 |
| O006 exists? | No |
| O005 tombstone | `deleted=true,sourceRevision=5` |
| T02 O004 present | Yes |
| Compound index | `tenant_customer_recent` present |

Note: O001 on the source before shutdown was `SHIPPED` at revision 5; the restored target correctly shows **PAID** at revision 4 because the backup ran before that update.

### Not Yet Full Production End-to-End Proof

A lab lacking authentication, TLS, clustering, and sharding does not validate:

- Application service accounts after restore.
- Index build performance at production data volumes.
- Tenant authorization policies.
- Driver routing and read preferences.
- Multi-AZ / cross-region recovery.
- Recovery of downstream CDC and search consumers.
- Real KMS / decryption grants.

The table lists assertions for the **isolated lab**; production drills must add these checks.

## 20. Why Checksums and Counts Are Necessary but Not Sufficient

Two datasets of 5 records can still differ completely:

```text
Source keys: O001,O002,O003,O004,O005
Target keys: O001,O002,O003,O004,O999
```

Counts match, yet the target is missing O005 and contains stray O999.

### Levels of Verification

| Level | What it measures | Limitation |
|---|---|---|
| Archive integrity | Digest/size/object generation | Does not prove source contents were valid |
| Counts | Records per tenant/range | Misses swapped IDs |
| Key sets | Missing/extra IDs | Misses corrupted fields |
| Canonical record hashes | Values per mapping/version | Requires accurate canonicalization |
| Indexes/schemas | Query path restoration | Does not guarantee p99 latency |
| Business invariants | Uniqueness, money, tenants, deletes | Requires domain oracle |
| Query parity | API returns accurate data | Requires aligned recovery boundary |

### Canonical Data Hashing

Comparing hashes across different JSON serializers can fail due to key order, numeric precision, timestamps, or binary encoding even when business data is identical. Define a versioned canonical representation with sorted keys, normalized types/timezones, and **only contract-relevant fields**.

## 21. Consistency Scope When Backups Run Under Concurrent Writes

The local lab froze writes for a clean boundary. In a production cluster under heavy writes:

```text
09:00 dump begins
09:02 order O1 changes v11 -> v12
09:05 collection page containing O1 is dumped
09:10 dump ends
```

A record-by-record dump may not represent an atomic collection-wide snapshot if the engine, tool, or topology provides no snapshot barrier.

### Choose the Right Technique

- Snapshot-consistent backups or provider-managed PITR.
- For MongoDB replica sets, oplog-based workflows follow documented topology and capture constraints; never assume `mongodump --oplog` applies safely to standalone/sharded topologies or serves as arbitrary PITR.
- On managed DBs, prefer official backup/recovery APIs and verify retention, region, and identity.
- On Cassandra/wide-column stores, use engine-supported SSTable snapshots plus incremental/repair/commitlog procedures—never copy actively written files directly.
- On Redis, distinguish RDB, AOF, and replica-persistence semantics.
- On DynamoDB, PITR and object-storage exports follow provider APIs, retention, and restore-to-**new-table** workflows.

**Select techniques based on topology and failure model rather than habits from another engine.**

## 22. RPO: Post-Backup Writes Are Lost Without Logs

In the lab:

```text
Backup boundary: O001 rev4, no O006.
Later ACKs:      O001 rev5, O006 created.
Restore archive: O001 rev4, no O006.
```

This matches the **exact contents of the backup**. Yet if the business requires RPO≈0 for acknowledged order writes, hourly backups alone cannot meet it.

### How to Improve in Production

1. Capture changes/logs continuously with sufficient retention.
2. Pair base backups with log recovery using explicit checkpoints/boundaries.
3. Verify zero log gaps before sending traffic to the target.
4. Reconcile acknowledged writes against a durable ledger.
5. Define handling if trailing uncertain writes cannot be proven committed.

### RPO Is Not Just File Age

A backup started at 09:00 and finishing at 09:20 does not automatically capture all writes up to 09:20. Track the exact **consistent recovery point / commit position**.

## 23. RTO: Archive Extraction Time Is Not Time to Service Recovery

A recovery timeline:

```text
T0 incident detected
T1 backup identified, access approved
T2 restore started
T3 data files loaded
T4 indexes ready
T5 permissions/routes/services verified
T6 app and derived views ready
T7 production traffic cut over
```

### Measurements

- **MTTD:** time to detect the failure.
- **Restore duration:** T2→T3.
- **Data readiness:** T2→T4 or T5, depending on scope.
- **Observed business service RTO:** T0→T7, if defined by contract.
- **Projection rebuild time:** tracked separately if derived read models are critical.

### Stop Condition

Never open traffic merely because `mongorestore` exited 0 while indexes are still building, app secrets are unprovisioned, tenant permissions are untested, or catch-up lags behind.

## 24. Restoring Users/Roles, Secrets, Indexes, and Schemas

A logical dump may capture certain collection metadata/indexes, yet **never assume** it includes all of:

- Database users/roles and external identity provider policies.
- Secrets, TLS certificates, and network firewall rules.
- Application schema migrations/configs.
- Cloud/provider IAM and KMS grants.
- Change-stream connectors and stream offsets.
- Search index mappings and aliases.
- Time-series retention/TTL policies on other engines.

### Production-Ready Checklist

1. Restore data into the correct namespace/target.
2. Restore or reapply **indexes** and verify query plans.
3. Restore database roles and authorization policies.
4. Connect the application using its real identity and verify tenant permissions.
5. Verify data types, TTLs, timestamps, unique constraints, and collations.
6. Verify backup catalog retention, encryption, audit logs, and recovery artifacts.
7. Resume CDC/outbox pipelines only once the source recovery point is established.

A restore readable from an admin shell while the application lacks read/write access is **not a recovered service**.

## 25. PITR: Backup Plus Ordered Changes

Model:

```text
Base snapshot at source position C100
      |
      v
Log C101, C102, C103, ... C180
      |
      v
Restore base + replay through C160
      |
      v
Verified recovery point C160
```

### Prerequisites

- The base snapshot aligns cleanly with a change-log **boundary**.
- The log has zero gaps from C101..C160.
- Replay respects transactions, ordering, deletes, and schema versions.
- Target a consistent log position/timestamp—never an approximate wall-clock guess.
- Handle incomplete transactions spanning the recovery boundary.
- Verify integrity and authority of both snapshot and log segments.

### Do Not Arbitrarily Replay Application Events as Database Logs

Outbox events often carry only business-level projections rather than full internal database state. Full source PITR requires logs proven complete and ordered for source reconstruction.

## 26. Recovering From Logic Corruption Differs From Node Loss

A corruption timeline:

```text
10:00 good source state.
10:10 buggy job changes all order amounts.
10:11 replicas propagate corruption.
10:12 new backup captures corrupted values.
```

Restoring the **latest** backup preserves the bug. Instead:

1. Identify the faulty writer and stop further corrupt writes.
2. Find the last-known-good source position.
3. Select a restore/PITR boundary predating the corruption.
4. Account carefully for **valid writes committed after that point**.
5. Selectively reconcile or replay valid business changes per policy.

### Avoid Blindly Rewinding Production Wholesale

Rewinding everything to before the bug can discard legitimate newer orders. Restore into an **isolated target**, diff records, and repair selectively instead of blindly resetting authority.

## 27. Completing Branch A: Structured Report

```text
Run ID: NOSQL-DR-589
Environment: isolated local Docker
Source: nosql589_source.orders
Restore: nosql589_restored.orders
Backup type: logical dump, writes quiesced
Expected at backup: 5 records
Observed after restore: [fill actual result]
Expected O001: rev4 PAID
Expected O006: missing (post-backup write)
Expected indexes: _id_, tenant_customer_recent
Archive SHA-256: [actual digest]
Backup tool version: [actual]
Restore tool version: [actual]
Backup duration: [measured]
Restore duration: [measured]
Business-read readiness: [measured]
RPO evidence: [known post-boundary acknowledged changes]
Result: PASS / FAIL / INCONCLUSIVE
Blockers / next actions: ...
```

A **PASS on the executed lab** is not a production DR sign-off. Explicitly note everything the lab **did not test**: multi-AZ, auth/TLS/KMS, large volumes, live app traffic, PITR, index rebuild cost, and standby regions.

---

# Part II — Branch B: Rebuilding Derived Data From the Authoritative Source

## 28. When to Rebuild Instead of Restoring?

A projection can be rebuilt completely when:

1. The source of truth remains **accurate and accessible**.
2. Schema and transformation logic/versions are available.
3. Complete inputs exist: a consistent snapshot or full-coverage event history.
4. Deletes, TTLs, out-of-order events, and duplicates are handled properly.
5. An isolated target generation exists for rebuilding and verifying.
6. A safe route/alias cutover procedure protects active readers.

If a projection stores **any field edited solely in the projection** and absent from the source, rebuilding drops data. That projection is not truly "derived" for that field; adjust data ownership or back up/restore the projection itself.

## 29. Contract for `orders_by_customer`

Source:

```json
{
  "_id": "T01#O001",
  "tenantId": "T01",
  "orderId": "O001",
  "customerId": "C001",
  "status": "PAID",
  "amountMinor": 125000,
  "sourceRevision": 4,
  "deleted": false
}
```

Projection:

```json
{
  "_id": "T01#C001#O001",
  "tenantId": "T01",
  "customerId": "C001",
  "orderId": "O001",
  "status": "PAID",
  "sourceRevision": 4
}
```

### Identity and Transform

```text
projectionId = tenantId + "#" + customerId + "#" + orderId
```

Components must be escaped/encoded unambiguously to prevent collisions. This simple example assumes synthetic fixture IDs **contain no `#` characters**. Real systems should use validated structured keys or escaping instead of raw string concatenation.

### Invariants

- Each active logical order produces **one projection row for the right customer**.
- Distinct tenants never share a projection key.
- Source revision v11 is never overwritten by snapshot/event v10.
- Source deletes make the record **invisible to queries**.
- If `customerId` changes, the old projection key is removed or tombstoned.
- Reads switch over only after the read model verifies against the source boundary.

## 30. Snapshot + CDC: Zero Gaps Allowed

An anti-pattern:

```text
09:00 start scanning source
09:10 scan record O001 as rev8
09:20 source changes O001 to rev9
09:40 scan complete
09:41 start CDC from "now"
```

Update rev9 is **neither in the scanned snapshot** nor in CDC starting at 09:41. The target stays stuck at rev8 until another update arrives.

### The Right Pattern

```text
Source change position C100 / consistent snapshot S
    |
    +-- Baseline snapshot at S ----------+
    |                                    |
    +-- Changes from boundary C100 ------+--> Versioned sink
                                               |
                                               v
                                       Verified source state
```

Depending on the engine, snapshot and CDC boundaries must rely on a **guaranteed API/protocol**—such as starting the connector before the snapshot, low/high watermarks, snapshot transactions, log positions, or change-stream resume tokens with documented ordering.

### Never Substitute `Instant.now()` for a Source Position

An application wall clock may not align with commit/replication log positions. With concurrent updates or transactions, "start CDC from current clock time" drops events.

## 31. Snapshot Ordering vs. Event Ordering

Suppose the snapshot captures boundary C100:

```text
Snapshot S:
  O001 revision 4 = PAID
  O002 revision 2 = NEW
  O003 revision 3 = CANCELED

Change events after C100:
  C101: O001 revision 5 -> SHIPPED
  C102: O002 revision 3 -> deleted
  C103: O006 revision 1 -> NEW
```

Expected target state after C103:

```text
O001 -> SHIPPED, rev5
O002 -> deleted tombstone, rev3
O003 -> CANCELED, rev3
O006 -> NEW, rev1
```

If a slow snapshot worker writes O001 rev4 **after** C101 has applied rev5, unconditional upserts revert O001 back to `PAID`. You need a **revision guard** or explicit stage barrier.

## 32. Idempotent Apply Rule by Source Revision

Scoped to a single entity and source incarnation:

```text
if incomingRevision > storedRevision:
    apply new state

if incomingRevision == storedRevision
   AND incoming payload is identical:
    treat as harmless retry

if incomingRevision < storedRevision:
    skip obsolete update

if same revision but conflicting payload:
    stop and investigate data/model corruption
```

### Implicit Assumptions of the Algorithm

- Revisions are issued by the **source authority** and increase monotonically per entity.
- Deletes use a higher-revision tombstone.
- Identity includes tenant and source incarnation if IDs can ever be reused.
- Every event carries **full post-commit state** or is compared properly against existing payloads.

### With Delta-Only Events

If events are `ADD_QUANTITY(+1)`, "keep highest revision and skip lower ones" **loses deltas**. You need ordered event processing with exactly-once logical effects via an inbox/ledger, or state reconstruction directly from the source.

## 33. Tombstones and Preventing Record Resurrection

History:

```text
T1 Snapshot worker fetches O002 revision 2, NEW.
T2 CDC consumer applies DELETE O002 revision 3.
T3 Snapshot worker retries UPSERT O002 revision 2.
```

If the target hard-deletes without saving version state, T3 can **resurrect O002**.

### Solution

Retain:

```json
{
  "projectionKey": "T01#C001#O002",
  "sourceRevision": 3,
  "deleted": true
}
```

Serving queries filter `deleted=false`. Keep the tombstone at least until **no older replays** can arrive under retention, snapshot, and CDC protocols. For privacy deletions, avoid retaining sensitive payload data inside the tombstone.

### When the Key Changes

If O002 moves from customer C001 to C009, the target must:

- Delete/tombstone old projection key `T01#C001#O002`.
- Create new projection key `T01#C009#O002`.

An event containing only the after-image without the old key cannot delete the old row alone. You need pre-images, source lookups, a reverse key registry, or a fresh rebuild + guarded cutover.

## 34. Hands-On Offline Rebuild With MongoDB Aggregation

This is a **minimalist demonstration** without CDC simulation. It is valid only while concurrent source writes are stopped or when demonstrating an unsynchronized point-in-time pass for learning.

If you stopped the source container in Branch A:

```powershell
docker start nosql589-source
docker exec -it nosql589-source mongosh --quiet
```

Inside `mongosh`, using the source **after** adding O006 and updating O001:

```javascript
const sourceDb = db.getSiblingDB("nosql589_source");

sourceDb.orders.aggregate([
  {
    $match: {
      labRunId: "NOSQL-DR-589",
      deleted: false
    }
  },
  {
    $project: {
      _id: {
        $concat: [
          "$tenantId", "#", "$customerId", "#", "$orderId"
        ]
      },
      tenantId: 1,
      customerId: 1,
      orderId: 1,
      status: 1,
      sourceRevision: 1
    }
  },
  {
    $merge: {
      into: "orders_by_customer_v2",
      on: "_id",
      whenMatched: "replace",
      whenNotMatched: "insert"
    }
  }
]).toArray();

sourceDb.orders_by_customer_v2.createIndex(
  {tenantId: 1, customerId: 1, orderId: 1},
  {name: "tenant_customer_order"}
);
```

### Critical Limitations

- `orders_by_customer_v2` is a **brand-new empty target generation** in a clean lab.
- `$merge` here **does not automatically remove records remaining in the target that were deleted from the source**. Rerunning against an existing projection is not full reconciliation; proper rebuilds write to a fresh generation or handle deletes explicitly.
- `whenMatched:"replace"` provides no source-revision guard if snapshot and CDC run concurrently. **Never run this verbatim against an index receiving live events.**
- Filtering `deleted:false` hides O005, yet tombstone metadata is **not stored in the projection**. Online replay still requires tracking source versions/deletes.
- There is no user/tenant authorization in this shell example; real applications must enforce access scope.
- This is a MongoDB aggregation demo, not a CDC/outbox engine.

### Verify the Read Model

```javascript
sourceDb.orders_by_customer_v2.countDocuments({});

sourceDb.orders_by_customer_v2.find(
  {tenantId: "T01", customerId: "C001"},
  {_id: 1, orderId: 1, status: 1, sourceRevision: 1}
).sort({_id: 1}).toArray();

sourceDb.orders_by_customer_v2.getIndexes();
```

If Branch A ran completely, expect:

| Check | Expected |
|---|---|
| Total source documents | 6, including O005 tombstone |
| Total active source documents | 5 |
| Derived active documents | 5 |
| T01/C001 active | O001, O002, O006 |
| O001 derived status/revision | `SHIPPED` / 5 |
| O005 derived visible | No |
| T02/C003 derived | O004 |
| Index | `tenant_customer_order` |

If you skipped the post-backup writes, counts and versions will differ; **never treat a mismatch against an unseeded fixture step as a database bug**.

## 35. Java 17: Standalone Rebuild Program

To rehearse crashes and replays without a broker or real database, save the listing below as `DerivedRebuildLab.java` in a dedicated practice directory. You create that file yourself if you want to run it; this Markdown lesson does not create any Java file automatically.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class DerivedRebuildLab {
    record Row(
        String tenant,
        String orderId,
        String customer,
        String status,
        long revision,
        boolean deleted
    ) {}

    record Change(long position, Row after) {}

    static final class Projection {
        private final Map<String, Row> state = new HashMap<>();

        private static String key(Row row) {
            // Synthetic IDs cannot contain "|".
            return row.tenant() + "|" + row.orderId();
        }

        void apply(Row next) {
            String id = key(next);
            Row current = state.get(id);

            if (current == null
                    || next.revision() > current.revision()) {
                state.put(id, next);
                return;
            }

            if (next.revision() == current.revision()
                    && !Objects.equals(next, current)) {
                throw new IllegalStateException(
                    "Conflicting payload for same revision: " + id
                );
            }
            // Older versions and identical duplicate events are no-ops.
        }

        Row get(String tenant, String orderId) {
            return state.get(tenant + "|" + orderId);
        }

        List<Row> visibleForCustomer(
                String tenant, String customer) {
            var result = new ArrayList<Row>();
            for (Row row : state.values()) {
                if (row.tenant().equals(tenant)
                        && row.customer().equals(customer)
                        && !row.deleted()) {
                    result.add(row);
                }
            }
            result.sort((a, b) ->
                a.orderId().compareTo(b.orderId()));
            return result;
        }

        long visibleCount() {
            return state.values().stream()
                .filter(row -> !row.deleted())
                .count();
        }
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        var projection = new Projection();

        // Snapshot S has a consistent change boundary C100.
        var snapshot = List.of(
            new Row("T01", "O001", "C001", "PAID", 4, false),
            new Row("T01", "O002", "C001", "NEW", 2, false),
            new Row("T01", "O003", "C002", "CANCELED", 3, false),
            new Row("T02", "O004", "C003", "PAID", 1, false),
            new Row("T01", "O005", "C001", "CANCELED", 5, true)
        );

        for (Row row : snapshot) {
            projection.apply(row);
        }

        var changes = List.of(
            new Change(
                101,
                new Row("T01", "O001", "C001",
                        "SHIPPED", 5, false)
            ),
            new Change(
                102,
                new Row("T01", "O002", "C001",
                        "CANCELED", 3, true)
            ),
            new Change(
                103,
                new Row("T01", "O006", "C001",
                        "NEW", 1, false)
            )
        );

        long checkpoint = 100;

        // Simulated crash: sink applied C101, checkpoint not saved.
        projection.apply(changes.get(0).after());

        // On restart, replay from the older checkpoint C100.
        for (Change change : changes) {
            if (change.position() > checkpoint) {
                projection.apply(change.after());
                checkpoint = change.position();
            }
        }

        // Simulate a late snapshot row after CDC newer revision.
        projection.apply(snapshot.get(0));

        require(checkpoint == 103, "checkpoint not advanced");
        require(projection.get("T01", "O001").revision() == 5,
                "stale snapshot overwrote O001");
        require(projection.get("T01", "O001")
                .status().equals("SHIPPED"),
                "wrong O001 status");
        require(projection.get("T01", "O002").deleted(),
                "deleted O002 resurrected");
        require(projection.visibleCount() == 4,
                "incorrect active order count");
        require(
            projection.visibleForCustomer("T01", "C001")
                .size() == 2,
            "wrong customer projection membership"
        );

        System.out.println(
            "PASS: replay idempotent, tombstones preserved, "
                + "checkpoint=" + checkpoint
        );
    }
}
```

### Run the Example

```powershell
javac --release 17 DerivedRebuildLab.java
java DerivedRebuildLab
```

Expected output from the **program**:

```text
PASS: replay idempotent, tombstones preserved, checkpoint=103
```

This is the expected output if you compile and run the program; this document does not claim the program was executed while authoring the lesson.

## 36. Scope and Limitations of the Java Lab

The program demonstrates three failure modes:

1. **Sink applies C101 before checkpoint advances:** on restart, C101 is replayed. The revision guard preserves the exact state.
2. **Delete event C102:** the revision-3 tombstone blocks the stale O002 rev2 snapshot from resurrecting it.
3. **Snapshot O001 rev4 arrives late:** the projection already holds rev5, so rev4 does not overwrite it.

### What the Program Does **Not** Prove

- `checkpoint` is an in-memory variable, not a durable database checkpoint.
- Snapshot S/C100 and change stream C101..103 are **synthetic inputs**, not real source APIs guaranteeing gap-free capture.
- No network timeouts, concurrent workers, leases/epochs, or multi-shard ordering.
- No transactional sink write + checkpoint; production pipelines must address crash windows between systems.
- No persisted indexes, full-text analyzers, search refresh lag, or ACLs.
- If source revisions reset after entity recreation, the comparator must include source incarnation/epoch.
- If events are deltas rather than full after-images, this simple comparator is **insufficient**.

A PASS in an in-memory lab proves only a slice of the **replay algorithm**, not production rebuild readiness.

## 37. When Projection Keys Change: Cleaning Up Old Membership

The Java lab keys state by `(tenant,orderId)` and builds customer views dynamically. A real KV/DB target often uses a physical key like:

```text
projection key = (tenant,customer,orderId)
```

If `customerId` changes:

```text
rev8:  (T01,C001,O001)
rev9:  (T01,C009,O001)
```

Simply writing the new key leaves **two projection rows**. You need a protocol:

- Change events include old/new projection keys or a source pre-image.
- The writer tombstones/removes the old key and upserts the new key with version guards.
- Without atomic multi-key updates, temporary inconsistency/compensation must fit an explicit freshness contract.
- Alternatively, rebuild a new target generation, verify, and cut over rather than patching incrementally.

### For Search Engines

Keying document IDs stably by source identity (e.g., tenant+order) avoids document ID changes when `customerId` mutates; `customerId` becomes an **indexed field**, not the document ID. Even then, old field values remain searchable until refresh, and delete/version ordering must still be handled.

## 38. Production Checkpoints Must Follow Durable Sink Effects

A pipeline:

```text
Read source event E101
  |
  v
Apply to search / customer projection
  |
  v
Confirm sink outcome (per-item, correct durability)
  |
  v
CAS checkpoint to E101
```

### Crash Windows

| Crash timing | State | Response |
|---|---|---|
| After read, before apply | Source event not written yet | Replay |
| After checkpoint, before sink apply | Gap / lost event | **Broken protocol** |
| After sink commit, before checkpoint | Sink updated, metadata stale | Idempotent replay |
| Sink commits, ACK lost | Unknown outcome | Reconcile / conditional replay |
| Checkpoint CAS commits, ACK lost | Metadata outcome unknown | Read back checkpoint |

### Contiguous Progress

If a parallel worker completes events:

```text
Received:  101,102,103,104
Applied:   101,103,104
Pending:   102
```

Do not advance the checkpoint past 102 merely because 104 finished. Across multiple stream partitions, persist checkpoints **per partition** or per documented source position; never collapse them into a single topic-wide max offset.

## 39. Worker Leases, Generations, and Fencing

A controller assigns rebuild range A to worker W1 at epoch 7. W1 stalls in a long pause; its lease expires and W2 acquires epoch 8. W1 wakes up:

```text
W1(epoch7) attempts stale apply or checkpoint
W2(epoch8) already owns the range
```

### Requirements

- Checkpoint CAS must reject older epochs.
- Target writes must enforce appropriate revision/epoch guards; blocking checkpoint updates **does not stop** W1 from writing stale data into the sink.
- Workers use bounded retries without creating duplicates.
- Lease expiration does not prove the old process has terminated.

### When the Sink Cannot Be Fenced Directly

Rely on deterministic keys, source revision guards, and reconciliation—or isolate each rebuild into a new target generation or single-writer ownership protocol. Never claim "a distributed lock solves everything" while stale workers still hold write credentials.

## 40. Batching and Backpressure When Rebuilding Millions of Records

A design:

```text
Flush page when:
  items >= maxItems
  OR bytes >= maxBytes
  OR wait time >= maxWait

In-flight batches <= maxConcurrentWrites
Buffered bytes <= maxQueuedBytes
```

### Why Bound Bytes?

A batch of 100 documents can be tiny or huge. APIs impose item/request byte limits, and large buffers stress network, heap, and GC. When the sink throttles, the reader must stop reading unbounded pages into memory.

### Throughput Mismatch

```text
Reader:  10,000 records/s
Writer:   3,000 records/s
Queue:   +7,000 records/s
```

Over 120 seconds, theoretical queued backlog grows by:

\[
7000\times120=840000\ \text{records}
\]

This is why bounded queues, rate limiting, backoff/jitter, and backpressure-driven reads are mandatory. **Never advance checkpoints at reader speed.**

## 41. Partial Bulk Success

A request:

```text
Input:   A B C D E
Result: OK OK FAIL OK WAIT
```

Do not mark the entire batch COMPLETE based on an overall HTTP 200. Most bulk APIs return per-item status:

- DynamoDB `BatchWriteItem` returns `UnprocessedItems`.
- Elasticsearch/OpenSearch Bulk API returns item-level `status`/`error`.
- MongoDB bulk writes can surface write errors, write concern errors, and partial results.
- Cassandra/Redis batches have distinct semantics and are not atomic across arbitrary keys.

### Rules

1. Tag every item with deterministic source identity and revision.
2. Classify each item result as success, retryable, permanent failure, or unknown.
3. Retry idempotently within a bounded retry budget.
4. Quarantine permanent failures per approved policy—never drop silently.
5. Advance checkpoints only across a **contiguous completed prefix**.

### Never Treat Any Duplicate Key Error as Automatic PASS

If the target holds the same key for a different tenant or a conflicting revision, that is a **conflict**, not a benign already-applied duplicate.

## 42. Verifiers Must Compare Against the Same Source Boundary

If the source keeps receiving updates:

```text
Source now: C150
Target verified: C140
```

Comparing target C140 against live source C150 reports valid lag as mismatches. Use one of:

- Read a source snapshot aligned to C140.
- Catch the target up to C150 behind an appropriate freeze/commit barrier before comparing.
- Compute the expected state from snapshot + changes strictly through C140.

### Three Reconciliation Checks

1. **Coverage:** every required key is present with zero stray keys.
2. **Version/content:** each key matches `sourceRevision`, tombstone status, and relevant fields.
3. **Query semantics:** tenant/customer queries, sorting, pagination, and index visibility return correct results.

### Hashing and Canonicalization

If source and target use different schemas, hashing raw JSON/BSON fails. Transform both sides into a **canonical business representation** specifying schema version, numeric precision, timezone normalization, and missing-vs-null rules.

## 43. Search Refresh and Cutover

A search Bulk API returns success before search queries reflect the update due to refresh intervals. When rebuilding search:

```text
Create index-v2
  |
  v
Bulk import baseline
  |
  v
Apply incremental changes
  |
  v
Wait for query-visible checkpoint
  |
  v
Verify query parity
  |
  v
Switch read alias / routing under guarded protocol
```

### Things You Must Not Assume

- `index write ACK` does not automatically equal `search-visible`.
- `consumer lag=0` does not guarantee the source connector has not stalled.
- `alias switched` does not mean every app client immediately routes there or sees zero staleness.
- `search count matches` does not prove zero missing or duplicate entities.

### Cutover Rollback

Retain `index-v1` during an approved observation/rollback window. If post-cutover writes hit only v2, rolling back to v1 requires syncing changes or forward-fixing/reconciling according to protocol.

## 44. Should You Back Up the Projection Itself?

A huge index may take hours to rebuild from scratch, whereas restoring an index snapshot takes far less:

```text
Source (authoritative)
    |
    +--> Derived index backup at C100
             |
             v
        Restore index at C100
             |
             v
        Replay CDC C101..C180
             |
             v
        Verify against source C180
```

### When to Consider It

- Full rebuild time from source exceeds RTO.
- Index mapping/model version remains compatible.
- Change-log coverage exists starting at the index snapshot boundary.
- Incremental updates and deletes apply safely from that boundary.
- Index backups satisfy data protection and retention policies.

### Index Backups Do Not Replace Source Backups

Search indexes often omit fields, transaction metadata, or full history. They cannot reconstruct a **source ledger**. When the source is lost, never promote an index to authoritative backup unless specifically architected and proven complete.

## 45. Source Identity and Generation Must Travel With the Job

Suppose a source collection `orders` is dropped and recreated under the same name. A rebuild worker still holds its old checkpoint token:

```text
Old source:
  clusterId=A, incarnation=K1, position=C100

New source:
  clusterId=A, incarnation=K2, position=C100?
```

Matching collection names does not mean tokens remain compatible. Checkpoint metadata should track:

- Source cluster/table/collection identity.
- Source incarnation/generation where applicable.
- Snapshot ID and consistent boundary.
- Query/partition scope.
- Mapping/schema version.
- Checkpoint version and owner epoch.
- Target index generation.

### On Identity Mismatch

**Stop** rather than "resuming" from the old token. Re-snapshot into a fresh target generation with a clear replay plan. High revision numbers from incarnation K1 must never block valid lower revisions from incarnation K2.

## 46. Opaque Continuation Tokens Are Not Generic Offsets

In some engines:

```text
Source scan -> page records + opaque nextToken
```

A token may encode:

- Session or transaction state.
- Query/filter/sort parameters.
- Partition/segment state.
- Driver version or cluster topology.
- Snapshot lifetime.

Never parse, mutate, or do `token + 1` to "skip an error."

### When a Token Expires

1. Check whether the source snapshot/log position is still valid.
2. With stable keysets, restart the range scan from the last durable key within the same snapshot.
3. With sealed export chunks, import from files without needing a live source cursor.
4. If source snapshot history expired, re-snapshot and rebuild a new target generation.
5. Report the progress reset/version change transparently instead of hiding behind "99%".

### Offset Never Replaces Keyset

`skip(80_000_000)` scans deeply and drifts under concurrent inserts/deletes. Long-running source snapshots need deterministic traversal or engine-managed snapshot/export procedures.

## 47. Source Retention vs. Catch-Up Window

Suppose:

```text
CDC log retention:     60 minutes
Full baseline rebuild: 55 minutes
Catch-up backlog:      20 minutes at current consumer rate
```

If new changes keep arriving under 60-minute retention, **the log can truncate before catch-up completes**.

### Guidelines

- Size retention headroom for worst-case rebuilds, catch-up, and incident response.
- Monitor earliest available source log position vs. consumer required start position.
- Alert well before retention headroom hits zero.
- When a gap occurs, never skip offsets to "keep going"—re-snapshot and reconcile per protocol.

### Throughput Convergence Condition

If the change stream generates:

\[
\lambda_{\mathrm{in}}=3000\ \text{events/s}
\]

while the consumer handles only:

\[
\mu_{\mathrm{out}}=2500\ \text{events/s}
\]

backlog grows by roughly 500 events/s on average (even before bursts/retries); **catch-up is impossible** while that persists. Increase bounded capacity, shed allowed load, or adjust the rebuild strategy.

## 48. Progress Reporting: Track Multiple Phases, Not One "99%" Bar

A progress table:

| Counter | Meaning | Valid cutover gate? |
|---|---|---|
| `source_scanned` | Source records read | Not alone |
| `snapshot_exported` | Records/chunks written to staging | No |
| `sink_attempted` | Writes sent | No |
| `sink_confirmed` | Items with durable outcomes | Partial |
| `checkpointed` | Contiguous durable source progress | Partial |
| `verified` | Records/chunks reconciled | Partial |
| `cdc_caught_up` | Reached verified source boundary | Partial |
| `search_visible` | Query API sees new index | Yes, per SLO |
| `cutover_eligible` | All hard gates passed | Composite |

### What to Display

```text
Snapshot export:     100% of sealed chunks
Import:               98% of items durably applied
Verification:         95% of required items
CDC oldest event age: 47s
Search visibility:    23s behind source
Cutover-ready:        NO (verification mismatch)
```

Estimated counts from table statistics are approximate. When no exact denominator exists, report bytes/records and completed ranges rather than **fabricating percentages**.

## 49. ETA and RTO During Rebuilds

With \(D\) remaining bytes and sustained throughput \(v\) bytes/s:

\[
\mathrm{ETA}_{\mathrm{baseline}}\approx D/v
\]

Yet **total system RTO** also includes:

```text
Baseline data transfer
+ sink indexing / compaction
+ CDC catch-up
+ verification and repair
+ application validation
+ cutover/routing
```

### Example

Copying 100 GiB at 50 MiB/s:

\[
100\times1024/50=2048\ \mathrm{s}\approx34.1\ \mathrm{minutes}
\]

That covers only idealized byte transfer—excluding serialization, index builds, throttling, log retention limits, network variance, and verification.

### Avoid False ETAs

An estimate reading "5 minutes remaining" can stretch into hours if the final 1% hits a hot shard or failing records. Report **phase, blockers, measurement window, and uncertainty**.

## 50. Rebuilding in the Background While Users Keep Querying

Reducing downtime:

```text
Read alias "orders-current" -> index-v1

Rebuild process:
  snapshot + CDC -> index-v2
  validate index-v2

Cutover:
  move alias/routes -> index-v2
```

### Conditions

- `index-v1` keeps serving while `v2` is built.
- New writes are captured continuously with a gapless boundary.
- At alias switch, `v2` satisfies the business freshness contract.
- A rollback observation window exists, accounting for post-cutover writes.
- Verify real client traffic in case connection pools cache routes/versions.

### Not Applicable When the Source Itself Is Gone

If the **source database** is lost, there is no authority to read from while rebuilding—that is Branch A / DR. Blue-green index rebuilds require a healthy, accessible source.

## 51. Shadow Reads and Query Parity

Validating `v2` before cutover:

```text
Application read:
   |
   +-- active index-v1 -> response user
   |
   +-- shadow index-v2 -> compare asynchronously
```

Measure:

- Key sets, sort orders, and pagination tokens.
- Tenant filters and authorization.
- Statuses, revisions, and deletes.
- Search relevance / geo / vector recall where applicable.
- p95/p99 query latency and error rates.

### Compare at the Same Source Boundary

If `v1` sits at C180 while `v2` sits at C175, diffs may reflect expected lag rather than corruption. Compare against source revisions/canonical expectations or let `v2` catch up first.

### Zero Side Effects

Shadow paths must be strictly read-only, rate-limited/sampled, and trigger zero payments or mutations. Never log raw PII in comparator outputs.

## 52. Some Projections Cannot Simply Be "Cleared and Rebuilt"

Example:

```text
Search index: derived from orders -- rebuildable.

Marketing list:
  source orders + manual curation tags stored ONLY in list.
```

Wiping the marketing list and rebuilding from orders **destroys manual tags**. Before declaring any store purely derived:

1. List every field and identify its authoritative owner.
2. Verify snapshots/events preserve everything needed to recreate each field.
3. Move user-managed overrides into a backed-up authoritative store.
4. Define clear merge policies between source data and overrides.

### Rule

"Rebuildability" applies per **field**, not just per **collection**. Verify field-level ownership explicitly.

## 53. Partial Failures and Quarantine

A record:

```json
{
  "tenantId": "T01",
  "orderId": "O999",
  "amountMinor": "not-a-number",
  "sourceRevision": 4
}
```

The transform cannot safely parse `amountMinor` into a `long`.

### Options

- **FAIL_FAST:** abort when strict completeness is required across all records.
- **REPAIR_THEN_RETRY:** fix the schema/transform logic and replay.
- **QUARANTINE:** if business policy permits, persist the terminal exception durably and report exact missing counts.

### Never Do This

```text
catch (Exception ignored) { continue; }
```

Swallowing exceptions makes a job report "100% scanned" with missing records. Conversely, infinite retries on permanent failures stall forever. Define error classes, retry caps, owners, and cutover blockers.

### Quarantine Security

DLQs/quarantines can hold sensitive payloads. Apply the same encryption, least privilege, and retention as the source—never paste raw records into logs or chats.

## 54. Fault Injection for Branch B

In the lab, test these failure windows:

| Injected fault | Expected outcome |
|---|---|
| Crash after read, before sink | Checkpoint does not advance; replayed |
| Crash after sink commit, before checkpoint | Idempotent replay |
| Checkpoint CAS commits, ACK lost | Re-read metadata; zero double-counting |
| CDC event delivered twice | Single logical effect |
| Event rev5 arrives before snapshot rev4 | Revision guard blocks stale overwrite |
| Delete rev3 arrives before snapshot rev2 | Tombstone blocks resurrection |
| Source cursor token expires | Halt / re-snapshot per protocol |
| Incomplete object chunk upload | Manifest remains unsealed |
| Source log truncates before catch-up | Report rebuild-required; never skip |
| Target index throttles | Backpressure without OOM |
| Worker lease expires and worker resumes | Old epoch fenced |
| Mapping version shifts mid-run | Versions never silently mixed |
| Partial alias switch failure | Inspect routing; rollback or forward-fix |
| Search API stale after bulk ACK | Do not mark cutover-ready |
| Tenant filter bug | Fail hard gate before promotion |

### Passing One Test Does Not Prove Exactly-Once

Seeing E101 replay twice with accurate state proves **idempotency under that modeled path**. Networks, concurrent partitions, failures, and transaction boundaries create subtler histories requiring comprehensive testing and protocol proofs.

## 55. Combined Fault-Injection Exercise Bridging Both Branches

Scenario:

```text
1. Source backup at C100.
2. Source receives C101..C120.
3. Source becomes unavailable.
4. Restore snapshot C100.
5. Replay logs through C115 only (C116..C120 missing).
6. Rebuild search projection from restored source C115.
```

### Questions

- What is the true RPO gap regarding the 5 unrecovered events?
- Can the search projection "catch up" to C120 if the source stopped at C115?
- If the old search index still holds C120 while the restored source holds C115, should the old index become the authority to recover source data?
- What policy governs lost acknowledged writes?

### Right Conclusion

The projection rebuilt to C115 can **match the restored source 100%**, yet end-to-end business RPO **still failed** because C116..C120 were lost. Never mistake source-to-projection parity after a restore for zero lost business writes.

## 56. Cost Comparison: Projection Restore vs. Full Rebuild

| Option | Pros | Risks / costs |
|---|---|---|
| Full rebuild from live source | Minimal reliance on old projection backups | Large scans, indexing cost, source load |
| Restore projection snapshot + CDC replay | Potentially faster | Mapping/boundary compatibility risks |
| Reprocess full event log | Preserves event semantics if log intact | Retention, ordering, schema evolution |
| Selective mismatch repair | Fewer writes | Requires reliable oracle detecting all diffs |
| Blue-green rebuild | Avoids disrupting serving index | Temporary storage/CPU overhead, cutover complexity |

### Decision Criteria

1. Is the source complete and intact?
2. Can 100% of projection fields be regenerated from it?
3. Do logs and schema history cover the retention window?
4. How does rebuild duration compare against RTO and freshness SLOs?
5. What are the cost, source load, and indexing capacity limits?
6. Can verification, cutover, and rollback run safely?

## 57. Multi-Tenancy and Data Residency During Rebuilds

A full source export can span multiple tenants and data jurisdictions:

```text
Region VN: tenant group A
Region EU: tenant group B
```

Running a rebuild worker in the wrong region can violate residency laws even if the final filter looks clean. Enforce:

- Tenant-scoped extracts and processing.
- Region-pinned workers and object storage.
- Region-appropriate index aliases and authorization.
- Zero PII sent to debugging topics.
- Deletion/retention propagation across snapshots, backups, and DLQs.
- Auditing over access, restore credentials, and KMS usage.

### "Hashed IDs" Can Still Be Sensitive

Hashes, embeddings, and pseudonyms can correlate back to individuals or entities. Follow data classification and threat models rather than assuming hashes are anonymous.

## 58. When a Derived Store Has Already Served Stale/Wrong Results

Rebuilding a projection **does not undo side effects** caused while clients acted on bad responses:

```text
Stale inventory search -> user sees room available.
Downstream workflow acted on stale data.
Projection rebuilt correctly.
```

If downstream workflows created erroneous bookings or charges:

- Identify the affected time window and request history.
- Reconcile against the authoritative transaction ledger.
- Execute compensations or customer remediation per policy.
- Add guards so critical actions never rely on stale projections as authority.

**Rebuilding data never substitutes for reconciling real-world side effects already triggered by stale data.**

## 59. Product/UX: Showing "Pending" Beats Serving Stale State

When a customer just paid, the source ledger has ACKed, and the search projection is catching up:

```text
Authoritative booking: CONFIRMED
Search view:           PENDING
```

If the app promises read-your-writes:

- Query the authoritative store directly for recently modified bookings.
- Gate on a minimum source revision until the projection catches up within a timeout.
- Display `processing/syncing` where UX permits.
- If sufficiently fresh state is unavailable, surface a clear pending/retryable status rather than falsely claiming confirmed or failed.

Eventual search/catalog screens can carry looser freshness SLOs. Never apply the same read contract across every screen.

## 60. When Is Branch B Complete?

**READY_TO_CUTOVER** requires:

1. Snapshot/baseline generation complete with immutable boundary recorded.
2. Gapless change coverage from boundary to cutover position.
3. All required records reach terminal outcomes (applied/verified or approved exception).
4. Zero conflicts on source revisions, tombstones, or tenant identities.
5. Canonical data and business invariants pass.
6. Index/search visibility meets the freshness contract.
7. Query parity, latency, and capacity pass under representative load.
8. Authz, data residency, KMS, and security reviews pass.
9. Old/new routing, rollback/forward-fix procedures, and owners confirmed.
10. Post-cutover monitoring active with source/old generation retained during the observation window.

If even one mandatory gate fails, never mark the job `COMPLETED` just because `records_read=100%`.

---

# Part III — Operations, Verification, and Other NoSQL Engines

## 61. MongoDB in a Real DR Drill

Our lab used a standalone container with frozen writes. Production replica sets and sharded clusters add:

- Auditing **backup topology**: nodes, shards, config servers, roles, index metadata.
- Selecting provider/engine-supported snapshots, log capture, and PITR.
- Recording majority commit/cluster timestamps or consistent boundaries per protocol.
- Checking shard keys, indexes, collations, schema validation rules, and mapping versions.
- Restoring into a **dedicated replica set/cluster**, not just a standalone instance.
- Checking driver connection strings and read preferences after cutover.
- Reconciling writes acknowledged under required write concerns.
- Rebuilding or resetting change-stream resume tokens and read projections after restore.

### Avoid Treating `mongodump --oplog` as a Magic Wand

Oplog capture workflows carry strict topology, timing, and restore compatibility rules. `mongodump --oplog` is not a universal PITR API across every MongoDB topology—especially sharded clusters. Always match documentation, versions, and restore procedures to the real cluster.

### Test Real Business Read Paths

A restore containing every document yet missing a compound index will force full collection scans on customer listing APIs. Verify MongoDB query plans and p99 latencies, not only `countDocuments`.

## 62. DynamoDB: Backups/PITR, Table Restores, and Streams

Managed services like DynamoDB offer on-demand backups and PITR restoring into a new table. Your plan must cover:

1. Selecting a backup or recovery timestamp inside the configured retention window.
2. Verifying table ARN, account, region, and IAM/KMS permissions.
3. Restoring into a **new table name** to avoid touching the source.
4. Verifying PK/SK, GSIs, TTL settings, capacity mode, encryption, and Streams config per provider semantics.
5. Validating records via `GetItem`/`Query` using the appropriate consistency mode.
6. Updating application config/routing only after acceptance checks pass.
7. Reconfiguring CDC/Streams consumers because stream ARNs, sequence numbers, and retention change on a new table.

### Watch Out for GSIs

A strongly consistent base-table read does not prove a GSI is populated on the new target, and GSIs do not support strong consistency. When restoring for GSI-backed queries, verify **index readiness and query parity**.

### PITR Does Not Wire Up Your Application

Even after table restore succeeds, you still need IAM, encryption keys, index settings, streams/TTL, connection config, quotas, and functional verification. **Table restored ≠ user workflow recovered.**

## 63. Cassandra / ScyllaDB: Snapshots, SSTables, and Repair

Cassandra-family stores use engine-specific snapshots (`nodetool snapshot`) and incremental backups:

- Keyspace, table schemas, and replication settings.
- Replication factor and datacenter/rack placement.
- SSTable snapshots and format/version compatibility.
- Commit logs, incremental backups, and rebuild rules for PITR-style recovery.
- Token ring ownership and restored node identities.
- Tombstones, TTLs, compaction, and repair state.
- Read/write consistency levels after restore.

### Never Drop Raw SSTables Onto a Live Node

Restoring may require stopping nodes, validated file placement, `sstableloader`, or documented import paths depending on engine/version. Copying files into a live node risks corruption or orphaned ranges. This lesson omits raw SSTable copy commands so they are not misused on mismatched topologies.

### Derived Query Tables

When `orders_by_customer` duplicates `orders_by_id`, two recovery options exist:

1. Restore coordinated snapshots of both tables at one consistent recovery point.
2. Authoritatively recover one primary table/ledger and rebuild the query table from it.

If both tables accept independent uncoordinated writes, **neither is clearly authoritative**; fix ownership and reconciliation before rebuilding.

### Test Failures

Exercise datacenter loss, repair/read CL impact, and table rebuilds under heavy tombstones. Never assume `RF=3` yields three fault domains unless replica placement enforces it.

## 64. Redis: RDB, AOF, and Cache Rebuilds

Redis may serve as:

- A **cache**, refillable from an authoritative database.
- A **session store**, governed by durability and expiry policies.
- An **authoritative KV store**, requiring careful persistence and failover/RPO analysis.

### RDB

RDB captures periodic point-in-time snapshots; recent writes acknowledged after the last snapshot may be absent.

### AOF

AOF appends write commands per configured fsync rules. Exact durability windows and recovery behavior depend on configuration, engine, and version—never assume AOF provides distributed transaction guarantees.

### Cache Rebuild

When Redis is flushed in the lab:

```text
Source NoSQL -> bounded warm-up -> Redis cache
```

Ensure:

- Stampede protection: singleflight/request coalescing, rate limits, hot-key prewarming.
- TTLs do not extend data lifetimes beyond privacy/expiry policies.
- Versioned cache entries never overwrite newer revisions with older ones.
- Sensitive authz grants are not cached past freshness contracts.
- Monitor origin DB fallback QPS/p99 while caches are cold.

### Redis Cluster

Hash-slot placement, primary/replica failover, and multi-slot keys affect rebuilds and multi-key operations. Backing up one node does not produce a cluster-wide consistent snapshot.

## 65. Elasticsearch / OpenSearch: Snapshot Restore vs. Reindex?

When a search index is lost:

**Restore an engine snapshot** when a compatible, protected, sufficiently fresh index snapshot exists.

**Rebuild/reindex from source** when the source is healthy, mappings changed, old snapshots are untrustworthy, or you need to purge index corruption.

### Factors to Verify

- Snapshot repository read/decrypt permissions from the recovery domain.
- Index mapping, analyzer, settings, and version compatibility.
- Shard allocation, replica counts, and disk watermarks.
- Index aliases, routing, and field-level security.
- Partial snapshot failures and missing shards/segments.
- Exact source revision covered and remaining CDC events to replay.
- Refresh / PIT / query-visibility behavior.

### Never Use `_reindex` From a Broken Index as Your Source of Truth

Reindexing a damaged index simply copies missing or stale documents forward. Rebuild from the authoritative database/log across a documented boundary.

### When Search Recovery Is Complete

Declare query readiness only after:

```text
source-to-target coverage verified
index mappings/query parity verified
search refresh complete enough
tenant filters and deletes correct
latency and shard availability acceptable
```

## 66. Graph Databases: Nodes, Edges, and Derived Graphs

When a graph projection serves recommendations or fraud detection:

```text
Customers + Orders + Devices -> Graph nodes and relationships
```

Rebuilds require:

- Stable node IDs and tenant scoping.
- Deterministic source ID → graph node identity mapping.
- Nodes created before or transactionally alongside edges.
- Edge types, directions, uniqueness, and properties.
- Delete and relationship-detach semantics.
- Schema constraints, indexes, and traversal query parity.

### Integrity

A graph with all nodes present yet missing 10% of its edges is **incomplete**. Run:

- Dangling-edge checks.
- Degree distribution and super-node checks.
- Representative path/traversal assertions.
- Cross-tenant edge isolation tests.
- Latency and relevance checks if queried online.

### When Users Create Manual Graph Edges

If users create relationships directly inside the graph that do not exist in the relational/NoSQL source, the graph is **not a fully rebuildable projection**. Back up the graph itself or move those edges into an authoritative store.

## 67. Vector Indexes: The Model Version Is Part of the Data

A vector projection:

```json
{
  "documentId": "T01#P003",
  "embeddingModel": "embedding-v3",
  "embeddingDimension": 768,
  "sourceRevision": 42,
  "tenantId": "T01"
}
```

Rebuilds must verify:

- Identical embedding model, tokenization, normalization, and dimensions.
- Approximate nearest-neighbor (ANN) index configuration.
- Metadata filters and tenant scoping.
- Source update, delete, and TTL propagation.
- Re-embedding compute cost and index build time.
- Query `recall@k`, p99 latency, and filter correctness.

### Changing Embedding Models

Query vectors from `v4` generally cannot be compared meaningfully against `v3` vectors in the same index. Build a separate model-versioned index generation, validate relevance, and cut over cleanly.

### Exact vs. Approximate

ANN searches may not return exact nearest neighbors in every case, which is acceptable under recall SLOs. However, **tenant filters and deleted-record exclusions must remain exact**—never excuse authorization or deletion leaks as "approximate search."

## 68. Analytics Projections and Reporting Boundaries

An aggregate summary table:

```text
daily_revenue_by_tenant
  tenantId, businessDate, paidAmountMinor
```

When rebuilding from event logs:

- Define exact timezone and business-day boundaries.
- Define paid, refunded, and canceled semantics cleanly.
- Prevent double-counting duplicate events.
- Handle late-arriving events and corrections.
- Pin a consistent source reporting/recovery cut-off.

### Testing Monetary Totals

Never use arbitrary floating-point arithmetic for financial sums. Use integer minor units or `BigDecimal` per currency exponent and accounting rules. Reconcile against the authoritative payment ledger, not raw booking statuses alone.

### Never Merge Snapshots From Mismatched Timestamps

An analytics report labeled "as of 12:00" must reflect a consistent source boundary; combining orders up to 12:00 with refunds only up to 11:00 without disclosure produces misleading numbers.

## 69. Sensitive Data Backups Have Distinct Lifetimes

Suppose a user deletes their address at 10:00:

```text
Live source: delete applied at 10:00.
Old backup: contains address from 09:00.
Derived search: may still contain stale address.
Restore at 11:00: could reintroduce deleted data.
```

### DR Policy Requirements

- A deletion ledger or tombstones tagged with authoritative revisions.
- Approved privacy retention and backup lifecycle limits.
- Reapplying outstanding deletion obligations after restoring older backups.
- Expiring or quarantining old exports and snapshots per policy.
- Verifying searches, caches, and indexes exclude erased data.

### Keep Tombstone Payloads Minimal

A tombstone needs only identity, revision, and deleted flag to prevent resurrection. Retaining raw PII "for debugging" post-deletion violates data minimization policies.

## 70. Backup Encryption and Decryption Readiness in DR

A classic failure:

```text
Region R1: production DB and KMS access.
Region R2: backup archive stored.
Incident: R1 unavailable.
Restore worker in R2: no decrypt grant/key access.
```

The backup exists, yet **recovery is blocked**.

### Proper Rehearsal

1. Use synthetic or approved test backups in a security-controlled sandbox.
2. Execute the restore using the **standby recovery identity**, never a broad personal admin account.
3. Verify least-privilege read, list, and decrypt permissions.
4. Test key policies, rotation, and multi-region key availability.
5. Verify object integrity and manifest provenance.
6. Audit all restore and key-access actions.

### Never Fix This by Disabling Encryption

Disabling encryption, opening public buckets, or hardcoding keys to "shorten RTO" introduces severe security risk. DR readiness and security are **simultaneous requirements**.

## 71. Isolating Backups From Ransomware and Operator Mistakes

Backups sitting in the same account under the same admin roles can be wiped by an attacker or a runaway script. A resilient design uses:

- Backup permissions separated from primary write identities.
- Immutable / WORM / locked backup retention per policy.
- Object versioning and deletion protection on snapshots.
- Cross-account and cross-region copies when DR requires them.
- Alerts whenever backup retention or immutability policies change.
- Independent restore tests.

### No Absolute Silver Bullets

Even "immutable" backups depend on provider settings, lock durations, KMS availability, and governance; validate actual restores using authorized break-glass/emergency procedures.

## 72. Measuring Load Capacity After Restore

A restore finishes loading bytes yet fails under production traffic:

```text
Recovered database: 100% required records present.
Recovered indexes: building.
Client requests: high pool waits and 30% timeouts.
```

Result:

- **Data recovery** may PASS.
- **Application availability / RTO** FAILS.

### Additional Checks Required

- Warm-up behavior of caches and indexes.
- Read/write p95 and p99 latencies.
- Throughput at expected and peak load.
- CPU, memory, disk I/O, network, and replication lag.
- Query plans and index utilization.
- Authorization and tenant isolation.

If you test restoring onto a smaller instance than production, explicitly document it as a functional recovery test—it **does not prove capacity RTO**.

## 73. Replication Repair and Secondary Incidents

When replicas or nodes rejoin after an outage:

```text
Replica catch-up
Index rebuild
Cache rewarm
CDC backlog drain
Compaction / repair
```

All of these compete with user requests for CPU, disk, and network. Right after "the network recovers," p99 latency often **worsens** due to a repair storm.

### Controls

- Bound restore and repair concurrency.
- Watch disk headroom needed for compaction and index rebuilds.
- Prioritize foreground business traffic.
- Do not scale down temporary capacity until catch-up finishes.
- Monitor the post-recovery stabilization phase, not just initial link restoration.

### Never Abuse Force Primary / Leader Promotion

Forcing promotion without fencing or quorum can create split-brain and conflicting writes, compounding recovery complexity. Use documented failover protocols and audit every override.

## 74. RPO=0 Is Not Always the Right Fit for Every Workflow

Examples:

| Data | Possible recovery contract |
|---|---|
| Payment ledger | Reconcile every acknowledged business effect |
| Confirmed booking | Zero silent loss tolerated |
| Search index | Rebuildable from source given sufficient log |
| Recommendation cache | Refillable; cold start acceptable |
| Hourly analytics aggregate | Rebuildable from event history |
| Session cache | Governed by TTL/UX policy |

### Emphasis

These are **classification examples**, not universal corporate standards. Agree on RPO/RTO across business, security, and operations, backed by drill evidence.

---

# Part IV — Runbooks and Drill Evidence

## 75. General Runbook When Data Is Missing or Corrupted

```text
ALERT / INCIDENT
       |
       v
Identify affected workflows and authority
       |
       +-- Authority missing/corrupted?
       |          |
       |          v
       |   Choose backup/PITR restore (Branch A)
       |
       +-- Authority healthy, projection wrong?
                  |
                  v
           Rebuild/repair derived data (Branch B)
       |
       v
Safely isolate target and select recovery boundary
       |
       v
Restore/rebuild with bounded resources
       |
       v
Verify data + business invariants + app query paths
       |
       v
Guarded cutover, observe, reconcile and report
```

### Step 1 — Triage

1. Classify symptoms: missing source, corrupted source, stale index, stalled CDC, authz error, query outage.
2. Identify the authoritative source vs. derived copies.
3. Halt any writer continuing to corrupt state per incident policy.
4. Record incident start time, affected acknowledged writes, and source recovery position.
5. Preserve logs, audit trails, backups, and operation histories.

### Step 2 — Safety and Approvals

1. Double-check cluster, account, region, and namespace names before running any command.
2. Prepare an **isolated target**, rollback/forward-fix plan, and abort triggers.
3. Confirm identity, permissions, and KMS scope.
4. Never run destructive commands against live serving sources.

### Step 3 — Execution

- Branch A: select a verified backup/recovery point, restore, and replay logs if applicable.
- Branch B: anchor consistent snapshot + CDC boundaries, build a fresh generation, and verify catch-up.

### Step 4 — Acceptance

Validate record counts, keys, revisions, deletes, tenant isolation, application APIs, latency SLOs, and RPO. Obtain explicit sign-off before shifting traffic.

## 76. Pre-Game-Day Fault Injection Plan

Sample plan:

```yaml
experiment:
  id: "NOSQL-DR-589-EX1"
  environment: "isolated-preproduction"
  owner: "data-platform-oncall"
  approved_scope: "synthetic datasets only"
  scenario: "restore after source unavailable"
  hypothesis:
    target_restore_isolated: true
    data_matches_recorded_backup_boundary: true
    post_backup_writes_not_silently_claimed_recovered: true
  evidence:
    - "source-fixture-manifest"
    - "archive-integrity-hash"
    - "restore-command-audit"
    - "verification-results"
    - "elapsed-time-and-recovery-point"
  safety:
    max_data_bytes: "<approved>"
    max_duration: "<approved>"
    abort_if_unexpected_target: true
    no_real_customer_data: true
```

This is a **plan template**, not automatic authorization. Replace `<approved>` values with limits explicitly signed off by responsible owners in your environment.

### Abort Conditions

- Any command targets production or an out-of-scope namespace.
- Backup digest disagrees with the manifest.
- Restore identity lacks valid permissions.
- Any sign of sensitive data exposure.
- Source or production target SLO breaches resource/latency budgets.
- Verification reveals severe unexplained mismatches.

## 77. What Not to Do When a Restore Fails

| Knee-jerk reaction | Why it is dangerous | Safer alternative |
|---|---|---|
| Add `--drop` to an unverified target | Can wipe live serving data | New target generation and verified naming |
| Use shared broad admin credentials | Expands blast radius, blurs audit trail | Short-lived least-privilege recovery role |
| Skip checksums because tool exited 0 | May restore corrupt/wrong archive | Verify manifest provenance and hashes |
| Cut over traffic right after import | Indexes, ACLs, or CDC not ready | Acceptance gates and query parity |
| Restore directly over source "to save VMs" | Clobbers valid state and forensic logs | Isolated restore plus selective repair |
| Skip a failing chunk | Silent missing records | Bounded retry or tracked quarantine with owner |
| Reset CDC offset to `latest` | Silently drops updates/deletes | Re-snapshot or gap-free replay |
| Force-promote an old replica | Split-brain and data loss | Proper fencing and quorum failover |
| Retry payments with fresh request IDs | Duplicate charges | Provider idempotency and ledger check |
| Disable encryption to speed up backup | Compliance and security breach | Break-glass audited key access |

## 78. Distinguishing Data Readiness From Service Readiness

Timeline:

```text
Data files restored           10:10
Indexes rebuilt               10:35
App authz verified            10:45
CDC read models caught up     11:00
API latency SLO restored      11:05
Routing cutover completed     11:10
```

If the SLA contract is "customers can place orders again," recovery occurred at 11:10, not 10:10.

### Completion Matrix

| Dimension | Independent status |
|---|---|
| Storage data completeness | PASS/FAIL/INCONCLUSIVE |
| Index/schema correctness | PASS/FAIL/INCONCLUSIVE |
| Tenant/security access | PASS/FAIL/INCONCLUSIVE |
| Application queries | PASS/FAIL/INCONCLUSIVE |
| Durability/RPO | PASS/FAIL/INCONCLUSIVE |
| Availability/RTO | PASS/FAIL/INCONCLUSIVE |
| Derived freshness | PASS/FAIL/INCONCLUSIVE |
| Business side-effect reconciliation | PASS/FAIL/INCONCLUSIVE |

Passing one dimension never excuses failing monetary invariants or authorization checks.

## 79. Verifying Correctness With a Simple Oracle

For our fixture:

```text
Expected at backup:
  T01#O001 rev4 PAID
  T01#O002 rev2 NEW
  T01#O003 rev3 CANCELED
  T02#O004 rev1 PAID
  T01#O005 rev5 deleted
```

### Verification Questions

1. Are there exactly 5 keys?
2. Did `T01#O006` sneak into the restored target? If so, was the target truly isolated?
3. Was the O005 tombstone retained?
4. Is O001 at source revision 4, not 5?
5. Does querying tenant T01 accidentally return T02's O004?
6. Are numeric amounts, Decimals, and Date types preserved accurately?
7. Is the customer-query index present?

### Comparing Against a Recovered Live Source

After a source failure, the original live source may be unreadable for comparison. That is why fixture manifests, recovery boundaries, and checksums **must be saved independently of the source** before the drill starts.

### In Production

A good oracle may be an authoritative ledger, external transaction log, signed manifest, or consistent backup catalog. Whenever expected state cannot be verified, record **INCONCLUSIVE** rather than faking a pass.

## 80. Metrics to Collect During Drills

| Metric | Unit | Meaning |
|---|---|---|
| `backup_duration_seconds` | s | Backup creation duration |
| `backup_bytes` | bytes | Archive/chunks size |
| `backup_integrity_verified` | boolean | Manifest/hash verification status |
| `restore_duration_seconds` | s | Database restore duration |
| `restore_index_ready_seconds` | s | Time until indexes are ready |
| `source_recovery_point_age_seconds` | s | Age of the recovery boundary |
| `acknowledged_writes_unrecovered_total` | operations | Evidence of RPO/data loss |
| `rebuild_records_read_total` | records | Source records read |
| `rebuild_records_applied_total` | records | Sink writes confirmed |
| `rebuild_records_verified_total` | records | Reconciled records |
| `rebuild_retry_total` | attempts | Retry amplification |
| `rebuild_checkpoint_age_seconds` | s | Whether progress is stalled |
| `cdc_oldest_unapplied_age_seconds` | s | Freshness lag |
| `projection_mismatch_total` | records | Correctness drift |
| `app_read_p99_seconds` | s | User-facing read latency |
| `availability_success_ratio` | fraction | Business operation success rate |

These names are proposed **instrumentation metrics**, not built-in metrics exported verbatim by MongoDB, Redis, or Elasticsearch.

### Prevent Metric Cardinality Explosion

Use bounded labels: `environment,service,region,job_type,phase,error_class`.

Never embed raw `orderId`, `customerId`, `email`, session tokens, or full exception strings inside metric labels; use access-controlled structured logs and traces when investigating individual items.

### No-Data Alerts

If an exporter or worker dies, stale-lag series can disappear and make dashboards look green. Configure heartbeat/no-data alerts independent of data-plane logs.

## 81. Why Can a Drill Turn Out INCONCLUSIVE?

Examples:

- The backup tool produced a file without a clear timestamp or recovery boundary.
- The restore target lacks current indexes/schemas, altering query behavior.
- Production tenant authorization was absent, leaving isolation untested.
- Source writes mutated the collection mid-dump without snapshot consistency.
- No business ACK log exists to quantify lost writes.
- CDC log gaps went undetected.
- Fault injection failed to actually isolate the node or region.
- Dataset size, cardinality, and skew were unrepresentative.
- Monitoring failed during the injected fault.
- Verifier output was not preserved.

**Inconclusive is not a datastore bug—but neither is it a PASS for the DR design.**

## 82. Integrated Two-Branch Report Template

```text
EXPERIMENT ID: NOSQL-DR-589
OWNER: training-team
ENVIRONMENT: isolated lab
DATE: [actual]

BASELINE:
  source: nosql589_source.orders
  fixture count: 5
  source revision map: recorded
  backup boundary: before O001 rev5/O006

BRANCH A:
  backup tool/version: [actual]
  archive SHA-256: [actual]
  isolated target: nosql589_restored.orders
  document count: [observed]
  index ready: [observed]
  post-backup writes present?: [observed]
  restore duration: [measured]
  RPO evidence: [specific versions/IDs]
  verdict: PASS/FAIL/INCONCLUSIVE

BRANCH B:
  source boundary: [actual]
  target generation: [actual]
  snapshot records: [observed]
  replayed events: [observed]
  checkpoint: [actual durable position]
  missing/extra keys: [observed]
  tombstone/revision checks: [observed]
  source-to-visible lag: [measured]
  cutover eligible: YES/NO
  verdict: PASS/FAIL/INCONCLUSIVE

SAFETY:
  approved scope respected?: [verified]
  real PII used?: NO
  unauthorized network access?: [checked]

FOLLOW-UP:
  problem:
  severity:
  owner:
  remediation:
  retest criteria:
```

Never fill `[observed]` fields with expected numbers without actually measuring them. Transparently report **every gap between expectation and observation**.

## 83. Roles Required in a Production-Like Drill

| Role | Responsibility |
|---|---|
| Drill owner / incident commander | Scope, approval, go/no-go authority |
| Database engineer | Source/recovery boundaries, backup/restore protocol |
| Application owner | User journeys and business invariants |
| Data pipeline owner | CDC, projections, checkpoints, replay |
| Security owner | IAM, KMS, PII, data residency |
| SRE / observability | SLOs, timing, alerts, fault containment |
| Auditor / reviewer | Evidence integrity, PASS/FAIL rationale |

One person may wear several hats in a lab, whereas production drills require **explicit ownership and abort authority**.

## 84. Post-Lab Cleanup and Artifact Lifecycle

Once the report is written and investigation finishes:

1. Confirm no lab client remains connected to source or target.
2. Confirm backups, manifests, and evidence are archived only in approved locations.
3. Stop **strictly the containers named `nosql589-source` and `nosql589-target`**.
4. Remove volumes/archives only per approved retention rules after **verifying unconditionally they hold synthetic test fixtures only**.
5. Revoke lab credentials/tokens so they cannot linger.
6. Never keep old dumps or quarantined raw payloads indefinitely "just in case."

### Stop Containers Only

```powershell
docker stop nosql589-source
docker stop nosql589-target
```

Never recommend `docker volume prune` or wildcard deletion that might destroy unrelated Docker data. Volume deletion requires verifying **exact resource names, ownership, and retention rules**.

## 85. Continuous Learning Loop

One passing game day does not certify DR forever:

- Schemas, drivers, and database tool versions change.
- Backup policies, retention, and KMS key rotations change.
- A 100x dataset growth can push restore duration past RTO.
- A newly added index slows rebuilds.
- A CDC connector topology shift reduces log headroom.
- Teams modify runbooks or regional deployments.

### Triggers Requiring Re-Drills

1. Major database version upgrades.
2. Cross-region replication or DR architecture changes.
3. New critical indexes or read models.
4. New compliance or data residency requirements.
5. Material growth in traffic or data volume.
6. Any incident exposing gaps in the current runbook.

**Drills are recurring verification**, not a one-time checkbox.

## 86. Case Study A: Restore Succeeds Yet Misses Acknowledged Writes

### Scenario

```text
09:00 Backup at position C100.
09:10 ACKed booking B1002 at C108.
09:20 Source data lost.
09:50 Restore backup C100.
09:55 API can query restored database.
```

If RPO forbids losing confirmed bookings, "restore PASS" does not mean **DR PASS**. Booking B1002 is missing from C100 and never replayed; a user sees their confirmed booking vanish.

### Proper Response

1. Separate **restore integrity** from **RPO violation**.
2. Inspect outbox/payment/provider ledgers for B1002.
3. Check whether logs C101..C108 or a newer valid backup exist.
4. Reconcile confirmed effects per runbook; never blindly re-charge payments.
5. Hold traffic cutover while business data safety gates fail.

### Lesson

Backups are one mechanism; **having backups and fast restore commands does not automatically meet RPO**.

## 87. Case Study B: Search Rebuilt, Yet Deletes Resurrect

### Scenario

```text
Source O001 rev10 ACTIVE captured by snapshot worker.
CDC O001 rev11 DELETE applied to search.
Snapshot worker writes rev10 document after delete.
Search again returns O001.
```

### Root Cause

No tombstone/version guard at the sink allowed an older snapshot row to win over a newer delete.

### Fix

- Enforce authoritative source revisions.
- Retain delete markers across the entire replay window.
- When rebuilding from scratch, target a fresh generation with a clean log barrier.
- Test "delete before late snapshot" and "duplicate delete."
- Reconcile search results against the source at the same boundary.

### Lesson

An index with a plausible total document count that exposes deleted records is **seriously broken**, especially for sensitive data.

## 88. Case Study C: Restored Target Has the Right Data, Wrong Permissions

### Scenario

An admin shell sees all orders. Yet tenant T01's application login can also read O004 belonging to T02 because the restored target lacks authorization policies or index filters.

### Verdict

Byte counts and record recovery passed, yet **end-to-end recovery FAILS** due to cross-tenant data exposure.

### Remediation

- Block routes and investigate as a security incident.
- Restore IAM, roles, and row/tenant isolation policies per environment.
- Test negative cross-tenant queries.
- Audit reads served during the exposed window.
- Never allow "data integrity PASS" to bypass security gates.

## 89. Case Study D: CDC Consumer Falls Outside Source Retention

### Scenario

```text
Earliest available source event now: C150
Projection durable checkpoint: C120
Consumer restarts at C121 -> history missing
```

### Mistake

Fast-forwarding the consumer offset to `latest` and reporting "caught up." Events C121..C149 were skipped; the projection permanently misses updates and deletes.

### Fix

1. Stop declaring caught-up.
2. Check if another historical source snapshot/PITR covers the gap.
3. Otherwise take a **new consistent source snapshot + CDC boundary**.
4. Rebuild into a fresh target generation.
5. Verify before cutover.
6. Increase retention and monitoring headroom based on worst-case rebuild duration.

## 90. Case Study E: Backup Exists, KMS Grant Missing

### Scenario

Backups replicated to region R2. Region R1 fails. The restore identity in R2 lacks decrypt permissions even though the archive exists with a valid checksum.

### Verdict

**Recoverability FAILS.** Archive integrity cannot compensate for missing key access, roles, or cross-region key policies.

### Fix

- Design standby identities, key policies, and rotation.
- Verify backup decryption inside periodic isolated drills.
- Restrict break-glass access with policy, MFA, auditing, and short-lived credentials.
- Never open public buckets or turn off encryption.

### Lesson

A backup only counts when **the right people, in the right region, with the right software can restore it in time**.

## 91. Thirty Practice Exercises

### Exercise 1 — Incident Classification

Source MongoDB is intact, while the Elasticsearch index was deleted. Choose between source restore and projection rebuild. State the conditions proving the projection is truly rebuildable.

### Exercise 2 — Replication vs. Backup

Three replicas all process an accidental delete of order O123 cleanly. Why do three healthy replicas still not give you a backup to undo that mistake?

### Exercise 3 — Calculating RTO

Incident detected 09:10, restore started 09:20, data loaded 09:45, indexes ready 10:00, app verified 10:05, routing completed 10:12. Compute restore duration and end-to-end observed recovery time from detection.

### Exercise 4 — True RPO

Backup at C100, followed by 40 acknowledged business writes C101..C140, with only C101..C132 recoverable via logs. Which writes are lost? What is the conclusion if policy forbids losing confirmed transactions?

### Exercise 5 — Backup Boundary

A logical dump starts at 10:00 and ends at 10:10 while the source keeps receiving writes. Why can you not label the recovery point "10:10" without a consistent snapshot/log protocol?

### Exercise 6 — Archive Integrity

Archive SHA-256 matches a manifest altered by an attacker holding shared permissions. Does a matching checksum prove provenance? Propose trust boundaries and immutable metadata.

### Exercise 7 — Isolated Restore

Someone wants to run `mongorestore --drop` directly on a production collection because it passed in staging. Write a safer procedure and mandatory preconditions before any destructive action.

### Exercise 8 — Tenant Scope

A backup holds T01 and T02; the restored app should let T01 view only T01 orders. Design a negative authorization test.

### Exercise 9 — Missing Indexes

A restore loads all 1 million records, yet the customer lookup index is missing, pushing p99 from 40 ms to 10 seconds. Is the system considered recovered? What must be verified?

### Exercise 10 — Logical vs. Physical

Compare logical exports, physical snapshots, and managed PITR across consistency, version compatibility, restore cost, and recovery point precision.

### Exercise 11 — Source Identity

Collection `orders` is dropped and recreated with the same name. Why is the old CDC resume token unsafe? What generation metadata should the checkpoint record?

### Exercise 12 — Snapshot + CDC Gap

Full scan reads O1 rev8 at 09:05, source updates O1 to rev9 at 09:20, CDC starts at 09:41. Why does the target miss rev9? Propose a gapless boundary protocol.

### Exercise 13 — Out-of-Order

CDC v12 applies before snapshot v10 arrives. What happens if the snapshot writer performs unconditional upserts? Write the revision rule.

### Exercise 14 — Tombstone

O2 is deleted at v3, then snapshot v2 arrives late. Why does hard-deleting without version state resurrect O2?

### Exercise 15 — Duplicate Events

Event E101 sets absolute `status=PAID,revision=5` and is delivered twice. Delta event `balance += 100` is delivered twice. How do their idempotency requirements differ?

### Exercise 16 — Changing Projection Keys

Order O1 changes customer C001→C009. The target projection key contains `customerId`. What happens if the writer only upserts the new key? Describe how to remove the old key with version guards.

### Exercise 17 — Checkpoint Crash Window

A worker applies event E103 to the sink and crashes before persisting checkpoint E103. After restarting, it reads E103 again. What guarantees the business state remains unchanged?

### Exercise 18 — Partial Bulk

Batch A..E returns `OK,OK,FAIL,OK,WAIT`. How far may the contiguous checkpoint advance, and why is HTTP 200 insufficient?

### Exercise 19 — Worker Fencing

W1 holds epoch 7, W2 acquires epoch 8, and W1 wakes up. Does CAS on the checkpoint alone prevent W1 from writing stale data into the sink? Propose stronger guards.

### Exercise 20 — Expired Token

A source scan/snapshot token expires at 80% progress. Can you simply reset the token to null and continue writing into the existing index? When is a full re-snapshot required?

### Exercise 21 — Log Retention

CDC retention is 60 minutes; baseline rebuild takes 70 minutes. Without longer retention or another snapshot mechanism, what failure occurs?

### Exercise 22 — Throughput Convergence

Events arrive at 5,000/s while the sink processes 4,500/s. Assuming steady rates, how large does the backlog grow after 10 minutes? Can it catch up?

### Exercise 23 — ETA

50 GiB remains at 25 MiB/s sink throughput. Compute the ideal ETA, and list five reasons actual RTO takes longer.

### Exercise 24 — Quarantine

A source record contains an unparseable amount. May you skip it and report 100% verified? Under what conditions is terminal quarantine valid?

### Exercise 25 — Search Visibility

Bulk import returns success, yet search queries return old results for 15 seconds. Distinguish sink commit from query-visible freshness and design a cutover gate.

### Exercise 26 — Cache Rebuild

Redis is flushed; app fallback drives 8x QPS into the origin DB. Design bounded warm-up, versioned entries, and stampede protection.

### Exercise 27 — Backup Restore vs. Projection Parity

The source restores to C115 even though pre-outage writes ACKed through C120. The projection rebuilds cleanly to C115. Can you claim all user data recovered? Why or why not?

### Exercise 28 — Data Deletion / Privacy

An old backup holds a user's record that was legitimately erased afterward. If restored, what privacy, tombstone, and retention obligations must be satisfied?

### Exercise 29 — DR Failover

A standby region restores accurate data yet lacks KMS decrypt grants and app roles. Which items are hard gates? Propose a preflight drill.

### Exercise 30 — Integrated System Design

Design the complete plan for this architecture:

```text
Java Orders API (3 AZ)
    |
    v
MongoDB order authority
    |
    +-- Backup/PITR to separate domain
    |
    +-- Outbox/CDC -> Kafka -> Elasticsearch search
    |
    +-- Redis cache
```

Include:

- Owner, approval, scope, and synthetic fixture.
- Source backup boundary, archive integrity, isolation, and restore target.
- RPO/RTO definitions and acknowledged-write reconciliation.
- Gapless snapshot + CDC boundary for search rebuilds.
- Idempotency, tombstones, revision guards, and per-partition checkpoints.
- Index/alias cutover, cache versioning, and fallback handling.
- Authz, KMS, tenant isolation, and deletion propagation.
- Fault matrix, progress/lag/ETA tracking, and PASS/FAIL/INCONCLUSIVE criteria.
- Rollback/forward-fix, cleanup, and reporting.

## 92. Pre-Drill Checklist (Backup / Restore)

1. Are the **source of truth** and derived stores clearly classified?
2. Is the drill goal node recovery, backup restore, PITR, rebuild, or DR failover?
3. Are run ID, approved scope, and owner documented?
4. Does the drill use synthetic data or an approved isolated environment?
5. Are production credentials and out-of-scope sensitive data excluded?
6. Are RPO/RTO tied to business workflows and acknowledged-write semantics?
7. Are backup type, engine/tool versions, and topology recorded?
8. Is a consistent snapshot/recovery boundary recorded (not just start/end clock time)?
9. Are source cluster incarnation/identity and namespace captured?
10. Does the manifest record size, checksum, encryption key reference, and retention?
11. Are immutability, object versioning, and permissions verified?
12. Does a standby identity hold read, decrypt, and restore permissions?
13. Can post-snapshot logs/history be retrieved if RPO requires it?
14. Does the backup capture required indexes, schemas, and configs alongside documents?
15. Is the restore target isolated from source with adequate CPU/disk/I/O?
16. Are safeguards in place to block destructive commands outside approved targets?
17. Are baseline counts, key sets, revisions, and business invariants captured?
18. Are monitoring, auditing, and abort criteria independent?
19. Are rollback/forward-fix and traffic isolation plans ready?
20. Are region/data residency and IAM/KMS permissions verified?

## 93. During-Restore Checklist

1. Confirm target identity one final time before running restore.
2. Verify archive hash against trusted manifest.
3. Confirm no backup chunks are missing or corrupt.
4. Confirm restore tool version compatibility.
5. Record restore command exit status and logs.
6. Confirm exact namespace remapping without touching source.
7. Confirm related source entities align on one recovery boundary.
8. Verify transaction/log replay continuity and incomplete transactions.
9. Distinguish imported counts from verified counts.
10. Check key sets and canonical field/revision values.
11. Check TTLs, tombstones, and deletes at the recovery point.
12. Confirm unique constraints, indexes, validation rules, and collations restored properly.
13. Test application identity, roles, and tenant isolation.
14. Reconcile post-backup acknowledged writes.
15. Block cutover if RPO requirements are unmet.
16. Monitor resource throttling, quotas, and disk headroom.
17. Run independent read probes via the app path, not just admin shells.
18. Verify status of index builds, caches, and CDC consumers.
19. Assign owners and resolutions for all permanent errors or unknown outcomes.
20. Never close the DR incident before data is query-ready per contract.

## 94. Pre-Rebuild Checklist (Derived Projection)

1. Confirm the projection is genuinely derived for **every field**.
2. Confirm the authoritative source is intact, complete, and available.
3. Establish a gapless consistent snapshot + CDC boundary.
4. Pin source version/incarnation and mapping version.
5. Confirm access to all required partitions/ranges.
6. Confirm snapshot/CDC resume tokens are valid with retention headroom.
7. Confirm per-entity source revision / causal ordering exists.
8. Identify full-state vs. delta events and matching idempotency strategy.
9. Confirm how deletes and TTLs are represented and propagated.
10. If projection keys can change, verify old-key removal data exists.
11. Name the new target generation and immutable metadata.
12. Confirm index mappings, analyzers, and ANN model versions match.
13. Configure bounded batches, retries, backpressure, and concurrency limits.
14. Track per-item outcomes and quarantine policy.
15. Persist per-range/partition checkpoints using CAS and owner epochs.
16. Guard the sink against stale worker writes.
17. Check for source corruption or missing events before starting.
18. Ensure target vs. source verification can run at a shared boundary.
19. Prepare sandbox/shadow reads to test query semantics.
20. Document cutover, rollback, and forward-fix runbooks.

## 95. Projection Cutover Acceptance Checklist

1. Snapshot export/import completed cleanly through the boundary.
2. CDC replay caught up to cutover position with zero gaps.
3. No unresolved critical unknown/pending outcomes remain.
4. All quarantined errors explicitly reviewed and accepted by business owners.
5. Source and target key sets match with no missing or extra keys.
6. Canonical field values and revisions match per schema mapping.
7. Tombstones/deletes resist out-of-order replay resurrection.
8. TTL/expiry durations have not been erroneously extended.
9. Tenant, customer, and partition boundaries verified.
10. Search refresh / PIT / query visibility tested.
11. Full-text/geo/vector recall and filters meet SLOs.
12. App read-your-writes / minimum-revision paths verified.
13. Query parity, pagination, sorting, and aggregations evidenced.
14. p95/p99 latency and throughput hold under projected load.
15. Cache cold-start/fallback will not overload the source.
16. Zero cross-tenant exposure verified.
17. Cutover alias/routing authorized by owner/epoch.
18. Old generation preserved during the policy rollback window.
19. Post-cutover monitoring tracks CDC lag, stale reads, and mismatches.
20. Mark `COMPLETED` only once **all business acceptance criteria** pass.

## 96. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Three replicas equal three backups" | Replication rapidly propagates accidental deletes and corruption |
| "The backup file exists, so restore will succeed" | Must verify integrity, tool compatibility, IAM/KMS, and capacity |
| "Backup finish time equals recovery point" | Requires documented snapshot/log consistency boundary |
| "RPO equals backup file age" | True RPO must account for lost acknowledged writes |
| "RTO equals archive extraction time" | Service RTO includes indexes, authz, app queries, and cutover |
| "`mongodump` under live writes is always consistent" | Depends on topology, options, and snapshot protocol |
| "Copying live open DB files is a physical backup" | Rarely crash- or transaction-consistent |
| "Restoring straight onto the source is easiest" | Risks overwriting valid state and destroying forensic evidence |
| "Checksum match proves valid business data" | Checksums verify bytes; keys, values, and invariants still need checks |
| "Matching row counts mean matching datasets" | Missing and extra IDs can cancel out in counts |
| "Readable from admin shell means app recovered" | IAM, tenant policies, indexes, and routing remain to verify |
| "Backups include every secret, role, and index" | Scope varies by tool/provider and must be verified |
| "Latest backup is always safest" | Recent backups may hold logic corruption |
| "Having logs lets you replay blindly to now" | Requires continuous coverage, ordering, and aligned boundaries |
| "Search indexes can back up the source" | Projections often omit fields/history and lag behind |
| "CDC lag=0 means target is current" | Connectors may stall or index refresh may lag |
| "Starting CDC after scan misses nothing" | A loss window exists during the scan |
| "Upsert by ID defeats all replays" | Stale versions overwrite newer ones; deletes resurrect |
| "Dropping deletes keeps projections slim" | Causes stale leaks or entity resurrection |
| "Checkpointing right after page read suffices" | Checkpoints must wait for durable sink outcomes |
| "Network timeout means the sink wrote nothing" | Writes can commit while ACKs are lost |
| "Lease expiry kills the old worker" | Requires fencing, epochs, and sink version guards |
| "One bulk request is one transaction" | Bulk APIs frequently yield partial per-item success |
| "100% imported means query-ready" | Verification, refresh, indexes, ACLs, and SLOs remain |
| "Rebuilding from source is always safe" | Corrupt/missing sources just propagate broken state |
| "Fixing the projection undoes past effects" | Side effects caused by stale reads require reconciliation |
| "Having backups in R2 guarantees DR" | Missing KMS grants, quotas, or identities still block recovery |
| "When the network heals, the incident is over" | Repair, compaction, caches, and CDC drain still contend |
| "One passing game day lasts forever" | Workloads, configs, versions, and topologies evolve |

## 97. Side-by-Side Comparison of Both Branches

| Question | Backup/restore source | Rebuild derived |
|---|---|---|
| Is the source of truth intact? | Often lost/corrupt or needing rewind to recovery point | Must be intact or already validly recovered |
| Input | Backup + optional logs | Source snapshot + change history |
| Boundary | Recovery point | Snapshot / CDC checkpoint / cutover position |
| Output | Authoritative database state | Projection / index / cache / read model |
| Core correctness | Zero lost/corrupt required records, RPO | Matches source at boundary, idempotent replay |
| Typical failure modes | Corrupt archive, missing logs, KMS, schema/index | Gaps, duplicate/reordered events, stale overwrites |
| Definition of done | Data, transactions, and app validated | Data, index freshness, query parity, and routing ready |
| Cutover risks | Losing newer writes, misrouted app | Alias/routing issues, stale reads, index lag |
| Can it run offline? | Yes, lab write-freeze | Yes, immutable snapshot |
| What online paths need | Engine-supported consistent backup/PITR | Gapless snapshot + CDC, versioned sink |

### Quick Branching Rule

If **the source is accurate and only an index/cache is broken**, rebuild the projection instead of rewinding a healthy canonical database.

If **the source is lost**, recover authority first—never promote an incomplete projection into source of truth without proving completeness.

If **logic corruption hit the source**, choose a clean recovery point, repair selectively, and protect valid post-boundary writes.

## 98. Conclusion

Backup/restore drills and derived-data rebuilds are not interchangeable substitutes. They secure **two distinct recovery boundaries** and require distinct proof.

### Principles to Remember

1. **Establish authority before recovering.** Never treat a cache or search index as a default substitute for an order/payment ledger.
2. **Restore into an isolated target.** Never overwrite a live source just to test an archive.
3. **Record source identity, recovery point, and versions.** A fresh backup file does not automatically guarantee consistency or sufficient recency.
4. **Measure RPO in acknowledged business effects and RTO in real service readiness.** Do not stop at CLI timings.
5. **Integrity, security, and application readiness are separate gates.** File hashes and row counts never replace tenant/authz tests.
6. **Online rebuilds require gapless snapshot + CDC.** Never start CDC from "now" after scanning completes.
7. **Replays must be idempotent and version-aware.** Late snapshots, duplicates, and deletes must never cause regressions or resurrections.
8. **Checkpoint only after durable sink confirmation.** Crashes before checkpointing force replays—design for them rather than treating them as anomalies.
9. **Guard worker ownership and resource budgets.** Lease expiry does not halt stale workers, and unthrottled rebuilds can degrade production sources.
10. **Declare recovery only once queries and invariants pass.** Derived stores can be 100% imported yet unrefreshed, while source restores can be intact yet violate RPO.

### One Final Evaluation Question

> **"If the system fails immediately after acknowledging a write, what source/backup/log proves the state we must recover, where can we restore without harming live data, and which checks prove the application is serving accurately—including indexes, caches, and dependent workflows?"**

When you can answer with **documented recovery boundaries, manifest and integrity checks, RPO/RTO timelines, versioned replay, query parity, tenant/security verification, and cutover/rollback runbooks**, you have turned "we have backups" or "we can reindex" into **drilled, scoped, verifiable recoverability**.
