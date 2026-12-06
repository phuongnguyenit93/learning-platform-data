# Flattening Collections or Nested Structures

> **Data Transformation · DATA_PROCESSING** — In a data processing pipeline, an input record can contain **multiple child records**: an order has a list of items, a customer has multiple addresses, an event has payload elements, or a JSON file has arrays nested inside arrays. **Flattening** converts a nested structure into a stream of elements at the target granularity. In Java Collections and the Stream API, the primary tool is `flatMap`. Understanding this transformation thoroughly helps normalize, filter, join, group, and aggregate without miscounting records or losing parent context.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `map` from `flatMap`, recognizing inputs of type `Stream<List<T>>` and outputs of type `Stream<T>`.
2. Choose the **record grain** before and after flattening: from **order** to **line item**, from **event** to **child record**, or from **tree** to **nodes**.
3. Preserve parent attributes such as `orderId`, `customerId`, event timestamps, or metadata when emitting each child record.
4. Define explicit rules for empty, missing, or `null` collections, malformed child records, key collisions, and join errors.
5. Write Java 17 pipelines using `flatMap`, `Optional.stream`, `groupingBy`, and `BigDecimal`; reconcile record counts and monetary amounts before and after each step.
6. Anticipate memory cost, row inflation, and impacts on batch, streaming, partitioning, state, time windows, and backpressure.

## 2. Why Does Data Need to Be Flattened?

Consider two orders:

```json
[
  {
    "orderId": "O-101",
    "customerId": "C01",
    "items": [
      {"lineId": "L-1", "sku": "PEN",  "quantity": 2, "unitPrice": "10000"},
      {"lineId": "L-2", "sku": "BOOK", "quantity": 1, "unitPrice": "50000"}
    ]
  },
  {
    "orderId": "O-102",
    "customerId": "C02",
    "items": [
      {"lineId": "L-1", "sku": "BAG", "quantity": 1, "unitPrice": "80000"}
    ]
  }
]
```

The dataset has **two orders** but **three line items**. If the question is "how many orders?", the answer is **2**; if the question is "how many line items?", the answer is **3**; if the question is "how many product units were sold?", the answer is **4 units** (`2 + 1 + 1`). These three numbers measure different quantities.

Flattening from order level to line-item level:

| orderId | customerId | lineId | sku | quantity | unitPrice |
|---|---|---|---|---:|---:|
| O-101 | C01 | L-1 | PEN | 2 | 10000 |
| O-101 | C01 | L-2 | BOOK | 1 | 50000 |
| O-102 | C02 | L-1 | BAG | 1 | 80000 |

When flattening, parent attributes `orderId` and `customerId` are **copied onto each child row** so subsequent steps can join, reconcile, or trace back to the order. `lineId=L-1` appears in **two** different orders without necessarily being a duplicate: the line-item key likely needs to be **`(orderId, lineId)`**.

```mermaid
flowchart LR
    A["Order O-101<br/>items: [PEN, BOOK]"] --> F["flatMap: split each item<br/>and carry orderId"]
    B["Order O-102<br/>items: [BAG]"] --> F
    F --> P["O-101 / PEN"]
    F --> Q["O-101 / BOOK"]
    F --> R["O-102 / BAG"]
    P --> G["Filter → Join → Group → SUM"]
    Q --> G
    R --> G
```

**The most important data contract question** is: *before flattening, what does one element represent, and after flattening, what does one element represent?* Without stating this, reports easily use `COUNT(*)` over line items and mistake it for order count.

## 3. How Do `map` and `flatMap` Differ?

### 3.1. `map`: Each Input Produces One Output Value

In terms of types, `map` transforms `Stream<T>` into `Stream<R>`:

```java
<R> Stream<R> map(Function<? super T, ? extends R> mapper)
```

For example, keeping the sub-lists intact while converting strings to uppercase:

```java
List<List<String>> nested = List.of(
    List.of("pen", "book"),
    List.of(),
    List.of("bag")
);

List<List<String>> upperGroups = nested.stream()
    .map(group -> group.stream()
        .map(s -> s.toUpperCase(Locale.ROOT))
        .toList())
    .toList();
// [[PEN, BOOK], [], [BAG]]
```

`map` replaces **the value at each position**. The result remains a **list of lists**.

### 3.2. `flatMap`: Each Input Produces 0, 1, or Many Output Elements

`flatMap` takes a function that produces a `Stream<R>` for each source element, then concatenates the sub-streams into one result stream:

```java
<R> Stream<R> flatMap(
    Function<? super T, ? extends Stream<? extends R>> mapper)
```

```java
List<String> flat = nested.stream()
    .flatMap(List::stream)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();
// [PEN, BOOK, BAG]
```

The empty `List.of()` produces **0 elements** after `flatMap`. The remaining two groups yield 2 and 1 elements. Because `List` is ordered and the pipeline runs sequentially, element order in the example is preserved. If order is business-significant, declare and enforce it via stable keys/sorting when moving to unordered sources or distributed execution.

| Operation | Type Transformation | Example Result | Key Note |
|---|---|---|---|
| `map(List::stream)` | `Stream<List<T>> → Stream<Stream<T>>` | Stream containing three sub-streams | Structure remains nested |
| `map(List::size)` | `Stream<List<T>> → Stream<Integer>` | `[2,0,1]` | One count per group |
| `flatMap(List::stream)` | `Stream<List<T>> → Stream<T>` | `[PEN,BOOK,BAG]` | Removes one collection level |
| `flatMap(x -> Stream.of(...))` | `Stream<T> → Stream<R>` | 0..n outputs per `x` | Can expand or filter elements |
| `flatMap(Optional::stream)` | `Stream<Optional<T>> → Stream<T>` | Only present values remain | Useful when computation may yield no result |

### 3.3. `flatMap` Is Not Only for `List<List<T>>`

A `flatMap` expression can turn any element into a sub-stream. For example:

```java
List<String> tokens = List.of("java stream", "data processing")
    .stream()
    .flatMap(line -> Arrays.stream(line.split(" ")))
    .toList();
// [java, stream, data, processing]
```

This is also flattening: **one string containing multiple words** becomes multiple elements. If the parent record carries metadata that must be preserved, do not emit bare tokens like in the snippet above; create a record such as `Token(sourceId, position, value)`.

## 4. Schema, Keys, and Row Counts When Flattening

Suppose a dataset has `N` parent records, and the `i`-th record has `kᵢ` accepted child records. When flattening one level, the output row count is:

\[
M = \sum_{i=1}^{N} k_i
\]

Therefore, **`M` can be less than, equal to, or greater than `N`**. Never assume a transformation step preserves row count like a simple `map`.

| Case | Before | After `flatMap` | Meaning |
|---|---:|---:|---|
| One order with 3 line items | 1 order | 3 rows | Intentional row expansion |
| One order with 1 line item | 1 order | 1 row | Same row count |
| Order with empty list | 1 order | 0 rows | Order disappears at item-level output |
| Order with `items=null` | 1 order | Undefined | Must choose an error/missing policy |
| `N` orders, average `k` items each | `N` | Approximately `N × k` | Must estimate resources and load |

### Empty Lists and `null`

A **valid empty collection** and an **unprovided collection** rarely mean the same thing:

- `items=[]`: source states the order has **0 line items**; may be valid in a draft order system.
- `items=null` or missing `items`: may indicate bad data, incomplete load, or schema drift.
- `items` containing a `null` element: malformed child record requiring an explicit policy.

Writing `Optional.ofNullable(order.items()).orElse(List.of()).stream()` **forces `null` into empty**; use only when the contract permits. In revenue reporting, silently turning `null` into empty can drop money without any warning. If `items` is required, **validate and quarantine invalid records** before `flatMap`.

### Avoid Confusing Keys After Copying Parent Attributes

For example, flattening yields `(O-101,L-1)` and `(O-101,L-2)`. When deduplicating:

- Using `orderId` alone drops a valid line item.
- Using `lineId` alone may falsely merge lines from different orders.
- Using `(orderId, lineId)` fits if `lineId` is unique **within each order**.
- For redelivered events, you also need `eventId` or `(orderId, version)` to distinguish duplicates from updates.

When inputs include amendments or refunds, you cannot simply run `distinct()` across the whole dataset after `flatMap`; you need versioning and adjustment policies aligned with business rules.

## 5. Pipeline Design: Orders with Multiple Line Items

Input contains orders and line item lists; a customer table maps customers to regions. Goal: **total revenue by day and region**, where line value is:

\[
\text{lineAmount} = \text{quantity} \times \text{unitPrice}
\]

In this example, prices are integer VND with no tax, shipping fee, or discounts. In production systems, how order-level discounts are allocated down to line items must be defined upfront so totals do not drift.

Logical steps:

```mermaid
flowchart LR
    I["List<Order>"] --> F["Filter PAID"]
    F --> L["flatMap items<br/>keep order metadata"]
    L --> V{"Validate each item"}
    V -->|Error| E["Error line with code"]
    V -->|Valid| J["Join region"]
    J -->|Missing reference| U["Unmatched line"]
    J -->|Matched| G["groupBy(day, region)"]
    G --> S["SUM amount<br/>COUNT lines<br/>SUM quantity"]
```

**Example error policy:** an invalid line item is quarantined individually; other valid lines in the same order can still be counted. This choice illustrates `flatMap` and line-level accounting. In financial systems requiring **an order to be completely valid before recognizing revenue**, change the policy to **reject/quarantine the entire order** if any line is invalid. Never adopt partial acceptance without business sign-off.

**Join policy:** inner join with customers on `customerId`; valid lines with no matching region are counted and tracked separately. The reference `Map` ensures at most one region per `customerId` in this example.

## 6. Java 17: Flattening, Validation, Join, and Aggregation

The example below runs standalone on **Java 17+**. `RawOrder` contains `List<RawLine>`; `flatMap` turns each child line into a `ParseResult` carrying the parent order ID. Processing functions do not write to a database or call the network.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class FlattenOrderDemo {
    record RawLine(String lineId, String sku, int quantity,
                   String unitPriceText) {}
    record RawOrder(String orderId, String customerId, String status,
                    String dayText, List<RawLine> lines) {}

    record CleanLine(String orderId, String customerId, LocalDate day,
                     String lineId, String sku, int quantity,
                     BigDecimal lineAmount) {}
    record EnrichedLine(LocalDate day, String region,
                        String orderId, String lineId,
                        int quantity, BigDecimal lineAmount) {}
    record GroupKey(LocalDate day, String region) {}
    record Totals(long lineCount, long quantity, BigDecimal revenue) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(CleanLine line) implements ParseResult {}
    record Rejected(String orderId, String lineId, String reason)
        implements ParseResult {}

    static String normalize(String value) {
        return value == null ? null :
            value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parseLine(RawOrder order, RawLine line) {
        String orderId = normalize(order.orderId());
        String customerId = normalize(order.customerId());
        String lineId = line == null ? null : normalize(line.lineId());

        if (orderId == null || orderId.isBlank())
            return new Rejected("?", lineId, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(orderId, lineId, "MISSING_CUSTOMER_ID");
        if (line == null)
            return new Rejected(orderId, "?", "NULL_LINE");
        if (lineId == null || lineId.isBlank())
            return new Rejected(orderId, "?", "MISSING_LINE_ID");

        String sku = normalize(line.sku());
        if (sku == null || sku.isBlank())
            return new Rejected(orderId, lineId, "MISSING_SKU");
        if (line.quantity() <= 0)
            return new Rejected(orderId, lineId, "INVALID_QUANTITY");
        if (line.unitPriceText() == null)
            return new Rejected(orderId, lineId, "MISSING_UNIT_PRICE");

        String priceText = line.unitPriceText().strip();
        if (!priceText.matches("[0-9]+"))
            return new Rejected(orderId, lineId, "INVALID_UNIT_PRICE");
        BigDecimal unitPrice = new BigDecimal(priceText);
        if (unitPrice.signum() <= 0)
            return new Rejected(orderId, lineId, "INVALID_UNIT_PRICE");

        try {
            LocalDate day = LocalDate.parse(order.dayText().strip());
            BigDecimal lineAmount = unitPrice.multiply(
                BigDecimal.valueOf(line.quantity()));
            return new Accepted(new CleanLine(
                orderId, customerId, day, lineId, sku,
                line.quantity(), lineAmount));
        } catch (DateTimeParseException | NullPointerException ex) {
            return new Rejected(orderId, lineId, "INVALID_DAY");
        }
    }

    public static void main(String[] args) {
        List<RawOrder> source = List.of(
            new RawOrder("O-101", "C01", " PAID ", "2026-11-01", List.of(
                new RawLine("L-1", "PEN", 2, "10000"),
                new RawLine("L-2", "BOOK", 1, "50000")
            )),
            new RawOrder("O-102", "C02", "PAID", "2026-11-01", List.of(
                new RawLine("L-1", "BAG", 1, "80000"),
                new RawLine("L-2", "PEN", 3, "10000")
            )),
            new RawOrder("O-103", "C01", "CANCELLED",
                         "2026-11-01", List.of(
                new RawLine("L-1", "BOOK", 1, "200000")
            )),
            new RawOrder("O-104", "C99", "PAID", "2026-11-01", List.of(
                new RawLine("L-1", "PEN", 2, "10000")
            )),
            new RawOrder("O-105", "C02", "PAID",
                         "2026-11-01", List.of()),
            new RawOrder("O-106", "C02", "PAID", "2026-11-01", List.of(
                new RawLine("L-1", "MYSTERY", 1, "abc")
            ))
        );

        Map<String, String> regionByCustomer =
            Map.of("C01", "Bắc", "C02", "Nam");

        // Each RawOrder has multiple RawLines. Process PAID orders only.
        List<RawOrder> paid = source.stream()
            .filter(o -> "PAID".equals(normalize(o.status())))
            .toList();

        // flatMap: 1 order -> 0..n results, carrying parent order metadata.
        // This example's contract requires lines != null.
        List<ParseResult> parsed = paid.stream()
            .flatMap(order -> order.lines().stream()
                .map(line -> parseLine(order, line)))
            .toList();

        List<Rejected> rejected = parsed.stream()
            .filter(result -> result instanceof Rejected)
            .map(result -> (Rejected) result)
            .toList();

        List<CleanLine> clean = parsed.stream()
            .filter(result -> result instanceof Accepted)
            .map(result -> ((Accepted) result).line())
            .toList();

        // Reference lookup: each line can emit 0 or 1 EnrichedLine.
        List<String> unmatched = clean.stream()
            .filter(line -> !regionByCustomer.containsKey(line.customerId()))
            .map(line -> line.orderId() + "/" + line.lineId())
            .toList();

        List<EnrichedLine> joined = clean.stream()
            .flatMap(line -> Optional.ofNullable(
                    regionByCustomer.get(line.customerId()))
                .map(region -> new EnrichedLine(
                    line.day(), region, line.orderId(), line.lineId(),
                    line.quantity(), line.lineAmount()))
                .stream())
            .toList();

        Map<GroupKey, Totals> report = joined.stream().collect(
            Collectors.groupingBy(
                line -> new GroupKey(line.day(), line.region()),
                Collectors.reducing(
                    new Totals(0L, 0L, BigDecimal.ZERO),
                    line -> new Totals(
                        1L, line.quantity(), line.lineAmount()),
                    (a, b) -> new Totals(
                        a.lineCount() + b.lineCount(),
                        a.quantity() + b.quantity(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        System.out.printf(
            "orders=%d paid=%d flatLines=%d clean=%d invalid=%d joined=%d unmatched=%d groups=%d%n",
            source.size(), paid.size(), parsed.size(), clean.size(),
            rejected.size(), joined.size(), unmatched.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | lines=%d | qty=%d | revenue=%s%n",
                entry.getKey().day(), entry.getKey().region(),
                entry.getValue().lineCount(),
                entry.getValue().quantity(),
                entry.getValue().revenue().toPlainString()));

        rejected.forEach(error -> System.out.printf(
            "REJECT %s/%s %s%n",
            error.orderId(), error.lineId(), error.reason()));
        unmatched.forEach(id ->
            System.out.println("UNMATCHED " + id));
    }
}
```

Expected output:

```text
orders=6 paid=5 flatLines=6 clean=5 invalid=1 joined=4 unmatched=1 groups=2
2026-11-01 | Bắc | lines=2 | qty=3 | revenue=70000
2026-11-01 | Nam | lines=2 | qty=4 | revenue=110000
REJECT O-106/L-1 INVALID_UNIT_PRICE
UNMATCHED O-104/L-1
```

### Stage-by-Stage Metric Breakdown

| Stage | Count | Interpretation |
|---|---:|---|
| Input orders | 6 | Six `RawOrder` instances |
| `PAID` orders | 5 | Excludes `O-103` with `status=CANCELLED` |
| Child lines after `flatMap` | 6 | `O-101`: 2; `O-102`: 2; `O-104`: 1; `O-105`: 0; `O-106`: 1 |
| Valid lines | 5 | One line in `O-106` has invalid price |
| Lines after join | 4 | Line `O-104` missing reference `C99` |
| Output groups | 2 | One North (`Bắc`) group, one South (`Nam`) group |

Invariants to verify:

```text
flatLines = validLines + invalidLines
          = 5 + 1 = 6

validLines = joinedLines + unmatchedLines
           = 4 + 1 = 5

SUM(report.lineCount) = joinedLines = 4
SUM(report.quantity) = 3 + 4 = 7
SUM(report.revenue) = 70000 + 110000 = 180000 VND

SUM(valid paid lineAmount) = 200000 VND
200000 - 180000 = 20000 VND  (O-104 unmatched customer)
```

**Do not infer `orderCount=4` from `lineCount=4`.** The report counts **line items**, whereas the actual number of orders contributing lines is **2** (`O-101` and `O-102`). To add `orderCount` per group, count **distinct `orderId` values within each group**, while checking whether a single order can span multiple groups. Likewise, do not infer **total `PAID` orders** from the line count, since `O-105` has an empty list.

## 7. Preserving Parent Context and Distinguishing Flattening Patterns

### 7.1. Using `flatMap` Directly with Nested Records

Common idiom:

```java
record Customer(String id, List<String> emails) {}
record EmailOwner(String customerId, String email) {}

List<EmailOwner> owners = customers.stream()
    .flatMap(customer -> customer.emails().stream()
        .map(email -> new EmailOwner(customer.id(), email)))
    .toList();
```

The inner lambda still has `customer` in scope, so every emitted row preserves `customerId`. Writing only:

```java
customers.stream()
    .flatMap(customer -> customer.emails().stream())
```

leaves only emails and loses ownership information.

### 7.2. `flatMap(Optional::stream)` for Optional Results

Suppose normalization returns `Optional<CleanItem>`:

```java
List<CleanItem> clean = rawItems.stream()
    .map(this::validateAndNormalize)
    .flatMap(Optional::stream)
    .toList();
```

This is concise, but when data is dropped, **the reason can be lost**. When auditability is needed, return a classified result such as `Accepted`/`Rejected` and tally each branch as shown in the main example.

### 7.3. Multi-Level Flattening

Suppose the hierarchy is `Customer → Orders → Lines`:

```java
record Customer(String id, List<Order> orders) {}
record Order(String id, List<Line> lines) {}
record Line(String sku, int quantity) {}
record CustomerLine(String customerId, String orderId,
                    String sku, int quantity) {}

List<CustomerLine> result = customers.stream()
    .flatMap(customer -> customer.orders().stream()
        .flatMap(order -> order.lines().stream()
            .map(line -> new CustomerLine(
                customer.id(), order.id(),
                line.sku(), line.quantity()))))
    .toList();
```

Each `flatMap` here removes **one level of nesting**. If a `customer` has multiple `orders` and each `order` has multiple `lines`, the output row count equals the sum of line items across all orders of all customers, not a simple product of averages if orders have varying line counts.

### 7.4. Flattening Trees or Recursive JSON

For multi-level JSON of arbitrary depth, a single `flatMap` removes only **one level**; tree traversal requires explicitly defining:

- Leaf-node stopping conditions.
- Node type detection (object, array, primitive).
- Root path notation such as `orders[0].items[1].sku` for provenance.
- Strategies for excessive depth, reference cycles in object graphs, duplicate keys, and resource bounds.

For deep trees, deep recursion can overflow the stack; consider iterative traversal with an explicit stack or queue. When converting JSON containing arrays into tabular rows, declare whether element order or only set membership is preserved.

## 8. Distinguishing Flattening from `join` and `groupingBy`

All three operations change data shape, but their purposes differ:

| Operation | Transformation | Example |
|---|---|---|
| **`map`** | 1 → 1 | Parse unit price string into `BigDecimal` |
| **`flatMap`** | 1 → 0..n | One order into multiple line items |
| **`filter`** | 1 → 0 or 1 | Keep lines with positive quantity |
| **`join`** | Combine two sets by key; 0..n results/key | Enrich customer region |
| **`groupingBy`/aggregate** | Multiple records → one aggregate per group | Sum revenue by `(day, region)` |

`flatMap` **does not automatically join** with another table. When `flatMap` is used to implement a manual lookup/join, verify the key and cardinality contract. For instance, `customerRegions.get(customerId)` returns at most one region; if reference data has multiple regions for the same key, a join can multiply rows and double-count revenue. That is a modeling mistake, not a flaw in `flatMap`.

Operation ordering also matters:

- **Filter `PAID` orders before `flatMap`:** avoids emitting line items for unpaid orders, reducing intermediate volume.
- **Filter by `sku` after `flatMap`:** each element is now a line item with a `sku`; filtering at the order level with `anyMatch` would keep non-matching items too.
- **Aggregate after flattening:** compute `SUM(quantity × unitPrice)` at the line level; using both order totals and summing child line amounts double-counts.

When you must keep orders with zero line items in an **order-level** report, do not use `flatMap` directly and lose those orders. Compute order-level statistics separately, or use the equivalent of a **left outer unnest** if supported, allowing child columns to be `null`. Never synthesize dummy zero-amount lines unless business contracts explicitly allow it.

## 9. Performance and Memory of `flatMap`

Flattening can generate **far more elements than inputs**, so monitor **fan-out**: the number of child rows per parent row.

For example, 1 million orders averaging 8 line items each produce about **8 million line items**. That is a baseline scale estimate, before accounting for orders with thousands of lines or skewed distributions.

In Java:

- `list.stream().flatMap(...).collect(...)` processes elements through the pipeline without necessarily pre-allocating a `List` holding all outputs.
- Calling `toList()` on the flattened stream causes the result list and new objects to grow proportionally to **post-flattening row count**.
- `groupingBy` maintains state proportional to **group count**, which can grow large with high-cardinality keys.
- `sorted` usually buffers substantial data; `distinct` must track seen keys.
- Creating many new records adds allocation/GC overhead. Avoid per-item I/O when batching or pushdown is possible.
- `parallelStream()` can process elements in parallel within a single JVM, but does not provide distributed execution or checkpoints. Never mutate shared `ArrayList`/`HashMap` instances from lambdas in parallel streams.

To bound memory, read orders incrementally from the database/file, transform child lines, and **update aggregates by key** directly in an accumulator. However, explicitly manage where state lives, error policies, and recovery. At large scale, flattening too early increases I/O and network traffic; consider filtering at the parent level, projecting only needed fields, and flattening only where appropriate.

## 10. Batch, Streaming, and Distributed: Same Flattening, Added Responsibilities

### 10.1. Batch: A Finite Snapshot

In batch jobs, you can read a day's files/orders, validate structure, flatten, join, and aggregate into a report. To make reruns reproducible, pin:

- Source dataset and reference table version/snapshot.
- Contracts for empty/`null` collections and invalid records.
- Child line keys, order version, and deduplication rules.
- Output write semantics (e.g., `UPSERT` keyed by `(day, region, snapshotId)`).

When a failure occurs after partial writes, restarting from scratch can duplicate records unless the sink supports idempotency or versioned overwrites.

### 10.2. Streaming: One Event Can Emit Many Child Events

Suppose a source emits `OrderPaid` containing an item list. Flattening turns **one source message into multiple child messages**. You must decide:

1. Preserve the parent `eventId` and attach `lineId` or element position for a stable child key.
2. Whether child event time comes from the order timestamp or a child field, and which window it enters.
3. How replayed source messages are recognized so child lines are not double-counted.
4. Whether order updates, refunds, or list replacements require emitting **retractions/tombstones** for old lines.
5. Error handling for a single bad line: isolate it individually or withhold the entire parent event.

For instance, an `OrderPaid` from `09:59` arrives after `10:05`: its child lines can still belong to event-time window `[09:55,10:00)`. **Watermarks** and allowed lateness policies govern whether already-published results are updated.

Aggregate state and deduplication state must recover consistently with read progress; `flatMap` describes only expansion, **and does not provide replay, checkpointing, or exactly-once guarantees**.

### 10.3. Distributed Processing and Fan-Out

In distributed systems, a partition holding orders with thousands of lines can generate far more work than other partitions, causing **skew** and slowing the whole job. To aggregate by `(day, region)`, records with the same group key must usually be routed to the same aggregator or combined via partial aggregations.

- **Partition by `orderId`** helps process an order's child lines together and deduplicate at the order level.
- **Partition by `(day, region)`** helps aggregate revenue by output key.
- Switching between partitioning schemes typically requires a network **shuffle**.
- When storing keyed/child state, monitor state size, TTL, and storage pressure.
- When source rates exceed processing capacity, **backpressure/flow control** and fan-out caps are essential.

A pipeline with pure `flatMap` logic is easy to rerun over fixed data, yet system-wide correctness still depends on source offsets, per-partition error handling, snapshots, state, and sinks.

## 11. Verification and Observability

Metric sets should separate **parent counts**, **child counts**, **errors**, **joined rows**, and **aggregated results**.

| Metric | Meaning | In the Example |
|---|---|---:|
| `input_order_count` | Source orders received | 6 |
| `paid_order_count` | Orders meeting business filter | 5 |
| `flat_line_count` | Total child lines sent to validation | 6 |
| `invalid_line_count` | Invalid child lines to quarantine | 1 |
| `valid_line_count` | Valid child lines | 5 |
| `unmatched_line_count` | Valid lines missing reference match | 1 |
| `included_line_count` | Lines included in aggregation | 4 |
| `report_group_count` | Output group count | 2 |
| `report_quantity` | Total product units | 7 |
| `report_revenue` | Revenue of included lines | 180000 VND |

Also track **fan-out ratio** (`flat_line_count / paid_order_count`), items-per-order distribution, max items/order, processing latency, parse errors by source, missing join keys, and retry counts. In streaming, also monitor consumer lag, watermark lag, and state size.

Useful tests:

1. A nested list `[a,b]`, `[]`, `[c]` must flatten to `[a,b,c]` in order in the sequential example.
2. An order with `items=[]` must emit no child rows while still being counted in order-level stats.
3. An order with `items=null` must be rejected under the current contract, never silently converted to 0 rows.
4. Lines with the same `lineId` in **two different orders** must be treated as distinct composite keys `(orderId,lineId)`.
5. A child record with an invalid price needs an error code and must never silently count as 0 money.
6. After joining, row counts and monetary totals before/after must reconcile with unmatched rows.
7. Different traversal orders must yield the same **per-group totals** when additions and record-selection rules are order-independent.
8. Replaying a parent event in streaming must not double-count child lines if the contract requires deduplication.
9. When an order updates its item list, verify the amended/retracted outcome for old and new lines.

## 12. Common Pitfalls

- **Confusing `map` with `flatMap`:** `map(Order::items)` still produces `Stream<List<Item>>`.
- **Counting lines as orders:** `COUNT` after flattening normally counts items/lines, not orders.
- **Dropping parent keys:** losing `orderId` prevents reconciliation or order-level deduplication.
- **Equating empty with `null`:** missing data disappears silently.
- **Choosing the wrong duplicate key:** `lineId` may be unique only within one order.
- **Partial acceptance without a contract:** dropping a bad-price line while publishing order revenue as if complete.
- **Unintended one-to-many join:** multiplies rows and revenue when the reference table has duplicate keys.
- **Flattening too early:** increases records transferred before filtering out irrelevant orders.
- **Ignoring fan-out/skew:** a few large orders strain memory, network, and state.
- **Forgetting updates/cancellations:** simply appending new child lines double-counts old revenue.

## 13. Practice Exercises

1. Given a `List<List<Integer>>` containing `[1,2]`, `[]`, and `[3,4]`, write both `map` and `flatMap`, stating the exact output types and element counts.
2. Add a `PAID` order with three line items to the example. Calculate `flat_line_count` and `SUM(report.revenue)` by hand before running the program.
3. Modify the pipeline so the **entire order is quarantined** if any `RawLine` has an invalid price; compare the new revenue with the line-level acceptance policy.
4. Design a `Customer → Orders → Items` structure and use two nested `flatMap` calls to produce `CustomerItem(customerId, orderId, sku, quantity)`.
5. If each `eventId` carries 10 child lines and the message is replayed, propose a child key for deduplication and explain what breaks if only `lineId` is used.
6. Suppose one order has 100,000 items while most orders have 2 items. Which metrics should you monitor and how would you partition work or bound fan-out?
7. Add a distinct `orderCount` metric per `(day, region)` and verify whether it equals `lineCount`.
8. If late-arriving data must be handled by event time, how should `occurredAt` be propagated from the order to child lines so five-minute windows remain accurate?

**Key takeaway:** Flattening with `flatMap` turns an element holding a collection into **0, 1, or many child elements**. Define the record grain, retain parent metadata, specify empty/missing/duplicate rules, and reconcile row counts and values after every step. In DATA_PROCESSING, flattening typically sits between **filtering/normalization** and **joining/grouping/aggregation**; in batch, streaming, or distributed execution, add policies for fan-out, state, event time, backpressure, errors, and reruns.
