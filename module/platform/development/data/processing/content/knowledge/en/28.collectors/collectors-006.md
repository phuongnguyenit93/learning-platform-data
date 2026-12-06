# Combining mapping, filtering, and flatMapping

In the **DATA_PROCESSING** module, a pipeline typically reads data, normalizes, filters, transforms, groups, joins, and aggregates results for reporting or downstream processing. With Java Collections and the Stream API, we normally write `map`, `filter`, and `flatMap` stages before `collect`. However, when you need to **filter, transform, or flatten directly inside each group**, Java provides three corresponding *collector adapters*: **`Collectors.mapping`, `Collectors.filtering`, and `Collectors.flatMapping`**.

This lesson in the **Collector** chapter explains how to combine these three adapters into **downstream collectors**, especially inside `groupingBy`, `partitioningBy`, or another nested collector. The focus is on **placing each operation at the right position**, since filtering before grouping and filtering **inside** groups can produce different key sets; similarly, flattening an order into multiple line items differs from a one-to-one transformation. The material uses Java 17 while also covering data sources, memory, parallelism, batch, distributed streaming, errors, and result verification.

**Key takeaway:** the three adapters are not standalone terminal operations. They **wrap a downstream collector**, transform how elements are fed into it, and return **a new collector**. When placed inside `groupingBy`, **group creation** happens at the outer level; `mapping`, `filtering`, and `flatMapping` only decide what elements pass into the result of **an already-created group**.

## 1. Problem Statement: One Order Has Multiple Line Items

Suppose each order has a region, payment status, and list of line items:

| Order | Region | Paid? | Line Items |
|---|---|---|---|
| O1 | VN | Yes | A: 120, B: 30 (invalid) |
| O2 | VN | No | C: 90 |
| O3 | SG | Yes | D: 200, A: 120 |
| O4 | TH | No | No line items |
| O5 | SG | Yes | E: 50 (invalid) |

Analytics needs several distinct outputs:

- All **order IDs** per region.
- Only **paid order IDs** per region, while still displaying regions that have orders even if none meet the condition.
- All **valid SKUs** from line items per region, deduplicated.
- Valid SKUs **from paid orders** per region.
- Total valid amount **from paid orders** per region.

Writing only `orders.stream().filter(...).collect(groupingBy(...))` can cause a region whose orders all fail the filter to **disappear** from the resulting Map. Writing `flatMap(order -> order.lines().stream())` before grouping forces you to carry the order's region along to group the line items. The three downstream adapters express these requirements accurately and composably.

## 2. What Are Collectors and Downstream Collectors?

A common terminal operation:

~~~java
Map<String, List<Order>> byRegion = orders.stream()
        .collect(Collectors.groupingBy(Order::region));
~~~

`groupingBy` classifies each `Order` by `Order::region` and gathers elements of the same region into a `List`. You can replace the default list collector with another collector:

~~~java
Map<String, Long> countByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                Order::region,
                Collectors.counting()));
~~~

Here `counting()` is the **downstream collector**: each group is counted instead of storing a list of all orders.

Conceptual diagram:

~~~text
Stream<Order>
      |
      v
collect( groupingBy(Order::region,
          downstreamCollector) )
      |
      +-- VN -> downstream result
      +-- SG -> downstream result
      +-- TH -> downstream result
~~~

When the downstream is `mapping`, `filtering`, or `flatMapping`, we add an intermediate transform/filter/flatten step **inside** each region's collection process.

### Why Think in Terms of Types?

Example:

~~~java
Collector<Order, ?, List<String>> ids =
        Collectors.mapping(
                Order::id,
                Collectors.toList());
~~~

This collector **accepts `Order`** yet produces `List<String>`; the mapper converts `Order → String`, and downstream `toList` stores the converted strings.

The `?` is the library-managed intermediate accumulator type; users do not need to name an accumulator class to use a collector adapter.

### Concepts That Must Not Be Confused

| Concept | Meaning |
|---|---|
| **Stream source** | Collection/sequence being traversed, e.g. `List<Order>` |
| **Intermediate operation** | `map/filter/flatMap` on a `Stream`, building a lazy pipeline |
| **Terminal operation** | `collect(...)`, which triggers traversal and produces the result |
| **Collector** | Contract for accumulating, combining, and finishing results |
| **Downstream collector** | Collector receiving elements after classification/mapping/filtering |
| **Collector adapter** | Factory building a new collector around a downstream collector |

`Collectors.mapping(...)`, `Collectors.filtering(...)`, and `Collectors.flatMapping(...)` **do not traverse data when declared**. Their lambdas execute only when terminal `collect` processes elements according to the pipeline's execution strategy.

## 3. Three Adapters and Java Versions

| Adapter | Transformation Before Downstream | Cardinality per Source Element | Since Java |
|---|---|---|---|
| `Collectors.mapping(mapper, downstream)` | Maps one element to one value | Typically **1 → 1** | Java 8 |
| `Collectors.filtering(predicate, downstream)` | Passes only matching elements | **1 → 0 or 1** | Java 9 |
| `Collectors.flatMapping(mapper, downstream)` | Turns one element into a `Stream` and forwards all elements | **1 → 0..N** | Java 9 |

This lesson uses **Java 17**, so all three adapters are available. In projects targeting Java 8, `Collectors.filtering` and `Collectors.flatMapping` do not exist in the standard API; you cannot copy these examples verbatim and compile with `--release 8`.

### General Forms

~~~java
Collectors.mapping(mapper, downstream)
Collectors.filtering(predicate, downstream)
Collectors.flatMapping(streamMapper, downstream)
~~~

Elements entering each adapter may have a different type from elements **reaching the downstream**:

~~~text
mapping:
    Order -> String -> toList()

filtering:
    Order -> (keep or drop) -> toList()

flatMapping:
    Order -> Stream<LineItem> -> toSet()
~~~

Adapters can be **nested**:

~~~java
Collectors.filtering(
        Order::paid,
        Collectors.flatMapping(
                order -> order.lines().stream(),
                Collectors.mapping(
                        LineItem::sku,
                        Collectors.toSet())))
~~~

Reading outside-in: keep **paid orders** → flatten each order into **line items** → extract **SKU** → collect into a **Set**. To exclude invalid line items, insert another `filtering(LineItem::valid, ...)` after `flatMapping`.

## 4. `Collectors.mapping`: Transforming Elements Inside a Collector

Suppose we only want order IDs by region:

~~~java
Map<String, List<String>> idsByRegion =
        orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList())));
~~~

Walkthrough:

1. `orders.stream()` builds a pipeline over orders.
2. `groupingBy(Order::region, ...)` determines which region receives each order.
3. `mapping(Order::id, ...)` extracts the ID from each order **after region assignment**.
4. `toList()` stores the IDs for that region.

Logical result (shown sorted by region for readability):

~~~text
SG -> [O3, O5]
TH -> [O4]
VN -> [O1, O2]
~~~

**Map ordering note:** `groupingBy` by default **does not guarantee Map key iteration order**. The output above is ordered by region for readability; never treat `map.toString()` as a stable serialized format without specifying a Map supplier or sorting keys.

### Is Mapping on the Stream Before `groupingBy` Different?

Try writing:

~~~java
orders.stream()
        .map(Order::id)
        .collect(Collectors.groupingBy(/* how to get region? */));
~~~

After `map(Order::id)`, the pipeline holds only `String`, so it can no longer access `Order::region` without preserving region metadata. You could wrap `(region,id)` in a DTO before grouping, yet downstream `mapping` keeps the **original object at the classifier layer** and transforms elements only when passing them into each group's collector.

That is the classic reason to pick `mapping` instead of mapping the entire pipeline upfront.

### `mapping` Does Not Flatten Multiple Results

If the mapper returns a `List<String>`:

~~~java
Collectors.mapping(
        Order::skuList,
        Collectors.toList())
~~~

the downstream receives **each element as a List**, producing `List<List<String>>` rather than a flattened SKU list. To extract individual SKUs, use `flatMapping`.

## 5. `Collectors.filtering`: Filtering Inside Groups

Problem: region `TH` has `O4`, which is unpaid; we still want region `TH` to appear with an empty list.

~~~java
Map<String, List<String>> paidIdsByRegion =
        orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        Collectors.filtering(
                                Order::paid,
                                Collectors.mapping(
                                        Order::id,
                                        Collectors.toList()))));
~~~

Result (with sorted Map keys for display):

~~~text
SG -> [O3, O5]
TH -> []
VN -> [O1]
~~~

At the outer layer, **every `Order` is processed by the `region` classifier**. When `O4` is classified into `TH`, the `TH` group is created even though the downstream predicate forwards nothing for `O4` into the list.

### Critical Difference: Filtering Before Grouping

~~~java
Map<String, List<String>> preFiltered =
        orders.stream()
                .filter(Order::paid)
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList())));
~~~

Result:

~~~text
SG -> [O3, O5]
VN -> [O1]
~~~

Region `TH` **does not exist**, because `O4` was dropped **before the classifier ever saw it**. This is a **result-contract difference**, not merely syntactic sugar.

| Filter Placement | Group With Only Rejected Records | Meaning |
|---|---|---|
| `stream.filter(...).collect(groupingBy(...))` | Group **is not created** | "Which groups have records passing the condition?" |
| `collect(groupingBy(..., filtering(...)))` | Group is created from input record; downstream may be **empty** | "For every group observed in the source, which records pass the condition?" |

If the source contains **no `TH` records at all**, neither approach **fabricates `TH`**. Downstream `filtering` preserves only **groups actually seen by the classifier**, not every region in a catalog.

### Filtering at Two Distinct Levels

~~~java
orders.stream()
        .filter(order -> order.isInRequestedPeriod())
        .collect(Collectors.groupingBy(
                Order::region,
                Collectors.filtering(
                        Order::paid,
                        Collectors.counting())));
~~~

Here pre-grouping `filter` defines the **reporting period scope**, while downstream `filtering` counts **paid orders within each region present in the reporting period**. To display regions with zero orders in the period, join against a **region dimension table/catalog** or fill missing groups externally rather than relying on one collector.

## 6. `Collectors.flatMapping`: Expanding One Element into 0..N Elements Downstream

Each order has multiple line items. Rather than flattening all orders into a brand-new stream first, keep grouping by region and flatten line items **inside each group**:

~~~java
Map<String, List<LineItem>> linesByRegion =
        orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        Collectors.flatMapping(
                                order -> order.lines().stream(),
                                Collectors.toList())));
~~~

Inputs:

~~~text
Order O1 / VN -> [Line A, Line B]
Order O2 / VN -> [Line C]
Order O3 / SG -> [Line D, Line A]
Order O4 / TH -> []
Order O5 / SG -> [Line E]
~~~

`flatMapping` does not create `List<List<LineItem>>`. It feeds **each substream element** into downstream `toList()`:

~~~text
VN -> [Line A, Line B, Line C]
SG -> [Line D, Line A, Line E]
TH -> []
~~~

Important detail: **`TH` still gets a group** even though `O4` has zero line items. Outer `groupingBy` still sees `O4`; downstream `flatMapping` simply passes zero elements to `TH`'s `toList`.

### Comparison with `flatMap` Before Grouping

If you flatten beforehand:

~~~java
orders.stream()
        .flatMap(order -> order.lines().stream())
        .collect(Collectors.groupingBy(
                LineItem::region)); // No region if LineItem does not carry it
~~~

Once flattened into `LineItem`, line-item objects may not carry `region`. You must construct a `(region,line)` wrapper or carry metadata another way. `flatMapping` preserves `Order` for the outer classifier and flattens lines **inside the group**.

### Substream Lifecycle

`Collectors.flatMapping` obtains a `Stream` from the mapper; per the Java API contract, **each substream is closed after its elements are fed to the downstream collector**. That helps with substreams carrying close handlers or resources, yet **does not mean** opening files or network calls per record is safe.

`order.lines().stream()` is a simple in-memory example holding no external resources. For file-backed streams, you must still consider repeated file-open overhead, I/O errors, resource ownership, and recovery if the collector fails.

## 7. Combining `flatMapping` with `mapping` and `filtering`

Requirement: per region, collect only **valid SKUs** from line items of paid orders, deduplicated.

~~~java
Map<String, Set<String>> validPaidSkus =
        orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        Collectors.filtering(
                                Order::paid,
                                Collectors.flatMapping(
                                        order -> order.lines().stream(),
                                        Collectors.filtering(
                                                LineItem::valid,
                                                Collectors.mapping(
                                                        LineItem::sku,
                                                        Collectors.toSet()))))));
~~~

Reading the data flow:

~~~text
Order
  -> classifier: region (create group)
  -> filtering: paid orders
  -> flatMapping: Order -> Stream<LineItem>
  -> filtering: valid line items
  -> mapping: LineItem -> sku
  -> toSet(): deduplicate SKUs within each region
~~~

Logical output:

~~~text
SG -> {A, D}
TH -> {}
VN -> {A}
~~~

Curly braces denote a **Set**, not an ordered list. For deterministic reports/CSVs, use `toCollection(TreeSet::new)` or sort at serialization time.

### Filters Must Sit at the Right Element Level

`Order::paid` takes an `Order`, so it sits **before `flatMapping`**.

`LineItem::valid` takes a `LineItem`, so it sits **after `flatMapping`**.

If misplaced:

~~~java
Collectors.flatMapping(
        order -> order.lines().stream(),
        Collectors.filtering(Order::paid,
                Collectors.toSet()))
~~~

the downstream input type is `LineItem`, not `Order`; `Order::paid` has the wrong type and **fails to compile**. This compile-time error is a helpful signal that an operation sits at the wrong data grain.

## 8. Outcomes for Empty Groups, Empty Sets, and Absent Groups

Different collector combinations produce distinct states to distinguish:

| Input / Condition | `groupingBy + filtering` | `groupingBy + flatMapping` |
|---|---|---|
| Region has orders, none pass predicate | Key present; downstream is `[]`, `0`, `0.00` | Depends on whether mapper emits items |
| Region has an order with zero line items | Key may exist depending on predicate level | Key present; downstream fed empty stream |
| Zero orders exist for a region | **Does not fabricate key** | **Does not fabricate key** |
| Source orders completely empty | Empty Map | Empty Map |
| Outer group created, mapper returns empty Stream | Downstream identity/empty result | Key retained, no flattened elements fed |

**Never equate "absent key" with "key with empty downstream."** In data products:

- `TH -> []` can express "TH had orders in this period, but none qualified."
- Absent `TH` can express "no TH records were observed in the scanned source."
- `TH -> 0` requires defining whether `0` is a **verified statistic** or a **default placeholder for missing data**.

If the contract requires every region in catalog `{SG,TH,VN,MY}` while input has only `VN/SG/TH`, reconcile with the catalog afterward and mark `MY` as **NO_SOURCE_RECORDS**, rather than silently equating `MY` with `TH`.

## 9. Java 17: Standalone Program Combining All Three Adapters

The following program uses the lesson's running dataset, covering **unpaid orders**, **invalid line items**, **a region with only filtered orders**, **an order with an empty line list**, and **duplicate SKUs**. It contrasts upstream stream filtering against downstream filtering, then uses nested collectors for SKU sets and monetary totals.

Save the complete code as `CollectorAdaptersDemo.java`:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public final class CollectorAdaptersDemo {

    record LineItem(
            String sku, BigDecimal amount, boolean valid) {
        LineItem {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(amount, "amount");
            if (sku.isBlank() || amount.signum() < 0) {
                throw new IllegalArgumentException(
                        "Invalid line item");
            }
        }
    }

    record Order(
            String id, String region,
            boolean paid, List<LineItem> lines) {
        Order {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(lines, "lines");
            if (id.isBlank() || region.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing order identity/region");
            }
            lines = List.copyOf(lines);
        }
    }

    static LineItem line(
            String sku, String amount, boolean valid) {
        return new LineItem(
                sku, new BigDecimal(amount), valid);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("O1", "VN", true, List.of(
                        line("A", "120.00", true),
                        line("B", "30.00", false))),
                new Order("O2", "VN", false, List.of(
                        line("C", "90.00", true))),
                new Order("O3", "SG", true, List.of(
                        line("D", "200.00", true),
                        line("A", "120.00", true))),
                new Order("O4", "TH", false, List.of()),
                new Order("O5", "SG", true, List.of(
                        line("E", "50.00", false))));

        // mapping: Order -> String ID.
        var allIds = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList())));

        // filtering downstream: TH is still created.
        var paidIds = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.filtering(
                                Order::paid,
                                Collectors.mapping(
                                        Order::id,
                                        Collectors.toList()))));

        // Stream.filter before grouping: TH is absent.
        var filteredFirst = orders.stream()
                .filter(Order::paid)
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList())));

        // flatMapping: Order -> Stream<LineItem>.
        // Then filtering valid -> mapping sku -> TreeSet.
        var allValidSkus = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.flatMapping(
                                order -> order.lines().stream(),
                                Collectors.filtering(
                                        LineItem::valid,
                                        Collectors.mapping(
                                                LineItem::sku,
                                                Collectors.toCollection(
                                                        TreeSet::new))))));

        // Two-level filtering: Order must be PAID, LineItem must be VALID.
        var paidValidSkus = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.filtering(
                                Order::paid,
                                Collectors.flatMapping(
                                        order -> order.lines().stream(),
                                        Collectors.filtering(
                                                LineItem::valid,
                                                Collectors.mapping(
                                                        LineItem::sku,
                                                        Collectors.toCollection(
                                                                TreeSet::new)))))));

        // Each group gets identity 0 if no lines
        // pass the downstream predicates.
        var paidValidTotal = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.filtering(
                                Order::paid,
                                Collectors.flatMapping(
                                        order -> order.lines().stream(),
                                        Collectors.filtering(
                                                LineItem::valid,
                                                Collectors.mapping(
                                                        LineItem::amount,
                                                        Collectors.reducing(
                                                                BigDecimal.ZERO,
                                                                BigDecimal::add)))))));

        var paidPartition = orders.stream()
                .collect(Collectors.partitioningBy(
                        Order::paid,
                        Collectors.counting()));

        // TreeMap used purely to display keys in sorted order.
        System.out.println(
                "ALL_IDS=" + new TreeMap<>(allIds));
        System.out.println(
                "PAID_DOWNSTREAM=" + new TreeMap<>(paidIds));
        System.out.println(
                "PAID_UPSTREAM=" + new TreeMap<>(filteredFirst));
        System.out.println(
                "ALL_VALID_SKUS=" + new TreeMap<>(allValidSkus));
        System.out.println(
                "PAID_VALID_SKUS=" + new TreeMap<>(paidValidSkus));
        System.out.println(
                "PAID_VALID_TOTAL=" + new TreeMap<>(paidValidTotal));
        System.out.println(
                "PAID_PARTITION=" + new TreeMap<>(paidPartition));
    }
}
~~~

Run with Java 17 once saved under the matching filename:

~~~text
javac --release 17 CollectorAdaptersDemo.java
java CollectorAdaptersDemo
~~~

Expected logical output:

~~~text
ALL_IDS={SG=[O3, O5], TH=[O4], VN=[O1, O2]}
PAID_DOWNSTREAM={SG=[O3, O5], TH=[], VN=[O1]}
PAID_UPSTREAM={SG=[O3, O5], VN=[O1]}
ALL_VALID_SKUS={SG=[A, D], TH=[], VN=[A, C]}
PAID_VALID_SKUS={SG=[A, D], TH=[], VN=[A]}
PAID_VALID_TOTAL={SG=320.00, TH=0, VN=120.00}
PAID_PARTITION={false=2, true=3}
~~~

### Interpreting Results Against the Contract

- `TH=[]` appears in `PAID_DOWNSTREAM` while **no `TH` key exists** in `PAID_UPSTREAM`: this is the exact difference between upstream and downstream filtering.
- `ALL_VALID_SKUS` for `VN` includes **C** from `O2`, even though `O2` is unpaid, because that collector filters only for **valid line items**, not paid orders.
- `PAID_VALID_SKUS` for `VN` omits `C` because `Order::paid` filters before `flatMapping`.
- `SG=[A,D]` is a **`TreeSet` sorted by SKU**; List/Set order does not imply processing order or revenue ranking.
- `PAID_VALID_TOTAL` has `TH` equal to `BigDecimal.ZERO` (printing `0`, not `0.00`). If the report requires two decimal places, apply scale/rounding policy at publication.
- `PAID_PARTITION` holds both `true` and `false` branches: three paid orders and two unpaid orders.
- Each `orders.stream()` call opens a **fresh Stream**. Never reuse a Stream already consumed by `collect`.
- `List.copyOf` makes the line-item list unmodifiable via that reference; the `record`s hold immutable values. Real systems must be cautious if elements are mutable objects.

### What Does This Code Guarantee and Not Guarantee?

This example proves **Collector semantics and results within a single JVM**. It does not read message brokers, commit checkpoints, write transactional outputs, or record audit trails. Because the data is built with `List.of`, opening multiple fresh streams is valid. With live mutating sources, "opening a new stream" does not guarantee identical inputs across reads.

## 10. Another Java 17 Program: Nested Grouping by Tenant and Event Type

A realistic pipeline often groups across multiple levels. Suppose an event has `tenant`, `eventType`, `valid`, and a list of tags. Goal: for **each tenant and event type observed in the source**, collect **tags from valid events**, uppercase them, deduplicate, and sort.

Program `NestedCollectorAdaptersDemo.java`:

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public final class NestedCollectorAdaptersDemo {

    record Event(
            String tenant,
            String type,
            boolean valid,
            List<String> tags) {
        Event {
            Objects.requireNonNull(tenant, "tenant");
            Objects.requireNonNull(type, "type");
            Objects.requireNonNull(tags, "tags");
            tags = List.copyOf(tags);
            if (tenant.isBlank() || type.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing tenant/type");
            }
        }
    }

    public static void main(String[] args) {
        List<Event> events = List.of(
                new Event("T1", "CLICK",
                        true, List.of("a", "b")),
                new Event("T1", "CLICK",
                        false, List.of("z")),
                new Event("T1", "VIEW",
                        false, List.of("x")),
                new Event("T2", "CLICK",
                        true, List.of()),
                new Event("T2", "VIEW",
                        true, List.of("b", "b")));

        var tags = events.stream().collect(
                Collectors.groupingBy(
                        Event::tenant,
                        TreeMap::new,
                        Collectors.groupingBy(
                                Event::type,
                                TreeMap::new,
                                Collectors.filtering(
                                        Event::valid,
                                        Collectors.flatMapping(
                                                event -> event.tags().stream(),
                                                Collectors.mapping(
                                                        tag -> tag.toUpperCase(
                                                                Locale.ROOT),
                                                        Collectors.toCollection(
                                                                TreeSet::new)))))));

        System.out.println(tags);
    }
}
~~~

Output:

~~~text
{T1={CLICK=[A, B], VIEW=[]}, T2={CLICK=[], VIEW=[B]}}
~~~

Important details:

1. `groupingBy(Event::tenant, TreeMap::new, ...)` builds a tenant Map with sorted keys.
2. `groupingBy(Event::type, TreeMap::new, ...)` builds an event-type Map with sorted keys inside each tenant.
3. `filtering(Event::valid, ...)` preserves `T1/VIEW` even though the sole `VIEW` event is invalid.
4. `flatMapping(event -> event.tags().stream(), ...)` preserves `T2/CLICK` even though the event has an empty tag list.
5. `mapping(tag -> tag.toUpperCase(Locale.ROOT), ...)` normalizes tags to uppercase independently of the machine's default locale.
6. `toCollection(TreeSet::new)` deduplicates tags and orders them by `String` comparator.
7. Because tenant and type are grouped upfront, you do not have to attach tenant/type to every tag temporarily just to re-group them.
8. The result does **not** prove source event completeness or business validity of tags; those require separate contracts.

## 11. Type Flow Diagram for Reading Nested Collectors

Collector adapters change element types at each layer; the `T -> R` notation below shows **data flow meaning**, not full Java generic signatures.

~~~text
Stream<Order>
    |
    +-- groupingBy(Order::region)
          key: String
          downstream input: Order
                |
                +-- filtering(Order::paid)
                      downstream input: Order (or none)
                            |
                            +-- flatMapping(Order -> Stream<LineItem>)
                                  downstream input: LineItem
                                        |
                                        +-- filtering(LineItem::valid)
                                              downstream input: LineItem
                                                    |
                                                    +-- mapping(LineItem::sku)
                                                          downstream input: String
                                                                |
                                                                +-- toCollection(TreeSet::new)
                                                                      result: TreeSet<String>

Final result:
Map<String, TreeSet<String>> (inferred by the compiler)
~~~

### How to Debug a Lambda Compiler Error

If the IDE reports a type mismatch when passing `Order::paid` inside `filtering` after `flatMapping`, do not cast blindly to "silence the error." Ask: **does the collector at this position receive `Order` or `LineItem`?** A reliable method is sketching the data type flowing through each adapter.

### When to Extract Collectors into Named Variables

Deeply nested expressions can be hard to read:

~~~java
var validSkus = Collectors.filtering(
        Order::paid,
        Collectors.flatMapping(
                order -> order.lines().stream(),
                Collectors.filtering(
                        LineItem::valid,
                        Collectors.mapping(
                                LineItem::sku,
                                Collectors.toSet()))));
~~~

Because Java generic type inference needs sufficient context, extracting at explicitly typed boundaries improves readability:

~~~java
Collector<LineItem, ?, Set<String>> skuCollector =
        Collectors.filtering(
                LineItem::valid,
                Collectors.mapping(
                        LineItem::sku,
                        Collectors.toSet()));

Collector<Order, ?, Set<String>> orderCollector =
        Collectors.filtering(
                Order::paid,
                Collectors.flatMapping(
                        order -> order.lines().stream(),
                        skuCollector));
~~~

Here downstream `skuCollector` accepts `LineItem`; outer `orderCollector` accepts `Order`. With `java.util.stream.Collector`, `java.util.Set`, and `java.util.stream.Collectors` imported, both pass cleanly into `groupingBy(Order::region, orderCollector)`. This names a business stage like "valid SKU collector" without reading ten closing parentheses in a row.

## 12. Retaining Empty Groups Is a Business Choice, Not Just an API Detail

Why care about `TH=[]`?

- Operations reports may require **every region with orders**, even if none are paid yet.
- Reconciliation checks may distinguish "no data for region TH" from "TH had orders, none qualified."
- Authorization or data-quality models may report **observed groups** separately from **groups with valid outputs**.
- User interfaces may require rendering row `TH | 0` or `TH | Ineligible`.
- Quality metrics can measure "fraction of groups with only failures" when group keys remain present.

**However**, keeping a group with `0` can also mislead if you do not document that counts came from filtered records and do not prove the entire source lacks other records. Adding `inputCount`, `acceptedCount`, `rejectedCount`, or per-group status metadata makes results easier to interpret.

### Limits of Retaining Empty Groups

`Collectors.filtering` creates a downstream result **only after the outer grouping layer sees at least one element belonging to that group**. It does not synthesize keys absent from the dataset, recover missing source rows, or resurrect groups removed by an upstream filter.

If the business contract requires every region in catalog `{SG,TH,VN,MY}` while input has only `VN/SG/TH`, run a catalog reconciliation step afterward and populate `MY` with status **NO_SOURCE_RECORDS**, rather than conflating `MY` with `TH` (which had unpaid orders).

## 13. `partitioningBy` and Results Always Containing Two Boolean Branches

Another use of downstream `filtering` and `mapping` is true/false partitioning:

~~~java
Map<Boolean, List<String>> byPayment =
        orders.stream().collect(
                Collectors.partitioningBy(
                        Order::paid,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList())));
~~~

`Collectors.partitioningBy` always provides both boolean branches with their downstream results even if one branch has no records. This contrasts with `groupingBy` on an arbitrary key absent from the source.

You can place `filtering` inside each branch to check another condition, but ask whether filtering **before or after partitioning** alters the meaning.

For example, counting orders having at least one valid line item, split by payment status:

~~~java
Map<Boolean, Long> counts =
        orders.stream().collect(
                Collectors.partitioningBy(
                        Order::paid,
                        Collectors.filtering(
                                o -> o.lines().stream()
                                        .anyMatch(LineItem::valid),
                                Collectors.counting())));
~~~

Meaning: for each `paid` state, count **Orders** with at least one valid line, not valid **LineItems**. `anyMatch` creates and consumes a new substream from each order's List. For large payloads, avoid re-traversing lists multiple times if you also need the valid lines themselves; combine metrics in one aggregation or materialize carefully.

## 14. Downstream Output Types and Choosing `toList`, `toSet`, or `toCollection`

The same adapter chain can yield different output types:

~~~java
Collectors.mapping(
        LineItem::sku,
        Collectors.toList())

Collectors.mapping(
        LineItem::sku,
        Collectors.toSet())

Collectors.mapping(
        LineItem::sku,
        Collectors.toCollection(TreeSet::new))
~~~

| Final Downstream | Result | Business Impact |
|---|---|---|
| `toList()` | List of elements; may retain duplicate SKUs | Suitable when every occurrence and encounter order matter |
| `toSet()` | Deduplicated set per `equals/hashCode` | Do not use size as **raw row count** |
| `toCollection(TreeSet::new)` | `TreeSet` ordered by comparator | Both deduplicates per comparator and sorts keys |
| `counting()` | `Long` | Counts elements surviving adapters, not inputs at a different grain |
| `summingInt(...)` | Integer sum | Must check overflow and units |
| `reducing(identity, op)` | Folded result | Merge operator must support parallel execution |
| `collectingAndThen(...)` | Post-finisher result | Ideal for freezing/sorting/formatting output |

**Choose the right grain.** `mapping(Order::id, counting())` counts **orders**; `flatMapping(Order::lines, counting())` counts **line items**; `mapping(LineItem::sku, toSet())` yields **distinct SKUs** when taking `size()`. Each metric can be valid yet non-interchangeable.

### Ordered Result Sets

`Collectors.toSet()` guarantees neither concrete Set class nor encounter order. When deterministic serialized output is needed, use `toCollection(TreeSet::new)` with an explicit comparator, or sort at the publication boundary. Remember the comparator governs **element identity** in `TreeSet`:

- `Comparator.naturalOrder()` on `String` SKUs distinguishes `"a"` from `"A"`.
- A case-insensitive comparator treats two differing-case SKUs as the same element.
- If business keys have normalization rules, normalize with a versioned rule before deduplicating; never let a comparator accidentally replace the identity contract.

### Unmodifiable Lists Are a Separate Contract

`Stream.toList()` in Java 17 produces a directly unmodifiable List, whereas `Collectors.toList()` **makes no guarantees** on implementation, mutability, or thread safety. If a mutable List is needed, pick `toCollection(ArrayList::new)`. If an unmodifiable collection is needed, consider `toUnmodifiableList()` or `collectingAndThen(..., List::copyOf)` with explicit `null` and copy policies.

## 15. `null`, Missing Data, and Filter Conditions Must Be Defined

Nulls can arise at **several levels**:

1. `Order.region == null`: `groupingBy` rejects classifiers returning null keys and throws `NullPointerException`.
2. `Order.lines == null`: `order.lines().stream()` throws when the mapper runs.
3. A null element inside `List<LineItem>`: `LineItem::valid` throws.
4. `LineItem.sku == null`: the mapper can pass null downstream; some collectors allow it, others reject it.
5. Predicate `valid` silently drops bad records without reasons: downstream counts shrink leaving no audit trail.

### Difference Between `null` and an Empty Stream

For `Collectors.flatMapping`, the specification states that if the mapper returns a **`null` stream**, it is treated as an empty stream. Still, returning `Stream.empty()` explicitly is clearer and easier to inspect:

~~~java
Collectors.flatMapping(
        order -> order.lines() == null
                ? Stream.empty()
                : order.lines().stream(),
        Collectors.toList())
~~~

This works only if the business contract **allows treating a null list as having zero lines**. If `null` means a corrupt source or parser drop, turning null into empty silently converts a **data error** into a **valid order with no lines**. In that case, validate and quarantine before the collector.

### Do Not Use `filtering(Objects::nonNull, ...)` as a Silent Policy

~~~java
Collectors.filtering(
        Objects::nonNull,
        Collectors.toList())
~~~

This drops all null elements. It suits optional data, yet if null is an auditable error record, produce a `ValidationResult` with a reason or failure envelope and branch/reconcile explicitly. Never claim the input is complete just because the collector did not throw.

### `mapping` Can Return Null

A mapper like `LineItem::sku` can return null on missing data. Downstream `toUnmodifiableList()` and `toUnmodifiableSet()` reject null elements. With other downstreams, still define an explicit null contract instead of relying on collector implementation details for business semantics.

## 16. `flatMapping` Semantics with Empty or Resource-Backed Source Streams

An `Order` may have `lines = List.of()`. `flatMapping(order -> order.lines().stream(), ...)` feeds **0 elements** downstream while outer `groupingBy` still sees the order.

A mapper returning a resource-backed stream:

~~~java
Collectors.flatMapping(
        order -> openLinesForOrder(order), // returns Stream<LineItem>
        Collectors.toList())
~~~

With `flatMapping`, the substream is closed once its elements are fed to the downstream per API contract. Still, that design raises important operational questions:

- Does each Order open a separate connection or file? Across millions of Orders, overhead is massive.
- Are concurrent file handles/connections bounded under parallel execution?
- If a substream throws mid-read, were partial outputs already written outside the collector?
- Are file/object versions, schemas, and read permissions pinned for replay?
- Does the mapper trigger external effects like logging, API requests, or checkpoints?

**Collector adapters do not replace pipeline-level resource ownership and error handling.** If files must close when the outer pipeline finishes, use an outer resource-management layer and avoid letting a file-backed stream escape its owning scope.

### Avoid Unbounded I/O Inside Mappers

~~~java
Collectors.flatMapping(
        order -> remoteApi.fetchLines(order.id()).stream(),
        Collectors.toList())
~~~

This hypothetical snippet can cause **N+1 API requests**, retry pressure, timeouts, quota exhaustion, and non-determinism if reference data shifts between runs. At scale, prefer bulk fetches, reference snapshot joins, bounded prefetching, or manifest-backed materialized inputs. If I/O is unavoidable, enforce versioning/provenance, timeouts, backpressure, and audited error routing.

## 17. Adapter Order Changes the Meaning of the Computation

Compare two compositions:

~~~java
// A: keep only line items belonging to PAID Orders.
Collectors.filtering(
        Order::paid,
        Collectors.flatMapping(
                order -> order.lines().stream(),
                Collectors.toList()))
~~~

~~~java
// B: take all line items, then keep only valid LineItems.
Collectors.flatMapping(
        order -> order.lines().stream(),
        Collectors.filtering(
                LineItem::valid,
                Collectors.toList()))
~~~

**A and B are not equivalent**: one filters by an **Order** property, the other by a **LineItem** property. When both are required, compose both `filtering` layers.

### Object Types at Each Layer

| Adapter | Input Type | Action | Downstream Type |
|---|---|---|---|
| `filtering(Order::paid, ...)` | `Order` | Keep/drop entire Order | `Order` |
| `flatMapping(o -> o.lines().stream(), ...)` | `Order` | Flatten line items | `LineItem` |
| `filtering(LineItem::valid, ...)` | `LineItem` | Keep/drop line item | `LineItem` |
| `mapping(LineItem::sku, ...)` | `LineItem` | Extract SKU | `String` |
| `toSet()` | `String` | Collect into set | `Set<String>` |

### Mapping Then Filtering Can Work, Yet Serves a Different Goal

Mapping first:

~~~java
Collectors.mapping(
        LineItem::sku,
        Collectors.filtering(
                sku -> sku.startsWith("A"),
                Collectors.toList()))
~~~

runs the predicate on the **transformed SKU String**. Filtering first:

~~~java
Collectors.filtering(
        line -> line.amount().signum() > 0,
        Collectors.mapping(
                LineItem::sku,
                Collectors.toList()))
~~~

runs the predicate on the **original LineItem**. Choose order based on which fields the predicate needs; merge steps only when proven equivalent without changing semantics just to shorten code.

### Price Aggregation After Mapping

~~~java
Collectors.mapping(
        LineItem::amount,
        Collectors.reducing(
                BigDecimal.ZERO,
                BigDecimal::add))
~~~

Downstream sees `BigDecimal`, no longer `sku` or `valid`. To filter by `LineItem::valid`, place the filter **before** mapping; to filter non-negative amounts, you may place `filtering` **after** mapping with a predicate on `BigDecimal`.

## 18. Multi-Level Collectors Are Not an Automatic "Join" Library

A pattern like:

~~~java
orders.stream().collect(
        Collectors.groupingBy(
                Order::region,
                Collectors.flatMapping(
                        order -> order.lines().stream(),
                        Collectors.mapping(
                                LineItem::sku,
                                Collectors.toSet()))))
~~~

already has the `Order → List<LineItem>` relationship **inside the object graph**. `flatMapping` expands that relationship to gather SKUs per region. It is **not** a relational join between two independent unjoined datasets.

If enriching with a price table:

~~~text
Orders + Lines
   |
   +-- lookup SKU -> PriceVersion at event time
   |
   +-- Validated EnrichedLine
   |
   +-- groupingBy(region,
         filtering(eligible,
           mapping(revenue, reducing(...))))
~~~

You must specify:

- Full join key (tenant + SKU/price version).
- Cardinality: 1–1, 1–N, or missing match.
- As-of policy by event time, valid time, or knowledge cutoff.
- Handling for missing prices, overlapping temporal intervals, and retroactive corrections.
- Preventing duplicate contributions when a reference record has duplicates.

Wrapping a remote lookup in `flatMapping` solves neither join semantics nor historical consistency.

## 19. Parallel Streams and Collector Characteristics

When running:

~~~java
var result = orders.parallelStream()
        .collect(Collectors.groupingBy(
                Order::region,
                Collectors.filtering(
                        Order::paid,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList()))));
~~~

Java may create multiple **partial accumulators** and **merge** them via the collector's combiner. For correctness:

- Mappers and predicates must be **stateless, non-interfering, and deterministic** for required semantics.
- Never write into a shared external `ArrayList` inside a lambda.
- Downstream collectors must have valid combiners; custom `Collector.of` implementations must satisfy associativity, identity, and finisher contracts.
- `groupingBy` does not let all workers mutate a single unsynchronized Map; the framework manages accumulators and merging per the collector protocol.
- Result List encounter order can be preserved when the source is ordered and the collector is not `UNORDERED`, yet never rely on the **execution order of side effects** inside lambdas.
- `groupingByConcurrent` has different characteristics and trade-offs; do not pick it merely for "speed" when specific ordering or group-value semantics are needed.

### `groupingByConcurrent` Does Not Make Every Downstream Concurrent

A `CONCURRENT` collector allows parallel accumulation into a shared result container per the characteristic's contract. It does **not** let users swap in an unprotected shared mutable accumulator outside the collector contract.

### Ordering and Precision Risks

A parallel pipeline can sum `double` values in a different combine order from a sequential run. Floating-point addition suffers order-dependent rounding error. For currency, use `BigDecimal` or integer minor units with consistent scale/overflow rules and valid merges. `forEachOrdered` does not make `reduce` bitwise deterministic.

### Stateful Downstreams and Memory Pressure

`groupingBy + toList()` retains every element entering each group: RAM can grow O(N). `toSet()` retains O(distinct keys), while `toCollection(TreeSet::new)` adds tree-node and comparison overhead. `flatMapping` introduces fanout, potentially making downstream element counts **much larger** than the original Order count.

## 20. Cost and Complexity: A Short Expression Can Still Be Heavy

Let:

- `N`: number of orders;
- `L`: total number of line items across all orders;
- `G`: number of regions or groups;
- `U`: distinct SKUs in the overall result;
- `K`: elements retained in output Lists.

A pipeline `groupingBy(region, flatMapping(lines, filtering(valid, mapping(sku, toSet()))))` normally touches `N` orders and `L` line items, plus hashing/equality, allocations, boxing, and output serialization:

~~~text
Time:  O(N + L) expected, assuming O(1) average hash/mapper/predicate cost.
State: O(G + U) for per-group SKU Sets, plus Map/collector overhead.
~~~

**Not a hard upper bound**: hash collisions, comparator costs, hot keys, source I/O, or heavy mappers alter actual runtime. If storing `toList()` for all line items, state can reach O(L); with `TreeSet`, insertions incur O(log U_group) comparison cost per group set.

### Bounded Memory Does Not Hold for Arbitrary Collectors

`Collectors.reducing` can keep per-group accumulators small when the merge operator cooperates, yet `groupingBy` still keeps one entry per distinct key; when `G` approaches record count, memory grows large. `flatMapping` provides neither spill-to-disk nor streaming checkpoints.

### At High Volume

- Shrink inputs early when semantics permit, e.g. filter clearly excluded records before grouping.
- Use `counting`/`reducing` downstreams instead of `toList` when only numbers are needed.
- Perform chunk-local aggregation and merge with a valid associative operator.
- Use external group/sort, shuffle/spill, or partitioned batches when RAM is insufficient.
- Cap single-input fanout to detect an order carrying hundreds of thousands of lines.
- Measure per-group cardinality and hot keys; an unusually huge `VN` group can dominate state.

## 21. Deduplication and Counting Accuracy

`toSet(SKU)` deduplicates SKUs, which is not equivalent to business-event deduplication:

~~~text
Order O1 has LineItem SKU=A, amount=120
Order O3 has LineItem SKU=A, amount=120
~~~

If you want the **set of distinct SKUs**, `{A}` is valid. If you want **revenue from both valid lines**, the sum is `240`, not `120`. Deduplicating by SKU before summing revenue **wrongly discards legitimate transactions**.

Distinct keys vary by goal:

| Goal | Unit / Key |
|---|---|
| Distinct SKU | `(tenantId, sku)` or system-wide catalog SKU |
| Distinct Order | `(tenantId, orderId)` |
| Distinct Line Item | `(tenantId, orderId, lineId)` |
| Event replay idempotency | `(sourceId, partition, offset)` or stable event ID |
| Report contribution | `(reportId, ruleRevision, eventId, lineId)` |
| Latest entity version | `(tenantId, entityId, entityVersion)` plus conflict policy |

`Set`/`distinct` operates via `equals/hashCode` or comparators, while **business identity** must come from the data model. Never discard duplicates via `toSet()` when business logic must count occurrences.

## 22. Batch Processing: Collectors Compute Inside a Work Unit, Not a Publication Protocol

In a batch job, you might run:

~~~text
Immutable input snapshot
    -> read / parse / validate
    -> normalize / dedup
    -> group by region
         |
         +-- filtering paid Orders
         +-- flatMapping valid LineItems
         +-- mapping amount
         +-- reducing total
    -> reconcile / stage result
    -> publish result snapshot
~~~

A Collector works well for **local aggregation**, yet does not guarantee:

- Whether the source snapshot is complete.
- Whether chunks/partitions were processed logically once.
- Whether join reference versions stayed consistent across the whole batch.
- Whether outputs were durably persisted.
- Whether task retries duplicated partial results.
- Whether recovery from a checkpoint works after a crash.

### Merging Partial Results Example

Suppose each chunk uses a collector to return **regional totals**:

~~~text
C0: VN=120, SG=200
C1: VN=50,  SG=120
C2: TH=0
~~~

When merging sums independent contributions, the global result is:

~~~text
VN=170, SG=320, TH=0
~~~

Yet if both attempt 1 and attempt 2 of `C1` are merged as two chunks, totals double-count. The coordinator needs stable `chunkId`, committed attempt identity, and a "all mandatory chunks ready" barrier before publishing.

### Result `0` When Zero Elements Pass a Filter

`reducing(BigDecimal.ZERO, BigDecimal::add)` uses `BigDecimal.ZERO` when a downstream receives zero elements. That is the **aggregation identity**; it does not verify zero business revenue when unread or invalid data exists. For completeness reporting, pair totals with `inputCount`, `acceptedCount`, `errorCount`, or provenance outside the collector.

### Atomic Publication Lives Outside the Stream API

One publication flow:

1. Compute per-chunk results in staging keyed by `runId/chunkId/attemptId`.
2. Merge exactly one committed partial per chunk.
3. Reconcile input counts, totals, and required side outputs.
4. Serialize the Map with deterministic key order, numeric types, and versioned schema.
5. Write immutable output objects and verify checksums/row counts.
6. Conditionally flip the published manifest/alias atomically if storage supports it.

`collect(...)` returning a Map **does not** mean steps 5–6 have occurred.

## 23. Streaming and Windows: Downstream Collectors Lack Watermarks and Checkpoints

The same `groupingBy`/`filtering`/`flatMapping` pattern can run over **a finite micro-batch** fetched from a broker:

~~~java
Map<String, Long> validCountByRegion =
        microBatch.stream().collect(
                Collectors.groupingBy(
                        Event::region,
                        Collectors.filtering(
                                Event::valid,
                                Collectors.counting())));
~~~

However, the **Java Stream API** does not provide:

- Event-time windows, session windows, or allowed lateness.
- Watermarks or idle-partition handling.
- Durable state across micro-batches.
- Per-topic/partition offset vectors, commit protocols, or replay logs.
- Exactly-once sink effects across crashes.
- Keyed-state checkpoints and restores.
- Retractions/updates to already-published window results.

### Example: Computing `0` Inside a Window

Window `[10:00,10:05)` receives one event for `VN` with `valid=false`:

~~~text
Window input: VN -> [E1 invalid]
groupingBy(region, filtering(valid, counting()))
  -> VN=0
~~~

If no event for `SG` arrived yet in the window, the map lacks `SG`. Yet a late `SG` event with `eventTime=10:02` arriving at `10:10` may need to update/correct the window per policy. **No `SG` key right now** does not mean `SG` had no events in that window.

### Flattening Events and Grain Impact

An order event carries three line items. `flatMapping` turns **1 event into 3 contributions** in a window. When replaying the same event on retry:

- Identify stable event ID and line ID;
- Never re-apply all three contributions if already committed;
- Update/retract properly when an event is revised;
- Keep source time/window assignment immutable per policy;
- Reconcile input event count **separately from** output line count.

### Distinguishing Stream API from Event Streams

`Collectors.flatMapping` processes **finite substreams within a single collect pass** over available source data. It is not the `flatMap` operator of a distributed streaming engine with state, checkpoints, and shuffles; the cardinality concept is similar, while **operational guarantees differ**.

## 24. Distributed Processing: Local `groupingBy` vs. Global Shuffle

When data spans multiple workers:

~~~text
Worker A: region=VN, amount=100
Worker B: region=VN, amount=120
Worker C: region=SG, amount=90
~~~

Each worker can use a Java Collector to compute a local result:

~~~text
A -> VN=100
B -> VN=120
C -> SG=90
~~~

To build a global report, **partials must be merged by key** via a distributed protocol or reducer:

~~~text
VN=220
SG=90
~~~

Running `groupingBy` inside each JVM **does not perform network shuffling**. If each worker outputs a Map without a global merge step, the report ends up with multiple fragmented `VN` entries that look "valid" locally on each task.

### Load Balancing by Group Key

If 90% of orders belong to one region, a hot key concentrates state and CPU on one worker. You may need partial aggregation, salting, or advanced partitioning while ensuring the merge complies with the business contract:

- Sum/count can merge partials.
- Average must merge `sum + count`, never average of averages across unequal chunks.
- Exact distinct SKUs must merge sets or provable structures, never sum local distinct counts.
- Min/max can merge extrema from partials, though corrections/retractions may need extra state.
- Sorted output must sort at the final step, not merely per partition.
- Source event-ID dedup must be global or identity-partitioned, not worker-local.

**Collector adapters define computation inside a unit of work.** Network partitioning, shuffling, state ownership, checkpoints, and sink publication belong to external engine and architecture layers.

## 25. Errors and Recovery: What If a Collector Fails Mid-Way?

A lambda can throw an exception once terminal `collect` begins traversal:

~~~java
Map<String, List<String>> result =
        orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        Collectors.mapping(
                                order -> parseAndNormalize(order),
                                Collectors.toList())));
~~~

If `parseAndNormalize` encounters bad data, `collect` fails after partially populating accumulators **in RAM**.

- Never treat the collector as having succeeded if the terminal op threw.
- Never reuse the failed Stream; retrying requires a re-readable source.
- If the mapper called an external API or DB, those side effects **may already have happened** before the exception.
- Under parallelism, some tasks may still be running or already finished; never assume "all or nothing" outside the JVM.
- With file-backed sources or resource-owning substreams, manage close/cleanup per scope and API contract.
- Never let a parser catch block silently turn invalid records into `null` or `0`.

### Recommendation: Model Errors as Typed Data Decisions

~~~java
record ValidationResult<T>(
        T value, String errorCode) {
    boolean success() {
        return errorCode == null;
    }
}
~~~

Parse into `ValidationResult<Order>`, collect accepted and error branches with an appropriate collector, and **reconcile record counts**. If errors go to a DLQ, write a durable failure envelope with source identity and schema/rule version, and checkpoint/ACK only after routing safely.

### Never Use `peek` or Mappers for Business Commits

A Collector runs mappers and predicates while consuming the stream. Avoid:

~~~java
Collectors.mapping(
        order -> {
            billingApi.charge(order.id()); // external effect
            return order.id();
        },
        Collectors.toList())
~~~

A retry, parallel execution, or duplicate source event can trigger duplicate charges. Keep collector computations **pure**; place critical side effects in a sink layer with idempotency keys, transactions/receipts, and auditing.

## 26. Verifying Accuracy: Input Count, Order Count, and Line-Item Count Are Not Equal

For the lesson's sample dataset:

~~~text
source orders = 5
paid orders = 3
all line items = 6
valid line items across all orders = 4
valid line items from paid orders = 3
distinct valid paid SKUs per region:
    VN -> {A}
    SG -> {A,D}
    TH -> {}
sum valid paid amount:
    VN -> 120
    SG -> 320
    TH -> 0
~~~

Detailed check:

- `O1`: `A` 120 valid, `B` 30 invalid; paid.
- `O2`: `C` 90 valid, order unpaid.
- `O3`: `D` 200 and `A` 120 valid; paid.
- `O4`: zero lines, unpaid.
- `O5`: `E` 50 invalid; paid.

Total **line items**: `O1=2, O2=1, O3=2, O4=0, O5=1 ⇒ 6`.

Total valid lines across entire source: `A(O1), C(O2), D(O3), A(O3) ⇒ 4`.

Total valid lines on paid orders: `A(O1), D(O3), A(O3) ⇒ 3`.

Total valid paid revenue: `120 + 200 + 120 = 440`. By region: `VN=120, SG=320, TH=0`.

### Scope Invariants

~~~text
sourceOrders = paidOrders + unpaidOrders
5 = 3 + 2

totalLineItems = validLineItems + invalidLineItems
6 = 4 + 2

paidValidLineItems = 3
unpaidValidLineItems = 1

sum(regionalValidPaidTotals) = 440
sum(VN=120, SG=320, TH=0) = 440
~~~

**Never** expect `paidIdsByRegion` element counts to equal `allValidSkusByRegion`: one counts **Orders**, the other holds **distinct SKUs**—completely different grains.

**The count of keys in the map is not the count of non-empty result groups.** For instance, `paidValidSkus` has 3 region keys while only 2 regions contain valid SKUs.

## 27. Test Matrix for Adapter Combinations

| Scenario | Operation | Expected Result |
|---|---|---|
| Basic mapping | `groupingBy(region, mapping(id,toList()))` | SG 2 IDs, TH 1, VN 2 |
| Downstream filtering | `groupingBy(region,filtering(paid,mapping(id,toList())))` | TH present with `[]` |
| Upstream filtering | `stream.filter(paid).collect(groupingBy(...))` | TH key absent |
| FlatMapping order with 0 lines | O4 in TH, empty lines | TH key present, downstream empty |
| FlatMapping multiple lines | O1 has A/B | Both LineItems enter downstream before filtering |
| Line-level filtering | `LineItem::valid` after flatMapping | B/E dropped, A/C/D kept |
| Order-level filtering | `Order::paid` before flatMapping | O2/C excluded from paid result |
| Mapping SKU | `mapping(LineItem::sku,toSet())` | Duplicate SKUs collapsed by identity |
| Same SKU in two orders | O1/A and O3/A | Both SG and VN keep A; no cross-group dedup |
| Total revenue | `mapping(amount,reducing(ZERO,add))` | VN=120, SG=320, TH=0 |
| Paid order count | `filtering(paid,counting())` | VN=1, SG=2, TH=0 |
| Valid line count | `flatMapping(lines,filtering(valid,counting()))` | VN=2, SG=2, TH=0 |
| Valid paid line count | Two filtering levels | VN=1, SG=2, TH=0 |
| Empty source | `List.of().stream().collect(groupingBy(...))` | Empty Map, no fabricated regions |
| Missing catalog region | MY has no Orders | MY absent from Map |
| Catalog join | Join catalog adding MY afterward | MY gets `NO_SOURCE_RECORDS`, not verified zero |
| PartitioningBy | `partitioningBy(paid,counting())` | `true=3, false=2` |
| Partitioning empty branch | All Orders paid | `false=0` key still exists |
| Nested tenant/type | Event T1/VIEW invalid | `T1/VIEW=[]` exists |
| Empty tags | T2/CLICK valid with empty tags | `T2/CLICK=[]` |
| Duplicate tags | T2/VIEW has `["b","b"]` | TreeSet yields `[B]` |
| Case normalization | Tags `a/b` | Uppercase `A/B` with `Locale.ROOT` |
| Null region key | `Order::region` returns null | Fail/validate, never silently create null group |
| Null lines | `order.lines()==null` | Fail or explicit missing policy |
| Null stream from mapper | `flatMapping` mapper returns null | Treated as empty stream per API, needs contract |
| Null mapped SKU | Downstream `toUnmodifiableList` | Invalid; reject/validate |
| TreeSet comparator differs from equals | Case-insensitive comparator | Dedup semantics change; must test |
| Java 8 compile | `Collectors.filtering` | Does not exist prior to Java 9 |
| Java 17 compile | All three adapters | Valid API version |
| Short-circuit in mapper | `anyMatch` on `Order.lines` | Stops scanning lines once matched |
| Large cardinality | Many regions/SKUs | Measure RAM/latency, never assume O(1) |
| Parallel source | `orders.parallelStream().collect(...)` | Multiset/total semantics right; no mapper order reliance |
| `groupingByConcurrent` | Concurrent collector | Do not rely on per-group List encounter order |
| Retry input | E1 reappears | Business dedup/identity blocks double count before sum |
| Changing remote lookup | Mapping calls live API | Results non-reproducible; pin ref snapshot |
| Collector lambda throws | Parser hits invalid data | Terminal fails, partial not treated as committed |
| Sink write after collector | Staging unpublished | Do not report durable completion |
| Java `CollectorAdaptersDemo` | Run 5-order dataset | Exact 7 illustration output lines |
| Java `NestedCollectorAdaptersDemo` | T1/T2 types | Retains both empty downstream group entries |

### Property-Based and Invariant Tests

With immutable input snapshots and pure rules, you can assert:

~~~text
GroupKeys(groupingBy(classifier,
                      filtering(predicate, downstream)))
   = distinct classifier keys of ALL INPUT records
   (when downstream has a valid identity/empty result)

GroupKeys(stream.filter(predicate)
                .collect(groupingBy(classifier)))
   = distinct classifier keys of FILTERED records

For region R:
  SKUs(R) = distinct valid SKU of accepted line items
  Total(R) = sum amounts of accepted line items
  Count(R) = count accepted line items
~~~

Adjust properties if a custom collector errors, classifiers throw, upstream filters intentionally alter scope, or inputs include uncontracted missing data. For monetary sums, apply pinned arithmetic and scale/rounding rules.

## 28. Common Pitfalls When Combining mapping, filtering, and flatMapping

1. **Assuming `Collectors.mapping` runs immediately upon declaration.** It only describes a collector adapter; terminal `collect` consumes input.
2. **Confusing `map` with `Collectors.mapping` everywhere.** Mapping before grouping can discard metadata needed by the classifier.
3. **Confusing pre-grouping `filter` with downstream `Collectors.filtering`.** The latter keeps groups with empty results.
4. **Expecting downstream `filtering` to materialize every group in a catalog.** It sees only groups created by the outer classifier.
5. **Using `mapping` on `List<LineItem>` expecting a flat `List<LineItem>`.** `mapping` keeps nested collections; use `flatMapping`.
6. **Placing an `Order` predicate after `flatMapping` into `LineItem`.** Fails type checking or breaks semantics; verify types at each level.
7. **Filtering only valid `LineItem`s while forgetting unpaid `Order`s.** Revenue from `O2` gets counted wrongly.
8. **Filtering only paid `Order`s while forgetting invalid lines.** Revenue can include invalid `LineItem`s.
9. **Using `toSet(SKU)` and treating its size as transaction count.** Distinct SKUs do not equal occurrence or line-item counts.
10. **Deduplicating by SKU before summing money.** Two valid orders with the same SKU must not lose a contribution.
11. **Believing `groupingBy` automatically sorts the Map by key.** No Map ordering is guaranteed by default.
12. **Believing `toSet` returns a sorted `TreeSet`.** No such contract exists; use `toCollection(TreeSet::new)` when needed.
13. **Failing to define SKU normalization/comparators.** Can merge distinct SKUs or keep duplicates that business rules consider identical.
14. **Treating `List.copyOf` as a deep copy.** Inner elements remain mutable unless the model itself is immutable.
15. **Forgetting `Collectors.filtering/flatMapping` arrived in Java 9.** Java 8 targets will not compile.
16. **Unconditionally turning `null` into `Stream.empty()`.** Can mask parser bugs or missing sources.
17. **Using `groupingBy` with a classifier returning `null` without validating.** Throws instead of creating a null-key group.
18. **Treating `BigDecimal.ZERO` as proof of zero business revenue.** It is only the reduction identity over elements reaching downstream.
19. **Failing to separate Order count, LineItem count, and distinct SKU count.** Reconciling across mismatched grains fails.
20. **Streaming a live collection mutated during `collect`.** Results lack a consistent snapshot.
21. **Sharing an external mutable accumulator on a parallel Stream.** Causes races and corrupted results.
22. **Assuming parallel is always faster.** Hot keys, many `TreeSet`s, allocations, and combiners can slow it down.
23. **Assuming `groupingByConcurrent` preserves per-group List order.** Do not rely on encounter order there.
24. **Ignoring `flatMapping` fanout.** One Order can expand into thousands of LineItems, spiking RAM and downstream load.
25. **Running unbounded remote lookups per record inside a mapper.** Causes N+1 calls, timeouts, backpressure, and non-reproducible results.
26. **Emitting side effects or ACKs inside mappers or predicates.** Under errors, retries, or parallelism, there is no end-to-end transaction.
27. **Treating `collect` completion as sink commit.** Results may sit only in RAM.
28. **Grouping locally on each worker and calling it a global report.** Distributed jobs require key-based shuffle and merge.
29. **Averaging local averages to compute a global average.** Must merge `sum + count` or weighted statistics.
30. **Summing partition-local distinct counts when SKUs overlap.** Exact distinct requires merging sets or provable methods.
31. **Forgetting required side outputs when filtering invalids.** Dropped records may need DLQ/quarantine/audit and checkpoints.
32. **Assuming an empty group means future records can never arrive.** In streaming, late events and corrections update results.
33. **Reusing a collected Stream to compute a second metric.** Streams are one-shot; open a new stream or use one multi-metric collector.
34. **Omitting source/rule/reference versions on replay.** Two reruns can diverge despite identical pipeline code.
35. **Checking only global totals instead of reconciling per region.** One region short and another over can cancel out, hiding bugs.
36. **Confusing "absent key" with "key having empty downstream result."** Breaks API/data contracts.

## 29. Pre-Use Checklist for Collector Adapters in DATA_PROCESSING

- [ ] Defined **business problem, input grain, and output grain**.
- [ ] Confirmed target Java supports `mapping` (Java 8) and `filtering/flatMapping` (Java 9+).
- [ ] Mapped out the type flow at each layer: `Order → LineItem → SKU/amount`.
- [ ] Identified what metadata `groupingBy`'s classifier needs before mapping.
- [ ] Decided between **pre-grouping filter** and **downstream `filtering`** based on keeping/dropping empty groups.
- [ ] If all dimension keys must appear, added an explicit catalog join or missing-key fill step.
- [ ] Used `mapping` only for **1→1**, never instead of `flatMapping` on nested lists.
- [ ] Used `flatMapping` for **0..N** with clear substream lifecycle/resource handling.
- [ ] Placed Order-level predicates before `flatMapping` and LineItem-level predicates after.
- [ ] When both are required, composed **two `filtering` levels** cleanly.
- [ ] Selected the right final downstream: `toList`, `toSet`, `TreeSet`, `counting`, or `reducing`.
- [ ] Defined null/missing/invalid handling without silently dropping auditable errors.
- [ ] Established source identity and business dedup keys; never used distinct SKUs as event dedup.
- [ ] Versioned comparators/normalizers and tested equivalent-looking pairs.
- [ ] Enforced deterministic Map key, Set key, and serialization ordering for report exports.
- [ ] Tested empty sources, groups with all records filtered, and groups with empty nested lists.
- [ ] Wrote tests proving the difference between `stream.filter` and `Collectors.filtering`.
- [ ] Wrote tests for `flatMapping` where an Order yields 0, 1, and multiple lines.
- [ ] Wrote tests confirming duplicate SKUs still sum all valid line amounts.
- [ ] Verified numeric types, scale/rounding/overflow, and reducer identities.
- [ ] Pinned source/input snapshots, rules, and reference versions for replayability.
- [ ] Kept mappers/predicates free of business side effects and pure where required.
- [ ] Verified parallel collectors obey accumulator/combiner semantics without unsafe shared mutable state.
- [ ] Budgeted RAM for grouping, `Set`/`TreeSet`, `List`, and `flatMapping` fanout.
- [ ] Bounded in-flight I/O, timeouts, backpressure, and retry policies when I/O exists.
- [ ] Distinguished JVM-local collectors from global distributed grouping/shuffle/merge.
- [ ] For batch, published only after required chunks/side outputs finished and committed.
- [ ] For streaming, handled event time, windows, checkpoints, and late/correction policies outside Java Collectors.
- [ ] Tracked data-quality counts across layers: orders, lines, valid lines, distinct SKUs, and output groups.
- [ ] Reconciled per region/tenant, not solely global totals.
- [ ] Verified Java 17 examples plus empty/null/duplicate/invalid inputs against expected outcomes.
- [ ] Avoided marking pipelines complete merely because a collector produced an in-RAM Map.

## 30. Quick Selection Map and Summary

When facing a new requirement, pick using this table:

| Question | Approach |
|---|---|
| "I want only the `id` field instead of the whole `Order` per group." | `groupingBy(region, mapping(Order::id, toList()))` |
| "I want to filter `Order`s before any group is created." | `stream.filter(predicate).collect(groupingBy(...))` |
| "I want groups with `Order`s that fail the condition to still appear empty." | `groupingBy(region, filtering(predicate, downstream))` |
| "Each `Order` has multiple `LineItem`s; I want to collect `LineItem`s directly." | `groupingBy(region, flatMapping(o -> o.lines().stream(), downstream))` |
| "Keep only valid `LineItem`s of paid `Order`s." | `filtering(Order::paid, flatMapping(..., filtering(LineItem::valid, ...)))` |
| "I need a sorted SKU `Set` per region." | `flatMapping(..., mapping(LineItem::sku, toCollection(TreeSet::new)))` |
| "I need total amount per region without retaining individual line items." | `filtering + flatMapping + mapping(amount, reducing(ZERO, add))` |
| "I need every region even if absent from the source." | Collect first, then **join/fill from dimension catalog**, not `groupingBy` alone |
| "I need separate counts for valid lines and orders." | Use corresponding downstreams or one collector tracking multiple metrics at right grains |
| "I need cluster-wide results and exactly-once across crashes." | Collectors are **not enough**; add partitioning/shuffle, checkpoints, state, idempotent sinks, and publication |
| "I need to trace why records were dropped." | Validate into typed results with reasons, durable side-output/audit, and reconcile |
| "I want to replay the exact same report." | Pin source snapshot, schema/rule/reference versions, and result manifest |

Easy-to-remember guide:

~~~text
WHERE ARE GROUPS CREATED?
  groupingBy(...) / partitioningBy(...)

WHICH ELEMENTS ARE KEPT?
  filtering(predicate, downstream)

HOW MANY ELEMENTS DOES EACH PRODUCE?
  mapping     -> 1
  flatMapping -> 0..N

WHAT VALUE IS EXTRACTED?
  mapping(valueExtractor, downstream)

HOW ARE THEY ACCUMULATED?
  toList / toSet / toCollection / counting / reducing

HOW ARE THEY PUBLISHED AND RECOVERED?
  source snapshot + validation + durable sink + idempotency
  + checkpoint/commit + output version (outside Collector)
~~~

**Key takeaway:** `Collectors.mapping` **transforms** values at the downstream layer, `Collectors.filtering` **filters within an already-identified group**, and `Collectors.flatMapping` **expands one element into multiple values** before accumulation. Their power lies in **composing at the exact data level**: group by `Order`, filter `Order`, flatten to `LineItem`, filter `LineItem`, extract SKU or amount, and aggregate per business contract. In **`DATA_PROCESSING`**, always connect Collector code to **event identity, empty/missing states, resources, replayability, aggregate associativity, and publication gates**. Concise Stream code is helpful, yet **data correctness and verifiability** are what truly matter.
