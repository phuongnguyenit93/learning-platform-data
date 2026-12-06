# Distinguishing in-memory processing from storage-backed processing

> **Orientation · DATA_PROCESSING** — When designing a data pipeline, you not only need to know **how to normalize, filter, transform, join, group, and aggregate**, but also decide **where to execute those operations**. You can load data into Java application memory and use Collections/Stream API; or you can let a database or a compute-capable storage system do most of the work. This choice affects memory, I/O, speed, scalability, error handling, and result reliability.

## 1. What Will You Learn?

After this lesson, you can:

1. Clearly explain the difference between **in-application-memory processing** (*in-memory processing*) and **processing at or through a storage system** (*storage-backed processing*).
2. Design the same reporting pipeline using Java Collections/Stream API and SQL queries; explain how data moves across each boundary.
3. Estimate resource-determining factors: input row count, group count, memory size, network/disk transfer volume, and scan count.
4. Choose an appropriate execution location for normalization, filtering, joining, and aggregation; understand when to combine both approaches.
5. Relate processing choices to batch, streaming, distributed processing, state management, backpressure, failure recovery, and result verification.

## 2. Two Ways to Place the Same Computation

Suppose a company has millions of orders in a database and wants to know **revenue of paid orders by date and region**. Each order has `orderId`, `customerId`, `day`, `amount`, `status`; the customers table maps `customerId` to `region`. The business calculations are identical: filter `PAID`, join region, group by `(day, region)`, count orders, and sum amounts.

**Approach A — in-application-memory processing:** the Java application reads required rows into `List`/`Map`, executes `filter`, `map`, `groupingBy`, `reduce`, and may write results back to storage. Intermediate objects live inside the Java process's memory space.

**Approach B — storage-backed processing:** the application sends a query with `WHERE`, `JOIN`, `GROUP BY`, `SUM` to the database. The database engine reads data pages, uses indexes or scans, computes within its own resources, and returns **the aggregated rows**. The application does not need to load every order into a `List`.

```mermaid
flowchart TB
    S[("Storage source: orders, customers")]
    subgraph A["Approach A: compute in Java application"]
        A1["Read records via JDBC / file"] --> A2["List / Map in JVM RAM"]
        A2 --> A3["Stream API: filter, join, group, sum"]
        A3 --> A4["Results"]
    end
    subgraph B["Approach B: push computation down to database"]
        B1["SQL: WHERE, JOIN, GROUP BY, SUM"] --> B2["Database engine computes"]
        B2 --> B3["Return only result rows"]
    end
    S --> A1
    S --> B1
```

The key distinction is **where computation runs and where intermediate state is kept**. Both approaches can use RAM and disk. Databases typically have RAM buffers, hash tables, sort areas, and temporary disk spill areas; Java applications can still read from disk, write files, and call databases. Therefore, "storage-backed processing" **does not mean every calculation runs directly on disk**, and "in-memory" **does not mean data is not durably stored somewhere**.

### Comparing Key Characteristics

| Criterion | In-application-memory processing | Processing via storage system with compute engine |
|---|---|---|
| **Execution location** | Java process (application heap, CPU) | Database/query engine over stored data |
| **Data path** | Reads records into application before computing most operations | Pushes predicates and computations to engine; returns needed result slice |
| **Intermediate state** | `List`, `Map`, objects, groups, and accumulators in JVM | Buffers, indexes, hash/sort/aggregate state, may spill to temporary storage |
| **Notable costs** | JVM RAM, object allocation, GC, transferring many rows over network | Source I/O, database CPU/memory, query locks, or resource contention |
| **Large data** | Easily exceeds heap if loaded whole; can use streaming reads/chunking | Has scanning, query planning, indexing, paging, spill mechanisms; still has limits |
| **Flexibility** | Convenient for complex Java logic and custom data structures | Strong for filtering, joining, sorting, aggregating supported by the engine |
| **Consistency** | Depends on read timing, multiple queries, and synchronization | Can use transactions/snapshots per database capability and isolation level |
| **Durability** | Process RAM can be lost on stop or crash | Committed data follows the system's durable storage mechanism |
| **Verification** | Easy to inspect intermediate steps on small sets | Easy to reconcile with COUNT/SUM queries and execution plans; must monitor skipped data |

**There is no rule that "one approach is always faster".** A `HashMap` over a few thousand rows already in RAM can be very fast; a well-indexed query can be far faster than transferring millions of rows over the network; a `GROUP BY` query without enough memory can still be slow due to temporary disk spills. Always measure **end-to-end time from read to result**, not just the `stream()` call duration or the SQL execution time alone.

## 3. Side-by-Side Example: Computing the Same Report

Establish shared rules so results from both approaches can be fairly compared:

- Inputs are **normalized**: uppercase customer IDs, `LocalDate`/`DATE` dates, non-negative amounts stored in exact decimal type, statuses using standardized values only.
- Select only orders with `status = PAID`; each order ID corresponds to one unique order.
- **Inner join** with a customers table having unique `customerId`: orders without a matching region are excluded from the report and must be tracked separately.
- Each `(day, region)` group outputs `orderCount` and `revenue`; amounts are summed in decimal arithmetic, never `double`.

| orderId | customerId | day | amount | status |
|---|---|---|---:|---|
| O-001 | C01 | 2026-11-01 | 150000 | PAID |
| O-002 | C02 | 2026-11-01 | 80000 | PAID |
| O-003 | C01 | 2026-11-01 | 100000 | CANCELLED |
| O-004 | C01 | 2026-11-01 | 50000 | PAID |
| O-005 | C99 | 2026-11-01 | 45000 | PAID |
| O-006 | C02 | 2026-11-01 | 10000 | PAID |

The customers table has `C01 → Bắc` and `C02 → Nam`; `C99` is absent.

Expected result under these rules:

| day | region | orderCount | revenue |
|---|---|---:|---:|
| 2026-11-01 | Bắc | 2 | 200000 |
| 2026-11-01 | Nam | 2 | 90000 |

### 3.1. Approach A: load data, use Collections and Stream API

This Java 17+ example can be saved as `MemoryReportDemo.java` and run standalone. Data is simulated in memory; in real applications, it is typically read from files, JDBC, or APIs beforehand.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.*;
import java.util.stream.Collectors;

public class MemoryReportDemo {
    record Order(String id, String customerId, LocalDate day,
                 BigDecimal amount, String status) {}
    record Sale(LocalDate day, String region, BigDecimal amount) {}
    record Key(LocalDate day, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.parse("2026-11-01");
        List<Order> orders = List.of(
            new Order("O-001", "C01", day, money("150000"), "PAID"),
            new Order("O-002", "C02", day, money("80000"), "PAID"),
            new Order("O-003", "C01", day, money("100000"), "CANCELLED"),
            new Order("O-004", "C01", day, money("50000"), "PAID"),
            new Order("O-005", "C99", day, money("45000"), "PAID"),
            new Order("O-006", "C02", day, money("10000"), "PAID")
        );
        Map<String, String> customerRegions = Map.of(
            "C01", "Bắc", "C02", "Nam"
        );

        // Filter, then inner join via in-memory Map lookup.
        List<Order> paid = orders.stream()
            .filter(o -> "PAID".equals(o.status()))
            .toList();
        List<Sale> joined = paid.stream()
            .flatMap(o -> Optional.ofNullable(customerRegions.get(o.customerId()))
                .map(region -> new Sale(o.day(), region, o.amount()))
                .stream())
            .toList();

        // Group by (date, region), counting and summing amounts together.
        Map<Key, Totals> report = joined.stream().collect(
            Collectors.groupingBy(
                s -> new Key(s.day(), s.region()),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    s -> new Totals(1L, s.amount()),
                    (a, b) -> new Totals(
                        a.count() + b.count(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        System.out.printf("input=%d paid=%d joined=%d groups=%d%n",
            orders.size(), paid.size(), joined.size(), report.size());
        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<Key, Totals> e) -> e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf("%s | %s | %d | %s%n",
                e.getKey().day(), e.getKey().region(), e.getValue().count(),
                e.getValue().revenue().toPlainString()));
    }
}
```

Expected output:

```text
input=6 paid=5 joined=4 groups=2
2026-11-01 | Bắc | 2 | 200000
2026-11-01 | Nam | 2 | 90000
```

Here, `List<Order>` holds all six orders; `List<Order> paid`, `List<Sale> joined`, and `Map<Key, Totals>` are intermediate results. `Stream API` expresses transformations cleanly, but does not automatically persist data durably or distribute work across machines.

**Resource characteristics:** with `N` orders, loading `List<Order>` typically requires memory scaling with `N` (*O(N)*); intermediate `List`s can also occupy an additional *O(N)* references/objects. The customer `Map` uses memory proportional to the customer count, and the group table uses memory proportional to distinct `(date, region)` pairs. Creating a `Stream` does not eliminate the cost of already-loaded data structures.

### 3.2. Approach B: let the database filter, join, and aggregate

With a relational database supporting standard SQL, equivalent data can be created as follows:

```sql
CREATE TABLE customers (
    customer_id VARCHAR(16) PRIMARY KEY,
    region VARCHAR(40) NOT NULL
);

CREATE TABLE orders (
    order_id VARCHAR(16) PRIMARY KEY,
    customer_id VARCHAR(16) NOT NULL,
    order_day DATE NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    status VARCHAR(16) NOT NULL
);

INSERT INTO customers (customer_id, region) VALUES
    ('C01', 'Bắc'), ('C02', 'Nam');

INSERT INTO orders (order_id, customer_id, order_day, amount, status) VALUES
    ('O-001', 'C01', '2026-11-01', 150000, 'PAID'),
    ('O-002', 'C02', '2026-11-01', 80000, 'PAID'),
    ('O-003', 'C01', '2026-11-01', 100000, 'CANCELLED'),
    ('O-004', 'C01', '2026-11-01', 50000, 'PAID'),
    ('O-005', 'C99', '2026-11-01', 45000, 'PAID'),
    ('O-006', 'C02', '2026-11-01', 10000, 'PAID');

SELECT o.order_day AS day,
       c.region,
       COUNT(*) AS order_count,
       SUM(o.amount) AS revenue
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
GROUP BY o.order_day, c.region
ORDER BY o.order_day, c.region;
```

The query produces **two result rows**, matching the report table above. The database chooses how to execute filtering, table reads, joins, and aggregation; the application receives only the final rows. If orders already live in the database, this approach typically avoids shipping every individual order to Java just to sum amounts. `DECIMAL(18,2)` represents money to two decimal places; displayed output may be `200000.00` and `90000.00` depending on the DBMS.

**Correctness note:** the example intentionally omits a foreign key from `orders.customer_id` to retain the unreferenced `C99` order and illustrate an inner join. In real systems, you can enforce foreign key constraints, validate ingested data, or handle unmatched orders explicitly. If the reference table contains multiple records per customer key, both SQL joins and multi-valued Java joins risk multiplying orders and total amounts; `PRIMARY KEY` on `customers` eliminates this risk.

When date or status criteria come from users, applications should use **prepared statements and bound parameters** rather than concatenating strings into SQL. Date-range predicates can be added directly in `WHERE` to read only needed data. `EXPLAIN`/execution plans, table statistics, and suitable indexes help assess how much data the database actually scans.

### 3.3. Reconciling Outputs and Record Counts

| Stage | Both approaches must explain |
|---|---|
| Input | 6 orders |
| `status = PAID` | 5 orders; `O-003` excluded |
| Inner join by `customerId` | 4 orders; `O-005` missing customer `C99` |
| Grouping | 2 `(day, region)` groups |
| Joined amount total | `200000 + 90000 = 290000` |
| Pre-join total of 5 PAID orders | `335000`; `45000` difference is the unmatched order |

The two approaches are **truly equivalent only when** reading the same input snapshot, using identical rules for filtering, normalization, joining, `NULL` handling, duplicate counts, and monetary precision. Never compare only the final two totals while ignoring records dropped in intermediate steps.

## 4. You Do Not Always Have to Load Everything into RAM

Between the two approaches lie many hybrid designs. Reading data from files or databases **row by row** reduces memory usage even when computations run in Java:

```text
File / ResultSet / message source
          │ read in small chunks
          ▼
   normalize → filter → lookup or join → update Map<key, total>
                                        │
                                        ▼
                               write grouped results
```

If you only need sums per group, there is no need to retain every record in a `List`. Instead, the application keeps one accumulator per grouping key. Example of updating a group in Java:

```java
// rows is a stream of records already normalized, filtered, and enriched with region.
// Map<Key, Totals> totals = new HashMap<>();
// for (Sale sale : rows) {
//     Key key = new Key(sale.day(), sale.region());
//     totals.merge(key,
//         new Totals(1L, sale.amount()),
//         (oldValue, newValue) -> new Totals(
//             oldValue.count() + newValue.count(),
//             oldValue.revenue().add(newValue.revenue())));
// }
```

The snippet above illustrates state updates using the `record` types defined in the earlier example; `rows` is a sequentially readable record source, **not necessarily a `List`**. With this approach, memory for aggregation scales with the **number of active groups**, not directly with total records processed. However, if every record has a distinct key, the group count can still approach the row count. Joining against a large customer table may need separate memory, keyed database lookups, or pushing the join down to the storage system.

For files, `Files.lines(path)` or `BufferedReader` can stream reads; streams/readers must be closed properly. For JDBC, fetch size, cursors, transactions, and buffering behavior depend on the driver/database: calling `ResultSet.next()` does not guarantee the entire result is streamed with low memory. Before designing, inspect configurations and measure actual heap usage.

**Distinguishing three easily confused ideas:**

| Term | Meaning in this lesson | Do not infer |
|---|---|---|
| Java `Stream API` | A chain of operators on a data source, processing elements on demand | Automatically a real-time event system |
| Row-by-row file/JDBC reading | Bounds how many records are held simultaneously in the app | Needs zero memory for grouping, sorting, or joining |
| Streaming system | Processes continuous event streams, may manage state, windows, and checkpoints | Every computation runs solely in RAM or never touches disk |

## 5. Where Should Transformations Sit in a Pipeline?

A real pipeline typically spans multiple layers: reading data from storage, computing part of the work in a query engine, pulling a smaller subset into Java for specialized business logic, and writing results back to storage.

| Task | Typically suitable location | Questions before choosing |
| --- | --- | --- |
| **Filter by date/status/column** | Push down to SQL `WHERE` or file readers supporting predicate pushdown | Does it reduce rows read/transferred? |
| **Select only needed fields** | SQL `SELECT` or projection pushdown | Are we transferring large columns unused by the report? |
| **Simple normalization** | SQL expressions or Java `map()` | Is the rule consistent and shared with other systems? |
| **Large table joins** | Database/query engine or distributed engine near storage | Is the key unique? What are data distribution and indexes like? |
| **Grouping and `SUM`/`COUNT`** | `GROUP BY` in database if data resides there | Does the engine have capacity and return fewer rows? |
| **Custom Java logic** | Java after reducing dataset size, or controlled UDFs | Can it be expressed accurately, tested, and reused in the engine? |
| **Writing reports** | Target storage, with unique keys and idempotent updates | Will reruns create duplicate records? |

### Why Reduce Data Before Network Transfer?

Suppose 10 million orders cost an average of 200 bytes per record transferred to Java. Raw data alone is roughly **2 GB** before protocol and object overhead. If a query groups them into 200 rows, the data returned to the application is drastically smaller. Still, **the database must perform the work of reading/computing over the original data**; we save network transfer and application memory, rather than eliminating all compute cost.

Conversely, if an application must run complex Java calculation models on a few thousand pre-filtered records, loading that small dataset into RAM for processing can be easier to develop and test. Measure realistically at target scale and latency goals, rather than choosing out of habit.

### Do Not Query Per Element

A common pitfall: reading `N` orders into Java, then issuing one SQL query **per order** to fetch customer region (*N+1 queries*). When `N` is large, network round-trips and repeated query overhead become severe. Where appropriate, use SQL joins, load small reference tables once into a `Map`, or batch key lookups with an explicit caching policy.

## 6. Memory, I/O, Durability, and Consistency

### 6.1. Data Volume and State Size

Distinguish **input volume `N`** from **active group/key count `K`**:

- Full-data `List`: memory generally grows with `N`; Java object, string, and array overhead can exceed raw file size.
- Streaming read + aggregation: no need to hold every order, but memory is needed for `K` accumulators; `K` can still be huge if keys are overly granular.
- Large sorts or joins: typically need buffers, hash tables, or temporary workspace; databases and distributed engines can **spill** from RAM to disk when memory is insufficient.
- When working with big data, observe peak memory, GC, bytes read/written, shuffle data, latency, and group counts; do not guess from API names.

### 6.2. Durability and Rerunnability

An in-RAM `Map` is lost if the process dies before saving/checkpointing. A database persists committed data according to its durability guarantees, but that **does not automatically ensure** a multi-system read → compute → write pipeline completes atomically or exactly once.

For example, a job finishes computing Nov 1 revenue and writes the result, but loses connection before receiving confirmation. Rerunning with an `INSERT` could produce two report rows. One remedy is using a **unique report key** `(day, region)` and `UPSERT`/replacing the run's output per the data contract; when history is needed, include an appropriate `snapshotId` or `runId`.

### 6.3. Snapshots and Data Mutating During Reads

If an application queries page 1 at 10:00 and page 2 at 10:05, source data may have changed in between. Reading at two different points in time can yield inconsistent reports or skip/duplicate rows under offset pagination. Databases may support **transaction isolation**, snapshots, or versioned queries; mechanisms and guarantees vary by system. When processing files, specify a file-set version/manifest. For verification, record the exact source and data range consumed.

### 6.4. Normalization Must Be Consistent Between Java and Storage

Several differences can cause the two approaches to yield different outputs even when formulas look identical:

- **Strings:** `trim` rules, case sensitivity, collation, and character comparisons can differ; codes like `" c01 "` must follow a shared contract.
- **`NULL`:** `SUM` typically ignores `NULL` while `COUNT(*)` counts rows; Java must explicitly decide whether nulls are valid and counted.
- **Money:** use `BigDecimal`/`DECIMAL` with matching rounding and scale rules; `double` introduces binary precision errors.
- **Time:** `Instant` and `LocalDate` are not equivalent; when deriving report dates from timestamps, specify the business time zone.
- **Join keys:** duplicates, missing keys, format mismatches, and reference-table update timing can all alter revenue.

## 7. Relating Batch, Streaming, and Distributed Processing

**Batch vs. streaming describes how data arrives and when it is processed**; **in-memory vs. storage-backed describes where execution runs and state is stored**. These two pairs of concepts can be combined.

| Model | Example placement of computation and state |
|---|---|
| **Batch in Java** | Nightly read of a finite order set into a `List`, `groupingBy`, and write report |
| **Batch via storage** | Run `INSERT INTO report ... SELECT ... GROUP BY ...` in a database or data warehouse |
| **Streaming with in-RAM state** | Receive `PAID` events, update totals in a `Map` per region and window; needs checkpoints for recovery |
| **Streaming with state backend** | Continuous processor maintains state in a backend supporting checkpoints, out-of-RAM storage, or key partitioning |
| **Distributed batch/streaming** | Multiple nodes partition data by key, compute local partials, and merge results; must manage shuffle, node failures, and consistency |

In streaming, an event stream **has no natural endpoint**. You cannot wait for all events before reporting; typically you group by **time windows** (e.g., five minutes), maintain state per `(region, window)`, and define rules for late-arriving events. **Event time** is when the business event happened; **processing time** is when the system processes it; **watermarks** help decide when a window can emit results given a chosen lateness tolerance.

When sources arrive faster than processing or state storage capacity, you need **backpressure**, appropriate batching, concurrency limits, and monitoring of latency and queue sizes. Streaming engines can checkpoint and recover state, yet you must still specify how duplicate events, output rewrites, and update/cancellation events are handled. Using the Java `Stream API` on a `List` does not solve these requirements on its own.

## 8. Choosing an Approach for Specific Scenarios

| Scenario | Reasonable starting direction | Reason |
|---|---|---|
| A few thousand records from an API needing complex Java rules | Process in Java memory | Data fits in memory, logic is easy to write and test |
| Tens of millions of rows already in a database needing `WHERE + JOIN + GROUP BY` | Push computation down to database | Reduces data transferred to the app, leverages query engine |
| File larger than RAM, but totals only over a few dozen keys | Streaming read, keep per-key accumulators | Memory depends on group count, no need for full `List` |
| Data across multiple sources needing enrichment and custom business checks | Hybrid pipeline design with clear boundaries | Each operation runs where its data and suited tools live |
| Report updated every few seconds from continuous events | Streaming with state/windows and result sink | Requires incremental calculation, late/duplicate handling, and recovery |
| Data exceeding a single machine with a tight deadline | Distributed processing engine with measurement | Can parallelize computation while accepting coordination/shuffle costs |

Before deciding, determine **scale `N`, group count `K`, filter selectivity, data locality, latency SLA, consistency requirements, and rerunnability**. Then test on representative data and measure read, transfer, compute, and write costs. A hybrid approach is often effective: **filter/join/aggregate the bulk in the database → pull small results into Java for specialized rules → write idempotently rerunnable reports**.

## 9. Verifying Pipelines Regardless of Execution Location

Fast calculation means nothing if data is missing or double-counted. When porting from Java to SQL (or vice versa), preserve these checks:

1. **Fixed inputs:** use the same snapshot/date range and customer table; log source record counts and duplicate keys.
2. **Normalization and validation:** track malformed rows, missing fields, invalid date/amount formats; never silently drop them.
3. **After filter:** count `PAID` orders and compare against kept orders; 5 in the example.
4. **After join:** count unmatched keys and multi-match keys; in the example, 1 `C99` order did not match, leaving 4 orders.
5. **After aggregate:** `SUM(orderCount)=4`, `SUM(revenue)=290000`; each group matches between Java and SQL.
6. **When writing results:** verify unique keys, ensure rerunning on the same snapshot produces equivalent results without duplicating rows.
7. **In operations:** monitor peak heap, GC, rows transferred, slow queries, disk spill, retry counts; for streaming add lag, watermarks, and state size.

If switched to a **left join**, order `C99` can be kept in an `UNKNOWN` group depending on defined rules; total revenue may rise to `335000`. That is a **change in business contract**, not a bug in SQL or Java. Similarly, deduplicating by `orderId`, changing date assignment, or changing the reference customer set can legitimately change the report.

## 10. Self-Practice

1. There are 8 million orders in a database, and only 1% belong to the report date. Will you filter in the database or after loading into Java? Which metrics should you measure to verify your choice?
2. You have a 100 GB file but only need to sum revenue across three regions. Is it mandatory to create a `List<Order>` holding the entire file? Which data structures must still exist in memory?
3. Suppose record `C99` is added to the customers table while the pipeline is running. How can two runs accurately reconcile against the same data source?
4. The customers table has two rows for `C01`. What happens to `SUM(amount)` after joining? What check detects the cause?
5. In streaming, why can in-RAM state without checkpoints lose results after a process stops? How must state recovery and output writing coordinate to limit double-counting?

**Key takeaway:** Every pipeline moves data through **normalization → filtering → transformation → join → grouping → aggregation → verification**. **In-memory** processing and **storage-backed** processing are two ways to organize where those steps execute. Choose based on data contract correctness, input and state sizes, I/O cost, latency requirements, fault tolerance, and actual system characteristics—not solely by technology name.
