# Bloom Filters, Caches, and Read Path Components

In Apache Cassandra, a read query by **partition key** may look like fetching a single record, yet that partition's data can reside simultaneously in a **memtable** (in memory) and across multiple **SSTables** (immutable files on disk). Cassandra must locate the right data positions, merge versions, handle expired or deleted values, and only then return a result. Bloom filters, caches, and SSTable indexes help reduce lookups and I/O along this path.

For applications using **Spring Data Cassandra**, whether reading via `CassandraRepository`, `CassandraTemplate`, or raw CQL, lookups still pass through Cassandra's read path. Understanding the underlying components helps you design query-driven tables, choose sensible partition keys, and diagnose latency instead of only tuning Java code.

## 1. Placing the Read Path in Distributed Context

A read operation spans two distinct scopes:

1. **Distributed read across nodes:** the Java driver sends CQL to a **coordinator**. The coordinator identifies the replicas owning the partition and dispatches read requests to enough replicas per the **consistency level**. Depending on consistency, the coordinator may compare data/digests, reconcile differences, and perform read repair if needed.
2. **Local read inside a replica:** the replica looks up data in its memtable, caches, and local SSTables, then merges the relevant data versions to build its response.

**Bloom filters and key/row caches primarily optimize the local read path on a replica.** They do not decide which replicas own a partition and do not replace consistency levels.

The diagram below illustrates the conceptual flow; exact ordering and branches vary by version, SSTable format, query type, and cache state:

```mermaid
flowchart TD
    A["Spring Data Cassandra / Java driver"] --> B["Coordinator"]
    B --> C["Replica selected per consistency level"]
    C --> D{"Does row cache have matching data?"}
    D -->|Yes| E["Use valid cached data"]
    D -->|No or incomplete| F["Gather data from memtable and needed SSTables"]
    F --> G{"Bloom filter of each SSTable"}
    G -->|"Definitely absent"| H["Skip that SSTable"]
    G -->|"Possibly present"| I["Key cache (if applicable), or partition summary / index"]
    I --> J["Locate data offset; read Data.db"]
    J --> K["Merge cells, timestamps, tombstones, and TTL"]
    H --> K
    E --> L["Local read result"]
    K --> L
    L --> M["Coordinator reconciles responses from replicas"]
    M --> N["Result returned to application"]
```

Key point: **a memtable contains un-flushed changes, not necessarily the entire latest state of a partition**. For instance, the memtable may hold an update to `status`, while `total` still lives in an older SSTable. Reading accurately can require combining both.

## 2. Bloom Filter: Skipping Irrelevant SSTables

### 2.1. What Question Does a Bloom Filter Answer?

Each SSTable has a Bloom filter covering the set of **partition keys** contained in that SSTable. When reading a partition, Cassandra checks the filter to decide whether it needs to look inside that SSTable at all.

| Bloom Filter Result | Meaning | What Does Cassandra Do? |
|---|---|---|
| **Definitely not present** | The partition key is not in that SSTable | Skips index lookup and data reads for that SSTable |
| **Possibly present** | The partition key may be present, though not confirmed | Proceeds to locate the partition using other structures |

A Bloom filter can produce a **false positive**: reporting "possibly present" when the partition key is not actually in the SSTable. In that case Cassandra spends extra lookup work, yet never returns incorrect data solely because of the Bloom filter. With a properly functioning filter, there are **no false negatives**: a key truly present in an SSTable will not be skipped.

A Bloom filter **does not** tell whether a specific *CQL row* by clustering key exists, does not store column values, does not replace the primary key, and does not verify whether data remains live after tombstones/TTL. It filters strictly at the level of **partition key per SSTable**.

### 2.2. Example with Multiple SSTables

Suppose a replica has four SSTables and the application requests partition `customer_id = C42`:

| SSTable | Actually Contains C42? | Filter Result | Action |
|---|---|---|---|
| S1 | No | Definitely absent | Skip S1 |
| S2 | Yes | Possibly present | Look up S2 |
| S3 | No | Possibly present *(false positive)* | Look up further, then confirm absent |
| S4 | Yes | Possibly present | Look up S4 |

If Bloom filters are disabled or poorly tuned, Cassandra may inspect more SSTables. When **one partition spans many SSTables**, the Bloom filter cannot eliminate the SSTables that genuinely contain that key; compaction, partition design, and update patterns still heavily influence read cost.

### 2.3. Memory and False-Positive Probability

The `bloom_filter_fp_chance` setting specifies the target false-positive probability for **each SSTable**'s filter. Smaller values require more memory while avoiding extra I/O; larger values save memory while permitting more unnecessary lookups.

For an ideal Bloom filter holding `n` elements with target false-positive probability `p`, the approximate number of bits is:

\[
m \approx -\frac{n\ln(p)}{(\ln 2)^2}
\]

For example, with one million partition keys, `p = 0.01` corresponds to roughly 9.6 bits/key, or about 1.2 MiB for the filter's bit array. This is only a **mathematical estimate**, not an exact prediction of actual memory in a Cassandra table; real usage also depends on SSTable count, structure, and storage overhead.

Per Cassandra 5.0 documentation, the default `bloom_filter_fp_chance` depends on compaction strategy: typically **0.1 for LeveledCompactionStrategy** and **0.01 in other cases**. Inspect the actual table schema rather than assuming every cluster shares the same default. Bloom filters are stored in the `Filter.db` SSTable component and loaded into **off-heap memory** when used; do not treat this as ordinary Java heap usage.

Example table-level change:

```sql
ALTER TABLE sales.orders_by_customer
WITH bloom_filter_fp_chance = 0.01;
```

This change **does not immediately rebuild filters for existing SSTables**. New filters are built when new SSTables are written (via flush/compaction or appropriate rewrite operations). Consequently, performance metrics do not necessarily shift right after `ALTER TABLE`. Never trigger compaction or rewrites in production solely to test a hypothesis without assessing I/O and operational load.

### 2.4. When Should You Consider Tuning It?

- **Many reads for non-existent keys, high SSTable count, high-latency disks:** lowering false-positive chance *may* save I/O if off-heap memory is sufficient.
- **Infrequent reads, or tight memory with fast storage:** a higher false-positive ratio may be acceptable.
- **Queries slow due to oversized partitions, heavy tombstones, or cross-network replica waits:** lowering `bloom_filter_fp_chance` usually does not address the real bottleneck.

Bloom filter tuning must be driven by observed metrics, not a "smaller is always better" rule.

## 3. Caches on the Read Path

Three frequently confused components are the **memtable**, **key cache**, and **row cache**:

| Component | What Information Does It Hold? | Primary Benefit | Limitations |
|---|---|---|---|
| **Memtable** | Un-flushed mutations in replica memory | Accesses recently written data without disk reads for those mutations | Not guaranteed to hold full partition state; not a cache that lets you skip older data |
| **Key cache** | Partition location metadata inside SSTables, for SSTable formats that support it | Skips part of index/summary traversal | Does not hold row contents; still requires reading data, and benefits vary across SSTable formats |
| **Row cache** | Cached partition data or row slices per table policy | Avoids several SSTable access steps for "hot" data | Consumes more memory; effectiveness depends on read patterns, partition size, and write invalidation |

### 3.1. Key Cache: Knowing Where Data Lives

With the **BIG** SSTable format, when the Bloom filter indicates a partition *may* reside in the file:

- **Key-cache hit:** Cassandra retrieves the offset location from the cache, skipping the corresponding partition summary and partition index lookups.
- **Key-cache miss:** Cassandra scans the partition summary and partition index to find the data offset, and can populate the cache for subsequent reads.

Even on a key-cache hit, Cassandra still checks and loads the required data from the SSTable unless already satisfied elsewhere. **Key cache is not a CQL result cache.**

In newer Cassandra versions—especially **BTI (Big Trie Index) format SSTables**—indexing works differently from BIG; do not assume the `Summary.db → Index.db` flow or key-cache behavior applies identically. Modern Cassandra `key_cache_size` settings explicitly note their applicability to formats that use the key cache, such as BIG.

### 3.2. Row Cache: Keeping Hot Data, With Conditions

Row cache suits workloads where a subset of partitions/rows is read frequently and modified relatively rarely. A good cache hit avoids multiple index and SSTable accesses; in trade, caching data contents consumes far more RAM than caching partition offsets.

In CQL, the table-level `caching` option controls both cache types:

```sql
ALTER TABLE sales.orders_by_customer
WITH caching = {
  'keys': 'ALL',
  'rows_per_partition': 'NONE'
};
```

- `keys = 'ALL'`: enables key caching for mechanisms/formats that support it.
- `rows_per_partition = 'NONE'`: disables row caching for this table; this is the common setting unless evidence proves row caching helps.
- `rows_per_partition = 'ALL'`: caches eligible row slices per the version's mechanism; worth testing only when data is genuinely hot and compact.

**Table settings are not the whole configuration:** node-level cache limits in `cassandra.yaml` also govern whether caching operates and how much data it can retain. Parameter names, units, and defaults can differ across Cassandra versions; check the exact version deployed.

If partitions are very large, data mutates frequently, or queries read varying parts of a partition, row cache can burn memory with a low hit rate. Data updates also invalidate cache entries; never treat the row cache as an immutable snapshot.

### 3.3. Where Do Caches Sit Relative to Spring Data Cassandra?

`CassandraRepository` and `CassandraTemplate` are application-side APIs; they do not turn queries into key-cache hits or row-cache hits on their own. Distinguish:

- **Caches inside Cassandra nodes:** Bloom filters, key cache, row cache, and storage engine buffers.
- **Java driver caches/metadata:** such as prepared statements and connection metadata, reducing client/protocol overhead without replacing local reads.
- **Application caches (if added):** such as Spring Cache/Redis, with their own expiration and consistency rules.

A Spring endpoint returning faster after enabling application caching does not prove Cassandra's Bloom filters are performing better.

## 4. SSTable Components to Know

An SSTable consists of immutable data files plus accompanying metadata/index files. The names below describe the **traditional BIG format**; in **BTI**, certain index components become `Partitions.db` and `Rows.db`. Always check the actual SSTable format before analyzing low-level read mechanics.

| Component | Role on the Read Path |
|---|---|
| `Filter.db` | Bloom filter screening the SSTable's partition keys |
| `Summary.db` | Sampled entries from the partition index; narrows the search region without holding every partition key |
| `Index.db` | Maps partition keys to offsets in `Data.db`; may include structures aiding row lookups in wide partitions |
| `Data.db` | Holds actual partition data and rows/cells |
| `CompressionInfo.db` | Compressed chunk offset metadata when SSTable compression is enabled |
| `Statistics.db` | Metadata about the SSTable, timestamps, tombstones, clustering, compaction, and more |

**Do not assume Cassandra always opens and reads every file in the table above sequentially.** Many structures may already reside in memory, caches can bypass lookup steps, and the SSTable format directly dictates the access path.

During a **key-cache miss** on a BIG SSTable not filtered out by its Bloom filter, a useful mental model is:

1. Search near the target partition key in the **partition summary**.
2. Scan the **partition index** starting from that region to find the exact offset.
3. Consult compression metadata if needed, then read the relevant chunk in **`Data.db`**.
4. Extract only rows/cells matching clustering conditions and query bounds; then apply timestamps, TTLs, and tombstones when merging across sources.

The Bloom filter only helps decide **whether to attempt these steps for a given SSTable**.

## 5. Why Must Data Still Be Merged After Locating a Partition?

Cassandra uses an **LSM-tree-style** storage model: writes enter the memtable first and later flush to SSTables; old SSTables are never updated in place. A single partition can have multiple versions of the same cell across different SSTables.

Example:

| Source | Content Related to Order `O7` |
|---|---|
| Old SSTable | `status = 'CREATED'`, timestamp 100 |
| New SSTable | `status = 'PAID'`, timestamp 200 |
| Memtable | `delivery_note = 'Deliver during business hours'`, timestamp 220 |

The read result must merge valid mutations, apply timestamp rules, and account for tombstones/TTLs. Cassandra cannot return an SSTable's raw contents untouched just because a Bloom filter said "possibly present."

Tombstones create additional work: Cassandra may have to inspect multiple sources to ensure deleted data does not resurrect from older copies. Queries spanning multiple partitions, overly wide partitions, or large SSTable/tombstone counts can be slow even when caches and Bloom filters work properly.

Compaction merges SSTables and reduces overlapping data according to the configured strategy; this can lower the number of sources inspected, though compaction consumes CPU and I/O with characteristics specific to each workload.

## 6. Example from Cassandra Table to Spring Data Code

Suppose an e-commerce system needs to display the **20 most recent orders for a customer**. A query-driven table model is:

```sql
CREATE TABLE sales.orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    total decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
)
WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC)
 AND caching = {'keys': 'ALL', 'rows_per_partition': 'NONE'}
 AND bloom_filter_fp_chance = 0.01;

SELECT customer_id, created_at, order_id, status, total
FROM sales.orders_by_customer
WHERE customer_id = 11111111-1111-1111-1111-111111111111
LIMIT 20;
```

This structure has the following properties:

- `customer_id` is the **partition key**, so querying one customer routes directly to the replicas responsible for that partition; Bloom filters on each replica can screen SSTables by `customer_id`.
- `created_at` and `order_id` are **clustering columns**, defining how rows are ordered inside the partition; the Bloom filter **does not** filter separately by `created_at`.
- `LIMIT 20` caps returned rows, but does not guarantee low total I/O if there are many SSTables, tombstones, or an oversized partition.
- If a customer accumulates huge order volumes over years, consider **bucketing** by month/quarter alongside `customer_id` to bound partition size; the client must then query per bucket.

At the Spring Data Cassandra layer, a template query might look like this (assuming `OrderByCustomer` is properly mapped to the table and composite primary key):

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public class OrderQueryService {
    private final CassandraTemplate cassandraTemplate;

    public OrderQueryService(CassandraTemplate cassandraTemplate) {
        this.cassandraTemplate = cassandraTemplate;
    }

    public List<OrderByCustomer> latestOrders(UUID customerId) {
        Query query = Query.query(
            Criteria.where("customer_id").is(customerId)
        ).limit(20);

        return cassandraTemplate.select(query, OrderByCustomer.class);
    }
}
```

`CassandraTemplate` builds and sends the query via the driver; **Cassandra servers** still resolve replicas, read memtables/SSTables, and use Bloom filters/caches. If the application needs pagination, use Cassandra/driver **paging state**, not relational `OFFSET` semantics. Pagination does not substitute for a partition key and cannot automatically fix a poor table design.

The example table only illustrates the read path; in real systems, evaluate read/write workload, data distribution, TTLs, compaction strategy, and replication before choosing cache/filter settings.

## 7. Real-World Observability and Diagnosing Latency

Before changing configuration, determine whether latency stems from **queries/partitions**, the **local read path**, or **network/replicas**.

### 7.1. Key Metrics

```bash
nodetool tablestats sales.orders_by_customer
```

Depending on Cassandra version, `tablestats` reports or sorts by metrics such as:

| Metric | How to Read It and Questions to Ask |
|---|---|
| `SSTable count` | Are too many SSTables forcing a partition lookup across many files? |
| `Bloom filter false positives`, `Bloom filter false ratio` | Is the filter causing many unnecessary lookups? Evaluate alongside traffic volume and measurement window |
| `Bloom filter off heap memory used` | Does Bloom filter off-heap usage fit your RAM budget? |
| `Local read latency` | Is node-level read latency rising even before network overhead? |
| `Average/maximum tombstones per slice` | Are reads scanning too many deletion markers or expired rows? |
| `Compacted partition maximum bytes` | Are oversized partitions slowing reads or pressuring memory? |

Cumulative counters can be skewed by node uptime and reset intervals; compare **deltas over a time window** alongside matching query volume. Cache hit/miss rates can also be observed via metrics/JMX or cluster monitoring tools.

### 7.2. Using Tracing on Representative Queries

In `cqlsh`, you can enable tracing for a test query:

```sql
TRACING ON;

SELECT customer_id, created_at, order_id, status, total
FROM sales.orders_by_customer
WHERE customer_id = 11111111-1111-1111-1111-111111111111
LIMIT 20;

TRACING OFF;
```

Tracing helps reveal replica dispatch steps and certain local read operations. Enable it selectively during incident analysis; blanket tracing adds overhead. Interpret results in the context of **consistency level**, number of replicas contacted, and live workload during measurement.

### 7.3. Suggested Investigation Workflow

1. **Check whether the query filters properly by partition key.** Queries missing the key or using `ALLOW FILTERING` generally need a different optimization approach, not Bloom filter tuning.
2. **Check partition size and hotness.** Even with the right partition key, too many rows or concentrated access can create a hotspot.
3. **Inspect local read latency, SSTable count, tombstones, and compaction.** If data is scattered across many SSTables, investigate flush/compaction cycles and update patterns.
4. **Inspect false positives, off-heap memory, and cache hit rate.** Only test changing `bloom_filter_fp_chance` or row cache when metrics clearly indicate room for improvement.
5. **Compare Spring Data/driver latency against local read latency.** If local reads look healthy while requests are slow, inspect slow replicas, networking, timeouts, page size, consistency level, and application processing.

Measure under a realistic workload, record before/after baselines, and change one variable at a time to isolate root causes.

## 8. Common Misconceptions

| False Claim | Accurate Understanding |
|---|---|
| "Bloom filters return data or confirm a row exists." | Filters only exclude or retain **candidate SSTables by partition key**; locating and merging data happens in subsequent steps. |
| "A false positive makes Cassandra return wrong results." | False positives primarily cause **extra lookups/I/O**; Cassandra still verifies the key in indexes/data. |
| "If data is in the memtable, SSTables aren't needed." | A memtable may hold only partial mutations; older versions or other columns remain in SSTables. |
| "Key cache holds the queried orders." | Key cache (where applicable) stores **offset locations**, not result sets. |
| "Enabling row cache is always faster." | Row cache carries memory and invalidation costs; benefits depend on hot partitions, size, and access patterns. |
| "All Cassandra 5.x versions traverse `Summary.db → Index.db`." | That describes the **BIG** format; **BTI** uses a different index organization. |
| "Changing `bloom_filter_fp_chance` updates all SSTables immediately." | Existing SSTables only get new filters when rewritten. |
| "Spring Data Cassandra automatically optimizes all CQL queries." | Repositories/templates do not replace **query-driven table design** and bounded partitions. |

## 9. Self-Check

1. If a Bloom filter reports partition `P` is "absent" in SSTable `S`, does Cassandra still need to search `P` in `S`? **No**; that is a guaranteed exclusion from a valid filter.
2. If a Bloom filter reports "possibly present," can rows be returned immediately? **No**; Cassandra must consult indexes/data and reconcile relevant versions.
3. Why does a key-cache hit still involve I/O? Because the cache primarily stores **locations**, not partition contents.
4. Why might lowering the false-positive chance not fix a slow query? Because the bottleneck may be **wide partitions, tombstones, compaction, networking, or consistency level**.
5. A Spring Data service reads the 20 latest orders per customer: where should optimization start? **With the query and partition key**, then measure read stages and consider caches/filters once monitoring data supports it.

## References

- [Apache Cassandra — Bloom Filters](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/bloom_filters.html): meaning of false positives, off-heap memory, `bloom_filter_fp_chance`, and when changes take effect.
- [Apache Cassandra — Storage Engine](https://cassandra.apache.org/doc/stable/cassandra/architecture/storage-engine.html): memtables, SSTables, data/index components, and BIG vs. BTI differences.
- [Apache Cassandra — Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): `caching`, compaction options, and table configuration.
- [Apache Cassandra — cassandra.yaml](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html): node-level cache limits and SSTable format applicability.
- [Apache Cassandra — nodetool tablestats](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/tablestats.html): per-table metrics.
- [Apache Cassandra — Read Repair](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/read_repair.html): how coordinators handle replica discrepancies on the distributed read path.
