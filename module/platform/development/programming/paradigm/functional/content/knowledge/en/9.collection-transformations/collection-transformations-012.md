# Composing Multiple Transformations into a Readable Processing Pipeline

## 1. From Small Operations to a Understandable Pipeline

A retail application must summarize unit quantities and revenue by product SKU. Input data consists of multiple orders, each containing multiple line items; only **paid** orders count. Code readers must be able to answer:

- Which orders are selected?
- How does each order expand into line items?
- When is line-level revenue calculated?
- How are lines with matching SKUs summed together?
- Is the output sorted and presented clearly?
- Where are errors such as overflow, nulls, and invalid order statuses handled?

Putting all this logic inside one long loop packed with mutable variables tangles those concerns together. Java 17 lets us express data processing as a **pipeline of steps with clear responsibilities**:

```text
List<Order>
     │
     ▼
filter(paid orders)
     │
     ▼
flatMap(lines in each paid order)
     │
     ▼
map(line to normalized sales fact)
     │
     ▼
collect(group and sum by SKU)
     │
     ▼
sort(by sales descending, SKU ascending)
     │
     ▼
List<SalesSummary>
```

Each stage expresses a **distinct decision**: selecting, expanding, transforming, grouping, sorting, and returning results. That is the core idea of **"Composing Multiple Transformations into a Readable Processing Pipeline"** in the **Collection Transformations** chapter of the **FUNCTIONAL_PROGRAMMING** module.

The module develops functional programming thinking at the language-model level: pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, reasoning about side effects, Functor/Monad concepts, and trade-offs when applying functional style to software design. This lesson applies those ideas to organizing collection flows in **Java 17**, without treating the Stream API as mandatory for every problem.

### Learning Objectives

After this lesson, you will be able to:

1. Turn business rules into a transformation diagram showing input/output types at every stage.
2. Distinguish intermediate operations (`map`, `filter`, `flatMap`, `distinct`, `sorted`) from terminal operations (`collect`, `reduce`, `toList`).
3. Write pipelines with clearly named steps reading cleanly from left to right without losing business contracts.
4. Explain the difference between **per-element transformation**, **selection**, **flattening**, **grouping**, **aggregation**, and **sorting**.
5. Understand why Java Streams are lazy and why terminal operations may short-circuit or skip mappers.
6. Place validation at appropriate boundaries instead of using `filter` to hide bad data.
7. Keep data immutable and isolate side effects outside the functional core.
8. Pick `null`, `Optional`, or `Result` cleanly when a stage can lack values or fail.
9. Control ordering, duplicates, precision/overflow, resource lifecycles, and concurrency risks.
10. Factor long pipelines into independently testable named functions.
11. Write working Java 17 code alongside JUnit 5, property, and metamorphic tests.
12. Evaluate when to use Streams, loops, or higher-level pipeline abstractions.

## 2. What Is a Pipeline? It Does Not Have to Be a Stream

Conceptually, a pipeline is a chain of transformations:

```text
A ──f──► B ──g──► C ──h──► D
```

The output matches function composition:

```text
h(g(f(a)))
```

If each stage has type:

```text
f : A → B
g : B → C
h : C → D
```

then the full pipeline has type:

```text
h ∘ g ∘ f : A → D
```

Over collections, steps can transform element types inside a context:

```text
List<A> → List<B> → List<C>
```

or reshape the container itself:

```text
List<Order> → List<Line> → Map<Sku,Totals>
```

### 2.1. A Pipeline Divides Responsibilities

A high-quality pipeline is more than chaining `.map(...).filter(...)`. It lets readers see **what shape the data holds at each point** and **why each stage depends on the prior one**.

Example:

```java
List<String> names = List.of(
    " Lan ", " ", "Minh"
);

List<String> normalized = names.stream()
    .map(String::strip)
    .filter(name -> !name.isEmpty())
    .map(name -> name.toUpperCase(Locale.ROOT))
    .toList();

// ["LAN", "MINH"]
```

Three stages carry three clear meanings:

1. Trim surrounding whitespace.
2. Drop names that became empty per policy.
3. Uppercase for display.

### 2.2. Pipelines Can Be Designed Without Streams

```java
List<String> normalized =
    normalizeNames(names);
```

`normalizeNames` may use local loops or dedicated helpers. What matters is **explicit data contracts and transformation flow**, not forcing every computation into one syntax.

## 3. Sketch Type Flow Before Writing Code

Writing down the types after each stage is an invaluable habit:

```text
List<Order>
   │ paid only
   ▼
List<Order>
   │ extract line items
   ▼
List<OrderLine>
   │ attach order ID and calculate amount
   ▼
List<SalesFact>
   │ aggregate by SKU
   ▼
Map<String, SkuTotal>
   │ sort and project
   ▼
List<SalesSummary>
```

Reading the diagram immediately reveals:

- `filter` keeps the element type unchanged while potentially shrinking item count.
- `flatMap` shifts from a collection of orders to individual line items.
- `map` converts `OrderLine` into `SalesFact`.
- `collect` changes container shape from sequence to `Map`/summary.
- `sorted` establishes reporting order.

### 3.1. Avoid Untyped Detours via Raw Casts

If one stage produces `String` and the next expects `OrderLine`, the compiler catches mismatches unless you erase types into `Object` or raw `Function`s. Keep generics explicit so invalid stage wiring fails at compile time.

### 3.2. Attach Metadata at the Right Moment

If `OrderLine` lacks the parent order ID yet downstream reports need it, capture the order ID **while still inside `Order`**:

```java
orders.stream()
    .flatMap(order ->
        order.lines().stream()
            .map(line ->
                new SalesFact(
                    order.id(),
                    line.sku(),
                    line.quantity()
                )
            )
    );
```

If you flatten without copying the order ID, there is no general way to recover it from `Line` afterward.

## 4. Read a Pipeline by Its "Verbs"

A reading key to prevent confusion:

| Verb | Stream Operation | Question Answered |
| --- | --- | --- |
| Select | `filter` | Which elements stay? |
| Transform | `map` | What does each element become? |
| Expand / Flatten | `flatMap` | How many items does one item emit? |
| Deduplicate | `distinct` | Which values count as duplicates? |
| Order | `sorted` | What sequence carries meaning? |
| Slice | `limit` / `skip` | Which sub-slice of the sequence is needed? |
| Locate | `findFirst` / `findAny` | Is only one match needed instead of everything? |
| Quantify | `anyMatch` / `allMatch` | Which boolean predicate decides the result? |
| Fold | `reduce` | How do two items combine into one? |
| Collect | `collect` | What container holds the final summary? |
| Materialize List | `toList` | Should an output list be materialized? |

### 4.1. Domain Verbs Matter More Than API Method Names

```java
.filter(Order::isPaid)
```

reads clearly whenever `isPaid` is well-defined. By contrast:

```java
.filter(o -> o.status() == 3 && o.flag() != 0)
```

forces readers to guess what `3` and `flag` mean. Extracting named domain predicates dramatically improves clarity.

## 5. Stage Order Is Part of Meaning

Given:

```java
List<String> raw = List.of(
    "  a  ", "  ", "b"
);
```

Intended pipeline:

```java
List<String> result = raw.stream()
    .map(String::strip)
    .filter(s -> !s.isEmpty())
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();

// ["A", "B"]
```

If filtered first:

```java
List<String> result = raw.stream()
    .filter(s -> !s.isEmpty())
    .map(String::strip)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();

// ["A", "", "B"]
```

`"  "` is non-empty before `strip`, sneaking past `filter`. Reordering stages **changed the result**.

### 5.1. Never Treat Every Step as Commutative

Function composition is **associative**: `(f∘g)∘h` equals `f∘(g∘h)` when types align. Yet composition is **not commutative** in general: you cannot swap `f` and `g` arbitrarily.

### 5.2. Filtering vs. Arithmetic Transformation

```java
List<Integer> values =
    List.of(1, Integer.MAX_VALUE);

List<Integer> filteredFirst = values.stream()
    .filter(n -> n > 0)
    .map(n -> n * 2)
    .toList();
```

If reordered as `map` before `filter`:

```java
List<Integer> mappedFirst = values.stream()
    .map(n -> n * 2)
    .filter(n -> n > 0)
    .toList();
```

Java `int` overflow turns a positive input negative, causing `filter` afterward to drop it. **Valid input domains and non-overflowing arithmetic** are required preconditions before proving reorderings safe.

## 6. Intermediate Operations vs. Terminal Operations

In Java Streams:

```java
Stream<String> pipeline =
    names.stream()
        .map(String::strip)
        .filter(s -> !s.isEmpty());
```

`map` and `filter` are **intermediate operations** describing the pipeline without materializing results immediately.

```java
List<String> result = pipeline.toList();
```

`toList()` is a **terminal operation**, consuming the Stream to produce the result.

### 6.1. Streams Are Single-Use

```java
Stream<String> pipeline = source.stream()
    .map(String::strip);

List<String> first = pipeline.toList();

// Invalid: do not call pipeline.count() on an
// already consumed Stream.
```

To run again, open a fresh Stream from an appropriate collection or supplier, or materialize first and reuse the resulting collection.

### 6.2. Do Not Confuse Laziness with Caching

`names.stream().map(f)` does not precompute `f`. Opening a second Stream and running another terminal re-evaluates `f`. Functional style does not add memoization automatically.

## 7. Lazy Evaluation: Elements Often Flow Vertically Across Stages

In a straightforward pipeline:

```java
List<String> result = List.of(
    " a ", " b "
).stream()
    .map(String::strip)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();
```

A Stream implementation typically fuses stages **element-by-element vertically** (pipelining) instead of allocating an intermediate `List` after each `map`, avoiding temporary collections.

### 7.1. Evaluation Flow Model

```text
"a" → strip → uppercase → output[0]
"b" → strip → uppercase → output[1]
```

This conceptual trace illustrates data flow; the Stream API does not commit to one rigid callback trace for logging, especially under optimizations or parallelism.

### 7.2. Never Put Mandatory Side Effects Inside Mappers

```java
long count = source.stream()
    .map(value -> {
        audit(value);
        return value;
    })
    .count();
```

For sized sources and cardinality-preserving stages, `.count()` can compute the size **without traversing elements or invoking `map` callbacks**, per Stream optimization rules. Hence effectful mappers are never reliable audit mechanisms.

### 7.3. Short-Circuiting Terminal Operations

`findFirst`, `findAny`, `anyMatch`, `allMatch`, and `noneMatch` may stop without reading the whole source; `limit(n)` caps emitted count. A readable pipeline makes clear **whether full traversal or partial inspection is required**.

## 8. A Readability Principle: Every Stage Exists for One Reason

Compare:

```java
var output = orders.stream()
    .filter(o -> o.status() == PAID)
    .flatMap(o -> o.lines().stream())
    .map(l -> ...)
    .filter(x -> ...)
    .collect(...);
```

with:

```java
var output = orders.stream()
    .filter(Order::isPaid)
    .flatMap(OrderProcessing::factsFrom)
    .filter(SalesFact::isReportable)
    .collect(salesTotalsBySku());
```

The second makes **intent explicit** when methods and helpers are cleanly named. Generic variable names like `output` still obscure intent; naming it `totalsBySku` completes the picture.

### 8.1. Separate Domain Logic from Traversal Mechanics

`isPaid` must not issue DB queries. `factsFrom` needs a clear contract specifying which `SalesFact`s an `Order` emits. `salesTotalsBySku` should state duplicate, overflow, and ordering policies explicitly.

### 8.2. Avoid Over-Fragmenting into Trivial Helpers

Naming meaningful transformations clarifies intent. Splitting `n -> n+1` across ten trivial helpers forces readers to bounce across files. Balance pipeline clarity against helper granularity.

## 9. `map`: One Element In, One Element Out

```java
List<String> labels = prices.stream()
    .map(cents -> cents + " cents")
    .toList();
```

Over an ordered `List` evaluated to completion, `map` preserves **positions**, encounter order, and duplicates while transforming element types:

```text
List<Long> ─map(Long→String)─► List<String>
```

### 9.1. `map` Supports Method References

```java
List<Integer> lengths = names.stream()
    .map(String::length)
    .toList();
```

### 9.2. `map` Does Not Remove Nulls Automatically

`Stream.map` can emit nulls if the mapper returns null. When contracts disallow nulls, validate outputs or return typed `Result`s. Never assume returning `null` means "drop item"—only `filter` or `flatMap` drops elements intentionally.

### 9.3. `map` Is Not Safe Projection When the Mapper Mutates

```java
.map(order -> {
    order.setProcessed(true);
    return order;
})
```

is not a pure transformation—it mutates source objects. Prefer constructing fresh immutable values and keeping I/O or mutation at boundaries.

## 10. `filter`: Retain Elements Satisfying a Predicate

```java
List<Integer> positive = numbers.stream()
    .filter(n -> n > 0)
    .toList();
```

`filter` reduces cardinality from \(n\) down to \(0..n\).

### 10.1. A Predicate Is `T → boolean`

A named domain predicate:

```java
Predicate<Order> paid =
    order -> order.status() == Status.PAID;
```

can be reused directly:

```java
orders.stream().filter(paid)
```

### 10.2. `filter` Expresses Selection Policy, Not "Hiding Errors"

```java
lines.stream()
    .filter(line -> line.quantity() > 0)
```

If domain invariants demand positive quantities, filtering silently discards bad records and under-reports revenue. When external inputs require validation, **emit typed errors or reject constructing invalid `Line`s**. Filter only when business rules explicitly dictate skipping non-positive lines.

### 10.3. Check `filter` Placement Relative to `map`

If a predicate relies on normalized fields, `map` must precede `filter`. If the predicate evaluates identically on raw inputs, early filtering avoids wasted `map` work—provided equivalence is confirmed first.

## 11. `flatMap`: From Nested Collections to One Continuous Stream

An order list where each order holds `List<Line>`:

```text
[
  Order1([LineA, LineB]),
  Order2([LineC]),
  Order3([])
]
```

To process every line:

```java
Stream<Line> lines = orders.stream()
    .flatMap(order -> order.lines().stream());
```

Logical sequence:

```text
[LineA, LineB, LineC]
```

### 11.1. Contrasted with `map`

```java
Stream<List<Line>> nested = orders.stream()
    .map(Order::lines);
```

With `map`, each `Order` becomes **one `List`**. With `flatMap`, child lists open into a single flat stream of `Line`s.

### 11.2. Preserve Parent Metadata When Flattening

If downstream logic needs `orderId`, do not drop it:

```java
orders.stream()
    .flatMap(order -> order.lines().stream())
    // Loses order.id() association unless Line
    // stores the ID itself.
```

Construct a combined fact:

```java
orders.stream()
    .flatMap(order ->
        order.lines().stream()
            .map(line -> new Sale(
                order.id(),
                line.sku(),
                line.quantity()
            ))
    );
```

### 11.3. Do Not Flatten When Grouping Must Stay Intact

If outputs must remain organized per order, map to `OrderView` or `List<List<LineView>>` instead—flattening erases grouping boundaries.

## 12. `distinct`: Deduplication Rules Must Be Explicit

```java
List<String> codes = List.of(
    "A", "A", "B"
);

List<String> unique = codes.stream()
    .distinct()
    .toList();

// ["A", "B"]
```

`distinct` relies on element `equals`/`hashCode`. On immutable `record`s, generated equality compares all components by value.

### 12.1. Never Add `distinct` Blindly "Just to Clean Data"

Two lines buying the same SKU can be legitimate distinct transactions. Adding `distinct` before revenue aggregation silently drops lines and under-reports totals. When aggregating by SKU, use **grouping/aggregation**, never accidental deduplication.

### 12.2. Duplicates Mean Different Things at Different Layers

- Two `Order`s sharing an ID: likely a data error or redelivery.
- Two `Line`s sharing a SKU within one `Order`: often valid.
- Two identical `SaleFact`s from distinct `Order`s: usually both must count.

A readable pipeline makes clear **which fields define duplication** and **how duplicates are handled**.

## 13. `sorted`: Sort Only with Clear Criteria and Tie-Breakers

```java
List<String> codes = Stream.of(
    "C", "A", "B"
).sorted().toList();

// ["A", "B", "C"]
```

On objects:

```java
Comparator<SalesSummary> byRevenue =
    Comparator.comparingLong(
        SalesSummary::revenueCents
    ).reversed();
```

### 13.1. Add Tie-Breakers for Deterministic Output

Two SKUs can earn equal revenue. When reports or exports require deterministic order:

```java
Comparator<SalesSummary> reportOrder =
    Comparator
        .comparingLong(
            SalesSummary::revenueCents
        )
        .reversed()
        .thenComparing(
            SalesSummary::sku
        );
```

Equal revenues break ties by SKU, preventing snapshot tests or exports from flickering with arbitrary Map iteration orders.

### 13.2. Comparison Primitives and Nulls

`Comparator.comparingLong` compares primitive `long`s without boxing. If sort keys can be null, wrap with `nullsFirst`/`nullsLast` or forbid nulls in constructors rather than risking `NullPointerException` in production.

## 14. `limit` and `skip`: Taking Slices—In Which Order?

```java
List<Integer> firstThree = numbers.stream()
    .limit(3)
    .toList();
```

`skip(5)` discards the first five encounter-ordered elements; `limit(10)` takes up to ten elements afterward.

### 14.1. `limit` Before vs. After `sorted` Have Different Meanings

```java
numbers.stream()
    .limit(3)
    .sorted()
    .toList();
```

takes **the first three input elements**, then sorts those three.

```java
numbers.stream()
    .sorted()
    .limit(3)
    .toList();
```

sorts **the entire source** first, then returns the three smallest values. Never confuse the two simply because both use `limit` and `sorted`.

### 14.2. Pagination Needs an Ordering Contract

Using `skip`/`limit` for pagination requires deterministic, stable source ordering across reads—never rely on accidental `HashMap`/`HashSet` iteration order.

## 15. `reduce`: Collapsing a Sequence with an Operator

```java
int sum = List.of(1, 2, 3)
    .stream()
    .reduce(0, Integer::sum);

// 6
```

`reduce` requires understanding:

- **Identity:** `0` for addition.
- **Associativity:** mathematical integer addition is associative; modular Java `int` wrap-around addition is likewise associative.
- **Combiner/accumulator:** how elements and partial results merge.

### 15.1. Do Not Assume Real-Number Arithmetic Applies Exactness to Floating Point

IEEE 754 `double` addition varies with grouping due to rounding:

```text
(large + small) + (-large)
    can differ from
large + (small + (-large))
```

When using parallel reductions or varied groupings for financial math, validate precision/rounding policies explicitly—prefer `BigDecimal` or integer minor units like cents.

### 15.2. Never Use `reduce` to Mutate a Shared Accumulator

Writing:

```java
.reduce(new ArrayList<>(),
    (list, item) -> {
        list.add(item);
        return list;
    }
)
```

breaks identity/associativity invariants and fails under parallel reduction. To collect into containers, use `collect` with a proper supplier, accumulator, and combiner.

## 16. `collect` and Grouping by Key

Grouping names by initial character:

```java
Map<Character, List<String>> byInitial =
    names.stream()
        .collect(Collectors.groupingBy(
            s -> s.charAt(0)
        ));
```

`groupingBy` collects a Stream of elements into a Map from keys to groups.

### 16.1. Common Downstream Collectors

```java
Map<String, Long> countBySku =
    lines.stream()
        .collect(Collectors.groupingBy(
            Line::sku,
            Collectors.counting()
        ));
```

Counts entries per SKU without holding every `Line` in memory.

```java
Map<String, Long> totalBySku =
    lines.stream()
        .collect(Collectors.groupingBy(
            Line::sku,
            Collectors.summingLong(
                line -> line.unitPriceCents()
            )
        ));
```

**Watch out:** this sums **unit prices per line**, not revenue whenever quantity differs from 1! Furthermore, `summingLong` performs no overflow detection. Computing revenue requires **multiplying first** and applying domain overflow checks.

### 16.2. Choose Result Container Semantics

Default `groupingBy` gives no guarantee on Map type or key iteration order. When reports require deterministic order, either **sort explicitly** afterward or pass an ordered Map supplier.

## 17. `toMap` and Duplicate-Key Policies

Given:

```java
record Item(String sku, long cents) {}
```

A pipeline:

```java
Map<String, Long> prices = items.stream()
    .collect(Collectors.toMap(
        Item::sku,
        Item::cents
    ));
```

throws `IllegalStateException` on duplicate keys with the two-argument overload.

### 17.1. Specify a Merge Policy

When multiple valid lines can share a SKU, specify merging explicitly:

```java
Map<String, Long> totals = items.stream()
    .collect(Collectors.toMap(
        Item::sku,
        Item::cents,
        Math::addExact
    ));
```

`Math.addExact` throws immediately on overflow. If business error types must capture overflow cleanly, handle it via a `Result`-returning combiner or boundary wrapper.

### 17.2. Specify a Map Supplier

```java
Map<String, Long> totals = items.stream()
    .collect(Collectors.toMap(
        Item::sku,
        Item::cents,
        Math::addExact,
        LinkedHashMap::new
    ));
```

`LinkedHashMap` preserves insertion order on sequential ordered streams, recording keys in first-seen order. Yet descending revenue order still requires explicit sorting afterward—insertion order is not revenue ranking.

## 18. A Collector Is an Aggregation Layer, Not Another Mapper

`map` transforms each `Line` into a `SaleFact`; `collect` defines **how multiple `SaleFact`s combine**.

```text
Line0 ──map──► Fact0 ─┐
Line1 ──map──► Fact1 ─┼──► collect ──► Map<Sku,Total>
Line2 ──map──► Fact2 ─┘
```

### 18.1. Why Not Merge Both into One Huge Lambda?

Computing line revenue while updating a global mutable Map inside `map` mixes element transformation with aggregation side effects—hurting testability, parallelism, and error handling.

### 18.2. Clean Named Boundaries

```java
Stream<SaleFact> facts =
    paidOrdersToFacts(orders);

Map<String, SkuTotal> totals =
    aggregateBySku(facts);
```

This lets you unit-test fact extraction and SKU aggregation separately, with method names clarifying the intermediate shapes.

## 19. Long Pipelines: Split at Semantic Boundaries, Not Arbitrary Line Counts

Code like:

```java
return orders.stream()
    .filter(...)
    .flatMap(...)
    .map(...)
    .filter(...)
    .collect(...)
    .entrySet().stream()
    .map(...)
    .sorted(...)
    .toList();
```

may work yet become unreadable with long lambdas and generics. Split by semantic stage:

```java
List<SalesFact> facts =
    extractPaidSales(orders);

Map<String, SkuTotal> totals =
    aggregateBySku(facts);

List<SalesSummary> report =
    toSortedReport(totals);
```

This creates a **method-level pipeline** of three named phases. Materializing intermediate Lists aids debugging at reasonable sizes, whereas keeping Streams avoids allocation at large scale (subject to single-use and resource lifecycle limits).

### 19.1. Useful Guidelines for Splitting

Split whenever:

- Data changes shape significantly (`Order → Fact → Map → Summary`).
- A stage carries its own invariant or error policy.
- Independent unit tests add value.
- An important business decision deserves a name.
- Dense lambdas obscure intent.

Do not split merely by arbitrary line count.

## 20. Pure Mappers and Predicates Make Pipelines Easy to Reason About

A pure function yields identical outputs for identical inputs with no observable side effects.

```java
static boolean isPaid(Order order) {
    return order.status() == Status.PAID;
}
```

```java
static long lineAmount(Line line) {
    return Math.multiplyExact(
        line.unitPriceCents(),
        (long) line.quantity()
    );
}
```

Both can be tested cleanly with concrete inputs. Note that `lineAmount` throws `ArithmeticException` on overflow; if overflow must be total within the type system, use `Result`.

### 20.1. Avoid Mappers Depending on Live Mutable State

```java
AtomicInteger sequence = new AtomicInteger();

List<String> labels = lines.stream()
    .map(line -> sequence.incrementAndGet()
        + ":" + line.sku()
    )
    .toList();
```

This mapper is stateful. Switching to parallel execution breaks alignment with encounter order. When positional indices are needed, **reify the index as data** via `IntStream.range` or an `Indexed<T>` wrapper.

### 20.2. Do Not Confuse a `final` Reference with Immutability

A lambda capturing an effectively-final mutable `List` still observes mutations to that list. Snapshot inputs with `List.copyOf` when elements themselves are value-stable.

## 21. Immutable Data: Snapshots Flowing Through Stages

In Java 17:

```java
record Line(String sku, long cents) {}

record Order(
    String id,
    List<Line> lines
) {
    Order {
        Objects.requireNonNull(id, "id");
        lines = List.copyOf(lines);
    }
}
```

`List.copyOf` prevents external references or accessors from mutating the **list structure**. Because `Line` holds only `String` and `long`, no mutable components escape once inputs are validated.

### 21.1. Constructor Validation Remains Essential

If the domain forbids blank SKUs, negative cents, or null IDs, enforce those rules directly inside constructors—`record`s do not validate domain constraints automatically.

### 21.2. Never Assume Deep Immutability

A `record` wrapping `List<MutableItem>` still permits item mutations inside. Shallow structural snapshots do not deep-copy; external mutations break "same input ⇒ same output."

### 21.3. `Stream.toList()` Returns an Unmodifiable `List`

Java 17 `Stream.toList()` returns a structurally unmodifiable `List`. `Collectors.toList()` does not promise a mutable `ArrayList`. If a caller specifically requires a mutable `List`, use `Collectors.toCollection(ArrayList::new)` and document the contract.

## 22. Validate Before Transforming or Alongside Transforming?

Suppose an order line carries a negative quantity. Three primary options exist:

1. **Constructor invariant:** make it impossible to instantiate `Line(quantity <= 0)` via normal construction.
2. **Parse/validate boundary:** transform raw DTOs into `Result<Line,InputIssue>`.
3. **Validation stage:** validate inside the pipeline and surface an error outcome prior to aggregation.

Never write:

```java
lines.stream()
    .filter(line -> line.quantity() > 0)
    .map(this::calculate)
```

when **negative quantities are import errors that must be reported**, because `filter` silently erases broken records.

### 22.1. What If Quantity Zero Has Domain Meaning?

In some domains, zero-quantity lines represent cancellations or placeholders. Model that explicitly or document skipping zero as an authorized rule—no universal invariant applies across all systems.

### 22.2. Distinguish Input Errors from Arithmetic Errors

`MissingSku` and `InvalidQuantity` originate from bad inputs; `AmountOverflow` arises during multiplication/addition even when individual inputs look valid. Distinguish both error categories in `Result` so callers can recover accurately.

## 23. Does One Invalid Row Break the Entire Report?

Given three rows:

```text
valid
invalid
valid
```

A `map(parse)` stage produces:

```text
[
  Ok(fact1),
  Err(InvalidLine),
  Ok(fact3)
]
```

preserving **one outcome per input**.

A downstream decision policy selects one strategy:

- **Fail-fast:** return the first error and abort the report.
- **Accumulate:** collect all errors tagged with row/index numbers.
- **Skip with explicit policy:** drop bad rows while reporting skipped counts and reasons.
- **Partial success:** return both valid summary and explicitly labeled errors.

### 23.1. `Optional` Cannot Replace `Result` When Reasons Matter

`List<Optional<SaleFact>>` tracks presence/absence per slot yet loses whether failure came from negative quantity, blank SKU, or overflow. Whenever reasons matter, use `List<Result<SaleFact,LineIssue>>`.

### 23.2. Preserve Source Line Numbers When Flattening or Filtering

`flatMap` and `filter` drop original input positions. If the UI must report "row 17 invalid," attach `rowNumber` before filtering or flattening—never rely on a mutable counter inside a parallel stream.

## 24. `Optional.map` and `flatMap` Inside Pipelines

An order line may carry an optional discount code:

```java
Optional<String> rawPromo =
    Optional.of("  SALE10 ");

Optional<String> promo =
    rawPromo.map(String::strip)
        .map(s -> s.toUpperCase(Locale.ROOT));
```

When `Optional` is empty, mappers do not run.

### 24.1. Do Not Erase Error Distinctions

Java's `Optional.map` turns a `null` mapper return into `Optional.empty()`. If you need to tell "absent input" apart from "broken mapper," never return `null` inside `map` and let it disguise itself as a valid missing value.

### 24.2. When the Mapper Returns an `Optional`, Use `flatMap`

```java
Function<String, Optional<String>> validatePromo =
    code -> code.startsWith("SALE")
        ? Optional.of(code)
        : Optional.empty();

Optional<String> validPromo =
    promo.flatMap(validatePromo);
```

The result stays `Optional<String>`, avoiding nested `Optional<Optional<String>>`. If invalid promo codes require explicit error reasons, switch to `Result`.

## 25. `Result`/Validation Models Pipelines with Errors—Not Magic Syntax

A potentially failing parser:

```text
parseQuantity :
    String → Result<Quantity,ParseError>
```

A potentially failing calculation:

```text
calculate :
    Quantity → Result<Money,ArithmeticError>
```

You cannot wire them with plain `Function.andThen` ignoring `Result`. Compose via contextual `flatMap` over a **unified error type or explicit error mapping**:

```java
return parseQuantity(raw)
    .flatMap(q -> calculate(q));
```

On `Err`, subsequent steps short-circuit under fail-fast semantics.

### 25.1. Applicative Error Accumulation

When validating name and email independently, callers often want **both errors at once**. Fail-fast `flatMap` stops at the first error; an error-accumulating `Validation` type handles multi-field errors cleanly.

### 25.2. Do Not Turn All Exceptions into `null`/Empty

`Integer.parseInt` throws `NumberFormatException` on invalid strings; convert expected user-input parse failures into typed errors at the boundary. Never catch broad `Exception` and silently return `Optional.empty()`—that hides unexpected bugs.

## 26. When Should Intermediate Results Be Materialized?

```java
List<SalesFact> facts =
    orders.stream()
        .filter(Order::isPaid)
        .flatMap(this::toFacts)
        .toList();
```

Materializing a `List` helps you:

- Inspect and debug `Fact` values directly.
- Reuse results without re-running upstream stages.
- Unit-test extraction and aggregation independently.
- Surface per-fact errors cleanly.

Trade-offs:

- Allocates and holds intermediate memory.
- Computes all facts even if downstream steps could short-circuit.
- May retain large object graphs longer than necessary.

### 26.1. Do Not Materialize Merely to Create a Variable Name

You can also name a Stream stage:

```java
Stream<SalesFact> facts =
    orders.stream()
        .filter(Order::isPaid)
        .flatMap(this::toFacts);
```

and feed it once into a collector. Remember Streams are single-use, and helpers accepting/returning `Stream` demand careful lifecycle discipline, especially with I/O sources. Match materialization to scale and responsibilities.

## 27. Read Pipelines by Data Flow, Not Dot Count

A compact pipeline:

```java
orders.stream()
    .filter(Order::isPaid)
    .flatMap(OrderProcessing::toFacts)
    .collect(salesCollector());
```

looks tidy with just three calls. Yet if `toFacts` conceals hidden DB calls and mutation, three lines remain just as hard to maintain.

### 27.1. Method Names Do Not Replace Contracts

Documentation/helpers should clarify:

- Are null inputs allowed?
- Can it yield 0, 1, or many items?
- Is parent `orderId` preserved?
- Can it throw?
- Does it read external state?
- Does it preserve order?

### 27.2. Keep Abstraction Granularity Consistent

Avoid mixing a vague `processEverything` helper with tangled low-level lambdas. Each stage should represent one coherent transformation explainable in a single sentence.

## 28. Resource Boundaries and Closing Streams

Streams backed by in-memory collections carry no closeable OS handles. Streams from `Files.lines(path)`, however, hold open file descriptors:

```java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {

    List<String> normalized = lines
        .map(String::strip)
        .filter(s -> !s.isEmpty())
        .toList();
}
```

### 28.1. Why `try-with-resources`?

`Files.lines` ties the `Stream` to an I/O handle. Consuming it with `toList` **does not close the underlying handle automatically**; `try-with-resources` guarantees cleanup upon exit.

### 28.2. When a Mapper Throws Mid-Stream

`try-with-resources` still closes the file handle while unwinding. Yet any external side effects performed by earlier elements do not roll back. Keep I/O side effects out of mappers wherever possible.

## 29. Different Sources Have Different Ordering Guarantees

`List` orders elements by index. `HashSet` makes no list-like encounter-order promise; `HashMap.entrySet` makes no stable ordering guarantee for reports.

### 29.1. Sort Explicitly Whenever Stable Output Matters

```java
List<String> sorted = set.stream()
    .map(String::toUpperCase)
    .sorted()
    .toList();
```

Pairing comparators with deterministic tie-breakers ensures output order never depends on random collection internals.

### 29.2. Do Not Confuse Ordered Output with Callback Order

`parallelStream().map(...).toList()` over an ordered `List` preserves output order by contract, yet callbacks run across worker threads out of sequence. Never number items or audit via shared mutable counters inside mappers.

## 30. Parallelizing Pipelines: Useful Only When Stages Are Genuinely Independent

Some pipelines can run:

```java
List<Integer> squared =
    source.parallelStream()
        .map(n -> n * n)
        .toList();
```

Provided:

- Mappers are stateless and non-interfering.
- Source data stays stable during execution.
- No shared `ArrayList` mutations occur inside `map`.
- Any captured dependencies are thread-safe.
- Workloads are large enough and per-item CPU work justifies splitting overhead.
- Stateful barriers like `sorted`/`distinct` do not overwhelm gains.
- Ordering overhead is accounted for.

### 30.1. Do Not Parallelize Sequential Stage Dependencies Within One Item

`parse → validate → calculate` is inherently sequential per item due to data dependencies. Parallelize **across independent items**, not across stages lacking data availability.

### 30.2. Parallel Collectors Require Associative Merging

Parallel collection combines partial results across branches. Unsafe side-effecting merges or order-dependent combiners break correctness. Use standard thread-safe collectors and verify algebraic contracts on custom reductions.

## 31. Loops or Streams? An Engineering Decision, Not Dogma

The same logic as a clean loop:

```java
List<LineView> views = new ArrayList<>();

for (Line line : lines) {
    if (line.isReportable()) {
        views.add(toView(line));
    }
}
```

or as a Stream:

```java
List<LineView> views = lines.stream()
    .filter(Line::isReportable)
    .map(this::toView)
    .toList();
```

Both can be completely idiomatic.

### 31.1. Prefer Streams When

- Stages represent clean, independent pure transformations.
- `filter`/`map`/`group`/`sort` intent reads directly.
- No shared mutable state is needed.
- Inputs are collections with clear output shapes.
- Single-use Stream lifecycles stay simple.

### 31.2. Prefer Loops When

- Control flow has nuanced branching or error recovery.
- Stateful ordered updates make Streams convoluted.
- Step-by-step debugging of complex state algorithms is needed.
- Measured benchmarks show meaningful loop wins.
- A short loop communicates business logic clearer than deeply nested collectors.

The target is **readability, correctness, and testability**—not maximizing lambda counts.

## 32. Design Plan for the Complete Example: SKU Sales Report

In the main code example, we define:

```text
Order(id, status, lines)
Line(sku, quantity, unitPriceCents)
SaleFact(orderId, sku, quantity, amountCents)
SkuTotal(quantity, revenueCents)
SalesSummary(sku, quantity, revenueCents)
```

Rules:

1. Input is a `List<Order>` structurally snapshotted against mutation.
2. Only `Status.PAID` orders enter the report.
3. Every `Line` has a valid SKU, positive quantity, and non-negative unit price.
4. Every `Line` inside a paid `Order` emits one `SaleFact`.
5. Line revenue is `unitPriceCents × quantity` via `Math.multiplyExact`.
6. Facts sharing a SKU merge via `Math.addExact` on quantity and revenue to surface overflow.
7. The report sorts by revenue descending, breaking ties by SKU ascending.
8. Zero DB reads, zero mutation of `Order`/`Line`, and zero logging inside mappers.
9. On invalid input or arithmetic overflow, this demo **fails fast with exceptions**; error-as-value `Result` alternatives are discussed alongside.
10. Never call `distinct` on `Line`s, because multiple lines with identical SKUs represent valid sales.

### 32.1. Hand-Calculated Sample Data

```text
Order O-1: PAID
    A-1, q=2, unit=1_000  → 2_000
    B-2, q=1, unit=3_000  → 3_000

Order O-2: DRAFT
    A-1, q=100, unit=1_000 → skipped

Order O-3: PAID
    A-1, q=1, unit=1_000  → 1_000
    C-3, q=3, unit=500    → 1_500
```

Totals:

```text
A-1: quantity=3, revenue=3_000
B-2: quantity=1, revenue=3_000
C-3: quantity=3, revenue=1_500
```

With ascending SKU tie-breaking, final output order is **A-1, B-2, C-3**.

## 33. Design Data Types Before Wiring Stream Stages

Our program models immutable records:

```text
Order
   id: String
   status: Status
   lines: List<Line>

Line
   sku: String
   quantity: int
   unitPriceCents: long

SaleFact
   orderId: String
   sku: String
   quantity: long
   revenueCents: long

SkuTotal
   quantity: long
   revenueCents: long

SalesSummary
   sku: String
   quantity: long
   revenueCents: long
```

### 33.1. Why Does `SaleFact` Differ from `Line`?

`Line` belongs to the order aggregate and carries **unit price**. `SaleFact` belongs to the analytics pipeline and carries **extended line revenue (`quantity × unitPrice`)** plus the parent `orderId`.

Distinct types mirror distinct roles:

- `Order`/`Line` reflect transactions.
- `SaleFact` reflects an atomic revenue contribution.
- `SkuTotal` reflects an intermediate per-SKU aggregate.
- `SalesSummary` reflects the final formatted output row.

Explicit types draw sharp boundaries at every structural transition.

### 33.2. Why Does `SkuTotal` Need `plus`?

When the collector merges repeated occurrences of a SKU, it combines two aggregates:

```text
plus :
    SkuTotal × SkuTotal → SkuTotal
```

returning a fresh immutable record without mutating inputs, using `Math.addExact` to detect overflow.

### 33.3. Do Not Confuse Cents with Currency Units

Amounts here assume **a single uniform currency** in cents. Multi-currency systems need a `Money` type pairing amounts with currency codes and explicit FX/rounding rules; plain `long`s alone will not prevent summing USD and VND together.

## 34. Complete Java 17 Program — Domain-Readable Pipeline

Save the code below into `ReadableSalesPipelineDemo.java` in a **standalone Java 17 practice project**. It uses only the Java standard library without preview features. When studying this chapter, treat this as a self-contained reference module without creating unrelated extra code files outside project scope.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class ReadableSalesPipelineDemo {
    private ReadableSalesPipelineDemo() {}

    public enum Status {
        DRAFT, PAID, CANCELLED
    }

    public record Line(
        String sku,
        int quantity,
        long unitPriceCents
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (!sku.matches("[A-Z0-9-]{1,20}")) {
                throw new IllegalArgumentException(
                    "invalid SKU"
                );
            }

            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }

            if (unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                    "negative price"
                );
            }
        }
    }

    public record Order(
        String id,
        Status status,
        List<Line> lines
    ) {
        public Order {
            Objects.requireNonNull(id, "order id");
            Objects.requireNonNull(status, "status");

            if (id.isBlank()) {
                throw new IllegalArgumentException(
                    "blank order id"
                );
            }

            // Isolate list structure from caller source
            // and reject null elements.
            lines = List.copyOf(lines);
        }

        public boolean isPaid() {
            return status == Status.PAID;
        }
    }

    public record SaleFact(
        String orderId,
        String sku,
        long quantity,
        long revenueCents
    ) {
        public SaleFact {
            Objects.requireNonNull(
                orderId, "order id"
            );

            Objects.requireNonNull(
                sku, "sku"
            );

            if (orderId.isBlank() || sku.isBlank()) {
                throw new IllegalArgumentException(
                    "blank identifier"
                );
            }

            if (quantity <= 0L || revenueCents < 0L) {
                throw new IllegalArgumentException(
                    "invalid fact"
                );
            }
        }
    }

    public record SkuTotal(
        long quantity,
        long revenueCents
    ) {
        public SkuTotal {
            if (quantity < 0L || revenueCents < 0L) {
                throw new IllegalArgumentException(
                    "negative aggregate"
                );
            }
        }

        public SkuTotal plus(SkuTotal other) {
            Objects.requireNonNull(other, "other");

            return new SkuTotal(
                Math.addExact(
                    quantity,
                    other.quantity
                ),
                Math.addExact(
                    revenueCents,
                    other.revenueCents
                )
            );
        }
    }

    public record SalesSummary(
        String sku,
        long quantity,
        long revenueCents
    ) {
        public SalesSummary {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()
                || quantity < 0L
                || revenueCents < 0L) {
                throw new IllegalArgumentException(
                    "invalid summary"
                );
            }
        }
    }

    // 1. One PAID Order -> many SaleFacts.
    public static Stream<SaleFact> factsFrom(
        Order order
    ) {
        Objects.requireNonNull(order, "order");

        return order.lines().stream()
            .map(line -> new SaleFact(
                order.id(),
                line.sku(),
                (long) line.quantity(),
                Math.multiplyExact(
                    line.unitPriceCents(),
                    (long) line.quantity()
                )
            ));
    }

    // 2. Only PAID Orders contribute to the report.
    public static Stream<SaleFact> paidSalesFacts(
        List<Order> orders
    ) {
        Objects.requireNonNull(orders, "orders");

        return orders.stream()
            .filter(Order::isPaid)
            .flatMap(
                ReadableSalesPipelineDemo::factsFrom
            );
    }

    // 3. Aggregate SaleFacts by SKU.
    public static Map<String, SkuTotal> totalsBySku(
        Stream<SaleFact> facts
    ) {
        Objects.requireNonNull(facts, "facts");

        return facts.collect(
            Collectors.toMap(
                SaleFact::sku,
                fact -> new SkuTotal(
                    fact.quantity(),
                    fact.revenueCents()
                ),
                SkuTotal::plus,
                LinkedHashMap::new
            )
        );
    }

    // 4. Map aggregates to summaries and sort.
    public static List<SalesSummary> sortedReport(
        Map<String, SkuTotal> totals
    ) {
        Objects.requireNonNull(totals, "totals");

        Comparator<SalesSummary> order =
            Comparator
                .comparingLong(
                    SalesSummary::revenueCents
                )
                .reversed()
                .thenComparing(
                    SalesSummary::sku
                );

        return totals.entrySet().stream()
            .map(entry -> new SalesSummary(
                entry.getKey(),
                entry.getValue().quantity(),
                entry.getValue().revenueCents()
            ))
            .sorted(order)
            .toList();
    }

    // 5. Top-level function telling the business story.
    public static List<SalesSummary> report(
        List<Order> orders
    ) {
        Objects.requireNonNull(orders, "orders");

        List<Order> snapshot =
            List.copyOf(orders);

        Map<String, SkuTotal> totals =
            totalsBySku(
                paidSalesFacts(snapshot)
            );

        return sortedReport(totals);
    }

    public static List<Order> sampleOrders() {
        return List.of(
            new Order(
                "O-1", Status.PAID,
                List.of(
                    new Line("A-1", 2, 1_000L),
                    new Line("B-2", 1, 3_000L)
                )
            ),
            new Order(
                "O-2", Status.DRAFT,
                List.of(
                    new Line("A-1", 100, 1_000L)
                )
            ),
            new Order(
                "O-3", Status.PAID,
                List.of(
                    new Line("A-1", 1, 1_000L),
                    new Line("C-3", 3, 500L)
                )
            )
        );
    }

    public static void main(String[] args) {
        List<SalesSummary> actual =
            report(sampleOrders());

        List<SalesSummary> expected =
            List.of(
                new SalesSummary(
                    "A-1", 3L, 3_000L
                ),
                new SalesSummary(
                    "B-2", 1L, 3_000L
                ),
                new SalesSummary(
                    "C-3", 3L, 1_500L
                )
            );

        if (!expected.equals(actual)) {
            throw new AssertionError(
                "unexpected report: " + actual
            );
        }

        for (SalesSummary summary : actual) {
            System.out.println(
                summary.sku()
                + ": qty=" + summary.quantity()
                + ", revenueCents="
                + summary.revenueCents()
            );
        }
    }
}
```

Output:

```text
A-1: qty=3, revenueCents=3000
B-2: qty=1, revenueCents=3000
C-3: qty=3, revenueCents=1500
```

### 34.1. Guarantees Provided by the Model

- `Line` allows only valid SKUs matching the pattern, positive quantities, and non-negative unit prices.
- `Order` guarantees a non-null status and a null-free snapshot `List` of lines.
- `SaleFact` guarantees order ID, SKU, positive quantity, and non-negative revenue.
- `SkuTotal.plus` constructs a fresh record with overflow-checked addition.
- `SalesSummary` is a clean output value decoupled from intermediate Maps.
- `report` returns an unmodifiable `List` under `Stream.toList()`.

### 34.2. Guarantees NOT Provided by the Model

- Does not check duplicate `order.id` across distinct `Order` instances.
- Does not model currency codes, taxes, discounts, or rounding rules.
- Does not read live inventory or verify payment gateways.
- Does not guarantee external transactional atomicity.
- Does not encode arithmetic overflow as `Result`; this example fails fast via exceptions.
- Does not assume any snapshot reflects latest database state.
- Does not prevent OOM if fed unbounded inputs.

These represent **explicitly stated scope boundaries**, not silent flaws to patch over with lambdas.

## 35. Step-by-Step Walkthrough of the Complete Program

### 35.1. Filtering Paid Orders

```java
orders.stream()
    .filter(Order::isPaid)
```

Out of three sample orders, `O-1` and `O-3` remain. `O-2` drops out despite holding a quantity-100 `A-1` line.

Changing `isPaid` directly alters reported revenue—that is why the predicate represents a **named business policy**.

### 35.2. Flattening Order Lines

```java
.flatMap(
    ReadableSalesPipelineDemo::factsFrom
)
```

`factsFrom` turns each `Order` into a `Stream<SaleFact>`, and `flatMap` concatenates paid-order lines into one flat sequence, preserving `orderId` inside every `SaleFact` before the `Order` wrapper disappears.

### 35.3. Computing Line Revenue in the Mapper

```java
Math.multiplyExact(
    line.unitPriceCents(),
    (long) line.quantity()
)
```

Each line multiplies unit price and quantity from **that exact `Line`**, catching overflow via `Math.multiplyExact`.

### 35.4. Merging by SKU

```java
Collectors.toMap(
    SaleFact::sku,
    fact -> new SkuTotal(
        fact.quantity(),
        fact.revenueCents()
    ),
    SkuTotal::plus,
    LinkedHashMap::new
)
```

Each `SaleFact` converts into a single-item aggregate; repeated SKUs merge via `SkuTotal::plus`.

### 35.5. Sorting the Report

```java
.sorted(
    Comparator
        .comparingLong(
            SalesSummary::revenueCents
        )
        .reversed()
        .thenComparing(
            SalesSummary::sku
        )
)
```

For both SKUs tied at 3,000 cents, `A-1` precedes `B-2` cleanly due to the SKU tie-breaker rather than accidental Map iteration order.

## 36. Pipelines Transform Two Things: Element Types and Containers

Trace every transition:

| Boundary | Type |
| --- | --- |
| Input | `List<Order>` |
| After `orders.stream()` | `Stream<Order>` |
| After `filter` | `Stream<Order>` |
| After `flatMap` | `Stream<SaleFact>` |
| After `collect(toMap)` | `Map<String,SkuTotal>` |
| After `entrySet().stream()` | `Stream<Map.Entry<String,SkuTotal>>` |
| After `map` | `Stream<SalesSummary>` |
| After `sorted(...).toList()` | `List<SalesSummary>` |

### 36.1. Shape Transition Points

- `filter` keeps type `Order`.
- `flatMap` shifts from `Order` to multiple `SaleFact`s.
- `collect` transitions `Stream` into a `Map`—an **aggregation boundary**.
- `map` from `Entry` to `SalesSummary` is a **report projection**.
- `sorted` preserves element type while imposing presentation order.

### 36.2. Why Type Tables Help Code Review

Moving `sorted` ahead of `collect` using the `SalesSummary` comparator fails immediately to type-check. Even if rewritten with a new comparator over raw facts, it would **change semantics and sorting cost** by sorting unaggregated facts instead of SKU summaries.

## 37. Contract Testing per Helper Instead of Testing Everything Through One Method

Each helper carries an independent responsibility:

| Helper | Input | Output | Contract |
| --- | --- | --- | --- |
| `factsFrom` | `Order` | `Stream<SaleFact>` | One fact per `Line` |
| `paidSalesFacts` | `List<Order>` | `Stream<SaleFact>` | Paid orders only, metadata kept |
| `totalsBySku` | `Stream<SaleFact>` | `Map<String,SkuTotal>` | Summed by SKU, exact math |
| `sortedReport` | `Map<String,SkuTotal>` | `List<SalesSummary>` | Revenue desc, SKU asc |
| `report` | `List<Order>` | `List<SalesSummary>` | Orchestrates stages with snapshot |

### 37.1. Testing Fact Logic Independently

If line amounts look wrong, testing `factsFrom` directly isolates the bug without building full report fixtures.

### 37.2. Testing Aggregation Independently

If SKU totals look wrong, feed a hand-built `Stream<SaleFact>` directly into `totalsBySku`, bypassing filtering and flattening.

### 37.3. Testing Sorting Independently

Pass a small hand-built `Map<Sku,SkuTotal>` to verify tie-breakers without constructing full `Order`s.

### 37.4. End-to-End Integration Last

`report(sampleOrders())` acts as the end-to-end contract test, complementing stage-level tests rather than replacing them.

## 38. Overflow Can Happen in Two Distinct Places

In our code:

**Location 1:** multiplying unit price by quantity:

```java
Math.multiplyExact(
    line.unitPriceCents(),
    (long) line.quantity()
);
```

**Location 2:** adding revenue across lines sharing a SKU:

```java
Math.addExact(
    revenueCents,
    other.revenueCents
);
```

Ensuring multiplication never overflows **does not guarantee aggregate addition stays within `long`**.

### 38.1. Multiplication Overflow Example

```text
Line("BIG", 2, Long.MAX_VALUE)

amount = Long.MAX_VALUE × 2
       → overflow
```

`Math.multiplyExact` throws `ArithmeticException` once evaluated by the terminal stage.

### 38.2. Addition Overflow Example

Two distinct `"BIG"` lines:

```text
Line("BIG", 1, Long.MAX_VALUE)
Line("BIG", 1, 1)
```

Each line passes multiplication individually, yet summing them exceeds `Long.MAX_VALUE`. `SkuTotal.plus` catches it with `Math.addExact`.

### 38.3. Primitive Overflow and Monetary Data

Never switch money to `double` simply to suppress exceptions. Production finance handles currency and rounding explicitly via `BigDecimal` or integer minor units under defined contracts; this example uses `long` cents to keep focus on pipeline structure.

## 39. Arithmetic Errors in Pipelines: Fail-Fast vs. Typed Failures

In the demo, overflow throws `ArithmeticException`—clean when inputs are already bounded inside `long`. When overflow represents an **expected domain failure**, an explicit typed contract helps:

```text
lineToFact:
    Line → Result<SaleFact,AmountError>

aggregate:
    List<SaleFact>
    → Result<Map<Sku,SkuTotal>,AmountError>
```

### 39.1. Never "Catch and Silently Drop"

```java
lines.stream()
    .map(line -> {
        try {
            return calculate(line);
        } catch (ArithmeticException ex) {
            return null;
        }
    })
    .filter(Objects::nonNull)
```

turns an arithmetic error into **vanishing revenue**—under-reporting totals without warning callers. Only skip failing lines when business policy expressly permits skipping and logs skipped details.

### 39.2. Per-Line Results

```text
List<Line>
    │ map(lineToFactResult)
    ▼
List<Result<SaleFact,AmountError>>
```

Each line yields its own outcome, ideal for import validation or row-level UI error highlighting.

### 39.3. All-or-Nothing Batch Reporting

```text
List<Result<SaleFact,E>>
    │ sequence/validation
    ▼
Result<List<SaleFact>,E>
    │ aggregate only if Ok
    ▼
Result<SalesReport,E>
```

Define explicitly whether sequencing stops at the first error or accumulates all errors under a unified error type; plain `map` alone cannot sequence errors.

## 40. Returning `Result` Does Not Automatically Make a Function Pure

```java
Result<SaleFact,AmountError> transformed =
    mapper.apply(line);
```

A typed error signature still does not stop a mapper from:

- Writing external logs.
- Reading clocks.
- Calling databases.
- Mutating objects.
- Reading mutable global settings that shift across runs.

Purity depends on **runtime behavior**, not merely `Result`, `record`, or `Stream`. Keep data immutable and move effects cleanly out to adapters/shells.

## 41. Preserving Duplicates Is Essential During Aggregation

Suppose one order contains two identical lines:

```text
Line("A-1", 1, 1000)
Line("A-1", 1, 1000)
```

If both represent legitimate purchased items, totals must sum to:

```text
A-1:
    quantity = 2
    revenue  = 2000
```

Inserting `.distinct()` prior to aggregation drops one line:

```text
A-1:
    quantity = 1
    revenue  = 1000
```

**Domain bug.** "Aggregate by SKU" never means "discard matching SKU lines." Multiple lines and orders regularly repeat SKUs; summation preserves every sale.

### 41.1. Duplicate `Order.id` Must Be Evaluated Separately

If an ingestion feed repeats the same `Order.id` via duplicate messages, this demo's stateless aggregation sums both paid copies. Production feeds require order-ID idempotency/deduplication at an authoritative ingestion boundary—a **separate business rule** distinct from SKU repetition.

## 42. When to Use `groupingBy` vs. `toMap` Merging?

`groupingBy` cleanly maps keys to lists of facts:

```java
Map<String, List<SaleFact>> groups =
    facts.collect(Collectors.groupingBy(
        SaleFact::sku
    ));
```

followed by per-group reduction:

```java
Map<String, SkuTotal> totals =
    groups.entrySet().stream()
        .collect(Collectors.toMap(
            Map.Entry::getKey,
            entry -> entry.getValue().stream()
                .map(f -> new SkuTotal(
                    f.quantity(),
                    f.revenueCents()
                ))
                .reduce(
                    new SkuTotal(0L, 0L),
                    SkuTotal::plus
                )
        ));
```

### 42.1. Trade-Offs

- `groupingBy` then reducing makes group inspection easy, yet keeps every `SaleFact` list buffered on heap.
- `toMap` with merging reduces incrementally with less intermediate allocation.
- `groupingBy` with downstream collectors aggregates in one pass, though deeply nested generics can hinder readability.
- Ensure overflow, ordering, and duplicate semantics stay consistent across whichever option you pick.

### 42.2. Do Not Pick Solely by Brevity

Two-step `groupingBy` is straightforward to inspect on small data, whereas nesting inner streams inside collectors becomes dense quickly. Extract named helpers like `sumFacts` and `aggregateBySku` for larger domains.

## 43. Every Output Must Pair with an Independent Hand-Calculated Oracle

Testing via:

```java
assertEquals(
    report(sampleOrders()),
    anotherReportImplementation(sampleOrders())
);
```

can pass when both versions share the exact same bug—for example summing unit prices instead of `quantity × unitPrice`.

A hand-worked oracle:

```text
A-1:
    O-1: 2 × 1000 = 2000
    O-3: 1 × 1000 = 1000
    total = 3000, qty = 3

B-2:
    O-1: 1 × 3000 = 3000
    total = 3000, qty = 1

C-3:
    O-3: 3 × 500 = 1500
    total = 1500, qty = 3
```

gives:

```java
List<SalesSummary> expected = List.of(
    new SalesSummary("A-1", 3, 3000),
    new SalesSummary("B-2", 1, 3000),
    new SalesSummary("C-3", 3, 1500)
);
```

### 43.1. Protect Sort Stability

Because two SKUs tie at 3,000, tie-breaking by SKU is vital; without it, output order could fluctuate with Map supplier changes or parallelism, breaking snapshot assertions.

## 44. Testing Empty Input Datasets

An empty `List<Order>`:

```java
List<SalesSummary> report =
    ReadableSalesPipelineDemo.report(
        List.of()
    );
```

returns an **empty `List`** per contract—never `null` and never throwing.

### 44.1. No Paid Orders Also Yields an Empty Report

A list holding only `DRAFT` or `CANCELLED` orders produces an empty report too, signaling **reporting succeeded with zero qualifying sales**. If callers must distinguish "no orders existed" from "no paid orders existed," add explicit metadata rather than overloading an empty summary list.

### 44.2. Empty Collector Requires No Merging

When zero facts arrive, `Collectors.toMap` returns an empty `Map`, and `sortedReport` maps it cleanly to an empty `List` without needing scattered `if (orders.isEmpty())` guards.

## 45. Testing Orders with Zero Lines

```java
var order =
    new ReadableSalesPipelineDemo.Order(
        "O-EMPTY",
        ReadableSalesPipelineDemo.Status.PAID,
        List.of()
    );
```

`factsFrom(order)` emits an empty `Stream`; `flatMap` contributes zero `SaleFact`s without fabricating fake rows, matching the demo's *empty line list permitted* model.

### 45.1. Real Domains May Forbid Empty Orders

If production rules require every `PAID` order to carry at least one line, enforce that invariant in constructors or state transitions. Our sample allows empty lists solely to demonstrate clean `flatMap` identity behavior—do not mistake it for universal commercial policy.

## 46. Metadata and Tracing: Debugging Pipelines Without Breaking Purity

To inspect counts between stages, write explicit checks on snapshots or structured boundary logs instead of smuggling audit writes into `map`.

In tests:

```java
List<Order> paid = orders.stream()
    .filter(Order::isPaid)
    .toList();

List<SaleFact> facts = paid.stream()
    .flatMap(
        ReadableSalesPipelineDemo::factsFrom
    )
    .toList();

assertEquals(2, paid.size());
assertEquals(4, facts.size());
```

### 46.1. Diagnostic Code vs. Production Pipeline

Materializing intermediate Lists eases inspection at the expense of memory. Production code can fuse stages when intermediate snapshots aren't needed, backed by equivalence tests across both forms.

### 46.2. Why Never Rely on `peek` Always Running?

`peek` is an intermediate operation that Stream optimizers may elide when terminals need no element payloads; `peek` is never meant for required auditing. Use it strictly for temporary debugging with full awareness of laziness.

## 47. Isolating Bugs by Inspecting Stage Boundaries

If the final report mismatches expectations:

1. Check filtered paid-order count (expected 2).
2. Check flattened `SaleFact` count (expected 4).
3. Check individual `SaleFact` revenues (2000, 3000, 1000, 1500).
4. Check aggregated SKU totals map (`A-1=3000, B-2=3000, C-3=1500`).
5. Check final sort order (`A-1, B-2, C-3`).

Explicit stage boundaries let you **pinpoint defects locally** rather than guessing mutable variable state inside a long loop.

### 47.1. Never Log Sensitive Payloads

When pipelines process user PII, tokens, or confidential pricing, diagnostics must obey logging and redaction policies. Checking stage shapes and counts debugs structure safely without dumping raw sensitive fields.

## 48. Reading Multi-Level Nested Pipelines

Suppose each `Order` holds `Line`s, and each `Line` holds a tag list. Collecting unique sorted tags across all `PAID` lines:

```java
List<String> tags = orders.stream()
    .filter(Order::isPaid)
    .flatMap(order -> order.lines().stream())
    .flatMap(line -> line.tags().stream())
    .map(String::strip)
    .filter(s -> !s.isEmpty())
    .distinct()
    .sorted()
    .toList();
```

This is a **conceptual example** assuming a `Line` variant with `tags()`; do not copy-paste it verbatim into `ReadableSalesPipelineDemo` without defining that component.

### 48.1. How to Read It Step by Step

```text
List<Order>
→ Stream<Order>
→ paid Orders
→ Stream<Line>
→ Stream<Tag>
→ normalized Tags
→ nonblank Tags
→ unique Tags
→ sorted Tags
→ List<Tag>
```

### 48.2. Each `flatMap` Collapses One Grouping Level

After `flatMap(order -> order.lines().stream())`, the parent order association disappears unless carried into each item. If reporting requires "tags per order," preserve groups or attach `orderId` inside an intermediate record.

### 48.3. Never Use `distinct` Before Frequency Counting

If the goal is **counting how often each tag appears**, `distinct` erases multiplicity prior to counting. Group and count instead.

## 49. JUnit 5: Verifying End-to-End Business Pipelines

Place these tests in `ReadableSalesPipelineDemoTest.java` inside your **standalone Java 17 practice project** alongside `ReadableSalesPipelineDemo`, with JUnit Jupiter 5 configured.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;

class ReadableSalesPipelineDemoTest {

    @Test
    void reportMatchesHandCalculatedOracle() {
        List<ReadableSalesPipelineDemo.SalesSummary>
            result = ReadableSalesPipelineDemo.report(
                ReadableSalesPipelineDemo.sampleOrders()
            );

        assertEquals(
            List.of(
                new ReadableSalesPipelineDemo.SalesSummary(
                    "A-1", 3L, 3_000L
                ),
                new ReadableSalesPipelineDemo.SalesSummary(
                    "B-2", 1L, 3_000L
                ),
                new ReadableSalesPipelineDemo.SalesSummary(
                    "C-3", 3L, 1_500L
                )
            ),
            result
        );
    }

    @Test
    void onlyPaidOrdersContributeFacts() {
        List<ReadableSalesPipelineDemo.SaleFact>
            facts =
                ReadableSalesPipelineDemo
                    .paidSalesFacts(
                        ReadableSalesPipelineDemo
                            .sampleOrders()
                    )
                    .toList();

        assertEquals(4, facts.size());

        assertTrue(
            facts.stream().allMatch(
                fact -> !"O-2".equals(
                    fact.orderId()
                )
            )
        );

        assertEquals(
            List.of(
                "O-1",
                "O-1",
                "O-3",
                "O-3"
            ),
            facts.stream()
                .map(
                    ReadableSalesPipelineDemo
                        .SaleFact::orderId
                )
                .toList()
        );
    }

    @Test
    void amountIsComputedPerLine() {
        var order =
            new ReadableSalesPipelineDemo.Order(
                "TEST",
                ReadableSalesPipelineDemo.Status.PAID,
                List.of(
                    new ReadableSalesPipelineDemo.Line(
                        "SKU-A", 3, 250L
                    )
                )
            );

        var facts =
            ReadableSalesPipelineDemo
                .factsFrom(order)
                .toList();

        assertEquals(1, facts.size());
        assertEquals("TEST", facts.get(0).orderId());
        assertEquals("SKU-A", facts.get(0).sku());
        assertEquals(3L, facts.get(0).quantity());
        assertEquals(
            750L,
            facts.get(0).revenueCents()
        );
    }

    @Test
    void repeatedSkuAddsRevenueInsteadOfDeduping() {
        List<ReadableSalesPipelineDemo.SaleFact>
            facts = List.of(
                new ReadableSalesPipelineDemo.SaleFact(
                    "O1", "SKU-A", 1, 1_000L
                ),
                new ReadableSalesPipelineDemo.SaleFact(
                    "O2", "SKU-A", 2, 2_000L
                )
            );

        var totals =
            ReadableSalesPipelineDemo.totalsBySku(
                facts.stream()
            );

        assertEquals(1, totals.size());

        assertEquals(
            new ReadableSalesPipelineDemo.SkuTotal(
                3L, 3_000L
            ),
            totals.get("SKU-A")
        );
    }

    @Test
    void reportSortsByRevenueThenSku() {
        Map<String, ReadableSalesPipelineDemo.SkuTotal>
            totals = Map.of(
                "B-2",
                new ReadableSalesPipelineDemo.SkuTotal(
                    1L, 3_000L
                ),
                "C-3",
                new ReadableSalesPipelineDemo.SkuTotal(
                    3L, 1_500L
                ),
                "A-1",
                new ReadableSalesPipelineDemo.SkuTotal(
                    3L, 3_000L
                )
            );

        var sorted =
            ReadableSalesPipelineDemo.sortedReport(
                totals
            );

        assertEquals(
            List.of("A-1", "B-2", "C-3"),
            sorted.stream()
                .map(
                    ReadableSalesPipelineDemo
                        .SalesSummary::sku
                )
                .toList()
        );
    }

    @Test
    void emptyInputGivesEmptyReport() {
        assertTrue(
            ReadableSalesPipelineDemo.report(
                List.of()
            ).isEmpty()
        );
    }

    @Test
    void noPaidOrdersGivesEmptyReport() {
        var draft =
            new ReadableSalesPipelineDemo.Order(
                "D",
                ReadableSalesPipelineDemo.Status.DRAFT,
                List.of(
                    new ReadableSalesPipelineDemo.Line(
                        "A-1", 1, 100L
                    )
                )
            );

        var cancelled =
            new ReadableSalesPipelineDemo.Order(
                "C",
                ReadableSalesPipelineDemo.Status.CANCELLED,
                List.of(
                    new ReadableSalesPipelineDemo.Line(
                        "B-2", 1, 100L
                    )
                )
            );

        assertTrue(
            ReadableSalesPipelineDemo.report(
                List.of(draft, cancelled)
            ).isEmpty()
        );
    }

    @Test
    void paidOrderWithoutLinesAddsNothing() {
        var empty =
            new ReadableSalesPipelineDemo.Order(
                "O-EMPTY",
                ReadableSalesPipelineDemo.Status.PAID,
                List.of()
            );

        assertTrue(
            ReadableSalesPipelineDemo.report(
                List.of(empty)
            ).isEmpty()
        );
    }

    @Test
    void outputListIsUnmodifiable() {
        var output =
            ReadableSalesPipelineDemo.report(
                ReadableSalesPipelineDemo.sampleOrders()
            );

        assertThrows(
            UnsupportedOperationException.class,
            () -> output.add(
                new ReadableSalesPipelineDemo.SalesSummary(
                    "D-4", 0L, 0L
                )
            )
        );
    }
}
```

### 49.1. Why Compare Against a Hand-Worked Oracle?

If one implementation wrongly sums unit prices without multiplying by quantity, a refactored version replicating the same bug would match it. An independent oracle (`A-1=3000`, `B-2=3000`, `C-3=1500`) catches the flaw immediately.

### 49.2. Why Test Both `DRAFT` and Line-Empty `PAID` Orders?

They verify two distinct causes for emitting **zero `SaleFact`s**:

- `DRAFT` orders are dropped by `filter`.
- `PAID` orders with empty `List<Line>` emit nothing in `flatMap`.

Both yield an empty report for different stage-specific reasons.

## 50. JUnit 5: Invariants, Snapshots, and Overflow

Continuing inside `ReadableSalesPipelineDemoTest`:

```java
@Test
void invalidLineCannotBeConstructed() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new ReadableSalesPipelineDemo.Line(
            "a_lower", 1, 100L
        )
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> new ReadableSalesPipelineDemo.Line(
            "A-1", 0, 100L
        )
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> new ReadableSalesPipelineDemo.Line(
            "A-1", 1, -1L
        )
    );
}

@Test
void orderSnapshotsOriginalLinesList() {
    var source = new ArrayList<
        ReadableSalesPipelineDemo.Line
    >();

    source.add(
        new ReadableSalesPipelineDemo.Line(
            "A-1", 1, 100L
        )
    );

    var order =
        new ReadableSalesPipelineDemo.Order(
            "O-1",
            ReadableSalesPipelineDemo.Status.PAID,
            source
        );

    source.clear();

    assertEquals(1, order.lines().size());

    assertThrows(
        UnsupportedOperationException.class,
        () -> order.lines().clear()
    );
}

@Test
void multiplicationOverflowIsDetected() {
    var order =
        new ReadableSalesPipelineDemo.Order(
            "O-LARGE",
            ReadableSalesPipelineDemo.Status.PAID,
            List.of(
                new ReadableSalesPipelineDemo.Line(
                    "BIG", 2, Long.MAX_VALUE
                )
            )
        );

    assertThrows(
        ArithmeticException.class,
        () -> ReadableSalesPipelineDemo.report(
            List.of(order)
        )
    );
}

@Test
void aggregationOverflowIsDetectedSeparately() {
    var order =
        new ReadableSalesPipelineDemo.Order(
            "O-LARGE",
            ReadableSalesPipelineDemo.Status.PAID,
            List.of(
                new ReadableSalesPipelineDemo.Line(
                    "BIG", 1, Long.MAX_VALUE
                ),
                new ReadableSalesPipelineDemo.Line(
                    "BIG", 1, 1L
                )
            )
        );

    assertThrows(
        ArithmeticException.class,
        () -> ReadableSalesPipelineDemo.report(
            List.of(order)
        )
    );
}

@Test
void zeroPriceIsValidAndAddsZeroRevenue() {
    var free =
        new ReadableSalesPipelineDemo.Order(
            "O-FREE",
            ReadableSalesPipelineDemo.Status.PAID,
            List.of(
                new ReadableSalesPipelineDemo.Line(
                    "FREE", 2, 0L
                )
            )
        );

    assertEquals(
        List.of(
            new ReadableSalesPipelineDemo.SalesSummary(
                "FREE", 2L, 0L
            )
        ),
        ReadableSalesPipelineDemo.report(
            List.of(free)
        )
    );
}
```

### 50.1. Multiplication and Addition Fail Independently

The two overflow tests target different stages:

- `Long.MAX_VALUE × 2` overflows during `SaleFact` creation.
- Two valid single lines summing `Long.MAX_VALUE + 1` overflow during SKU aggregation.

Testing both ensures guarding one spot doesn't leave the other unprotected.

### 50.2. Zero Price Is Valid Data

Promotional free items legitimately carry unit price 0—distinct from "price missing" or "price unknown." The model preserves that distinction accurately.

## 51. Law-Based Testing: Partitioning and Combining Input Lists

A useful algebraic property when inputs stay within non-overflow bounds:

```text
totals(paidFacts(xs ++ ys))
    =
mergeTotals(
    totals(paidFacts(xs)),
    totals(paidFacts(ys))
)
```

where `++` concatenates two `Order` lists and `mergeTotals` merges `SkuTotal` entries per SKU via `plus`.

### 51.1. Why Is This Law Useful?

If a pipeline mistakenly drops duplicate `SaleFact`s, loses order IDs, or misgroups SKUs, splitting the input list at arbitrary points and merging partial maps exposes discrepancies immediately.

### 51.2. Testing Across All Split Points

```java
@Test
void splittingOrdersAndMergingTotalsPreservesResult() {
    List<ReadableSalesPipelineDemo.Order>
        orders =
            ReadableSalesPipelineDemo.sampleOrders();

    Map<String, ReadableSalesPipelineDemo.SkuTotal>
        entire = ReadableSalesPipelineDemo.totalsBySku(
            ReadableSalesPipelineDemo.paidSalesFacts(
                orders
            )
        );

    for (int split = 0;
         split <= orders.size();
         split++) {

        var left = orders.subList(0, split);
        var right =
            orders.subList(split, orders.size());

        Map<String, ReadableSalesPipelineDemo.SkuTotal>
            combined = new HashMap<>(
                ReadableSalesPipelineDemo.totalsBySku(
                    ReadableSalesPipelineDemo
                        .paidSalesFacts(left)
                )
            );

        var rightTotals =
            ReadableSalesPipelineDemo.totalsBySku(
                ReadableSalesPipelineDemo
                    .paidSalesFacts(right)
            );

        rightTotals.forEach((sku, value) ->
            combined.merge(
                sku,
                value,
                ReadableSalesPipelineDemo.SkuTotal::plus
            )
        );

        assertEquals(entire, combined);
    }
}
```

### 51.3. Why Not Concatenate Unsorted Summary Lists Directly?

Concatenating summary lists from two halves can leave **two separate rows sharing the same SKU** instead of one summed aggregate. The algebraic law holds at the aggregated `Map` layer prior to sorting, not over raw summary list concatenation.

### 51.4. Preconditions for the Property

Quantities and prices in test inputs must avoid overflow, because `Math.addExact` prevents wrap-around equality beyond `long`. Stateful transaction effects likewise forbid arbitrary splitting/re-running.

## 52. Identity and Composition Laws for `map` Stages

Two classic Functor laws:

```text
map(identity, xs) = xs

map(g, map(f, xs))
    =
map(g ∘ f, xs)
```

apply to `List<Order>` or `List<SaleFact>` when mappers are pure and non-throwing.

### 52.1. Identity Test

```java
@Test
void mappingIdentityKeepsFacts() {
    List<ReadableSalesPipelineDemo.SaleFact>
        facts =
            ReadableSalesPipelineDemo
                .paidSalesFacts(
                    ReadableSalesPipelineDemo
                        .sampleOrders()
                )
                .toList();

    assertEquals(
        facts,
        facts.stream()
            .map(Function.identity())
            .toList()
    );
}
```

### 52.2. Composition Test

```java
@Test
void mappingCompositionKeepsOutput() {
    var facts =
        ReadableSalesPipelineDemo
            .paidSalesFacts(
                ReadableSalesPipelineDemo
                    .sampleOrders()
            )
            .toList();

    Function<
        ReadableSalesPipelineDemo.SaleFact,
        String
    > sku =
        ReadableSalesPipelineDemo.SaleFact::sku;

    Function<String, Integer> length =
        String::length;

    var twoMaps = facts.stream()
        .map(sku)
        .map(length)
        .toList();

    var combined = facts.stream()
        .map(sku.andThen(length))
        .toList();

    assertEquals(twoMaps, combined);
}
```

### 52.3. Do Not Abuse Composition Laws to Swap `filter` and `map`

Functor composition governs **consecutive `map`s** under purity preconditions. It never implies `filter(p).map(f)` equals `map(f).filter(p)`—often types don't even match once `f` transforms `A` to `B`.

## 53. Property-Based Testing: Domain-Valid Generators

A valid `Order` generator should enforce:

- Non-blank IDs.
- Non-null valid `Status` enum constants.
- Non-null `lines` lists with no null elements.
- Every SKU matching `[A-Z0-9-]{1,20}`.
- Positive quantities and non-negative unit prices.
- When testing **happy-path invariants**, bounds preventing arithmetic overflow.

Test invalid constructor arguments and overflowing inputs in dedicated negative suites.

### 53.1. Invariants to Assert

```text
For every valid paid Order:
    fact count = its line count

For non-paid Order:
    fact count in paidSalesFacts = 0

For any accepted batch without overflow:
    sum(summary.quantity)
        =
    sum(quantity across lines of paid orders)

For each sku:
    summary.revenue
        =
    sum(line.unitPriceCents × line.quantity
        across paid lines with that sku)

For every report:
    results ordered by revenue descending,
    then SKU ascending

For empty input:
    report = []
```

### 53.2. Additional Metamorphic Tests

- Permuting input `Order`s: final **sorted revenue/SKU report** stays identical by value whenever exact sums don't overflow.
- Inserting a `DRAFT` order: report remains unchanged.
- Inserting a `PAID` order with a zero-price line: SKU quantity increases while revenue stays unchanged.
- Splitting one quantity-2 line into two quantity-1 lines at equal unit price: aggregate preserves both quantity and revenue when overflow-free.
- Duplicating a `PAID` order: revenue doubles faithfully—**must never auto-deduplicate**.

### 53.3. Watch Out When Shuffling Overflowing Inputs

If inputs contain overflowing math, permuting order changes **which element throws first** and alters side-effect traces if impure. Success invariants hold strictly within valid, overflow-free, pure domains over stable data.

## 54. Parallel vs. Sequential: Associativity in Aggregation

`SkuTotal.plus` adds two non-negative `long`s using `Math.addExact`, returning a fresh object. Provided totals stay within `long` bounds and inputs remain non-negative, exact addition satisfies associativity across valid groupings:

```text
(a + b) + c = a + (b + c)
```

allowing collectors to merge partial results safely.

### 54.1. Partition-Independence Test

```java
@Test
void aggregationAgreesForParallelAndSequentialFacts() {
    var orders =
        ReadableSalesPipelineDemo.sampleOrders();

    var sequential =
        ReadableSalesPipelineDemo.sortedReport(
            ReadableSalesPipelineDemo.totalsBySku(
                ReadableSalesPipelineDemo
                    .paidSalesFacts(orders)
            )
        );

    var parallel =
        ReadableSalesPipelineDemo.sortedReport(
            ReadableSalesPipelineDemo.totalsBySku(
                ReadableSalesPipelineDemo
                    .paidSalesFacts(orders)
                    .parallel()
            )
        );

    assertEquals(sequential, parallel);
}
```

### 54.2. Do Not Equate Correctness with Speedup

Parallel `Map` collectors incur merging overhead across worker maps; on small order batches, parallel streams typically run slower. Also note `LinkedHashMap` itself is not thread-safe for arbitrary direct mutation—Collectors maintain private per-worker accumulators and merge safely per contract, completely unlike sharing one mutable Map across threads.

### 54.3. Do Not Generalize This Directly to Floating Point

`double` rounding varies with grouping order. Switching `SkuTotal` to unrounded `double` could cause parallel and sequential runs to disagree slightly. For money, pick exact representations and explicit rounding policies.

## 55. Counterexample: Short Yet Unreadable Pipeline

```java
var r = source.stream()
    .filter(x -> x.a() != null && x.b() != 2)
    .flatMap(x -> x.list().stream())
    .map(x -> x.c() * x.d())
    .filter(x -> x >= 0)
    .collect(Collectors.groupingBy(
        x -> x % 5,
        Collectors.summingLong(x -> x)
    ));
```

Flaws:

- `a`, `b`, `c`, `d` carry zero domain meaning.
- Context from `source` vanishes after `flatMap`.
- Multiplication can silently overflow.
- `filter(x -> x >= 0)` can mask negative-wrapped overflows!
- Grouping key `x % 5` lacks a domain name.
- `summingLong` can silently overflow.
- `var r` hides output structure and meaning.
- Null handling policy (skip vs. error) is unclear.

### 55.1. Redesigning Layer by Layer

Before touching syntax, define the contracts:

```text
InputRecord
   │ select eligible records
   ▼
EligibleRecord
   │ flatten details with parent ID
   ▼
DetailFact
   │ calculate exact amount
   ▼
Result<AmountFact,ArithmeticError>
   │ aggregate by named key
   ▼
Report
```

Then name helpers after domain concepts, state error policies, and write tests against hand-computed oracles. **Readability flows from sound modeling**, not merely wrapping dots onto new lines.

## 56. Guidelines for Naming Steps and Variables

### 56.1. Name by Intent

Clear names:

```text
paidOrders
salesFacts
totalsBySku
sortedSummary
report
```

Weak names:

```text
temp
list2
result2
map1
f
r
```

Inside a tiny one-line lambda, `x` can work fine; across multi-stage business logic, `order`, `line`, and `fact` make code far clearer.

### 56.2. Use Method References When They Reduce Noise

```java
.filter(Order::isPaid)
```

reads far cleaner than repeating a trivial lambda. Likewise:

```java
.flatMap(
    ReadableSalesPipelineDemo::factsFrom
)
```

works cleanly when `factsFrom` is descriptive and side-effect-free. Method references are means to clarity, not ends in themselves.

### 56.3. Name Complex Comparators

```java
Comparator<SalesSummary> byRevenueThenSku =
    Comparator
        .comparingLong(
            SalesSummary::revenueCents
        )
        .reversed()
        .thenComparing(
            SalesSummary::sku
        );
```

Writing `.sorted(byRevenueThenSku)` communicates intent cleanly when sort logic has multiple tiers.

## 57. When to Factor a Pipeline into Multiple Methods?

A strong heuristic is **whether each stage can be checked cleanly with its own input/output table**.

```text
factsFrom:
    Order → Stream<SaleFact>

paidSalesFacts:
    List<Order> → Stream<SaleFact>

totalsBySku:
    Stream<SaleFact> → Map<Sku,SkuTotal>

sortedReport:
    Map<Sku,SkuTotal> → List<SalesSummary>
```

### 57.1. Never Store a `Stream` in a Long-Lived Field

`Stream`s are single-use and may bind I/O handles. Storing one in a service field leads to confusing lifecycle bugs and `stream has already been operated upon or closed` errors. Store immutable collection values—or `Supplier<Stream<T>>` with explicit lifecycle rules when lazy re-creation is needed.

### 57.2. Watch Resource Lifecycles in Stream-Returning Helpers

A helper opening `Files.lines` and returning the `Stream` must state closing responsibilities explicitly—never open inside `try-with-resources` and return an already-closed `Stream`. In-memory collections avoid this hazard.

### 57.3. Intermediate Materialization Has Cost Yet Sometimes Helps

Materializing `List<SaleFact>` as a debug/test boundary costs \(O(n)\) memory. When \(n\) is large and intermediate reuse isn't needed, feeding the `Stream` straight into a collector makes sense. Decide based on scale, latency, readability, and testing needs.

## 58. Common Mistakes When Composing Transformations

### 58.1. Putting `filter` and `map` in the Wrong Order

Evaluating a predicate expecting trimmed text against raw input lets whitespace-only strings slip through.

### 58.2. Using `map` Instead of `flatMap`

Leaves `Stream<List<Line>>` instead of `Stream<Line>`, pushing callers to the wrong nesting level.

### 58.3. Losing Parent IDs After `flatMap`

Unwrapping `Order` into `Line` loses `orderId` unless `Line` carries it; copy needed metadata while projecting inside `Order`.

### 58.4. Calling `distinct` on Lines That Must All Sum

Repeated SKUs represent distinct sales; deduplicating drops revenue.

### 58.5. Summing Unit Prices Instead of Extended Revenue

`summingLong(Line::unitPriceCents)` breaks whenever quantity \(\neq 1\).

### 58.6. Omitting Tie-Breakers in `sorted`

Equal revenues yield nondeterministic SKU ordering across runs.

### 58.7. Using Two-Arg `Collectors.toMap` on Valid Duplicate Keys

Throws on repeated keys; specify a merge policy whenever duplicates are valid.

### 58.8. Summing Money Without Overflow Checks

Silent `long` wrap-around flips totals negative and corrupts sorting.

### 58.9. Equating Pipelines with Purity

Mappers touching DBs, clocks, or global state stay impure regardless of Stream syntax.

### 58.10. Auditing Inside `peek` or `map`

Intermediate calls can be skipped by short-circuiting or sizing optimizations; move audits to dedicated effect boundaries.

### 58.11. Writing into a Shared `ArrayList` in Parallel

Causes race conditions and lost items; stick to stateless mappers and proper collectors.

### 58.12. Assuming Ordered Parallel Output Means Ordered Callback Calls

Ordered output does not synchronize callback execution order across worker threads.

### 58.13. Returning `null` from a Mapper Expecting Auto-Drop

`map` preserves nulls; throw/error on invalid data or filter explicitly per policy.

### 58.14. Catching Exceptions into Sentinel Values

Turning overflow into `-1` or `0` corrupts aggregates; surface typed failures per policy.

### 58.15. Over-Materializing Temporary Lists

Unnecessary intermediate `.toList()` calls bloat heap and GC without improving clarity; split named Stream helpers when appropriate.

### 58.16. Reusing Consumed Streams

Streams are single-use; open fresh Streams or retain materialized `List`s.

### 58.17. Failing to Close Resource-Backed Streams

Always wrap `Files.lines` in `try-with-resources`; terminal operations do not auto-close I/O handles in all cases.

### 58.18. Using `var` Where Important Types Disappear

`var totals` works fine on obvious lines, yet explicit `Map<String,SkuTotal>` helps readers track complex aggregation boundaries.

### 58.19. Changing Output Mutability During Refactoring Without Checking

An old loop returned a mutable `ArrayList`; Stream `.toList()` returns unmodifiable. If callers mutate the result, refactoring breaks compatibility.

### 58.20. Misusing Associativity to Swap Order

Associativity allows re-grouping, never reversing `f` then `g` into `g` then `f` or swapping `filter` and `map` blindly.

## 59. Seven-Question Pipeline Review Process

1. **What is the input?** Types, valid domain, null policy, snapshot safety.
2. **What does each stage do?** Select, transform, flatten, aggregate, sort, or perform effects?
3. **What are the types after every stage?** Any lost metadata or wrong flattening level?
4. **Does order matter?** Encounter order, sort comparator, tie-breakers.
5. **Where do errors go?** Exceptions, `Result`, `Validation`, audited skip, or fail-fast.
6. **Where do side effects live?** Functional core vs. imperative shell, transactions, idempotency.
7. **What proves correctness?** Hand-worked oracle, JUnit stage tests, algebraic/property tests, and benchmarks if needed.

### 59.1. Quick Review Table for the Case Study

| Stage | Contract | Key Test |
| --- | --- | --- |
| `filter` | Paid orders only | `DRAFT`/`CANCELLED` excluded |
| `flatMap` | One `SaleFact` per line of paid orders | Fact count and `orderId` kept |
| `map fact` | Revenue = price × quantity | `2500×3=7500`, overflow caught |
| `collect` | Sum all lines per SKU | Duplicates kept, quantities, overflow |
| `sorted` | Revenue desc, SKU asc | Tie-break on equal revenue |
| `toList` | Unmodifiable `List` | Mutation throws |
| `report` | Accurate output over entire input | Independent oracle + empty cases |

### 59.2. Every Stage Has Its Own Failure Mode

Name failure modes in docs and tests rather than merely checking "pipeline broken." `onlyPaidOrdersContributeFacts` pins the filter boundary; `aggregationOverflowIsDetected` pins collector addition.

## 60. Practice Exercises — Easy to Advanced

### Exercise 1 — Three-Stage Pipeline

Given `List.of(" Lan ", " ", "Minh")`, write `map(strip) → filter(nonblank) → map(uppercase) → toList`. State the output and types after every step.

### Exercise 2 — Swapping Steps to Find a Counterexample

Place `filter(nonempty)` before `map(strip)` and compare against proper order on `"   "`. Explain the difference.

### Exercise 3 — `map` vs. `filter`

Given `[1,2,3,4]`, produce a `List` of even numbers multiplied by ten. Identify which stage reduces cardinality.

### Exercise 4 — `map` vs. `flatMap`

Given `List<Order>` with nested lines, use `map` to produce `List<List<Line>>`, then `flatMap` to produce `List<Line>`.

### Exercise 5 — Preserving Parent IDs

Construct `record Fact(orderId,sku)` when flattening `Order`s, and write a test asserting each `Fact` preserves its source order ID.

### Exercise 6 — Paid Orders Only

Write `Order::isPaid`, filter orders, and assert `DRAFT` and `CANCELLED` emit zero `Fact`s.

### Exercise 7 — Zero Lines

Given a `PAID` `Order` with an empty line list, count emitted `Fact`s and explain why `flatMap` emits zero items.

### Exercise 8 — Duplicate SKUs

Given two lines sharing a SKU across two orders, compute exact totals without calling `distinct`.

### Exercise 9 — Comparator Tie-Breaker

Create three `SalesSummary` objects with two sharing revenue; sort revenue descending then SKU ascending and verify exact order.

### Exercise 10 — `limit` and `sorted`

Given `[5,1,4,2,3]`, compare outputs of `limit(3).sorted()` vs. `sorted().limit(3)`.

### Exercise 11 — `Collectors.toMap` on Duplicate Keys

Run two-argument `toMap` on two `Line`s sharing a SKU to observe the duplicate-key exception, then supply a valid merge function.

### Exercise 12 — `groupingBy`

Group `List<SaleFact>` into `Map<Sku,List<SaleFact>>` and write a helper computing each group's `SkuTotal`.

### Exercise 13 — `Math.multiplyExact`

Use quantity `2` and unit price `Long.MAX_VALUE`. Write a test expecting `ArithmeticException` and pinpoint where it throws.

### Exercise 14 — `Math.addExact`

Use two `SaleFact`s for the same SKU with revenues `Long.MAX_VALUE` and `1`. Write an overflow test targeting aggregation.

### Exercise 15 — Zero Revenue

Add a line with price `0`, quantity `2`, and verify the SKU appears with `quantity=2, revenue=0`.

### Exercise 16 — Empty Input

Pass an empty `List<Order>` and assert an empty non-null report without adding special-case branches per stage.

### Exercise 17 — Functor Identity Law

On an immutable `List<SaleFact>`, verify `map(Function.identity())` equals the input list by value.

### Exercise 18 — Functor Composition Law

Given `f:SaleFact→String` extracting SKU and `g:String→Integer` returning length, compare two chained `map`s against single `map(f.andThen(g))`.

### Exercise 19 — Partition Law

Split `List<Order>` at every possible index, merge half totals with `SkuTotal.plus`, and compare against full-list totals.

### Exercise 20 — Adding a `DRAFT` Order

Insert a huge yet valid `DRAFT` order. Verify via a metamorphic test that the final report stays unchanged.

### Exercise 21 — Permuting Order Sequence

Shuffle input `Order`s and explain why the final sorted report remains value-equal when sums do not overflow.

### Exercise 22 — Lost Metadata

Write a `flatMap` losing `orderId`, then fix it by building `SaleFact` inside each `Order`; compare debugging traceability.

### Exercise 23 — `Result` per Row

Adapt `factsFrom` to return `List<Result<SaleFact,AmountError>>` when `quantity × price` can overflow, preserving row positions.

### Exercise 24 — Fail-Fast Whole Batch

Design a `sequence` helper converting `List<Result<SaleFact,E>>` to `Result<List<SaleFact>,E>`, ensuring any invalid row blocks a successful report.

### Exercise 25 — Accumulated Validation

Validate SKU, quantity, and unit price independently using an error-accumulating `Validation` type reporting all field errors; compare against fail-fast `Result`.

### Exercise 26 — Resource Scope

Read a CSV file via `Files.lines` inside `try-with-resources`, strip lines, skip blank lines, and parse into DTOs. Identify which layer owns I/O.

### Exercise 27 — Single-Use Stream

Consume a `Stream` with `toList()`, then explain why calling `count()` on the same `Stream` fails.

### Exercise 28 — Parallel Map

Transform values with a pure mapper sequentially and in parallel, asserting equality. Explain why incrementing a shared counter inside the mapper to assign indices breaks.

### Exercise 29 — Named Debugging Boundaries

Split a ten-step nested-lambda pipeline into `extractFacts`, `aggregate`, and `renderReport`, inspecting stage types across each boundary.

### Exercise 30 — Refactoring Legacy Loops

Take a legacy loop mixing filtering, multiplying, grouping, and sorting. Write characterization tests covering empty inputs, duplicates, overflow, ordering, and output mutability prior to refactoring.

### Exercise 31 — Benchmarking

Using realistic large inputs, benchmark a `for`-loop against a `Stream` pipeline—verifying identical outputs, proper JIT warmup, result consumption, CPU, allocations, and GC.

### Exercise 32 — Architecture Design

Design an end-to-end flow receiving raw events from an adapter, validating domain objects, computing pure reports, and publishing in the shell—diagramming data types, typed errors, effect boundaries, and transactions.

## 61. Self-Assessment Questions

1. What is a pipeline in terms of functions and data?
2. Why is a readable pipeline more than chaining method calls?
3. How do `filter`, `flatMap`, `map`, and `collect` serve distinct roles?
4. Why document data types after every stage?
5. How does `map` affect cardinality on a fully consumed `List`?
6. How does `filter` affect cardinality?
7. How many outputs can `flatMap` emit per input element?
8. What metadata risks getting lost when flattening `Order` into `Line`?
9. How do you preserve `orderId` inside `SaleFact`?
10. Is `distinct` suitable when aggregating revenue by SKU?
11. When does `sorted` require a comparator and tie-breaker?
12. How does `sorted().limit(3)` differ from `limit(3).sorted()`?
13. Can changing transformation order alter results?
14. Does associativity permit reversing the order of `f` and `g`?
15. Is `Stream.map` intermediate or terminal?
16. Is `Stream.toList()` intermediate or terminal?
17. Why are Java Streams lazy?
18. Can a `Stream` be reused after a terminal operation?
19. Can you open a fresh `Stream` to rerun the pipeline?
20. Under what conditions can `count()` skip calling `map` callbacks?
21. Why shouldn't `peek` perform mandatory audits?
22. Where can short-circuiting terminals stop?
23. What identity and algebraic property does `reduce` need?
24. Is `double` addition strictly associative like mathematical real numbers?
25. How does `collect`'s role differ from `map`?
26. What output shape does `groupingBy` produce?
27. What does two-argument `Collectors.toMap` do on duplicate keys?
28. When is a merge function needed in `toMap`?
29. What does `LinkedHashMap` preserve, and what does it not replace?
30. In the case study, why is `SkuTotal.plus` a pure function?
31. Why keep Quantity and Revenue as separate fields?
32. How is `Line` revenue calculated?
33. Why use `Math.multiplyExact`?
34. Why is `Math.addExact` still required during aggregation?
35. In the example, do `DRAFT` orders contribute revenue?
36. How many facts does a `PAID` `Order` with an empty line list emit?
37. Should duplicate SKUs be deduplicated before summing?
38. When revenues tie, what breaks ties in the comparator?
39. Why not trust `HashMap` iteration order for reports?
40. How does naming `SaleFact` help compared to an anonymous tuple?
41. Why is `List.copyOf` useful in `Order`'s constructor?
42. Does `List.copyOf` make mutable elements deeply immutable?
43. Does `Stream.toList()` guarantee returning a mutable `ArrayList`?
44. When does materializing an intermediate `List` pay off?
45. When does intermediate materialization waste memory?
46. Is a mapper with side effects still pure?
47. Does capturing a mutable `List` keep a callback stable?
48. Why can't `parallelStream` safely append to a shared `ArrayList`?
49. Does ordered output mean callbacks execute in that exact order?
50. How must a `Files.lines` Stream's lifecycle be managed?
51. If a parser throws on invalid input, does `map` collect errors automatically?
52. How does `List<Result<Fact,E>>` differ from `Result<List<Fact>,E>`?
53. How does fail-fast differ from error accumulation?
54. Why shouldn't `filter` be used to sweep invalid data under the rug?
55. How does shuffling inputs form a metamorphic test?
56. State the Functor identity law.
57. State the Functor composition law.
58. What precondition is needed to apply these laws to Java `Optional` with nullable mappers?
59. Can you compare lambda instances via `equals` to prove algebraic laws?
60. Why is cross-checking two implementations insufficient if both share a flaw?
61. What should a hand-worked output oracle make explicit?
62. Why are tie-breaker tests essential on sorted reports?
63. Can refactoring a mutable `ArrayList` return into an unmodifiable `List` break caller contracts?
64. Why shouldn't you turn on `parallel` automatically just because a pipeline uses Streams?
65. When is an imperative loop clearer than a Stream?
66. When should you extract a named helper method instead of writing a dense lambda?
67. When does a helper returning a `Stream` introduce resource-lifecycle hazards?
68. What side-effect details must be preserved during refactoring?
69. Does a typed error replace database transactions?
70. What evidence is required before declaring a pipeline correct?

## 62. Checklist for Designing a Readable Processing Pipeline

| Question | Evidence / Action |
| --- | --- |
| Are input types clear? | `List<Order>`, invariants/adapter |
| What goal does the pipeline serve? | Revenue summary by SKU |
| Does each step own one concern? | Filter / flatMap / map / collect / sort |
| Are types after each step clear? | Order → Fact → Map → Summary |
| Does flattening drop metadata? | Copy `orderId` into `SaleFact` |
| Are valid duplicates preserved? | No `distinct` on `Line` |
| Are order statuses handled rightly? | Only `PAID` contributes |
| Are quantity and price validated? | Constructor invariants |
| Is overflow guarded? | `multiplyExact` + `addExact` |
| Is null policy explicit? | Checks at boundaries/constructors |
| Is grouping using the right key? | SKU, not order ID |
| Does merging obey the contract? | Immutable `SkuTotal.plus` |
| Is output order deterministic? | Revenue desc, SKU asc |
| Are raw DTOs separated from domain values? | Parse DTOs before core |
| Are side effects kept out of mappers? | Moved to shell |
| Are mutable inputs safely snapshotted? | Snapshots and clear ownership |
| Are Streams single-use? | Clear terminal & lifecycle |
| Are I/O handles managed? | `try-with-resources` |
| Is parallelism justified and safe? | Measured workload, stateless mappers |
| Can per-row errors be reported if needed? | `List<Result<...>>` |
| Can batch-wide errors abort cleanly? | `Result<List<...>>` / `Validation` |
| Are stages tested individually? | Tests for filter/fact/aggregate/sort |
| Is there a hand-worked oracle? | A-1=3000, B-2=3000, C-3=1500 |
| Are empty/boundary inputs tested? | `DRAFT` only, paid empty, overflow |
| Are algebraic laws tested? | Identity/composition/partitioning |
| Is output mutability tested? | `Stream.toList` unmodifiable |
| Are public contract shifts checked? | Compatibility/characterization tests |
| Are benchmarks grounded when needed? | JMH/profiler with valid oracles |
| Can a newcomer follow it easily? | Domain-meaningful names/helpers |

## 63. Summary: A Pipeline Is a Verifiable Data Story

Composing multiple transformations is **not** stuffing as many `.map`, `.filter`, and `.flatMap` calls into one expression as possible. The goal is telling a clear data story:

```text
INPUT
  │
  ├── select valid / relevant items
  │
  ▼
  extract useful facts
  │
  ▼
  transform each fact without side effects
  │
  ▼
  combine with explicit aggregation laws
  │
  ▼
  sort/present with a stable contract
  │
  ▼
OUTPUT
```

In Java 17:

- `filter` **selects** items matching a predicate.
- `map` **transforms** each item, preserving logical positions when fully materialized.
- `flatMap` **expands** groups and flattens one level, requiring care not to drop metadata.
- `collect`/`reduce` **combines** values under chosen rules; watch associativity, duplicates, and overflow.
- `sorted` **imposes order**, adding tie-breakers for deterministic outputs.
- `toList` **materializes** an unmodifiable list; Streams are **lazy and single-use**.
- `Optional`, `Result`, and `Validation` surface absent values and errors explicitly instead of hiding them in nulls or sentinel constants.
- Immutable values, pure functions, and clear helper names keep pipelines **stage-testable**, while I/O and transactions stay in the imperative shell.
- Memory, parallelism, and speed optimizations must rest on real workloads and measurements, **never assumed just because code looks functional**.

Functor identity/composition laws, data-partitioning laws, and independent oracle tests verify that refactorings preserve exact values—yet they never replace checking error policies, ordering, mutability, and side-effect boundaries.

**Closing question:** *"If a teammate opens this code, can they immediately identify what type the data has after each step, why that step exists, and what happens when data is empty, duplicated, invalid, or overflows?"* When the answer is yes—and backed by targeted tests—your pipeline achieves what matters most: **readable, explainable, and verifiable code**.
