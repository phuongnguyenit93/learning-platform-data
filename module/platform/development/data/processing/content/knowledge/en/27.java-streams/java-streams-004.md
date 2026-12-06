# Flattening with flatMap or mapMulti

> **Chapter:** Java Stream  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines across normalization, filtering, transformation, grouping, joins, and aggregation, combining Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while resolving state, time windows, load throttling, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the difference between **`map` (one input → one output)** and **`flatMap`/`mapMulti` (each input → zero, one, or many outputs)**.
2. Write `Stream.flatMap` to flatten child lists, nested data, multi-record lookup results, or `Optional`s into a stream of elements.
3. Write `Stream.mapMulti` (available since Java 16; used in Java 17) with `Consumer<R>` to **emit 0..N elements directly** without necessarily creating a child `Stream` in application code per input.
4. Compare the suitability of the two APIs by data types, expressive complexity, ability to preserve source context, allocation costs, errors, and execution limits.
5. Control **generic typing** for `mapMulti`, `flatMapToInt/Long/Double` and `mapMultiToInt/Long/Double` variants, and handling of `null` and `Optional`.
6. Write a Java 17 example flattening `Order → List<OrderLine> → LineContribution` both ways, reconciling `SUM/COUNT/units` per customer against an independent loop algorithm.
7. Identify risks of **multiplying contributions**, turning a one-to-many join into an incorrect revenue total, and boundaries of lazy pipelines, short-circuiting, parallel execution, streaming, batch, state, and checkpoints.
8. Design tests for empty child lists, multiple elements, nulls, ordering, type conversion errors, duplicate IDs, retries, memory, and per-group outputs.

## 2. Problem: data is nested, yet reporting needs one row per child element

An API returns a **list of orders**, each containing 0 to many order lines:

```text
Order o-01
  customerId = c-01
  status = PAID
  lines = [
    {lineId=l-01, quantity=2, unitPrice=10.00},
    {lineId=l-02, quantity=1, unitPrice=15.00}
  ]

Order o-02
  customerId = c-02
  status = PAID
  lines = [
    {lineId=l-03, quantity=3, unitPrice=5.00}
  ]

Order o-03
  status = PENDING
  lines = [...]

Order o-04
  status = PAID
  lines = []
```

To calculate revenue by **each paid order line**, the input structure `List<Order>` is not the most convenient shape: `Order` contains a `lines` list. We want to produce `Stream<LineContribution>`:

```text
(o-01,c-01,l-01, quantity=2, amount=20.00)
(o-01,c-01,l-02, quantity=1, amount=15.00)
(o-02,c-02,l-03, quantity=3, amount=15.00)
...
```

Note: `o-04` has **0 lines**, producing no contribution; `o-03` is PENDING so it contributes no revenue, though its data may still need schema validation per contract.

This is **flattening**: turning a parent–child structure into a flat stream of records where one input can yield **0, 1, or N elements**.

```mermaid
flowchart LR
    A["Stream<Order>"] --> B["Validate, filter / choose expansion"]
    B --> C{"Flatten"}
    C --> D["flatMap(order → Stream<LineContribution>)"]
    C --> E["mapMulti((order, out) → out.accept(...))"]
    D --> F["Stream<LineContribution>"]
    E --> F
    F --> G["groupBy(customerId)"]
    G --> H["SUM(amount), COUNT(lines), SUM(quantity)"]
```

**Flattening does not mean aggregation.** `flatMap` and `mapMulti` change the **count/scope of elements** in the stream; `collect`/`reduce` are what combine those elements into a summary result.

## 3. Quick comparison of map, flatMap, and mapMulti

| API | Input to function | Output produced | Return type | Suitable for |
|---|---|---|---|---|
| `map` | One element `T` | Exactly one `R`, even when `R` is a List | `Stream<R>` | Normalization, field projection, 1:1 transformation |
| `flatMap` | One element `T` | A `Stream<R>` of 0..N elements | Flattened `Stream<R>` | Child data already well-represented as a Stream, multi-level nesting |
| `mapMulti` | One `T` and `Consumer<R>` | Calls `accept` 0..N times | Flattened `Stream<R>` | Each input yields few elements, filtering/branching and direct emission |

### Output size example

Suppose there are three orders with line counts `[2,0,3]`:

```text
map(Order::lines):
  Stream<List<Line>>:
    [line1,line2], [], [line3,line4,line5]
  Outer stream ELEMENT COUNT = 3.

flatMap(order -> order.lines().stream()):
  Stream<Line>:
    line1,line2,line3,line4,line5
  Element count = 5.

mapMulti((order,out) -> for each line out.accept(line)):
  Stream<Line>:
    line1,line2,line3,line4,line5
  Element count = 5.
```

**Do not use `map` followed by casting/`toString` to process nested data.** `map` can legitimately create `Stream<List<Line>>`, yet if business logic needs to traverse every `Line`, a flattening step is still required.

## 4. Contract of Stream.flatMap

For `Stream<T>`, the conceptual signature of `flatMap` is:

```java
<R> Stream<R> flatMap(
    Function<? super T, ? extends Stream<? extends R>> mapper
)
```

*This is a simplified signature to explain the API, not a new declaration in the project.*

For each element `T`, the mapper returns a `Stream<R>`. `flatMap` concatenates the elements of those substreams into the result stream:

```java
List<List<String>> batches = List.of(
    List.of("p-01", "p-02"),
    List.of(),
    List.of("p-03")
);

List<String> ids = batches.stream()
    .flatMap(List::stream)
    .toList();
// ["p-01", "p-02", "p-03"]
```

### Easy-to-miss API details

- `flatMap` is an **intermediate operation**: it builds a lazy pipeline; actual processing occurs when a terminal operation like `toList`/`collect`/`count` runs.
- Each substream is consumed by `flatMap` and **closed** once processing that substream completes per contract. If the mapper creates a resource-backed Stream, see Section 21 on resource and error handling.
- If the `flatMap` mapper returns `null`, the API treats it **as an empty stream** per contract. That does not mean all `null` data inside nested structures is valid; freeze the schema explicitly and prefer `Stream.empty()` to express intent clearly.
- The mapper should be **non-interfering** and **stateless** (not relying on external mutable state) for most Stream operations.
- A substream emitting a very large number of elements can still create massive work; flattening imposes no automatic quota or memory cap on collected results.

### Mapper returning 0, 1, or many elements

```java
Stream<String> normalized = List.of("", " A ", " B,C ").stream()
    .flatMap(raw -> {
        if (raw.isBlank()) return Stream.empty();
        return Arrays.stream(raw.split(","))
            .map(String::strip)
            .filter(token -> !token.isEmpty());
    });
```

The snippet requires importing `Stream`, `Arrays`, and `List`. It only illustrates flattening simple tokens, **not a general-purpose CSV parser**: quoted commas/newlines require a proper parser library and provenance tracking per data contract.

## 5. Contract of Stream.mapMulti

`Stream.mapMulti` was introduced in **Java 16**, so it is available in this module's Java 17. Conceptual signature:

```java
<R> Stream<R> mapMulti(
    BiConsumer<? super T, ? super Consumer<R>> mapper
)
```

Instead of returning a substream, the callback receives:

1. The source element `T`.
2. A `Consumer<R> downstream` provided by the Stream.

To emit an element, call `downstream.accept(value)`. **Calling 0 times** means the source element produces no result; **calling multiple times** emits multiple results.

```java
List<List<String>> batches = List.of(
    List.of("p-01", "p-02"),
    List.of(),
    List.of("p-03")
);

List<String> ids = batches.stream()
    .<String>mapMulti((batch, out) -> {
        for (String id : batch) {
            out.accept(id);
        }
    })
    .toList();
// ["p-01", "p-02", "p-03"]
```

### What `mapMulti` is not

- Not "multi-threading," despite having `Multi` in its name. It can execute inside either sequential or parallel Streams depending on the source/pipeline.
- Not a long-lived queue: **never retain a reference to `out` to call `accept` after the callback returns** or from an asynchronous task.
- Does not automatically guarantee unique outputs; each `accept` call emits an element into the stream, even with the same ID.
- Does not automatically manage source ACKs, checkpoints, retries, window state, joins, or side effects.
- Not guaranteed to always be faster than `flatMap`. The default implementation described in the specification may use an internal buffer and `flatMap`; performance characteristics must be benchmarked on the target JDK, workload, and terminal operation.

### Note on generic type inference

When `mapMulti` is called without enough target type context, Java can infer an overly broad type like `Object`:

```java
List<String> tokens = List.of("a", "", "b").stream()
    .<String>mapMulti((s, out) -> {
        if (!s.isEmpty()) {
            out.accept(s);
        }
    })
    .toList();
```

`.<String>mapMulti` is a **type witness** telling the compiler `R`. This is especially useful when the pipeline continues with methods specific to type `R` or when assigning the result of `toList()`.

## 6. Three dimensions to distinguish: element count, semantics, and ownership

A flattening operation does more than change `Stream<List<T>>` into `Stream<T>`; it changes **what unit is counted and what unit generates business effect**.

| Metric | Before flatten | After flatten Order → Line |
|---|---|---|
| `count()` | Number of orders | Number of emitted order lines |
| `distinct()` | Distinct orders by `equals/hashCode` | Distinct order lines by `equals/hashCode` |
| `limit(5)` | Five orders | Five order lines (might not cover even one order) |
| `groupingBy(customerId)` | One contribution/order if `Order` is grouped | One contribution/line |
| `SUM` | Can use normalized order total | Sum of lines; must avoid double-counting |
| `sourceOrdinal` | Order index in source | Must also keep `lineIndex/lineId` when flattening |

If you want `COUNT(orders)`, do not use the post-flatten line count as the answer; for empty order `o-04`, the line count is 0, yet the order exists. Conversely, if you want `COUNT(order_lines)`, flatten to that exact data layer.

### Preserving provenance when flattening

When an `Order` spawns multiple `LineContribution`s, each output element should carry at least:

```text
orderId, customerId, lineId, quantity, amount
```

Real pipelines may also need `sourceId`, `sourceVersion`, `recordOrdinal`, `lineOrdinal`, `schemaVersion`, and `ruleVersion`. Emitting only `amount` makes it hard later to trace which line caused a total discrepancy.

## 7. Running Dataset: PAID orders, PENDING orders, and empty lists

Consider seven normalized orders:

| orderId | customerId | status | Lines (`quantity × unitPrice`) | Valid revenue |
|---|---|---|---|---:|
| `o-01` | `c-01` | PAID | `l-01: 2×10.00`, `l-02: 1×15.00` | 35.00 |
| `o-02` | `c-02` | PAID | `l-03: 3×5.00` | 15.00 |
| `o-03` | `c-01` | PENDING | `l-04: 7×100.00` | 0.00 |
| `o-04` | `c-01` | PAID | *(empty)* | 0.00 |
| `o-05` | `c-03` | PAID | `l-05: 1×8.50`, `l-06: 2×4.25` | 17.00 |
| `o-06` | `c-02` | PAID | `l-07: 1×6.00` | 6.00 |
| `o-07` | `c-03` | PAID | `l-08: 2×9.00` | 18.00 |

For **flattening lines of PAID orders**:

- Input orders = **7**.
- PAID orders = **6**; PENDING = **1**.
- PAID orders with no lines = **1**.
- Emitted `LineContribution` rows = **7** (not 6 orders, and not 8 lines across all statuses).
- Total **product units** `SUM(quantity)` = **12**.
- Total revenue `SUM(quantity × unitPrice)` = **91.00 USD**.

Per-customer results:

| customerId | SUM(amountUsd) | COUNT(lines) | SUM(units) |
|---|---:|---:|---:|
| `c-01` | 35.00 | 2 | 3 |
| `c-02` | 21.00 | 2 | 4 |
| `c-03` | 35.00 | 3 | 5 |
| **Total** | **91.00** | **7** | **12** |

These numbers form the **hand-computed oracle** to reconcile both APIs. The empty PAID order does not appear in `COUNT(lines)`, though if business reporting asks for `COUNT(paidOrders)` it must still be counted at the order level.

## 8. Complete Java 17: flatMap, mapMulti, and loop oracle

The following example is self-contained with no dependencies outside Java 17. The program:

1. Freezes the source as an immutable `List<Order>`; each `OrderLine` has an ID.
2. Validates **every order and every line** before filtering `PAID`, preventing schema-invalid PENDING records from being hidden.
3. Builds `LineContribution` via `flatMap`.
4. Builds the same result via `mapMulti`, where the `PAID` filter lives right inside the callback.
5. Reconciles the entire contribution list, per-customer stats, and a non-Stream loop oracle.
6. Verifies PAID order count, empty orders, and expected figures separately.

**Contract:** `orderId` unique within snapshot, `lineId` unique within each order, `quantity > 0`, `unitPrice` in USD with exactly two decimal places and non-negative; `Order`, `OrderLine`, and `LineContribution` are `record`s with immutable data used in the example.

Save as `FlattenOrdersExample.java`:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class FlattenOrdersExample {
    enum Status { PAID, PENDING }

    record OrderLine(
        String lineId,
        int quantity,
        BigDecimal unitPriceUsd
    ) {}

    record Order(
        String orderId,
        String customerId,
        Status status,
        List<OrderLine> lines
    ) {}

    record LineContribution(
        String orderId,
        String customerId,
        String lineId,
        long units,
        BigDecimal amountUsd
    ) {}

    record Stats(
        BigDecimal amountUsd,
        long lines,
        long units
    ) {
        Stats plus(Stats other) {
            return new Stats(
                amountUsd.add(other.amountUsd()),
                Math.addExact(lines, other.lines()),
                Math.addExact(units, other.units())
            );
        }
    }

    record Summary(
        Map<String, Stats> byCustomer,
        long totalLines,
        long totalUnits,
        BigDecimal totalAmountUsd
    ) {}

    static void requireText(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("MISSING_" + field);
        }
    }

    static Order checked(Order order) {
        if (order == null) {
            throw new IllegalArgumentException("NULL_ORDER");
        }
        requireText(order.orderId(), "ORDER_ID");
        requireText(order.customerId(), "CUSTOMER_ID");
        if (order.status() == null || order.lines() == null) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }

        Set<String> lineIds = new HashSet<>();
        for (OrderLine line : order.lines()) {
            if (line == null) {
                throw new IllegalArgumentException("NULL_LINE");
            }
            requireText(line.lineId(), "LINE_ID");
            if (!lineIds.add(line.lineId())
                    || line.quantity() <= 0
                    || line.unitPriceUsd() == null
                    || line.unitPriceUsd().signum() < 0
                    || line.unitPriceUsd().scale() != 2) {
                throw new IllegalArgumentException(
                    "INVALID_OR_DUPLICATE_LINE");
            }
        }
        return order;
    }

    static void validateUniqueOrders(List<Order> source) {
        Set<String> orderIds = new HashSet<>();
        for (Order order : source) {
            checked(order);
            if (!orderIds.add(order.orderId())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_ORDER_ID");
            }
        }
    }

    static LineContribution contribution(
            Order order, OrderLine line) {
        BigDecimal amount = line.unitPriceUsd()
            .multiply(BigDecimal.valueOf(line.quantity()));
        return new LineContribution(
            order.orderId(),
            order.customerId(),
            line.lineId(),
            line.quantity(),
            amount
        );
    }

    // Approach A: create a substream for each PAID Order.
    static List<LineContribution> viaFlatMap(List<Order> source) {
        return source.stream()
            .map(FlattenOrdersExample::checked)
            .filter(order -> order.status() == Status.PAID)
            .flatMap(order -> order.lines().stream()
                .map(line -> contribution(order, line)))
            .toList();
    }

    // Approach B: call downstream.accept 0..N times in callback.
    static List<LineContribution> viaMapMulti(List<Order> source) {
        return source.stream()
            .map(FlattenOrdersExample::checked)
            .<LineContribution>mapMulti((order, downstream) -> {
                if (order.status() != Status.PAID) {
                    return; // 0 contributions for PENDING.
                }
                for (OrderLine line : order.lines()) {
                    downstream.accept(contribution(order, line));
                }
            })
            .toList();
    }

    // Oracle: ordinary loop without flatMap/mapMulti.
    static List<LineContribution> direct(List<Order> source) {
        List<LineContribution> result = new ArrayList<>();
        for (Order order : source) {
            checked(order);
            if (order.status() != Status.PAID) {
                continue;
            }
            for (OrderLine line : order.lines()) {
                result.add(contribution(order, line));
            }
        }
        return List.copyOf(result);
    }

    static Summary summarize(List<LineContribution> rows) {
        Map<String, Stats> totals = new HashMap<>();
        long lines = 0;
        long units = 0;
        BigDecimal amount = new BigDecimal("0.00");

        for (LineContribution row : rows) {
            Stats delta = new Stats(
                row.amountUsd(), 1L, row.units());
            totals.merge(row.customerId(), delta, Stats::plus);
            lines = Math.addExact(lines, 1L);
            units = Math.addExact(units, row.units());
            amount = amount.add(row.amountUsd());
        }
        return new Summary(
            Map.copyOf(totals), lines, units, amount);
    }

    static OrderLine line(
            String id, int quantity, String price) {
        return new OrderLine(
            id, quantity, new BigDecimal(price));
    }

    static Order order(
            String id, String customer, Status status,
            OrderLine... lines) {
        return new Order(
            id, customer, status, List.of(lines));
    }

    public static void main(String[] args) {
        List<Order> source = List.of(
            order("o-01", "c-01", Status.PAID,
                line("l-01", 2, "10.00"),
                line("l-02", 1, "15.00")),
            order("o-02", "c-02", Status.PAID,
                line("l-03", 3, "5.00")),
            order("o-03", "c-01", Status.PENDING,
                line("l-04", 7, "100.00")),
            order("o-04", "c-01", Status.PAID),
            order("o-05", "c-03", Status.PAID,
                line("l-05", 1, "8.50"),
                line("l-06", 2, "4.25")),
            order("o-06", "c-02", Status.PAID,
                line("l-07", 1, "6.00")),
            order("o-07", "c-03", Status.PAID,
                line("l-08", 2, "9.00"))
        );

        validateUniqueOrders(source);
        List<LineContribution> flat = viaFlatMap(source);
        List<LineContribution> multi = viaMapMulti(source);
        List<LineContribution> oracle = direct(source);

        Summary directSummary = summarize(oracle);
        Summary flatSummary = summarize(flat);
        Summary multiSummary = summarize(multi);

        // Also use Stream API to check PAID order count,
        // without confusing it with post-flatten line count.
        long paidOrders = source.stream()
            .filter(o -> o.status() == Status.PAID)
            .count();
        long emptyPaidOrders = source.stream()
            .filter(o -> o.status() == Status.PAID)
            .filter(o -> o.lines().isEmpty())
            .count();

        // Independent Stream aggregation over row traversal.
        Map<String, Stats> streamGrouped = oracle.stream()
            .collect(Collectors.toMap(
                LineContribution::customerId,
                row -> new Stats(
                    row.amountUsd(), 1L, row.units()),
                Stats::plus
            ));

        if (!flat.equals(oracle)
                || !multi.equals(oracle)
                || !flatSummary.equals(directSummary)
                || !multiSummary.equals(directSummary)
                || !streamGrouped.equals(directSummary.byCustomer())
                || source.size() != 7
                || paidOrders != 6
                || emptyPaidOrders != 1
                || directSummary.totalLines() != 7
                || directSummary.totalUnits() != 12
                || directSummary.totalAmountUsd()
                    .compareTo(new BigDecimal("91.00")) != 0
                || !new Stats(new BigDecimal("35.00"), 2, 3)
                    .equals(streamGrouped.get("c-01"))
                || !new Stats(new BigDecimal("21.00"), 2, 4)
                    .equals(streamGrouped.get("c-02"))
                || !new Stats(new BigDecimal("35.00"), 3, 5)
                    .equals(streamGrouped.get("c-03"))) {
            throw new AssertionError("FLATTEN_RECONCILIATION_FAILED");
        }

        System.out.println(
            "Orders=" + source.size()
            + " PaidOrders=" + paidOrders
            + " EmptyPaidOrders=" + emptyPaidOrders);
        System.out.println(
            "Lines=" + directSummary.totalLines()
            + " Units=" + directSummary.totalUnits()
            + " Amount=" + directSummary.totalAmountUsd()
                .toPlainString());
        new TreeMap<>(directSummary.byCustomer())
            .forEach((customer, stats) ->
                System.out.println(customer
                    + " amount=" + stats.amountUsd().toPlainString()
                    + " lines=" + stats.lines()
                    + " units=" + stats.units()));
        System.out.println("flatMap == mapMulti == oracle: true");
    }
}
```

Expected output:

```text
Orders=7 PaidOrders=6 EmptyPaidOrders=1
Lines=7 Units=12 Amount=91.00
c-01 amount=35.00 lines=2 units=3
c-02 amount=21.00 lines=2 units=4
c-03 amount=35.00 lines=3 units=5
flatMap == mapMulti == oracle: true
```

## 9. Dissecting the example: two APIs, same result, different paths

### The `flatMap` path

```java
source.stream()
    .map(FlattenOrdersExample::checked)
    .filter(order -> order.status() == Status.PAID)
    .flatMap(order -> order.lines().stream()
        .map(line -> contribution(order, line)))
    .toList();
```

A PAID `Order` is opened into `Stream<OrderLine>`; each line converts to `LineContribution`, retaining parent `orderId/customerId`. An `Order` with an empty list returns an empty stream; PENDING is filtered out before flattening.

### The `mapMulti` path

```java
source.stream()
    .map(FlattenOrdersExample::checked)
    .<LineContribution>mapMulti((order, downstream) -> {
        if (order.status() != Status.PAID) return;
        for (OrderLine line : order.lines()) {
            downstream.accept(contribution(order, line));
        }
    })
    .toList();
```

Does not explicitly construct a child `Stream` per order. Inside the callback:

- PENDING → calls `accept` **0 times**.
- PAID with `lines=[]` → calls **0 times**.
- PAID with two lines → calls **2 times**.

**Do not reorder validation improperly:** both paths run `map(checked)` before deciding contributions. Validating lines only after filtering could hide schema errors in PENDING orders; that changes business rules rather than being a neutral technical optimization.

### Oracle and invariants

`direct(source)` uses two `for` loops without calling `flatMap` or `mapMulti` to verify every `LineContribution` in source order. `summarize` uses `BigDecimal` and `Map.merge`; `Collectors.toMap` acts as an additional check. Comparing **both the full list** and **per-customer `Stats`** catches line duplication/drops, wrong customer IDs, and wrong price multiplications.

`Stream.toList()` in Java 17 returns an unmodifiable List; **do not** assume you can call `remove` directly as on an `ArrayList`. `List.copyOf` in the oracle also returns an unmodifiable List. If a pipeline needs to mutate a working copy, explicitly create `new ArrayList<>(...)`.
## 10. When to prefer flatMap?

`flatMap` is usually most readable when each element **already holds a list or child Stream** and the transformation can be written concisely:

```java
List<String> allTags = orders.stream()
    .flatMap(order -> order.tags().stream())
    .toList();
```

*This snippet assumes `orders` holds objects with `tags(): List<String>`; it is an illustrative pattern, not the `Order` type from Section 8.*

### Common scenarios

1. **Flattening a List of Lists:** `batches.stream().flatMap(List::stream)`.
2. **Multi-level flattening:** order → line → discount, container → file → record.
3. **Mapper already returning a Stream:** `flatMap(this::queryToStream)` composes naturally with existing APIs.
4. **Optional already holding a result:** `Stream<Optional<T>>.flatMap(Optional::stream)` extracts present values.
5. **Each input spawns a substream with additional operations:** `order.lines().stream().filter(...).map(...)`.

A `flatMap` pipeline highlights the **child element flow** and lets you chain substream filter/map operations cleanly. Still, determine whether "opening" each substream carries meaningful overhead in real workloads.

### Do not choose purely by line count

`flatMap` is neither wrong nor slow by default. It can suit better than `mapMulti` when composing multi-stage sub-pipelines, when sources are already Streams, or when clarity outweighs tiny allocation savings.

Conversely, if the entire callback is just:

```java
.flatMap(order -> order.lines().stream())
```

then `mapMulti` can avoid explicitly creating a substream per order in **user code**, though true performance depends on the JDK implementation and actual element counts.

## 11. When to prefer mapMulti?

`mapMulti` is especially expressive when an element may:

- Emit zero results, acting like a filter.
- Emit one result, acting like a conditional map.
- Emit a few results via a short loop.
- Branch to emit different shapes sharing a common type `R`.

Example parsing text lines into `int` without creating substreams:

```java
List<Integer> ids = List.of("10", "", "20").stream()
    .<Integer>mapMulti((raw, downstream) -> {
        if (!raw.isBlank()) {
            downstream.accept(Integer.parseInt(raw));
        }
    })
    .toList();
// [10, 20]
```

**Note:** `Integer.parseInt` still throws on input like `"abc"`. Never add `catch(Exception ignored)` to silently drop bad inputs if the business contract requires recording errors.

### Branching into multiple records

An event can produce 0..2 **data** actions:

```java
record Alert(String kind, String id) {}

List<Alert> alerts = List.of("warn-1", "error-2").stream()
    .<Alert>mapMulti((raw, out) -> {
        if (raw.startsWith("warn-")) {
            out.accept(new Alert("WARN", raw));
        }
        if (raw.startsWith("error-")) {
            out.accept(new Alert("ERROR", raw));
            out.accept(new Alert("AUDIT", raw));
        }
    })
    .toList();
```

The result contains one WARN alert and two ERROR/AUDIT alerts for the second event. This only **constructs event data in the Stream**; `out.accept` does not mean emails were sent, broker writes occurred, or audit records were committed to a database.

### Do not retain the downstream Consumer for later

Broken idea:

```java
// WRONG pseudocode: using downstream after mapper returns.
stream.mapMulti((value, out) -> {
    executor.submit(() -> out.accept(transform(value)));
});
```

A `mapMulti` callback must emit elements **synchronously within the current invocation**. Never pass `out` to threads/background tasks, store it in static/instance fields, or use it after the mapper returns. For async I/O, use an async API with explicit completion/ordering/backpressure and turn **completed results** into a Stream at an appropriate boundary.

## 12. Generics, type witnesses, and handling multiple output types

`mapMulti` often needs an explicit `R` type argument because Java only sees `out.accept` calls inside the lambda. When the pipeline lacks clear target typing, the compiler may infer `Object`.

```java
List<Integer> result = List.of("1", "", "2").stream()
    .<Integer>mapMulti((text, out) -> {
        if (!text.isEmpty()) out.accept(Integer.valueOf(text));
    })
    .toList();
```

`.<Integer>` states the output type explicitly. With `flatMap`, the type is usually inferred from the `Stream<Integer>` returned by the mapper:

```java
List<Integer> result = List.of("1", "", "2").stream()
    .flatMap(text -> text.isEmpty()
        ? Stream.<Integer>empty()
        : Stream.of(Integer.valueOf(text)))
    .toList();
```

### Do not emit unrelated types without a shared contract

```java
// Questionable pseudocode: mixing integers and strings,
// making schema stability hard for downstream.
.<Object>mapMulti((raw, out) -> {
    out.accept(123);
    out.accept("123");
})
```

In `DATA_PROCESSING` pipelines, define a shared type such as `ValidationResult` or a sealed interface when variants are truly needed, so compile-time types check the outcome. Example:

```java
sealed interface ParseOutcome
    permits Accepted, Rejected {}

record Accepted(long amountMinor) implements ParseOutcome {}
record Rejected(String errorCode) implements ParseOutcome {}

List<ParseOutcome> outcomes = List.of("100", "bad").stream()
    .<ParseOutcome>mapMulti((raw, out) -> {
        try {
            out.accept(new Accepted(Long.parseLong(raw)));
        } catch (NumberFormatException ex) {
            out.accept(new Rejected("INVALID_AMOUNT"));
        }
    })
    .toList();
```

This example keeps failures as **data** for quarantine instead of silently dropping unparseable strings. It omits full currency rules (currency, scale, overflow, format), merely illustrating a typed result.

## 13. Null, Optional, and absent child lists

Real source data may contain:

1. `lines=[]`: valid but empty list.
2. `lines=null`: missing data or schema violation, depending on contract.
3. `line=null`: corrupted element inside the list.
4. `Optional.empty()`: lookup result **has no value**, potentially a valid case.
5. A child record whose status makes it ineligible for emission.

**Never assume all five cases mean "zero contribution."** In Section 8's example, `lines=null` or `line=null` are validation errors, whereas `lines=[]` is valid.

### Null list — reject vs treat as empty

When the contract says `null` = "no lines," you *can* write:

```java
.flatMap(order -> order.lines() == null
    ? Stream.<OrderLine>empty()
    : order.lines().stream())
```

However, if `null` indicates corrupt data, this line **masks the error**. Validate and quarantine instead of silently converting to empty.

### Optional.stream in Java 9+

```java
List<Optional<String>> lookups = List.of(
    Optional.of("c-01"),
    Optional.empty(),
    Optional.of("c-02")
);

List<String> customers = lookups.stream()
    .flatMap(Optional::stream)
    .toList();
// [c-01, c-02]
```

`Optional::stream` creates a Stream of 0 or 1 element. If business rules require recording `REFERENCE_NOT_FOUND` for each `Optional.empty()`, do not simply flatten and lose the source ID; carry a `LookupResult` holding locator and outcome.

### Stream.ofNullable and null mappers

`Stream.ofNullable(x)` (Java 9+) creates a 0-element stream if `x == null`, or 1 element if non-null. `flatMap` also treats a `null` mapper return as an empty stream per contract. Even so, learners should use `Optional`, `Stream.empty()`, or typed error outcomes per policy rather than relying on "null swallowing" to turn invalid data into success.

In `mapMulti`, emitting `out.accept(null)` is type-compatible, yet downstream collectors/operations may reject nulls. Conversely, never calling `accept` means "emit 0 elements." Distinguish **one null-valued element** from **zero elements**.

## 14. Multi-level flattening without losing parent context

A three-level model:

```text
Department
 ├── Team
 │    ├── Member
 │    └── Member
 └── Team
      └── Member
```

To emit `MemberReference(departmentId,teamId,memberId)`, you must carry both parent IDs.

Concise example with Java 17 records:

```java
record Member(String id) {}
record Team(String id, List<Member> members) {}
record Department(String id, List<Team> teams) {}
record MemberReference(
    String departmentId, String teamId, String memberId) {}
```

Using `flatMap` keeping context via nested lambdas:

```java
List<MemberReference> refs = departments.stream()
    .flatMap(dep -> dep.teams().stream()
        .flatMap(team -> team.members().stream()
            .map(member -> new MemberReference(
                dep.id(), team.id(), member.id()))))
    .toList();
```

Using `mapMulti` emitting directly:

```java
List<MemberReference> refs = departments.stream()
    .<MemberReference>mapMulti((dep, out) -> {
        for (Team team : dep.teams()) {
            for (Member member : team.members()) {
                out.accept(new MemberReference(
                    dep.id(), team.id(), member.id()));
            }
        }
    })
    .toList();
```

These snippets assume `departments: List<Department>` is initialized and all lists are non-null. If source validation is needed, perform it prior to flattening.

### Flatten only what makes sense

Not **every** level should be flattened. If business logic computes `COUNT(departments)` or `COUNT(teams)`, flattening down to Member changes the counted unit. With many-to-many data, flattening can emit multiple `MemberReference` rows for the same member across teams; decide whether uniqueness is by `(departmentId,teamId,memberId)` or `memberId`.

## 15. Primitive variants: flatMapToInt and mapMultiToInt

When each record emits numeric primitive values for aggregation, Java Streams offer primitive specializations avoiding some boxing cost:

- `flatMapToInt`, `flatMapToLong`, `flatMapToDouble` return `IntStream`, `LongStream`, `DoubleStream`.
- `mapMultiToInt`, `mapMultiToLong`, `mapMultiToDouble` invoke primitive consumers directly and return primitive streams.
- `mapToInt`/`mapToLong` turn **one** element into **one** primitive; they do not flatten 0..N.

### Example summing total PAID item units

Using `source` and types from Section 8:

```java
int unitsViaFlatMap = source.stream()
    .filter(order -> order.status() == Status.PAID)
    .flatMapToInt(order -> order.lines().stream()
        .mapToInt(OrderLine::quantity))
    .sum();

int unitsViaMapMulti = source.stream()
    .mapMultiToInt((order, out) -> {
        if (order.status() == Status.PAID) {
            for (OrderLine line : order.lines()) {
                out.accept(line.quantity());
            }
        }
    })
    .sum();
// Both equal 12 for the sample data.
```

Note that both snippets focus on flatten/aggregate, assuming inputs passed validation as in the main example. In real pipelines, validation must be placed consistently rather than trusting `quantity` blindly.

### Overflow and currency

`IntStream.sum()` and `LongStream.sum()` do not automatically signal overflow; large unit volumes may require `long` with `Math.addExact` or `BigInteger`. Never convert USD amounts to `double` to run `mapMultiToDouble` if exact currency reconciliation is required. You may store **minor units** in `long` when currency/scale rules and overflow bounds are controlled.

## 16. Ordering, deterministic output, and unordered sources

A Java `List<Order>` has **encounter order**. In sequential `stream()`, `flatMap` or `mapMulti` emits child elements in the order produced by the mapper/callback. In the main example, lines preserve order sequence and each order's line order.

```text
source List:
  o-01: l-01, l-02
  o-02: l-03
  o-03: PENDING
  o-04: []
  o-05: l-05, l-06
  o-06: l-07
  o-07: l-08

flatten output:
  l-01, l-02, l-03, l-05, l-06, l-07, l-08
```

### When is order unreliable?

- Iterating `HashSet`/`HashMap` has no guaranteed encounter order.
- Calling `unordered()` can drop encounter order guarantees for subsequent stages.
- `parallelStream().forEach` does not guarantee callback order matches encounter order.
- External operations, collectors, or sinks may not retain order even when the upstream Stream is ordered.
- When multiple enrichment tasks finish asynchronously, completion order is neither event-time nor version order.

When deterministic output is needed for files or checksums, sort by a **business-defined sort key**, such as `(orderId,lineOrdinal)` or `(eventTime,eventId)` with a comparator. Never make `HashMap` iteration order part of a contract.

### Do not use order as a substitute for idempotency

Two copies of the same `lineId` at different positions are still emitted twice by `flatMap`/`mapMulti`. `sorted()` only changes position, without eliminating duplicates. `distinct()` relies on `equals/hashCode` and maintains state, which may not match business keys. Deduplicate by `(source,eventId,lineId,revision)` or a ledger per contract.

## 17. Lazy evaluation, short-circuiting, and expansion costs

Both `flatMap` and `mapMulti` are **intermediate operations**. They do not run merely upon pipeline declaration:

```java
Stream<LineContribution> pipeline = source.stream()
    .flatMap(order -> order.lines().stream()
        .map(line -> contribution(order, line)));

// No terminal operation executed yet.
// Assuming source is already validated; example illustrates laziness.
long count = pipeline.count(); // Now the pipeline executes.
```

### Short-circuiting does not promise the mapper processes only N elements

`findFirst`, `anyMatch`, and `limit` can stop a pipeline early. However, how flattening operations handle a **child Stream** or a **`mapMulti` callback** requires caution:

- A `mapMulti` callback can emit many elements in one call. The `Consumer` passed to `mapMulti` **provides no "downstream is full/done" signal** at the API level, so never rely on `limit(5)` to guarantee the callback emits at most five outputs.
- The API specification's default `mapMulti` implementation may buffer mapper outputs before flattening, meaning a single input with millions of child elements can trigger huge allocations or work before downstream gets enough.
- `flatMap` with massive substreams is also not a quota mechanism; early cancellation/element-by-element pulling depends on operations and implementations within contract limits.
- When the terminal is `count()` or `findFirst()`, never hide critical mutations/DB writes inside `peek`/mappers expecting each input to run once.

**If business requires capping at N elements**, express the limit at the proper data layer and verify event coverage, rather than appending `limit` at the end and assuming all upstream costs are bounded.

## 18. Side effects in mappers, mapMulti callbacks, and parallel Streams

Dangerous example:

```java
// AVOID pseudocode: sending money or writing DB inside a mapper.
source.parallelStream()
    .<LineContribution>mapMulti((order, out) -> {
        for (OrderLine line : order.lines()) {
            database.incrementRevenue(order.customerId(),
                line.unitPriceUsd().multiply(
                    BigDecimal.valueOf(line.quantity())));
            out.accept(contribution(order, line));
        }
    })
    .count();
```

Because a Stream can execute in parallel, cancel early, or optimize away intermediate operations, critical side effects **must not rely on mapper call counts**. Moreover, DB writes sit outside transactions/source ACKs; job retries risk double-counting.

### Proper layered design

1. **Flatten in pure transformations:** emit `LineContribution` data without side effects.
2. **Validate/dedup by business ID** and group using explicit conditional aggregations.
3. **Commit outputs** via sinks supporting idempotency, transactions, or absolute/versioned upserts.
4. **ACK/checkpoint** the source after effects are durably secured per protocol.
5. Track attempt metrics and effective contributions **separately**.

### Parallelism and shared state

Do not write:

```java
Map<String, BigDecimal> totals = new HashMap<>();
source.parallelStream().forEach(order -> {
    // WRONG: unsynchronized mutable HashMap across threads.
    totals.merge(order.customerId(),
        new BigDecimal("1.00"), BigDecimal::add);
});
```

Use an appropriate collector/aggregation or partitioned merge design; for currency, prefer `BigDecimal`/minor units with clear rounding rules. `mapMulti` does not make a callback thread-safe.

### Controlling ordering and parallel results

With an ordered Stream and terminal `toList()`, the result preserves encounter order per contract, yet you must not infer that **mapper invocations execute** in that order under parallelism. This is critical for `first/last`, CDC revisions, API quotas, and side effects.
## 19. Performance and Complexity: choose APIs by data, not slogans

Let `N` be the parent element count and `M` be the **total child elements considered** before or after filtering as specified. If flattening visits each parent and child once, pure traversal cost is typically around:

\[
T(N,M)=O(N+M)
\]

excluding mapper costs, monetary normalization, I/O, joins, and collectors.

That does not mean both APIs have the **same allocation profile**:

| Characteristic | `flatMap` | `mapMulti` |
|---|---|---|
| Mapper returns | Child Stream | Calls Consumer 0..N times |
| Easy integration with Stream-returning APIs | Yes | May require a loop or adapter |
| User-code child Stream allocation per parent | Usually yes | Not required in user code |
| Parent emits only 0..2 results | Valid | Often very direct |
| Multi-level nesting | Easy to chain child Streams | Uses nested loops/callbacks |
| Generic inference | Usually inferred from child Stream | Sometimes needs `.<R>mapMulti` |
| Closing resource-backed child Streams | `flatMap` has substream closing contract | `mapMulti` takes no child Stream return |
| Parallel compatibility | Per Stream contract | Per Stream contract; not side-effect safe |
| Absolute performance | Depends on source/JDK/workload | Depends on source/JDK/workload/implementation |

### Specifically: `mapMulti` does not promise "zero allocation"

The API docs note that the **default implementation** of `mapMulti` may buffer and use `flatMap`. Optimized implementations can reduce overhead when each input emits few items, yet **you cannot claim** every JDK 17/collector/pipeline avoids allocations.

Measure on the **target JDK** with JIT warm-up, steady workloads, heap/GC profiling, and identical inputs. Microbenchmarks can easily be skewed by test overhead, compiler optimizations, or logging costs.

### When each parent emits millions of children

A `mapMulti` callback produces all children of a parent by calling `accept` repeatedly. If the implementation must buffer those outputs, temporary memory can spike. `flatMap` over a lazy substream can express pull-based generation, yet there is no blanket guarantee that every `flatMap + limit + collector` combination avoids buffering.

For very large data:
- Cap child expansion via **business contracts**, not just a trailing `limit`.
- Avoid `toList()` if the goal is per-key aggregation and flattened output is huge.
- Monitor group count `U`, state size, source resources, and terminal collector costs.
- In distributed setups, measure **network shuffle, skew, spill, and checkpoints**, not just nanoseconds inside the flatten callback.

## 20. Memory: toList or collect directly by group?

In Section 8, creating `List<LineContribution>` before calling `summarize` makes reconciliation easy. In real batches, however, one million orders might expand into ten million lines, making `toList()` hold many intermediate objects.

You can **flatten and group directly** without storing a full flat List:

```java
Map<String, Stats> totals = source.stream()
    .map(FlattenOrdersExample::checked)
    .filter(order -> order.status() == Status.PAID)
    .flatMap(order -> order.lines().stream()
        .map(line -> contribution(order, line)))
    .collect(Collectors.toMap(
        LineContribution::customerId,
        row -> new Stats(row.amountUsd(), 1L, row.units()),
        Stats::plus
    ));
```

This snippet is designed to sit inside `FlattenOrdersExample` from Section 8, where `Stats` and `contribution` are declared. Swapping `flatMap` for `.<LineContribution>mapMulti(...)` in the middle gives identical semantics when validation and filters stay intact.

**`groupBy` memory is not O(1) just because no intermediate List exists.** With `U` unique customer keys, the summary map still requires memory proportional to `U`, plus collector/allocator overhead. For hot keys or massive key counts, design partial aggregations, spill, partitioning, or external state.

### Input and output volumes

A pipeline may have:
- `N=100,000` orders.
- `M=2,000,000` lines after flattening.
- `U=8,000` distinct customers.

`toList()` retains ~M flat elements, whereas `collect(toMap)` retains ~U groups (excluding implementation-specific buffers). If only customer summaries are needed, **you do not need to retain every `LineContribution` in RAM**; for line-level audits, keep a separate versioned ledger or file.

## 21. Resources: child Streams, Files.lines, and closing sources

Streams tied to files, sockets, database cursors, or I/O resources have a different lifecycle from in-memory Lists. `Stream` extends `AutoCloseable`, yet **terminal operations do not automatically close an outer resource stream**.

Example with a UTF-8 text file:

```java
// Place in a method declaring throws IOException and import
// java.nio.file.Files, java.nio.file.Path,
// java.nio.charset.StandardCharsets, java.util.stream.Stream.
try (Stream<String> fileLines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    long nonBlank = fileLines
        .filter(line -> !line.isBlank())
        .count();
    System.out.println(nonBlank);
}
```

Upon completion or exception, try-with-resources closes `fileLines`. With `flatMap`, Streams **returned by the mapper** are closed per contract when consumed; nevertheless, you must still close the outer source stream if it owns a resource.

### Caution with file-opening child Streams

```java
// Illustrative pseudocode:
// for each path, open a Stream<String> via Files.lines.
// Use only if managing IOException, resource limits, and
// closing the outer Stream<Path> properly per contract.
paths.flatMap(filePath -> openLines(filePath))
     .forEach(this::handleLine);
```

Here `openLines` must return a closeable Stream and handle file-open errors; `handleLine` must not produce non-idempotent side effects. This pattern does not automatically scale to millions of files or network connections.

### Regarding mapMulti

`mapMulti` receives no child Stream to close automatically after the callback. If a callback opens a file/cursor, callback code must close that resource itself; better yet, separate I/O reading from flattening using a source adapter with a clear lifecycle.

### I/O errors after partial emission

When a mapper has emitted some elements and then throws `UncheckedIOException`, the terminal operation may already have processed partial output in RAM or run downstream side effects. Never assume "stream threw an exception" means the sink definitely had no effect. Real output writes require transactions/idempotency/manifests.

## 22. FlatMap does not fix 1:N join bugs or cardinality explosions

In data pipelines, a `payment` is sometimes enriched with multiple `customer_profile` records from an API. Writing:

```java
// Pseudocode: each payment may match multiple profiles.
payments.stream()
    .flatMap(payment -> profileLookup(payment.customerId())
        .stream()
        .map(profile -> join(payment, profile)));
```

performs a **one-to-many** expansion. If business logic expects a payment to match **exactly one** profile at transaction time, emitting all profiles is a cardinality bug, not just an API style choice.

Suppose:
- `10,000` transactions for the same customer.
- `20` historical profiles for that customer.
- The join does not select the effective version.

The result can be:

\[
10,000\times20=200,000\text{ pairs.}
\]

If you then add `payment.amount` once per **pair**, revenue can be inflated twentyfold.

### Lock down join semantics before flattening

1. Identify lookup keys and table uniqueness.
2. When point-in-time profiles are needed, pick an **as-of/temporal join** using event time and reference version.
3. If the contract requires exactly one profile, raise `JOIN_CARDINALITY_VIOLATION` when multiple match.
4. If business truly is one-to-many, lock down counting units and revenue allocation instead of blindly summing the full amount on every child row.
5. Keep source/payment IDs and reference IDs in outputs for debugging.
6. Reconcile input count, matching key count, and `output/input ratio`.

Replacing `flatMap` with `mapMulti` **does not fix a broken business join**. Both APIs will emit all pairs and multiply effects identically.

## 23. Finite batch: flatten by chunk, do not confuse source record counts

In batch processing, inputs can be split into bounded chunks:

```mermaid
flowchart LR
    S[(Immutable source snapshot)] --> C["Bounded chunks / source ranges"]
    C --> V["Validate all parent records"]
    V --> F["flatMap / mapMulti into child rows"]
    F --> A["Partial SUM/COUNT per group"]
    A --> M["Merge partials + reconcile"]
    M --> P["Versioned report publish"]
```

A chunk with `1,000` Orders generating `7,500` LineContributions is normal. **Do not** compare `recordsRead=1,000` directly against `flattenedCount=7,500` as if it were a duplication error.

### Layered invariants

For all valid Orders:

\[
\mathrm{ordersRead}=
\mathrm{paidOrders}+
\mathrm{otherStatusOrders}.
\]

For PAID orders, assuming no child errors:

\[
\mathrm{emittedLines}=
\sum_{\mathrm{paid}\ o}|\mathrm{lines}(o)|.
\]

If every emitted line produces exactly one `LineContribution`:

\[
\sum_k\mathrm{groupLineCount}[k]
=\mathrm{emittedLines}.
\]

Revenue:

\[
\sum_k\mathrm{groupAmount}[k]
=\sum_{\mathrm{paid}\ o}\sum_{\ell\in\mathrm{lines}(o)}
\ell.\mathrm{quantity}\times\ell.\mathrm{unitPrice}.
\]

If there are valid/rejected/duplicate counts and join expansions, include their corresponding counts rather than substituting this sample formula for a real contract.

### Chunk retries

When chunk C7 runs two task attempts after a worker crash, both can produce identical `LineContribution`s and `SUM/COUNT`. The coordinator must accept **only one valid partial per chunk** or use an idempotent sink keyed by `(sourceSnapshotId,chunkId,reportVersion)`. Whether you wrote `flatMap` or `mapMulti` has nothing to do with retry correctness.

A complete batch report needs a manifest: input snapshot, chunk ranges, source/rule/reference versions, recordsRead, childRowsEmitted, partial checksums, and valid group counts. Publish only when all chunks finish and reconciliation PASSes.

## 24. Streaming/event time: Java Stream API is not a streaming engine

`Stream<T>` in the Java Collections API is an abstraction for pipeline computation; it **does not provide**:

- Event-time watermarks.
- Stateful keyed windows across a cluster.
- Broker offsets/checkpoints.
- Network backpressure.
- Retries/rescaling/fencing.
- Exactly-once effects at sinks.
- Dependency quotas or CDC state.

You can use `flatMap`/`mapMulti` inside an event-processing step of a streaming application, while relying on the engine/source–state–sink protocols for everything above.

### One event emitting multiple outputs across windows

Suppose one event contributes to multiple *sliding windows*; `mapMulti` can emit 0..N `(eventId,windowStart,amount)` records. This is **intentional expansion**. If the source replays the same `eventId`, all window outputs may re-emit. Thus the sink needs an appropriate effect key, e.g.:

```text
(source, eventId, windowStart, ruleVersion)
```

Exact keys depend on whether revisions/corrections exist. For event-time windows, never use the time the flatten callback executes to pick the window.

### State and late events

If `eventTime=10:04` is processed at `10:08`, it still belongs to the 5-minute UTC tumbling window `[10:00,10:05)`. If that window was already published, a late-update/retraction or backfill policy is needed. `flatMap` never pushes an event into a newer window by itself, though a mapper misusing `Instant.now()` can.

### Continuous processing and memory limits

An unbounded stream cannot call `toList()` on everything. You need bounded window/chunk/batch boundaries, state memory caps, bounded queues, cancellation, and checkpoints. Flattening before buffering can multiply output rates relative to input; measure the **expansion factor** and apply backpressure toward the sink.

## 25. Distributed processing and skew: a hot key gets hotter after flattening

A single parent input can yield thousands of child elements. If many Orders belong to customer `c-hot`, after flattening their `LineContribution`s can pile onto **one** reducer under `groupBy(customerId)`:

```text
Input:
  1,000 Orders, of which 800 belong to c-hot

Flatten:
  5,000 LineContributions, of which 4,500 belong to c-hot

Shuffle:
  hash(customerId) → c-hot concentrates on one partition
```

**Increasing partition count does not split a hot key.** If per-customer `SUM/COUNT` is associative/commutative over the numeric domain, you can use:

1. Local partial aggregation **before shuffle** to reduce network rows.
2. Salting `(customerId,shard)` when splitting hot-key work is needed, then merging partials by original `customerId`.
3. Bounded source/chunk sizes and spill/partitioned aggregation for large state.
4. Metrics for max/median row counts, shuffle bytes, task duration, spill, and checkpoints.

If operations require **per-payment ordering**, CDC before/after handling, or session windows, salting must not break state/version ownership. Simply flattening and distributing randomly can reorder revisions and corrupt `SUM/COUNT`.

### Effect of a row after retry

A `LineContribution` should carry an identity like `(orderId,lineId,revision)` or `(eventId,lineId)`, depending on source data. If a task retries after the sink committed a delta, re-emitting the same lines can double revenue if the sink merely does `SUM += delta`. Use idempotent markers, versioned absolute upserts, or checkpoint-aware transactions; `mapMulti` provides none of these.

## 26. Error handling, validation, and quarantining malformed data

A common broken pattern:

```java
// WRONG pseudocode for data completeness:
rows.stream().<LineContribution>mapMulti((row, out) -> {
    try {
        out.accept(parse(row));
    } catch (Exception ignored) {
        // Every error is treated as "no contribution".
    }
});
```

If an Order has a malformed amount or reference lookup times out, emitting 0 outputs can produce a **report missing revenue with no error raised**.

### Distinguishing valid 0 outputs from error-induced 0 outputs

| Case | How many emitted? | Handling |
|---|---|---|
| `PAID` with `lines=[]` when allowed by contract | 0 | Valid; count empty orders if needed |
| `PENDING` with valid data | 0 in revenue report | Record filtered count |
| `amountUsd` wrong scale | Emit no bad contribution | Reject/quarantine with error code |
| `quantity <= 0` outside contract | Emit no bad contribution | Validation error |
| Lookup returns 0 valid profiles per contract | 0 or one result with null marker, per schema | Business rule decision |
| Lookup HTTP `503` | Not enough info to conclude 0 | Retry within budget; do not treat as empty |
| Join returns more than allowed cardinality | Never arbitrarily emit all copies | Fail or quarantine `JOIN_CARDINALITY_VIOLATION` |
| Uncertain sink commit | Never assume output is absent | Retry with same key / check state |

### Emitting errors as typed data

To keep pipelines pure while reporting detailed errors, use an explicit outcome:

```java
sealed interface Outcome permits Good, Bad {}
record Good(LineContribution value) implements Outcome {}
record Bad(String sourceId, String rule, String errorCode)
    implements Outcome {}
```

Then `mapMulti` emits `Good` or `Bad` as **data elements**. Coordinate writing the result sink and quarantine/Dead-letter queue so ACKs never happen before both required paths are durable; never allow `Bad` to be lost when filtering `Good` and declaring success.

### Preserving source/lineage

Post-flatten error records should include `orderId, lineId, sourceLocator, sourceVersion, ruleVersion`, and `stage`. For a line that failed before `lineId` could be parsed, keep the source position/ordinal instead; never fabricate an ID and treat it as unique across retries.

## 27. Test matrix for flatMap and mapMulti

| Case | Input | Expectation |
|---|---|---|
| Empty input | `List.of()` | Both APIs emit 0 elements; no fake groups |
| One order, zero lines | `PAID,lines=[]` | 0 contributions, `paidOrders` still increments by 1 |
| One order, one line | `PAID,lines=[l1]` | One contribution |
| One order, many lines | `PAID,lines=[l1,l2,l3]` | Three contributions, order matches ordered source |
| PENDING order with lines | `PENDING` | Contributes nothing to revenue report |
| PENDING with bad field | `amount=null` | Validation raises error if contract validates full source |
| Null child list | `lines=null` | Reject or follow explicit null policy; never silently skip |
| Null child element | `lines=[null]` | Reject per data contract |
| Duplicate line IDs in one order | `l1,l1` | Raise uniqueness/contract error |
| Duplicate order ID in source | `o1,o1` | Do not emit as two new orders if contract requires uniqueness |
| Zero price with valid scale | `0.00` | Can be valid 0 contribution; line count still increments |
| Negative/0 quantity | `-1`, `0` | Rejected in example |
| Large quantity | Near `Integer.MAX_VALUE` | Consider `long` and overflow-safe sums |
| Wrong decimal scale | `1.0` instead of `1.00` | Rejected per example rule |
| 7-order sample dataset | Table in Section 7 | 7 lines, 12 units, 91.00 USD |
| Compare flat vs multi lists | Same immutable input | `flat.equals(multi)` and matches oracle |
| Reorder orders | Controlled shuffle of List snapshot | Per-key sets/stats equal; encounter order may differ |
| Calling `limit` | One input emits many children | Do not treat `limit` as callback quota |
| `mapMulti` type inference | Missing target type | Add type witness `.<R>mapMulti` |
| Optional.empty | One missing lookup | Per contract: 0 elements or error record |
| Parallel execution | Stream from ordered List | Collector result right; never share mutable Map |
| HashMap/HashSet source | No order contract | Do not assert output positions without comparator |
| Nested 1:N join | One payment matches multiple refs | Check cardinality and prevent multiplying revenue |
| Worker/chunk retry | Two attempts for same chunk | Only one partial takes effect |
| Sink timeout after commit | Retry same event ID | Do not double-count |
| File Stream error | Mid-stream error | Close resources and never publish partial output |
| Streaming late window | Old EventTime arrives late | Route/window policy based on event time |
| Post-flatten hot key | One customer has many lines | Measure skew; avoid single-reducer bottleneck |
| Large expansion | One parent emits very many children | Measure RAM/GC and backpressure |
| Async callback keeping `out` | Calling accept after mapper | Forbidden by `mapMulti` contract |

### Testing at three levels

**Unit:** compare both flattened lists against a direct loop; test 0/1/N elements, nulls, ordering, and type witnesses.

**Property-based:** generate many Orders with 0..N lines of valid amounts/quantities, permute Order order, compare `SUM/COUNT/units` per key. For negative tests, generate bad schemas and require deterministic error codes rather than empty outputs.

**Integration:** run with chunking/replay/failover and idempotent sinks; check `sourceCoverage`, `flattenedRows`, `emittedLineIds`, `groupTotals`, and published status. Inject failures after commit before ACK to catch double-counting.

## 28. Selection Checklist and Practice Exercises

### Checklist before using flatMap/mapMulti

1. **Define output unit:** Order, OrderLine, event/window contribution, or join pair?
2. **Lock down 0/N semantics:** do empty inputs, PENDING, nulls, schema errors, and missing references mean the same thing?
3. **Pick the sensible API:** already have a child Stream → `flatMap`; emitting 0..a few values via conditions/loops → consider `mapMulti`.
4. **Preserve generics:** use `.<R>mapMulti` when the compiler cannot infer R clearly.
5. **Preserve identity/provenance:** `orderId/lineId`, source locator, version, and business key.
6. **Keep validation before filtering** if the contract demands all records be valid.
7. **Avoid side effects in mappers:** never write to DBs or call side-effecting APIs just because an element is emitted.
8. **Control memory:** avoid `toList()` when flattened output is huge; monitor group sizes and expansion factors.
9. **Preserve order when required:** never rely on `HashMap`, parallel callbacks, or completion order.
10. **Lock down join/correction semantics:** flattening must never accidentally turn one payment into multiple monetary contributions.
11. **Verify per key:** compare against an independent oracle, not just grand total.
12. **Recover safely:** idempotent sink, checkpoint/source ACK, and versioned publication across retries/crashes.

### Exercises

**Exercise 1 — Starting with map.** Given `List<List<String>>` containing `["a","b"]`, `[]`, `["c"]`. Write `map(List::size)`, `map(List::stream)`, `flatMap(List::stream)`, and `mapMulti`, recording the type and element count of each result.

**Exercise 2 — Two approaches on Order.** Run `FlattenOrdersExample` in Section 8. Change `o-04` from empty to one line `(l-09, quantity=2, unitPrice=3.50)`. Recompute line count, item units, total amount, `c-01` `Stats`, and both outputs.

**Exercise 3 — PENDING contributes no revenue.** Change a PENDING Order to PAID and recompute the oracle. Then intentionally set `unitPrice` to `null` on a PENDING line. Explain why `validate → filter` ordering matters under this lesson's contract.

**Exercise 4 — Type witness.** Flatten a `Stream<String>` from `"1,2"`, `""`, and `"3"` into `List<Integer>`. Try `mapMulti` without `.<Integer>`, then add the type witness; explain when the compiler can infer an overly broad type.

**Exercise 5 — Primitive quantities.** Use `flatMapToInt` and `mapMultiToInt` to compute `SUM(quantity)` of PAID Orders; reconcile against a loop. If quantities exceed `int` range, propose an overflow-safe type/check.

**Exercise 6 — Optional lookup.** An `Order` carries `Optional<CustomerProfile>` from a lookup. Use `flatMap(Optional::stream)` to emit present profiles, then design a `Bad` branch for missing profiles when business requires existence.

**Exercise 7 — Three-level flattening.** With `Department → Team → Member`, write both nested `flatMap` and `mapMulti`, emitting `(departmentId,teamId,memberId)`. Test empty teams, empty departments, and duplicate members across teams.

**Exercise 8 — Join fan-out.** There are 1,000 payments for the same customer and 5 historical profile versions. Calculate the pair count if flattening all combinations, explain why the report must not `SUM(payment.amount)` across all pairs if each payment is counted once, and design an as-of join condition.

**Exercise 9 — Large expansion.** One parent has 1 million children; benchmark RAM/GC/throughput between `flatMap` and `mapMulti` on the same JDK. Never declare one "always faster"; report source size, expansion ratio, terminal operation, warm-up, and heap.

**Exercise 10 — Short-circuit.** Write a `mapMulti` callback emitting 100 elements/parent, then append `limit(5)`. Analyze why `limit` cannot be relied upon to prove the callback generates only 5 elements or executes only 5 side effects.

**Exercise 11 — Batch and retry.** A chunk has 100 Orders producing 250 LineContributions. A worker retries and creates an identical partial. Design `(sourceSnapshotId,chunkId,attemptId)` and a coordinator winner selection so `SUM/COUNT` never doubles on merge.

**Exercise 12 — Streaming and watermarks.** A payment event generates contributions for two sliding windows, gets replayed, and arrives late. Propose an effect key on `(eventId,windowStart)`, revision/checkpointing, and how to correct if customer or `eventTime` changes.

**Exercise 13 — Per-key verification.** Construct two input datasets with identical grand totals yet different revenue splits across two customers. Prove why asserting `SUM(all)` alone is insufficient; compare `Map<customerId,Stats>` and emitted line identities.

**Exercise 14 — Production deployment.** Design a `read → validate → flatten → enrich → groupBy → publish` pipeline, distinguishing where Java Streams fit vs where a streaming/distributed engine is required; add bounded queues, retry budgets, idempotent sinks, error records, and manifests.

### Key Takeaways

**`map` preserves a 1:1 relationship, whereas `flatMap` and `mapMulti` create a 1:0..N relationship between source elements and output elements.** `flatMap` returns child Streams and flattens them; `mapMulti` invokes `Consumer.accept` directly inside a callback. Both APIs can yield identical business results, yet neither automatically guarantees valid contribution counts, join cardinality, state management, I/O speed, or once-only effects across replays. In `DATA_PROCESSING`, preserve source identities, validate in the right order, control memory/ordering/side effects, reconcile `SUM/COUNT` per key, and choose appropriate checkpoint/commit protocols for batch, streaming, and distributed processing.
