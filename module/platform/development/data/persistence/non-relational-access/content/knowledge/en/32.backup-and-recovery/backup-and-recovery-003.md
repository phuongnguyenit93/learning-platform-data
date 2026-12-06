# Physical Backups, Logical Exports, and Limitations of Each Option

## 1. Why Distinguish Between These Two Data Protection Forms?

A Java system may read and write NoSQL steadily for months yet still fail to recover after an incident: backups are too old, files were copied while mutating, exports lack indexes, or restored copies are incompatible with the database version. Therefore, **having backup files** and **having the ability to recover to meet business requirements** are two different things.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). All four systems offer backup options close to how the engine stores data and export options following logical structures. However, command names like `dump`, `snapshot`, or `export` **do not share uniform meanings** across products.

Questions to answer before choosing a backup method:

- Do you need to restore the **entire database** after hardware loss, or migrate **a subset of data** to another system?
- What is the maximum acceptable data loss and maximum acceptable downtime?
- While taking the backup, does the application continue writing? Must records reflect **a single consistent point in time**?
- Which indexes, constraints, users/roles, TTLs, transaction logs, topology, keys/partitions, and metadata must be restored?
- How is the copy proven **restorable**?

This lesson aims to explain the mechanisms, limits, and verification workflows so you do not confuse a syntactically valid export file with a complete recovery plan.

## 2. Concepts: Physical Backup and Logical Export

### 2.1. Physical Backup

A physical backup preserves **the storage representation used by the engine**, or a data image created via the database's native snapshot/backup mechanism. Depending on the product, this may include data files, SSTables, RDB files, transaction logs, or an internal archive format.

Examples:

- Storage/filesystem snapshots taken using a MongoDB-consistent procedure.
- Redis RDB snapshots.
- SSTable snapshots taken with `nodetool snapshot` in Cassandra.
- Database backups/archives created with Neo4j administrative tools.

Physical backups usually suit restoring **large data volumes** with high fidelity to engine structures. However, they often depend tightly on **engine version, configuration, topology, and exact restore procedures**. Never arbitrarily copy files actively updated by the engine and assume they form a consistent backup.

### 2.2. Logical Export

Logical export extracts data according to **concepts understood by the application or database**: BSON/Extended JSON documents, CSV/JSON records, partitioned rows, nodes/relationships, reconstruction statements, or import commands.

Examples:

- `mongodump` creates a BSON dump per collection—a **logical database dump**, even though its output is binary.
- `mongoexport` exports JSON/CSV suitable for data exchange or processing.
- `SCAN` + reading key/type/value/TTL from Redis to build a selective export.
- `dsbulk unload` or CQL/CSV exports from Cassandra.
- Cypher/CSV or Neo4j logical export tools to recreate nodes, relationships, and properties.

Logical exports are convenient for **filtering, transforming, sharing data, changing schemas, or migrating across systems**. In return, they often consume significant CPU/serialization, can run slowly, and do not automatically preserve all metadata, transactions, permissions, or cross-step consistency.

**Naming note:** `neo4j-admin database dump` produces a native-format database archive for database-level backup/migration; it is **not** a CSV/Cypher logical export just because it contains the word `dump`. Conversely, `mongodump` is a logical-level dump, not a copy of WiredTiger data files.

### 2.3. Comparison Table

| Criterion | Physical / Engine-Native Backup | Logical Export |
|---|---|---|
| Backup unit | Storage files, SSTables, snapshots, backup archives, and logs | Documents, rows, keys, nodes/relationships, schema records |
| Common goal | Full system or large database recovery | Data migration, subset filtering, model upgrades/changes |
| Version dependency | Can be high; must verify compatibility matrix | Usually more flexible if formats and types are standardized |
| Consistency | Depends on snapshot point and accompanying logs | Depends on transaction/snapshot mode and export method |
| Indexes, constraints, users, roles | May include internal data; metadata/topology still require handling | Usually must be exported and recreated separately; some tools include metadata |
| Create/restore speed | Can be efficient for large volumes | Can incur heavy scans, serialization, imports, and index rebuilds |
| Filtering by tenant/record | Usually limited | Usually more convenient |
| Inspecting contents externally | Harder due to internal formats | Easier to inspect, though encoding/types must be handled |
| Key risks | Unsynchronized file copies, engine incompatibility | Missing schemas/types/relationships, non-simultaneous exports |

Do not treat the table as an absolute law: vendor-supported tools may combine snapshots with logs, offer transformations, or export metadata. **Verify capabilities for the exact version, edition, deployment mode, and managed service** in use.

## 3. Recovery Objectives: RPO, RTO, and Data Scope

**RPO (Recovery Point Objective)** is the maximum data loss accepted by the business, measured from incident time to the recoverable data point.

**RTO (Recovery Time Objective)** is the maximum time allowed to restore required service capability. RTO spans incident detection, environment preparation, copying and restoring data, verification, traffic switching, and backlog processing.

Hypothetical examples:

| Need | RPO | RTO | Implication |
|---|---:|---:|---|
| Cache rebuildable from canonical source | Can tolerate losing entire cache | 15 minutes | Can rebuild from MongoDB or canonical source; full Redis backup unnecessary |
| Rebuildable recommendation feed | 24 hours | 4 hours | Periodic exports may suffice if rebuildable |
| Confirmed paid orders | 5 minutes | 30 minutes | Needs near-real-time backup/logs and a measured restore procedure |
| Mandatory immutable audit trail | Per business/legal requirements | Per service commitment | Must prove complete record retention, timestamps, provenance, and access control |

Thresholds are illustrative only. **24-hour backups** generally cannot meet a 5-minute RPO. Hourly snapshots combined with transaction logs/PITR can achieve shorter RPOs, but only if logs are captured completely, continuously, and tested for replayability.

```text
Timeline:
t0 = successful full backup
t1 = logs continuously archived up to t1
t2 = incident occurs (t2 > t1)

Best recoverable point ≈ t1, provided valid backup + logs exist
Actual RPO at incident ≈ t2 - t1
```

A backup file with a recent timestamp does not necessarily hold recently acknowledged transactions if replication lag, long export runs, or unpersisted logs occurred. Measure the **actual recoverable data point**, not merely file creation time.

### 3.1. Backups Do Not Replace Replication

- **Replication** keeps the system running when a node fails, but accidental deletions, bad data, or certain corruptions can replicate across copies.
- **Backup** provides an independent time-based recovery point, though restoration can take minutes or hours.
- **PITR (Point-in-Time Recovery)** adds the ability to restore data to a supported timestamp or log position, requiring a base snapshot and a complete log chain.

For Java applications accessing NoSQL, successful automatic connection failover **does not prove deleted or miswritten data can be recovered**.

## 4. Copy Consistency: Three Levels to Distinguish

| Level | Meaning | Limitations |
|---|---|---|
| **Crash-consistent** | Data matches disk state during sudden power loss; database may need crash recovery on startup | Does not necessarily preserve multi-system business transactions completed at one point |
| **Database-consistent** | Database has snapshots/backups and logs sufficient to reopen validly under engine rules | Does not imply multiple distinct databases share the same timestamp |
| **Application-consistent** | Components collectively reflect a valid business cut: e.g., orders, payments, and outbox/events aligned | Often requires application coordination, timestamps/watermarks, or write pauses |

If a system keeps orders in MongoDB, cached state in Redis, and recommendation links in Neo4j, three separate backups taken at three different times might each be database-valid yet **fail to represent any single coherent application state**.

```mermaid
flowchart LR
    A[Set RPO/RTO and scope] --> B[Choose snapshot/export and logs]
    B --> C[Capture data + metadata]
    C --> D[Verify backup artifacts]
    D --> E[Store independently, encrypt, retain]
    E --> F[Restore to isolated environment]
    F --> G[Verify data and business logic]
    G --> H{Meets RPO/RTO?}
    H -- Yes --> I[Accept strategy]
    H -- No --> J[Adjust and re-test]
    J --> B
```

### 4.1. Under Concurrent Writes

While an export runs, record A might be read before an update while record B is read after an update. The export can contain combinations **that never existed simultaneously**. Adding `sort` or raising `batchSize` **does not turn an ordinary cursor into a consistent snapshot**.

To prevent skew, pick a mechanism capable of guaranteeing:

1. Database-supported snapshot/transaction reads over the required scope.
2. Online backup tools with logs and rules to finalize at a consistent point.
3. A controlled write-pause window or read-only mode.
4. Application-level capture: watermarks, event logs, version tables, or an authoritative source system, if properly engineered.

Never assume per-node snapshots share the **same point in time** merely because all commands were launched from a single script.

## 5. What Must Be Backed Up Besides Records?

A complete recovery plan needs an accompanying **data manifest**. Specify at minimum:

| Component | Example | Risk if Omitted |
|---|---|---|
| Primary records | Orders, users, products, graph nodes/edges | Missing business data |
| Schemas and type definitions | Cassandra keyspace/table/UDT; Neo4j constraints | Incompatible imports |
| Indexes and constraints | MongoDB compound index; Neo4j uniqueness constraint | Slow reads, duplicate IDs |
| Permissions and identities | DB users, roles, ACLs, secret references | App cannot connect or receives wrong privileges |
| Routing metadata | Required cluster/shard/slot/replication configs | Keys misrouted or nodes unable to rejoin |
| TTL, expiry, and write times | Redis TTL, Cassandra TTL/writetime | Expired records resurrect or expire wrongly |
| Recovery logs | Oplog, WAL/AOF, commitlog, transaction log per engine | Cannot replay to PITR target |
| Versions/formats | DB version, edition, storage format, drivers | Restored files cannot open |
| Derived-data rebuild recipes | Caches, search indexes, graph projections | Unknown which components are rebuildable |
| Reconciliation figures | Record counts per partition, checksums, business checkpoints | Silent data loss goes undetected |

Specialized tools save some metadata automatically, while other parts require **custom scripts**. Document which tool preserves what and verify each item in restore testing.

## 6. MongoDB: Physical Snapshots, BSON Dumps, and JSON/CSV Exports

### 6.1. Options

| Option | Nature | When Appropriate | Notable Limitations |
|---|---|---|---|
| Storage/filesystem snapshot per MongoDB or managed platform guide | Storage-level backup | Large databases; need full-system restore with strong performance | Must keep journal/files consistent and compatible; sharded clusters need coordination |
| Managed backup/PITR with oplog | Combines snapshots and logs per service | Short RPO, need recovery to supported points | Depends on edition/service, log retention, cost, scope |
| `mongodump` → `mongorestore` | Logical BSON dump | Migrating collections/databases; logical copy with BSON type fidelity | Can be inconsistent during active writes without appropriate options |
| `mongoexport` → `mongoimport` | Logical JSON/CSV | Data integration, exchanging with external systems | Does not carry indexes/roles/full metadata; CSV can lose structure and types |

Illustrative command creating a BSON archive from a database using credentials from the configured environment:

```bash
mongodump --uri="$MONGODB_URI" \
  --db=orders \
  --archive=orders.archive.gz \
  --gzip
```

Restoring **into an isolated test environment** using a compatible tool:

```bash
mongorestore --uri="$RESTORE_MONGODB_URI" \
  --archive=orders.archive.gz \
  --gzip
```

The commands above are examples and do not automatically ensure a consistent snapshot while the source accepts writes. When multiple databases/collections must align at one point, use a topology-appropriate consistent backup procedure. `mongodump --oplog` and `mongorestore --oplogReplay` have applicability conditions for replica sets and require a full procedure; **never apply them arbitrarily** to selective dumps or sharded clusters to claim point-in-time consistency.

Especially with MongoDB sharding, each shard and config metadata must align. Independent snapshots of individual shards combined without a common point can leave logical data inconsistent with routing metadata. On Atlas or managed services, prefer cluster-wide backup workflows supported by the provider.

### 6.2. Differences Between `mongodump` and `mongoexport`

`mongodump` uses BSON, preserving MongoDB types better than plain JSON/CSV, and dump/restore tools can preserve certain metadata such as index definitions. That **does not mean all users/roles, cluster configs, secrets, or external resources are automatically restored**.

`mongoexport` helps pull filtered order lists for analytics. However, account for:

- `ObjectId`, `Date`, `Decimal128`, binary, and extended types when converted to JSON/CSV.
- Nesting, arrays, and null vs. missing-field distinctions.
- Collations/indexes/validation rules not stored in exported row values.
- Long exports reading records from different points in time; not a snapshot.
- Importing into an existing database risking duplicates or unintended overwrites.

**Scenario:** storage for the entire MongoDB cluster is lost. A single `mongoexport` file containing only the `orders` collection cannot fully restore a system with multiple collections, unique indexes, roles, transactions, and linked records. Backups and runbooks must cover the entire scope.

### 6.3. Post-Restore Verification Checks

After restoring, check concrete samples:

1. Collections, document counts by customer/tenant, and boundary records near start/end timestamps.
2. Indexes, unique constraints, and collection validators.
3. Data types: ObjectId, Decimal128, Date, binary/arrays.
4. Actual Java reads and writes using the contractual read/write concerns.
5. If PITR was used, reconcile transaction or event IDs around the recovery point.

## 7. Redis: RDB, AOF, and Key-Level Exports

### 7.1. RDB and AOF Have Different Semantics

**RDB** saves a Redis-native dataset snapshot at capture time. RDB is often used for fast startups/restores of a captured dataset, but any writes after the snapshot point may be absent from that file.

**AOF (Append Only File)** logs state-changing operations per persistence configuration. RPO depends on fsync mode, rewrite behavior, and storing valid AOF files; do not assume every client-acknowledged command is durable under every configuration.

Key notes:

- Redis can be configured with RDB only, AOF only, both combined, or no persistence.
- Modern Redis versions can use **multi-part AOF**, consisting of a manifest, base, and incremental files; you must back up a **consistent file set** via a supported workflow.
- Never arbitrarily copy live mutating AOF/RDB files and treat them as valid backups.
- A node restarting from RDB does not automatically prove recent writes were retained.
- Redis replication can lag and does not replace backup history for recovering from accidental deletions.

Example checking persistence state via CLI in an authorized admin environment:

```bash
redis-cli INFO persistence
redis-cli BGSAVE
redis-cli LASTSAVE
```

`BGSAVE` creates a snapshot on the Redis side when conditions permit; verify success status, file location, I/O errors, and shipping the artifact to an independent store. Never execute this command per request or inside Java application health checks.

### 7.2. Redis Cluster: One File Does Not Cover All Hash Slots

In Redis Cluster, each primary owns a subset of hash slots. An RDB from **one node** holds only the data owned by that node; it is not a cluster-wide backup.

The runbook must record:

- List of primaries, slot ownership, replicas, and failover state at backup time.
- Data copies covering every slot along with a valid restore method for the new topology.
- RDB/AOF files and changes occurring across multi-node capture windows; check consistency if required by the application.
- Key namespace mappings, persistence configs, ACLs, and relevant modules/extensions.

Redis Cluster does not provide a single `BGSAVE` command that produces a **global transactional snapshot** across the entire cluster.

### 7.3. When to Export Keys Logically

You can export a group of keys for environment migration or inspection by iterating `SCAN`, reading `TYPE`, value, and `PTTL`, and reconstructing corresponding types. Be especially careful:

| Data Type | What Naive Exports Can Lose |
|---|---|
| String | Encoding and binary representations, expiration time |
| Hash | All fields, binary values, and key-level TTL |
| List/Set/ZSet | List order, ZSet scores, full membership |
| Stream | Entry IDs, consumer groups, pending entries, and related metadata |
| RedisJSON/other modules | Module-specific formats and metadata |
| Keys with TTL | Remaining time at import, time skew between export and restore |

`SCAN` does not capture a transactional snapshot: while keys mutate, iteration can produce duplicates or miss keys. One full `SCAN` pass returns keys over an approximate window and **does not guarantee** the same state as a consistent RDB. `DUMP`/`RESTORE` can preserve serialized key representations under compatible conditions, yet still requires managing TTLs, version compatibility, and concurrent key mutations.

If Redis is purely a cache reconstructible from MongoDB/Cassandra, recovering via **cache warm-up** is often safer than attempting to back up ephemeral keys. Base the decision on latency requirements and rebuild speed.

## 8. Cassandra: SSTable Snapshots, Commitlogs, and Logical Unloads

### 8.1. Node-Level Snapshots

Cassandra stores data on disk in immutable SSTables. `nodetool snapshot` creates local snapshots (typically via hard links to SSTables) for selected keyspaces/tables. This is a **mechanism close to physical storage** and can be efficient for large databases.

```bash
nodetool snapshot -t before_migration orders_ks
```

This illustrative command runs only on the node `nodetool` connects to; taking a local snapshot is not a cluster-wide backup. Copy snapshots to durable storage and run a complete workflow across topology-appropriate nodes rather than leaving hard links on the same disk. Note that local snapshots can affect available disk space during subsequent compactions and data mutations.

To restore, do not merely copy SSTables into an arbitrary directory. Depending on the case, choose official mechanisms such as `sstableloader`, version-appropriate SSTable restore and `nodetool refresh` procedures, accounting for token ownership, data directories, schemas, and topology differences.

### 8.2. PITR Requires Appropriate Logs and History

SSTables in a snapshot represent data only up to a specific point. Recovering mutations after that point may require **commitlog archiving** or log strategies supported by your Cassandra deployment and operations. You cannot reconstruct all post-snapshot writes using SSTable snapshots alone.

Evaluate:

- Whether full snapshots and incremental SSTable copies belong to the same dependency chain.
- Whether commitlogs are archived continuously without gaps and can be replayed in order.
- Whether schemas/keyspaces/tables, user-defined types, permissions, and replication configs are backed up separately.
- How TTLs, tombstones, write timestamps, counters/LWT, and replica states behave during restore.
- Loading data into a new topology with different token counts, replica counts, and partition distributions.

**Taking snapshots per node at uncoordinated times does not automatically create a cluster-wide transactional snapshot.** With RF > 1, different replicas can hold different states of the same partition during capture, especially under concurrent writes. Recovery requires a reconciliation/repair strategy and verified consistency criteria.

### 8.3. Logical Unload to CSV/JSON/CQL

Tools like `dsbulk unload`, `cqlsh COPY TO` (where appropriate), or a Java CQL program reading by partition can export data into CSV/JSON/records.

Example CQL query for exporting **one partition**:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer
WHERE customer_id = ?;
```

For large-scale logical exports, note:

1. CQL does not perform arbitrary full-cluster scans as efficiently as traditional row stores; token ranges, paging, partition distribution, and consistency levels must be engineered.
2. Ordinary `SELECT` queries do not create a keyspace-wide consistent snapshot during live writes.
3. CSV typically does not fully preserve `writetime`, remaining TTL, tombstones, collection/counter metadata, or update semantics.
4. Restoring via `INSERT` can generate new timestamps and alter conflict resolution or TTL compared to original data.
5. Schemas, secondary indexes, UDTs, and permissions usually need separate export/recreation.

A CSV containing values visible at unload time can suit reporting or selective data migration, but should not be treated as a **physical copy capable of restoring exact storage state**.

## 9. Neo4j: Native Backup/Dump vs. Graph Export

### 9.1. Native Database Backup

Neo4j provides administrative tools to take database-level backups and create dumps/archives for retention or migration. Online backup capability, command syntax, and cluster support depend on **Neo4j edition and version**; consult documentation matching the running environment.

Distinctions to make:

- **Native backup** protects database state using tool-supported formats and procedures; may leverage transaction logs/backup chains depending on version.
- **Database dump** from admin tools is a database-level archive, often used offline/without active transactions per tool requirements; it is **not** a CSV logical export.
- **Cypher/CSV export** expresses nodes, relationships, and properties for query/import reconstruction. This is the convenient logical option when transforming models or integrating data.

Do not confuse reopening a Neo4j archive with restoring the **entire DBMS**: database names, users, roles, privileges, constraints, indexes, configs, aliases, and components outside the database still need attention.

### 9.2. Limitations of Cypher/CSV Exports

A graph of `(:User)-[:BOUGHT]->(:Product)` can be exported as two node tables and one relationship table. To re-import accurately, unique business keys are needed to link relationships:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.userId IS UNIQUE;

CREATE CONSTRAINT product_id_unique IF NOT EXISTS
FOR (p:Product) REQUIRE p.productId IS UNIQUE;
```

Logical CSV example:

```text
users.csv:      userId,name
products.csv:   productId,title
bought.csv:     userId,productId,purchasedAt
```

When importing:

1. Create appropriate constraints/indexes beforehand or per a controlled import plan.
2. Import nodes with stable keys and check for duplicates.
3. Import relationships after endpoint nodes exist; verify relationships are not duplicated.
4. Preserve property types accurately—dates/times, points, arrays, and decimal representations per Neo4j data types.
5. Check node/relationship counts **by label/type and business key**, not just overall totals.
6. Test representative graph queries, including multi-hop paths.

A logical export does not preserve stable **Neo4j internal node IDs** across restore/import; Java applications must never use internal IDs as cross-environment business keys. If Cypher statements in an import script run repeatedly, duplicates can be created unless constraints and idempotency strategies are in place.

### 9.3. Graph Verification in Java Applications

With the Neo4j Java Driver, run verification queries **by application keys** post-restore/import rather than checking connectivity alone:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.AccessMode;

try (var session = driver.session(
        SessionConfig.builder()
            .withDefaultAccessMode(AccessMode.READ)
            .build())) {
    long total = session.run(
        "MATCH (p:Product) RETURN count(p) AS total"
    ).single().get("total").asLong();

    // Compare total against manifest for the exported database scope.
    System.out.println("Restored products: " + total);
}
```

Counts are only a preliminary check. Verify relationship integrity, constraints, and required business queries. In a cluster, verify read/write routing post-restore.

## 10. Selection Matrix Across the Four NoSQL Systems

| System | Physical/Native-Level Option | Logical Export | Decisive Limiting Factors |
|---|---|---|---|
| **MongoDB** | Storage snapshots and managed backup/PITR tools | `mongodump` (BSON), `mongoexport` (JSON/CSV) | Consistent capture under writes, shard/replica set scope, oplog, indexes/roles |
| **Redis** | RDB, AOF, and topology-aware managed backups | Key/type/value/TTL export or per-key `DUMP` | Multi-part AOF, full hash-slot coverage, TTLs, and data types |
| **Cassandra** | SSTable snapshots/backups, commitlog archiving | CQL/CSV/DSBulk | Per-node snapshots, replication/CL, TTL/tombstones, token ranges |
| **Neo4j** | Native backup or database dump/archive | Cypher/CSV, supported logical export tools | Edition/version, cluster support, relationships, constraints, and identity |

A common strategy uses **native/physical backups for disaster recovery** alongside **logical exports for data transformation/filtering**. However, conclusions only hold once test restores meet RPO/RTO and verify required consistency levels.

## 11. Role of Java: Selective Data Export and Reconciliation

Java drivers handle queries and writes, yet **do not replace native backup tools**. If the business needs a tenant-scoped document export, Java can produce a logical file; label it clearly as an **export**, never a full backup.

Example exporting MongoDB to **JSON Lines** using Extended JSON to preserve BSON types explicitly:

```java
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.ascending;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import org.bson.json.JsonMode;
import org.bson.json.JsonWriterSettings;

import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

// orders: an initialized MongoCollection<Document>.
// Exports only a business subset for data migration.
JsonWriterSettings jsonSettings = JsonWriterSettings.builder()
    .outputMode(JsonMode.EXTENDED)
    .build();

Path target = Path.of("orders-export.jsonl");
try (BufferedWriter writer =
         Files.newBufferedWriter(target, StandardCharsets.UTF_8);
     MongoCursor<Document> cursor =
         orders.find(eq("tenantId", "tenant-demo"))
             .sort(ascending("_id"))
             .batchSize(500)
             .iterator()) {

    while (cursor.hasNext()) {
        writer.write(cursor.next().toJson(jsonSettings));
        writer.newLine();
    }
}
```

Limitations of this example:

- A cursor iterating while writes occur **is not a snapshot**; it can export records from multiple points in time.
- The export contains only documents for one tenant; it excludes indexes, collection validators, permissions, cluster configs, and related collections.
- JSON Lines contains sensitive data if documents hold user details; apply encryption, ACLs, and retention controls.
- There is no checkpointing, checksum manifest, retry/resume, or completeness verification. For large datasets, design batching, memory bounds, timeouts, retries, and deduplicated resume points.
- Importing Extended JSON requires parsers handling types and schemas properly; it does not auto-import like an engine-native snapshot.
- File write success does not prove restorability; validate with independent import/query tests.

If Java must export multiple collections within one business scope, adopt an appropriate **snapshot/transaction strategy** and save a **manifest** containing scope, filters, time windows, row counts, and checksums. Recording only file creation time is insufficient to prove consistency.

### 11.1. Meaningful Post-Restore Reconciliation

Define a verification suite stronger than `PING`:

```text
assert database_connects()
assert required_schema_and_indexes_exist()
assert countByTenant("tenant-demo") == expected_count
assert noDuplicateBusinessKey("orderId")
assert representativeReadQueriesReturnExpectedResults()
assert canCreateAndReadIsolatedTestOrder()
assert graphRelationshipsHaveRequiredEndpoints()
assert consistencyAndTTLBehaviorMatchContract()
```

This is **pseudocode** for a verification plan. Actual assertions are implemented via each database's driver and tools inside an isolated recovery environment. Test writes must use test data and clean up safely.

## 12. Multi-Datastore Systems: Protecting Cross-Store Relationships

Suppose a Java flow does the following:

```mermaid
sequenceDiagram
    participant API as Java Order Service
    participant M as MongoDB
    participant R as Redis
    participant C as Cassandra
    participant N as Neo4j
    API->>M: Write origin order
    API->>C: Write status history / event
    API->>R: Update lookup cache
    API->>N: Update recommendation links
```

If MongoDB restores to 10:00, Cassandra to 10:05, Redis to 09:55, and Neo4j to 10:10, all four copies may be **individually valid** while their views disagree.

To decide properly:

1. Designate a **source of truth** per data category—for instance, MongoDB for orders, Cassandra for event history, and Redis/Neo4j as rebuildable read models.
2. Define a business recovery milestone using comparable **event IDs, transaction IDs, sequences, or watermarks** across stores where supported by architecture.
3. For derived data, consider **rebuilding/replaying** from the canonical source instead of restoring an unsynchronized snapshot.
4. Use outbox/CDC with controllable checkpoints and idempotency to reapply missing events.
5. Pass restored data through **validation and reconciliation** before reopening normal writes.
6. Document which data **cannot be guaranteed atomic** across multiple stores without an explicit cross-system protocol.

**There is no distributed transaction across NoSQL systems simply because they are invoked in one Java method.** The recovery plan must anticipate and handle cases where one write succeeded and the next never ran.

## 13. A Verifiable Backup and Restore Process

### 13.1. Before Backing Up

- Record database/cluster names, topology, edition/version, actual size, replication mechanism, and consistency policies.
- Define RPO/RTO per function and handling for derived data.
- Select native/physical or logical export tailored to the objective.
- Capture meaningful data markers: log positions, checkpoints, last event IDs, or tool-supported snapshot points.
- Prepare storage space, least-privilege access, encryption keys, retention, and backup locations outside the source failure domain.

### 13.2. Creating and Checking Artifacts

Every job should generate its own **manifest**:

```yaml
backupId: orders-20261129-0001
source:
  database: orders
  engine: mongodb
  version: "example-version"
  topology: replica-set
method: bson-logical-dump
scope:
  collections:
    - orders
    - order_events
startedAtUtc: "2026-11-29T00:00:00Z"
finishedAtUtc: "2026-11-29T00:04:00Z"
consistentPoint: "not-guaranteed-by-this-example"
artifact:
  file: orders.archive.gz
  checksumAlgorithm: sha256
  checksum: "<computed-at-backup-time>"
verification:
  restoreTest: pending
```

This manifest is **merely an example data structure**, not metadata automatically produced by `mongodump`, and `checksum` must be computed in the real deployment. Never write "transactionally consistent" into `consistentPoint` without a supporting mechanism.

After backup:

1. Confirm job completion and reasonable artifact size.
2. Compute checksums (and per-part checksums) and verify after transferring to another repository.
3. Verify manifest completeness and ensure no credentials/secrets leak into logs.
4. Retain multiple backup generations per retention policy; verify anti-tamper protections (immutable/object lock where supported).
5. Alert on delayed backups, abnormal sizes, log-chain gaps, or lack of recent successful test restores.

**Checksums only detect storage changes/corruption**, not business validity of the restored database.

### 13.3. Restoring in an Isolated Environment

1. Provision a blank environment matching version/edition and topology per database procedure.
2. Restore schemas/configs/roles in the right order under least privilege.
3. Restore data, replay logs/PITR if supported and required.
4. Rebuild indexes/constraints or verify existing metadata.
5. Run checksum, grouped count, uniqueness, TTL, and representative read/write tests.
6. Verify Java service connectivity, transactions/consistency, cache rebuilds, or event replay.
7. Measure elapsed time from start until **APIs meet SLOs**; that figure reflects empirical RTO.

Never overwrite production just to test a backup. Testing with an isolated database catches errors without disrupting live service.

### 13.4. During a Real Incident

Runbooks must specify the decision owner, write-freeze decision, blocking old clients, approved recovery point, DNS/connection-string cutover, rollback/rollforward plans, and criteria to open traffic. Recognize **application-level split-brain**: never let clients write to both the old cluster and the restored cluster without a reconciliation plan.

## 14. Common Limitations and How to Detect Them

| Mistake | Consequence | Check or Mitigation |
|---|---|---|
| Calling a logical export a full disaster-recovery backup | Missing schemas, indexes, permissions, logs, or partial data | Check scope/manifest, run full-app restore |
| Copying data directory while DB is writing | Files and journals out of sync | Use engine-supported snapshot/backup mechanisms |
| Backing up only one Redis Cluster node | Loss of keys in other hash slots | Verify slot coverage and cluster-wide artifact set |
| Running `nodetool snapshot` on a single Cassandra node | Insufficient data to restore the cluster | Plan across nodes/replicas/topology |
| Treating `neo4j-admin database dump` as portable CSV | Misunderstanding native archive format | Use CSV/Cypher when logical export is needed |
| Treating `mongodump` as a WiredTiger file copy | Wrong tooling/compatibility expectations | Distinguish BSON logical dumps from storage snapshots |
| Exporting CSV without TTL/timestamps/tombstones | Restore alters data semantics | Verify expirations and write history; pick an appropriate format |
| Failing to protect backups with encryption, IAM, and retention | Data breach or loss of recoverability during an attack | Independent repo, encryption, least privilege, immutable retention |
| Incomplete logs for PITR | Unable to recover to required timestamp | Verify log chains via restore rehearsals |
| Checking only "SUCCESS" backup job status | File exists yet cannot open or lacks data | Periodic restore drills and Java tests |
| Checking only `PING` after restore | Misses index/permission/consistency bugs | Test endpoints and business invariants |
| Restoring into a different topology without a plan | Mismatched shards, tokens/replicas, or routing | Analyze compatibility and test transitions |
| Restoring one store newer than the source of truth | Caches/graphs show state absent from origin | Rebuild/reconcile from canonical source and event sequences |

## 15. Choosing an Approach by Scenario

| Scenario | Approach to Evaluate First | Mandatory Verification |
|---|---|---|
| Multi-TB MongoDB needing short RTO | Native/managed snapshot + PITR if supported | Actual restore speed, shard consistency, oplog coverage |
| Export 10,000 documents for a partner | Logical BSON/JSON/CSV per contract schema | Data masking, BSON types, permissions, record reconciliation |
| Redis as a regenerable cache | Rebuild from canonical source, possibly without full backup | Cache warm-up duration and burst load |
| Redis holding critical business data | Properly configured RDB/AOF, topology-wide backup | Actual RPO, TTL, durability, cluster slots |
| Cassandra storing large write history | SSTable snapshots + log/incremental strategy | Schema, topology, replicas, PITR, and restore duration |
| Migrating a Cassandra dataset | Controlled logical unload/import | Partition ranges, paging, TTL/writetime, consistency |
| Need fast full Neo4j recovery | Native database backup/dump per edition/version | Graph structure, metadata, indexes, restore compatibility |
| Moving graph only to analytics | Logical Cypher/CSV | Node/relationship identity, constraints, property types |
| Multiple databases serving one workflow | Origin backups + event/rebuild reconciliation | Consistent app milestone, outbox/CDC, duplicate prevention |

Do not choose merely because "the file is small" or "the command runs fast." Calculate **full-lifecycle cost**: backup, storage transfer, retention, verification, restore, rebuild, downtime, and failure operations.

## 16. Practical Exercise: Designing a Strategy for Order Service

**Context:** a Java application uses MongoDB as the order source of truth, Redis for product caching, Cassandra for status-change events, and Neo4j for purchase relationship graphs. MongoDB stores orders with unique `orderId` and `createdAt`; each event has an immutable `eventId`.

Illustrative business requirements:

- Orders: RPO ≤ 5 minutes, RTO ≤ 45 minutes.
- Event history: zero loss of acknowledged events per dedicated policy.
- Redis cache and recommendation graph: rebuildable within 2 hours max.
- Never allow the same `orderId` to be restored as two separate orders.

### 16.1. Design

1. Identify sources of truth and recovery order: MongoDB, Cassandra event history, Redis cache, Neo4j graph.
2. Select native backups and logs for origin data; logical exports for selective dataset transfers when requested.
3. Author a manifest recording versions, topology, scope, timestamps, log/event markers, checksums, and restore tests.
4. Set backup schedules and retention meeting RPO; explain why periodic snapshots alone may fail a 5-minute goal.
5. Design Redis/Neo4j recovery from the source of truth and deduplicated event replay.
6. Define post-restore Java tests: order lookup by ID, uniqueness check, event ID check, test writes, and latency.

### 16.2. Experiment

Build a test environment with at least 100,000 orders, multiple statuses/events, and documents containing `Date`, `ObjectId`, and `Decimal128`. For each strategy:

1. Capture backup, record markers and checksums.
2. Write 10 new orders after snapshot, update statuses on 5 orders, and perform controlled deletes on 2 orders.
3. Restore into an isolated test cluster at a defined point.
4. Use Java APIs and direct queries to reconcile `orderId` sets, event IDs, statuses, and indexes/constraints.
5. Measure detection, prep, restore, index rebuild, and API reopening times; compute **actual** RPO/RTO.
6. For logical exports, document which aspects could not be restored (schemas/indexes/TTLs/logs/metadata) and add supplemental procedures if needed.

### 16.3. Analysis Questions

- Why does `mongoexport` containing all 100,000 rows not prove a full restore?
- If Redis uses multi-part AOF, does backing up only the base AOF file preserve the latest writes?
- Why do Cassandra snapshots from two replicas at different times fail to guarantee a cluster-wide transactional cut?
- If a Neo4j graph is rebuilt, do changing internal IDs break links from Java? What key design avoids this bug?
- When MongoDB restores to 10:00 while Cassandra holds events up to 10:02, how do you reconcile without applying the same event twice?
- If a backup job reports SUCCESS yet restoring takes 3 hours against a 45-minute RTO, does the strategy meet requirements?

**Acceptance criteria:** runbook, manifest, backup artifacts, isolated restore environment, reconciliation results, and measured RPO/RTO metrics. Choosing physical/native vs. logical must be justified by the ability to restore **accurate data on time**, not by tool names.

## 17. Pre-Production Checklist

- [ ] Disaster recovery objectives distinguished from export/migration.
- [ ] RPO, RTO, and data scope confirmed per function.
- [ ] Consistency behavior during concurrent-write backups accurately documented.
- [ ] Replication, topology, shards/slots/partitions, and required metadata evaluated.
- [ ] Dedicated plans exist for schemas, indexes, constraints, users/roles, TTLs, and transaction logs.
- [ ] Database/edition/driver versions and backup formats compatible with restore targets.
- [ ] Backups stored outside the failure domain, encrypted, access-controlled, and retained per policy.
- [ ] Checksums/manifests in place, with alerts for job failures or log-chain gaps.
- [ ] Restore, cutover, and split-brain prevention runbooks prepared.
- [ ] Periodic restore drills executed in isolated environments with recorded results.
- [ ] Business IDs, relationships, special data types, and Java APIs verified.
- [ ] Recovery duration measured until endpoints truly fulfill their contract.
- [ ] Derived data (caches, graphs/read models) have clear rebuild/reconciliation workflows.
- [ ] No consistent snapshot or PITR claims made without verified evidence.

## 18. Key Takeaways

**Physical/native backups** generally excel at bringing large databases back online using native storage structures; **logical exports** excel at filtering, transforming, or migrating schema-level data. Both can fail if consistency, logs, metadata, topology, or compatibility are neglected.

For Java applications using MongoDB, Redis, Cassandra, and Neo4j, build your plan around **RPO/RTO, sources of truth, and business invariants**, then prove it with real restores in an isolated environment. Only then do backup files deliver verifiable recovery value.
