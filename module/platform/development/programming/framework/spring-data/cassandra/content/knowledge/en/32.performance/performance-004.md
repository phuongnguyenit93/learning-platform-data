# Reducing Columns Read, Bytes Transferred, and Partitions Accessed in Spring Data Cassandra

When optimizing an Apache Cassandra query, response time depends not only on the number of rows, but also on the **number of partitions accessed**, the **data that must be read and processed**, and the **bytes transferred between Cassandra and the application**. In Spring Data Cassandra, a call on `CassandraRepository` or `CassandraTemplate` ultimately becomes a CQL query executed by the Java Driver. Therefore, performance optimization starts with the table model and query shape, and only then moves to mapping and Java APIs.

This lesson belongs to the **Performance** chapter of the `SPRING_DATA_CASSANDRA` module. The goal is to learn how to return strictly the data needed by a screen or business flow, cap results, and organize tables by partition key—avoiding turning a small read into a scatter query across many nodes or a scan over an oversized partition. These principles connect directly to entity mapping, repositories, `CassandraTemplate`, CQL, paging, and Cassandra's distributed characteristics.

## 1. Separating the Three Optimization Levers

| Lever | Question to Answer | Typical Impact |
| --- | --- | --- |
| **Reduce columns read** (*projection*) | Which columns does the API actually need? | Reduces response data, object decoding/mapping work, and serialization cost |
| **Reduce data transferred** | How many rows and bytes does each request pull? Are paging/limits applied? | Reduces bandwidth, memory, client processing time, and connection pressure |
| **Reduce partitions accessed** | Does CQL constrain the full partition key? Are `IN`, indexes, or filtering expanding the read scope? | Reduces storage locations/coordinators involved, fan-out, and latency variance |

These three levers are related, yet **they do not substitute for one another**:

- Changing `SELECT *` to `SELECT id, title` can save many response bytes, but **does not fix** a query missing its partition key.
- Using `LIMIT 20` caps returned rows, but does not necessarily proportionally reduce rows/tombstones inspected or partitions accessed.
- Querying a single partition can still be slow if that partition is huge, packed with tombstones, or carries large payloads.
- Querying 20 small partitions can fit a controlled requirement; the absolute goal is not "always a single partition," but rather a **predictable and bounded partition count**.

A helpful mental model is:

`read cost ≈ partition lookup cost + in-partition scan cost + returned bytes + client processing/mapping cost`.

This is a qualitative model, not an exact latency formula. Replication, caches, compaction, consistency level, partition size, tombstones, network topology, and concurrent load can change results dramatically.

## 2. Running Example: Reading Customer Event History

A system needs to display the **50 most recent events for a customer on a given day**, showing only the timestamp, event ID, and title. Full content (*details*) and a binary payload are for the detail screen and are not needed in the list view.

A query-driven schema:

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS activity.events_by_customer_day (
    customer_id uuid,
    event_day date,
    event_time timestamp,
    event_id uuid,
    title text,
    details text,
    payload blob,
    PRIMARY KEY ((customer_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

This script illustrates the **table structure**. Replace datacenter names and replication factors to match your real topology; a replication factor of 3 is not suitable to run verbatim on a single Cassandra node.

In this table:

- The partition key is the pair `(customer_id, event_day)`. Those two values pinpoint **one logical partition** for reading a customer's events on a given day.
- `event_time` and `event_id` are clustering columns. They organize data inside the partition; `event_time DESC` supports reading newest events first.
- `title`, `details`, and `payload` are regular data columns. The list screen needs only `title` plus the identifier and timestamp columns.
- `event_day` acts as a **daily bucket**, bounding partition size if event volume is well distributed. Daily bucketing only fits if per-customer/day event counts neither create oversized partitions nor produce too many tiny partitions.

Data scope diagram:

~~~mermaid
flowchart TD
    Q["History page: customer A, date 2026-11-25"] --> K["Partition key: (A, 2026-11-25)"]
    K --> R1["Newest event"]
    K --> R2["Next event"]
    K --> R3["... up to 50 rows"]
    Q2["Query missing customer_id / event_day"] --> M["Multiple partitions or query unsupported by CQL"]
~~~

### Broad Read vs. Lean Read

**Broad read—use only if the business logic genuinely needs every column:**

~~~sql
SELECT *
FROM activity.events_by_customer_day
WHERE customer_id = ?
  AND event_day = ?
LIMIT 50;
~~~

**Targeted column read for the list screen:**

~~~sql
SELECT event_time, event_id, title
FROM activity.events_by_customer_day
WHERE customer_id = ?
  AND event_day = ?
LIMIT 50;
~~~

Both queries target the same partition and share the same row limit. The second query omits `details` and `payload`, avoiding sending potentially huge columns over the wire and avoiding mapping them into objects.

**Important nuance:** Cassandra is not a columnar store in the sense that selecting fewer columns always equals reading strictly those bytes from disk. Actual read cost also depends on storage layout, SSTables, caches, compaction, and tombstones. What is much more certain is that **less data is returned over the network and decoded**, while server-side I/O savings should be measured on a real workload.

## 3. Projection: Select Specific Columns Instead of `SELECT *`

`SELECT *` is convenient during development but introduces hidden cost when an entity carries large fields. If `payload` holds a file, long JSON, embedded thumbnail, or multi-KiB binary data, bandwidth cost can dwarf metadata.

An approximate size illustration:

- Each row carries ~2 KiB of `details + payload` unused by the list screen.
- One request reading 200 rows carries ~`200 × 2 KiB = 400 KiB` of excess raw data.
- 1,000 similar requests generate ~400 MiB of excess raw data, before protocol overhead, object allocation, and compression differences.

This illustrates order of magnitude only; actual bytes must be measured from real payloads and driver/transport telemetry. Latency cannot be deduced from byte counts alone.

### Organizing Read Models

Separate:

1. **The full data object** used for persistence or rendering the detail page.
2. **A summary read model** containing only the fields needed by the list view.
3. **A dedicated query** selecting strictly the columns for that read model.

Do not fetch the full entity and map it into a DTO in Java like this if your goal is saving bandwidth:

~~~java
// This approach may still load all entity columns from Cassandra.
List<EventEntity> entities = repository.findBy...(...);
List<EventPreview> previews = entities.stream()
    .map(e -> new EventPreview(e.getEventId(),
                               e.getEventTime(),
                               e.getTitle()))
    .toList();
~~~

Converting to a DTO at the end only shrinks the **outbound JSON API payload**; it does not make the preceding CQL query select fewer columns. Inspect the actual CQL emitted by your repository or template.

### Querying a Projection from a Spring App via `CqlSession`

Because Spring Data Cassandra builds on the DataStax/Apache Cassandra Java Driver, a service can inject the Spring Boot-managed `CqlSession` when low-level control over CQL and read-model mapping is needed:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;

record EventPreview(UUID eventId, Instant eventTime, String title) {}

@Service
public class EventPreviewReader {
    private final CqlSession session;
    private final PreparedStatement latestInDay;

    public EventPreviewReader(CqlSession session) {
        this.session = session;
        this.latestInDay = session.prepare("""
            SELECT event_time, event_id, title
            FROM activity.events_by_customer_day
            WHERE customer_id = ?
              AND event_day = ?
            LIMIT 50
            """);
    }

    public List<EventPreview> findLatest(UUID customerId,
                                         LocalDate day) {
        ResultSet result = session.execute(
            latestInDay.bind(customerId, day));

        List<EventPreview> previews = new ArrayList<>();
        for (Row row : result) {
            previews.add(new EventPreview(
                row.getUuid("event_id"),
                row.getInstant("event_time"),
                row.getString("title")));
        }
        return previews;
    }
}
~~~

This snippet uses Java 17 and Java Driver 4.x, suitable for many Spring Boot 3.x projects. `CqlSession` is managed by the Spring container; **never create a new session per request**. Prepared statements reuse parameterized CQL safely instead of concatenating parameter strings into queries. Date values use `java.time.LocalDate` for CQL `date`, and instants use `Instant` for `timestamp`.

In a `CassandraTemplate` or `CassandraRepository` flow, you can achieve the same effect via the query/projection APIs supported by your Spring Data Cassandra version. Always verify the actual CQL emitted: naming a method `findPreview` or changing the return type to a DTO **does not prove** the server stopped sending `details` and `payload`. For entity-based projections, also verify column mapping and primary key requirements in your version.

## 4. Limiting Rows and Bytes per Request

Reducing columns is not enough—you must also cap how many records an API is allowed to request. This query may be reasonable:

~~~sql
SELECT event_time, event_id, title
FROM activity.events_by_customer_day
WHERE customer_id = ?
  AND event_day = ?
LIMIT 50;
~~~

However, if the API lets clients pass `limit=1000000`, the data-reduction goal breaks down. Enforce an application-level ceiling on page size/limit, for example:

~~~java
int normalizedPageSize = Math.min(Math.max(requestedSize, 1), 100);
~~~

Choosing `100` is a **policy example**; tune it using real row counts, column sizes, and latency goals. In a partition with large events, 100 rows might still be excessive.

### `LIMIT` vs. Fetch Size / Paging

| Mechanism | Meaning | Common Mistake |
| --- | --- | --- |
| CQL `LIMIT n` | Caps total rows returned for the query | Assuming `LIMIT` always bounds partitions touched or server I/O |
| Driver page size / fetch size | Controls how many rows are fetched per driver page | Assuming page size is the total number of rows read |
| Cursor / paging state | Allows resuming from the next page via Cassandra paging | Trying to use `OFFSET` like in relational SQL |
| API response cap | Protects payload size and memory per request | Truncating a list after loading all data into memory |

CQL `LIMIT` and driver page size can work together: a query caps at 500 rows while the driver fetches pages of 100 rows at a time. **If the application iterates through the entire `ResultSet`**, the synchronous Java Driver automatically fetches subsequent pages; setting a page size alone does not guarantee only one page is transferred per HTTP request.

Example capping fetch size with Java Driver 4:

~~~java
var bound = latestInDay.bind(customerId, day)
    .setPageSize(20);

var resultSet = session.execute(bound);
// Iterating through resultSet may cause the driver to automatically fetch additional pages.
~~~

The example above still inherits CQL `LIMIT 50` from the earlier prepared statement. If an API should return **strictly one page plus a cursor for the next request**, manage the paging state using the appropriate Java Driver or Spring Data Cassandra API and consume only the desired number of rows. Never keep iterating unboundedly and slice down to 20 rows in the controller.

**Paging state** is tied to its matching query, bind parameters, policies, and compatible format/version; do not treat it as durable across arbitrary query or driver changes. Treat it as an *opaque* cursor and protect it against tampering or abuse when exposed externally.

### Avoid `COUNT(*)` Just to Show Total Pages

If a paginated API needs a "Next" button, prefer `Slice`/paging state or key-based cursors rather than running `SELECT COUNT(*)` across large datasets to compute total page counts as in many SQL systems. Counting large datasets can trigger substantial read work; Cassandra does not guarantee large-scale counts are `O(1)` metadata operations.

## 5. Reducing Partitions Accessed via Partition Keys

In Cassandra, the partition key determines where data lives. Queries supplying **all partition key components** typically let the driver/coordinator locate the target partition efficiently.

With our sample table:

~~~sql
PRIMARY KEY ((customer_id, event_day), event_time, event_id)
~~~

**Single partition, bounded:**

~~~sql
SELECT event_time, event_id, title
FROM activity.events_by_customer_day
WHERE customer_id = ?
  AND event_day = ?
LIMIT 50;
~~~

**Further restricting clustering keys for a range read:**

~~~sql
SELECT event_time, event_id, title
FROM activity.events_by_customer_day
WHERE customer_id = ?
  AND event_day = ?
  AND event_time < ?
LIMIT 50;
~~~

Constraining `event_time` narrows the slice read within the partition. Range predicates must follow CQL rules for clustering columns; in this table, the first clustering column is `event_time`.

**Example incompatible with the table's primary key:**

~~~sql
-- Missing customer_id and event_day to locate the partition.
SELECT event_time, event_id, title
FROM activity.events_by_customer_day
WHERE event_time >= ?;
~~~

Cassandra normally rejects queries lacking appropriate key restrictions, or requires an index if the schema supports one. Adding `ALLOW FILTERING` to force execution can inspect an unpredictable number of rows and partitions. Never treat `ALLOW FILTERING` as a performance optimization tool.

### Why `LIMIT` Cannot Rescue a Scatter Query

Suppose the requirement is "the 50 most recent events across **all customers**," while the table is keyed by `(customer_id, event_day)`. You cannot simply slap `LIMIT 50` onto a query without a partition key and expect Cassandra to find the 50 newest rows efficiently. The data is organized **by customer and day**, not as a global feed.

The solution may be a separate read model/table—such as `recent_events_by_tenant_day`—populated alongside writes using an intentional denormalization strategy. That new table must partition/bucket carefully to avoid creating a single global hot partition. Trade-offs include extra write cost, data synchronization, TTL alignment, and cross-table consistency models.

No single primary key is optimal for every query. Spring Data Cassandra cannot bypass that constraint with a repository method name.

## 6. Be Careful with `IN`, Multi-Bucket Reads, and Fan-Out

A query using `IN` on a partition key can touch **multiple partitions**; depending on CQL version and key shape, allowed syntax and operations also carry specific restrictions. For instance, an application reading 7 consecutive days should plan for reading up to roughly 7 daily buckets for a customer, rather than assuming "one query = one partition."

For the task "fetch the 50 newest events over the last 7 days for customer A," a clean and bounded strategy is:

1. Compute the list of up to 7 allowed days in the user's range.
2. Query daily partitions starting from the newest day.
3. Fetch bounded slices and merge results in chronological order.
4. Stop once 50 results are collected; avoid reading remaining days once full.
5. Cap concurrency and lookback window so fan-out never becomes unbounded.

This requires careful cursor logic: a single partition's paging state does not represent position across 7 partitions. The API cursor may need to encode the current day, tie-breaking sort keys, and that partition's paging state. Also define pagination consistency rules when new events arrive mid-scroll.

~~~mermaid
flowchart TD
    A["API: 50 newest events for customer A, 7 days"] --> B["Day 7: partition (A, D7)"]
    B --> C{"50 results collected?"}
    C -->|Yes| E["Return lean results + cursor"]
    C -->|No| D["Day 6, then Day 5..."]
    D --> C
    C -->|Range exhausted| E
~~~

**Trade-off between partition count and partition size:** overly wide buckets risk *wide partitions*, while overly narrow buckets increase partition counts and query round-trips. Choose day/hour/month buckets based on row/byte histograms per partition, TTL, read patterns, and real partition hotness. No single bucket size fits every system.

### Cap Concurrency

When multi-partition reads are unavoidable, do not fire thousands of parallel queries just to make it "faster." Unchecked concurrency can exhaust the driver's connection pool and in-flight request limits and overload coordinators. Increase concurrency gradually within explicit bounds while measuring `p95/p99` latency and timeout rates before scaling further.

## 7. Distinguish Few Returned Rows from a Healthy Partition

A large partition with many rows or tombstones can still be expensive to read even with `LIMIT 10`. For example:

- Short-TTL tables holding millions of events where queries touch older slices.
- Deleted data leaving tombstones behind before compaction cleans them up.
- One customer generating an abnormally high volume of events inside a single bucket.
- Queries filtering on non-key columns that force inspecting many rows.

This triggers read amplification and tombstone warnings. Also evaluate:

- Partition size and **tail distribution**, not just the mean.
- Rows/tombstones scanned relative to rows returned.
- Whether clustering keys align with filtering and sort order.
- TTLs, compaction strategy, and write/delete history.
- Whether the table holds large payloads that belong outside the list read model.

Splitting `payload` into a separate detail table keyed by event ID shrinks list-table row size and keeps heavy blobs off frequent list queries. However, weigh the extra read when users open detail views and the cost of keeping tables synchronized. Having one summary table and one detail table is a common Cassandra denormalization pattern when two access patterns have distinct needs.

## 8. Spring Data Cassandra: Choosing the Right API

| Scenario | Recommended API Approach | What to Verify |
| --- | --- | --- |
| Full-entity CRUD by key | `CassandraRepository`, `CassandraTemplate` | Table name, mapping, primary key, row count |
| List needing only a few columns | Explicit CQL projection/column list; Spring Data projections if supported by version | Emitted CQL is genuinely not `SELECT *` |
| Queries varying across valid predicates | `CassandraTemplate` with `Query` and criteria on partition/clustering keys | Predicates match primary key or index cleanly |
| Specialized read model or minimal mapping | `CqlSession` / prepared CQL via Spring-managed session | Bind variables, selected columns, paging, session reuse |
| Paginated dataset traversal | Appropriate Spring Data / Java Driver paging API | Cursor, page size, bytes returned, avoiding full in-memory buffering |

You can keep `CassandraRepository` for full-entity reads/writes while another component serves list endpoints using projections. Never add abstractions to "optimize" if they obscure the underlying CQL.

### Caution with Partially Loaded Entities

If you hydrate a full entity class from a `SELECT` that only fetched a subset of columns, unloaded fields may default to `null` or type defaults depending on mapping. **Never pass that partial object back to `save()` as a full entity**, or you risk overwriting unloaded columns with nulls/tombstones. Use separate read DTOs/projections for summary queries and keep full entity models for write paths.

### Excluding Fields in JSON Is Not Enough

Annotations like `@JsonIgnore` or controller-level entity-to-DTO mapping only affect **HTTP serialization**—they do not change which columns Cassandra returned to the driver. Layer-appropriate optimization requires inspecting the CQL.

## 9. Measure Impact Instead of Guessing

Optimization only counts with before/after numbers on the same workload and representative data. Record at least:

| Metric | Why It Matters |
| --- | --- |
| Query and API `p50`, `p95`, `p99` latency | Averages hide slow reads caused by hot nodes or wide partitions |
| Rows and total bytes returned | Verifies data-transfer reduction goals |
| Expected partitions/buckets accessed per operation | Detects fan-out from query design |
| Page size and actual pages fetched | Catches code accidentally consuming the entire result set |
| Read timeouts, unavailable errors, retries, driver errors | Evaluates extra load or unstable queries |
| Tombstone warnings, partition size, coordinator/server latency | Exposes storage cost even when the client receives few rows |
| Service JVM allocation, GC, memory, and CPU | Measures entity mapping and JSON serialization overhead |

**Not all metrics are enabled by default.** Depending on Java Driver version, Spring Boot/Micrometer setup, and cluster configuration, enable the relevant metrics or tracing. The number of partitions touched per operation must often be inferred from keys and fan-out logic, or captured via permitted tracing/diagnostic tools; do not assume the driver always exposes an exact aggregate metric out of the box.

In a test environment, you can run a sample CQL query with tracing enabled:

~~~sql
TRACING ON;

SELECT event_time, event_id, title
FROM activity.events_by_customer_day
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
LIMIT 50;

TRACING OFF;
~~~

Run this in `cqlsh` once the table and representative data exist. Tracing adds overhead, so use it selectively for analysis—never enable it broadly in production. Likewise, tracing `SELECT` on an empty table does not represent a populated workload.

### Fair Comparison Workflow

1. Pick a request with a concrete symptom: e.g., slow `p95` and large payloads on the event list screen.
2. Capture baseline CQL, filter predicates, row count, response size, partitions touched, and latency.
3. Change **one factor group**: `SELECT *` → explicit column list; re-measure on the exact same data distribution.
4. If still slow, inspect partition keys, wide partitions, tombstones, and fan-out; redesign the read model if needed.
5. Ramp load gradually; compare `p95/p99`, throughput, CPU, GC, and errors across multiple runs rather than one trial.
6. Verify correctness: confirm no required columns were dropped, ordering is intact, cursors work, and tenant authorization boundaries hold.

Single-node Testcontainers works well for verifying **CQL, mapping, paging, and selected columns**. It is insufficient to prove performance or fan-out behavior on a multi-node production cluster. Benchmarks must use topology, replication, consistency levels, network conditions, and data representative of the target environment.

## 10. Avoiding Misplaced "Optimizations"

| Common Pitfall | Why It Is Problematic | Better Solution |
| --- | --- | --- |
| `SELECT *` followed by mapping entity to DTO | Still transfers all columns from Cassandra | `SELECT`/projection with only needed columns |
| `LIMIT 20` on a query missing its partition key | Does not guarantee reading one partition; query may be rejected | Design tables for the query and supply the full partition key |
| Always raising page size to cut round-trips | Can spike bytes, heap usage, and per-page latency | Size pages using real row sizes and API requirements |
| Passing thousands of keys in `IN` | Heavy fan-out and bursty coordinator load | Bound key counts, batch cleanly, or introduce a read model |
| Using `ALLOW FILTERING` as a general pattern | Scans unpredictable amounts of data | Fix schema/query or evaluate an appropriate index with benchmarks |
| Putting all of a customer's data in one partition | Partition can grow huge or turn into a hotspot | Bucket by time or relevant context |
| Making buckets tiny across every table | Inflates partition count and multi-query merge work | Choose bucket size from real data distributions |
| `SELECT COUNT(*)` across partitions for pagination | Expensive reads and unsuited for offset pagination | Use paging state/cursors or a dedicated stats read model |
| Seeing fast single-node tests and assuming production is fast | Ignores replicas, network, concurrency, and cache behavior | Benchmark on representative topology and data |
| Truncating results in Java after fetching everything | Bandwidth and memory were already spent | Limit in the query and paginate deliberately |

### When Using Indexes

Secondary indexes or Storage-Attached Indexes (SAI, where supported by your Cassandra version/distribution) can help certain auxiliary queries, but they are not a default replacement for workload-driven partition-key design. Performance depends on predicate shape, cardinality, data distribution, selectivity, and topology. Benchmark real queries rather than assuming "an index avoids scanning many partitions."

## 11. Practice Exercises

### Exercise 1: Displaying Only Event Titles

An endpoint currently runs:

~~~sql
SELECT * FROM activity.events_by_customer_day
WHERE customer_id = ? AND event_day = ?
LIMIT 100;
~~~

The UI shows only timestamp, ID, and title. Should you add `@JsonIgnore` to `details` and `payload` to optimize the Cassandra query?

**Suggested Answer:** `@JsonIgnore` only affects JSON serialization at the API layer. Change the CQL query to `SELECT event_time, event_id, title ...` and return a dedicated read DTO/projection. Inspect the actual query generated by Spring Data to confirm the server only sends the needed columns.

### Exercise 2: An API Reading 30 Days

A report screen needs the 50 newest events across 30 days, but the API currently reads all 30 daily partitions, all columns, and all rows, then runs `sort` and `take(50)` in Java.

**Suggested Answer:** Query in newest-day-first order using a lean column projection and stop once 50 results are collected. Enforce strict limits on lookback, partition count, and concurrency. If the workload is heavy/frequent, consider a dedicated cross-day read model/table; cursors must track the active day/partition being traversed.

### Exercise 3: Small `LIMIT` Yet High Latency

A query with a full partition key and `LIMIT 10` is occasionally slow, especially for a few customers with millions of events and heavy TTL/deletes.

**Suggested Answer:** Check wide partitions, tombstones, clustering ranges, partition hotspots, compaction, and real workload shape. `LIMIT 10` does not guarantee the storage engine only inspects 10 records. Consider adjusting bucketing, TTL/deletion modeling, and the read path.

### Exercise 4: Overly Large Page Size

An endpoint sets driver page size to 10,000 on a table with 8 KiB payloads and a CQL limit of several thousand rows.

**Suggested Answer:** Estimate per-page payload size—it can become huge; trim columns or split out `payload`, bound page size by byte budget and real data, and measure heap/GC/`p95`. Driver page size only controls fetch chunks; it does not cap total rows if the caller keeps iterating.

### Exercise 5: Adapting Schema for a New Query

New requirement: "fetch the latest event by `event_id` without knowing the customer or date." Can you reuse `events_by_customer_day` by dropping the partition key constraint?

**Suggested Answer:** Do not rely on a query missing its partition key. Evaluate a dedicated lookup table/read model keyed by `event_id` (or a supported and benchmarked index solution), factoring in write/sync overhead. The current table is optimized for per-customer daily history.

## 12. Pre-Production Evaluation Checklist

- [ ] Each endpoint has a clear **access pattern**: filter keys, sort order, row cap, and returned columns.
- [ ] CQL queries project strictly the needed columns; large `payload` fields are never pulled accidentally for list views.
- [ ] Queries provide the appropriate partition key, or fan-out is deliberately designed, bounded, and measured.
- [ ] Partition sizes, hot partitions, tombstones, and TTLs have all been evaluated.
- [ ] `LIMIT`, page size, and cursors have explicit rules; code never fetches everything only to slice in Java.
- [ ] Entity/projection mapping cannot overwrite unloaded columns on save.
- [ ] CQL uses prepared statements and bind variables, never concatenating user input into queries.
- [ ] Bytes returned, rows/pages, `p95/p99` latency, timeouts, memory, and load levels have been measured.
- [ ] Functional tests are verified with Spring Data Cassandra; load tests run on a representative environment.
- [ ] When adding read models/denormalized tables, write amplification and cross-table consistency requirements are accounted for.

**Remember:** The three goals—**read fewer columns, transfer fewer bytes, access fewer partitions**—must be designed together. In Spring Data Cassandra, start from the access pattern and partition key; use CQL projections tailored to each read purpose; limit and paginate deliberately; and finally benchmark on representative data and topology before declaring a query faster.
