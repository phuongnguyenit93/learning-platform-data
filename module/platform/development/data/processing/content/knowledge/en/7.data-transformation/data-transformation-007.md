# Building New Data Structures from Flat Inputs

> **Chapter:** Data Transformation  
> **Module:** DATA_PROCESSING  
> **Goal:** Build parent–child structures from flat records; choose keys, duplicate handling, and conflict rules; combine normalization, filtering, joining, grouping, mapping, and aggregation with Java Collections/Stream API; verify correctness across batch, streaming, and distributed processing.

An orders table often exports data by **line item**, repeating the order ID and customer ID across multiple rows. Meanwhile, an API typically needs **one object per order** containing its list of products and order total. Converting between these two models is called **flat-to-nested transformation**.

Building child lists looks simple, yet grouping by the wrong key or summing before deduplication produces wrong numbers even when code compiles cleanly. A sound DATA_PROCESSING pipeline must preserve **relationships**, **entity counts**, **aggregated totals**, and **update semantics**.

## 1. One Dataset, Two Representations

### 1.1. Flat Input

Sample sales rows:

| Row | orderId | customerId | lineId | productId | quantity | unitPrice | currency |
| ---: | --- | --- | --- | --- | ---: | ---: | --- |
| 1 | O-01 | C-01 | L-10 | SP-A | 2 | 15.50 | USD |
| 2 | O-01 | C-01 | L-20 | SP-B | 1 | 8.00 | USD |
| 3 | O-02 | C-02 | L-10 | SP-A | 3 | 10.00 | USD |
| 4 | O-01 | C-01 | L-10 | SP-A | 2 | 15.50 | USD |

Row 4 is an exact redelivery of Row 1. Each order can hold multiple line items. The line-item key is **(orderId, lineId)**, since `L-10` can appear in two different orders. Deduplicating by `lineId` alone drops a valid row; deduplicating by `orderId` alone drops other products within the same order.

### 1.2. Nested Output

~~~json
[
  {
    "orderId": "O-01",
    "customerId": "C-01",
    "currency": "USD",
    "items": [
      {
        "lineId": "L-10",
        "productId": "SP-A",
        "quantity": 2,
        "unitPrice": "15.50",
        "lineTotal": "31.00"
      },
      {
        "lineId": "L-20",
        "productId": "SP-B",
        "quantity": 1,
        "unitPrice": "8.00",
        "lineTotal": "8.00"
      }
    ],
    "total": "39.00"
  },
  {
    "orderId": "O-02",
    "customerId": "C-02",
    "currency": "USD",
    "items": [
      {
        "lineId": "L-10",
        "productId": "SP-A",
        "quantity": 3,
        "unitPrice": "10.00",
        "lineTotal": "30.00"
      }
    ],
    "total": "30.00"
  }
]
~~~

This dataset has **4 input rows**, **3 unique line items**, **2 orders**, and a total value of **69.00 USD**. In the JSON above, monetary amounts are formatted as decimal strings to illustrate an API contract preserving decimal representation; production systems must standardize how money is serialized and parsed.

~~~mermaid
flowchart LR
    A["4 flat rows"] --> B["Parse + normalize"]
    B --> C["Dedup by orderId + lineId"]
    C --> D["3 unique line items"]
    D --> E["Group by orderId"]
    E --> F["O-01: 2 items, total 39"]
    E --> G["O-02: 1 item, total 30"]
~~~

**First conclusion:** Counting rows differs from counting orders. Counting events differs from counting entities. A duplicate line row may carry identical values yet must never inflate order counts or revenue.

## 2. When Should You Build a New Structure?

| Use Case | Source Data | Target Structure |
| --- | --- | --- |
| Order detail API | Multiple line rows sharing `orderId` | Order containing `List` of items |
| Product catalog | `categoryId`, `productId`, `variantId` | Category → Product → Variant |
| Folder tree | `nodeId`, `parentId` | Node containing children |
| Authorization | `userId`, `roleId` | User containing `Set` of roles |
| Search document | One row per product attribute | Product document with nested attributes |
| Reporting | Flat events by date/product | Grouped summary table |
| IoT telemetry | `sensorId`, `timestamp`, `value` | Events grouped by sensor and time window |

Building parent–child lists is not always necessary. If a task only needs total amount by `productId`, calling `groupingBy` and `reducing` directly over clean line rows is simpler and uses less memory than constructing full `OrderView` objects. Choose **the structure based on the question the output must answer**.

For one-to-many data, define parent and child clearly. For multi-level hierarchies, multiple grouping passes may be needed. For trees, detect orphan nodes and cycles. Simply saying "group" never substitutes for defining business relationships.

## 3. Designing Keys and Entity Boundaries

| Level | Key | Required Fields |
| --- | --- | --- |
| Order | `orderId` | `customerId`, `currency` |
| OrderLine | `(orderId, lineId)` | `productId`, `quantity`, `unitPrice` |
| Reference Product | `productId` | `name`, `category` if joined |
| Reference Customer | `customerId` | `name`, `region` if joined |

In multi-tenant applications, if `orderId` is unique only per tenant, the parent key expands to **(tenantId, orderId)** and the child key to **(tenantId, orderId, lineId)**.

Rule set used in this lesson:

1. One `orderId` corresponds to one `customerId` and one `currency`; conflicts must be detected.
2. A pair `(orderId, lineId)` identifies one line item in this snapshot.
3. Same key with identical normalized payload is a replay; keep only one copy.
4. Same key with different payload is a conflict. If the source represents legitimate updates, include `version`/`eventId` to govern amendments.
5. `quantity` is a positive integer; `unitPrice` is a non-negative decimal with at most two fractional digits per example contract.
6. `lineTotal = quantity × unitPrice`; `orderTotal` is the sum of unique valid line items.
7. Sort orders by `orderId` and items by `lineId` for deterministic comparison. If line order carries business meaning, include an explicit `position`/`sequence` field.

**Never infer uniqueness from a field name.** Keys must come from the source contract and actual data scope. A `lineId` that is not globally unique cannot be used alone for deduplication.

## 4. The Right Transformation Workflow

~~~mermaid
flowchart TB
    A["Raw rows"] --> B["Parse + normalize"]
    B --> C{"Schema and types valid?"}
    C -- "No" --> X["Quarantine + reason"]
    C -- "Yes" --> D["Dedup by child key"]
    D --> E{"Same key, differing payload?"}
    E -- "Yes" --> Y["Conflict + inspect source"]
    E -- "No" --> F["Group by parent key"]
    F --> G["Validate parent metadata"]
    G --> H["Map rows to child objects"]
    H --> I["Compute derived fields"]
    I --> J["Construct parent objects"]
    J --> K["Reconcile + publish"]
~~~

### 4.1. Normalize Before Building Keys

`orderId` may carry whitespace; `unitPrice` may arrive as text. Normalize using published rules before using them as `Map` keys. For example, trimming `orderId` may be permitted, but **do not fold case automatically** if the system is case-sensitive.

If unit prices use different currencies or quantities use different units, normalize units and currency rules before aggregating. Avoid `double` when exact decimal money values are required.

### 4.2. Deduplicate at the Proper Level

Distinguish three cases:

- **Same `orderId`, different `lineId`:** Two valid items of one order; keep both.
- **Same `(orderId, lineId)`, identical payload:** Replay under this illustrative snapshot contract; keep one.
- **Same `(orderId, lineId)`, differing payload:** Could be corrupted data or a legitimate update. Inspect `version`, event type, and source rules rather than blindly picking the first or last row.

### 4.3. Group, Validate, and Build Objects

After deduplication:

~~~text
O-01 -> [L-10, L-20]
O-02 -> [L-10]
~~~

For each group, extract shared parent metadata **after verifying consistency**, map each line to `OrderItem`, and calculate `orderTotal`. Explicit sorting makes snapshots reproducible and easy to compare, since map iteration order does not represent event chronology.

### 4.4. Publishing Outputs

A parent–child record is rarely complete when its first row arrives. In batch, groups finalize once the entire snapshot is read. In streaming, you need **completion signals, cutoffs, or update policies** to know whether an Order may still receive more items.

## 5. Java 17: Building Orders Containing Item Lists

The complete example below uses Java Collections and the Stream API. Records separate raw input rows, normalized lines, items, and `OrderView`. `LinkedHashMap` handles replays by composite key; `groupingBy` groups by `orderId`; `map` builds items; `reduce` computes totals.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;

public class FlatToNestedOrders {
    record RawLine(
        String orderId, String customerId, String lineId,
        String productId, String quantityText,
        String unitPriceText, String currency
    ) {}

    record LineKey(String orderId, String lineId) {}

    record CleanLine(
        String orderId, String customerId, String lineId,
        String productId, int quantity,
        BigDecimal unitPrice, String currency
    ) {}

    record OrderItem(
        String lineId, String productId, int quantity,
        BigDecimal unitPrice, BigDecimal lineTotal
    ) {}

    record OrderView(
        String orderId, String customerId, String currency,
        List<OrderItem> items, BigDecimal total
    ) {
        OrderView {
            items = List.copyOf(items);
        }
    }

    static String required(String input, String name) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return input.trim();
    }

    static CleanLine normalize(RawLine raw) {
        Objects.requireNonNull(raw, "raw");

        String orderId = required(raw.orderId(), "orderId");
        String customerId = required(raw.customerId(), "customerId");
        String lineId = required(raw.lineId(), "lineId");
        String productId = required(raw.productId(), "productId");
        String currency = required(raw.currency(), "currency");

        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        int quantity = Integer.parseInt(
            required(raw.quantityText(), "quantity")
        );
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        // Disallow silent rounding of unit price.
        BigDecimal price = new BigDecimal(
            required(raw.unitPriceText(), "unitPrice")
        ).setScale(2, RoundingMode.UNNECESSARY);

        if (price.signum() < 0) {
            throw new IllegalArgumentException("Negative unit price");
        }

        return new CleanLine(
            orderId, customerId, lineId,
            productId, quantity, price, currency
        );
    }

    static List<OrderView> buildOrders(List<RawLine> raw) {
        // 1. Normalize data. This example fails fast on errors.
        List<CleanLine> clean = raw.stream()
            .map(FlatToNestedOrders::normalize)
            .toList();

        // 2. Dedup by composite child key (orderId, lineId).
        Map<LineKey, CleanLine> unique = new LinkedHashMap<>();
        for (CleanLine line : clean) {
            LineKey key = new LineKey(line.orderId(), line.lineId());
            CleanLine old = unique.putIfAbsent(key, line);
            if (old != null && !old.equals(line)) {
                throw new IllegalStateException(
                    "Conflicting order line: " + key
                );
            }
        }

        // 3. Group lines by parent key.
        Map<String, List<CleanLine>> grouped =
            unique.values().stream().collect(
                Collectors.groupingBy(
                    CleanLine::orderId,
                    TreeMap::new,
                    Collectors.toList()
                )
            );

        // 4. Build parent + children + derived total.
        return grouped.entrySet().stream()
            .map(entry -> {
                List<CleanLine> lines = entry.getValue();
                CleanLine first = lines.get(0);

                boolean conflict = lines.stream().anyMatch(line ->
                    !line.customerId().equals(first.customerId())
                        || !line.currency().equals(first.currency())
                );
                if (conflict) {
                    throw new IllegalStateException(
                        "Conflicting order header: " + entry.getKey()
                    );
                }

                List<OrderItem> items = lines.stream()
                    .sorted(Comparator.comparing(CleanLine::lineId))
                    .map(line -> {
                        BigDecimal amount = line.unitPrice()
                            .multiply(
                                BigDecimal.valueOf(line.quantity())
                            );
                        return new OrderItem(
                            line.lineId(), line.productId(),
                            line.quantity(), line.unitPrice(), amount
                        );
                    })
                    .toList();

                BigDecimal total = items.stream()
                    .map(OrderItem::lineTotal)
                    .reduce(BigDecimal.ZERO, BigDecimal::add)
                    .setScale(2);

                return new OrderView(
                    entry.getKey(), first.customerId(),
                    first.currency(), items, total
                );
            })
            .toList();
    }

    public static void main(String[] args) {
        List<RawLine> raw = List.of(
            new RawLine(
                "O-01", "C-01", "L-10",
                "SP-A", "2", "15.50", "USD"
            ),
            new RawLine(
                "O-01", "C-01", "L-20",
                "SP-B", "1", "8.00", "USD"
            ),
            new RawLine(
                "O-02", "C-02", "L-10",
                "SP-A", "3", "10.00", "USD"
            ),
            new RawLine(
                "O-01", "C-01", "L-10",
                "SP-A", "2", "15.50", "USD"
            )
        );

        List<OrderView> orders = buildOrders(raw);
        orders.forEach(order -> System.out.println(
            order.orderId() + ": "
            + order.items().size() + " item(s), total="
            + order.total() + " " + order.currency()
        ));
    }
}
~~~

Output:

~~~text
O-01: 2 item(s), total=39.00 USD
O-02: 1 item(s), total=30.00 USD
~~~

### Step-by-Step Explanation

- **RawLine → CleanLine:** validates input and parses `quantity` and `unitPrice` into exact types. `BigDecimal` keeps decimal calculations exact, unlike `double`.
- **LineKey:** composite key avoids mixing `L-10` across two orders. Conflicting payloads on the same key are detected rather than silently dropped.
- **groupingBy + TreeMap:** groups unique lines by `orderId`; `TreeMap` gives deterministic `orderId` order.
- **Header check:** lines within the same order must not disagree on `customerId` or `currency`.
- **sorted + map:** sorts items by `lineId`, then constructs `OrderItem` with `lineTotal = quantity × unitPrice`.
- **reduce:** sums `lineTotal` values to compute `OrderView.total`.
- **List.copyOf:** copies item lists into unmodifiable `List` instances preventing `add`/`remove` mutations.

**Illustrative limits:** This function halts on invalid records or conflicts. Production pipelines may route invalid rows to quarantine; however, a policy must govern orders with invalid child lines because publishing remaining items as if complete produces wrong totals. Legitimate line updates require `version`/`eventId` and upsert/retraction logic; never assume differing values on the same `LineKey` are always permanent errors.

Orders with zero child lines **will not appear** when built exclusively from an `OrderLine` table. Retaining empty orders requires incorporating the parent table/event and applying an empty-list rule.

## 6. Variants of Flat-to-Nested Transformation

| Data Shape | Desired Structure | Processing Approach |
| --- | --- | --- |
| One-to-many | Order → Items | Group by Order key |
| Multi-level | Category → Products → Variants | Nested grouping by level |
| Many-to-many | User → Set of roles | Dedup `(userId, roleId)` pairs |
| Tree structure | Node → Children | Index by `nodeId`, attach to parent |
| Pivot | Region → monthly revenues | Group then map to columns/months |
| Aggregation | Product → total quantity | Group and reduce; nesting may not be needed |
| Enrichment | Item → Product info | Reference join then map object |

### 6.1. Multi-Level Data

Given input:

~~~text
regionId storeId productId quantity
R1       S1      P1        2
R1       S1      P2        3
R1       S2      P3        1
R2       S3      P1        4
~~~

You can construct the hierarchy:

~~~text
R1
  S1
    P1 (2)
    P2 (3)
  S2
    P3 (1)
R2
  S3
    P1 (4)
~~~

If `storeId` is unique only within a region, the store key must be `(regionId, storeId)`. Group by region, then by store, and map products. Region totals can be summed from store totals **if** every underlying row is normalized and not double-counted.

### 6.2. Building a Tree from `parentId`

Another source:

~~~text
nodeId parentId title
A      null     Root
B      A        Child B
C      A        Child C
D      B        Grandchild D
~~~

Construction steps:

1. Build a `Map<nodeId, Node>`, verifying unique `nodeId` keys.
2. Attach each node with a `parentId` to its known parent's children list.
3. Identify roots as nodes with no `parentId`.
4. Detect missing `parentId` targets (*orphans*), self-references, or cycles like `A→B→A`.
5. Verify whether output requires a **single tree** or a **forest of multiple roots**.

Never assume `parentId` data always forms a valid tree. For very deep hierarchies, recursion can overflow the stack; iterative traversal with cycle detection is safer.

## 7. SQL JOINs Can Multiply Rows

Flat inputs often originate from a SQL `JOIN`:

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    o.currency,
    i.line_id,
    i.product_id,
    i.quantity,
    i.unit_price
FROM orders o
JOIN order_items i
  ON i.order_id = o.order_id;
~~~

In a 1-to-n relationship, repeating order columns per item is **expected**. However, joining multiple independent 1-to-n relationships multiplies row counts by the product of child counts.

For example, `O-01` has **2 items** and **3 notes**. Joining `orders → items → notes` yields **2 × 3 = 6 rows** for `O-01`. Summing item values directly over that join result turns the real total of `39.00` into **`117.00 USD`**.

You must:

- Know the cardinality of each `JOIN` and the key at each level.
- Aggregate at the item level before joining another multi-row table, or fetch child lists via separate queries.
- If using `DISTINCT`, apply it on **business keys**, never across the entire row merely to mask a flawed `JOIN`.
- Reconcile **distinct item keys** alongside post-join row counts.
- Even when using `JSON_ARRAYAGG` or SQL-engine nesting functions, still validate duplicates and conflicts before publishing.

## 8. Re-Flattening Back with `flatMap`

Nested structures can be flattened back into rows for CSV export or downstream systems. Java's Stream API provides `flatMap` for this.

Reusing the records from Section 5:

~~~java
List<RawLine> flattened = orders.stream()
    .flatMap(order -> order.items().stream()
        .map(item -> new RawLine(
            order.orderId(),
            order.customerId(),
            item.lineId(),
            item.productId(),
            Integer.toString(item.quantity()),
            item.unitPrice().toPlainString(),
            order.currency()
        )))
    .toList();
~~~

The result has **3 unique valid rows**, since replay duplicates were removed when constructing `OrderView`. Original formatting, whitespace, source row order, and duplicate deliveries are generally not recoverable. A round-trip contract should require preserving **normalized data semantics**, not byte-for-byte input equality.

An Order with zero items emits no rows during `flatMap`. If round-tripping must preserve empty orders, represent the parent table separately or design an export contract capable of encoding empty parents.

Appropriate reconciliation checks include: child key set after flattening, per-item attributes, order totals, order count, and currency. If order is non-semantic, compare `Map`s by key rather than `List` order.

## 9. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Dedup by `orderId` | Drops an order's second item | Dedup by child key |
| Group by `lineId` | Mixes items across orders | Group by parent key |
| Skip checking repeated `customerId` | Picks wrong parent metadata | Validate every row in the group |
| `SUM` over multi-1-n `JOIN`s | Multiplies money | Pre-aggregate or split `JOIN` branches |
| Use `Double` for money | Representation error | `BigDecimal` or scaled integer |
| Treat update on same `LineKey` as replay | Drops legitimate edit | Use `eventId`/`version` |
| Ignore orphans | Child rows dropped or misattached | Quarantine, defer, or reject per contract |
| Depend on `HashMap` iteration order | Non-deterministic output | Sort by business fields |
| Share mutable `List`s | Orders interfere with one another | Immutable copies |
| Emit Order too early | Missing late items | Completion markers, provisional/final states |
| Buffer all rows in RAM | Out of memory | Sort, partition, state store, or SQL |
| Ignore currency | Adds incompatible monetary units | Group by currency or apply FX contract |

Remember: seemingly plausible totals can still be wrong. Two items could be swapped between orders while the global sum remains `69.00`. Verifying **structure** matters just as much as verifying totals.

## 10. Batch: Building Structures over a Finite Snapshot

Typical batch steps:

1. **Pin inputs:** file checksum, database snapshot or offset range, schema version, and cutoff.
2. **Parse + normalize:** convert source values to canonical types, check required fields.
3. **Classify:** separate into non-overlapping buckets: accepted, filtered, replay, invalid, conflict.
4. **Dedup + join:** validate child keys, parent metadata, and product/customer reference tables.
5. **Build:** group by parent key, construct item lists, and compute derived values.
6. **Validate:** reconcile parent/child counts, totals, orphans, conflicts, and reference snapshots.
7. **Publish:** write to staging then replace/upsert by batch or parent key; never publish half-built results.
8. **Retry:** same input and rule version produce identical output; never append duplicate Orders on rerun.

At very large scale, `groupingBy` all rows into in-memory `List`s may not fit RAM. Pre-sort by `orderId` and stream group-by-group, use external sorting, partition by key, or execute grouping inside the data engine.

However, **closing a group too early** drops items if inputs are not sorted by key or contain late records. Memory optimizations must preserve group completeness guarantees.

### ETL and ELT

- **ETL:** Java workers transform flat rows into `OrderView` and write to a document store or serving table.
- **ELT:** load raw flat rows into a warehouse/lakehouse, then transform via SQL or target engine into nested/curated tables.
- Both approaches must verify the same contracts for keys, snapshots, joins, conflicts, and rerun safety.

## 11. Streaming: Parents Are Incomplete When the First Row Arrives

Consider events arriving sequentially:

| Arrival | Event | Content |
| --- | --- | --- |
| 09:00:01 | E1 | O-01 / L-10 = 31.00 |
| 09:00:05 | E2 | O-02 / L-10 = 30.00 |
| 09:00:11 | E3 | O-01 / L-20 = 8.00 |
| 09:00:15 | E1 replay | O-01 / L-10 = 31.00 |

At 09:00:01, Order `O-01` has only **one** item and a provisional total of `31.00`. After `E3`, Order `O-01` has **two** items and total `39.00`. Publishing the initial state as final misleads consumers with missing items.

Therefore, you need:

- **Provisional output:** intermediate state explicitly subject to updates.
- **Completion semantics:** driven by `OrderClosed`, `expectedLineCount`, source transaction completion, or contracted cutoffs/windows.
- **Event time:** used to group events into windows, distinct from processing time.
- **Watermarks:** estimate event-time progress for window evaluation; watermarks alone do not prove an Order has received all items.
- **Allowed lateness:** defines how long late events are accepted and how published results are amended.
- **State TTL:** do not retain state forever, yet TTL must not be shorter than required replay/correction horizons.

### 11.1. State of an Order

A processor keyed by `(tenantId, orderId)` can maintain:

~~~text
State:
  customerId
  currency
  itemsByLineId
  latestVersion
  completionMarker
  lastUpdatedAt
~~~

Each event is validated, deduplicated by `eventId`/version, and applied according to its type: add item, update item, delete item. If an item changes from `31.00` to `29.00`, the Order delta is **−2.00**, not `+29.00`. You can recompute the full total from item state or retract the old contribution and add the new one; verify either approach thoroughly.

With a state store and a sink supporting upserts keyed by `orderId + version`, event replays must not inflate totals or create duplicate rows. A **`LineDeleted`** event must remove the item from the list and subtract its recorded `lineTotal`.

### 11.2. Out-of-Order and Late Events

If `LineUpdated` version 3 arrives before `LineCreated` version 1, the resolution depends on the contract:

- With **full after-images**, keep the highest version and ignore stale versions.
- With **deltas/patches**, buffer until prior versions arrive or reconstruct from an appropriate snapshot.
- With **deletes**, retain tombstones/versions long enough so stale events do not resurrect deleted items.

Never use processing time as version order when the source provides reliable version numbers. Later arrival does not imply a newer revision.

## 12. Distributed Processing, Backpressure, and Recovery

### 12.1. Partitioning by the Right Key

To build a complete `OrderView`, items of the same order must reach the operator holding that order's state or be brought together safely. Partitioning by `orderId` generally fits this step.

If data is partitioned by `productId` earlier, items of one order scatter across workers; you must **shuffle/repartition** onto the parent key. For multi-tenant systems, use composite key `(tenantId, orderId)`.

An order with a huge item count becomes a **hot key**, overloading one worker. Partial processing and hierarchical merging can help, provided ordering, object size limits, and completeness checks are defined.

### 12.2. Backpressure

When sources outpace sinks, item queues or open Orders in state can exceed RAM. Use bounded buffers, cap concurrency, apply backpressure, and monitor:

- Open Orders count, items held in state, largest group size.
- Ingest → materialized → published latency.
- Late events, dedup/replay counts, conflicts, and orphans.
- Checkpoint duration and size.
- Sink error rate, retries, and unfinalized Order count.

If an Order exceeds size limits, never silently truncate `items` and publish it as complete. Paginate or flag it as non-finalizable per contract limits.

### 12.3. Crash After Writing to Sink

A worker writes Order `O-01` with total `39.00` and crashes before committing its offset. `E3` is replayed upon restart:

- Simply adding `8.00` again without checking event history corrupts the total to `47.00`.
- Applying events with dedup/version checks and upserting state by `orderId` preserves `39.00`.
- An unkeyed append-only sink exposes duplicate `O-01` records to consumers.

Achieving **exactly-once effect** requires coordinating source, state, checkpoints/offsets, and sink; enabling engine checkpointing alone is insufficient if the external sink lacks transactional/idempotent writes.

## 13. Verifying Structure Construction

### 13.1. Count Reconciliation

When every row is routed to a mutually exclusive category:

\[
N_{\text{raw}} =
N_{\text{accepted unique}} +
N_{\text{replay}} +
N_{\text{invalid}} +
N_{\text{filtered}} +
N_{\text{conflict}}
\]

On the initial fixture:

~~~text
4 raw = 3 accepted unique lines + 1 replay
2 distinct orders
~~~

Never treat raw row count, `JOIN` row count, or globally unique `lineId` count as the parent entity count.

### 13.2. Monetary Total Reconciliation

\[
\sum_{\text{orders}} \mathrm{orderTotal}
=
\sum_{\text{unique valid lines}}(\mathrm{quantity}\times\mathrm{unitPrice})
\]

With the sample data: **39.00 + 30.00 = 31.00 + 8.00 + 30.00 = 69.00 USD**. Reconciliation must stay within the same currency, data version, and refund/adjustment policy.

### 13.3. Required Test Scenarios

| Test | Expected Result |
| --- | --- |
| One Order, one item | One Order, one child |
| One Order, multiple items | All children preserved |
| Two Orders sharing `lineId` | Items not mixed |
| Replay with same `LineKey` and payload | Counted once |
| Same `LineKey`, differing payload | Conflict reported or resolved by version |
| Conflicting parent headers | Never randomly pick customer/currency |
| Invalid `quantity`/`unitPrice` | Quarantined; invalid data not published |
| Missing parent | Clear orphan policy applied |
| Multi-1-n `JOIN` | Does not multiply money or items |
| Shuffled input order | Equivalent structure after sorting |
| Empty Order | Not lost if contract requires keeping it |
| `LineUpdated` / `LineDeleted` | Total and item list updated accurately |
| Late-arriving event | Handled via update or finality policy |
| Crash/replay | Does not double Orders or totals |
| Multiple workers | Matches single-worker output at same cutoff |

**Compare structure, not just totals.** Two items swapped between orders still yield a system-wide sum of `69.00`. Assert parent key sets, child key sets, item attributes, per-Order totals, and error counts.

## 14. Progressive Practice Exercises

### Exercise 1 — Choose Keys and Draw the Flow

Using the input table in Section 1, identify the Order key, Item key, and one-to-many relationship. Compute by hand the Order count, valid Item count, `lineTotal`, and `orderTotal`.

**Pass criteria:** Explains why two orders may share `lineId` and why replays create no new items.

### Exercise 2 — Collections and the Stream API

Complete the Java example; add replay metrics. Test adding a row with the same `(orderId, lineId)` but a different price to verify conflict detection, and a row with a different `orderId` sharing an existing `lineId`.

**Pass criteria:** Original dataset produces `O-01=39.00` and `O-02=30.00`; conflicting data is caught.

### Exercise 3 — Multi-Level Nesting and JOINs

Add `Product` and `Category` tables to build `Order → Items → ProductInfo`. Supply an unmapped `productId` and test missing-dimension handling. Also `JOIN` a multi-row `OrderNote` table to observe row multiplication.

**Pass criteria:** Actual item counts do not inflate from the extra `JOIN`, and missing products follow a clear policy.

### Exercise 4 — Round-Trip with `flatMap`

Convert `OrderView` back into normalized line rows via `flatMap`, comparing `(orderId, lineId)` key sets and attributes before and after. Add an empty Order to determine what extra data must be carried.

**Pass criteria:** Explains which fields survive round-trip and which (duplicates, whitespace, empty Orders) cannot be reconstructed without supplementary data.

### Exercise 5 — Streaming State and Amendments

Simulate items arriving at different times, a replay, a `LineUpdated`, and a `LineDeleted` event. Maintain state keyed by `orderId` and emit provisional/final `OrderView` records using versioned upserts.

**Pass criteria:** Amended outputs match batch reconstruction over the same log/snapshot without double-counting replays.

### Exercise 6 — Distributed Execution and Recovery

Partition data by `orderId`, slow down the sink, and kill a worker after writing but before committing offsets. Measure queue depth, state size, lag, retries, and verify state after restart.

**Pass criteria:** Matches single-worker structure and totals at the same cutoff without lost or duplicated items.

## 15. Pre-Publish Checklist

- [ ] Purpose and nested output schema clearly documented.
- [ ] Parent key, child key, and tenant scope defined.
- [ ] One-to-many, many-to-many, or multi-level relationships verified.
- [ ] Rules defined for key normalization, types, and currency/units.
- [ ] Deduplication applied at the proper level; replays distinguished from updates/corrections.
- [ ] Repeated parent metadata checked for consistency; conflicts and orphans have policies.
- [ ] Row multiplication prevented when joining multiple one-to-many tables.
- [ ] Items and parents sorted by meaningful fields rather than arbitrary `Map` order.
- [ ] Derived values such as `lineTotal` and `orderTotal` reconciled.
- [ ] If re-flattening is needed, required preserved information is identified.
- [ ] Batch pipelines have snapshots/cutoffs and idempotent publishing.
- [ ] Streaming pipelines define state, completion semantics, TTL, and late-event policies.
- [ ] Partitioned by appropriate keys with hot-key and backpressure controls.
- [ ] Checkpoints/replays and sinks coordinate to prevent inflated totals.
- [ ] Tests cover duplicates, key conflicts, bad data, multiplying `JOIN`s, and crashes.

**Core takeaway:** Building new structures from flat inputs is an act of **reconstructing business relationships** across rows, not merely converting a `List` to JSON. Java Collections and the Stream API support normalizing, deduplicating, grouping, mapping, joining, and reducing into hierarchical outputs. Across batch, streaming, and distributed execution, uphold contracts for keys, completeness, ordering, state, errors, and recovery so outputs remain both usable and verifiable.
