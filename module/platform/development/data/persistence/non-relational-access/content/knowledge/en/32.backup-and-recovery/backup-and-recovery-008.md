# Recovery Drills to Verify Read and Write Operations Post-Restore

## 1. Context and Objectives

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access multiple NoSQL models: MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). This lesson in the **Backup and Recovery** chapter addresses a practical requirement: **after restoring data, can the application genuinely read and write accurately?**

A backup may pass checksum verification, the restore tool may report success, and the database may start up, yet the service can still fail due to missing indexes/constraints, incompatible schemas, read-only credentials, unconverged replicas, stale caches, replayed retry queues, or clients connecting to the wrong cluster. A *recovery drill* must verify end-to-end system operation rather than stopping at a "restore succeeded" message.

**Learning objectives:** after this lesson, learners can design recovery drill scenarios, define RPO/RTO criteria, provision isolated environments, select golden data as an oracle, execute Java read/write probes across MongoDB/Redis/Cassandra/Neo4j, reconcile multi-store data, test failover, and produce evidence-backed drill reports.

## 2. How Backup, Restore, and Recovery Differ

| Concept | What Must Actually Be Proven |
| --- | --- |
| Backup | Snapshots/logs/metadata, source and data cut points, checksums, and accessible incremental chains |
| Restore | Data and required configurations loaded into target with zero missing mandatory components |
| Recovery | Java service can continue serving read and write flows honoring the data contract |
| Recovery drill | Rehearsing the recovery process under controlled conditions, timing steps, and uncovering gaps |
| Failover | Switching to another node/cluster on failure; may require sync/reconciliation and does not equal restore |
| Reconciliation | Comparing business data/receipts/events across systems to verify or repair state post-recovery |

Five verification layers clarify readiness:

1. **Storage ready:** processes running, topology accurate, backup loaded.
2. **Application access:** Java drivers connect over proper TLS/auth/roles.
3. **Baseline read:** historical data at the recovery point is readable and accurate.
4. **New write:** app creates, updates, deletes, and reads back canaries honoring constraints/transactions.
5. **Business flow:** business APIs work, secondary stores reconcile, retries do not duplicate effects.

Passing layers 1–2 does not constitute successful recovery. Layer 5 also does not replace dedicated checks for historical data integrity and durability of new writes.

## 3. Defining RPO, RTO, and Verification Milestones

**RPO (Recovery Point Objective)** is maximum acceptable data loss upon incident, typically expressed in time or a business watermark. **RTO (Recovery Time Objective)** is maximum acceptable time to restore serviceability. Define measurement start and end points before the drill.

~~~text
Assumptions:
  Incident detected:              14:20:00 UTC
  Latest provably recovered event: 14:14:30 UTC
  Java API read + write ready:     15:05:00 UTC

Observed RPO: 5 minutes 30 seconds
Observed RTO: 45 minutes, from detection to API usable
~~~

Against targets of RPO ≤ 5 minutes and RTO ≤ 60 minutes, this run **misses RPO** despite meeting RTO. These numbers are illustrative, not universal project thresholds.

Distinguish **timestamps in backup filenames** from provable recovery points derived from snapshots/logs/offsets/transaction positions. In CDC/outbox architectures, checkpoints may be `eventId`, `aggregateVersion`, resume tokens, or consumed offsets. Post-restore, RTO must include configuration, data integrity checks, index rebuilds, Java reconnection, projection recovery, and read/write acceptance.

Without a reliable log marker, actual RPO may be **indeterminate**; never mark "RPO met" simply because restore exited cleanly.

## 4. Choosing Drill Scenarios and Acceptance Criteria

Valuable scenarios to rehearse:

- Losing one node, rebuilding data, and rejoining the cluster.
- Losing an entire cluster or region, restoring into a new cluster.
- Accidentally dropping a collection/keyspace/graph database, restoring the lost scope.
- Logical data corruption, performing point-in-time recovery before the fault and replaying valid operations.
- Latest backup corrupt, falling back to an earlier copy and recalculating RPO.
- Old environment credentials/decryption keys/permissions unusable in the new environment.
- MongoDB, Redis, Cassandra, and Neo4j recovering to misaligned timestamps.
- Restoring into a company-supported newer database/driver version; verifying schemas and compatibility.
- Service receiving old queue retries post-recovery, risking duplicate side effects.

Set criteria upfront. Example for an order service: "Within 60 minutes of incident detection, restore MongoDB order source and outbox to a point ≤ 10 minutes old; Java API can read orders and create new orders; Redis is loaded or rebuilt; Cassandra and Neo4j projections converge within defined bounds; zero duplicate orders on retries with the same idempotency key."

Every scenario requires an owner, target environment, input data/configs, time budget, abort conditions, and output artifacts. Never mark PASS for a scenario by quietly switching to an easier one.

## 5. Provisioning an Isolated Environment and Blocking External Side Effects

~~~text
PRODUCTION (backup source, restricted access)
              |
       Snapshot + log chain
              |
        Backup repository
              |
              v
    +---------------------------------+
    | RECOVERY DRILL ENVIRONMENT      |
    | MongoDB / Redis / Cassandra     |
    | Neo4j + Java service            |
    | Test harness + data oracle      |
    +---------------------------------+
              |
         Test report
~~~

Run drills in dedicated clusters/namespaces/VPCs. Never point Java test clients at production, run write probes against real user data, or send webhooks, emails, messages, payments, or broker events to production. Check connection strings, DNS, service discovery, certificates, firewalls, keyspaces/databases, cloud accounts, and IAM before execution.

If copying real data, enforce encryption, masking, access limits, retention, and cleanup. Restoring legacy credentials or stale ACLs poses security risks; operators must reconcile permissions revoked after backup time.

For representative results, note parity with production: DB/driver versions, node/RF counts, disk/network specs, consistency, TLS, data volume, and concurrency. A single-node cluster with a few records verifies basics, yet **does not prove RTO or failover** for multi-node production clusters.

## 6. Preparing the Manifest and Golden Data Oracle

Store a **recovery manifest** independently of potentially failing clusters, with change history and checksums:

~~~yaml
drillId: drill-312-2026-11-29
source: production-region-a
target: isolated-recovery-region-b
backup:
  snapshotId: snap-1842
  incrementalChain: [snap-1831, snap-1832, snap-1842]
  checkpointUtc: "2026-11-29T14:14:30Z"
  sourceEventWatermark: order-event-582600
  checksumManifest: sha256-manifest-reference
expected:
  mongodb:
    database: orders
    sampleIds: [order-101, order-139]
  redis:
    cacheGroups: [order_cache, cart_cache]
  cassandra:
    keyspace: order_read
    samplePartitionKeys: [customer-18]
  neo4j:
    database: neo4j
    sampleNodeIds: [order-101]
~~~

Values are illustrative; real incremental chains must define ordering and compatibility per backup tool. Manifests should capture database versions, schema migrations, snapshot/log positions, timestamps, infra/topology, encryption keys, artifact checksums, watermarks, oracle records, and TTL/deletion policies.

**Golden data** should span records created pre-snapshot, records close to the recovery point, deleted/tombstoned records, concurrent versions, TTL-bound entries, graph links, and unique business keys. Synthetic business records can be seeded ahead of drills to avoid exposing real customer data.

| Oracle | What to Prove |
| --- | --- |
| `order-101 status=PAID, version=7` | Point read returns exact payload and schema |
| `order-139 status=CANCELLED, version=4` | Cancel/tombstone state accurate |
| `inventory-A quantity=32, version=63` | Post-restore CAS preserves versions |
| `customer-18` has 12 orders | Complete Cassandra partition query/paging |
| `order-101` links 1 customer, 2 items | Neo4j relationship traversal and uniqueness |
| `cart` cache group | Redis key types, TTLs, fallback, and cache consistency |

Backup file checksums prove artifacts match reference digests; they do not prove record completeness. Content hashing requires canonicalization: JSON field order, numeric formatting, timezones, nulls, Unicode, and dynamic fields. Never compare raw non-canonical serialized JSON and conclude data corruption.

## 7. Preflight: Conditions Required Before Restoring

1. Snapshots, incremental chains, logs, and manifests exist, are accessible, and pass checksums.
2. Decryption keys, accounts/roles, network paths, and infrastructure capacity are sufficient.
3. Backup/restore tools and database versions are compatible; topology configuration is finalized.
4. Schemas, constraints, indexes, validators, TTLs, UDTs, and permissions will be restored or recreated cleanly.
5. Java app/driver configs point to the recovery environment with production guards enabled.
6. External integrations capable of real side effects are disabled or swapped for test doubles.
7. Oracles, snapshot watermarks, sample records, and RPO/RTO criteria are locked.
8. Read-only baseline checks and a separate write-enabled canary namespace are ready.
9. Per-phase deadlines, coordinator, rollback/cleanup runbook, and log storage are defined.
10. Rules mandate aborting if evidence is missing, never hiding failures by swapping backups unrecorded.

## 8. Drill Runbook from Backup to Read/Write

~~~mermaid
flowchart TD
    A[Choose scenario RPO RTO and manifest] --> B[Verify backup chain and permissions]
    B --> C[Provision isolated environment]
    C --> D[Restore data schemas and metadata]
    D --> E{Storage ready?}
    E -->|No| F[Log error and fix per runbook]
    F --> E
    E -->|Yes| G[Reconcile golden data and watermark]
    G --> H{Integrity and RPO met?}
    H -->|No| I[FAIL and preserve evidence]
    H -->|Yes| J[Start Java service with real credentials]
    J --> K[Read queries via driver and API]
    K --> L[Write canary CAS delete and retries]
    L --> M[Business flow and cross-store reconciliation]
    M --> N{SLO RTO and invariants met?}
    N -->|No| O[FAIL and report]
    N -->|Yes| P[PASS archive artifacts and cleanup]
~~~

In the runbook, log start/end timestamps, operators, outcomes, and evidence per phase. Do not measure only restore execution time; index rebuilds, certificate swaps, routing, warm-up, and reconciliation belong to RTO whenever the service has not yet met its contract.

If a restore fails, record elapsed time and exact errors. Retries are allowed during drills to practice remediation, yet report **both the failed attempt and the eventual recovery**; never reset the RTO clock for prettier numbers.

## 9. Separating Baseline Reads from Canary Writes

To avoid tainting evidence, isolate two data tiers:

**Baseline data:** records inside the backup at the recovery point. Read-only checks verify IDs/hashes/versions from the manifest through business API read paths.

**Canary data:** records created **after** restore inside a dedicated namespace, e.g., `recovery_probe/drill-312/op-001`. Checks create, read back, conditionally update, test unique constraints, delete, and verify absence per visibility contracts.

A drill fails if old records are readable yet the cluster is stuck read-only or credentials lack write rights. Likewise, it fails if canary inserts succeed while historical records are missing or RPO was breached.

Test standard read paths (point lookup, indexed filter + sort, paging, partition queries, cache hits/misses, graph traversals) and key write paths (insert, upsert, conditional update/CAS, transactions, idempotent replays, deletes, TTLs, post-timeout retries).

## 10. Multi-Tier Acceptance Matrix

| Category | Test | PASS Evidence |
| --- | --- | --- |
| Artifact | Complete checksums and backup chain | Valid files/logs/manifest |
| Storage | Database ready, right topology/schema | State/health and restore logs |
| Access | Java client TLS/auth, read/write roles | Driver queries succeed using app credentials |
| Old records | Point reads + hashes/versions | Match manifest at recovery point |
| Query patterns | Filter/sort/paging/traversal | Outputs and latency within budget |
| Create | Insert new canary key | Single unique record readable back |
| Update/CAS | Update matching expected version | Updates once; stale CAS rejected |
| Uniqueness | Retry insert with same key | Zero duplicate effects |
| Delete | Delete canary and read back | Absent per read contract |
| Transaction | Store-supported multi-step atomicity | No partial business effects outside design |
| Consistency | Read-your-writes/visibility | Meets defined deadline and consistency |
| Durability | Restart/failover post-ACK | Canary survives per durability contract |
| Integration | API + outbox + projections | Stores converge to source watermark |
| Operations | Metrics/logs/alerts/backup jobs | Operational telemetry intact |

Eventual consistency allows delayed read-after-write, provided a **bounded visibility deadline** exists. Never use a single slow replica read as proof of data loss, nor excuse unbounded stale data.

## 11. Unified Java Recovery Probe Interface

Build a lightweight adapter per NoSQL driver to execute the same invariants. Java 17 example:

~~~java
import java.util.Optional;

public record ProbeRecord(String key, String payload, long version) {}

public interface RecoveryProbePort {
    boolean createIfAbsent(ProbeRecord record);
    Optional<ProbeRecord> read(String key);
    boolean compareAndSet(
            String key, long expectedVersion, ProbeRecord replacement);
    void delete(String key);
}
~~~

MongoDB implements CAS via version filters and atomic updates, Redis via Lua/conditional primitives, Cassandra via LWT where required, and Neo4j via transactions with constraints/versions. An unconditional **read-then-write** pair cannot replace CAS because two concurrent writers can read the same version.

Every adapter must use the credentials, topology, database/keyspace, and consistency of the **recovery environment**—never mocks returning canned successes. Keep canary data in its own namespace; never write over golden oracle records.

## 12. Java: Verifying Create, Read, Update, and Delete Within Deadlines

~~~java
import java.time.Duration;
import java.util.Optional;
import java.util.UUID;

public final class RecoveryReadWriteVerifier {
    private final RecoveryProbePort port;

    public RecoveryReadWriteVerifier(RecoveryProbePort port) {
        this.port = port;
    }

    public void verify(String drillId, Duration deadline)
            throws InterruptedException {
        String key = "drill:" + drillId + ":" + UUID.randomUUID();
        ProbeRecord v1 = new ProbeRecord(key, "v1", 1);
        ProbeRecord v2 = new ProbeRecord(key, "v2", 2);

        try {
            require(port.createIfAbsent(v1), "create failed");
            awaitEquals(v1, deadline);

            require(!port.createIfAbsent(v1),
                    "duplicate insert unexpectedly applied");
            require(port.compareAndSet(key, 1, v2), "CAS failed");
            awaitEquals(v2, deadline);
            require(!port.compareAndSet(key, 1, v1),
                    "stale version unexpectedly accepted");
        } finally {
            port.delete(key);
        }
        awaitAbsent(key, deadline);
    }

    private void awaitEquals(ProbeRecord expected, Duration timeout)
            throws InterruptedException {
        long start = System.nanoTime();
        do {
            if (port.read(expected.key()).filter(expected::equals)
                    .isPresent()) return;
            Thread.sleep(100);
        } while (System.nanoTime() - start < timeout.toNanos());
        throw new AssertionError("No matching readback: " + expected.key());
    }

    private void awaitAbsent(String key, Duration timeout)
            throws InterruptedException {
        long start = System.nanoTime();
        do {
            if (port.read(key).isEmpty()) return;
            Thread.sleep(100);
        } while (System.nanoTime() - start < timeout.toNanos());
        throw new AssertionError("Deletion not visible: " + key);
    }

    private static void require(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }
}
~~~

This verifier demonstrates a **read/write canary** in a test environment. It does not prove multi-record transactions, failover, restart durability, or timeout idempotency; write dedicated tests for each. For zero timeouts, interrupted deadlines, or cleanup errors, the harness must report the exact phase and failure without swallowing the root cause. In practice, time each step and emit structured reports rather than merely throwing `AssertionError`.

### 12.1. JUnit 5 Integration Test

~~~java
import org.junit.jupiter.api.Test;
import java.time.Duration;

class RecoveredDatabaseIT {
    // Project-provided fixture; adapter targets the recovered cluster.
    private final RecoveryProbePort store = RecoveryDrillFixture.adapter();

    @Test
    void readAndWriteWorkAfterRestore() throws Exception {
        new RecoveryReadWriteVerifier(store)
                .verify("task-312", Duration.ofSeconds(10));
    }
}
~~~

`RecoveryDrillFixture` is a hypothetical project class, not a built-in API. Tests must run **after** restoring real backup artifacts—not merely starting an empty Testcontainers instance. Alongside canaries, test golden manifest records separately using read-only queries and snapshot-derived oracles.

## 13. What Evidence Proves Data Remains Accurate?

A single `COUNT` does not prove data integrity. Combine:

1. **Artifact checks:** backup checksums, file/log segment lists, timestamps, and versions.
2. **Metadata checks:** schemas, indexes, constraints, TTLs, permissions, partition/token ranges.
3. **Record checks:** point reads, business-key uniqueness, versions, field hashes, and tombstones.
4. **Query checks:** indexed queries, paging, range/partition queries, graph traversals, aggregations.
5. **Mutation checks:** create/update/delete/transactions under real permissions and consistency.
6. **Business invariants:** order totals, order–customer links, idempotency receipts, outbox sequences, inventory sums.
7. **Cross-store reconciliation:** source of truth and projections/caches converged to the right cut.
8. **Operational checks:** latency, errors, retries, rebuild/repair progress, disk/memory/pools.

For huge datasets, combine exhaustive checks on critical subsets, reproducibly seeded sampling, and thresholded partition aggregates. Passing a sample check does not prove zero missing token ranges across a cluster; reports must state exact coverage.

## 14. MongoDB: What to Verify After Restore?

MongoDB stores BSON documents, collections/indexes, permissions, transactions, and replication metadata. For replica sets or sharded clusters, pick consistent backup/restore strategies matching topology and version. One standalone dump is not automatically a concurrent snapshot across all shards.

**Recommended test sequence:**

1. Confirm `mongod`/`mongos` match expected version/topology and databases/collections exist.
2. Reconcile document counts on targeted scopes, sample `_id`s, canonical field hashes, and golden record versions.
3. Verify critical indexes (unique, compound, TTL, partial), validators, and collations. Passing `findById` while filter/sort queries crawl can indicate unfinished index builds.
4. Connect via the **MongoDB Java Driver** under the real application role, TLS, and configured read/write concerns; test reading from required consistency paths.
5. Create a canary with a fixed `_id`; test insert, readback, versioned update, delete, and uniqueness.
6. If the app uses transactions, test multi-collection and outbox commits/aborts within one transaction, plus commit timeouts separately.
7. Where change streams/CDC exist, test resume/rebuild mechanics when tokens invalidate after restore or topology changes.
8. Confirm healthy only once p95 query latency and connection pools meet budgets with zero migration/permission errors.

### 14.1. Java Sync Driver: Creating and Updating Canaries

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

void probeMongo(MongoCollection<Document> probes, String drillId) {
    String key = "drill:" + drillId + ":mongo-1";
    Document original = new Document("_id", key)
            .append("payload", "v1")
            .append("version", 1L);
    probes.insertOne(original);
    try {
        Document found = probes.find(eq("_id", key)).first();
        if (found == null || !"v1".equals(found.getString("payload"))) {
            throw new AssertionError("Recovered MongoDB readback failed");
        }

        UpdateResult updated = probes.updateOne(
                and(eq("_id", key), eq("version", 1L)),
                combine(set("payload", "v2"), inc("version", 1L)));
        if (updated.getModifiedCount() != 1) {
            throw new AssertionError("MongoDB CAS failed");
        }
        Document after = probes.find(eq("_id", key)).first();
        if (after == null || !"v2".equals(after.getString("payload"))) {
            throw new AssertionError("MongoDB update readback failed");
        }
        if (probes.updateOne(
                and(eq("_id", key), eq("version", 1L)),
                set("payload", "STALE")).getModifiedCount() != 0) {
            throw new AssertionError("Stale update unexpectedly accepted");
        }
    } finally {
        probes.deleteOne(eq("_id", key));
    }
}
~~~

This snippet targets a **drill-only collection**; the chosen `_id` must not pre-exist. Never run probes in live production collections. It does not prove transactions, failover, durability, or secondary unique constraints beyond `_id`. If a committed insert response is lost, inspect `_id`/receipts and retry cleanly instead of blindly inserting another document with a fresh ID.

### 14.2. MongoDB Restore Faults to Catch

| Symptom | Risk | Check |
| --- | --- | --- |
| `findById` passes, filter queries slow | Indexes not ready | List indexes, `explain`, and p95 |
| API fails to deserialize records | Schema/codec version mismatch | Read golden records using the real Java app |
| Missing unique constraint | Duplicate records/receipts created | Check indexes and run duplicate-key canary |
| A replica returns stale data | Wrong read concern or routing | Read oracle under consistency contract |
| API writes succeed yet CDC stalls | Resume token/outbox skew | Test event emission + projection watermark |
| Transaction commit `UNKNOWN` | Unclear whether write persisted | Receipt + reconciliation; never assume rollback from timeout |

## 15. Redis: Are Caches, TTLs, and Receipts Still Valid Post-Restore?

Redis may act purely as a rebuildable cache, or hold sessions, idempotency receipts, streams, or data requiring durability. Thus **there is no single universal Redis restore criterion**.

When Redis is a cache, starting with an empty cache may work if architecture permits and warm-up cost is measured. When Redis holds receipts or critical distributed state, losing keys can cause retries to repeat effects; budget RPO and durability explicitly.

### 15.1. Essential Checks

- Confirm compatible RDB/AOF and snapshot history loaded into the right Redis node/namespace; never assume freshness merely because `INFO` returns OK.
- Verify **key types**, values, TTLs, key prefixes, Redis ACLs, memory/eviction policies, and app compatibility.
- Test cache hits, cache misses/fallbacks, and origin DB latency under a cold cache.
- Test that receipts/`operationId`s remain intact across retry windows; if caches/receipts are lost, reconcile from another source.
- Test Redis Streams consumer groups/pending entries separately if used.
- Test `SET`/`GET`, `NX`/`XX`, `TTL`, `DEL`, and a post-restart/failover write matching configured durability.
- Check Redis Cluster hash slots when Lua/multi-key commands require single-slot atomicity.

### 15.2. Redis Canary Commands

~~~text
SET drill:312:redis:probe "v1" NX PX 60000
GET drill:312:redis:probe
PTTL drill:312:redis:probe
SET drill:312:redis:probe "v2" XX PX 60000
GET drill:312:redis:probe
DEL drill:312:redis:probe
EXISTS drill:312:redis:probe
~~~

Expectation: key created, `GET=v1`, positive `PTTL` within window, conditional update succeeds only when present, `GET=v2`, and `EXISTS=0` after `DEL`. These commands illustrate an **isolated environment**; a 60-second TTL is only for canaries, not financial command receipts.

### 15.3. Java with Lettuce

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

void probeRedis(RedisClient client, String drillId) {
    String key = "drill:" + drillId + ":redis-1";
    try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
        RedisCommands<String, String> cmd = connection.sync();
        cmd.set(key, "v1");
        try {
            if (!"v1".equals(cmd.get(key))) {
                throw new AssertionError("Redis GET after restore failed");
            }
            cmd.set(key, "v2");
            if (!"v2".equals(cmd.get(key))) {
                throw new AssertionError("Redis update readback failed");
            }
        } finally {
            cmd.del(key);
        }
    }
}
~~~

This verifies `SET`/`GET`/`DEL` and Java connectivity; it **does not** test TTLs, CAS, transactions, Lua atomicity, or failover durability. Test those explicitly per Redis's role in the service. Redis executes scripts atomically with respect to interleaving, yet a script failing mid-way **does not roll back** earlier executed commands; never make two separate `redis.call` edits and claim atomic rollback across receipt and effect.

**TTL restoration note:** keys can expire based on stored absolute expiry timestamps. When restoring an older snapshot, evaluate TTL keys against current time and the app contract; do not demand every key match snapshot creation time.

## 16. Cassandra: Restoring Partitions, Schemas, Replicas, and Consistency

Cassandra is wide-column distributed storage; restoration covers keyspace/table schemas, replication strategies, token ranges, SSTables, snapshots, commit logs, topology, and repair/streaming jobs. One node reading one sample partition **does not prove** all token ranges hold accurate data.

**Evaluation workflow:**

1. Verify cluster topology, datacenters, keyspace replication factors, schemas/UDTs/indexes, and readiness for your Cassandra version.
2. Restore snapshots/SSTables/logs using version-matching tools covering all ranges/replicas and token maps; check streaming/repair status.
3. Connect with **Cassandra Java Driver 4.x** using matching contact points and local datacenter; verify authentication and TLS.
4. Read golden records by partition key, clustering key, and pagination at production-representative consistency levels.
5. Test `INSERT`, `UPDATE`, `DELETE`, and conditional updates/LWT per schema. For counters, test separately because post-timeout increment retries differ from idempotent value upserts.
6. Inject a replica/coordinator fault and check read visibility per consistency; if repairs/tombstones apply, test against data resurrection.
7. Confirm partition-scoped queries avoid unexpected full scans; monitor latency, timeouts, and compaction.

### 16.1. Canary Schema for Test Environments

~~~sql
CREATE TABLE recovery_probe (
    probe_id text PRIMARY KEY,
    payload text,
    version bigint
);

INSERT INTO recovery_probe (probe_id, payload, version)
VALUES ('drill:312:cassandra:1', 'v1', 1)
IF NOT EXISTS;

UPDATE recovery_probe
SET payload = 'v2', version = 2
WHERE probe_id = 'drill:312:cassandra:1'
IF version = 1;

SELECT payload, version
FROM recovery_probe
WHERE probe_id = 'drill:312:cassandra:1';
~~~

Example schema/statements once the target keyspace is selected; run DDL only in isolated recovery environments. `IF NOT EXISTS` and `IF version` use LWT; configure appropriate serial and regular consistency levels. Tests must inspect the `[applied]` column from LWT and retry with `expectedVersion=1` after bumping version to 2 to verify stale updates are rejected.

### 16.2. Java Driver 4.x with Prepared Statements

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;

void probeCassandra(CqlSession session, String drillId) {
    String key = "drill:" + drillId + ":cass-1";
    var insert = session.prepare(
        "INSERT INTO recovery_probe (probe_id, payload, version) "
      + "VALUES (?, ?, ?) IF NOT EXISTS");
    var select = session.prepare(
        "SELECT payload, version FROM recovery_probe WHERE probe_id = ?");
    var update = session.prepare(
        "UPDATE recovery_probe SET payload = ?, version = ? "
      + "WHERE probe_id = ? IF version = ?");
    var delete = session.prepare(
        "DELETE FROM recovery_probe WHERE probe_id = ?");

    Row created = session.execute(insert.bind(key, "v1", 1L)).one();
    if (created == null || !created.getBoolean("[applied]")) {
        throw new AssertionError("Cassandra insert not applied");
    }
    try {
        Row before = session.execute(select.bind(key)).one();
        if (before == null || !"v1".equals(before.getString("payload"))) {
            throw new AssertionError("Cassandra baseline read failed");
        }
        Row result = session.execute(
                update.bind("v2", 2L, key, 1L)).one();
        if (result == null || !result.getBoolean("[applied]")) {
            throw new AssertionError("Cassandra CAS not applied");
        }
        Row after = session.execute(select.bind(key)).one();
        if (after == null || after.getLong("version") != 2L) {
            throw new AssertionError("Cassandra readback mismatch");
        }
    } finally {
        session.execute(delete.bind(key));
    }
}
~~~

This snippet assumes the table already exists and consistency is configured on the session/statement. For CQL counters, never treat ordinary integer update tests as proof that counter retries are safe. Across multiple replicas, reading from a replica at an overly weak CL cannot prove commit/rollback; use oracles and CLs matching each data class.

## 17. Neo4j: Graph Integrity, Constraints, and Transactions

Neo4j stores nodes, relationships, properties, indexes, and constraints. Restoring nodes without relationships or constraints can leave basic read APIs working while business graphs fail.

**Neo4j checks:**

1. Neo4j database online, backup/restore compatible with edition/version; cluster routing/bookmarks work.
2. Read golden nodes by business ID; inspect properties and labels.
3. Query relationships per business patterns, verifying direction, count, and version; perform bounded traversals.
4. Verify indexes and uniqueness constraints are online; test duplicate canaries against constraints.
5. Test transactions creating nodes/relationships, updating properties, and rolling back on errors.
6. Verify Java Neo4j Driver causal read-after-write via sessions/bookmarks if relied upon.
7. Measure query latency and plans: a restored graph may require index rebuilds to avoid full scans.

### 17.1. Illustrative Java Neo4j Driver Probe

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

void probeNeo4j(Driver driver, String database, String drillId) {
    String key = "drill:" + drillId + ":neo4j-1";
    try (var session = driver.session(
            SessionConfig.builder().withDatabase(database).build())) {
        session.executeWrite(tx -> {
            tx.run("CREATE (p:RecoveryProbe {id:$id, v:1})",
                    Map.of("id", key)).consume();
            return null;
        });
        try {
            long version = session.executeRead(tx ->
                tx.run("MATCH (p:RecoveryProbe {id:$id}) "
                      + "RETURN p.v AS v", Map.of("id", key))
                  .single().get("v").asLong());
            if (version != 1L) {
                throw new AssertionError("Neo4j readback mismatch");
            }
            session.executeWrite(tx -> {
                tx.run("MATCH (p:RecoveryProbe {id:$id, v:1}) "
                      + "SET p.v = 2", Map.of("id", key)).consume();
                return null;
            });
        } finally {
            session.executeWrite(tx -> {
                tx.run("MATCH (p:RecoveryProbe {id:$id}) "
                      + "DETACH DELETE p", Map.of("id", key)).consume();
                return null;
            });
        }
    }
}
~~~

This does not prove uniqueness because creating a single node triggers no conflict. To test constraints, configure a unique constraint on `RecoveryProbe.id` in the test environment and attempt a duplicate insert. Test relationships separately since this snippet creates only a node. Avoid sending emails/payments or publishing events inside `executeWrite` callbacks because the driver may retry them on transient errors.

## 18. Cross-System Reconciliation: A Global Snapshot Does Not Appear Automatically

Suppose origin data lives in MongoDB, Redis caches, Cassandra stores customer order lists, Neo4j holds order/customer graphs, and outbox events update read models.

~~~text
MongoDB orders + transactional outbox, watermark W
                  |
            eventId + version
                  |
           +------+------+ 
           |      |      |
           v      v      v
         Redis Cassandra Neo4j
         cache  projection graph
~~~

If each store restores to its own cut W1/W2/W3/W4, the result **does not automatically form a globally consistent state**. Establish a source of truth and synchronization flow:

1. Isolate production writers/producers from the recovery environment so no stray events enter accidentally.
2. Restore origin MongoDB to recovery point W, verifying business invariants and outbox watermark.
3. For rebuildable Redis caches, clear/warm from origin; for durable Redis state, run dedicated receipt reconciliation.
4. For Cassandra/Neo4j projections, backfill from the restored origin snapshot, then replay outbox/CDC from a provable checkpoint.
5. Deduplicate by `eventId`, handle out-of-order events by `aggregateVersion` and tombstones, blocking older events from overwriting newer versions.
6. Compare sampled/exact totals and versions across stores per read-model expectations. Matching `COUNT`s do not prove per-order accuracy.
7. Enable secondary read APIs only once convergence lag meets SLA; otherwise provide controlled fallback to the origin store.
8. Before reopening writes, confirm producers/consumers/cutover target the same restored cluster and aligned watermark.

Suppose `order-101` has `version=7` in MongoDB, `6` in Cassandra, and `8` in Neo4j. Do not blindly pick the highest version and overwrite the origin; version 8 may belong to post-recovery-point events not fully replayed, or data excluded by PITR policy. Make a **business decision** on retaining/reverting/reconciling changes after watermark W.

## 19. Idempotency and Old Retries After Recovery

A particular hazard of PITR is **deduplication receipts rolling back to before an operation happened**, while clients/queues still hold old retries.

~~~text
14:05  op-77 writes effect + receipt; client ACK is lost.
14:06  Client holds UNKNOWN and schedules retry.
14:10  Database incident.
14:40  Restored from 14:00 snapshot.
14:41  Retry op-77 arrives; receipt vanished in the snapshot.
~~~

If the business effect was lost too, replay may be part of recovery. But if a payment gateway, message broker, Redis, Cassandra, or Neo4j still retains the effect, the retry can **re-execute an already completed side effect**. Tests must check external ledgers, outbox/inbox receipts, `operationId`, `requestHash`, `aggregateVersion`, and reconciliation policies—never work around this by generating a fresh UUID on every retry.

Required test cases:

- Retrying the same idempotency key pre- and post-restore executes the business effect at most once within scope.
- Same key with a different payload must be rejected or marked indeterminate if receipts are lost, never silently applied.
- Receipt TTL expiring before queue retries finish; tombstones/ledgers guard late retries.
- Old deletes/tombstones vs. newer snapshots: never resurrect deleted records.
- Worker retries post-restore causing duplicate outbox emission; consumers deduplicate and enforce version guards.
- Backup containing idempotency receipt yet missing effect (or vice versa): never return false success.
- External side effects like payments/emails: reconcile against external systems rather than trusting a single NoSQL store.

Idempotency within one database and end-to-end exactly-once are two different things. Drills must explicitly report **which invariants were proven**, across which systems and time windows.

## 20. Readable Yet Unwritable Faults and How to Diagnose Them

| Symptom | Possible Root Cause | Evidence to Gather |
| --- | --- | --- |
| Ping passes, insert fails | Read-only role, read-only recovery mode, full disk/quota | Canary create test under application credentials |
| Point lookup passes, filter query fails | Unrebuilt indexes, schema/codec mismatch | Query plans, index listings, sample queries |
| Write ACKs yet reads miss it | Replica lag, stale cache, wrong CL/read concern | Oracle reads and visibility deadlines |
| Insert passes, CAS fails to update | Wrong version, missing conditional primitive | Update test with expected version |
| Duplicate keys accepted | Missing unique index/constraint | Schema check + duplicate insert test |
| Data vanishes after restart | Wrong durability/config | Canary failover/restart test |
| API write succeeds, projection empty | Outbox/CDC/consumers unrestored | Watermark + replay evidence |
| One partition readable, another missing | Missing token range/schema/SSTable | Stratified sampling and partition oracle |
| Widespread slow writes or timeouts | Exhausted pools, cold caches, compaction/reindexing | Latency, pools, IOPS, resource metrics |
| Worker gets stale event and rolls back state | Missing version fence/tombstone | Event order and `aggregateVersion` |

Diagnose by symptom rather than running ad-hoc data fixes the moment an unconverged read appears.

## 21. Testing Recovery Under Load and Subsequent Node Failures

A single-request smoke test does not prove service readiness:

1. Smoke: a few baseline reads, canary writes, and index queries.
2. Monitored warm-up: caches, connection pools, index builds, JVM/JIT, and compaction.
3. Controlled load: ramp QPS/concurrency and production-like query distributions.
4. Cache miss storm: cold Redis driving high QPS onto MongoDB/Cassandra/Neo4j.
5. Timeouts/retries: slowed backends verifying backoff, jitter, and circuit breakers.
6. Replica/primary failover after an acknowledged canary write; verify durability and routing.
7. Steady-state soak to uncover resource leaks, creeping timeouts, and backlogs.

Metrics to observe: API success/error/timeout rates, p50/p95/p99 read/write, active connections/pool wait, replica lag, index build progress, Cassandra compaction/tombstones/repair, Redis cache hits/misses/evictions, Neo4j query latency, projection watermark lag, pending reconciliations, and CPU/memory/disk/IOPS.

If the recovery environment is smaller than production, never claim absolute production SLO parity. Document hardware/volume differences so reviewers understand test boundaries.

## 22. Phase-Appropriate Fault Injection in Drills

| Fault Point | Simulation | What to Prove |
| --- | --- | --- |
| Pre-restore | Missing incremental artifact or decryption key | Process fails clearly rather than restoring incomplete data and reporting PASS |
| Mid-restore | Network reset, disk full, host restart | Runbook resumes/retries boundedly without corrupting origin |
| Post DB ready | App lacks write privileges or bad schema migration | Preflight/access/read-write checks block cutover |
| Post write, pre-ACK | Server commits yet client response drops | Client sees `UNKNOWN`; receipt/effect oracle catches it; safe retry |
| Post-ACK | Node restart or failover | New data persists per durability contract |
| During warm-up | Index build/compaction + traffic | Load stays within budget or clean degraded mode engages |
| During replay | Consumer restart, duplicate events, out-of-order | Projections converge without duplicate effects |
| During cutover | DNS caching or pools holding old connections | All clients route to the right recovered cluster |
| Post-cleanup | Late retry replays canary | Zero out-of-policy writes created |

Note on **after-commit lost ACK**: random proxy drops do not guarantee cutting cleanly post-commit. To score PASS, use backend markers/receipts or precise fault points confirming the server applied the effect before client timeout. Without sufficient proof, mark **INCONCLUSIVE**.

## 23. Securing Backups, Secrets, and Deleted Data

Backups often hold sensitive live data. When restoring into test environments:

- Encrypt data at rest and in transit; govern KMS keys/credentials by role.
- Enforce least-privilege read/write roles; negatively test that read-only roles cannot write.
- Verify accounts, API keys, tokens, and ACLs revoked **after the backup point** are not restored as active credentials.
- Never expose recovery environments publicly or send real webhooks/emails/payments.
- Mask/pseudonymize personal data if real data is used; limit environment and artifact lifetimes.
- Enforce erasure policies: compliance-deleted records after backup time must never resurrect at cutover.
- Store runbooks/manifests/logs with auditing and checksums; never log secrets or raw PII.
- Include `operationId`/`traceId` in logs appropriately; avoid putting high-cardinality user IDs, order IDs, or Redis keys into metric labels.

**Technical restore success does not waive security and privacy obligations.** Acceptance criteria must compare current active privileges against historical snapshot state.

## 24. Tracking RPO and RTO with Auditable Evidence

Calculate RPO/RTO from logged, cleanly defined events:

~~~text
incident_start_at       = contractually defined start timestamp
recovery_point_at       = provably recovered data timestamp
last_required_write_at  = latest timestamp expected not to be lost
service_usable_at       = when read + write + business acceptance checks pass

observed_rto = service_usable_at - incident_start_at
observed_rpo = last_required_write_at - recovery_point_at
~~~

When counting from detection, `incident_start_at` is detection time. Contracts may define start at service loss or disaster declaration; document and apply **one consistent definition**. Recovery points may be expressed as transaction/log positions rather than timestamps; map those to actual data loss or report by log/event watermark.

Auditable timeline table:

| Milestone | Example Timestamp | Evidence |
| --- | --- | --- |
| Incident declared | 14:20:00 UTC | Ticket/monitor event |
| Recovery target selected | 14:22:00 UTC | Snapshot ID and log position |
| Resource provisioned | 14:29:00 UTC | Infrastructure events |
| Database restore complete | 14:43:00 UTC | Restore logs/checkpoints |
| Index/schema/replica ready | 14:50:00 UTC | Driver query + admin status |
| Baseline integrity pass | 14:55:00 UTC | Oracle comparisons |
| Application read/write pass | 15:02:00 UTC | JUnit/API probe report |
| Business workflow pass | 15:05:00 UTC | End-to-end evidence |

Contractual RTO through "business workflow pass" is 45 minutes. Stopping the clock at "database restore complete" would misreport 23 minutes and hide 22 minutes of unserviceable operations.

When RPO fails, identify **specifically which records/events were lost** beyond comparing timestamps: latest orders, receipts, payments, outbox items, tombstones, and linked records. When watermarks lack strong proof, mark RPO `UNKNOWN`/`INCONCLUSIVE` and gather further evidence.

## 25. Cutting Over Services to the Restored Cluster

Restoring and testing in isolation are necessary prerequisites. Promoting the recovery environment to live traffic also demands **cutover** verification:

1. Finalize the recovery point, valid replay changes, and forbidden resurrection records.
2. Enforce **fencing** preventing old and restored clusters from both accepting writes. Changing DNS without blocking old writers risks split-brain.
3. Point Java drivers to new endpoints/credentials, verifying TLS, DNS caches, topology refresh, pool lifecycles, and local datacenter/routing.
4. Open canary traffic or a planned query subset, watching reads/writes, latency, errors, and outbox events.
5. Check all writers/consumers: APIs, scheduled jobs, batches, background queues, retry workers, CDC, billing, exports—one stale worker can keep writing to the old cluster.
6. Verify two authorities never process the same `operationId`, especially commands whose idempotency receipts rolled back.
7. Ramp traffic per approved thresholds and observation windows; record the exact time service meets RTO criteria.
8. Maintain observability/reconciliation plus rollback or rollforward plans; if both clusters accepted divergent writes, simple rollback is unsafe.

**Successful DNS changes do not equal recovery.** If reads/writes fail due to stale connection pools, certificates, ACLs, or skewed projections, the system is not usable. In closed drills, simulate cutover using private DNS and test services without exposing production traffic.

### 25.1. Pre- and Post-Cutover Gates

| Gate | PASS Condition |
| --- | --- |
| G0 — source data restored | Manifests, watermarks, and business invariants met |
| G1 — Java access | Drivers reach new cluster over auth/TLS with read/write working |
| G2 — consistency | Read queries and CAS/transactions meet contract |
| G3 — downstream | Redis/caches, Cassandra, Neo4j converged or verified fallback active |
| G4 — no split-brain | Zero unauthorized writers on old cluster |
| G5 — traffic | Latency/error SLOs within budget under simulated or approved canary load |
| G6 — operations | Post-cutover alerts, backups, logging, security, and failover remain healthy |

If a gate fails, report FAIL/DEGRADED and follow runbook escalation; never mark the whole drill PASS solely for partial recovery.

## 26. Post-Drill Reporting Format

Reports must allow someone else to read, reproduce, and challenge findings without trusting verbal claims. Short template:

~~~yaml
drillId: drill-312-2026-11-29
scenario: lost-primary-region
backupSnapshot: snap-1842
recoveryPoint: order-event-582600
environment: isolated-recovery-region-b
observedRpoSeconds: 330
observedRtoSeconds: 2700
objectives:
  rpoSecondsMax: 300
  rtoSecondsMax: 3600
results:
  backupIntegrity: PASS
  baselineRecords: PASS
  javaConnections: PASS
  mongoReadWrite: PASS
  redisReadWrite: PASS
  cassandraReadWrite: PASS
  neo4jReadWrite: PASS
  crossStoreConsistency: PASS
  failoverDurability: NOT_TESTED
  rpoObjective: FAIL
  rtoObjective: PASS
decision: FAIL
reasons:
  - RPO exceeded by 30 seconds
  - Failover durability was outside this drill scope
artifacts:
  - restore-log-reference
  - test-report-reference
  - oracle-diff-reference
  - metrics-dashboard-snapshot-reference
~~~

If RPO fails, **decision must be FAIL** even if every read/write canary passes. Distinguish `NOT_TESTED` from `PASS`. If missing post-incident records appear in queues or logs yet remain un-replayed into databases, base the recovery decision on whether the business contract mandates preserving them.

Each test case should log:

- Precondition: backup, namespace, versions/topology/consistency.
- Action: command/API, timestamp, fault injection, non-sensitive parameters.
- Expected: invariants and deadlines.
- Actual: snapshots/results with timestamps, query/event IDs, metrics.
- Outcome: `PASS` / `FAIL` / `INCONCLUSIVE` / `NOT_TESTED`.
- Reviewer: approver and remediation tasks on `FAIL`.

A green dashboard cannot substitute for logs and concrete read/write evidence. Conversely, passing functional tests does not confirm load capacity without load testing.

## 27. Practical Scenario: Recovering an Order API Service

**Hypothetical architecture:**

- MongoDB: stores `orders`, `inventory`, and transactional `outbox`.
- Redis: caches order summaries and certain cache-operation idempotency receipts.
- Cassandra: per-customer order projection for paginated reads.
- Neo4j: customer–order–product graph for recommendations/traversals.
- Java Order API: uses respective drivers and exposes `GET /orders/{id}`, `POST /orders`, `PATCH /orders/{id}`.

**Simulated incident:** primary MongoDB cluster lost at 14:20; latest backup holds recoverable watermark 14:14:30. Redis/Cassandra/Neo4j retain some newer state. Hypothetical objectives: RPO ≤ 10 minutes, RTO ≤ 60 minutes, zero duplicate orders when `POST` retries after timeout.

### 27.1. Preparing Golden Data

~~~text
order-101: customer-18, status=PAID, version=7, total=135000
order-139: customer-18, status=CANCELLED, version=4
inventory-A: quantity=32, version=63
customer-18 orders: [order-101, order-139, ...], expected=12
graph: customer-18 -PLACED-> order-101
outbox watermark: order-event-582600
~~~

For each record, store canonical hashes and provenance from a valid snapshot. Add a record **deleted** prior to the recovery point to detect resurrection, plus one created after the recovery point to validate accepted data-loss policy or external replay.

### 27.2. Exercise Steps

1. Record incident and recovery-point timestamps, capture checksums/manifests, provision recovery environment.
2. Restore MongoDB to W; connect via Java, read `order-101`/`order-139` and `inventory-A`; check schemas/unique indexes, transactions, and outbox.
3. Restore or rebuild Redis cache from MongoDB; confirm order caches match versions or stop serving stale values.
4. Restore Cassandra projection and replay events from W; `SELECT` `customer-18` with pagination, checking versions and exact 12 orders per origin data.
5. Restore Neo4j and replay graph events; verify `PLACED` edges, uniqueness constraints, and bounded traversals.
6. Run `RecoveryReadWriteVerifier` with isolated canary namespaces across all four adapters; never write to `order-101` or `inventory-A`.
7. Call `POST /orders` with a fixed `operationId`; drop the response post-commit; retry with the same `operationId` and `requestHash`, confirming only one order/outbox event.
8. Test `PATCH /orders` with `expectedVersion`; stale requests must fail to update.
9. Inject failover/restart per drill topology; confirm ACKed canaries persist per durability contract.
10. Test read paths while Redis is cold and Cassandra/Neo4j are replaying; verify fallback/degraded modes follow rules.
11. Record when read/write APIs and business workflows pass, calculate RPO/RTO, and save the report.
12. Clean up the environment and confirm zero remaining production links or out-of-policy sensitive data.

### 27.3. Expected Scenario Outcomes

| Case | Expected Observation | Conclusion |
| --- | --- | --- |
| A — Valid backup | Restore finishes with proven watermark | Not PASS until reads/writes pass |
| B — MongoDB missing unique index | Duplicate-key test fails to guard or schema check fails | FAIL; fix restore/migration |
| C — Stale Redis cache | Cache avoids returning wrong versions beyond SLA; fallback works | PASS if contract met |
| D — Cassandra missing token range | Partition oracles fail for affected ranges | FAIL, even if other samples pass |
| E — Neo4j missing relationships | Order–customer traversal fails | FAIL |
| F — Java read/write canary | Create, readback, CAS, delete pass | Store functional gate passed |
| G — Lost ACK post-commit | Retry with same idempotency key creates no second order | PASS if backend oracle confirms |
| H — Lagging projection | Clean SLA degraded mode and timely convergence | PASS/FAIL per contract |
| I — Failover post-ACK | New data survives per durability contract | PASS if tested |
| J — RTO exceeded | Even if all APIs eventually pass | FAIL RTO |

Often the hardest step is **separating data legitimately lost within RPO from data lost due to a faulty restore**. This demands checkpoints, event logs, and business oracles defined before incidents occur.

## 28. Common Pitfalls When Designing Recovery Drills

1. Checking only restore command exit codes without starting the Java service.
2. Pinging the database without running write operations.
3. Testing against blank Testcontainers databases without loading real backup artifacts.
4. Running as admin accounts, masking real application permission bugs.
5. Testing only primary-key lookups while ignoring indexes, constraints, pagination, and graph relationships.
6. Using newly inserted records as the oracle for historical data, missing lost backup records.
7. Using a single `COUNT` to claim all documents, partitions, and relationships are complete.
8. Reading from mismatched replicas/CLs and misdiagnosing data loss or rolled-back transactions.
9. Ignoring TTLs, tombstones, evictions, and user erasure requests.
10. Skipping schema migration/version compatibility; read endpoints work while updates fail.
11. Syncing Redis/Cassandra/Neo4j via blind overwrites, letting stale events overwrite newer state.
12. Retrying old commands post-PITR without reconciling external side effects/receipts.
13. Stopping the RTO timer when the database process comes up instead of when APIs/business flows pass.
14. Forgetting credentials/TLS/KMS validation after switching clusters.
15. Letting the recovery environment send emails/payments/webhooks or queue messages to production.
16. Skipping failover/restart tests post-write-ACK while claiming proven durability.
17. Writing canaries over golden data or failing to clean up.
18. Reporting overall PASS when a gate is `INCONCLUSIVE` or RPO exceeded limits.
19. Failing to archive logs/manifests and step timings, making drills non-reproducible.
20. Running drills without assigning remediation owners, repeating identical bugs next drill.

## 29. Self-Check Questions

1. Why are a healthy database and valid backup checksums insufficient to declare recovery?
2. What determines the end of RTO in a service exposing both read and write APIs?
3. How should baseline and canary data be separated to preserve evidence?
4. What does a Redis `SET`/`GET` canary verify, and what does it leave unverified?
5. Why might Cassandra `SELECT` at `CL=ONE` be inadequate for `QUORUM` or `LWT` workloads?
6. Post-Neo4j restore, why verify constraints and relationships beyond point lookups?
7. If MongoDB restores to W while Cassandra/Neo4j hold state at W+1, should you keep the highest version or reconcile per policy?
8. If Redis idempotency receipts vanish post-PITR while a payment gateway already executed the charge, what risk arises on retry?
9. When testing after-commit lost ACKs, why is a random proxy timeout insufficient proof?
10. Observed RPO is 5m30s against a 5m target; RTO passes. What should the overall verdict be?
11. How do you prove Java app write capability without dirtying restored business records?
12. During cutover, how do you prevent old and new clusters from both accepting writes?

**Answer guidance:** (1) schema, content, and read/write remain unproven; (2) pre-agreed usable contract, usually including business flows; (3) read-only baseline, isolated canary namespace; (4) confirms node-level commands, not durability/failover/TTL/idempotency; (5) replicas may not reflect required state; (6) graph integrity and uniqueness may be broken; (7) reconcile against source of truth and watermark; (8) duplicate business effect; (9) uncertain whether commit occurred; (10) FAIL due to RPO; (11) isolated write probes followed by check/cleanup; (12) fence old writers and verify routing across all clients/workers.

## 30. Acceptance Checklist Before Declaring Successful Recovery

- [ ] Scenario, roles, RPO/RTO, and start/end boundaries finalized.
- [ ] Snapshots, log chains, checksums, recovery watermarks, and schema metadata verified.
- [ ] Drill environment isolated; endpoints/credentials cannot hit production.
- [ ] Database/driver versions and topology representative of drill goals.
- [ ] Java app accesses restored stores using real TLS/auth and application roles.
- [ ] Baseline records match manifests in values, versions, and deletion states.
- [ ] Secondary indexes, unique constraints, schema validations, and query patterns pass.
- [ ] Canary create, readback, conditional update, stale update rejection, delete/TTL pass.
- [ ] Transactions and durability/failover tested if within RTO/SLO scope.
- [ ] Retry/`UNKNOWN` tests create zero duplicate effects per idempotency keys.
- [ ] Redis caches/receipts and TTLs obey policy without resurrecting invalid state.
- [ ] Cassandra partitions/consistency/paging/tombstones tested per workload.
- [ ] Neo4j nodes/relationships/indexes/constraints and causal reads verified.
- [ ] Multi-store source/projections converge or use verified degraded fallbacks within deadlines.
- [ ] For cutovers, old cluster fenced and all writers/consumers confirmed targeting new cluster.
- [ ] Security, KMS, revoked privileges, retention, and erased records reconciled.
- [ ] Real-time evidence captured per gate: logs, metrics, and test oracles.
- [ ] Observed RPO/RTO meet thresholds; `FAIL`/`INCONCLUSIVE` preserved where evidence lacks.
- [ ] Lessons learned, owners, remediation deadlines, and re-test dates assigned.
- [ ] Canaries, test resources, secrets, and temporary backup copies removed per retention policy.

## 31. Suggested Practice Extensions

At the basic level, run one database and one Java adapter for baseline reads + canary writes. At the intermediate level, deploy a replica set/cluster and inject post-commit restarts/failovers. At the advanced level, restore MongoDB as source of truth alongside Redis/Cassandra/Neo4j read models, replay outbox with version guards, measure RPO/RTO, and emit auditable reports.

In real projects, verify backup-restore syntax and tools against your **exact versions** of MongoDB, Redis, Cassandra, Neo4j, and Java drivers. Never copy restore commands from another topology into production. Tie runbooks to automated tests and periodic drills to catch schema, credential, and infrastructure drift early.

## 32. Conclusion

A restored NoSQL system is genuinely useful only when the Java application can **read accurate data at the recovery point, perform new writes honoring constraints and durability, resume core business flows, and reconcile all related data models**. That requires more than a restore command or health check: it requires manifests, oracles, read/write canaries, CAS/transaction probes, consistency/failover checks, and RPO/RTO evidence.

Well-executed recovery drills turn the promise "we have backups" into an auditable operational capability. Only post-restore test results reveal whether your backup plan, driver configs, consistency choices, transactions, scaling, and error handling in **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** truly protect data and users.
