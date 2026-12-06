# Verifying Completeness via Counts, Sample Records, and Business Invariants

## 1. Context: A Successful Restore Does Not Automatically Mean Complete Data

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications interact with MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Backing up and restoring these storage systems can involve snapshots, change records, data files, transaction logs, replicas, and technology-specific mechanisms.

A restore job can exit with a success code while data remains insufficient for the application to function correctly. Examples:

- A backup set is missing data from one shard or table, yet other collections read cleanly.
- Document counts match, yet some documents hold stale statuses or wrong monetary totals.
- Order data is restored, while inventory reservation records from the same transaction are missing.
- Redis was rebuilt from an old cache, skewing query results even though the origin system is accurate.
- Cassandra restored several SSTables, yet part of the committed data resided in unrecovered mutations/logs.
- Neo4j has all nodes, yet lost a key group of relationships, breaking graph traversals.

This **Backup and Recovery** topic focuses on verifying **post-restore data completeness** across three layers of evidence: **counts and aggregates**, **representative data samples**, and **business invariants**. These layers must complement recovery-point verification, physical integrity, schemas, and application read/write checks. No single layer proves all data is correct on its own.

After this lesson, you will be able to:

1. Precisely define the expected data state at the **recovery point**.
2. Design reconciliation manifests/reports and scoped count checks to detect missing data.
3. Draw reproducible samples and compare critical fields and relationships without exposing personal data.
4. Test invariants covering inventory, orders, idempotency, referential integrity, and event projections.
5. Build an automated verification workflow, classify discrepancies, and decide whether to accept or reject a restored copy.

## 2. Properly Defining Recovery Scope and Timestamp

Before counting records, answer: **to which timestamp, for which entities, and under what guarantees do we expect to restore data?**

### 2.1. Recovery Point, RPO, and RTO

- **Recovery point:** the logical milestone or timestamp that post-restore data state must match. In distributed systems, this may be a set of per-component checkpoints/offsets/transaction markers rather than a single global wall-clock timestamp.
- **RPO (Recovery Point Objective):** acceptable data loss expressed in time or an equivalent business bound. A 5-minute RPO is a goal, not a guarantee that every restore achieves it.
- **RTO (Recovery Time Objective):** maximum allowed duration to restore target service capability. RTO must cover restoration, verification, and traffic cutover—not merely extraction or import command runtime.

Example: an incident is detected at **12:00 UTC**, while valid backups and recovery logs allow restoring up to **11:57 UTC**. Data created from **11:57 to 12:00** may fall inside the expected loss window; do not compare the restore against 12:00 source counts and blindly conclude unexpected data loss. Conversely, if business SLAs forbid losing acknowledged transactions, verify that commitment rather than using RPO to excuse breaches.

### 2.2. Comparing the Exact Same Dataset

A valid comparison requires matching conditions:

| Comparison Axis | Values to Record Explicitly | Risk If Omitted |
| --- | --- | --- |
| Recovery point | Timestamp, snapshot ID, transaction/log position, or watermark | Comparing data from two different points in time |
| Scope | Database, collection, table, key prefix, labels/relationships, tenant | Omitting a shard/tenant or counting out-of-scope records |
| Filter rules | Active, soft-deleted, TTL, archived, event state | Discrepancies caused by mismatched filters |
| Consistency level | Snapshot/read consistency mechanism of source and target | Manifest may mix misaligned timestamps |
| Schema | Schema version, data types, applied migrations | Attributing representation changes to data errors |
| Related components | Outbox, event offsets, projections/caches requiring rebuild | Primary data valid while dependent read layers fail |

**Common trap:** running `COUNT(*)` on a live source receiving writes, then hours later counting the restored copy and comparing the two numbers. The difference reflects both elapsed time and mutations, proving nothing about restore completeness.

To reconcile accurately, capture **expected figures at a consistent snapshot/checkpoint**, or define how to reconstruct expected counts from the backup plus mutations up to the recovery point. When a global cross-datastore snapshot is impossible, explicitly record **per-store cuts, lag, and dependencies**.

## 3. Multi-Layered Verification Workflow

~~~text
        Backup set + checkpoint/log manifests
                         |
                         v
          Restore into isolated environment
                         |
                +--------+---------+
                |                  |
                v                  v
       Verify files/schemas   Determine recovery point
                |                  |
                +--------+---------+
                         |
                         v
                Reconcile counts
               by tenant / type / time
                         |
                         v
                Match sample records
               values + versions + checksums
                         |
                         v
              Verify business invariants
               statuses / amounts / links
                         |
                         v
             Java / query / read-write smoke tests
                         |
                         v
                 Report PASS / FAIL
                 and cutover decision
~~~

Subsequent checks must reference the same **restore ID**, version info, snapshot/checkpoint, and baseline dataset. If a layer fails, preserve evidence and diagnose root cause; never alter data manually just to make counts match and mark PASS.

### Four Reporting Statuses

- **PASS:** verification completed and results fall within published acceptance criteria.
- **FAIL:** deviations exceed thresholds or mandatory invariants are violated.
- **INCONCLUSIVE:** insufficient evidence to decide—for instance, an inconsistent reference source.
- **NOT_RUN:** check was not executed; must appear explicitly in the report.

Never equate zero exceptions with PASS, or assume matching total record counts confirm complete data.

## 4. Layer One: Counts and Aggregates

### 4.1. Total Counts Are Only a Starting Point

If the manifest at the recovery point records **1,200,000 orders** and the restore holds **1,199,982**, the absolute discrepancy is:

\[
\Delta_{\text{count}} = 1\,199\,982 - 1\,200\,000 = -18
\]

An 18-record difference must be explained, yet even when the difference is zero, **18 missing old orders and 18 duplicate or spurious orders** can leave the total unchanged. Thus, counts detect **certain classes of errors** rather than proving data equivalence.

### 4.2. Counting by Logical Partition

Instead of a single grand total, group counts across architectural and business dimensions:

- **Tenant/namespace**, verifying all customer groups and shards.
- **Status** of orders, payments, jobs, or records.
- **Time bucket** of creation or update using an agreed day/hour boundary.
- **Partition/shard/bucket** or owning node groups, depending on storage model.
- **Active, soft-deleted, and archived records**, distinguishing live records from canceled ones.

Illustrative reference manifest:

| Scope | Count at Recovery Point | Restored Count | Result |
| --- | ---: | ---: | --- |
| Tenant A / PAID | 420,000 | 420,000 | Match |
| Tenant A / NEW | 180,000 | 179,982 | Missing 18 |
| Tenant B / PAID | 300,000 | 300,000 | Match |
| Tenant B / NEW | 300,000 | 300,000 | Match |
| **Total** | **1,200,000** | **1,199,982** | **Investigate** |

Within the same groupings, pair counts with **sum/min/max**, distinct ID counts, record counts by version and timestamp, and monetary sums per currency. This sharpens detection of corrupted or swapped records when counts match.

### 4.3. Counting Methods Depend on the Datastore

| Datastore | Viable Verification Methods | Important Limitations |
| --- | --- | --- |
| MongoDB | `countDocuments` with filters, aggregation `$group`, per-shard stats | `countDocuments`/aggregations carry cost on large data; `estimatedDocumentCount` is an estimate and must not be used for exact verification |
| Redis | `DBSIZE` for the target DB; `SCAN` with controlled patterns/prefixes | `SCAN` is not a consistent snapshot during key changes and can return duplicates; Cluster requires covering all primaries; TTL/eviction alter key sets |
| Cassandra | Reconciling known partitions/keys, stats, and exports at the same checkpoint | `SELECT COUNT(*)` over large tables is very expensive and unsuitable for full production verification |
| Neo4j | Counting nodes/relationships by label/type, checking properties and graph patterns | Metadata count stores may differ from exact queries; large traversals/counts are costly; always check relationships too |

**Do not apply the same count query blindly across technologies.** In Cassandra, partitioning favors checking controlled key sets or export/manifest records; scanning every partition can severely impact the cluster. In Redis, TTLs and live key mutations give `SCAN` a shifting window unlike a frozen snapshot.

### 4.4. Accurate Counting Requires Protecting Measurement Consistency

Under active writes, per-tenant counts queried at different moments may not represent any single valid system state. Mitigate this by capturing data/manifests at a clear recovery point, using snapshots or restoring into an isolated environment before counting, and logging timestamps/checkpoints per group.

Never declare PASS because an **estimate** at the source happens to match an **exact count** at the target. Use identical definitions and precision.

## 5. Layer Two: Matching Representative Data Samples

### 5.1. Choosing Reproducible Samples

Picking the first 100 or latest 100 records is weak: they may all live on one shard/tenant and skip error-prone edge cases. Combine:

1. **Predefined samples:** fixed IDs used in periodic checks with expected fields saved prior to incidents.
2. **Stratified samples:** spanning tenants, statuses, shards/partitions, time ranges, payload sizes, and record types.
3. **Boundary samples:** large documents, Unicode data, null/missing fields, decimals/timestamps, nearly expired TTLs, and records mutated/deleted during the backup window.
4. **Seeded random samples:** drawn deterministically so the same recovery point selects the same set, aiding reproducibility.
5. **Business-critical samples:** confirmed orders, financial transactions, inventory adjustments, pending outbox events, or recoverable jobs.

When comparing, do not check only whether the record exists. Verify **key fields, data types, versions, timestamps, links, and canonicalized content checksums**.

### 5.2. Comparing by ID and Canonicalized Content

Example for an order:

| Checked Field | Expected in Snapshot | Restored Copy | Condition |
| --- | --- | --- | --- |
| orderId | O-017 | O-017 | Exact record present |
| tenantId | T-A | T-A | No tenant mismatch |
| status | PAID | PAID | Accurate status |
| version | 7 | 7 | No lost updates |
| totalMinor | 159900 | 159900 | No rounding/amount error in minor units |
| currency | VND | VND | Accurate currency |
| itemCount | 3 | 3 | Complete line items |
| committedAt | UTC timestamp at backup | Same timestamp | No clock skew |

Fields like **totalMinor** should be compared using matching types and rounding rules; avoid floats/doubles for money when business logic uses exact decimals or minor integer units. Across BSON `Decimal128`, CQL `decimal`, and numeric types in Redis/Neo4j, define canonicalization rules so formatting differences are not mistaken for value errors.

When computing a logical fingerprint/checksum of a record, canonicalize first:

~~~text
canonicalRecord =
    selectedFieldsInStableOrder
  + explicitTypeInformation
  + normalizedTimestampsToUTC
  + normalizedDecimalRepresentation
  + explicitNullVsMissingPolicy
  + stableListAndMapOrderingRules

fingerprint = SHA-256(canonicalRecord)
~~~

Never hash raw JSON/BSON byte streams expecting identical digests across serializers, as field order, number formatting, timezones, encoding, and serializer versions can vary while business meaning stays identical. Sort maps and lists only when semantics permit; **never reorder lists where sequence is meaningful**.

### 5.3. Protecting Sample Data

Manifests/checksums can leak sensitive data if they embed emails, account numbers, tokens, or full documents. Prefer synthetic test data or **internal IDs and non-sensitive attributes**, stored encrypted with restricted access. If sensitive fields must be compared, reconcile inside an authorized environment and export only **mismatch counts and error codes**.

Plain hashes of emails or phone numbers do not guarantee anonymization; when fingerprinting low-entropy domains, consider keyed HMACs per security and key-management policy. Never write HMAC secrets into logs or reports.

### 5.4. Sampling Does Not Replace Full Checks

Finding zero errors in 500 samples does not prove zero errors across millions of records. For high-assurance systems, supplement sampling with **chunk/partition-based full reconciliation** and stable digests over business fields, or run exhaustive checks where datasets permit. Sampling excels at early detection and fault localization; document its **probabilistic detection bounds** clearly.

## 6. Layer Three: Business Invariants and Relational Consistency

**Business invariants** are rules that must hold across all committed states. A restored copy may match source row counts and samples yet break rules spanning multiple collections, partitions, or databases.

### 6.1. Monetary and State Invariants

Illustrative rules:

- Order total must equal line items plus taxes, fees, and discounts per defined **rounding and currency rules**.
- Orders in `PAID` status must have confirmed payment evidence, if that is the system contract.
- Order statuses must belong to valid sets; versions must be non-negative and key transitions traceable.
- A committed `requestId` must never trigger payment capture or inventory reservation twice.

Do not enforce "every `PAID` order must have a shipment" if business allows paying before shipping. Derive invariants from the application's **actual rules**.

### 6.2. Inventory Invariants

For systems without backorders, verify:

\[
\text{available} \geq 0
\]

And for a SKU across a defined reconciliation period:

\[
\text{initialStock} + \text{received}
 - \text{shipped} - \text{damaged}
 = \text{available} + \text{reserved}
\]

Terms must share units and time bounds, accounting for released holds, returns, and inventory adjustments per business logic. A non-negative stock figure can still be wrong if matching reservations are missing.

### 6.3. Relationship and Event-Order Invariants

In Neo4j, if business rules mandate each `Order` has exactly one `PLACED_BY` relationship to a `Customer`, check per-`Order` relationship counts; counting total nodes/relationships is insufficient. In Cassandra, when storing partitioned event histories, confirm zero missing `eventId`s, zero duplicate effects, and logical ordering by key/version.

When a MongoDB outbox streams events to Cassandra or Neo4j, **projections can legitimately lag**. Reconcile up to the **processed offset/watermark**, or wait for consumers to catch up before comparing; do not compare a newly committed source event against an unconsumed projection and falsely declare the restore broken.

### 6.4. Invariants by Criticality Scope

| Scope | Example | Defects Caught |
| --- | --- | --- |
| Single document/key | Valid version, accurate `totalMinor`, policy-compliant TTL | Field corruption or incompatible serializer output |
| Single collection/table | Unique business keys, no missing statuses, per-tenant counts | Duplicate/missing records |
| Multi-collection | Order + matching payment/reservation, committed outbox | Unsynchronized partial restores within one DB |
| Multi-datastore | MongoDB source vs. Cassandra/Neo4j projections at watermark | Dropped events, duplicate replay, unconverged projections |
| End-to-end business | Ledger balances, inventory math, idempotency, valid order states | Discrepancies remaining even when counts/samples match |

## 7. Designing a Backup Manifest as the Baseline

A useful **backup manifest** explicitly defines expected state and how to reproduce verification. Illustrative YAML structure:

~~~yaml
restore_validation_manifest:
  manifest_version: 1
  backup_set_id: "backup-2026-11-29-1157"
  restore_point_utc: "2026-11-29T11:57:00Z"
  source:
    datastore: "mongodb"
    logical_database: "orders"
    topology: "replica-set"
    consistency_method: "coordinated-snapshot-and-log-replay"
  scope:
    collections: ["orders", "reservations", "outbox"]
    tenants: ["A", "B"]
  expected:
    orders_total: 1200000
    orders_by_status:
      "A:PAID": 420000
      "A:NEW": 180000
      "B:PAID": 300000
      "B:NEW": 300000
  samples:
    selection_method: "seeded-stratified"
    selection_seed: "validation-seed-v1"
    sample_set_reference: "protected-sample-manifest-id"
  validation:
    count_mode: "exact-on-restored-copy"
    invariants_version: "orders-business-rules-v3"
    allowed_count_mismatch: 0
  checkpoints:
    outbox_high_watermark: "checkpoint-value"
~~~

**All numbers and timestamps above are strictly hypothetical.** Generate manifests from a trusted source at the recovery point; also record driver/server versions, schemas, backup artifact checksums, snapshot/log types, retention, encryption key references, verification methods, and components requiring restore. Never include credentials, PII, or private keys.

A manifest assembled from queries against a continuously mutating source can contradict itself. Document the mechanism ensuring manifest consistency; without one, report **INCONCLUSIVE** for comparisons lacking a well-defined cut time.

## 8. MongoDB: Checking Documents, Collections, and Transactions Post-Restore

### 8.1. Reconciling Exact Collections and Filters

After restoring to an isolated database, verify counts by tenant/status:

~~~javascript
db.orders.aggregate([
  {
    $group: {
      _id: {tenantId: "$tenantId", status: "$status"},
      count: {$sum: 1}
    }
  },
  {$sort: {"_id.tenantId": 1, "_id.status": 1}}
]);
~~~

This scans documents and can be expensive on large collections; run it on the **test restore copy**, budget resource cost, and chunk by ranges if needed. For exact filtered totals, use `countDocuments` where suitable. `estimatedDocumentCount` relies on metadata/estimates depending on deployment and must never serve as exact completeness proof.

### 8.2. Verifying Samples with the Java MongoDB Driver

Java 17+ example using the **MongoDB synchronous driver**. Expected lists are generated and safely stored at snapshot time; the test never queries a live mutating source to construct expectations at verification time.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import java.util.List;
import org.bson.Document;

public final class RestoredOrderSampleVerifier {
    public record Probe(
        String orderId,
        String expectedStatus,
        long expectedVersion,
        long expectedTotalMinor
    ) {}

    public static void verify(
        MongoCollection<Document> restoredOrders,
        List<Probe> expectedSamples
    ) {
        for (Probe sample : expectedSamples) {
            Document actual = restoredOrders.find(
                Filters.eq("_id", sample.orderId())
            ).first();

            if (actual == null) {
                throw new AssertionError(
                    "Missing expected sample order");
            }

            String status = actual.getString("status");
            Number version = actual.get("version", Number.class);
            Number total = actual.get("totalMinor", Number.class);

            if (!sample.expectedStatus().equals(status)
                    || version == null
                    || version.longValue() != sample.expectedVersion()
                    || total == null
                    || total.longValue() != sample.expectedTotalMinor()) {
                throw new AssertionError(
                    "Restored sample mismatch");
            }
        }
    }
}
~~~

This snippet checks four fields for illustration; in practice verify **tenant, line items, timestamps, links, and schema metadata** per contract. `totalMinor` fits integer minor units; if using `Decimal128`, verify exact type and scale rules. Never log raw documents, `orderId`s, or personal details in exceptions or centralized logs.

### 8.3. Transactions and Outbox

If the app writes **orders**, **reservations**, and **outbox** in a single MongoDB transaction, the restored copy must reflect consistent transaction boundaries at the chosen cut: either all committed effects or none, according to your backup/PITR tooling and consistency guarantees.

Tests include: counting confirmed orders vs. reservations, comparing monetary sums per currency, reading sampled committed `requestId`s, and checking matching outbox entries. If backups captured multiple collections without single-cut snapshot guarantees, checks can reveal half-applied transactions; fix the **backup strategy**, not just the reconciliation query.

Beyond data, verify **indexes, unique constraints, collection options, TTL indexes, schema validators**, and required app permissions. Having complete documents without a unique index can still introduce duplicates as soon as writes reopen.

## 9. Redis: Distinguishing Rebuildable Cache from Mandatory Retained Data

### 9.1. Recoverability Depends on Redis's Role

If Redis solely caches a catalog, the priority may be **rebuilding the cache from MongoDB or the trusted source** rather than restoring expiring ephemeral keys identically. If Redis holds sessions, idempotency tokens, rate limits, or queues, define key-loss consequences separately; some categories tolerate loss while others require persistence or a durable source of truth.

Therefore, before reconciling, group key prefixes by role:

| Data Category | Recovery Criterion | Example |
| --- | --- | --- |
| Rebuildable cache | Exact snapshot match unnecessary, yet rebuild and invalidation work cleanly | Catalog cache |
| Ephemeral state | Honors TTL, session, and expiration policies | Sessions; rate limits |
| Guaranteed business data | Matches committed persistence/replication and RPO policy | Idempotency or workflow state, if stored in Redis |

### 9.2. Checking Keys and TTLs

Redis supports `DBSIZE` and `SCAN` to inspect keys. Note:

- `SCAN` does not provide an atomic snapshot under key mutations and may return duplicate keys; verifiers must deduplicate when counting unique keys.
- Redis Cluster distributes keys across primaries; collect across **all shards** with saved topology to avoid under- or over-counting.
- Keys with TTLs may expire between backup and restore, or during verification. **Compare TTLs against the same reference clock**, allowing for clock skew, elapsed time, and valid expiration rules.
- Persistence mechanisms like RDB/AOF provide varying protection. **Replication does not automatically turn every ACK into an fsynced write.**
- Never log raw Redis keys/values if they contain user IDs, tokens, or sensitive payloads.

Example commands in an authorized test environment:

~~~text
DBSIZE
SCAN 0 MATCH cache:catalog:* COUNT 1000
TTL cache:catalog:probe-001
~~~

`COUNT 1000` in `SCAN` is a work-unit hint, not a guarantee of returning 1,000 keys per call. These snippets fit test datasets, not accurate cluster-wide reconciliation scripts.

When restoring caches into staging, read back keys with the **exact deployed Java serializer/codec**, since key existence alone does not prove values deserialize after version upgrades.

## 10. Cassandra: Checking Restored Partitions and Snapshots/Logs

Cassandra stores data by partition and replica. A backup can include SSTable snapshots, metadata/schemas, and—if supported by strategy—incremental/commit-log files to reach the target recovery point. **Actual PITR capability depends on deployed workflows and tools**; copying SSTables alone does not grant arbitrary second-level recovery.

### 10.1. Counting and Sampling by Partition

Do not start with `SELECT COUNT(*)` across huge tables in production clusters. Instead:

1. Build a manifest of **critical partition keys or business buckets** at the recovery point.
2. Read the restored copy via prepared/bound CQL statements with explicit keys and chosen consistency levels.
3. Compare row counts/IDs and payloads per partition; prioritize partitions with high volume, TTLs, heavy tombstones, or writes near the recovery point.
4. For higher coverage, run controlled per-partition export/digest pipelines and retain source snapshot checksums.

Illustrative schema query storing orders by customer and month bucket:

~~~sql
SELECT order_id, status, total_minor, version
FROM orders_by_customer_month
WHERE customer_id = ? AND month_bucket = ?;
~~~

In Java, bind parameters with `PreparedStatement`/`BoundStatement`—never concatenate IDs into CQL strings. Compare all rows within selected partitions, verify clustering order per schema, and handle pagination completely. Reading only the first page and assuming completeness is a frequent testing mistake.

### 10.2. TTLs, Tombstones, and Replicas

With TTLs, values expired by restore time may no longer appear as live rows despite physical traces; never equate matching SSTable counts or file sizes with complete live records.

In multi-replica clusters, reads at different consistency levels can observe different results before replication/recovery converges. Configure **replication factor, keyspace, topology, and consistency level** matching business contracts, and run approved repairs/syncs before concluding a restore is complete.

To verify LWT/idempotency, read back applied rows under the same partition key and check model uniqueness. **Secondary indexes do not enforce uniqueness** across partitions; base reconciliation on true application invariants.

## 11. Neo4j: Nodes, Relationships, and Properties Must All Match

A graph is more than a bag of nodes. Two graphs with identical node and relationship counts can still differ in **endpoints, relationship types, directions, properties, and traversability**.

### 11.1. Counting Nodes and Relationships by Type

In the isolated restored database, run:

~~~cypher
MATCH (o:Order)
RETURN count(o) AS orderNodes;

MATCH ()-[r:PLACED_BY]->()
RETURN count(r) AS placedByRelationships;
~~~

Compare across **labels, relationship types, tenant groups, statuses, and time periods**. On large graphs, full counts can be heavy; schedule carefully and leverage verified store statistics where appropriate. Matching relationship counts by type still does not prove they connect the right nodes.

### 11.2. Checking Relationship Invariants

Suppose the system requires every `Order` to have **exactly one** `PLACED_BY` edge to a `Customer`:

~~~cypher
MATCH (o:Order)
OPTIONAL MATCH (o)-[r:PLACED_BY]->(c:Customer)
WITH o, count(r) AS relationCount
WHERE relationCount <> 1
RETURN count(o) AS invalidOrders;
~~~

Target is `invalidOrders = 0` where the rule applies to all in-scope orders. Also verify **expected Customer identity**, entity IDs, versions, and key business traversals against pre-saved samples.

Beyond records, check **constraints/indexes**, execution of critical Cypher queries, and Neo4j's store consistency checker when supported by version and operational mode. Store consistency utilities must run under documented database states; a Cypher query returning rows does not replace store-level consistency checks when required.

## 12. Verifying Data Across Multiple Datastores

A Java app may use **MongoDB for order source of truth**, **Redis for cache**, **Cassandra for event history**, and **Neo4j for recommendation links**.

~~~text
MongoDB (orders + outbox)
        |
        v
  Outbox publisher --> event broker
                           |
             +-------------+------------+
             |                          |
             v                          v
  Cassandra event history       Neo4j projection

       Redis cache <--- fast-read data source
~~~

During recovery, all four stores do not necessarily share one snapshot timestamp. Define a **dependency graph and watermarks**:

1. MongoDB restores to commit/checkpoint **M**.
2. Outbox holds committed events up to **M**.
3. Broker/consumers restore or replay necessary events from the designated point.
4. Cassandra and Neo4j process up to corresponding **event IDs/offsets** via idempotent consumers.
5. Redis cache is invalidated or rebuilt from accurate source state per policy.
6. Dependent read/write paths open only once state converges and relevant invariants pass.

If Cassandra has not yet consumed the latest event, that may be **projection lag** rather than data loss. Reconcile events with **offsets ≤ confirmed consumer watermark**; post-replay, check for zero missing events, zero duplicate effects, and proper per-key/version ordering.

**Cross-datastore atomicity cannot be recovered** simply by grabbing four backups at the same wall-clock time. Multi-store transactions require architectural mechanisms such as outbox, replay, idempotency, and reconciliation, whose guarantees must be tested.

## 13. Automating Verification and Preserving Evidence

Run restore verification jobs in an isolated environment with read-only permissions during validation (aside from write smoke tests targeting a dedicated test namespace):

~~~text
restore_id = "drill-2026-11-29-01"

load_manifest(restore_id)
assert_artifact_integrity()
assert_schema_and_indexes()
assert_recovery_point_or_checkpoint()

for each logical_partition in manifest:
    expected = manifest.summary(logical_partition)
    actual = restored_store.summary(logical_partition)
    record_count_and_aggregate_differences(expected, actual)

for each deterministic_sample in protected_manifest:
    actual = restored_store.fetch(deterministic_sample.key)
    compare_canonical_fields_and_fingerprint(actual)

run_business_invariants()
run_application_read_smoke_tests()
classify_failures_and_unknowns()
emit_redacted_validation_report()
~~~

This is **process pseudocode**, not runnable production code. Real implementations need per-datastore adapters, pagination, consistency modes, formats, and timeouts. Rate-limit verification jobs (concurrency, page size, batch size) so checks do not destabilize the recovery environment.

### Example Report Format

| Report Field | Example |
| --- | --- |
| restore_id | drill-2026-11-29-01 |
| backup_set/checkpoint | backup-2026-11-29-1157 / checkpoint M |
| server/driver/schema versions | Actual versions |
| recovery point | 11:57 UTC |
| RPO measured | Measured data loss per test definition |
| counts | 37/38 groups match; 1 group off by 18 |
| samples | 498/500 samples match; 2 under investigation |
| invariants | 6 PASS, 1 FAIL, 2 NOT_RUN |
| data consistency | Outbox synced to watermark X |
| validation status | FAIL |
| evidence | Stats, error codes, manifests, and checksums in protected repo |

Overall status is **FAIL** if any mandatory invariant fails, even if most samples match. Any `NOT_RUN` or `INCONCLUSIVE` checks must influence release decisions; never fold them into PASS to inflate completion rates.

In centralized reports, omit raw query parameters, PII documents, identifying Redis keys, or payment details. Log error codes, logical scopes, mismatch counts, and references to restricted-access evidence.

## 14. Analyzing Discrepancies and Deciding Actions

| Symptom | Hypothesis to Check | Appropriate Action |
| --- | --- | --- |
| Total count lower than valid snapshot | Missing shard/partition, unreplayed logs, missing backup artifact | Check backup component list and recovery point; re-run restore if needed |
| Total count matches, yet per-tenant counts differ | Missing/duplicate records across groups, wrong filters, or skewed cut times | Reconcile by tenant/status/bucket; inspect IDs and digests |
| Counts match, samples show older versions | Backup/log replay stopped early, reading stale replica, migration skew | Verify log marker, read consistency, schema version |
| Samples match, monetary sums wrong | Non-sampled records corrupted, wrong reconciliation math, currency/rounding | Sum per currency, inspect line items and adjustment history |
| Redis missing TTL keys | Valid expiration, eviction, or insufficient persistence | Check TTL policy, cache role, and timeline |
| Cassandra missing rows in one partition | Distributed data unconverged, incomplete snapshot/log restore, TTL/tombstones | Query by partition and consistency; check repair/restore status |
| Neo4j has nodes yet lacks relationships | Inconsistent backup state, failed relationship import, faulty migration | Compare edge types/endpoints and run graph invariants |
| Cassandra/Neo4j projection lags | Consumers have not replayed to watermark, missing outbox source | Check offsets, `eventId`s, idempotency, and replay progress |
| Missing indexes/constraints | Schema backup or migration not restored | Restore/apply schema per plan; verify uniqueness and query plans |

**Never edit restored data manually to force counts to match without identifying root cause.** If genuine data loss occurred, re-evaluate the backup set or recovery plan. If a mismatch is valid due to recovery point or TTL expiration, document acceptance criteria; if corruption pre-dated the backup, distinguish pre-existing corruption from restore-induced errors.

## 15. Practical Lab: Verifying Recovery of an Ordering Service

Suppose a Java application has:

- MongoDB storing **orders**, **reservations**, and **outbox** as business source of truth.
- Redis caching catalog entries, some with TTLs.
- Cassandra storing event histories by customer and time bucket.
- Neo4j storing `Customer`, `Order`, and `PLACED_BY` relationships.

The system is tested in an isolated restore. A valid manifest at checkpoint M records **120,000 orders**: **80,000 PAID**, **30,000 NEW**, and **10,000 CANCELLED**, with **50,000 events** to replay to projections. The sample set holds 300 orders stratified by tenant, status, and time. These are **hypothetical learning numbers**, not production data.

### Task 1 — Confirm the Recovery Point

Record backup ID, recovery point M, engine/driver versions, schemas, and logs/offsets for replay. Designate MongoDB as source of truth; Cassandra and Neo4j as projections to converge; and Redis catalog cache as rebuildable. If no trustworthy comparison baseline exists, return `INCONCLUSIVE` before computing diffs.

### Task 2 — Reconcile Counts

Recount orders by **status × tenant × creation day** on the restored copy. Aggregate count, `sum(totalMinor)` by currency, and distinct `requestId` counts. Do not stop at 120,000 total; simulate losing 12 `PAID` orders and adding 12 extra `NEW` orders to observe totals matching while subgroups fail.

### Task 3 — Match Predefined Samples

Read back all 300 samples: compare `orderId`, tenant, status, version, total amount, currency, `itemCount`, and update timestamp against expectations from the manifest at M. Include orders updated near the checkpoint and orders with Unicode or large amounts. Even if 299/300 match, do not mark PASS if the single mismatch involves a mandatory accurate transaction.

### Task 4 — Verify Invariants

Check:

1. Zero duplicate `orderId`/`requestId` within defined scope.
2. Post-restore inventory matches receiving, reservation, shipping, and return rules of the business domain.
3. Order totals match currency, tax, fee, and discount rules.
4. `PAID` orders have matching payment statuses per contract.
5. Every required `Order` links to the right `Customer`/edge in Neo4j once projections catch up.
6. Events within confirmed offset ranges exist or replayed without duplicate effects.

### Task 5 — Simulate Faults and Conclude

Test three scenarios:

- **Missing backup artifact:** counts diverge in one partition/tenant; must FAIL and identify the missing piece.
- **Expired Redis TTL:** cache keys vanish while MongoDB origin stays accurate; evaluate per cache policy rather than reporting lost orders.
- **Lagging Cassandra consumer:** events absent from projection because offsets have not caught up; replay to watermark and re-reconcile.

Produce a report with evidence, PASS/FAIL/INCONCLUSIVE/NOT_RUN per layer, measured RPO/RTO if timed, and a go/no-go traffic decision. Never cut over traffic based solely on "restore command succeeded."

### Evaluation Criteria

| Item | Pass Condition |
| --- | --- |
| Recovery point | Valid point and reproducible backup parameters |
| Counts | Counts/aggregates across key scopes match or deviations explicitly permitted |
| Samples | Critical samples match IDs, statuses, versions, and business attributes |
| Invariants | Zero mandatory invariant violations |
| Cross-store | Projections converged to watermark with zero missed or duplicate effects |
| Schema | Critical indexes, constraints, and configs restored |
| Evidence | Auditable results without exposing secrets or sensitive data |
| Decision | Any FAIL on a mandatory requirement blocks restore acceptance |

## 16. Common Pitfalls

**Looking only at restore exit codes:** technical success does not guarantee complete application data.

**Comparing restored counts against a live source:** skews due to elapsed mutations; use a consistent recovery point and snapshot/manifest.

**Treating equal total counts as proof:** missing and duplicated records can cancel out; reconcile by subgroups, samples, and invariants.

**Sampling only the first 100 records:** misses shards, tenants, or boundary cases; use reproducible stratified sampling.

**Relying on raw byte checksums across serializer versions:** differing representations do not always alter semantics; canonicalize logical data before hashing.

**Running `SELECT COUNT(*)` across huge Cassandra production tables:** resource-heavy and destabilizing; prefer partition-scoped checks, manifests, or appropriate tools.

**Treating Redis `SCAN` as a consistent snapshot:** `SCAN` traverses a mutating keyspace and can repeat keys alongside TTLs, evictions, and topology splits.

**Counting Neo4j nodes without checking relationships:** graphs can still drop edges or connect wrong endpoints.

**Comparing projections before consumers replay:** mistakes convergence lag for data loss; reconcile at watermarks.

**Forgetting schemas and readiness:** complete documents without unique indexes, validators, or permissions can corrupt writes post-cutover.

**Putting raw sensitive data in reconciliation reports:** protect manifests, logs, and dashboards just like primary data.

**Accepting restores with implicit INCONCLUSIVE checks:** when key evidence is missing, mark inconclusive explicitly and resolve before acceptance.

## 17. Self-Check Questions

1. Why can two collections both holding 1 million records differ completely in post-restore completeness?
2. How do recovery point and RPO differ? When is losing data within an unrecovered window acceptable?
3. Why group counts by tenant, status, and time instead of counting the entire collection?
4. Why can SHA-256 digests of raw JSON differ between two drivers when fields share identical business meaning?
5. If 500 samples all match, can you guarantee zero records are missing out of 10 million? What raises confidence further?
6. Why is Cassandra `SELECT COUNT(*)` over a large table generally a poor first verification choice?
7. Does Redis `SCAN` guarantee a consistent snapshot? What kinds of discrepancies do TTLs introduce?
8. Why do matching Neo4j node/relationship counts not prove graph correctness?
9. Why reconcile Cassandra/Neo4j projections by offset or watermark after outbox replay?
10. When `PAID` orders have accurate counts and statuses yet lack payment confirmations, which verification layer catches it?
11. What data/evidence must be recorded so someone else can reproduce restore verification results?
12. A mandatory invariant fails while RPO is met and the restore command succeeded: what should the cutover decision be?

## 18. Operational Takeaways

Post-restore completeness verification must begin from a **reliably defined and recorded expected data point**. Then combine **grouped counts and aggregates**, **canonicalized sample matching**, and **business invariant checks** alongside schemas, event logs, and application read/write capability.

Across MongoDB, Redis, Cassandra, and Neo4j, each technology has distinct backup, restore, and reconciliation behavior. A sound strategy respects TTLs, partitions, replicas, graph relationships, projection convergence, and tool measurement limits. Declare a restore ready to serve only when **data evidence aligns with the recovery point, zero mandatory invariants fail, and the system passes all operational verification checks**.
