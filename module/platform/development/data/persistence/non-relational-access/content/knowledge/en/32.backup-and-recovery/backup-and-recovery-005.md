# Restoring Data Together with Configs, Indexes, and Essential Metadata

> **Chapter: Backup and Recovery.** This lesson guides restoring a Java NoSQL service in the sense of **restoring correct serviceability**, covering data, structures, indexes, connection configurations, identities/permissions, and synchronization state. Content is scoped to the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, where Java applications access MongoDB, Redis, Cassandra, and Neo4j across document, key-value, wide-column, and graph models.

A database may start cleanly after loading a backup while the application still returns wrong results, runs slowly, lacks permissions, or fails on new writes. For instance, loading MongoDB documents without indexes suddenly causes the order-listing API to scan the whole collection; restoring Cassandra data without `CREATE TYPE` or the proper replication strategy breaks the driver; loading a Neo4j graph without constraints introduces duplicate nodes; or restoring a Redis RDB without TTL configs and ACLs alters login session behavior.

This lesson builds a verifiable **recovery package** and restoration process. Illustrative commands must be adapted to **product version, deployment model, and distribution capabilities**; always rehearse in a separate environment before touching operational data.

## 1. "Restored" Must Be Defined by Contract

Consider a Java order management application:

- **MongoDB:** holds order states and customer documents; queried by `tenantId, customerId, createdAt`.
- **Redis:** caches order lists, sessions, and certain counters; has TTLs.
- **Cassandra:** records transaction events by partition key; read with configured consistency levels.
- **Neo4j:** models customer, order, and partner relationships; queried for paths using Cypher.
- **Java application:** uses drivers, pools, URIs/TLS, DTO mappings, partition keys, read/write concerns, retry policies, and schema versions.

Suppose MongoDB data snapshots are intact, yet the restarted service uses a URI pointing to another tenant. The backup itself is intact; **operational output is wrong**. Or all data is restored, yet a Neo4j projection is rebuilt from an old event stream and overwrites a newer version. This is a post-recovery synchronization bug, not a file-loading error.

A recovery passes **PASS** only when all of the following hold simultaneously:

1. **Correct recovery point:** records match the committed timestamp/data-freshness threshold; never infer cross-store consistency from a single store's snapshot.
2. **Full read and write capability:** Java drivers connect to the right endpoints, authenticate, run core queries, and can write/read back within permitted test scopes.
3. **Correct data model:** schemas, data types, keyspaces/collections/labels, indexes, constraints, TTLs, permissions, and required configs are in place.
4. **Non-functional conditions met:** critical queries satisfy measurable SLOs; availability, security, logging/monitoring, and fallback paths work.
5. **No post-restore corruption:** consumers, caches, retries, batch jobs, outbox/CDC, event offsets, and user actions resume safely.

### RPO, RTO, and Consistency Scope

| Metric | Meaning | Key Pre-Restore Question |
|---|---|---|
| **RPO – Recovery Point Objective** | Maximum acceptable data loss measured in time | Can we afford losing acknowledged writes from the 5 minutes before the incident? |
| **RTO – Recovery Time Objective** | Maximum time until the service **serves correctly** again | Does this account for loading indexes, running replays, verification, and traffic cutover? |
| **Actual recovery point** | Data point that the backup and logs can genuinely restore | Is it snapshot T0, or T0 plus oplog/commitlog up to T1? |
| **Consistency boundary** | Components captured consistently relative to one another | MongoDB replica set, Cassandra keyspace, or multiple stores/projections? |
| **Acceptance criteria** | Business and technical conditions to open traffic | Are order counts, balances, tenant isolation, queries, and permissions accurate? |

**Calculation example:** if RPO is set to 5 minutes and the last valid backup is at 10:00, an incident at 10:04 requires verifying whether the actual recovery point stays within RPO; if the incident hits at 10:12 with no supplemental logs, the 10:00 backup violates RPO. RTO is not just how long the backup tool runs: schema/index rebuilds, app startup, checks, replay, and cutover all consume time.

Across multiple NoSQL stores, RPO must generally be stated per **authoritative write source** and each derived data stream. Caches can rebuild from source; graph projections can replay events; however, origin transactional data cannot be deemed rebuildable if no independent source exists.

## 2. What Does a Recovery Package Include?

Good backups require two kinds of assets: **data payload** and **the knowledge to interpret/serve that data**. A single RDB, SSTable, archive, or dump file is only part of the package.

| Component | Examples to Protect/Record | What Happens If Missing? |
|---|---|---|
| Data | Documents, keys/values, SSTables, nodes/relationships, external blobs if any | Missing business entities |
| Recovery logs | MongoDB oplog/PITR, Cassandra commitlog archive, Redis AOF, events/outbox | Cannot recover to target point; risk of lost writes |
| Schemas/definitions | Collection validators, CQL DDL/UDT, Cypher schemas, serializers | Driver errors or misparsed data |
| Indexes & constraints | Compound/TTL/unique indexes, SAI/secondary indexes, Neo4j indexes/constraints | Slow queries, duplicate data, broken TTLs |
| Topology/replication | Replica set/shard mappings, Redis Cluster slots, Cassandra RF/DC, Neo4j topology | Wrong routing, altered consistency or availability |
| Access config | Hosts, ports, databases/keyspaces, TLS, driver protocol, timeouts, pools, consistency | App fails to start or reads the wrong path |
| Identities/permissions | DB accounts, roles, ACLs, tenant policies, service identities | Auth failures or overly broad access |
| Cryptography/key material | KMS references, encryption keys, cert chains, and provisioning workflows | Cannot decrypt backups/data or broken TLS channels |
| Control data | Schema migration versions, CDC resume tokens/offsets, outbox sequences, consumer checkpoints | Missing, duplicate, or out-of-order replay |
| Peripherals | File/object storage paths, plugins/extensions, schedulers, external connector configs | Records restored yet linked assets missing |
| Evidence | Timestamps, checksums, sizes, tool/DB versions, latest verification tests | Unable to tell which copy is trustworthy |

Secrets such as DB passwords, private keys, or access tokens **must not be stored plaintext in manifests**. Store references to a secrets manager/KMS and ensure restorers have timely provisioning rights. Backups typically contain sensitive data: enforce encryption, read access controls, retention, and secure deletion per policy.

### Example Manifest for a Backup Run

```yaml
backup_id: orders-recovery-2026-11-29-1000
created_at_utc: "2026-11-29T10:00:00Z"
recovery_target_utc: "2026-11-29T09:59:50Z"
environment: production
application_release: "orders-service:3.8.2"
schema_migration_version: "V142"
consistency_note: "MongoDB source backed up at T0; projections follow separate offsets"
stores:
  mongodb:
    engine_version: "recorded-by-automation"
    artifact: "mongo/orders.archive.gz"
    checksum_sha256: "<sha256-placeholder>"
    metadata: "mongo/indexes-and-options.json"
    recovery_logs: "mongo/oplog-range-manifest.json"
  redis:
    artifact: "redis/persistence-bundle"
    persistence_mode: "aof-and-or-rdb-as-configured"
    key_policy: "cache-rebuildable; sessions-follow-expiration-policy"
  cassandra:
    artifact: "cassandra/snapshot-manifest.json"
    schema: "cassandra/schema.cql"
    topology: "cassandra/topology.json"
  neo4j:
    artifact: "neo4j/database-backup-manifest.json"
    database: "ordersgraph"
    schema: "neo4j/schema.cypher"
cross_store:
  outbox_last_committed_sequence: 1823104
  projection_offsets: "streams/consumer-offsets.json"
security:
  encryption_key_ref: "kms://reference-not-secret"
checks:
  integrity_report: "validation/checksums.json"
  previous_restore_drill: "2026-11-15"
```

This is an **example custom manifest designed by operations**, not a universal backup format understood by all engines. Verify that referenced files actually exist, compute checksums over exact artifacts, and gather log/offset references consistently before use. When a manifest states `recovery_target_utc`, prove that tools and log sources can bring data to that timestamp; never simply edit the timestamp in YAML.

A production manifest should capture artifact version IDs, sizes, SHA-256 digests, storage locations, checksum verification status, start/finish times, tool versions, target compatibility, full/incremental type, retention, encryption algorithm/key reference, and creator identity/process. Manifest signatures, if used, detect tampering, whereas checksums alone only verify integrity against a trusted reference digest.

## 3. Dependencies Among Data, Schemas, Indexes, and Configs

There is no identical restore order for every store. Cassandra requires matching schemas before loading SSTables, whereas Neo4j or MongoDB backups/dumps may already embed partial schemas/indexes; indexes may need rebuilding after import. Always verify against the exact restore procedure.

```mermaid
flowchart TD
    A["Identify backup set and recovery point"] --> B["Verify checksums, versions, related logs"]
    B --> C["Provision isolated target: DNS, TLS, secrets, topology"]
    C --> D["Prepare schemas/configs per engine"]
    D --> E["Restore data and logs to recovery point"]
    E --> F["Reconcile indexes, constraints, TTLs, roles, metadata"]
    F --> G["Verify correctness and performance via Java drivers"]
    G --> H["Sync outbox, CDC, projections, caches"]
    H --> I["Verify business logic, permissions, and latency"]
    I --> J{"Meets acceptance criteria?"}
    J -- "No" --> K["Stay isolated, investigate, re-run validation"]
    K --> F
    J -- "Yes" --> L["Controlled traffic cutover, monitor"]
```

### 3.1. Preparing the Destination

- **Isolate from production:** staging/restore environments must never share write DNS, consumer groups, email webhooks, schedulers, or production write permissions; prevent restored jobs from writing back into live data.
- **Versions:** record DB versions, dump/restore tools, Java drivers, schema migrations, extensions, and OS versions. Pick only vendor-supported restore versions; never load physical files blindly into a different engine version.
- **Topology:** configure matching cluster nodes, disks, ports, replication factors, shards/partitions, zones/DCs, and storage paths; confirm disk space covers data, temp files, and index rebuilds.
- **Access:** configure secrets manager/KMS, TLS certificates, firewall/network rules, and least-privilege service accounts. Avoid copying production passwords into test environments.
- **Recovery point:** verify the exact snapshot, continuous logs, and accompanying metadata; check checksums and storage health before loading.

Do not automatically execute application schema migrations immediately after restore: a newer migration can transform data before reconciliation finishes. You may need to deploy the matching application version first, verify state, and upgrade schemas under a separate plan.

### 3.2. Defining "Indexes Restored"

An index having a **name** does not mean it serves queries properly:

1. Correct definition: fields/properties, ASC/DESC order, unique, TTL, partial/sparse/collation, text/fulltext/vector, locale, and supported version.
2. Ready state: build completed, error-free, not marked unusable by query planners.
3. Query contract: `EXPLAIN`/`PROFILE` on critical queries uses reasonable access paths on representative data.
4. Side effects: unique constraints do not skip duplicates; TTL matches policy; indexes consume resources and affect write throughput.
5. Metadata/schema versions match Java code, including ID types, timestamps, timezones, and serializers.

A system whose data restored cleanly yet lost its TTL index can keep expired sessions alive longer than expected; if the application relies solely on background deletion to enforce validity, this becomes a business bug. Keep application-level expiration checks independent when engines clean up asynchronously.

## 4. MongoDB Recovery Practices

### 4.1. Minimum Information to Carry Over

For MongoDB, record collections and BSON data, collection options/validators, index definitions, collations, views, TTL policies, required users/roles, FCV/version, replica set/sharding configs, read/write concerns/read preferences, TLS, and key-management details if encrypted. Java queries require exact URIs/databases/collections, codecs/POJO mappings, and `ObjectId`/Date/Decimal128 types.

`mongodump` paired with `mongorestore` works well for **logical backups**, yet does not replace full cluster backups, configuration files, full auth/secret data, or unified restore procedures for sharded deployments. Chosen backup scope determines which metadata carries over. Consistent points or PITR require topology-appropriate backup and log procedures; for sharded deployments, a simple dump does not promise a cluster-wide consistent snapshot.

### 4.2. Example Logical Dump and Restore in an Isolated Environment

```bash
# Illustrative example; URI supplied via environment secret mechanism.
mongodump \
  --uri="$SOURCE_MONGO_URI" \
  --db=ordersdb \
  --archive=ordersdb.archive.gz \
  --gzip

# Load dump into a compatible, empty recovery cluster.
mongorestore \
  --uri="$RESTORE_MONGO_URI" \
  --archive=ordersdb.archive.gz \
  --gzip \
  --nsInclude="ordersdb.*"
```

These commands do not replay oplogs to arbitrary points and **do not guarantee** cross-collection consistency under concurrent writes. When a consistent point is needed, use appropriate backup mechanisms like coordinated snapshots plus logs/PITR where supported. Never use `--drop` on a database holding data you need to preserve; overwrites require a runbook and verified target identity.

MongoDB Database Tools typically store index metadata inside dumps and restore indexes when scope allows; still verify each index definition post-restore, especially version-specific indexes. Deployment users/roles, TLS, `mongod` configs, decryption keys, and sharding require separate infrastructure inventory and restoration procedures.

### 4.3. Immediate Post-Restore Reconciliation

```javascript
// mongosh, against the newly restored cluster and test data.
db.getSiblingDB("ordersdb").orders.getIndexes();

db.getSiblingDB("ordersdb").orders
  .find({ tenantId: "T7", customerId: "C42", deleted: false })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
```

Verify all **business-identifying indexes** such as unique `(tenantId, orderId)`, compound indexes serving `tenantId/customerId/createdAt`, session TTL indexes, collations, and collection validators. Compare counts by tenant/status, meaningful monetary sums, boundary records near backup time, and schema versions. Counting entire collections can be expensive; use per-partition digests, batched reconciliation, and structured sampling on large datasets.

**Tricky point:** if the snapshot was taken at T0 while application events/outbox stand at T1, an old projection may replay out-of-order data. Establish the source of truth and replay boundary, and block consumers from writing to the restored target until offsets are reconciled.

## 5. Redis Recovery Practices

### 5.1. Is Redis Used for Cache or Long-Lived Valuable Data?

Procedures differ entirely depending on what Redis holds:

- **Regenerable cache:** you can clear the cache and warm it from the canonical source; restore **cache config**, key namespaces, TTLs, eviction policies, serializers, topology, and invalidation mechanics. Restoring every stale key is unnecessary.
- **Sessions, counters, queues, or state needing preservation:** define RPO per data class, persistence mode (RDB, AOF, or both), checkpoints, replay semantics, and loss/duplication risks.
- **Redis Cluster/Sentinel:** topology, slot assignments, failover, and endpoints used by the Java app must be restored or reconfigured accurately. One node's RDB does not automatically represent the whole cluster.

Choosing not to restore a cache is a decision based on **regenerability and load impact**. If all instances miss simultaneously, the origin database can face a stampede; implement throttled warm-ups, rate limiting, and monitoring. For sessions/tasks, skipping data can drop user state or workflows.

### 5.2. Required Persistence Data and Configuration

| Item | What to Confirm |
|---|---|
| RDB | Point-in-time snapshot file compatible with version; data located on target nodes |
| AOF | All related AOF/manifest files in Redis versions supporting multi-part AOF; log continuity and rewrites |
| TTL | Expiry may be stored as absolute timestamps; data already past expiration upon restore may be gone |
| Redis config | `appendonly`, `save`, `dir`, `appenddirname`, `maxmemory`, `maxmemory-policy`, ACLs, persistence fsync, database count |
| Cluster/Sentinel | Nodes, slots, failover, and proper client discovery |
| Java client | URI/TLS, auth, `StringCodec`/serializers, key prefixes, timeouts, topology refresh, pools, and retries |
| Policy | Cache invalidation, business TTLs, warm-up rules, access permissions, and logging |

Example checking persistence status before capturing artifacts:

```text
INFO persistence
INFO replication
CONFIG GET appendonly
CONFIG GET save
CONFIG GET maxmemory-policy
```

Certain commands/configs may be disabled or hidden in managed Redis services; use provider APIs/backups in those cases. Store approved configuration definitions and secrets-manager references—never print raw ACLs or passwords into CI logs.

Redis can deliver an RDB snapshot via client tooling in authorized environments:

```bash
# Illustrative RDB capture for archival; verify consistency and topology separately.
redis-cli -h "$REDIS_HOST" -p "$REDIS_PORT" --rdb redis-snapshot.rdb
```

**Do not treat this snippet as a complete cluster backup.** Restoring RDB/AOF files requires placing persistence files and configs where Redis reads them on startup, normally with the target node stopped and following version-specific operational steps; a system with AOF enabled may prioritize AOF over RDB on startup. With newer Redis multi-part AOF, keep the **entire file set and manifest**, not a single arbitrary file. Managed Redis usually requires native restore features and restricts direct file access.

### 5.3. Post-Restore Verification

- `GET`, `HGETALL`, and primary key types read properly (where keys are expected to exist).
- `TTL`/`PTTL` match policy; keys already due at restore time may have expired and disappeared, which can be expected behavior.
- Java serializers deserialize old data; if serializers or schemas changed, ensure migrations/backward compatibility exist.
- Cache keys carry required tenant, version, and filter segments; test data cannot cross tenant boundaries.
- If using streams/queues, verify consumer groups, pending entries, checkpoints, and idempotency per backup design.
- `INFO persistence` and post-restore health show zero storage errors; eviction/latency/pools stay within bounds.

Restoring a cache **older** than the origin database can reintroduce stale reads. If caches are rebuildable, consider isolating and clearing the old cache namespace before opening traffic, then warming from the verified source. If Redis holds sessions/tokens, never automatically "extend" TTLs starting from restore time, as that can resurrect expired sessions.

## 6. Cassandra Recovery Practices

### 6.1. SSTable Snapshots Exclude Crucial Structures

Cassandra stores data as SSTables; `nodetool snapshot` snapshots selected data files on a node. Snapshots must be gathered across **relevant nodes** per backup strategy; never treat one node or partition as the entire cluster. Snapshot management must accompany:

- CQL schemas: `CREATE KEYSPACE`, per-datacenter replication strategy/factors, `CREATE TABLE`, primary keys/clustering orders, `CREATE TYPE`, indexes, and materialized views if used.
- Nodes/topology: node/DC/rack lists, partitioner, token ranges, snitch, seeds, and security/provisioning configs.
- Version rules, compaction, compression, TTLs, `gc_grace_seconds`, access patterns, and read/write consistency levels.
- Commitlog archives, incremental SSTable backups, and manifests for PITR if supported by deployment procedures; a T0 snapshot alone cannot reconstruct writes up to T1.
- Service accounts, roles, TLS, Java driver keyspaces, prepared statements, `local-datacenter`, retries/paging/timeouts.

Example capturing schema and requesting a tagged snapshot:

```bash
# CQL schema must be saved and verified separately.
cqlsh -e "DESCRIBE KEYSPACE ordersks;"

# Execute across nodes matching the chosen backup scope.
nodetool snapshot -t recovery-20261129 ordersks
```

When restoring into a new cluster, create **compatible schemas first**, stream/load SSTables via supported tools (e.g., `sstableloader` where appropriate), rebuild/verify indexes, run topology-appropriate repairs, and manage compaction. **Never** simply copy SSTable files to an arbitrary node and expect partitions/keyspaces to route properly.

### 6.2. Common Traps with TTLs and Tombstones

Cassandra TTL does not preserve the remaining seconds starting from restore time. Expiration ties to write-time metadata; a 24-hour TTL value in a 30-hour-old snapshot may **already be expired** upon restore. Loading snapshot data must not grant fresh TTLs, or business semantics break.

Handle tombstones and replicas with distinct histories carefully: restoring an old backup and mixing it with live node data can resurrect deleted records or cause timestamp conflicts. Decide explicitly whether you are restoring an **entire cluster to a recovery point** or replacing **one failed node** in an active cluster; these two scenarios do not share the same procedure.

### 6.3. Verification from CQL to Java

```sql
SELECT order_id, status, writetime(status), ttl(status)
FROM orders_by_customer
WHERE tenant_id = 'T7' AND customer_id = 'C42'
LIMIT 20;
```

This query is valid only if `tenant_id` and `customer_id` cover the **entire partition key** of the deployed table; adjust examples to your schema. `WRITETIME` and `TTL` have constraints on certain data types/columns, so apply them to suitable columns and interpret expired columns carefully.

Verification includes real partition-key reads, row counts and critical fields at snapshot time, testing `LOCAL_QUORUM`/`LOCAL_ONE` per app config, and testing large partitions plus deleted/TTL partitions. Confirm schema agreement, ring/node status, test write latency, errors/timeouts, and performance during active compaction. Passing queries at a weaker CL does not prove production consistency contracts are met.

## 7. Neo4j Recovery Practices

A graph can hold every node and relationship yet break the application if uniqueness constraints, lookup indexes, routing configs, permissions, or procedure plugins are missing. Neo4j recovery must preserve:

- Database backup/dump matching exact name/version/edition and recovery point.
- Nodes, relationships, labels, properties, schema indexes (including full-text/vector if used and supported), and constraints.
- Database names, topology, transaction log/backup configs, plugins/APOC if queries rely on plugin procedures.
- Users, roles, privileges, and auth info in the **system database** or external identity provider, restored per distribution capabilities.
- Java driver `neo4j://` URI or proper routing config, database name, access mode, TLS, and bookmarks/causal consistency per read/write flow.

`neo4j-admin database dump/load` and `backup/restore` command forms vary by major version/edition and have online/offline preconditions. Before running, inspect `neo4j-admin database ... --help` on the exact deployed version, check cloud/managed support, and pick the matching runbook. Never load an archive directly into a live production database accepting application writes.

Example command **for reference on Neo4j 5.x in an isolated environment**:

```bash
# Certain modes require the source database to be offline.
neo4j-admin database dump ordersgraph --to-path=/backups/neo4j

# Used when restoring into a target database under tool-supported conditions.
neo4j-admin database load ordersgraph --from-path=/backups/neo4j
```

Verify backup scope and ensure the `system` database/roles/privileges follow a dedicated plan. If indexes were omitted or are unusable post-load, recreate exact definitions and wait for index population to finish before running acceptance tests.

Structural verification queries:

```cypher
SHOW INDEXES;
SHOW CONSTRAINTS;

MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
RETURN o.id, o.status
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
```

Run `SHOW INDEXES`/`SHOW CONSTRAINTS` with appropriate permissions. Also run `EXPLAIN`/`PROFILE` only on read queries in a safe environment to compare access paths, DB hits, and relationship expansion. If the graph rebuilds from events, guard versions and apply order; a graph with matching node counts yet inverted edges or wrong tenants is a failed recovery.

## 8. Multi-Store Recovery: One Data Point and Multiple Derived States

Services often span stores with **no global ACID transaction** across MongoDB, Redis, Cassandra, Neo4j, and an event broker. Taking individual snapshots at different times can produce inconsistent state.

Suppose `OrderConfirmed(version=8)` wrote to MongoDB and outbox at T0, Redis cache stands at version 7, Cassandra event history has not recorded version 8, and Neo4j projection is at version 6. Post-restore, enabling all consumers immediately could let a delayed version 7 event overwrite version 8.

```mermaid
sequenceDiagram
    participant W as Java writer
    participant M as MongoDB / source
    participant E as Outbox / event stream
    participant R as Redis cache
    participant C as Cassandra events
    participant N as Neo4j projection
    W->>M: Commit Order v8 + outbox
    M-->>W: ACK
    M->>E: Publish event v8
    E-->>R: Invalidate/rebuild cache
    E-->>C: Apply event (idempotent)
    E-->>N: Apply graph update (version aware)
    Note over M,N: Store snapshots may differ in timestamp
```

### Two Recovery Strategies

**A. Multi-component consistent recovery via coordinated cuts**

When architecture allows, pause or gate writes/consumers to establish a logical cut; ensure events/outbox are drained or checkpointed, and capture backups per store alongside matching offsets. Use the runbook to define restore points and resume steps. This is a system-level coordinated procedure; **individual snapshots alone do not prove** global consistency.

**B. Restore the canonical source, then rebuild derived layers**

If MongoDB is the source of truth for orders, restore MongoDB to a valid point, regenerate Redis caches, and rebuild/replay Cassandra/Neo4j projections from event streams or source backfills with idempotency, version guards, and snapshot boundaries. This works well when derived layers do not hold irreplaceable history, yet **does not apply** if Cassandra or Neo4j holds unique authoritative data.

Document explicit design choices per table/collection/cache:

| Data | Source of Truth? | Rebuildable? | Post-Restore Action |
|---|---|---|---|
| MongoDB `orders` | Example: yes | No if unbacked writes were lost | Restore + PITR if available |
| Redis `orders:list` | No, if cache | Yes | Clear old namespace, controlled warm-up |
| Redis sessions | Depends on design | Usually not completely | Restore / force re-auth per policy |
| Cassandra `payment_events` | Possibly yes | Only if another durable source log exists | Full restore and reconciliation |
| Neo4j `Customer-PLACED-Order` | Example: projection | Yes if source is complete | Rebuild/replay and compare versions |

**Guarding replay boundaries:** checkpoints and offsets in the manifest must match restored data; never pick an offset newer than the snapshot and skip missing events. When replaying old events, consumers must be idempotent and never regress versions. For deletes, use tombstones/versioning to prevent resurrecting deleted records.

### TTLs When Restoring Much Later

If a 30-minute TTL cache/session backed up at 09:00 is restored at 12:00, having it expire immediately is usually **correct**. Never bump TTLs to grant every session a fresh 30 minutes unless product policy permits and security impact has been reviewed. Likewise, MongoDB's TTL monitor can delete expired documents post-restore; Cassandra may omit expired cells even while present in SSTables.

During recovery drills, checks claiming "record counts must match the snapshot identically" must intentionally exclude records expected to expire under TTL rules. Otherwise, reports mistake expected expiration for data loss.

## 9. Java Application Configuration Is Also Part of the Problem

A driver merely proves host reachability; the application must **read and write accurate data** under approved consistency policies.

| Java Component | What to Restore/Reconcile | Common Risk |
|---|---|---|
| MongoDB Java Driver / Spring Data | URI, DB, `authSource`, codecs, collections, read/write concerns, read preference, sessions, timeouts | Writing to wrong DB; reading stale secondaries; type mapping errors |
| Lettuce / Jedis | Endpoint/cluster, SSL, ACLs, DB index (if used), serializers, key prefixes, topology refresh | Wrong cache namespace; deserialization failures |
| Cassandra Java Driver | Contact points, local datacenter, keyspace, CL, profiles, paging, request timeouts, routing | Reading/writing wrong DC, CL, or partitions |
| Neo4j Java Driver | URI/routing, database, credentials, bookmarks/causal consistency, access mode, fetch size, transaction timeout | Querying wrong database/replica or seeing stale state |
| Entire service | Environment variables, app release, migration flags, KMS key references, feature flags, job schedulers | Unintended migrations, duplicate consumers, TLS errors, wrong permissions |

**Illustrative application YAML configuration (not a universal standard across frameworks):**

```yaml
recovery:
  restore_id: orders-recovery-2026-11-29-1000
  writes_enabled: false
  consumers_enabled: false
  replay_from_checkpoint: "validated-manifest-offset"
  smoke_test_tenant: "__restore_test__"
stores:
  mongodb:
    database: ordersdb
    read_preference: primary
    required_index: "tenant_1_customer_1_createdAt_-1"
  redis:
    key_prefix: "orders:v3:"
    cache_mode: "rebuild-after-restore"
  cassandra:
    keyspace: ordersks
    local_datacenter: dc1
    default_consistency: LOCAL_QUORUM
  neo4j:
    database: ordersgraph
    routing: enabled
security:
  secret_reference: "secret-manager://orders/restore"
```

This sample config demonstrates governance intent; fields like `read_preference`, `default_consistency`, and `writes_enabled` only take effect if application code/adapters read and enforce them. Do not expect dropping this YAML into Spring Boot or a driver to alter behavior automatically. Never hardcode secrets in files.

### 9.1. Verifying Post-Restore Data Reads Through Java Adapters

Below is a JUnit 5 template testing **semantics** at the repository layer. `OrderReadPort` and `RestoredConfigReadPort` are application interfaces requiring real adapters for MongoDB/Cassandra/Neo4j/Redis; this test does not replace physical index or topology checks.

```java
import org.junit.jupiter.api.Test;
import java.util.List;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;

record RestoredOrder(
    String id, String tenantId, long version,
    String status, long amountInCents
) {}

interface OrderReadPort {
    Optional<RestoredOrder> find(String tenantId, String orderId);
    List<RestoredOrder> recent(String tenantId, String customerId, int limit);
}

interface RestoredConfigReadPort {
    boolean requiredIndexesReady();
    boolean schemaVersionMatches(String version);
    boolean credentialsHaveExpectedScope();
}

class RestoreSmokeTest {
    private final OrderReadPort orders = acquireOrderReadPort();
    private final RestoredConfigReadPort config = acquireConfigReadPort();

    @Test
    void restoredStateMeetsMinimumContract() {
        assertAll(
            () -> assertTrue(config.schemaVersionMatches("V142")),
            () -> assertTrue(config.requiredIndexesReady()),
            () -> assertTrue(config.credentialsHaveExpectedScope()),
            () -> {
                RestoredOrder order = orders.find("T7", "O21").orElseThrow();
                assertEquals("T7", order.tenantId());
                assertTrue(order.version() >= 8);
                assertEquals("CONFIRMED", order.status());
                assertEquals(125_000L, order.amountInCents());
            },
            () -> {
                List<RestoredOrder> page = orders.recent("T7", "C42", 20);
                assertTrue(page.size() <= 20);
                assertTrue(page.stream()
                    .allMatch(o -> "T7".equals(o.tenantId())));
            }
        );
    }

    private static OrderReadPort acquireOrderReadPort() {
        throw new UnsupportedOperationException("Implement test adapter");
    }
    private static RestoredConfigReadPort acquireConfigReadPort() {
        throw new UnsupportedOperationException("Implement test adapter");
    }
}
```

This template is a **skeleton requiring dependency wiring**; it intentionally will not run until `acquire...Port()` methods are wired to the recovery environment. Fixture `T7/O21` and monetary amounts are also illustrative; in practice use generated synthetic datasets or approved verification fixtures. Avoid testing recoveries using real personal data in CI.

For real restores, add smoke tests authorized to **write strictly within a test tenant** to verify create-read-update-delete, rollback, and retry errors. Run write tests only after freezing reconciliation snapshots and strictly within an isolated scope; if data must remain untouched for audit, do not write outside defined boundaries.

### 9.2. Verifying Eventual Consistency After Replay

When restoring projections via events, calling `ping()` on Neo4j/Redis/Cassandra is insufficient. Wait for the expected version to appear on the eventual read path within a finite timeout:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;

await("projection catches up after recovery")
    .pollInterval(Duration.ofMillis(200))
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        RestoredOrder o = projectionPort.find("T7", "O21").orElseThrow();
        assertTrue(o.version() >= 8);
        assertEquals("CONFIRMED", o.status());
    });
```

`projectionPort` is an integration-test adapter; 10 seconds is merely an **example budget** to replace with actual recovery SLOs. Driver request timeouts should be shorter than the outer wait deadline. Log/trace correlation IDs, expected versions/offsets, last observed versions, and latencies; never blindly retry authentication or schema errors until the test times out without a clear cause.

## 10. Layered Verification: Integrity, Business, Performance, Operations

### 10.1. Artifact Layer – Before Touching Data

- All files present, reasonable versions and sizes, checksums match trusted digests.
- Recovery point and incremental/log chains continuous with no gaps outside RPO.
- Decryption access confirmed, sufficient disk space for restore and temp files, matching tool versions.
- Topology, networking, TLS, and account/KMS references verified.
- Rollback/cutover plan and write restrictions approved in the runbook.

### 10.2. Data Layer – After Loading

- Reconcile collections/tables/databases, counts and digests per tenant/bucket, and boundary records before/after the cut.
- Compare business states: confirmed orders, payment events, soft-delete states; verify monetary totals without imprecise floating-point types.
- Check uniqueness and application-level foreign/reference integrity where NoSQL does not enforce them automatically.
- Verify TTL behavior: expired documents, expired Redis keys, Cassandra cells, and graph cleanup act properly.
- For encrypted payloads, verify decryption works with compatible keys/codecs; do not rely solely on document counts.

### 10.3. Query Layer – Indexes, Constraints, and Skewed Data

Test with both small and very large tenants to catch missing indexes or hot partitions. Example verification targets:

| Query Pattern | Evidence to Collect | Failure Signs |
|---|---|---|
| MongoDB filter/sort/limit 20 orders | Index definitions; explain: keys/docs examined, stages, and latency | Large scans, slow sorts, missing compound index |
| Redis session/cache | `TYPE`, `GET`/hash, `TTL`, policies, and cache hits | Erroneously extended TTLs, wrong key prefix, codec errors |
| Cassandra partition reads | Schema/CL, TTLs, tracing/latency on large partitions | Query violating key rules, timeouts, excessive tombstones |
| Neo4j relationship traversal | Constraints, index states, read `EXPLAIN`/`PROFILE`, DB hits | Broad graph scans, missing uniqueness |
| Event projections | Offsets, versions/sequences, DLQ, lag, idempotency | Dropped events, regressed versions, duplicate data |

When indexes are restored or rebuilt, confirm ready state before opening full traffic. One fast query is insufficient: collect P50/P95/P99 numbers under load and datasets comparable to baseline. Clearly note when recovery environments have different hardware specs than production; never promise production SLAs from a handful of smoke tests.

### 10.4. Security and Operations Layer

- Service accounts hold only least-privilege rights; verify tenant isolation and zero cross-environment leakage.
- TLS, encryption at rest, KMS, and rotation references meet policy; unauthorized accounts cannot read data.
- Monitoring logs/metrics/traces and alerts for backup failures, replication lag, compaction, index builds, latency, and storage pressure are active.
- Scheduled jobs, retries, and CDC/outbox/consumers re-enabled in order; zero concurrent writers targeting the same store during cutover.
- Subsequent post-restore backups can be created and checksum-verified; one successful restore does not guarantee future backups work.

## 11. Ordering Reopening Writes, Consumers, and Traffic

Exact ordering depends on architecture, though a safe runbook typically follows these control gates:

1. **Pre-restore:** confirm incident, freeze relevant write sources/routes or guard against split-brain, pick recovery point, and capture old-system evidence if needed for investigation.
2. **Provision environment:** configure topology, identities, and secrets; keep ingress and reverse-writing consumers closed.
3. **Load data:** apply engine-supported methods, manage logs/PITR, and reconcile schemas/indexes post-load.
4. **Static verification:** checksums, consistency, data invariants, versions, permissions, read-only queries, index ready states.
5. **Sync derived layers:** handle offsets/outbox, backfill/rebuild caches and projections; check versions, idempotency, and deletes/tombstones.
6. **Dynamic verification:** run controlled write smoke tests in a dedicated namespace; check Java drivers, timeouts, pools, retries, and SLOs.
7. **Cutover:** shift traffic incrementally; ensure only the designated writer is active, monitor errors and latency, keep rollback paths ready.
8. **Post-check:** monitor data confirmations, backup jobs, replication, retention, roles, and indexing; record completion timestamps for RPO/RTO.

If writes hit the old system between snapshot time and cutover, have a **reconciliation or intentional write-blocking** strategy. Flipping DNS without handling those writes can lose updates even when the initial backup was completely valid.

### Example Acceptance Table

| Criterion | Expectation | Evidence |
|---|---|---|
| Recovery point | Within agreed RPO | Snapshot/log IDs and timestamps |
| Restore integrity | Checksums/manifests match | Verification report |
| Schema/indexes | No missing critical constraints/indexes; builds ready | DDL diff, index states, query plans |
| Business | Reconciled orders, events, tenants, delete states | Approved invariant suite |
| Java access | Read/write tests and serializers/ACLs accurate | Smoke tests/traces |
| Projections/cache | Contractual versions and TTLs | Offsets, lag, acceptance tests |
| Performance | Core queries meet thresholds before traffic opens | Explains + verification load |
| Operations | Monitoring/backups active | Dashboards + new backup result |
| RTO | Total recovery time within limit | Recorded actual timeline |

**Acceptance conclusions must state confidence bounds:** "PASS in recovery environment with backup ID X, schema Y, test suite Z; untested at peak production load" differs from "full production meets SLO." Never use "successfully restored" before proving all mandatory items.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Backing up only raw data | Unknown schemas/indexes/permissions to rebuild | Manifest containing metadata, DDL, configs, and runbooks |
| Believing `mongorestore` restores an entire deployment | Missing users/roles, cluster/sharding/TLS, or checkpoints | Verify backup scope and handle infra configs separately |
| Copying Cassandra SSTables onto arbitrary nodes | Mismatched tokens/ranges; overlapping data | Use topology-aware streaming/restore procedures |
| Taking one Redis RDB for an entire cluster | Missing other slots/nodes; missing newer AOF | Node/cluster-wide manifest and persistence handling |
| Omitting the Neo4j system database | Missing users/roles/privileges | Restore or reprovision identities per runbook |
| Opening traffic while indexes are building | Latency spikes or uniqueness violations | Wait for indexes/constraints ready and test query plans |
| Rebuilding caches before the canonical source is ready | Caching stale or cross-tenant data | Establish source of truth and warm-up sequence |
| Replaying events from the wrong offset | Missing events, duplicates, version regression | Proper checkpoints, idempotency, version guards |
| Extending all TTLs post-restore | Resurrecting expired sessions/tokens | Preserve expiration semantics and verify logic |
| Using production secrets in staging | Credential leakage or accidental writes to real data | Separate accounts, secret references, and networks |
| Comparing counts without checking TTLs/tombstones | Mistaking valid expirations for data loss | Reconcile by status and timestamp |
| Relying solely on `ping`/health checks | Misses broken queries, missing indexes, mapping bugs | Business smoke tests and config verification |
| Stopping the RTO clock when files finish loading | Ignores replay, indexing, validation, and cutover | Measure until the service serves accurately |
| Testing directly against live writable databases | Risk of data loss/corruption, disrupting live service | Isolated restores and runbook-driven cutover |

## 13. Practical Exercise: Restoring a Multi-Store Java Order Service

**Scenario:** an application uses MongoDB for orders, Redis for list caching, Cassandra for events, and Neo4j for customer–order relationship projections. Release `3.8.2` and schema version `V142` are running. Operations receives a backup set with recovery point T0 and an event log replayable from the matching offset.

Design a drill with these tasks:

1. Build a data classification table: authoritative vs. derived; rebuildable vs. requiring independent backups; per-store RPO/TTL.
2. Author a backup manifest covering timestamps, versions, checksums, configs, DDL, indexes, logs, checkpoints, and secret references.
3. Provision an isolated environment and restore each store in proper order: MongoDB source; Cassandra schema/SSTables/events; Neo4j graph; Redis cache or sessions per policy.
4. Diff schemas/indexes/constraints/roles and Java driver configs against the old system snapshot. Run core queries with tenant filters and a 20-result limit.
5. Rebuild caches and projections via versioned events guarding against duplicates and reordering; verify deletions and TTLs on an aged snapshot.
6. Run application smoke tests and measure P95/P99 on representative data; determine pass/fail with actual completion times.

**Injected practice faults:** omit a MongoDB compound index, misconfigure Cassandra `local-datacenter`, set the wrong Redis key prefix, drop a Neo4j uniqueness constraint, and deliver an old event after a newer event. For each fault, learners must identify observable signals, diagnose root cause, fix the configuration properly, and re-run acceptance checks. Never work around faults by deleting business records or blindly loosening timeouts.

### Recovery Results Log Sheet

```text
Incident ID / recovery drill ID:
Selected recovery point (UTC):
Backup artifacts and checksums:
Store versions / application release / schema version:
Target RPO / Observed RPO:
Target RTO / Observed RTO:
MongoDB: data, indexes, validators, roles, query plans:
Redis: persistence, keys/TTLs, ACLs, cache rebuild:
Cassandra: schema, SSTables/logs, RF/DC, CL, TTLs/tombstones:
Neo4j: database, constraints, indexes, roles, graph queries:
Cross-store: authoritative source, offsets, replay, projection lag:
Java: URI/TLS/secrets, mappings, reads, writes, latency:
Remaining discrepancies / remediation / rollback:
Acceptance outcome / approver:
```

## 14. Operational Takeaways

Restoring data is only **one part** of restoring a service. A useful backup package carries the information needed to reconstruct access and data meaning: schemas, indexes, constraints, configs, permissions, consistency points, TTLs, logs, and checkpoints. Sequencing differs across MongoDB, Redis, Cassandra, and Neo4j, yet final verification must always pass through the **Java application and business logic** rather than backup tools alone.

Learners complete this lesson when they can choose a valid recovery point, explain required recovery artifacts, separate origin data from caches/projections, build an isolated runbook, restore configs and indexes, verify data and performance, and report RPO/RTO with auditable evidence.
