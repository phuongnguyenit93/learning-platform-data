# Read/Write Ratio, Record Size, and Access Distribution in NoSQL

A NoSQL database management system is often chosen to serve high data volumes or high traffic, yet knowing only that a system has “one million users” or “one billion records” is not enough to choose a storage layout. Two applications with the exact same record count may still require very different architectures: one reads user profiles continuously with rare updates; another ingests time-series events at high write rates; a third has a single product viewed simultaneously by millions of users.

To describe **workload requirements**, three aspects must be analyzed simultaneously:

1. **Read/write ratio:** How many read and write requests does the system execute per second, and what resources does each operation type consume?
2. **Record size:** How many bytes does each document, row, object, or item occupy, and how does size evolve over time?
3. **Access distribution:** Which keys, partitions, users, or time windows receive the most traffic; how skewed and bursty is it?

These three aspects are tightly coupled. The same 90% read share can run very lightly if most operations are small-record point lookups, yet become heavy if each read scans thousands of records. The same 10,000 operations/second can spread evenly across many partitions or concentrate onto a single hot key and cause contention.

## 1. Defining the Right Workload Unit

Before computing ratios, agree on **which layer operations are being counted at**:

| Unit | Meaning | Notes |
| --- | --- | --- |
| Application request | An HTTP/API call or user action | May trigger multiple database operations |
| Logical DB operation | A key lookup, query, insert, update, or delete | May touch multiple records and multiple partitions |
| Physical operation | Disk page read, cache read, WAL/commit log write, index update, replica transfer | Depends on engine, cache, indexes, and replication |
| Bytes | Data read/returned or written/transferred/stored | Cannot be inferred from operation counts alone |

For instance, a “view product page” API might read product info, inventory, regional pricing, and reviews; one HTTP request generates four or more data reads. Conversely, a single batch write command can insert hundreds of events into the DB. Thus, **API RPS does not automatically equal DB operations/second**.

A useful workload specification typically captures:

- **Operation types:** point read, filtered/range query, scan, insert, update, delete, batch.
- **Operations/second:** average, peak hour, and short-term burst peaks.
- **Scope:** cluster-wide and per collection/table, tenant, partition key, or geographic region.
- **Sizes:** bytes sent, stored record bytes, and actual bytes returned after projection.
- **Quality of service:** p50/p95/p99 latency, error rate, consistency requirements, data freshness.
- **Temporal profile:** daytime/nighttime, normal days/campaigns, growth trend, and seasonality.

These numbers must share **the same time window and counting method**. Never compare a daily average read rate against a single peak-minute write rate.

## 2. Read/Write Ratio

### 2.1. How to Calculate

Let:

- **R**: number of logical read operations per second;
- **W**: number of logical write operations per second, including inserts, updates, and deletes according to the chosen measurement definition.

Then:

~~~text
Read : write ratio = R : W
Read share = R / (R + W) × 100%
Write share = W / (R + W) × 100%
Total logical operations per second = R + W
~~~

For example, a service handling 8,000 reads and 2,000 writes per second has a **4:1** ratio, or **80% reads / 20% writes**. Always record absolute numbers too: a 4:1 ratio at 50 ops/sec behaves completely differently from a 4:1 ratio at 100,000 ops/sec.

When W equals 0, the workload is read-only during the measurement window; do not express R/W division as a finite number. Likewise, write-only workloads should be stated explicitly.

### 2.2. Common Workload Profiles

| Workload Type | Characteristics | Typical Design Impact |
| --- | --- | --- |
| **Read-heavy** | Reads far exceed writes; common in product catalogs, content, public profiles | Needs short read paths, query-aligned indexes, caching, read replicas where appropriate |
| **Write-heavy** | Events, logs, telemetry, or state changes written continuously | Needs well-distributed write keys, efficient write paths, batching where suitable, retention policies |
| **Mixed** | Both reads and writes are significant; e.g., shopping carts, active sessions, business transactions | Balance index overhead against writes; handle conflicts and consistency needs |
| **Burst/spiky** | Low average but sudden traffic spikes | Needs peak headroom, rate limiting/throttling, queues, autoscaling, and hot-key avoidance |

The read/write ratio is only **one indicator**, not a complete cost metric:

- A **point read** returning a 1 KiB document differs enormously from a query scanning 100,000 documents to return 10 results.
- An **insert** can differ in cost from an **update** that modifies multiple indexes or performs a contended conditional update.
- A **delete** may initially write only a tombstone before storage is actually reclaimed, depending on the engine.
- A single write command can trigger a commit log write, index updates, replica shipping, and later compaction.
- **Cache hits** reduce DB reads, while also causing the ratio observed at the API layer to differ from the ratio hitting the storage engine.

Therefore, build a **workload mix by operation type**, such as 60% point reads, 15% range queries, 5% scans, 15% inserts, and 5% updates, instead of stopping at “80% reads.”

### 2.3. Read Amplification and Write Amplification

**Read amplification** occurs when satisfying a unit of useful data requires reading/processing far more data. For example, a query returns only 20 KiB yet inspects 20 MiB due to missing indexes or scattered data.

**Write amplification** occurs when a small logical write results in multiple physical writes, caused by indexes, WAL, replication, compaction, or storage engine mechanics. Exact definitions and measurement methods vary across database engines.

There is no fixed amplification factor applicable to all NoSQL databases. Estimating resource needs requires measuring against actual query types, index configurations, storage strategies, cache hit rates, and replication settings.

### 2.4. How Does the Read/Write Ratio Influence Design?

In read-heavy systems, you can optimize via **known-key lookups**, **projections** returning only required fields, **caching** popular items, or **denormalization** to reduce query round-trips. In return, duplicating data across multiple structures can complicate writes and introduce synchronization challenges.

In write-heavy systems, avoid indexing every field because each write may have to update additional index structures. Choose a **partition key** that spreads write load, consider batching and buffering, and apply TTL/tiered storage if data has a short lifecycle.

In systems where both reads and writes are high, the pivotal question is often: immediately after a write, must the next read see the new value, or is a delay acceptable? **Strong consistency**, **eventual consistency**, conditional updates, and optimistic concurrency controls alter latency, throughput, and complexity. Never infer required consistency solely from the read/write ratio.

## 3. Record / Document Size

### 3.1. Defining Size

In NoSQL, a “record” can be a JSON/BSON document, a key–value item, a row in a wide-column store, a graph vertex/edge, and so on. Distinguish among:

| Concept | Example |
| --- | --- |
| **Logical data size** | Fields and values the application treats as one record |
| **Serialized size** | Bytes when encoded as JSON, BSON, protobuf, etc., including field names and structure |
| **Wire / transfer size** | Bytes over the network, possibly compressed or containing only projected fields |
| **Physical storage size** | Data plus metadata, indexes, versions, logs, overhead, and compression effects |
| **Cluster-wide capacity** | Physical data plus replicas, fragmentation, and operational headroom |

Do not equate a 2 KiB JSON payload with 2 KiB of disk space or 2 KiB per read. Databases may use binary encodings other than JSON, compress data, and return only a subset of fields.

Example product document:

~~~json
{
  "productId": "P-1042",
  "name": "Mechanical keyboard",
  "price": 1490000,
  "categoryId": "C-18",
  "stock": 24,
  "tags": ["mechanical", "wireless"],
  "updatedAt": "2026-11-14T08:00:00Z"
}
~~~

If each product also embeds its entire change history, review list, and images directly, document size can grow rapidly. One solution is separating **frequently accessed metadata** from **large or unbounded content**, fetching secondary parts only when truly needed.

### 3.2. Measure Size Distribution, Not Just the Average

Real-world record sizes are rarely uniform. Examine at least:

- **p50:** Half of all records are no larger than this size.
- **p95/p99:** The tail containing large records, which can impact bandwidth and tail latency.
- **Max:** The largest record; essential for checking engine, request, or network limits.
- **Distribution by type:** Product, user, order, and event records should not be lumped together unconditionally.
- **Growth rate:** Embedded arrays like access logs, comments, or cart items can bloat over time.

Suppose 99% of documents are just 2 KiB, while 1% reach 500 KiB. The mean is roughly **6.98 KiB**, more than three times the typical 2 KiB size. The system can suffer bandwidth spikes whenever those large documents are read concurrently, even while median latency remains low.

### 3.3. How Size Affects Throughput

Rough estimates:

~~~text
Useful read bandwidth/sec ≈ reads/sec × average bytes returned/read
Logical write bandwidth/sec ≈ writes/sec × average input bytes/write
New data volume/day ≈ new records/sec × bytes/record × 86,400
Retained volume ≈ generated data − deleted/expired data
~~~

These calculations describe **logical data volume**, excluding wasted scan bytes, network protocol overhead, indexes, replication, compaction, backups, and compression. If writes are predominantly **updates to existing records**, do not multiply total writes by record size and treat it as new storage growth.

To estimate storage, you can use:

~~~text
Logical storage = active records × average logical storage size
Replicated data ≈ data stored per replica × replication factor
Provisioned storage = replicated data + indexes + logs + overhead + headroom
~~~

For systems using erasure coding, tiering, or engine-specific storage accounting, replace the simple replication formula above with that system’s actual model.

### 3.4. What Problems Do Oversized Records Cause?

A large document can increase read/write latency, network transfer volume, cache memory consumption, and contention when multiple actors modify the same object. An ever-growing embedded list can hit a specific product’s document/item size limit; these limits vary across MongoDB, DynamoDB, Cassandra, and other engines, so verify against the exact version/service in use.

On the flip side, splitting an object into too many tiny records causes extra lookups, more round-trips, and harder atomic updates. A practical rule of thumb is **packaging by access pattern and data lifecycle**: data frequently read/modified together with bounded size can live together; large, rarely used, or unbounded parts should be considered for separation.

## 4. Access Distribution

### 4.1. What Is Read, and by Which Key?

Access distribution answers:

- Are accesses by **primary key**, by **tenant**, by time range, or by predicates on unindexed fields?
- What percentage of queries read a single record, a small group, or scan a large range?
- Which keys receive the most requests? What percentage of traffic does a small set of keys account for?
- Do reads and writes share the same distribution? Is a read-hot key also write-hot?
- Does load vary by hour of day, campaign, geographic region, or an object’s lifecycle?

In partitioned NoSQL systems, **cluster-wide request counts are meaningful only alongside distribution across partition keys**. A 20-partition cluster does not mean every partition receives 1/20 of the traffic.

### 4.2. Common Distribution Shapes

| Distribution | Manifestation | Risk or Consequence |
| --- | --- | --- |
| **Near-uniform** | Keys receive similar traffic | Relatively easy to balance and predict |
| **Skewed / Zipf-like** | A few keys are far more popular than the rest | Hot keys, cache hot spots, uneven partition resource usage |
| **Time-based** | Newest data is accessed heavily; older data decays | Risk of piling onto the “current partition” if key is date/hour |
| **Per tenant / region** | One large customer or region drives most load | A single partition or shared resource is dominated by a large tenant |
| **Event-driven / burst** | Viral products, flash sales, batch imports, scheduled jobs | Short-term peaks vastly exceed average load |
| **Key-range** | Sequential reads over a time window, value range, or position | Requires partition/sort keys supporting range queries; poorly modeled scans can be very costly |

Distributions also shift over time. A “cold” key today can become a hot key during a promotion. Thus, historical data analysis should be paired with abnormal event scenarios.

### 4.3. Recognizing Hot Keys and Hot Partitions

A **hot key** is a key receiving an abnormally high volume of traffic. A **hot partition** is a physical or logical partition carrying more load than it can process; even moderately warm keys can co-locate onto the same hot partition.

Example:

~~~text
10,000 reads/sec cluster-wide
├── 1 trending product: 4,000 reads/sec
└── Other products: 6,000 reads/sec
~~~

Even with hash partitioning to distribute keys evenly, **all reads for the same key** may still hit a single primary data location unless the system employs replicas, caching, or suitable read-distribution techniques. Simply adding more partitions does not necessarily solve a hot key.

Mitigation directions:

- **Hot reads:** Cache near the application or CDN where data semantics allow; serve reads from replicas if supported and consistency lag is acceptable; avoid re-fetching immutable data on every request.
- **Hot writes:** Spread independent records using high-cardinality keys; consider sharded counters, time bucketing, or shard bucketing where the domain permits, paired with accurate aggregation.
- **Large tenants:** Monitor per tenant, consider rate limits, isolation, or tailored partitioning strategies instead of letting one tenant monopolize capacity.
- **Range queries:** Choose keys and indexes so target ranges are read efficiently; avoid adding random shard suffixes blindly and forcing every range query to fan out cluster-wide.

Never add randomness to a partition key blindly: scattering writes can force reads, sorts, or transactions to query across many shards.

### 4.4. Metrics Describing Skew

Beyond average throughput, measure:

| Metric | Question Answered |
| --- | --- |
| **Top-1 / Top-10 / Top-1% keys** | What % of requests do a handful of keys absorb? |
| **Max throughput per partition** | Is the busiest partition overloaded even while the cluster overall has headroom? |
| **p95/p99 of ops/key or ops/partition** | How heavy is the tail of key/partition skew? |
| **Cache hit ratio per key / key group** | Is the cache actually absorbing hot read traffic? |
| **Latency and throttling per partition / tenant** | Are issues isolated to specific key groups? |
| **Seasonality and peak/average ratio** | How many times higher is peak hour than average? |

For example: if a system handles 100 million reads/day and 70% hit 1% of keys, assuming “100 million reads spread evenly across all keys” severely underestimates hot-spot risk.

## 5. Combining All Three Dimensions to Choose a Data Design

Good design decisions stem from **which operations occur most often, how much data each operation carries, and where those operations concentrate**.

| Workload | Read / Write | Record Size | Distribution | Design Considerations |
| --- | --- | --- | --- | --- |
| Product catalog | Read-dominant | Small metadata; descriptions and media can be large | A few products very hot | Optimize get-by-id, project needed fields only, cache popular items, separate large media |
| Telemetry data | Write-dominant | Small events, high count | Concentrated by device/time, bursty | High-cardinality write keys, batch ingestion, TTL, and time-range queries |
| Shopping cart | Both reads and updates | Small to medium, can grow | Hot per active user | Key by user/cart, conditional updates, control size and write conflicts |
| Order history | Read by user & time, written on creation | Contains multiple line items | Skewed by tenant/user, time-range queries | Keys aligned to read patterns, pagination, separate orders from status events |
| Real-time leaderboard | Very high reads and updates | Small records | A few ranks/entities extremely hot | Purpose-built query structures, consider precomputation, caching, incremental updates |

For instance, **embedding all reviews inside the product document** reduces the number of reads for a detail page, but causes the document to grow continuously and suffer constant updates. When reviews are numerous and product pages are viewed heavily, storing products and reviews separately—with paginated queries or precomputed aggregates—is usually easier to scale and control.

Conversely, splitting every product field into separate tables creates unnecessary round-trips. The guiding questions must be: “Which fields does the primary API need to return in one shot?” and “Which parts change independently?”

## 6. Worked Example: Workload and Capacity Calculation

Suppose a catalog service has the following baseline figures during a normal hour:

| Parameter | Assumed Value |
| --- | ---: |
| Point reads and queries | 4,800 ops/sec |
| Inserts, updates, deletes | 1,200 ops/sec |
| Average data returned per read | 2 KiB |
| Average logical input per write | 1 KiB |
| Share of writes creating new records | 25% of writes |
| Average size of a new record | 1 KiB |
| Short-term traffic spike | 3× normal baseline |
| Retention policy for new data | 30 days |
| Illustrative replication factor | 3 replicas |

**Step 1 — Classify the load.**

~~~text
R : W = 4,800 : 1,200 = 4 : 1
Read share = 4,800 / 6,000 = 80%
Write share = 1,200 / 6,000 = 20%
Peak total ops = 6,000 × 3 = 18,000 ops/sec
~~~

**Step 2 — Calculate useful payload transferred per second.**

~~~text
Read payload returned = 4,800 × 2 KiB = 9,600 KiB/s ≈ 9.38 MiB/s
Write input payload = 1,200 × 1 KiB = 1,200 KiB/s ≈ 1.17 MiB/s
~~~

These are application-level payload bytes. When sizing network capacity between app, database, and replicas, also account for protocol overhead, index/cache behavior, retries, and replication traffic. Spikes raise these numbers, though not necessarily every operation type scales by the exact same factor.

**Step 3 — Estimate new data growth if the assumed rate holds continuously.**

~~~text
New inserts per second = 1,200 × 25% = 300 records/s
New data per day = 300 × 1 KiB × 86,400
                 = 25,920,000 KiB ≈ 24.72 GiB
New data in 30 days ≈ 741.6 GiB ≈ 0.724 TiB
3 replicas of this data ≈ 2.17 TiB
~~~

This assumes the remaining 75% of writes only update or delete existing records, each inserted record averages 1 KiB, and data is retained for the full 30 days. Actual provisioned capacity must also factor in initial baseline data, indexes, storage overhead, snapshots/backups, retention mechanics, compression, size variance, and operational headroom. If traffic only occurs for a few hours per day, do not multiply peak-hour throughput directly by 86,400 seconds.

**Step 4 — Check for hot spots.** Suppose a single product receives 1,500 reads/sec on its own. Even though the cluster handles 6,000 ops/sec on average, the shard holding that product can still become a bottleneck. In that case, examine hot-key handling, cache hit ratios, per-shard latency, and distributed read strategies; never conclude the system has sufficient capacity merely because total throughput is below total cluster capacity.

**Step 5 — Translate calculations into engineering requirements.** The system must sustain an 80/20 mix at baseline, reach peaks of roughly 18,000 ops/sec under the stated scenario, tolerate hot product keys, and retain data under a 30-day policy. Specific p95/p99 latency targets, error budgets, consistency guarantees, and cost budgets must come from business requirements before declaring any design or database product sufficient.

## 7. Collecting Workload Data in Practice

### 7.1. Start from Business Actions

List the primary application flows: viewing details, searching, adding to cart, placing orders, recording events, updating status. For each flow, identify the DB operations generated, input/output sizes, query types, and keys accessed.

Example measurement table:

| Action | Operation | Frequency | Records Involved | Access Key |
| --- | --- | ---: | --- | --- |
| View product | Get by ID | 3,000/s | Metadata ~2 KiB | productId |
| Check stock | Get by ID | 2,000/s | State ~0.5 KiB | productId + warehouseId |
| Search products | Query by category | 800/s | Page of 20 results | categoryId + sort |
| Update stock | Conditional update | 400/s | State ~0.5 KiB | productId + warehouseId |
| Collect events | Batch insert | 100 batches/s | 100 events/batch | deviceId/timeBucket |

In the last row, **100 batches/sec corresponds to 10,000 events/sec**, yet the number of DB requests and how the engine meters operations depend on the batch-write API. Always track both batch rate and items per batch when estimating.

### 7.2. Observe Across Multiple Layers

Typically useful data sources include:

- **Application tracing and logs:** operation name, collection, anonymized/hashed key, byte counts, latency, retries, cache hits.
- **Database metrics:** read/write throughput, scan efficiency, data size, index size, IOPS, CPU, memory, replication lag, throttling, hot partitions.
- **Query profiler or slow query log:** expensive filters/sorts, scanned volume, query execution plan, returned counts.
- **Product analytics:** peak hours, campaigns, large tenants, behaviors driving traffic spikes.

Avoid exposing sensitive payloads when collecting workload telemetry: usually field names, sizes, operation types, and hashed/anonymized key identifiers suffice for distribution statistics.

Analyze data across **time windows** (such as minutes, hours, days), then group by query type, partition key, and tenant. Record both averages and peaks, since normal hours differ drastically from flash sales.

### 7.3. Workload Specification Template for Design Handoff

A concise specification can be written in YAML:

~~~yaml
workload:
  period: "peak-hour"
  operations_per_second:
    point_read: 4800
    range_read: 900
    insert: 300
    update: 800
    delete: 100
  payload:
    read_response_bytes:
      p50: 1024
      p95: 8192
      p99: 65536
    record_bytes:
      p50: 2048
      p95: 12288
      p99: 131072
  access:
    partition_key: "tenantId#entityId"
    top_1_percent_keys_read_share: 0.65
    largest_tenant_traffic_share: 0.20
    burst_multiplier: 3
  data_lifecycle:
    retention_days: 30
    expected_new_records_per_second: 300
  service_targets:
    read_p95_ms: 30
    write_p95_ms: 50
    consistency: "per-operation requirement"
~~~

The values above are **hypothetical data illustrating the structure**; they are not universal recommended thresholds for NoSQL. In real projects, document measurement methods, data sources, and collection environments. Note that different read types may have distinct sizes and latencies, so specify details per operation during design.

## 8. From Workload to Load Testing and Technology Selection

Design hypotheses must be verified using realistic workloads. Running the same operation count with uniformly random keys, fixed 1 KiB payloads, and zero range queries can produce flattering benchmark numbers while failing to reflect an application with hot keys, large documents, and data scans.

A meaningful load-test suite covers independent scenarios:

1. **Baseline:** Generate the actual read/write mix, sizes, and common queries.
2. **Traffic spike:** Ramp rate briefly and observe p95/p99 latency, errors, queuing, and throttling.
3. **Hot keys:** Keep total throughput constant while concentrating a share of requests onto a few keys/partitions.
4. **Size tail:** Include p95/p99 record sizes, not just average-sized records.
5. **Scale growth:** Test at projected data volume, tenant count, index count, and retention depth.
6. **Read-after-write:** Verify results satisfy business consistency expectations.

When comparing NoSQL storage approaches (key–value, document, wide-column, search-oriented, etc.), evaluate **dominant access patterns and measured limits** against each product’s capabilities. There is no blanket rule that “read-heavy always means document DB” or “write-heavy always means wide-column”: real behavior depends on partitioning, indexing, replication, query style, configuration, and provisioned resources.

## 9. Common Misconceptions to Avoid

| Misleading Claim | Accurate Understanding |
| --- | --- |
| “80% reads means writes don’t matter.” | 20% of a massive throughput can still be a heavy write load; updates and index maintenance have their own costs. |
| “Average record is 2 KiB, so every read costs 2 KiB.” | A query may fetch multiple records, only selected fields, or scan extra data. |
| “Hashing the partition key makes every partition balanced.” | An ultra-hot key or a huge tenant can still create a bottleneck. |
| “The cluster hits 50,000 ops/s, so any 50,000 ops/s workload works.” | Payload size, query pattern, key distribution, consistency, and bursts determine usable throughput. |
| “Writing 1,000 records/s means storage always grows by 1,000 records/s.” | Updates/deletes are not inserts; TTL, retention, and compression change retained volume. |
| “Adding an index always speeds up reads with no downside.” | Indexes consume storage, add write overhead, and sometimes fail to help mismatched query patterns. |

In NoSQL design, **the read/write ratio tells you what work the system performs; record size tells you how much data each job carries; access distribution tells you where and when that work concentrates**. Only by combining all three with latency, consistency, data lifecycle, and peak load do you gain a sound basis for choosing the data model, partition key, indexes, caching, and scaling strategy.
