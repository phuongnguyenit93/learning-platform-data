# Splitting One Record into Multiple Elements

In a **DATA_PROCESSING** pipeline, input data is not always shaped so that "each record corresponds to exactly one output element." An order contains multiple line items; an article has multiple tags; a message carries multiple sensor readings; a file contains multiple transactions. When each line item, tag, or measurement must be processed independently, the pipeline must **split one record into multiple elements**.

In the **Data Transformation** chapter, this operation is commonly called **expand**, **explode**, **unnest**, or **one-to-many transformation**; in the Java Stream API, the most familiar tool is **`flatMap`**. Record expansion sits between reading, normalization, filtering, joining, grouping, and aggregation. It is especially critical in batch, streaming, or distributed execution because the increased element count directly affects correctness, identity, state, time windows, and resource usage.

## 1. Nature of a One-to-Many Transformation

Suppose a source provides three orders:

```json
[
  {
    "orderId": "O-101",
    "items": [
      {"sku": "PEN", "quantity": 2, "unitPrice": 100},
      {"sku": "BOOK", "quantity": 1, "unitPrice": 50}
    ]
  },
  {
    "orderId": "O-102",
    "items": []
  },
  {
    "orderId": "O-103",
    "items": [
      {"sku": "PEN", "quantity": 1, "unitPrice": 100}
    ]
  }
]
```

The output needs one element per **line item**:

| orderId | lineIndex | sku | quantity | unitPrice | lineAmount |
|---|---:|---|---:|---:|---:|
| O-101 | 0 | PEN | 2 | 100 | 200 |
| O-101 | 1 | BOOK | 1 | 50 | 50 |
| O-103 | 0 | PEN | 1 | 100 | 100 |

Order `O-102` has `items=[]`, so it produces **0 rows**. Three input orders yield three output rows in total, yet the output preserves neither the order count nor a fixed number of lines per order.

This is a **one-to-0..N element** mapping:

```text
Order O-101 ----+--> (O-101, PEN,  2, 100)
                +--> (O-101, BOOK, 1,  50)

Order O-102 --------> (produces no elements)

Order O-103 --------> (O-103, PEN,  1, 100)
```

Notation:

- Let `N` be the number of input records.
- Let `k(i)` be the number of valid child elements produced from the `i`-th record.
- Without additional filtering or generation rules, the output element count is **`M = Σ k(i)`**.

For example: `k(O-101)=2`, `k(O-102)=0`, `k(O-103)=1`, so `M=3`.

Never assume "3 input records" always yields "3 output records"; if 100,000 records average 20 child elements each, the pipeline will emit around **2,000,000 elements**. This expansion also impacts memory, network shuffle, write throughput, and processing cost.

### What Is "One Element" After Splitting?

The business grain must be defined before implementation:

| Input | Possible Output Grain | Business Question |
|---|---|---|
| Order containing multiple line items | One line item | What is the revenue per SKU? |
| Article with multiple tags | One article–tag pair | How many articles carry each tag? |
| Sensor batch containing multiple samples | One measurement sample | What is the temperature at each timestamp? |
| Event with a list of recipients | One event–recipient pair | Which recipients need processing? |
| Multi-level JSON arrays | One leaf element and its root path | Which element type are we aggregating? |

Splitting too early or at the wrong level can **duplicate parent data** and distort aggregations. For instance, if `orderTotal=250` from `O-101` is copied onto both line items and summed across rows, this order's total becomes `500`. To aggregate revenue by SKU, compute `quantity × unitPrice` per line, or apply an explicitly defined allocation rule.

## 2. Distinguishing `map` and `flatMap` in the Java Stream API

`map` transforms **each element into one value**, even if that value is a list. `flatMap` transforms **each element into a stream**, then concatenates all child streams into a single output stream.

```java
import java.util.List;
import java.util.stream.Stream;

record Order(String id, List<String> skus) {}

List<Order> orders = List.of(
    new Order("O-101", List.of("PEN", "BOOK")),
    new Order("O-102", List.of()),
    new Order("O-103", List.of("PEN"))
);

// Keep nested structure:
Stream<List<String>> nested =
    orders.stream().map(Order::skus);

// Flatten into individual SKUs:
Stream<String> flattened =
    orders.stream().flatMap(order -> order.skus().stream());
```

Data shapes:

```text
map:
[["PEN", "BOOK"], [], ["PEN"]]
   |         |       |
   v         v       v
Stream<List<String>>  // 3 lists

flatMap:
["PEN", "BOOK", "PEN"]
   |
   v
Stream<String>        // 3 child elements
```

The `flatMap` signature in the Stream API is fundamentally a function `T → Stream<R>` that concatenates all sub-streams into `Stream<R>`. When there are no children, return `Stream.empty()`. **Do not use `null` to implicitly mean "no children"** in a data contract; use an empty collection or handle missing data explicitly.

If you only need to turn one record into exactly one record, `map` is a better fit. If you need one-to-0-or-1, `Optional.stream()` is also useful. If you need one-to-many, `flatMap` expresses that directly.

## 3. Complete Java 17 Example: Orders into Line Items

Business requirements:

1. Accept orders containing a list of line items.
2. Each output row retains `orderId`, `occurredAt`, line index, and SKU for lineage.
3. Compute line amount as `quantity × unitPrice`.
4. Empty orders produce no rows; missing required fields must be caught rather than silently skipped.
5. Group by SKU to compute revenue.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public final class OrderLineExpansion {

    record Line(String sku, int quantity, BigDecimal unitPrice) {
        Line {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (sku.isBlank()) {
                throw new IllegalArgumentException("sku must not be blank");
            }
            if (quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive and price nonnegative");
            }
        }
    }

    record Order(String orderId, Instant occurredAt, List<Line> lines) {
        Order {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(occurredAt, "occurredAt");
            lines = List.copyOf(
                    Objects.requireNonNull(lines, "lines"));
        }
    }

    record ExpandedLine(
            String eventId,
            String orderId,
            Instant occurredAt,
            int lineIndex,
            String sku,
            int quantity,
            BigDecimal lineAmount) {}

    static Stream<ExpandedLine> expand(Order order) {
        return IntStream.range(0, order.lines().size())
                .mapToObj(index -> {
                    Line line = order.lines().get(index);
                    return new ExpandedLine(
                            order.orderId() + "#" + index,
                            order.orderId(),
                            order.occurredAt(),
                            index,
                            line.sku(),
                            line.quantity(),
                            line.unitPrice().multiply(
                                    BigDecimal.valueOf(line.quantity())));
                });
    }

    public static void main(String[] args) {
        Instant t = Instant.parse("2026-11-29T03:00:00Z");

        List<Order> orders = List.of(
                new Order("O-101", t, List.of(
                        new Line("PEN", 2, new BigDecimal("100")),
                        new Line("BOOK", 1, new BigDecimal("50")))),
                new Order("O-102", t, List.of()),
                new Order("O-103", t, List.of(
                        new Line("PEN", 1, new BigDecimal("100"))))
        );

        // Only materialize into a List in this small-data example.
        List<ExpandedLine> expanded = orders.stream()
                .flatMap(OrderLineExpansion::expand)
                .toList();

        Map<String, BigDecimal> salesBySku = expanded.stream()
                .collect(Collectors.groupingBy(
                        ExpandedLine::sku,
                        TreeMap::new,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                ExpandedLine::lineAmount,
                                BigDecimal::add)));

        expanded.forEach(System.out::println);
        System.out.println("Input orders: " + orders.size());
        System.out.println("Output lines: " + expanded.size());
        System.out.println("Sales by SKU: " + salesBySku);
    }
}
```

Aggregated output:

```text
Input orders: 3
Output lines: 3
Sales by SKU: {BOOK=50, PEN=300}
```

The code uses **`BigDecimal` for monetary arithmetic**; never use `double` for calculations requiring decimal precision. The `Order` record copies the list using `List.copyOf` to prevent child data from mutating while the stream runs. Having `lines=[]` on an order is valid in this example; conversely, `lines=null` is treated as **invalid** and must not be silently turned into an empty list.

`eventId = orderId + "#" + lineIndex` is stable only if the order and contents of the list for the same order version do not change. In production systems, use a durable `lineId` supplied by the source or combine `orderId + version + lineId`. If the list is reordered and replayed, a line index may point to a different product, causing incorrect updates or duplicate writes.

### Why Retain Parent Record Fields?

If `flatMap(order -> order.lines().stream())` emits only `Line`, `orderId`, timestamp, and source origin can be lost. Whenever you need to:

- audit "which order did this line item originate from?";
- aggregate accurately by customer, business date, or source;
- handle errors per individual line while still knowing the parent record;
- deduplicate on replay;
- determine event time for windowing;

then the output record should carry **the parent key and the child element identifier**. Keep only the necessary fields; do not copy a huge parent payload onto every child if downstream does not use it.

## 4. Splitting Strings or Nested Arrays: Techniques and Common Pitfalls

A common data shape is a field holding multiple labels:

```json
{"articleId": "A-42", "tags": "java; streams; data"}
```

If **the format contract guarantees** that the semicolon is always a delimiter and never appears inside a tag value, you can split it:

```java
import java.util.Arrays;
import java.util.List;

record Article(String articleId, String tags) {}
record ArticleTag(String articleId, String tag) {}

List<ArticleTag> result = List.of(
        new Article("A-42", "java; streams; data"),
        new Article("A-43", "java;; java")
    ).stream()
    .flatMap(article -> Arrays.stream(article.tags().split(";", -1))
        .map(String::trim)
        .filter(tag -> !tag.isEmpty())
        .map(tag -> new ArticleTag(article.articleId(), tag)))
    .toList();
```

The output contains pairs `(A-42,java)`, `(A-42,streams)`, `(A-42,data)`, and **two pairs `(A-43,java)`** because the source listed it twice. If business rules define "each tag appears at most once per article," deduplicate **within the scope of a single article** before emitting child elements; do not call `distinct()` across the whole stream by tag name alone, as that drops article–tag relationships.

If the source is CSV with quoted/escaped fields, values may legitimately contain delimiters and newlines. `String.split` is not a general CSV parser. For JSON, parse lists into structured data using a schema-aware parser rather than manually splitting strings on commas or brackets.

### Single-Level and Multi-Level Nesting

An order may contain `shipments[]`, each shipment containing `packages[]`, and each package containing `items[]`. To reach `item` elements, flatten **level by level** while preserving the source lineage:

```text
Order
  ├── Shipment S1
  │     ├── Package P1
  │     │     ├── Item X
  │     │     └── Item Y
  │     └── Package P2
  │           └── Item Z
  └── Shipment S2
        └── Package P3
              └── Item W

Item-level output:
(Order, S1, P1, X)
(Order, S1, P1, Y)
(Order, S1, P2, Z)
(Order, S2, P3, W)
```

Conceptual pattern:

```java
orders.stream()
    .flatMap(order -> order.shipments().stream()
        .flatMap(shipment -> shipment.packages().stream()
            .flatMap(pkg -> pkg.items().stream()
                .map(item -> new ItemRow(
                    order.id(), shipment.id(), pkg.id(), item)))));
```

This is **structural illustrative code**: types `orders`, `ItemRow`, `shipments`, and `packages` are assumed to be defined. It illustrates composing multiple `flatMap` calls; a real project needs schemas, validation, identifiers, and size limits.

At every level, ask: should an empty element retain a "placeholder row"? `flatMap` over an empty stream produces **0 rows**; "keeping a parent with no children" is a different semantic and generally requires separate design.

## 5. Handling Missing Data, Empty Lists, and Child Element Errors

Three seemingly similar cases carry different meanings:

| Source Data | Recommended Interpretation | Reference Behavior |
|---|---|---|
| `items=[]` | Valid child list with count 0 | Emit 0 elements; still count one parent record read |
| `items=null` or missing field | Unknown/missing data, depending on schema | Validate, reject/quarantine, or apply an **explicitly declared** fallback policy |
| `items=[valid, invalid, valid]` | Two good elements and one invalid element | Follow per-parent atomic policy or clearly reported partial success |

Do not write `Optional.ofNullable(order.lines()).orElse(List.of())` across all sources and treat missing data as solved. That silently converts "list not provided" into "valid list of 0 elements" and can lose revenue.

Two common policies when a child element fails:

1. **Atomic per parent record:** the entire order is rejected/quarantined if any line is invalid, avoiding publishing an incomplete invoice. Simple to reconcile; requires recovery or source correction per policy.
2. **Audited partial success:** process valid lines, route invalid lines to a side output / dead-letter queue with `orderId` and `lineId`, and flag the result as incomplete. Suitable for some observability streams; for money and official reporting, use extreme caution.

The policy must define **parent count**, **observed child count**, **accepted child count**, **rejected child count**, and **actually committed element count**. Never report "100% processed" merely because the stream finished when some records were dropped.

## 6. Preserving Parent–Child Relationships, Identity, and Correctness

Repeating parent keys is normal: multiple `ExpandedLine` records share `orderId`. The danger is conflating the **parent record key** with the **child element key**, or losing information required for reprocessing.

| Property | Role | Note |
|---|---|---|
| `parentId` / `orderId` | Links element to its origin record | May appear multiple times after splitting |
| `childId` / `lineId` | Durably identifies a child element | Should remain stable across retries/replays |
| `parentVersion` | Distinguishes versions of the same parent record | Required when sources emit updates |
| `eventTime` | Selects the proper business time window | Usually inherited from parent unless child has its own timestamp |
| `sourcePosition` | Recovery/reconciliation of read position | E.g., file offset, broker partition + offset |
| `sourcePath` | Traces deeply nested JSON elements | E.g., `items[1]` or `shipments[0].packages[1].items[2]` |

When an order can update its list of lines, decide whether **an update replaces the entire list** or emits only deltas. If an update removes a line, a system that only **appends** newly split lines will not automatically delete the old line from aggregate tables. You may need tombstones, upserts, retractions, or version diffs.

### Do Not Confuse "Splitting a Record" with "Row-Multiplying Joins"

`flatMap` from one parent to many children is intentional. A **join** can also multiply row counts if one key matches multiple rows on the other side. For example, 2 line items with the same SKU joined against 3 promotions for that SKU produce **6 rows**, and summing line values across those rows triples revenue.

Therefore:

- Explicitly define the multiplicity of each join relationship (`1-1`, `1-N`, or `N-N`).
- If only one reference record is needed, select the valid version or aggregate the reference side before joining.
- Count records before and after **every** split and join step, not just at the start and end of the pipeline.
- Verify summation rules against the **data grain**: per order, per line, per package, or per event.

## 7. Execution Order in a Normalize → Filter → Transform → Aggregate Pipeline

There is no single order right for every problem. The decision depends on whether **filters apply at the parent or child level**.

Example:

```text
[Read Order]
     |
     v
[Validate Order, normalize metadata]
     |
     v
[Filter Order by valid status]
     |
     v
[flatMap Order -> Line]
     |
     v
[Validate, normalize, and filter Line]
     |
     v
[Enrich/Join SKU with catalog]
     |
     v
[Group by SKU / event time]
     |
     v
[Aggregate, write results]
```

- **Filtering before splitting** avoids generating lines for out-of-scope orders, such as cancelled orders excluded from revenue.
- **Filtering after splitting** is necessary when criteria depend on line attributes, such as selecting products in a specific category.
- **Normalizing before splitting** ensures the schema and child list are valid; **normalizing after splitting** ensures SKU, units, and per-line prices are valid.
- **Joining after splitting** fits SKU-level joins; parent-level joins fit customer attributes keyed by `customerId`. Evaluate cardinality for each join.
- **Aggregating after splitting** fits revenue by SKU; aggregating at the order level loses the SKU detail needed downstream.

Filtering parents early is a common optimization, but **never move a filter before `flatMap` if doing so changes semantics**. For instance, "keep orders containing at least one PEN item" differs from "keep only PEN lines."

## 8. Batch: Controlled Expansion and Reconciliation

In bounded batch jobs, you can read a JSON Lines file or database pages into `Order` objects and split each record. However, **never assume all inputs and outputs fit in memory**.

With 1 million orders averaging 40 lines each, output reaches about **40 million lines**. Even though `flatMap` evaluates lazily, calling `.toList()` holds the entire result in RAM and can trigger `OutOfMemoryError`.

A chunked processing pattern:

```text
Read a bounded chunk
       |
Validate Orders
       |
flatMap each Order into Lines
       |
Write/flush chunk results to sink
       |
Commit or record checkpoint after sink stabilizes
       |
Read next chunk until valid EOF
```

For large files, use an iterator, streaming parser, `BufferedReader`, or `Files.lines` inside `try-with-resources`, paired with a sink that writes per line or per batch. Avoid `toList()` if output size can exceed the RAM budget.

### Key Reconciliation Checks

Suppose a batch has:

- `parent_read_total = 1000` orders.
- `child_declared_total = 2500` lines from validly parsed orders.
- `child_rejected_total = 20` lines routed separately under a per-line error policy.
- `child_emitted_total = 2480` lines.
- `child_committed_total = 2480` lines after successful sink writes.

Under partial processing where **each valid line yields exactly one output line**, check:

```text
child_declared_total
  = child_rejected_total + child_emitted_total

child_committed_total = child_emitted_total
    (once the batch has committed successfully)
```

If business filters or extra generated rows exist, include those branches in the reconciliation equation rather than applying a simplified formula mechanically. Zero-child parents still count toward `parent_read_total` without incrementing `child_emitted_total`.

### The Stream API Does Not Manage Transactions

`flatMap` is an in-process Java data transformation. It does **not** provide transactions, checkpoints, atomic sink writes, or exactly-once guarantees. Recoverable batch jobs must coordinate read position, child record IDs, commit state, and safe rewrite mechanisms (idempotent upserts or appropriate transactions).

## 9. Streaming: One Input Event Can Emit Many Output Events

In streaming, a parent record can be an **event batch** containing tens or thousands of elements. Upon splitting:

- Small input event counts can still produce large output **bursts**.
- Child elements may be routed to different partitions by key; message volume and serialization/network costs rise.
- Child elements may be processed at different times; never assume all children commit simultaneously.
- Replaying a parent event can re-emit **all** child events, requiring stable child IDs and deduplication strategies.
- Backpressure must be measured in **output element count/bytes**, not just input record count.
- Error handling policies must specify how remaining children and source checkpoints behave if one child fails.

For example, a message carries 10,000 IoT samples. If a consumer budgets a buffer for 100 messages and each carries 10,000 samples, the expanded queue can hold **1 million samples**. A 100-message cap is nowhere near a 100-output-element cap. Size limits in bytes or post-expansion child counts.

### Event Time and Windows When Splitting Elements

Suppose parent event `sensorBatch` has arrival time `10:05:00`, while each child sample carries its own measurement timestamp:

```json
{
  "batchId": "B-77",
  "receivedAt": "2026-11-29T03:05:00Z",
  "samples": [
    {"sampleId": "s1", "measuredAt": "2026-11-29T03:02:10Z", "value": 23},
    {"sampleId": "s2", "measuredAt": "2026-11-29T03:04:55Z", "value": 24}
  ]
}
```

If business logic aggregates temperature by **measurement minute**, each child must use its own `measuredAt`, not necessarily inherit the parent's `receivedAt`. Two elements split from one message can fall into **two different event-time windows**.

If the system uses watermarks, data in older windows may be treated as late depending on arrival time and lateness policies. Therefore, expansion must forward or explicitly resolve child timestamps, event IDs, and result-update semantics. Processing a parent record on time does not guarantee every child window is updated accurately if the watermark has already advanced too far.

## 10. Distributed Processing: Cardinality, Partitioning, and Data Skew

After splitting, data may need to **shuffle** to group by a key such as `sku`. Expansion rate depends on actual child counts, and distributions can be skewed:

| Scenario | Risk | Mitigation |
|---|---|---|
| One record holds 100,000 child elements | One worker exhausts CPU, queue, or RAM | Emit elements via chunk/iterator, distribute load per framework capabilities |
| One SKU accounts for 80% of lines | Hot key during `groupByKey` | Local aggregation, salting/secondary partitioning for associative operations, verify correctness |
| Joining after expansion against multi-version reference table | Unintended row multiplication | Select valid version or normalize reference keys beforehand |
| Splitting increases inter-worker traffic | Higher network shuffle and serialization cost | Filter early, drop unused fields, pre-aggregate locally when valid |
| Worker restarts after partial writes | Replay regenerates already-written lines | Stable child IDs, idempotent sinks, coordinated checkpoints/transactions |

You **cannot** fix every hot key merely by adding partitions. If all events with key `PEN` must route to one aggregator, they still converge on the same spot. For associative additions, aggregate locally per partition first and sum partial totals. For non-associative or order-dependent operations, design carefully and verify thoroughly.

### Avoid Premature Parent Completion

When one parent produces 50 child records and only 49 write successfully, checkpointing the parent's offset can **drop the remaining child** if progress is acknowledged before recovering the failed child. Choose an appropriate mechanism:

- Atomic parent processing contract: all children and output commits succeed before checkpointing.
- Write child elements into a durable log/queue transactionally, then process children independently.
- Use durable child IDs, track failed children, and run compensating retries without data loss.

Depending on the platform, exactly-once requires coordinating source, state, and sink; **`flatMap` itself does not provide this guarantee**.

## 11. Memory Optimization and Choosing Java Operators

### `flatMap` Is Typically Suitable When Producing a Child Stream

```java
Stream<ExpandedLine> lines = orders.stream()
        .flatMap(OrderLineExpansion::expand);
```

Elements are produced as they flow through the stream without necessarily buffering the entire output at once. However, a terminal operation like `toList()` or an accumulating collector can still grow memory with **the full output size**.

Considerations:

1. **Do not collect everything unnecessarily:** stream directly to a chunked sink or aggregate directly if the problem allows.
2. **Bound child counts per parent:** validate list sizes before expanding; reject oversized payloads or process them incrementally.
3. **Avoid unnecessary intermediate collections:** e.g., `stream().map(...).toList().stream()` inside every `flatMap`.
4. **Start sequential before adding parallelism:** `parallelStream()` is not guaranteed faster; allocation, collector synchronization, and GC overhead can degrade performance.
5. **Do not rely on side effects in `map`/`flatMap`:** the Stream API may optimize or parallelize execution; performing I/O or mutating external state invites race conditions.
6. **Close underlying resources:** streams backed by files, DB cursors, or network resources must be closed per contract (e.g., `try-with-resources`), even when mid-stream errors occur.

### `mapMulti` (Java 16+) as an Alternative

When each parent emits a variable number of children and you want to avoid allocating a child `Stream` per parent, `mapMulti` can fit well:

```java
List<ExpandedLine> expanded = orders.stream()
        .<ExpandedLine>mapMulti((order, emit) -> {
            for (int i = 0; i < order.lines().size(); i++) {
                Line line = order.lines().get(i);
                emit.accept(new ExpandedLine(
                        order.orderId() + "#" + i,
                        order.orderId(),
                        order.occurredAt(),
                        i,
                        line.sku(),
                        line.quantity(),
                        line.unitPrice().multiply(
                                BigDecimal.valueOf(line.quantity()))));
            }
        })
        .toList();
```

This snippet assumes the `record` types declared inside `OrderLineExpansion` in the previous section, so it can be placed **in the same class** to reuse those types. `mapMulti` and `flatMap` express the same one-to-many rule; the difference lies mainly in the emission API and implementation overhead. Benchmark real workloads before switching operators.

### Ordering and Order-Dependent Operations

With `List`, `orders.stream()`, and sequential sub-streams, encounter order can be preserved. However:

- Sources without encounter order (e.g., some `Set`s or queries without `ORDER BY`) have no stable order to rely on.
- `parallel()` and `forEach()` can cause side effects to run in unexpected orders.
- In distributed processing, global ordering is rarely guaranteed unless explicitly designed and paid for.

If child IDs depend on `lineIndex`, confirm that child list ordering is **stable in the source data**, not just within a single run.

## 12. Equivalents in SQL and Data Engines

In SQL, splitting arrays into rows appears under names such as **`UNNEST`**, **`EXPLODE`**, **`LATERAL`**, or engine-specific variants.

Conceptual example (syntax varies by database):

```sql
SELECT
    o.order_id,
    item.sku,
    item.quantity,
    item.unit_price
FROM orders AS o
CROSS JOIN UNNEST(o.items) AS t(item);
```

With `CROSS JOIN UNNEST`, records with an empty array usually produce **0 rows**. Some engines support `LEFT JOIN UNNEST ... ON TRUE` to preserve childless parents with `NULL` child columns. That has **different semantics** from Java `flatMap` returning an empty stream.

In Spark, Flink, or other distributed engines, specific operators and null-emission behavior for empty arrays also depend on the API. Before porting a pipeline between two platforms, verify:

- How empty arrays, null arrays, and null elements are handled.
- Whether element order is preserved.
- Whether retrieving the child element index/position is supported.
- How event time/watermarks and partitioning are assigned to child records.
- How child emissions/commits behave when upstream restarts.

## 13. Validating Metrics Before and After Splitting

To verify correctness, design checks against **the source dataset** and **element-count rules**.

### Checkable Invariants

When the source is validated and each child line emits exactly one output row:

```text
output_row_count = sum_of_child_element_counts_across_all_parents

output_row_count_per_parent[p] = child_list_size[p]

total_amount_by_SKU
    = sum(line.quantity × line.unitPrice) across all valid lines
```

If filters, rejections, or extra generated rows exist, the equations must account for those branches. Never reconcile using parent totals multiplied by child row counts.

### Test Scenarios

| Scenario | Input | Expectation |
|---|---|---|
| 0 child elements | `items=[]` | No output rows; parent still counted as read |
| 1 child element | Single SKU PEN line | Exactly one row with parent ID and child ID |
| Multiple child elements | Two lines with different SKUs | Two rows; exact values and lineage preserved |
| Same SKU within one order | Two independent PEN lines | Not deduplicated automatically; aggregated as required |
| Missing/null `items` field | Invalid or optional per schema | Apply declared reject/fallback policy |
| Invalid child element | One line missing SKU | Atomic reject or side output as declared |
| Multi-level nesting | Shipment → package → item | Complete parent–child path, exact item count |
| Duplicate/replay | Same `orderId` and version processed twice | No duplicate writes/aggregations beyond chosen semantics |
| Reordered child list | Line order changes between two versions | Child IDs stay stable if contract requires |
| High fan-out load | Many parents with thousands of children | Stays within RAM, queue, and network limits |
| Post-split join | One SKU matches multiple reference rows | Detect cardinality inflation and over-summation risk |
| Late data | Batch carrying multiple `measuredAt` values | Each child assigned to its proper event-time window |
| Worker crash mid-commit | Partial children written | Recovers without data loss or duplication |

Meaningful testing checks **both outputs and commit state**; checking `stream.count()` alone is insufficient to prove safe sink writes.

### Useful Metrics

| Metric | What It Observes |
|---|---|
| `parent_records_total` | Number of source records read |
| `children_declared_total` | Total child elements in parsed data |
| `children_emitted_total` | Elements emitted after expand/filter |
| `children_rejected_total` | Invalid child elements |
| `zero_child_parent_total` | Valid parent records with an empty child list |
| `expansion_factor` | Ratio of output elements to parent records in the window |
| `children_per_parent` | Child count distribution, especially p95/p99/max |
| `expansion_latency_seconds` | Time spent splitting data |
| `sink_commit_latency_seconds` | Time to write/commit generated rows |
| `output_queue_depth` / `backpressure_time_seconds` | Downstream congestion after expansion |

If parent count is 0, **`expansion_factor` is undefined**; do not divide by zero or report zero without explanation. Avoid attaching `orderId` or `childId` as metric labels because cardinality is too high; use logs/traces to trace specific records.

## 14. Common Mistakes

1. **Using `map` and forgetting to flatten.** Results in `Stream<List<Line>>` instead of `Stream<Line>`.
2. **Dropping parent metadata.** Makes reconciliation or replay deduplication impossible.
3. **Confusing null lists with empty lists.** Turns missing/corrupted data into "no child elements."
4. **Summing parent-level attributes at the child level.** Multiplies revenue/quantities by the number of split rows.
5. **Deduplicating automatically after expand.** Can delete identical lines that represent valid separate transactions.
6. **Materializing all elements.** Calling `toList()` on massive datasets can exhaust the heap.
7. **Relying on child index always being stable.** If the source reorders arrays, child keys change.
8. **Assuming 1 source record = 1 downstream record.** Under-provisions queues, throughput, checkpoints, and alerts.
9. **Marking a parent done before all children satisfy the contract.** Crashes can drop uncommitted children.
10. **Ignoring cardinality in post-expand joins.** Causes unexpected row growth and wrong aggregations.
11. **Using parent arrival time for all children despite child event times.** Misassigns business windows.
12. **Defaulting to `parallelStream()`.** Parallel overhead and resource contention may outweigh benefits.

## 15. Checklist When Designing a Record-Splitting Step

- [ ] Input, **output grain**, and 0..N rules defined for each record type.
- [ ] Handling defined for empty lists, null lists, null elements, and schema-invalid elements.
- [ ] Every child element carries required parent ID, child ID, version, timestamp, and lineage.
- [ ] Parent-level filters, child-level filters, and join steps placed in the right order.
- [ ] Parent-level computed fields identified as **must not be duplicated and summed**.
- [ ] Cardinality, max-children cap, RAM, CPU, network, queue, and sink budgets estimated.
- [ ] Batch pipelines have input–output reconciliation and recoverable sink writes.
- [ ] Streaming pipelines have backpressure, stable child IDs, checkpoints, and partial-failure policies.
- [ ] Event-time windows clarify parent vs. child timestamps and handle late data.
- [ ] Distributed pipelines verify partitioning, hot keys, shuffles, and post-expand join cost.
- [ ] Tested with 0, 1, and many children; duplicates, reordering, replays, sink errors, and oversized inputs.

**Key takeaway:** "Splitting one record into multiple elements" changes **data granularity**. In the Java Stream API, `flatMap` (or `mapMulti`) implements the 0..N transformation, but correctness in a DATA_PROCESSING pipeline still depends on preserving parent–child relationships, handling empty/invalid records, bounding fan-out, managing event time, and preserving results across batch, streaming, and distributed execution.
