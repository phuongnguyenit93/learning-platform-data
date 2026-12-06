# Computing Top K and Aggregated Reports on Large Datasets

## 1. Practice Problem and Output Objectives

In the **DATA_PROCESSING** module, we build pipelines to **normalize, filter, transform, group, join, and aggregate** using Java Collections and the Stream API, and then examine how to operate them in **batch, streaming, and distributed processing**. This exercise combines those skills into a very common requirement: **finding the top K highest-revenue products and producing a regional revenue summary report over a large dataset**.

Suppose a sales system has millions of transaction lines. Each line is **an independent sales line** containing region, product code, payment status, and amount. The report must:

1. **Normalize** region codes, product codes, and statuses.
2. **Filter** only paid lines: `PAID`.
3. **Group** and compute line count and total revenue by product.
4. Retrieve the **top K products** by total revenue, with an explicit tie-breaking rule.
5. Simultaneously produce a **regional summary report** (line count and total revenue).
6. **Reconcile** monetary totals across reporting branches; never allow arithmetic overflow, silently dropped lines, or double counting.
7. Bound memory and resources at large scale; know when to push aggregation down to a database or distributed engine.

### What You Will Learn

After completing this exercise, you can:

- Distinguish finding the top K **largest individual transactions** from finding the top K **product groups with the highest total revenue**.
- Use `HashMap` to aggregate and a `PriorityQueue` configured as a bounded size-K min-heap to rank results.
- Design a **deterministic** comparator when multiple groups tie.
- Stream data line by line rather than loading an entire file, understanding that memory still scales with the **number of distinct keys**.
- Build two reporting branches from the same data stream and verify their consistency.
- Avoid incorrect top K selection across partitioning, shuffling, joins, or stateful streaming.

> **Scope:** this lesson uses a **bounded batch** to present the core algorithm, then extends to windowed streaming and multi-worker environments. Java code does not become a distributed system merely by calling `parallelStream()`.

## 2. Data Contract and Business Semantics

The source file is a simple CSV with exactly four fields:

```csv
region,productId,status,amountVnd
HN,P01,PAID,120
HCM,P02,PAID,200
HN,P01,PAID,80
DN,P03,PAID,200
HCM,P02,PAID,50
HN,P04,PAID,200
DN,P03,PAID,50
HCM,P04,PAID,50
HN,P02,PAID,50
DN,P05,PAID,150
HCM,P01,PENDING,999
HN,P03,CANCELLED,600
```

This consists of **12 sales event lines**, of which 10 are accepted and 2 are excluded by status. The sample unit is **whole VND** without decimals. Column names and values are for practice purposes only.

### Explicit Rules Before Computing

| Property or behavior | Contract for this exercise |
| --- | --- |
| `region` | Non-blank region code, normalized with `trim()` and uppercase via `Locale.ROOT` |
| `productId` | Non-blank product code, normalized similarly |
| `status` | Accepts only `PAID`, `PENDING`, `CANCELLED`; only `PAID` is aggregated |
| `amountVnd` | Non-negative `long` integer; addition uses `Math.addExact` |
| Each line | An independent sales entry; **two identical lines count as two entries** under the sample contract |
| Invalid data | **Fail-fast for the entire run**: report error with line number, never publish a partial report |
| Top K | Order `totalVnd` **descending**; on ties, `productId` **ascending** |
| K | Positive integer; if K exceeds the number of aggregated products, return all present groups |
| Zero amount | A `PAID` line with amount 0 still counts as one valid line |

**Do not overlook deduplication rules:** the simple file lacks an `eventId`, so it **cannot tell whether two identical rows are a retry or two separate sales**. In a real system where sources can send duplicates, include an ID and deduplicate by business key **before summing money**; exact deduplication may require dedicated state or storage.

Similarly, if the source is CDC containing `INSERT`, `UPDATE`, and `DELETE`, do not treat every record as new sales. That requires a **current-value or delta** model with corresponding compensation rules.

## 3. Hand-Calculating Expected Results

After dropping the two non-`PAID` lines, product totals are:

| Product | Paid lines | Total revenue |
| --- | ---: | ---: |
| P01 | 2 | 200 |
| P02 | 3 | 300 |
| P03 | 2 | 250 |
| P04 | 2 | 250 |
| P05 | 1 | 150 |
| **All** | **10** | **1.150** |

With `K = 3`, the top three products are:

| Rank | Product ID | Total amount | Reason |
| ---: | --- | ---: | --- |
| 1 | **P02** | **300** | Highest revenue |
| 2 | **P03** | **250** | Tied at 250 with P04, but P03 sorts earlier |
| 3 | **P04** | **250** | Tied on revenue, ranked after P03 by ID |

Regional report:

| Region | PAID lines | Total revenue |
| --- | ---: | ---: |
| DN | 3 | 400 |
| HCM | 3 | 300 |
| HN | 4 | 450 |
| **All** | **10** | **1.150** |

Therefore we must have:

\[
\sum_{\text{products}}\mathrm{revenue}
=\sum_{\text{regions}}\mathrm{revenue}
=\mathrm{totalPaidRevenue}=1150
\]

**Do not** reconcile the **top 3** sum against the total dataset: top 3 contains only `300 + 250 + 250 = 800`, intentionally omitting unranked products. Dataset reconciliation must use **all groups** before keeping only the top K.

## 4. Designing an Aggregation Pipeline Without Holding Every Source Line

A concise but memory-heavy approach:

```java
// Unsuitable for very large files: keeps every line in RAM.
List<String> allLines = java.nio.file.Files.readAllLines(path);
```

Likewise, `Collectors.groupingBy(productId)` creating `Map<String,List<Sale>>` retains **every transaction object per group**, whereas the final report needs only **count** and **sum**.

A leaner data flow:

```mermaid
flowchart TD
    A["CSV file / data source"] --> B["Read line by line, validate and normalize"]
    B --> C{"status = PAID?"}
    C -->|No| D["Count filtered"]
    C -->|Yes| E["Update count + sum by productId"]
    C -->|Yes| F["Update count + sum by region"]
    E --> G["Min-heap keeping only K best products"]
    F --> H["Regional report"]
    G --> I["Reconcile and publish"]
    H --> I
```

The program can read line by line with `BufferedReader` and keep:

- One map `productId → (count, sum)`.
- One map `region → (count, sum)`.
- Counters `input / paid / filtered` and total revenue.
- Once scanning finishes, a heap of size at most K to select the leading groups.

This saves memory over retaining all `N` lines, yet it **is not a constant-memory algorithm**. If the number of distinct products `U` is huge, the map still consumes `O(U)` memory. When `U` exceeds one JVM's capacity, external or distributed aggregation is required as discussed later.

## 5. Correct Top K: Comparators, Min-Heaps, and Ties

### 5.1. Top K Records vs. Top K Groups

Given:

```text
P01: two transactions 80 and 90  -> total 170
P02: one transaction 150         -> total 150
```

Picking the **largest transaction** returns `P02,150`. Picking the **highest-revenue product** returns **P01 = 170**. Thus the mandatory order is:

**Filter → aggregate by product → rank products → take K**, never filter → take K transactions → aggregate.

### 5.2. Deterministic Ranking Rule

Given two products `a` and `b`:

1. Higher total amount ranks first.
2. On equal totals, smaller lexicographical `productId` ranks first.

For instance, `P03,250` **ranks ahead of** `P04,250`. Tie-breaking rules must stay consistent across all stages, especially in parallel or distributed runs.

### 5.3. Why Use a Size-K Min-Heap?

Sorting all `U` groups by revenue takes roughly `O(U log U)` comparisons. When only the top K groups are needed, use a `PriorityQueue` as a **min-heap of the K best candidates**:

1. Insert the first groups into the heap until it holds K items.
2. The heap root is the **worst currently retained candidate**: lowest revenue; on ties, largest ID.
3. Whenever a new candidate beats the root, evict the root and insert the new candidate.
4. After scanning all groups, sort only the **final K candidates** for display.

The top-K selection takes roughly `O(U log K + K log K)` time and `O(K)` extra memory. Building the aggregation maps beforehand still takes `O(N)` average time and `O(U + R)` memory, where `R` is the number of distinct regions.

**Comparator convention matters:** inside the heap, "smaller" means **worse** so the root gets evicted. For final output, use the **best-first** comparator. Inverting the tie-break direction changes which group is chosen when totals tie.

## 6. Complete Java 11 Program: Line-by-Line Reading, Aggregation, Top K

Save as `TopKLargeDataReport.java`. It uses **JDK 11+** with no external libraries. One argument is the CSV path; the second is K. Each line is processed sequentially once without loading the whole file into memory.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.TreeMap;

public final class TopKLargeDataReport {
    private static final String HEADER =
            "region,productId,status,amountVnd";

    static final class Stats {
        long count;
        long revenue;

        void add(long amount) {
            // Compute first so overflow does not leave partial state.
            long newCount = Math.addExact(count, 1L);
            long newRevenue = Math.addExact(revenue, amount);
            count = newCount;
            revenue = newRevenue;
        }
    }

    static final class Report {
        long inputRows;
        long paidRows;
        long filteredRows;
        long paidRevenue;
        final Map<String, Stats> byProduct = new HashMap<>();
        final Map<String, Stats> byRegion = new HashMap<>();
    }

    static final class RankedProduct {
        final String productId;
        final long count;
        final long revenue;

        RankedProduct(String productId, Stats stats) {
            this.productId = productId;
            this.count = stats.count;
            this.revenue = stats.revenue;
        }
    }

    // "Worst" element orders first so it sits at the min-heap root.
    private static final Comparator<RankedProduct> WORST_FIRST =
            (a, b) -> {
                int byRevenue = Long.compare(a.revenue, b.revenue);
                return byRevenue != 0
                        ? byRevenue
                        : b.productId.compareTo(a.productId);
            };

    // Display order: revenue descending, ID ascending.
    private static final Comparator<RankedProduct> BEST_FIRST =
            (a, b) -> {
                int byRevenue = Long.compare(b.revenue, a.revenue);
                return byRevenue != 0
                        ? byRevenue
                        : a.productId.compareTo(b.productId);
            };

    private static String normalizedKey(String raw, long lineNo) {
        String value = raw.trim().toUpperCase(Locale.ROOT);
        if (value.isEmpty() || !value.matches("[A-Z0-9_-]+")) {
            throw new IllegalArgumentException(
                    "Line " + lineNo + ": invalid key");
        }
        return value;
    }

    static Report aggregate(Path source) throws IOException {
        Report report = new Report();

        try (BufferedReader reader = Files.newBufferedReader(
                source, StandardCharsets.UTF_8)) {
            String actualHeader = reader.readLine();
            if (!HEADER.equals(actualHeader)) {
                throw new IllegalArgumentException(
                        "CSV header does not match contract");
            }

            String line;
            long lineNo = 1L;
            while ((line = reader.readLine()) != null) {
                lineNo = Math.addExact(lineNo, 1L);
                report.inputRows = Math.addExact(report.inputRows, 1L);

                // Illustrative CSV: does not support quoted commas.
                String[] f = line.split(",", -1);
                if (f.length != 4) {
                    throw new IllegalArgumentException(
                            "Line " + lineNo + ": wrong column count");
                }

                String region = normalizedKey(f[0], lineNo);
                String product = normalizedKey(f[1], lineNo);
                String status = f[2].trim()
                        .toUpperCase(Locale.ROOT);
                if (!status.equals("PAID")
                        && !status.equals("PENDING")
                        && !status.equals("CANCELLED")) {
                    throw new IllegalArgumentException(
                            "Line " + lineNo + ": invalid status");
                }

                final long amount;
                try {
                    amount = Long.parseLong(f[3].trim());
                } catch (NumberFormatException ex) {
                    throw new IllegalArgumentException(
                            "Line " + lineNo + ": invalid amount", ex);
                }
                if (amount < 0L) {
                    throw new IllegalArgumentException(
                            "Line " + lineNo + ": negative amount");
                }

                if (!status.equals("PAID")) {
                    report.filteredRows =
                            Math.addExact(report.filteredRows, 1L);
                    continue;
                }

                report.byProduct
                        .computeIfAbsent(product, key -> new Stats())
                        .add(amount);
                report.byRegion
                        .computeIfAbsent(region, key -> new Stats())
                        .add(amount);
                report.paidRevenue =
                        Math.addExact(report.paidRevenue, amount);
                report.paidRows =
                        Math.addExact(report.paidRows, 1L);
            }
        }
        return report;
    }

    static List<RankedProduct> topK(
            Map<String, Stats> byProduct, int k) {
        if (k <= 0) {
            throw new IllegalArgumentException("K must be greater than 0");
        }

        PriorityQueue<RankedProduct> heap = new PriorityQueue<>(
                Math.max(1, Math.min(k, byProduct.size())),
                WORST_FIRST);

        for (Map.Entry<String, Stats> entry : byProduct.entrySet()) {
            RankedProduct candidate =
                    new RankedProduct(entry.getKey(), entry.getValue());

            if (heap.size() < k) {
                heap.offer(candidate);
            } else if (WORST_FIRST.compare(candidate, heap.peek()) > 0) {
                heap.poll();
                heap.offer(candidate);
            }
        }

        List<RankedProduct> result = new ArrayList<>(heap);
        result.sort(BEST_FIRST);
        return result;
    }

    private static long sumRevenue(Map<String, Stats> groups) {
        long sum = 0L;
        for (Stats value : groups.values()) {
            sum = Math.addExact(sum, value.revenue);
        }
        return sum;
    }

    private static long sumCounts(Map<String, Stats> groups) {
        long sum = 0L;
        for (Stats value : groups.values()) {
            sum = Math.addExact(sum, value.count);
        }
        return sum;
    }

    static void printReport(Report report, int k) {
        if (Math.addExact(report.paidRows, report.filteredRows)
                != report.inputRows
                || sumCounts(report.byProduct) != report.paidRows
                || sumCounts(report.byRegion) != report.paidRows
                || sumRevenue(report.byProduct) != report.paidRevenue
                || sumRevenue(report.byRegion) != report.paidRevenue) {
            throw new IllegalStateException(
                    "Data reconciliation failed");
        }

        System.out.printf(Locale.ROOT,
                "INPUT=%d PAID=%d FILTERED=%d PRODUCTS=%d REGIONS=%d TOTAL=%d%n",
                report.inputRows, report.paidRows,
                report.filteredRows, report.byProduct.size(),
                report.byRegion.size(), report.paidRevenue);

        System.out.println("TOP_" + k + "_PRODUCTS");
        System.out.println("productId,paidRows,totalVnd");
        for (RankedProduct item : topK(report.byProduct, k)) {
            System.out.println(
                    item.productId + "," + item.count + "," + item.revenue);
        }

        System.out.println("REGION_REPORT");
        System.out.println("region,paidRows,totalVnd");
        for (Map.Entry<String, Stats> entry :
                new TreeMap<>(report.byRegion).entrySet()) {
            Stats value = entry.getValue();
            System.out.println(entry.getKey() + ","
                    + value.count + "," + value.revenue);
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            System.err.println(
                    "Usage: java TopKLargeDataReport <input.csv> <K>");
            return;
        }

        int k = Integer.parseInt(args[1]);
        if (k <= 0) {
            throw new IllegalArgumentException("K must be greater than 0");
        }
        Report report = aggregate(Paths.get(args[0]));
        // Publish only after the entire file is validated and reconciled.
        printReport(report, k);
    }
}
```

### How to Run

Save the 12 sample lines from Section 2 into `sales.csv` in the same directory as `TopKLargeDataReport.java`:

```bash
javac TopKLargeDataReport.java
java TopKLargeDataReport sales.csv 3
```

Expected output:

```text
INPUT=12 PAID=10 FILTERED=2 PRODUCTS=5 REGIONS=3 TOTAL=1150
TOP_3_PRODUCTS
productId,paidRows,totalVnd
P02,3,300
P03,2,250
P04,2,250
REGION_REPORT
region,paidRows,totalVnd
DN,3,400
HCM,3,300
HN,4,450
```

The program prints to standard output to teach reconciliation. In a real system, before using outputs for financial reporting or dashboards, write to a **commit-capable sink** and publish success only when the sink confirms per contract.

## 7. Explaining the Design and Complexity of the Solution

### 7.1. Why Read Line by Line?

`Files.newBufferedReader` reads sequentially; each iteration holds only the current line and the aggregation structures. There is no `List<String>` holding all N lines.

With N lines, U products, and R regions:

| Component | Typical time | Extra memory |
| --- | --- | --- |
| Read, parse, normalize, and filter | `O(N)` for bounded fields | Buffer and one current line |
| Update product and region maps | Average `O(N)` with hash maps | `O(U + R)` |
| Select top K via min-heap | `O(U log K)` | `O(K)` |
| Sort selected K results | `O(K log K)` | `O(K)` |
| Sort regions for display | `O(R log R)` | `O(R)` |

In practice, cost also depends on string sizes, hashing, GC, disk I/O, key skew, and map structure. With **very large numbers of distinct keys**, `O(U)` can still exceed Java heap.

### 7.2. Why Not Keep Lists of Transactions per Group?

`Map<String,List<Sale>>` is unnecessary because each group uses only `count` and `revenue`. Each time a paid line is read, we increment count and add revenue into `Stats`. This reduces retained objects and raw data kept on the heap.

### 7.3. Understanding `Math.addExact` Correctly

The example uses `long` and `Math.addExact` to **detect overflow** when sums exceed range limits. It does not handle fractional amounts or currency conversion. If business numbers have decimals, use a defined **smallest integer unit** or `BigDecimal` with explicit scale/rounding rules.

If an addition overflows, the example **fails fast** rather than publishing a partial report. In long pipelines, avoid writing final outputs before verifying calculations, and ensure external side effects cannot escape rollback/compensation.

### 7.4. Does Record Order Affect Results?

For non-overflowing integers, addition is associative and commutative; reordering inputs does not change a group's total. However, `HashMap` iteration order is unspecified. Adding the ID tie-breaker makes **the top K output deterministic** regardless of map iteration order.

For revenues using `double`, addition order can introduce rounding differences. Never assume integer determinism applies to floating-point sums without specifying tolerance or a suitable algorithm.

## 8. Why Streaming Top K Differs from Batch Reporting

The Java program in Section 6 processes a **bounded file**, producing results once the scan completes. For a **continuous event stream**, key questions change:

- Is top K over **all history** or over the **latest 5-minute window**?
- How long can a late-arriving record enter an earlier window?
- When a product drops from rank 3 to rank 4, must the sink **retract the old result** or only emit the new one?
- If a product is cancelled/refunded, are there negative adjustment events or order-state updates?
- Is top K emitted **after every event**, periodically, or only when the window finalizes?

### 8.1. Windowed Top K with Event Time

For example, compute **top 3 products by revenue for each 5-minute window**:

```text
Window: [10:00, 10:05)
  productId=P01 -> sum=500
  productId=P02 -> sum=900
  productId=P03 -> sum=900
  productId=P04 -> sum=300

Final top 3:
  P02=900, P03=900, P01=500
```

An event with **event time 10:04:58** arriving at **10:06** may still update the earlier window if watermark/grace policies permit. If final results have already been published immutably, define explicit rules for late data and corrections.

In Kafka Streams, Flink, or Spark Structured Streaming, aggregation state is typically keyed by `(window, key)`. Never keep only a top-K heap and discard remaining keys if scores can **change, decrease, or be corrected**: a previously unranked candidate might need to re-enter top K when a leader drops. You need underlying state/structures capable of updating ranks accurately.

### 8.2. Processing Rate vs. Output Publication Rate

A pipeline may ingest 120,000 events per minute yet emit **one top-3 table** per window. That does not mean processing throughput is low: **input records** and **output reports** have different units.

Track `records_processed/s`, `windows_finalized/s`, `topK_updates/s`, latency from `eventTime` to final publication, consumer lag, state size, and late-event rates separately.

### 8.3. Backpressure and State Limits

When sources push events faster than processors or sinks can handle, queues and state grow. Streaming engines need load shedding/throttling, checkpoints, TTL/cleanup for closed windows, and recovery plans. If `(window, productId)` cardinality is high, state can consume substantial resources even though each report contains only K rows.

## 9. Data Exceeding RAM: SQL, External Aggregation, and Distributed Execution

### 9.1. Pushing Aggregation Down to Databases or SQL Engines

If data lives in a system capable of fast aggregation, consider **projection and aggregation at storage** instead of shipping all rows to the JVM:

```sql
SELECT
    UPPER(TRIM(product_id)) AS product_id,
    COUNT(*) AS paid_rows,
    SUM(amount_vnd) AS total_vnd
FROM sales
WHERE UPPER(TRIM(status)) = 'PAID'
GROUP BY UPPER(TRIM(product_id))
ORDER BY total_vnd DESC, product_id ASC
LIMIT 3;
```

This is a **conceptual SQL template**. `LIMIT` syntax, `SUM` return types, `NULL` behavior, string *collation*, and pushdown support depend on the database. In production, enforce the same contract checks for corrupt records, invalid statuses, and overflow.

For the regional report, run a corresponding `GROUP BY region` query. When both reports must reflect the same snapshot, read them inside **the same snapshot/transaction or versioned source**; otherwise concurrent data changes between queries can cause totals to diverge without any arithmetic bug.

### 9.2. When the Aggregation Map Exceeds Memory

Options include:

1. **External aggregation:** split data into chunks, compute partial aggregates, write intermediate keyed totals out of core, and merge by key.
2. **Partition by key:** route the same product ID to the same worker or combine partial aggregates before reducing.
3. **Disk-backed key-value stores** or out-of-core grouping engines.
4. **Distributed engines** when data, CPU, or I/O exceeds a single machine, handling shuffles and task recovery.

Do not try to solve **U being too large** by adjusting K: the heap takes only `O(K)`, whereas aggregation state takes `O(U)`.

### 9.3. Scaling Across Multiple Workers

Correct sequence for top K **cumulative revenue by product**:

```mermaid
flowchart TD
    A["Large data source"] --> B["Multiple input partitions"]
    B --> C["Filter PAID + normalize"]
    C --> D["Local pre-aggregation by productId"]
    D --> E["Shuffle and global reduce by productId"]
    E --> F["Each key has its final total revenue"]
    F --> G["Local top K over finalized groups"]
    G --> H["Merge candidates into global top K"]
    H --> I["Verify and write report"]
```

**Critical pitfall:** you cannot always compute **per-partition top K from incomplete sums** and merge just those candidates into the global top K.

Counterexample with `K = 1`:

| Partition 1 | Amount | Partition 2 | Amount |
| --- | ---: | --- | ---: |
| A | 100 | B | 100 |
| X | 60 | X | 60 |

Top 1 in partition 1 is A, and in partition 2 is B; dropping X early leaves only A and B. Yet **X's global total = 120** is actually the largest! All parts of the same `productId` must be **merged before deciding top K by global revenue**.

After **global reduce**, when every product has **one complete total** owned by one assigned partition, each partition can select a local top K among its complete groups and merge candidate lists into the global top K using **the exact same deterministic comparator**. Why: any group in the global top K cannot have more than K better groups ahead of it within its own partition.

This is also why you must separate **shuffling by productId** from **top-K selection**; calling `parallelStream()` on a JVM does not provide networking, checkpoints, shuffles, or distributed engine recovery.

## 10. Joins, Skew, and Aggregated Reports

Real reporting often joins transactions with a product catalog:

```text
sales:   region, productId, status, amountVnd
catalog: productId, category, displayName
report:  category, paidRows, totalVnd
```

Watch out for:

- **Early projection:** pass only `productId, category` through the join if other catalog fields are unused.
- **Cardinality:** if every `productId` has one catalog row, a left join must not multiply sales lines; duplicate catalog keys inflate totals.
- **Unmatched keys:** missing catalog entries require an explicit, measured policy (`UNKNOWN`, reject, or quarantine).
- **Top K definition:** if switching from top products to top **categories**, aggregate **by category** before selecting K.
- **Data skew:** a bestselling product can dominate traffic; increasing partitions alone does not split a single "hot" key. Use local pre-aggregation, salting with re-merge, or appropriate partitioning.

For example, `GROUP BY category` yields different totals than top K products. **Never** take the top K products first, sum them by category, and call that the top K categories; products outside the top K still contribute to category revenue.

## 11. Testing Correctness and Invariants

A fast algorithm that misranks ties or drops data **is unacceptable**. Build a **simple oracle** on small datasets for comparison:

1. Read the entire small input into memory.
2. Normalize, filter, and aggregate strictly per contract.
3. Sort **all** groups by `(revenue DESC, productId ASC)`.
4. Take the first `min(K, numberOfGroups)` rows.
5. Compare the resulting list against the min-heap algorithm.

### Cases to Test

| Test case | Expected |
| --- | --- |
| Header-only file | No groups, empty top K, total equals 0 |
| All lines `PENDING` or `CANCELLED` | No PAID groups, reconciliation `paid=0` |
| `K=1` | Exactly the single best group if non-empty |
| `K=3` on sample data | `P02, P03, P04` |
| K larger than group count | Returns all present groups without phantom groups |
| Groups tied on revenue | Sorted properly by `productId ASC` |
| Region/product with whitespace or mixed case | Grouped together per normalization rules |
| Zero-amount PAID line | Increments `count`, leaves `sum` unchanged |
| Bad CSV column count, negative amount, unknown status | Fail-fast with line number, no report published |
| Sum exceeds `Long.MAX_VALUE` | Raises overflow error, never returns wrapped negative |
| Reordered lines | Same aggregation maps and top K list |
| Split input into multiple chunks | After **full per-key merge**, equals single-pass result |
| Two identical records | Counted twice per the example's append-only contract |

### Core Invariants

For every completely valid file:

\[
\mathrm{inputRows}=\mathrm{paidRows}+\mathrm{filteredRows}
\]

\[
\mathrm{paidRows}
=\sum_{p}\mathrm{paidCountByProduct}(p)
=\sum_{r}\mathrm{paidCountByRegion}(r)
\]

\[
\mathrm{totalPaidRevenue}
=\sum_p \mathrm{revenueByProduct}(p)
=\sum_r \mathrm{revenueByRegion}(r)
\]

If the pipeline involves **one-to-many joins**, **deduplication**, **updates/retractions**, or **currency conversion**, adapt these invariants to the actual data contract.

### Property-Based Testing Ideas

Generate small datasets containing:

- 0 to 30 products, 0 to 6 regions, potentially repeated keys;
- small non-negative integer amounts to avoid overflow;
- random `PAID/PENDING/CANCELLED` statuses;
- K in `[1,40]`;
- edge cases: all keys tied on revenue, all lines same product, empty list.

Compare the heap-based top K against the full-sort oracle, test **input permutations**, and test **partition splitting/merging**. For overflow or malformed-input tests, assert expected contract exceptions rather than assuming success invariants.

**Note:** property-based tests verify generated cases, not a complete mathematical proof. Large systems still need integration tests for databases, corrupt files, failed partitions, retries, and source snapshot consistency.

## 12. Measuring Performance at Sufficient Scale

Measure at least four metric groups:

| Group | Metrics | Operational question |
| --- | --- | --- |
| **Source** | Records read/s, bytes/s, I/O errors, source latency | Are we reading fast enough and completely? |
| **Compute** | PAID records/s, CPU, heap, GC, distinct keys U, state size | Is the bottleneck parsing/aggregation or memory? |
| **Ranking** | Top-K build time, heap size, groups evaluated | Are we achieving `O(U log K)`? |
| **Publish** | Acked outputs/s, write/commit latency, sink errors | Were all reports written and confirmed? |

**Processing throughput** and **output publication rate** have different units. A batch reading one million lines, aggregating into 20,000 products, and publishing top 10 cannot look at 10 output records and conclude 999,990 rows were lost. Reconcile using valid line counts, total revenue, and all groups **before top-K truncation**.

When load testing:

1. Use datasets representative of **row count N, key count U, hot-key skew**, and record sizes.
2. Measure reading, normalizing/filtering, map updates, top-K selection, and output writing separately.
3. Vary N with fixed U, then vary U with fixed N to expose both bottlenecks.
4. Monitor heap size, GC pauses, memory pressure, file I/O, queues, and sink acknowledgments.
5. Compare single-threaded against parallel/distributed **only after verifying correctness**.

For batches that fit comfortably in RAM, Java Streams and `Collectors.groupingBy` are convenient. However, **loading an entire file into a `List` just to use `parallelStream`** is usually a poor strategy when data exceeds RAM.

## 13. Failures, Idempotency, and Safe Publication

### 13.1. Never Publish Partial Results

When a file fails on its last line, the program may have already aggregated many groups before detecting the error. If groups were streamed directly to external systems during reading, an **incomplete** report may already have been delivered.

Safer batch lifecycle:

```text
READING -> VALIDATING -> AGGREGATING -> VERIFYING
        -> WRITING_STAGING -> COMMITTING -> COMPLETED
                  \-> FAILED / QUARANTINED (per policy)
```

The Java example prints to the console only after completing and reconciling; for real sinks, write the report to a **`runId`-tagged staging area**, check counts/hashes/totals, and atomically commit or swap the active report pointer per destination contract.

### 13.2. Retries Must Not Double-Count

When events or files can be re-executed:

- Track **run ID, batch ID, source snapshot**, and an idempotency key.
- Never write results as "add to current revenue" if retries can run twice undetected.
- Prefer **upserts by result key** such as `(reportDate, productId, reportVersion)` or atomic publication of a reconciled report.
- In Kafka/streaming, checkpoints/transactions have bounded scope; **exactly-once at one stage does not automatically guarantee exactly-once at every external sink**.
- Distinguish duplicate business events from task retries; the two require different detection mechanisms.

### 13.3. Sensitive Data and Lineage

Do not pass emails, addresses, or phone numbers into product-level top-K calculations. Project early before aggregation, joins, and shuffles. Error logs should include **error codes, line numbers, or controlled IDs**, never full records with customer info. Lineage should store **source file, snapshot, transform version, valid/rejected counts, and total checks**, aiding investigation when numbers look unusual.

### 13.4. Exact vs. Approximate Reports

With huge key cardinalities or strict low-latency budgets, **heavy hitters / approximate top K** algorithms use less memory while returning approximate candidates or scores. They fit trend monitoring, provided **error bounds and guarantees are declared**.

When the contract requires **exact top-K revenue for financial reconciliation**, never substitute an approximate algorithm silently. In particular, for top K by **total revenue per key**, dropping candidates based only on occurrence frequency while ignoring amounts can produce wrong rankings.

## 14. Extension Exercises and Completion Criteria

### Exercise A — Top K by Line Count

Change ranking from `totalVnd DESC` to `paidRows DESC`, keeping `productId ASC` as tie-breaker. Do not change aggregation since `Stats` already stores both line count and revenue.

**Check question:** on the sample dataset, which product leads by line count? `P02` has 3 lines, while P01/P03/P04 have 2 lines each. For K > 1, the product ID tie-breaker orders the 2-line groups.

### Exercise B — Top K per Region

Change the aggregation key to `(region, productId)`. Once each pair has its final revenue:

1. Group pairs by region.
2. Maintain a size-K heap **per region**.
3. Sort each regional top K by `revenue DESC, productId ASC`.
4. Reconcile regional totals **before truncating to K products**.

**Do not take national top K and filter by region**, because a region's top product may not appear in the national leaderboard.

### Exercise C — Product Catalog Join

Create a uniquely keyed catalog `(productId, category)`, join it with sales, and find the **top 3 categories** by revenue. Verify `count/sum` remain invariant across the join when every product has one valid category; add missing-key cases to enforce `UNKNOWN` or rejection policies.

### Exercise D — Multi-Partition Data

Split the file into two parts. Test taking **top K from partial sums** and merging, using the X/A/B counterexample from Section 9 to prove why that fails. Then fix it using **global reduce by key first** and verify the fixed top K matches the full-file run.

### Assessment Checklist

| Criterion | Evidence of completion |
| --- | --- |
| Right contract | Filter, normalization, negative values, statuses, and tie-breaking clearly defined |
| Right result | K=3 gives `P02, P03, P04` with revenues `300, 250, 250` |
| Reconciliation | Line count `12=10+2`; product and region group sums both equal `1150` |
| Bounded memory | Does not buffer all N lines; recognizes maps still hold U products and R regions |
| Efficient top K | Heap stays at most size K; tie-breaker is deterministic |
| Large scale | Plan for external aggregation/SQL/distributed execution when U exceeds RAM |
| Correct distribution | Never drops keys before global aggregation; partition retries do not duplicate results |
| Correct streaming | Defines windows, lateness, state, updates/retractions, and publication timing |
| Operational safety | No partial publication on errors; uses runId, commit/idempotency |
| Measurement | Tracks throughput, heap/GC, key counts, write/ack latency, and verification checks |

**Remember:** solving **top K over aggregated revenue** always requires defining **the key and merge operator**, finalizing each group's totals, and **only then selecting the top K groups**. Within a single JVM, a `HashMap` paired with a size-K min-heap works well when keys fit in memory. At truly large scale, apply **external or distributed aggregation before ranking**, paired with count/sum reconciliation, deterministic tie-breaking, error handling, and controlled result publication.
