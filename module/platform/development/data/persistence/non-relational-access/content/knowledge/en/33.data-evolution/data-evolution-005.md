# Creating or Replacing Indexes While the System Is Still Serving

## Context and Objectives

In a live NoSQL system, a change that appears purely performance-related can affect availability: building an index requires reading existing data, maintaining indexes during new writes, synchronizing state across nodes, and potentially causing the query optimizer to pick a different plan. Dropping an old index too early can suddenly slow down active queries or break query support altogether.

This lesson belongs to the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, focusing on Java applications accessing MongoDB (document), Redis (key-value with search), Cassandra (wide-column), and Neo4j (graph). The topic here is **planning, rolling out, and verifying index changes while the application continues serving users**, rather than index creation syntax alone.

After this lesson, you will be able to:

1. Distinguish building an index over existing data from serving queries while the index is building.
2. Design an **expand → verify → switch → contract** workflow for an index change with a safe rollback path.
3. Choose appropriate operations and readiness signals for MongoDB, Redis Search/Redis Query Engine, Cassandra SAI, and Neo4j.
4. Define observability criteria for latency, errors, I/O, disk space, replication, and write overhead before release.
5. Handle failures, abort rollouts, and revert to the previous query strategy without equating "create index command succeeded" with "users are safe."

## 1. Why Is Changing Indexes in Production a Migration?

Suppose an order service has 80 million records and a Java API:

```text
GET /tenants/t-17/orders?from=2026-01-01&limit=50
```

The query filters by `tenantId`, fetches orders after a timestamp, and sorts by `createdAt` descending. An older index solely on `createdAt` forces the database to scan many entries belonging to other tenants. The new design is a compound index `(tenantId ASC, createdAt DESC)`.

While the new index builds, users continue creating, updating, and canceling orders. The system must simultaneously solve four problems:

- **Correctness:** pre-existing records and records modified during the build must be accurately indexed; unique, partial, collation, and data-type conditions must match business rules.
- **Availability:** reads/writes continue within SLOs; some engines still require brief metadata or data locks.
- **Resource cost:** scanning data, building new index structures, syncing nodes, and maintaining two indexes increase CPU, I/O, RAM, disk, and write latency.
- **Reversibility:** application code can still use the old query path during transition; dropping the old index is deferred until evidence supports it.

An index is a **structure derived from source data** that can still enforce business rules: unique indexes enforce uniqueness, and TTL indexes trigger data deletion. Therefore, never treat index changes as harmless optimizations.

### Change Types to Distinguish

| Scenario | Typically Appropriate Action | What to Verify |
|---|---|---|
| Add a new index to speed up queries | Create index, wait for readiness, test query plans | Build load and write throughput |
| Change column order/fields of a compound index | Create new definition coexisting with old index **if engine permits** | Query planner and compatible queries |
| Add a unique constraint | Check duplicates, clean legacy data, and handle concurrent writes first | Constraint violations can fail the build |
| Add a partial index or change collation | Compare matched record sets and predicate semantics | Unexpected result sets or query plans |
| Add or modify a TTL | Verify retention policy, expiring records, and data recovery paths | Data may be deleted, not just indexed |
| Change search mechanism or index type | Check coexistence support, backfill behavior, and engine query syntax | May require a dedicated migration path |

## 2. Phased Safe Rollout Workflow

```mermaid
flowchart TD
    A["Assess: queries, indexes, SLOs, and data"] --> B{"Sufficient capacity and rollback path?"}
    B -- "No" --> P["Add capacity, fix data, or revise plan"]
    P --> A
    B -- "Yes" --> C["Create new index / prepare replacement structure"]
    C --> D["Monitor build and data synchronization"]
    D --> E{"Index ready and results accurate?"}
    E -- "No" --> R["Halt rollout, investigate, keep old queries"]
    E -- "Yes" --> F["Shift queries via canary then ramp traffic"]
    F --> G{"SLOs and query plans meet targets?"}
    G -- "No" --> R
    G -- "Yes" --> H["Observe over window and verify dependencies"]
    H --> I["Drop old index under control"]
```

### Phase A — Assessment and Baseline

Before executing DDL or search commands, record:

- **Query patterns:** predicates, sort orders, pagination, projections, limits; distinguish primary reads from replica reads.
- **Current indexes:** names, fields and field orders, types, unique, sparse/partial, collation, TTL, data types, and search analyzer configs.
- **Actual plans and costs:** records examined vs. returned, p50/p95/p99, connection pool wait times, requests/sec, write throughput.
- **Headroom:** free disk and growth buffer, CPU/IOPS, memory, replication lag, network, compaction/backfill, cache pressure.
- **Data constraints:** nulls/missing fields, unnormalized legacy data, duplicates, skewed tenants, write volume during build.
- **Rollback path:** whether current app code can still use the old index, whether `hint` hardcodes index names, and whether rolling back requires rebuilding.

Capture **query plans using representative parameters**, including small tenants, huge tenants, and wide time ranges. Testing only a small tenant often misses the worst-case query.

### Phase B — Resource Budgeting and Operational Guardrails

Index builds can evict working-set data from caches; write throughput can also drop because every mutation updates an additional derived structure. For large tables/collections, test on a production-scale clone with realistic distribution, choose a low-traffic window, and cap concurrent build jobs.

Set **stop thresholds** anchored to the service's SLOs and baselines. Illustrative example for a service with a < 200 ms read p95 SLO:

| Signal | Observe Before & During Rollout | Illustrative Stop Gate |
|---|---|---|
| API read p95/p99 | Compare against past 1–7 days same window | p95 exceeds 200 ms for 5 continuous minutes |
| Errors/timeouts | 5xx, query timeouts, pool exhausted | Error rate exceeds 0.5% for 5 continuous minutes |
| Writes & replicas | Write p95, queues, replication lag | Lag exceeds 5 seconds or grows uncontrollably |
| CPU, I/O, RAM | Utilization, IOPS, cache misses, queues | Hits allocated build budget ceiling |
| Disk/compaction | Free space, temporary files, backlog | Drops below pre-calculated safety buffer |
| Index state | Progress, usable state, build errors | Do not shift traffic before ready |

Numbers in the table are **exercise assumptions only**, not default thresholds for MongoDB/Redis/Cassandra/Neo4j. Operations teams must substitute actual error budgets, topologies, and recovery capabilities. Stop gates must pair with concrete actions: pause app rollout, throttle jobs if supported, cancel the build via engine-supported operations, or keep the old query path. Never assume an index build can be canceled instantaneously and safely in every state.

### Phase C — Expand: Build the New Structure First

When the technology permits two definitions to coexist, create `idx_v2` first while keeping `idx_v1`. Give new indexes clear, versioned names so audits and cleanup never rely on auto-generated names.

On technologies that **do not allow two definitions on the same attribute** or cannot change configurations directly, take a separate path: introduce a new column/field, build a new read table, run controlled dual-write/backfill, or schedule a degraded-query window. Never mechanically apply "create v2 then drop v1."

### Phase D — Verify Before Switching Reads

Switch only when **all three** conditions hold:

1. **Technical completion:** the engine reports the index ready to serve across relevant nodes/partitions; historical data has been backfilled per engine mechanics.
2. **Business correctness:** sample queries produce equivalent filtering, ordering, pagination, null/missing behavior, and tenant isolation; unique/TTL rules are verified separately.
3. **Operational benefit:** execution plans pick the expected index (or a better one), examined records and latency do not regress, and write throughput and resource usage remain within budget.

100% build completion or DDL returning success **does not automatically prove** good query plans. The optimizer might skip the new index, or the application might issue a slightly different query shape.

### Phase E — Application Switchover and Contraction

Roll out Java changes via canary—e.g., 1% → 10% → 50% → 100% traffic—with evaluation windows at each step. Percentages are illustrative; low-traffic environments need sufficient sample sizes. If the index serves a newly introduced query, put that query path behind a feature flag.

Keep the old index across at least one representative traffic cycle and the application rollback window. Before dropping it, check every client, background worker, reporting job, export job, query hint, and dashboard for dependencies. Continue monitoring after dropping it, as write cost, disk usage, and query plan choices can shift again.

## 3. MongoDB: Building Indexes While a Collection Serves Traffic

Modern MongoDB uses an optimized index build process: **brief exclusive locks at the start and end**, while the main phase interleaves reads and writes. Calling it "lock-free" is therefore inaccurate. Depending on version, replica set conditions, and write load, builds still exert substantial load. The legacy `background` option no longer creates a separate build mode in modern releases.

### Example: Compound Index for Order Listings

Assess first:

```javascript
db.orders.getIndexes();

db.orders.find({ tenantId: "t-17" })
  .sort({ createdAt: -1 })
  .limit(50)
  .explain("executionStats");
```

Create the new index while retaining the old one:

```javascript
db.orders.createIndex(
  { tenantId: 1, createdAt: -1 },
  { name: "orders_tenant_created_v2" }
);
```

Verify with realistic filter and sort predicates:

```javascript
db.orders.find({
    tenantId: "t-17",
    createdAt: { $gte: ISODate("2026-01-01T00:00:00Z") }
  })
  .sort({ createdAt: -1 })
  .limit(50)
  .hint("orders_tenant_created_v2")
  .explain("executionStats");
```

`hint()` is used here **to validate** the new index in a controlled query. When switching the application, also test plans **without forcing a hint**; hardcoding an index name in a hint can break the app if the index is dropped or renamed.

Signals to inspect in `explain` include `winningPlan`, `totalKeysExamined`, `totalDocsExamined`, `nReturned`, and `executionTimeMillis`. Do not conclude that every `IXSCAN` query is fast: if `totalKeysExamined` is many times `nReturned` or an expensive blocking sort remains, the design still needs tuning. Test with varied parameters and measure from the application, since one `explain` execution time is not an API latency percentile.

Java example using the MongoDB synchronous driver:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import java.util.ArrayList;
import java.util.List;

final class OrderQueries {
    // Run once by a migration/admin job, not on every API instance startup.
    static void createCandidateIndex(MongoCollection<Document> orders) {
        orders.createIndex(
            Indexes.compoundIndex(
                Indexes.ascending("tenantId"),
                Indexes.descending("createdAt")
            ),
            new IndexOptions().name("orders_tenant_created_v2")
        );
    }

    // Application queries continue running while the new index builds.
    static List<Document> latestOrders(
            MongoCollection<Document> orders, String tenantId) {
        return orders.find(Filters.eq("tenantId", tenantId))
            .sort(Sorts.descending("createdAt"))
            .limit(50)
            .into(new ArrayList<>());
    }
}
```

In real projects, applications run multiple replicas. Letting every replica create indexes at startup causes resource contention during deploys and obscures schema ownership. Manage index creation and removal via dedicated migration jobs with version tracking, logging, privileges, and verification gates.

**Observing MongoDB:** monitor `db.currentOp()` for active builds, CPU/I/O, temporary disk space, read/write latency, replica health, logs, and commit quorum status. In a replica set, MongoDB builds simultaneously on data-bearing members; index build commit quorum differs from transaction write concern. Do not arbitrarily switch to rolling index builds in production without a matching topology plan.

**Unique indexes:** before creating `{ email: 1 }` with `unique: true`, inspect duplicates, null/missing values, and concurrent writes. MongoDB checks both existing data and concurrent writes for violations before completing the build; the build will fail if duplicates remain. For sharded collections, also check shard-key uniqueness rules and cluster specifics. **TTL indexes:** confirm retention and backup policies first because TTL triggers automatic data deletion.

Only after confirming zero dependencies on the old index, run for example:

```javascript
// Illustrative command; replace name with the verified old index.
db.orders.dropIndex("orders_created_old");
```

## 4. Redis: Replacing Search Indexes Using Versions and Aliases

Plain Redis is a key-value store; it lacks general B-tree secondary indexes like an RDBMS. When using **Redis Search / Redis Query Engine**, you can define indexes over Hashes or JSON via `FT.CREATE` and switch queries via aliases.

Suppose data is stored under `catalog:<id>` Hashes with `name`, `category`, and `price` fields.

```text
FT.CREATE idx:catalog:v2 ON HASH PREFIX 1 catalog: SCHEMA name TEXT category TAG price NUMERIC SORTABLE

FT.INFO idx:catalog:v2

FT.SEARCH idx:catalog:v2 "@category:{laptop}" LIMIT 0 10
```

Creating the index initiates indexing of existing keys. For existing data, indexing can proceed **asynchronously**; initial searches against `idx:catalog:v2` may not yet cover the entire dataset. Use `FT.INFO` to monitor indexing progress (`percent_indexed`/`num_docs` depending on version) and compare result counts and samples against business expectations.

Once the new index serves accurately, repoint the alias queried by Java clients:

```text
FT.ALIASUPDATE catalog_search idx:catalog:v2

FT.SEARCH catalog_search "@category:{laptop}" LIMIT 0 10
```

`FT.ALIASUPDATE` switches the alias to the new index, replacing its previous target if the alias existed. This serves as the switchover point for requests **starting after the command**; it does not guarantee that concurrently executing requests observe a single atomic snapshot. Application code should query through `catalog_search` so rollback can point back to `idx:catalog:v1` after confirming that index remains valid.

Drop `idx:catalog:v1` only after an observation period:

```text
FT.DROPINDEX idx:catalog:v1
```

Note that `FT.DROPINDEX` **without `DD`** drops only the index structure; adding `DD` deletes the underlying documents as well and can cause data loss. Before switching, measure the extra RAM consumed by holding two indexes, indexing speed, `FT.SEARCH`/`FT.PROFILE` latency, and Hash update overhead.

If the system uses traditional Redis key-value without Search enabled, options include maintaining auxiliary sets/hashes or an external search service. That requires separate dual-write, backfill, and read-switchover designs; `FT.CREATE` cannot simply be applied to every Redis deployment.

## 5. Cassandra: Index Types, Partitioning, and Schema Agreement

Cassandra is optimized for queries routed by **partition key**. Secondary indexing does not fix poor partitioning or overly broad scans. Index types have distinct limits: legacy secondary indexes (2i) and **Storage-Attached Indexing (SAI)**, where SAI is supported in Apache Cassandra 5.0 and related distributions. Verify your exact version and existing index type before making changes.

Example adding an SAI index on a column of an existing table:

```sql
CREATE CUSTOM INDEX IF NOT EXISTS orders_customer_idx
ON shop.orders (customer_id)
USING 'StorageAttachedIndex';
```

This syntax illustrates Apache Cassandra 5.0; use it only when schema, column type, query shape, and data distribution truly fit. When creating on a populated table, account for indexing existing SSTables, new mutations, compaction, and per-node I/O load. Do not switch reads solely because the CQL command returned success; check index readiness via operational tools for your Cassandra version, **schema agreement**, build logs/metrics, and representative verification queries.

Crucially, **SAI does not support `ALTER INDEX`** to modify definitions directly. Cassandra documentation instructs dropping and recreating when configuration changes; some column/index types also disallow two competing definitions on the same column. Analyze whether the `v1/v2` pattern fits **your exact schema and engine**:

1. If you can add an index on a **different column** while keeping the old read path, build first and switch gradually per the general process.
2. If changing the definition **on the same column** without parallel builds, consider an alternate read column/table with dual-write/backfill or a planned maintenance window for drop/recreate and rebuild.
3. If changing the partition key or fundamental query shape, you usually need a **new query-driven table**; adding indexes does not replace data modeling.

In Cassandra, rollback may require rebuilding the old index; that is why you must assess data volume, load capacity, and recovery conditions beforehand. Avoid `ALLOW FILTERING` as a "patch" after dropping an index: it can turn queries into broad scans and destabilize the entire cluster.

## 6. Neo4j: Wait for ONLINE Status and Check PROFILE

Neo4j provides search-performance indexes such as range, text, point, and full-text. A new index typically transitions through `POPULATING` before reaching `ONLINE`; while `POPULATING`, it is not used for normal index-backed query execution.

Suppose an application query finds orders by tenant and time range. The old index may cover only `createdAt`; add a new composite index:

```cypher
CREATE RANGE INDEX order_tenant_created_v2 IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.createdAt);

SHOW INDEXES
YIELD name, state, populationPercent
WHERE name = 'order_tenant_created_v2'
RETURN name, state, populationPercent;
```

Once the index is `ONLINE`, measure actual execution plans:

```cypher
PROFILE
MATCH (o:Order)
WHERE o.tenantId = $tenantId AND o.createdAt >= $from
RETURN o
ORDER BY o.createdAt DESC
LIMIT 50;
```

Inspect access operators, intermediate row counts, database hits, and total elapsed time. If the plan still does not use the expected index, examine predicate shape, cardinality, statistics, index hints, property order, and Neo4j version. **Never assume creation success forces the planner to use it.**

Pitfall to avoid: giving a new name for the **same schema and index type** does not necessarily create two independent indexes; `IF NOT EXISTS` may no-op if an equivalent definition already exists. To replace an index, inspect `SHOW INDEXES` and schema/constraint conflicts rather than just changing a name suffix.

Once app code has switched and no dependencies remain on the old index, drop it by explicit name:

```cypher
DROP INDEX order_created_old IF EXISTS;
```

If the old index is **constraint-owned**, dropping it differs from dropping a standalone performance index; check the `owningConstraint` column and evaluate semantic impact before altering constraints.

## 7. Differences Across the Four Platforms

| Aspect | MongoDB | Redis Search / Query Engine | Cassandra (SAI) | Neo4j |
|---|---|---|---|---|
| Index unit | Collection, field/compound key | Hash/JSON by prefix/search schema | CQL table column, tied to memtable/SSTables | Label/type and property |
| Building over existing data | Collection scan; interleaved reads/writes with short locks | Asynchronous backfill of existing documents | Indexes existing data per index/SSTable mechanics; per-node load | `POPULATING` then `ONLINE` |
| Verification | `getIndexes`, `currentOp`, `explain` | `FT.INFO`, sample searches, `FT.PROFILE` | Schema agreement, build status/logs/metrics, tracing | `SHOW INDEXES`, `PROFILE` |
| Query switchover | Query planner or query/hint change | Alias via `FT.ALIASUPDATE` | Switch queries once index/read path is ready | Planner or controlled Cypher hint |
| Special concerns | Commit quorum, unique, TTL, sharding | Two indexes double RAM; `DD` deletes data | Partition keys, index types, alter limits | `POPULATING`, duplicate schema indexes, constraints |

**There is no universal "CREATE INDEX ONLINE" command** across all four systems. "Online" must be defined by actual behavior: during the build, which requests remain served, how much load increases, when existing data is fully indexed, and how to prove the index is actually used.

## 8. Testing Correctness and Performance with Representative Queries

A meaningful test suite exercises every data group and write stream:

| Test Group | Example Input | Expected Evidence |
|---|---|---|
| Legacy data | Orders created before index creation | Complete records, accurate sort and filter |
| Data written during build | Create/update/cancel orders mid-build | Post-readiness results match source |
| Skewed cardinality | Tenant with 10 orders vs. 10 million orders | No query path breaches SLOs |
| Time boundaries | Start/end of day, null timestamps, timezones | No boundary shift or ordering errors |
| Mutations | Updating indexed fields, deletes, TTLs if present | No "ghost" results; deletions follow policy |
| Constraints | Duplicate emails, missing values, invalid types | Uniqueness holds or build fails with clear reason |
| Mixed old/new app versions | Two Java versions during rolling deployment | Both query shapes supported and accurate |
| Node loss / high load | Replica/node lag, saturated I/O | Stop and recovery procedures per runbook |

For correctness testing, compare **ID sets** between old and new read paths over the same business scope; for ordered queries, compare ordering and pagination too. Do not compare total counts alone if missing records in one group can mask duplicates in another. Under continuous mutation, use snapshots/quiet windows or watermark-aligned checks for meaningful comparison.

### Measure End-to-End to the Java API, Not Just Database Commands

API latency percentiles capture network, pools, serialization, app-level filtering, and retries; database measurements cover only part of the path. Improved `explain` stats alone do not prove the product is faster.

Tag traces/metrics with **application version, query name, and index rollout phase**. For canaries, compare matching tenant tiers, payloads, and time windows; avoid comparing a tiny-data canary cohort against a heavy-data control group. Track query timeouts, error budgets, and write latency both during the build and after dropping the old index.

## 9. Handling Bad Scenarios and Rollback

| Scenario | Immediate Action | Rollback Path |
|---|---|---|
| Index build pushes load past threshold | Stop ramping traffic; throttle or cancel build per engine docs | Keep old query path; drop new structure only when safe |
| Unique index reports duplicates | Keep old constraint/app; find and clean conflicting data | Do not shift business logic to assume uniqueness |
| Redis Search has not finished indexing old data | Do not switch alias; keep monitoring or fix backfill | Alias still points to old index |
| Neo4j index not `ONLINE` or `FAILED` | Do not release queries relying on new index | Keep old index and queries |
| Cassandra cannot hold two definitions on same column | Halt parallel-index rollout | Use alternate table/column or planned maintenance window |
| New query regresses on a large tenant | Roll back feature flag/canary; capture query plan and samples | Retain old index until resolved |
| Old index already dropped before discovering dependency | Restore query path/definition per runbook; assess rebuild load | Instant rollback impossible; requires rebuild time |

**Rollback boundary:** reverting to an earlier Java version may not restore behavior if the old index has been dropped. Rebuilding an index can consume significant time and resources. For unique/TTL indexes, business side effects or deleted records may not be reversible merely by `DROP INDEX`. Therefore, contraction timing is a separate deployment decision requiring sign-off and an appropriate data recovery plan.

### A Compact Production-Ready Runbook

1. Record change ID, owner, topology, old/new index names, and dashboard links; capture baseline p95/p99, errors, write latency, and disk.
2. Verify engine version, permissions, dependent queries, constraint compliance in existing data, and capacity for both structures.
3. Launch migration via a single controlled job; log timestamps and results, avoiding auto-creation from every Java instance.
4. Monitor build/backfill until usable across the serving scope; run correctness tests and verify query plans.
5. Shift via canary with feature flags or aliases; ramp traffic while SLOs remain stable.
6. Observe through a full business cycle, audit remaining dependencies, then approve dropping the old index.
7. Archive final evidence: index state, query plans, latencies, errors, disk usage, and verified rollback procedures.

## 10. Case Study Exercise

A Java service on MongoDB serves 3,000 req/s for an order-listing API. The existing index is `{ createdAt: -1 }`. You need `{ tenantId: 1, createdAt: -1 }`. During testing, the new index finishes building, but write p95 jumps by 40%; the dev team wants to drop the old index immediately to save cost.

Answer:

1. Which metrics should be compared to determine whether the 40% write p95 increase came from temporary build load or from maintaining two indexes?
2. Why is build completion alone insufficient to accept the rollout?
3. Which queries must be audited before dropping the old `createdAt` index?
4. If an export reporting job uses `hint("orders_created_old")`, what happens upon dropping the index and what is the safe fix?
5. If the new index is unique or TTL, what extra preparation steps are mandatory?

**Answer hints:** compare write percentiles, throughput, CPU/IOPS, cache, and replica lag both during and after build; inspect `explain` and API metrics across multiple tenants; audit all queries sorting by `createdAt` **without** a `tenantId` predicate plus background jobs; remove/update hints before dropping; for unique handle duplicates, for TTL confirm retention and recovery. If maintaining two indexes breaches SLOs, slow rollout and revisit design; never drop the old index without mapping dependencies.

## 11. Key Practices to Remember

- Creating an index over live data is a **stateful operational change** that must be monitored until genuinely ready.
- The goal of a new index is **accurate queries and better SLOs**, not a DDL statement returning success.
- Whenever possible, create the new structure first, verify it, and only then switch reads and remove the old structure. Check coexistence support for your **exact index type and engine version**.
- Design rollback across the Java layer (feature flags, queries/hints), database layer (retained index vs. rebuild cost), and data layer (unique, TTL).
- Rely on evidence from real queries, real data, and continuous operational telemetry—especially for large tenants and concurrent writes.

## References

1. MongoDB, [Index Builds on Populated Collections](https://www.mongodb.com/docs/manual/core/index-creation/) — locking behavior, replica set index builds, commit quorum, and performance impact.
2. Redis, [Indexing](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/) and [FT.ALIASUPDATE](https://redis.io/docs/latest/commands/FT.ALIASUPDATE/) — backfilling existing data and switching index aliases.
3. Apache Cassandra, [CREATE CUSTOM INDEX](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/create-custom-index.html) and [Working with SAI](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/indexing/sai/sai-working-with.html) — syntax and SAI alteration limits.
4. Neo4j, [Create indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/create-indexes/) and [Show indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/list-indexes/) — `POPULATING`/`ONLINE` states and index observability.

Examples show common syntax for the cited versions; before running in production, confirm exact version behavior, managed/self-hosted service specifics, and cluster configuration.
