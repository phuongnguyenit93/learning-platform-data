# Distinguishing One-to-One, One-to-Many, and Many-to-One Transformations

When transforming collections, we must know not only **how each element is computed**, but also **how many outputs a single input element can produce**, and **by what rules multiple elements are combined**. Three common shapes are:

- **One-to-one (1 → 1):** each input element produces **exactly one** output value. Typically `map`.
- **One-to-many (1 → 0..N):** each element can produce **zero, one, or many** output values. Typically `flatMap`; `filter` is the limiting case **1 → 0..1**.
- **Many-to-one (N → 1):** combines an entire collection or group of elements into **one aggregated value**. Typically `reduce`, sums, counts; `groupingBy` produces **one result per key**, not necessarily one for the whole source.

Confusing these three shapes leads to subtle bugs: using `map` and getting `List<List<T>>` instead of a flat list; using `distinct` to "aggregate" and losing quantities; using `toMap` with duplicate keys and no merge policy; summing via side-effecting callbacks; or assuming `groupingBy` yields a single scalar rather than a **table of groups**.

This lesson belongs to the **Collection Transformations** chapter of the **FUNCTIONAL_PROGRAMMING** module. We use the functional programming model—**pure functions**, immutable data, higher-order functions, and composition—to reason about **data shapes** before selecting APIs. Examples use Java 8, mainly `Stream.map`, `filter`, `flatMap`, `reduce`, and `Collectors`. A complete Java 8 program in Section 11 illustrates the pipeline **orders → order lines → revenue contributions → SKU aggregates → report**.

> **Key takeaway:** The labels 1–1, 1–N, and N–1 describe **the multiplicity of outputs per element or group**; they do not by themselves imply a function is bijective, data has no duplicates, computations are asynchronous, or side effects are absent.

## Learning Objectives

After this lesson, you can:

1. Classify transformations by **input/output element counts** and identify **0..1** and **0..N** ranges.
2. Distinguish `map` from `flatMap` and `filter` via **type signatures** and **collection shapes**.
3. Predict the cardinality and result type of a pipeline with or without a flattening step.
4. Explain `reduce`/`collect`/`groupingBy` as forms of **aggregation** and specify aggregation scope.
5. Handle duplicate keys when using `Collectors.toMap` according to explicit business policies.
6. Distinguish **line count**, **order count**, **units sold**, **distinct SKU count**, and **total revenue**.
7. Choose aggregations respecting **identity element** and **associativity** laws.
8. Keep transformation callbacks pure, avoiding state mutation and unintended order-dependent results.
9. Analyze empty inputs, null values, overflow, multiple groups, and invalid input data.
10. Compare loops, `Stream` pipelines, and aggregation approaches on **correctness**, **readability**, **memory**, and **complexity**.
11. Test results and cardinality invariants across a multi-stage pipeline.
12. Connect `map` to Functor, `flatMap` to contextual composition, and `reduce` to fold without equating every similarly named API.

## 1. Cardinality: How Many Outputs Can Arise

**Cardinality** here means element occurrence count, not the number of distinct values under `equals`. Suppose the input is a **`List`** with `n` elements. A transformation can:

- Produce **exactly one output per element**, yielding an output `List` of `n` elements.
- Keep or drop each element, giving `0` to `n` outputs.
- Expand each element into `k_i` elements, giving total output `k_1 + ... + k_n`, which may be greater than, equal to, or less than `n`.
- Combine all elements into one final value, including an identity element for empty sources if the contract allows.
- Group by key into `g` groups, with `0 <= g <= n` when each element has one non-null key and equal keys merge per contract.

### 1.1. Quick Comparison Table

| Shape | Example | Assumed Input | Output |
|---|---|---|---|
| 1 → 1 | `map(x -> x * 2)` | `[2, 3, 4]` | `[4, 6, 8]` |
| 1 → 0..1 | `filter(x -> x % 2 == 0)` | `[2, 3, 4]` | `[2, 4]` |
| 1 → 0..N | `flatMap(x -> Stream.of(x, -x))` | `[2, 3]` | `[2, -2, 3, -3]` |
| N → 1 | `reduce(0, Integer::sum)` | `[2, 3, 4]` | `9` |
| N → 0..1 | `reduce(Integer::sum)` | `[]` or `[2, 3]` | `Optional.empty()` or `Optional[5]` |
| N → G groups | `groupingBy(key)` | `[A, B, A]` | `{A: [...], B: [...]}` |
| N → K keys | `toMap(key, value, merge)` | `[A1, B1, A2]` | `{A: merged, B: ...}` |

**Note:** `Stream` is a **lazy** source/computation; the table shows results once the pipeline is **consumed** by a terminal operation. Structures shown in the table illustrate values, not an exact `toString` guarantee for every collection.

### 1.2. "One-to-One" Does Not Mean Every Output Is Distinct

In mathematics, a "one-to-one function" often means **injective**: distinct inputs must yield distinct outputs. In this lesson, "1 → 1" means **each input element produces one output**, distinct from injectivity.

```java
List<Integer> source = Arrays.asList(3, 4, 5);
List<Integer> mapped = source.stream()
        .map(x -> x % 2)
        .collect(Collectors.toList());
// mapped = [1, 0, 1] — three inputs, three outputs.
```

Both `3` and `5` produce `1`. `map` is still **1 → 1 in occurrence count**, even though `x -> x % 2` is **not injective**.

### 1.3. "Many-to-One" Differs from "One Output per Key"

Suppose four order lines have keys `A, B, A, C`:

```text
4 lines --groupingBy(SKU)-->  3 groups {A, B, C}
4 lines --sum(all amounts)--> 1 total revenue
```

`groupingBy` aggregates **multiple lines into each group**, yet the overall result is a **Map holding multiple groups**, not simply a single number. Always specify the scope of each N → 1 operation: **entire collection**, **per key**, or **per time window**.

### 1.4. Ordering and Duplicates Are Part of Cardinality

`List.of` does not exist in Java 8; use `Arrays.asList` or other constructors.

```java
List<String> input = Arrays.asList("A", "A", "B");

List<String> same = input.stream()
        .map(String::toLowerCase)
        .collect(Collectors.toList());
// ["a", "a", "b"]: still three occurrences.

List<String> unique = input.stream()
        .distinct()
        .collect(Collectors.toList());
// ["A", "B"]: only two distinct values.
```

`distinct` is not an aggregation by summing quantities. It **drops elements considered equal under `equals`/`hashCode`**. If the business needs occurrence counts, use a counting aggregation rather than simply removing duplicates.

## 2. Type Signatures Reveal Transformation Shape

Read transformations as type-level functions:

\[
f:A\rightarrow B
\]

\[
g:A\rightarrow \operatorname{List}(B)
\]

\[
r:\operatorname{List}(A)\rightarrow R
\]

With `f`, we can apply it per element: `map(f)`. With `g`, we can produce a nested list via `map(g)` or a flat stream via `flatMap`. With `r`, we need the **entire set** or a sequential fold/collector to produce `R`.

### 2.1. Shape 1 → 1

```text
List<A> = [a1, a2, a3]
             |   |   |
             f   f   f
             v   v   v
List<B> = [b1, b2, b3]
```

`Function<A, B>` in Java describes single-element behavior. Applying `map` to a three-element source yields **three outputs**, unless a terminal or execution path stops early or skips evaluating the mapper.

### 2.2. Shape 1 → Many

```text
Order O-01 --lines--> [A, B]
Order O-02 --lines--> [A, C]
Order O-03 --lines--> []

flatMap:
  [O-01, O-02, O-03] --> [A, B, A, C]
```

Each `Order` is one outer element. The callback opens a `Stream<Line>`; `flatMap` **concatenates substreams into one flat stream**. No extra lines are created for empty orders.

### 2.3. Shape Many → One Value

```text
[1000, 2000, 1500, 1500]
        | accumulate sum
        v
       6000
```

This is a **fold/reduction**: starting from an identity value and combining each element. If the combiner has side effects or lacks associativity, correctness under parallel execution can break.

### 2.4. Shape Many → One *per Key*

```text
[A:1000, B:2000, A:1500, C:1500]
                |
           group/merge
                |
                v
{A:2500, B:2000, C:1500}
```

A `Map` has **three entries** representing **three SKU groups**. At the Java level it is **one `Map` object**, yet do not conclude from that alone that you have a single scalar aggregate. In reporting, distinguish "number of returned objects" from "number of groups or inner elements."

## 3. One-to-One with `map`: Transforming Elements While Keeping Count

`map` runs `A → B` on consumed elements:

```java
List<String> rawCodes = Arrays.asList(
        " ab-1 ", "xy-2", " ab-1 ");

List<String> normalized = rawCodes.stream()
        .map(String::trim)
        .map(x -> x.toUpperCase(Locale.ROOT))
        .collect(Collectors.toList());

// ["AB-1", "XY-2", "AB-1"].
```

In a standalone Java 8 snippet, import `java.util.List`, `Arrays`, `Locale`, and `java.util.stream.Collectors`. Even though two inputs yield the same normalized code, the output `List` still has **three elements**.

### 3.1. Why Use `map`?

- **Data changes type/representation:** `String → Sku`, `Product → Card`.
- **Occurrence count is preserved:** one source row yields one result.
- **Data flow composes cleanly:** `map(trim).map(upper)` expresses two clear steps.
- **Easy to reason about when mappers are pure:** identical input yields identical output without mutating the source.

### 3.2. `map` Does Not Drop Elements When the Callback Returns `null`

```java
List<String> values = Arrays.asList("a", "skip", "b");
List<String> mapped = values.stream()
        .map(x -> "skip".equals(x) ? null : x)
        .collect(Collectors.toList());
// mapped contains three elements, with the second element null.
```

`map` turns each value into **one value**, even when that value is `null`. It is not `filter`. Downstream terminals or APIs may reject `null`; prefer typed representations (e.g., `Optional`/`Result`) when the domain models missing data, or filter explicitly.

### 3.3. Immutability Keeps `map` from Corrupting the Source

```java
List<Integer> source = Arrays.asList(1, 2, 3);
List<Integer> doubled = source.stream()
        .map(x -> x * 2)
        .collect(Collectors.toList());
// source is still [1, 2, 3], doubled is [2, 4, 6].
```

With immutable `Integer` and a pure mapper, the source is untouched. However, **`map` does not forbid mutating a mutable object**: if a callback executes `p.setName(...)`, source objects can change. Purity is a **contract of the callback and data**, not an automatic guarantee of the `map` operator.

### 3.4. `map` Can Change Types

```java
List<String> codes = Arrays.asList("A", "BB", "CCC");
List<Integer> lengths = codes.stream()
        .map(String::length)
        .collect(Collectors.toList());
// [1, 2, 3].
```

`map` does not require output type to match input type; what matters is that `Function<? super T, ? extends R>` yields one `R` per processed element.

### 3.5. Does `map` Guarantee Element Count in Every Case?

If a pipeline consumes **an entire finite source** with no filtering, limiting, short-circuiting, or exceptions, `map` preserves cardinality. However:

```java
long count = source.stream().map(expensiveMapper).count();
```

**does not guarantee the mapper runs `n` times** across every JDK/source; when source size is known, some `Stream` implementations optimize `count` by eliding mapper evaluation since output cardinality is unchanged. Therefore, never put mandatory auditing/logging in a mapper and rely on call counts.

### 3.6. One-to-One Does Not Promise Ordering Under Arbitrary Execution Changes

With an ordered `List` source and sequential `Stream`, `collect(toList())` reflects encounter order. With a parallel `Stream`, callbacks can **run across multiple workers in different orders**, even if collecting into an ordered `List` preserves encounter order per contract. Do not infer result list order from mapper log order.

## 4. One-to-Zero-or-One: `filter` Is a `1 → 0..1` Transformation

`filter` keeps an element if the predicate returns `true`, otherwise **drops** it. It creates no new type:

```java
List<Integer> source = Arrays.asList(2, 3, 4, 5);
List<Integer> even = source.stream()
        .filter(n -> n % 2 == 0)
        .collect(Collectors.toList());
// [2, 4].
```

For each source element, output cardinality is **0 or 1**. For `n` elements, total output falls in `0..n`.

### 4.1. `filter` and `map` Produce Different Shapes

| Criterion | `filter(predicate)` | `map(mapper)` |
|---|---|---|
| Callback | `T → boolean` | `T → R` |
| Decision | Keep or drop `T` | Transform `T` into `R` |
| Output per input | 0 or 1 element `T` | One element `R` |
| Element type | Keeps `T` | Can change `T` to `R` |
| Total cardinality | At most `n` | Equal to `n` if fully consumed without error |

### 4.2. `filter` Is a Special Case of `flatMap`

Value-wise, it can be expressed as:

```java
List<Integer> even = source.stream()
        .flatMap(n -> n % 2 == 0
                ? Stream.of(n)
                : Stream.<Integer>empty())
        .collect(Collectors.toList());
```

However, `filter` communicates **selection intent** more clearly and avoids allocating a substream per input. Do not replace `filter` with `flatMap` when you only want to keep/drop the same element.

### 4.3. Predicates Might Not Be Pure

```java
AtomicInteger checks = new AtomicInteger();
source.stream().filter(n -> {
    checks.incrementAndGet();
    return n > 0;
});
```

This only **builds a lazy pipeline**, with no terminal operation yet. You cannot assume the counter has incremented. Even with a terminal operation, the Stream API can short-circuit, optimize, or run in parallel; side-effecting predicates make refactoring unpredictable.

### 4.4. Dropped Count Is Not Necessarily Error Count

A valid `OrderLine` that does not meet a display policy can legitimately be filtered out. By contrast, data missing a SKU or having negative quantity should be handled as a **validation error**, not silently dropped and treated as a valid "unselected" line. Distinguish **business selection** from **corrupt data**.

## 5. One-to-Many with `flatMap`: Expanding Nested Structures

Suppose each order has multiple lines:

```text
orders = [
  Order("O-01", [A, B]),
  Order("O-02", [A, C]),
  Order("O-03", [])
]
```

If using `map`:

```java
List<List<Line>> nested = orders.stream()
        .map(Order::lines)
        .collect(Collectors.toList());
```

The result has **3 sublists** (one `List` per `Order`), with lengths `2, 2, 0`. The type `List<List<Line>>` expresses **nested structure**, not a flat list of four lines.

To process all lines:

```java
List<Line> flattened = orders.stream()
        .flatMap(order -> order.lines().stream())
        .collect(Collectors.toList());
```

The result is `List<Line>` with **4 lines**, in order `A, B, A, C` for the sequential `List` source in this example.

### 5.1. `map` Then `flatten` vs. `flatMap`

```text
map:
  [O1, O2, O3] -> [[A,B], [A,C], []]

flatMap:
  [O1, O2, O3] -> [A,B,A,C]
```

Conceptually, `flatMap` corresponds to **`map` creating subcontainers then concatenating their contents**, while the actual API takes a callback returning `Stream<R>` to supply elements.

### 5.2. Output Length Depends on Each Element

If `Order i` has `k_i` lines, total lines after flattening:

\[
N_{\text{lines}}=\sum_{i=1}^{m} k_i,
\]

where `m` is the number of orders. An empty order contributes **0**; an order with 20 lines contributes **20**. **You cannot infer line count from order count** without knowing the distribution of `k_i`.

### 5.3. `flatMap` Does Not Invent New Data on Its Own

```java
orders.stream()
        .flatMap(order -> order.lines().stream())
```

Only **opens the existing line lists**. To turn each line into a **Contribution** carrying `orderId` and revenue, the callback can nest a `map`:

```java
orders.stream()
        .flatMap(order -> order.lines().stream()
                .map(line -> Contribution.from(order.id(), line)))
```

`Contribution` is defined in full in Section 11's program. Constructing a new object in the inner `map` is **1 → 1 per `Line`**, while the outer `flatMap` is **1 `Order` → many `Contribution`s**.

### 5.4. Why Retain Order Context When Flattening?

After:

```java
orders.stream().flatMap(order -> order.lines().stream())
```

if `Line` holds only SKU/quantity/unit price, the data **no longer knows which `Order` it belonged to**. For auditing, tracing, or grouping by order, attach `orderId` inside `Contribution` before flattening, or retain a meaningful `(OrderId, Line)` pair.

### 5.5. One-to-Many Can Produce Empty Subsets

```java
Stream<String> tokens = Stream.of("", "A B", "C")
        .flatMap(s -> s.isEmpty()
                ? Stream.<String>empty()
                : Arrays.stream(s.split(" ")));
```

Empty input creates **0 tokens**, `"A B"` creates **2 tokens**, `"C"` creates **1 token**. This is a **0..N** transformation, not "always increases element count."

### 5.6. Do Not Confuse One-to-Many with a Cartesian Product

When each customer owns their actual list of orders, flattening expresses **one customer → their orders**. By contrast, pairing every customer with every product:

```java
customers.stream()
        .flatMap(customer -> products.stream()
                .map(product -> new Pair<>(customer, product)))
```

is a **Cartesian product** producing up to `|customers| × |products|` pairs. `Pair` is just an illustrative placeholder type undeclared here. Cartesian products can explode cardinality and memory; distinguish them from bounded one-to-many relationships.

### 5.7. `flatMap` Does Not Mean Asynchronous

`Stream.flatMap` is a pipeline transformation operator; when a terminal operation consumes a **sequential `Stream`**, callbacks can execute on the caller's thread. No executor is created. "Expanding to many elements" describes **data shape**, not **scheduling**.

## 6. Many-to-One with `reduce`: Combining into a Single Value

Given a list of numbers:

```java
List<Integer> numbers = Arrays.asList(2, 3, 4);
int sum = numbers.stream()
        .reduce(0, Integer::sum);
// sum = 9.
```

Input has **3 elements**; output is **one number**. `0` is the **identity element** for addition: `0 + x = x` and `x + 0 = x`.

### 6.1. Fold Formula

For an associative operation `⊕` and identity element `e`:

\[
\operatorname{fold}([a_1,\ldots,a_n])
=e\oplus a_1\oplus\cdots\oplus a_n.
\]

On an empty list, the result is `e`. For integer addition, `e = 0`; for multiplication, `e = 1`; for list concatenation, `e = []`.

### 6.2. Without an Identity, the Result Can Be Absent

```java
Optional<Integer> maximum = numbers.stream()
        .reduce(Integer::max);

Optional<Integer> none = Stream.<Integer>empty()
        .reduce(Integer::max);
```

The result is `Optional<Integer>`: **there may be one value**, or **none** when the source is empty. `max` on an empty source has no natural domain maximum unless a special sentinel is explicitly chosen.

### 6.3. Many-to-One Can Preserve Input Type or Change Type

- `Stream<Integer>.reduce(0, Integer::sum)` returns `Integer`.
- `Stream<OrderLine>.collect(someCollector)` can return `Report` or `Map<K, V>`.
- `mapToLong(...).reduce(0L, Math::addExact)` returns `long`.

An N → 1 goal does not mean every reduction must use the two-argument `Stream.reduce` overload; some aggregations are clearer and more efficient with a **stateful collector**.

### 6.4. Use Exact Addition for Money

```java
long revenueCents = contributions.stream()
        .mapToLong(Contribution::lineTotalCents)
        .reduce(0L, Math::addExact);
```

`Contribution` is the value object from Section 11. `Math.addExact` detects `long` overflow, unlike `LongStream.sum()` which uses regular `long` addition (which wraps silently under Java semantics). **Do not use `double` merely for convenience** when the business needs exact currency amounts in minor units.

### 6.5. Line Count Differs from Total Quantity

```java
long lineCount = contributions.stream().count();

long unitsSold = contributions.stream()
        .mapToLong(Contribution::quantity)
        .reduce(0L, Math::addExact);
```

Given four lines with quantities `2, 1, 3, 2`, `lineCount = 4` while `unitsSold = 8`. Both are N → 1 operations yet have **different units of measure**. Variable and aggregation names must distinguish **lines**, **item units**, and **money**.

### 6.6. Boolean Aggregations

```java
boolean allPositive = numbers.stream()
        .allMatch(n -> n > 0);

boolean anyEven = numbers.stream()
        .anyMatch(n -> n % 2 == 0);
```

Both produce **one boolean**, yet they are **short-circuiting**: they may not invoke the predicate on every element. On an empty `Stream`, `allMatch` returns `true` and `anyMatch` returns `false` by universal/existential quantification convention. Never use side-effecting predicates as a way to "guarantee traversing all data."

## 7. Many-to-One *per Key*: `groupingBy` and Merging `toMap`

Datasets with business keys often require **one aggregated result per key**, rather than one grand total over the entire source.

```text
Contributions:
  A / amount=1000
  B / amount=2000
  A / amount=1500
  C / amount=1500

Result:
  A -> 2500
  B -> 2000
  C -> 1500
```

### 7.1. `groupingBy`: Retaining Group Members

```java
Map<String, List<Contribution>> groups =
        contributions.stream().collect(
                Collectors.groupingBy(Contribution::sku));
```

This is **N → Map<K, List<V>>**. `groups.get("A")` holds **two `Contribution`s**; detailed records have not yet been collapsed into a single number. If only the total revenue per SKU is needed, retaining full group `List`s can use more memory than necessary.

### 7.2. `groupingBy` with a Downstream Collector

```java
Map<String, Long> lineCounts =
        contributions.stream().collect(
                Collectors.groupingBy(
                        Contribution::sku,
                        Collectors.counting()));
```

Each SKU gets **one count value**. For the example, `A = 2`, `B = 1`, `C = 1`. This is an N → 1 aggregation **within each group**.

### 7.3. `toMap` with Merge: Aggregating Directly by Key

```java
Map<String, Long> revenues = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents,
                Math::addExact));
```

Each `Contribution` produces a `(sku, amount)` pair. When a SKU appears multiple times, the merge function **sums the amounts** into one value per key. With normalized SKUs as input, the result has exact revenue totals per SKU.

### 7.4. What If No Merge Function Is Supplied?

```java
Map<String, Long> broken = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents));
```

Because `A` appears on two lines, the two-argument `toMap(keyMapper, valueMapper)` overload **throws `IllegalStateException` on duplicate keys**. The API name `toMap` does not guess whether to keep first, keep last, or sum. Duplicate policy must be specified **before writing the collector**.

### 7.5. "Keep First Row" Is Not "Aggregate"

```java
Map<String, Long> firstValue = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents,
                (first, later) -> first));
```

This snippet **does not aggregate revenue**; it drops amounts from duplicate-key lines. If the business expects one row per SKU across multiple transactions, keeping the first is wrong unless the requirement truly is "take the first value."

### 7.6. Duplicate Keys Depend on Equality/Comparator

With `HashMap`, keys collide according to `equals`/`hashCode`; with `TreeMap`, key equivalence depends on its **comparator**. Depending on case-sensitivity policies for SKUs, `"ab-1"` and `"AB-1"` may be treated as distinct or identical depending on representation/comparator.

**Canonicalize keys at data-creation boundaries** or use a `Sku` type with contract-accurate equality. Do not let each collector guess normalization rules.

### 7.7. Default `groupingBy` Makes No Ordering Promise on the Map

The default `groupingBy` overload promises no specific `Map` implementation. To guarantee ascending key order for deterministic reporting:

```java
Map<String, Long> counts = contributions.stream()
        .collect(Collectors.groupingBy(
                Contribution::sku,
                TreeMap::new,
                Collectors.counting()));
```

Similarly, the four-argument `toMap` overload accepts `TreeMap::new` or `LinkedHashMap::new` depending on the **business order guarantee needed**. Never rely on `HashMap`'s arbitrary iteration order for reports.

## 8. Combining All Three Shapes in One Pipeline

A realistic pipeline typically chains **multiple transformation shapes sequentially**. Suppose we have three orders, four total lines, and three SKUs:

```text
Collection<Order>
     |
     | 1 → 0..N: flatMap(Order::lines)
     v
Collection<Line>                 (4 lines)
     |
     | 1 → 1: map(Line → Contribution)
     v
Collection<Contribution>         (4 contributions)
     |
     +-----------------------------+
     |                             |
     | N → 1: reduce(amount)        | N → G: group/merge by SKU
     v                             v
Revenue = 6000                  Map<Sku,ProductTotal>
                                A, B, C (3 groups)
```

Being able to read **the data type at each stage** is vital: when do we have `Order`, when do we have `Line`, and when do we only have aggregates? A common mistake is flattening too early and losing the order ID, or reducing too early and losing the ability to group by SKU.

### 8.1. Watch the Order: Filtering Before vs. After Flattening Is Not Always Equivalent

```java
// Filter entire orders before expanding lines.
orders.stream()
        .filter(Order::approved)
        .flatMap(order -> order.lines().stream());

// Expand all lines then filter by each Line's property.
orders.stream()
        .flatMap(order -> order.lines().stream())
        .filter(Line::eligible);
```

`approved` and `eligible` are hypothetical API methods. The two pipelines express **two different rules**: pick qualifying orders and take all their lines, versus take all lines and pick qualifying lines. Reorder only if the specification allows and the condition can be expressed equivalently after flattening.

### 8.2. Retain Provenance When Multi-Dimensional Grouping Is Needed

If `Contribution` had only `sku` and amount, after flattening we **could not** reliably build a report by Order ID. A model with:

```text
Contribution(orderId, sku, quantity, amountCents)
```

supports grouping:

- Overall: `sum(amountCents)`.
- By SKU: `groupBy(sku)`.
- By Order ID: `groupBy(orderId)`.
- By `(orderId, sku)` pair: `groupBy(compositeKey)`.

Do not drag along dozens of fields "just in case", yet keep **every analytical key required by the use cases** before aggregation discards details.

### 8.3. Total Output of a Composition

Given `m` orders, where order `i` has `k_i` lines. After flattening there are:

\[
L=\sum_{i=1}^{m} k_i.
\]

After `map` to `Contribution`, occurrence count remains `L`. After `filter`, `F` remain with `0 <= F <= L`. After grouping by SKU, `G` groups remain with `0 <= G <= F` if each line has one valid comparable key, no error occurs, and every line gets assigned a group.

When multiple lines share a SKU, **`G` does not reflect total units sold**. Total quantity must be summed separately.

### 8.4. A Pipeline Need Not Have Only One Terminal Operation

If both **total revenue** and a **per-SKU table** are needed, you can:

1. Materialize the `Contribution` list (one flatten/map pass).
2. Run two independent aggregations over that stable list.
3. Or write a single-pass collector combining both into an accumulator with proper ownership.

The first option is usually **easier to test and more transparent** for learning; the third can save memory/passes on huge datasets, at the cost of requiring a properly associative combiner and clear error policy.

## 9. `0..1` Cases, Missing Data, and Errors

Not every transformation is 1 → 1 or 1 → many. Real systems also have **one → zero or one result**, often modeled as `Optional<T>`:

```java
static Optional<Integer> parseNonNegative(String raw) {
    if (raw == null) return Optional.empty();
    try {
        int value = Integer.parseInt(raw.trim());
        return value >= 0
                ? Optional.of(value)
                : Optional.empty();
    } catch (NumberFormatException invalid) {
        return Optional.empty();
    }
}
```

This function chooses the policy "no value when unparseable or negative." **That policy only fits when callers genuinely do not need to know why.** For business inputs, consider `Result<Value, Error>` or validation models to distinguish syntax errors, domain violations, and missing values.

### 9.1. `Optional.map` vs. `Optional.flatMap`

```java
Optional<Integer> a = Optional.of(5);

Optional<Integer> doubled = a.map(n -> n * 2);
// Optional[10].

Optional<Optional<Integer>> nested =
        a.map(n -> Optional.of(n * 2));

Optional<Integer> flattened =
        a.flatMap(n -> Optional.of(n * 2));
```

`Optional.map` preserves an **optional presence context**, while `Optional.flatMap` accepts an `Optional`-returning callback and **collapses one context layer**. Conceptually this is **1 → 0..1**, not `Stream.flatMap` yielding dozens of items.

### 9.2. When You Have a List of Optionals

```java
List<Optional<Integer>> parsed = Arrays.asList(
        Optional.of(2),
        Optional.empty(),
        Optional.of(5));

List<Integer> values = parsed.stream()
        .filter(Optional::isPresent)
        .map(Optional::get)
        .collect(Collectors.toList());
// [2, 5].
```

Java 8 lacks `Optional.stream()`; that method was added in **Java 9**. In Java 8, you can use `filter(isPresent).map(get)` in this pipeline, or:

```java
List<Integer> values = parsed.stream()
        .flatMap(option -> option.isPresent()
                ? Stream.of(option.get())
                : Stream.<Integer>empty())
        .collect(Collectors.toList());
```

Call `get()` only after checking `isPresent()` to avoid `NoSuchElementException`.

### 9.3. `Optional.empty` Is Not an Exception or a "Rejected Row"

An empty `Optional` can represent:

- No matching record exists.
- An optional field was omitted.
- A result that may exist but is not required.

It **carries no failure cause**; never turn a database timeout into empty and silently emit a report missing rows without warning.

### 9.4. `map` + `filter` Can Differ from `flatMap` in Error Handling

```java
List<Integer> values = rawStrings.stream()
        .map(raw -> parseNonNegative(raw))
        .filter(Optional::isPresent)
        .map(Optional::get)
        .collect(Collectors.toList());
```

This pipeline chooses to **discard unparseable values** per `parseNonNegative`'s contract above. If a report must list every error, design a separate **error-accumulating** flow instead of filtering away empties.

## 10. Running Problem: Orders, Order Lines, and SKU Reports

Suppose the system receives a **List of orders** already loaded and snapshotted cleanly. Each `Order` has:

- `id`: order identifier.
- `lines`: `List` of order lines (may be empty).

Each `Line` has:

- `sku`: item code, normalized for uppercase and ASCII whitespace per the example's policy.
- `quantity`: **positive** integer quantity.
- `unitPriceCents`: **non-negative** unit price in cents.

Each `Contribution` has:

```text
orderId
sku
quantity
lineTotalCents = quantity * unitPriceCents
```

The report must return:

1. **List of `Contribution`s** in `Order`/`Line` order to retain line-level details.
2. **Map by SKU** giving each SKU's total units and total revenue.
3. **Occurrence count of each SKU** across order lines.
4. **Total revenue** across all `Contribution`s.
5. **Total units sold** across all `Contribution`s.

### 10.1. Sample Input Data

| Order | Line | SKU | Quantity | Unit price (cents) | Line total (cents) |
|---|---:|---|---:|---:|---:|
| O-01 | 1 | A | 2 | 500 | 1,000 |
| O-01 | 2 | B | 1 | 2,000 | 2,000 |
| O-02 | 1 | A | 3 | 500 | 1,500 |
| O-02 | 2 | C | 2 | 750 | 1,500 |
| O-03 | — | — | — | — | 0 lines |

### 10.2. Expected Results

| Metric | Value | Explanation |
|---|---:|---|
| Order count | 3 | O-01, O-02, O-03 |
| Contribution count | 4 | 2 + 2 + 0 lines |
| Distinct SKUs | 3 | A, B, C |
| Total quantity | 8 | 2 + 1 + 3 + 2 |
| Total revenue (cents) | 6,000 | 1,000 + 2,000 + 1,500 + 1,500 |

Per group:

| SKU | Line count | Total quantity | Total amount (cents) |
|---|---:|---:|---:|
| A | 2 | 5 | 2,500 |
| B | 1 | 1 | 2,000 |
| C | 1 | 2 | 1,500 |

**Explicit convention:** **line** count differs from **order** count; **SKU** count differs from **units sold**. This table is an independent oracle for checking the implementation.

### 10.3. Target Pipeline

```text
orders (3)             -- N Order elements
  |
  | flatMap
  v
contributions (4)      -- each Order has 0..n lines
  |
  +---- sum(amount) --> revenue = 6000
  |
  +---- sum(quantity) -> units = 8
  |
  +---- groupBy(sku) --> 3 groups
  |
  +---- merge totals --> A / B / C
```

An `Order` does not turn into a SKU by itself; a `Line` does not turn into total revenue; and `ProductTotal` no longer represents an individual transaction. **The data type at each stage reflects what information the transformation retained or discarded.**

## 11. Standalone Java 8 Program: From `Order` to Summary Report

Save the following code in **`CollectionCardinalityDemo.java`**. The program includes setter-free value objects, boundary `List` copying, SKU normalization, `long` monetary math with overflow checks, and all three transformation shapes on the same source.

Tests in `main` verify **hand-calculated results** before testing edge cases. No libraries beyond JDK 8 are required.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class CollectionCardinalityDemo {
    private CollectionCardinalityDemo() {}

    // Smallest unit is cents; never use double.
    static final class Line {
        private final String sku;
        private final int quantity;
        private final long unitPriceCents;

        Line(String rawSku, int quantity, long unitPriceCents) {
            String canonical = Objects.requireNonNull(
                    rawSku, "sku").trim()
                    .toUpperCase(Locale.ROOT);

            if (!canonical.matches("[A-Z0-9-]+")
                    || quantity <= 0
                    || unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid order line");
            }
            this.sku = canonical;
            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }

        String sku() { return sku; }
        int quantity() { return quantity; }
        long unitPriceCents() { return unitPriceCents; }
    }

    static final class Order {
        private final String id;
        private final List<Line> lines;

        Order(String rawId, List<Line> source) {
            this.id = Objects.requireNonNull(
                    rawId, "id").trim();
            if (id.isEmpty()) {
                throw new IllegalArgumentException(
                        "Order id must not be blank");
            }

            List<Line> copy = new ArrayList<>(
                    Objects.requireNonNull(source, "lines"));
            for (Line line : copy) {
                Objects.requireNonNull(line, "line");
            }
            // Structural copy; Line is an immutable value.
            this.lines = Collections.unmodifiableList(copy);
        }

        String id() { return id; }
        List<Line> lines() { return lines; }
    }

    // A line enriched with Order context and line total.
    static final class Contribution {
        private final String orderId;
        private final String sku;
        private final long quantity;
        private final long lineTotalCents;

        private Contribution(
                String orderId, String sku,
                long quantity, long lineTotalCents
        ) {
            this.orderId = Objects.requireNonNull(
                    orderId, "orderId");
            this.sku = Objects.requireNonNull(sku, "sku");
            if (quantity <= 0L || lineTotalCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid contribution");
            }
            this.quantity = quantity;
            this.lineTotalCents = lineTotalCents;
        }

        static Contribution from(Order order, Line line) {
            Objects.requireNonNull(order, "order");
            Objects.requireNonNull(line, "line");
            long amount = Math.multiplyExact(
                    (long) line.quantity(),
                    line.unitPriceCents());
            return new Contribution(
                    order.id(), line.sku(),
                    line.quantity(), amount);
        }

        String orderId() { return orderId; }
        String sku() { return sku; }
        long quantity() { return quantity; }
        long lineTotalCents() { return lineTotalCents; }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Contribution)) return false;
            Contribution that = (Contribution) other;
            return quantity == that.quantity
                    && lineTotalCents == that.lineTotalCents
                    && orderId.equals(that.orderId)
                    && sku.equals(that.sku);
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                    orderId, sku, quantity, lineTotalCents);
        }

        @Override
        public String toString() {
            return orderId + "/" + sku
                    + " qty=" + quantity
                    + " cents=" + lineTotalCents;
        }
    }

    // An aggregated value per SKU.
    static final class ProductTotal {
        private final String sku;
        private final long units;
        private final long amountCents;

        private ProductTotal(
                String sku, long units, long amountCents
        ) {
            this.sku = Objects.requireNonNull(sku, "sku");
            if (units < 0L || amountCents < 0L) {
                throw new IllegalArgumentException(
                        "Negative aggregate");
            }
            this.units = units;
            this.amountCents = amountCents;
        }

        static ProductTotal from(Contribution contribution) {
            Objects.requireNonNull(
                    contribution, "contribution");
            return new ProductTotal(
                    contribution.sku(),
                    contribution.quantity(),
                    contribution.lineTotalCents());
        }

        static ProductTotal combine(
                ProductTotal first, ProductTotal second
        ) {
            Objects.requireNonNull(first, "first");
            Objects.requireNonNull(second, "second");
            if (!first.sku.equals(second.sku)) {
                throw new IllegalArgumentException(
                        "Cannot merge different SKU");
            }
            return new ProductTotal(
                    first.sku,
                    Math.addExact(first.units, second.units),
                    Math.addExact(
                            first.amountCents,
                            second.amountCents));
        }

        String sku() { return sku; }
        long units() { return units; }
        long amountCents() { return amountCents; }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof ProductTotal)) return false;
            ProductTotal that = (ProductTotal) other;
            return units == that.units
                    && amountCents == that.amountCents
                    && sku.equals(that.sku);
        }

        @Override
        public int hashCode() {
            return Objects.hash(sku, units, amountCents);
        }

        @Override
        public String toString() {
            return sku + "(units=" + units
                    + ", cents=" + amountCents + ")";
        }
    }

    // Result snapshot; List/Map unmodifiable via API.
    static final class Report {
        private final List<Contribution> contributions;
        private final Map<String, ProductTotal> totalsBySku;
        private final Map<String, Long> lineCountsBySku;
        private final long revenueCents;
        private final long totalUnits;

        Report(
                List<Contribution> contributions,
                Map<String, ProductTotal> totalsBySku,
                Map<String, Long> lineCountsBySku,
                long revenueCents,
                long totalUnits
        ) {
            this.contributions =
                    Collections.unmodifiableList(
                            new ArrayList<>(contributions));
            this.totalsBySku =
                    Collections.unmodifiableMap(
                            new TreeMap<>(totalsBySku));
            this.lineCountsBySku =
                    Collections.unmodifiableMap(
                            new TreeMap<>(lineCountsBySku));
            this.revenueCents = revenueCents;
            this.totalUnits = totalUnits;
        }

        List<Contribution> contributions() {
            return contributions;
        }

        Map<String, ProductTotal> totalsBySku() {
            return totalsBySku;
        }

        Map<String, Long> lineCountsBySku() {
            return lineCountsBySku;
        }

        long revenueCents() { return revenueCents; }
        long totalUnits() { return totalUnits; }
    }

    // Executes three transformation shapes and aggregations.
    static Report buildReport(List<Order> source) {
        Objects.requireNonNull(source, "orders");

        // Snapshot List at boundary; each Order guards its
        // line list, and each Line is an immutable value.
        List<Order> orders = new ArrayList<>(source);
        for (Order order : orders) {
            Objects.requireNonNull(order, "order");
        }

        // 1 → 0..N: each Order opens its Lines.
        // 1 → 1: each Line gets orderId and computed amount.
        List<Contribution> contributions = orders.stream()
                .flatMap(order -> order.lines().stream()
                        .map(line -> Contribution.from(
                                order, line)))
                .collect(Collectors.toList());

        // N → one ProductTotal per SKU, meaningful merge.
        Map<String, ProductTotal> totalsBySku =
                contributions.stream().collect(
                        Collectors.toMap(
                                Contribution::sku,
                                ProductTotal::from,
                                ProductTotal::combine,
                                TreeMap::new));

        // N → one line count per SKU, not summing quantity.
        Map<String, Long> lineCountsBySku =
                contributions.stream().collect(
                        Collectors.groupingBy(
                                Contribution::sku,
                                TreeMap::new,
                                Collectors.counting()));

        // N → 1 across the entire list.
        long revenue = contributions.stream()
                .mapToLong(Contribution::lineTotalCents)
                .reduce(0L, Math::addExact);

        long units = contributions.stream()
                .mapToLong(Contribution::quantity)
                .reduce(0L, Math::addExact);

        return new Report(
                contributions, totalsBySku,
                lineCountsBySku, revenue, units);
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void checkEquals(
            long expected, long actual, String label
    ) {
        if (expected != actual) {
            throw new AssertionError(label
                    + ": expected=" + expected
                    + ", actual=" + actual);
        }
    }

    public static void main(String[] args) {
        List<Order> orders = new ArrayList<>(Arrays.asList(
                new Order("O-01", Arrays.asList(
                        new Line(" a ", 2, 500L),
                        new Line("B", 1, 2_000L))),
                new Order("O-02", Arrays.asList(
                        new Line("A", 3, 500L),
                        new Line("C", 2, 750L))),
                new Order("O-03", Collections.<Line>emptyList())
        ));

        // One-to-one: three Orders yield three IDs.
        List<String> orderIds = orders.stream()
                .map(Order::id)
                .collect(Collectors.toList());
        check(orderIds.equals(
                Arrays.asList("O-01", "O-02", "O-03")),
                "1:1 order ids");

        // map(Order::lines) retains three sublists.
        List<List<Line>> nested = orders.stream()
                .map(Order::lines)
                .collect(Collectors.toList());
        checkEquals(3L, nested.size(), "Nested outer size");
        checkEquals(2L, nested.get(0).size(), "First order");
        checkEquals(2L, nested.get(1).size(), "Second order");
        checkEquals(0L, nested.get(2).size(), "Empty order");

        // filter: each Order yields 0 or 1 Order.
        long nonEmptyOrders = orders.stream()
                .filter(order -> !order.lines().isEmpty())
                .count();
        checkEquals(2L, nonEmptyOrders, "Filter 0..1");

        Report report = buildReport(orders);
        checkEquals(4L, report.contributions().size(),
                "Flattened contribution count");
        checkEquals(3L, report.totalsBySku().size(),
                "Distinct SKU groups");
        checkEquals(8L, report.totalUnits(),
                "Sum of quantities");
        checkEquals(6_000L, report.revenueCents(),
                "Revenue in cents");

        ProductTotal a = report.totalsBySku().get("A");
        ProductTotal b = report.totalsBySku().get("B");
        ProductTotal c = report.totalsBySku().get("C");
        checkEquals(5L, a.units(), "SKU A units");
        checkEquals(2_500L, a.amountCents(), "SKU A revenue");
        checkEquals(1L, b.units(), "SKU B units");
        checkEquals(2_000L, b.amountCents(), "SKU B revenue");
        checkEquals(2L, c.units(), "SKU C units");
        checkEquals(1_500L, c.amountCents(), "SKU C revenue");

        checkEquals(2L, report.lineCountsBySku().get("A"),
                "SKU A appears on two lines");
        checkEquals(1L, report.lineCountsBySku().get("B"),
                "SKU B appears on one line");
        checkEquals(1L, report.lineCountsBySku().get("C"),
                "SKU C appears on one line");

        // Grand total revenue == sum of group revenues.
        long sumBySku = report.totalsBySku().values().stream()
                .mapToLong(ProductTotal::amountCents)
                .reduce(0L, Math::addExact);
        checkEquals(report.revenueCents(), sumBySku,
                "Conservation of revenue");

        // Order context preserved after flattening.
        check("O-01".equals(
                report.contributions().get(0).orderId()),
                "Provenance of first contribution");
        check("O-02".equals(
                report.contributions().get(2).orderId()),
                "Provenance of third contribution");

        // toMap without merge must fail on duplicate key A.
        boolean duplicateRejected = false;
        try {
            report.contributions().stream()
                    .collect(Collectors.toMap(
                            Contribution::sku,
                            Contribution::lineTotalCents));
        } catch (IllegalStateException expected) {
            duplicateRejected = true;
        }
        check(duplicateRejected, "Duplicate key policy");

        // Empty source: no groups, totals are 0.
        Report empty = buildReport(
                Collections.<Order>emptyList());
        checkEquals(0L, empty.contributions().size(),
                "Empty contribution list");
        checkEquals(0L, empty.totalsBySku().size(),
                "Empty groups");
        checkEquals(0L, empty.revenueCents(),
                "Empty revenue");
        checkEquals(0L, empty.totalUnits(),
                "Empty units");

        // Zero price is valid, distinct from missing price.
        Report free = buildReport(Arrays.asList(
                new Order("O-FREE", Arrays.asList(
                        new Line("FREE", 2, 0L)))));
        checkEquals(0L, free.revenueCents(),
                "Zero-price revenue");
        checkEquals(2L, free.totalUnits(),
                "Zero-price units still counted");

        // Overflow in 1 → 1 step: quantity × price.
        boolean productOverflow = false;
        try {
            buildReport(Arrays.asList(new Order(
                    "O-HUGE", Arrays.asList(
                            new Line("BIG", 2, Long.MAX_VALUE)))));
        } catch (ArithmeticException expected) {
            productOverflow = true;
        }
        check(productOverflow, "Line multiplication overflow");

        // Each line fits in long, yet total sum overflows.
        boolean sumOverflow = false;
        try {
            buildReport(Arrays.asList(new Order(
                    "O-SUM", Arrays.asList(
                            new Line("X", 1, Long.MAX_VALUE),
                            new Line("Y", 1, 1L)))));
        } catch (ArithmeticException expected) {
            sumOverflow = true;
        }
        check(sumOverflow, "Revenue aggregation overflow");

        // Order copies its Line list in constructor.
        List<Line> mutableLines = new ArrayList<>();
        mutableLines.add(new Line("STABLE", 1, 100L));
        Order defensive = new Order("O-SAFE", mutableLines);
        mutableLines.clear();
        checkEquals(1L, defensive.lines().size(),
                "Defensive copy of line list");

        // Report is a snapshot independent of source List.
        orders.clear();
        checkEquals(4L, report.contributions().size(),
                "Report survives source mutation");

        boolean listBlocked = false;
        try {
            report.contributions().clear();
        } catch (UnsupportedOperationException expected) {
            listBlocked = true;
        }
        check(listBlocked, "Unmodifiable report list");

        boolean mapBlocked = false;
        try {
            report.totalsBySku().clear();
        } catch (UnsupportedOperationException expected) {
            mapBlocked = true;
        }
        check(mapBlocked, "Unmodifiable report map");

        System.out.println(
                "PASS: 1:1 / 1:N / N:1; revenue="
                        + report.revenueCents()
                        + "; SKU="
                        + report.totalsBySku().keySet());
    }
}
```

### 11.1. Compile and Run

```bash
javac -encoding UTF-8 CollectionCardinalityDemo.java
java CollectionCardinalityDemo
```

Expected output:

```text
PASS: 1:1 / 1:N / N:1; revenue=6000; SKU=[A, B, C]
```

### 11.2. Mapping Types to Cardinality

| Expression | Type | Meaning |
|---|---|---|
| `orders.stream().map(Order::id)` | `Stream<String>` | One Order → one ID |
| `orders.stream().map(Order::lines)` | `Stream<List<Line>>` | Keeps sublists |
| `orders.stream().flatMap(o -> o.lines().stream())` | `Stream<Line>` | One Order → 0..N Lines |
| `flatMap(... Contribution.from(...))` | `Stream<Contribution>` | Preserves context and calculates amount |
| `groupingBy(Contribution::sku, counting())` | `Map<String,Long>` | Line count per SKU |
| `toMap(... ProductTotal::combine)` | `Map<String,ProductTotal>` | Group total per SKU |
| `mapToLong(...).reduce(0L, Math::addExact)` | `long` | Single source-wide total |

### 11.3. Why Normalize SKU Inside `Line`?

The example treats `"a"` and `" A "` as **the same SKU** via a simple ASCII rule. Normalizing at `Line` construction aligns keys across all collectors. Do not blindly apply this rule to **emails, security tokens, or arbitrary Unicode identifiers**; every domain must define appropriate canonicalization.

### 11.4. Why Use `Contribution` Instead of Grouping `Line` Directly?

`Line` has only unit price and quantity. `Contribution` carries **`orderId`** for provenance and **`lineTotalCents`** computed once. When aggregating, groups consume **shared validated facts** rather than repeating multiplications across collectors or reading live prices elsewhere.

### 11.5. Every Sum Has a Unit

- `lineCountsBySku` counts **`Line` occurrences**.
- `ProductTotal.units` sums **`quantity`**.
- `ProductTotal.amountCents` sums **money**.
- `Report.revenueCents` sums **money across the whole source**.

All are aggregations, yet their values are not interchangeable. For example, `A` has **2 lines**, **5 units**, and **2,500 cents** — three distinct numbers.

### 11.6. Arithmetic Errors Are Reported, Not Masked as Negative Numbers

The example uses `Math.multiplyExact` for line totals and `Math.addExact` when aggregating. Individual lines can fit in `long` while the total revenue exceeds `Long.MAX_VALUE`; both spots must be checked. If the domain needs a larger monetary range, consider `BigInteger` or a `Money` type with explicit representation and error policies.

### 11.7. Pure Core and Data Ownership

Value objects have no setters; `Order` copies its line list; `Report` returns API-unmodifiable Lists/Maps holding immutable elements. When inputs are stable during copying, `buildReport` computes strictly from inputs without calling a database, clock, or logger.

**Limitation:** copying a mutable `List` while another thread concurrently mutates it is not automatically an atomic snapshot. This pattern assumes a stable source at the boundary. A multi-threaded application needs ownership, synchronization, or safely published snapshots.

### 11.8. The Program Uses Sequential Streams

There is no promise of speedup or asynchronous execution. `flatMap` and `collect` here use sequential `Stream`s; ordered sources are `ArrayList`/`List`. If switching to `parallelStream`, collectors/mappers must satisfy statelessness, non-interference, valid combiners, and separate resource policies.

## 12. In What Order Can 1–1, 1–N, and N–1 Operations Compose?

A transformation chain frequently alters **both types and element counts**:

```text
List<Order> (3)
  | flatMap 1→0..N
  v
List<Line> (4)
  | map 1→1
  v
List<Contribution> (4)
  | group N→1 per key
  v
Map<Sku,ProductTotal> (3 keys)
  | reduce values N→1
  v
GrandTotal (1)
```

### 12.1. `map` Followed by `map` Remains 1 → 1

Given:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

When run on a finite source consumed completely without cardinality-changing steps:

```java
List<C> result = source.stream()
        .map(f)
        .map(g)
        .collect(Collectors.toList());
```

Each `A` becomes one `B` via `f`, then one `C` via `g`. With `n` source elements, there are `n` outputs. You can write `map(f.andThen(g))` if callback types align, composition does not change error/side-effect contracts, and ordering holds.

### 12.2. `map` Before `flatMap` Can Be One-to-Many

```java
List<String> normalizedTokens = documents.stream()
        .map(Document::text)
        .flatMap(text -> Arrays.stream(text.split(" ")))
        .collect(Collectors.toList());
```

Each `Document` yields one `String`, then each `String` yields many tokens. Output count depends on word counts inside texts; it cannot be inferred from `Document` count without knowing their lengths.

### 12.3. `flatMap` Followed by `map` Still Has `0..N` Cardinality

```java
List<String> normalizedSkus = orders.stream()
        .flatMap(order -> order.lines().stream())
        .map(Line::sku)
        .collect(Collectors.toList());
```

`map(Line::sku)` does not remove duplicate SKUs. In the example, output is `[A, B, A, C]`, still **4 occurrences**, even though there are only **3 distinct codes**.

### 12.4. An N → 1 Reduction Usually Loses Access to Details

```java
long grandTotal = contributions.stream()
        .mapToLong(Contribution::lineTotalCents)
        .reduce(0L, Math::addExact);
```

The value `6000` tells nothing about how many orders produced it, what quantities were sold, or how much each SKU contributed. **Aggregation is lossy**, unless the output is designed to carry additional metadata. Never compute a grand total and then try to "group by SKU", because the keys are gone.

### 12.5. Sum of Group Totals Must Equal Grand Total Under Proper Partitioning

With valid `Contribution`s where each `Contribution` belongs to exactly one SKU and exact addition does not overflow:

\[
\sum_{\text{sku}}\sum_{\text{line in sku}}
amount(line)
=
\sum_{\text{all lines}} amount(line).
\]

This is a very useful **revenue conservation** invariant in testing. If the sum of group totals differs from the grand total, lines may have been **dropped, double-counted, miskeyed, or converted in units**.

### 12.6. Aggregating Globally and Grouping Are Not Freely Interchangeable

```text
N lines -> sum all -> 1 scalar
N lines -> groupingBy SKU -> multiple groups -> sum each group
```

Both branches can eventually yield the same grand total when summed, yet the **per-SKU `Map` retains breakdown information** that the scalar lacks. Refactoring by checking only the final grand total will miss breaking changes in other reports.

## 13. Aggregation Laws: Identity Element and Associativity

So that `reduce` and merging can split work into batches or parallel runs while preserving meaning, combiners typically require specific laws.

### 13.1. Identity Element

An element `e` is an identity for operation `⊕` if:

\[
e\oplus x=x,\qquad x\oplus e=x.
\]

| Aggregation | `e` | Notes |
|---|---|---|
| Integer addition | `0` | Watch for overflow |
| Integer multiplication | `1` | Watch for overflow |
| String concatenation | Empty string | Order matters |
| List concatenation | Empty list | Order/duplicates matter |
| Combining per-SKU totals | 0 units / 0 amount **for the same SKU** | SKU is part of context |
| `allMatch` | `true` | Logical AND over empty set |
| `anyMatch` | `false` | Logical OR over empty set |

A **wrong** identity corrupts results even when the source is non-empty.

### 13.2. Associativity

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

For mathematical integer addition, this holds. For unchecked Java `long`, results wrap modulo \(2^{64}\) at the representation level with deterministic primitive overflow semantics. With `Math.addExact`, the operation is **partial**: it can throw if an intermediate sum exceeds range; in our example **all amounts are non-negative**, so if the final total fits in `long`, intermediate sums of any subset of non-negative elements never exceed the final total.

### 13.3. Commutativity Is a Different Property

\[
a\oplus b=b\oplus a.
\]

**String concatenation** is associative yet not commutative:

```java
String a = "AB";
String b = "C";
System.out.println(a + b); // ABC.
System.out.println(b + a); // CAB.
```

Thus a non-commutative reduction can still be valid, provided you **preserve encounter order** or an explicit ordering policy when results depend on it. Do not assume every parallel or unordered collector returns the same sequence as the sequential version.

### 13.4. Subtraction Is Not Associative

```java
int a = 10;
int b = 3;
int c = 2;
int left = (a - b) - c;  // 5.
int right = a - (b - c); // 9.
```

Using `(x, y) -> x - y` as a combiner in parallel reduction can yield results that vary with chunking and grouping order, so it is not a parallel-safe reduction under that contract.

### 13.5. Common Bug: Wrong Identity

```java
int wrong = Arrays.asList(2, 3, 4).stream()
        .reduce(1, Integer::sum);
// 10 instead of 9 because wrong identity 1 was added.
```

`1` is the multiplicative identity, **not the additive identity**. The result `10` may look plausible unless checked against a hand-calculated oracle.

### 13.6. Immutable Aggregators Make Merging Safe

`ProductTotal.combine` in the program:

1. Checks that both totals share the **same SKU**.
2. Sums units and amounts with `Math.addExact`.
3. Returns a **new `ProductTotal`** instead of mutating arguments.

For non-negative units/amounts within the non-overflowing range, merging is value-associative. Therefore, partial totals across batches can be combined while preserving business results—**assuming grouping/comparator policies stay unchanged**.

### 13.7. Rounding Errors Can Break Associativity

With decimal numbers, if each `combine` step **rounds after adding**, the result can depend on parenthesization. In principle:

```text
round(round(a + b) + c)
        may differ from
round(a + round(b + c))
```

For currency calculations, choose **integer minor units** or define decimal/rounding policies at **meaningful business boundaries**, rather than rounding pairwise per Stream split.

## 14. `reduce` and `collect`: Both N → 1, Yet Different Construction Strategies

`reduce` fits when there is an explicit **value-combining operation**. `collect` fits better when the result requires a **controlled mutable accumulator container** such as a `List`, `Map`, or grouping table.

### 14.1. Computing a Scalar with `reduce`

```java
long total = contributions.stream()
        .mapToLong(Contribution::lineTotalCents)
        .reduce(0L, Math::addExact);
```

This is a pure reduction from a sequence of amounts to one `long`.

### 14.2. Building a `List` with a Collector

```java
List<String> skus = contributions.stream()
        .map(Contribution::sku)
        .collect(Collectors.toList());
```

At the Java level, the result is **one `List` object**; in element count, we have **N codes**, including duplicates. It is **not** equivalent to collapsing N numbers into one sum.

### 14.3. Do Not Use `reduce` to Mutate a Shared `List`

Counterexample:

```java
List<String> result = contributions.parallelStream()
        .map(Contribution::sku)
        .reduce(
                new ArrayList<String>(),
                (list, sku) -> {
                    list.add(sku);
                    return list;
                },
                (left, right) -> {
                    left.addAll(right);
                    return left;
                });
```

This is dangerous: the **identity is a single shared mutable `List` object**, and accumulation mutates and returns that same object, violating the reduction contract (especially in parallel). The right way is:

```java
List<String> result = contributions.parallelStream()
        .map(Contribution::sku)
        .collect(Collectors.toList());
```

A `Collector` manages suppliers, accumulators, and combiners by contract; it never forces callers to pass one shared mutable identity into multiple branches.

### 14.4. `reduce` Should Not Drive Business Side Effects

```java
AtomicLong auditCount = new AtomicLong();
long total = contributions.stream()
        .mapToLong(c -> {
            auditCount.incrementAndGet();
            return c.lineTotalCents();
        })
        .sum();
```

This callback is effectful; invocation counts can be affected by pipeline/terminal optimizations and execution modes. Important counting or auditing must be a **dedicated business step with its own contract**, or an **aggregated value** (like `count`) rather than an out-of-band side effect.

### 14.5. Custom Collectors Need a Valid Combiner

When writing a custom collector, the four pieces:

- `supplier()` creates the accumulation container.
- `accumulator()` folds one element into a container.
- `combiner()` merges two partial results.
- `finisher()` transforms the accumulator into the final result (if needed).

must respect identity/associativity and Collector ownership contracts. A broken `combiner` may only surface in parallel runs, even when sequential pipelines pass.

## 15. Order, Duplicates, and Grouping Keys: Three Things You Cannot Ignore

### 15.1. `List` vs. `Set` and `Map`

```text
List: [A, B, A, C]
Set:  {A, B, C}              (loses one A)
Map:  A -> ?, B -> ?, C -> ? (needs merge policy for A)
```

If two `A` lines represent **two transactions**, `Set` is not a neutral substitute for `List`. When moving to a `Map`, specify `A → sum`, `A → first row`, or `A → List of rows`.

### 15.2. Grouping by Code Does Not Mean Picking Only One Original Row

`Collectors.groupingBy(Contribution::sku)` by default collects each group's members into a `List`. **Both `A` lines remain inside group `A`**. Having one `Map` entry for `A` does not mean one of the `Contribution`s vanished.

### 15.3. Group Cardinality Depends on Key Equality Definition

If source codes are `"a"` and `"A"`:

- Unnormalized in a `String`-keyed `HashMap`: creates **two keys**.
- Normalized to `"A"`: yields **one key**.
- Using a `TreeMap` with a case-insensitive comparator: treats them as one key per the comparator.

Never change comparators or normalization functions without checking data migration and domain semantics. Choose the policy at the value-creation boundary.

### 15.4. `TreeMap` Preserves **Key** Order, Not Transaction Order

`TreeMap<String, ...>` sorts SKUs `A, B, C`. Meanwhile, the `Contribution` list remains in `Order`/`Line` order `A, B, A, C`. Both orderings serve distinct purposes:

- **Encounter order:** follows source sequence.
- **Key order:** follows the `Map`'s comparator.

If a report needs descending revenue order, a SKU-keyed `TreeMap` **is not enough**. Sort entries by value with explicit tie-breakers and build an appropriate output structure.

### 15.5. Null Keys and Null Values

`groupingBy` in Java 8 is not a mechanism for arbitrary null keys; a classifier returning `null` can throw `NullPointerException`. `toMap` and other collectors also differ on nulls, `Map` suppliers, and JDK details. **Do not use `null` as an implicit error group.**

Instead:

- Validate/canonicalize before entering the core.
- If "unknown SKU" is a valid state, define an explicit **Unknown key type** or meaningful data branch.
- If a SKU is invalid, return a validation error instead of grouping under `null`.

### 15.6. Choosing "Keep First" or "Keep Last" Requires Ordering Semantics

```java
Map<String, Contribution> first = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                c -> c,
                (earlier, later) -> earlier));
```

With an ordered sequential `Stream`, the merge callback can keep the value visited earlier in traversal order; yet what does "first" mean? Earliest transaction date, earliest file row, or latest price by version? Under parallel processing or unordered sources, merge order must not be implicitly treated as business chronology.

If **latest price** is needed, compare timestamps/versions with explicit tie-breaking rather than "whichever row arrived later."

## 16. Lazy Evaluation: Output Count Does Not Dictate Callback Invocation Count

A `Stream` builds a pipeline before running callbacks:

```java
Stream<Contribution> pipeline = orders.stream()
        .flatMap(order -> order.lines().stream()
                .map(line -> Contribution.from(order, line)));

// Pipeline has not been consumed yet.
List<Contribution> results =
        pipeline.collect(Collectors.toList());
```

### 16.1. Logical Element Count Differs from Mapper Call Count Across Terminals

If the pipeline is consumed fully to **build every `Contribution`**, there is one result per `Line`. However, a terminal like `findFirst` or `anyMatch` can **short-circuit**, skipping remaining lines. A `count` optimization can deduce size without evaluating mappers in eligible pipelines.

Thus:

- **Logical cardinality:** data property described by the transformation.
- **Actual callback count:** depends on terminal operation, `Stream` semantics, and valid optimizations.

Never use `map`/`flatMap` to store audits that must "run once per line."

### 16.2. A `Stream` Can Be Consumed Only Once

```java
Stream<Contribution> once = orders.stream()
        .flatMap(order -> order.lines().stream()
                .map(line -> Contribution.from(order, line)));

long count = once.count();
// Do not reuse once to collect again after terminal count().
```

If three aggregations are needed from the same data:

- Open three **fresh `Stream`s from a stable source**.
- Materialize `Contribution`s into a `List` once, then open `Stream`s from that `List`.
- Or use a single collector computing multiple results.

Never try to **reuse the same `Stream` instance** after a terminal operation; the API throws `IllegalStateException` on already-consumed streams.

### 16.3. Infinite or Huge Sources: N → 1 Might Not Terminate

```java
long total = Stream.generate(() -> 1L)
        .reduce(0L, Math::addExact);
```

This source is **infinite**, with no `limit` or stopping condition. Reduction must wait for all elements to return a result, so it **does not terminate finitely** in this model; with exact addition, it can throw overflow before looping forever. Never assume `reduce` returns quickly just because its return type is a single number.

For unbounded streams, use **windows, limits, deadlines, streaming state**, or sampling strategies.

### 16.4. `flatMap` Can Unpack Massive Sources

```java
orders.stream()
        .flatMap(order -> order.lines().stream())
        .collect(Collectors.toList());
```

If total lines reach hundreds of millions, materializing everything strains memory. Consider **aggregating directly on the flattened stream** if only per-SKU totals are needed, or batch/chunk processing with clear ordering and overflow policies.

### 16.5. I/O Inside Callbacks Makes Cardinality Unpredictable

```java
.flatMap(order -> repository.loadLines(order.id()).stream())
```

`repository` is a hypothetical I/O port. If the DB returns live data on each call, two passes over the source can see **different line counts**, aside from timeouts and retries. Consistent reporting usually needs a **snapshot/version/transaction** in the shell, then pure transformations over stable data in the core.

## 17. Distinguishing Row Filtering from Group Filtering

Both pipelines use `filter`, yet **filter placement** dictates what the condition applies to.

Suppose SKU `A` has two lines with revenue `1000` and `1500`; the threshold is `2000`.

### 17.1. Filtering Individual Lines Before Grouping

```java
Map<String, Long> totals = contributions.stream()
        .filter(c -> c.lineTotalCents() >= 2_000L)
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents,
                Math::addExact));
```

Both `A` lines are under `2000`, so **group `A` does not appear** in the result. This asks: "which individual lines meet the threshold?"

### 17.2. Aggregating First, Filtering Groups Afterward

```java
Map<String, Long> totals = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents,
                Math::addExact));

Map<String, Long> qualified = totals.entrySet().stream()
        .filter(entry -> entry.getValue() >= 2_000L)
        .collect(Collectors.toMap(
                Map.Entry::getKey,
                Map.Entry::getValue));
```

Group `A` totals `2500`, so **it is kept**. This asks: "which groups have total revenue meeting the threshold?"

### 17.3. SQL Analogy: `WHERE` vs. `HAVING`

In query thinking:

```sql
-- Filter transactions before GROUP BY (illustration).
SELECT sku, SUM(line_total_cents)
FROM lines
WHERE line_total_cents >= 2000
GROUP BY sku;

-- Filter groups after summing all lines per SKU.
SELECT sku, SUM(line_total_cents)
FROM lines
GROUP BY sku
HAVING SUM(line_total_cents) >= 2000;
```

The two operations are **not equivalent**. Both Java Streams and SQL require a clear boundary between **row filtering** and **aggregate filtering**.

### 17.4. Cardinality Changes Across the Two Stages

```text
4 lines --filter lines--> F lines --group--> G groups

4 lines --group--> G0 groups --filter groups--> G1 groups
```

In general, `G` need not equal `G1`, and total revenues can differ. Any refactor swapping `filter` and `grouping` must be tested with a group containing **many small lines summing to a large total**.

## 18. From One-to-Many to Joins: Avoiding Combinatorial Explosion

Not every `flatMap` simply opens an owned child collection. It can also express a **join** between two sets.

### 18.1. Cartesian Product

```java
List<String> users = Arrays.asList("U1", "U2");
List<String> features = Arrays.asList("A", "B", "C");

List<String> combinations = users.stream()
        .flatMap(user -> features.stream()
                .map(feature -> user + "/" + feature))
        .collect(Collectors.toList());
// ["U1/A", "U1/B", "U1/C", "U2/A", "U2/B", "U2/C"].
```

Two users times three features yield **6 pairs**. With `m` and `n` inputs, the Cartesian product emits `m × n` outputs. When both inputs grow large, this directly drives memory and CPU spikes.

### 18.2. Keyed Joins May Produce Fewer Results

```java
List<String> matches = users.stream()
        .flatMap(user -> features.stream()
                .filter(feature -> allowed(user, feature))
                .map(feature -> user + "/" + feature))
        .collect(Collectors.toList());
```

`allowed` is a hypothetical business predicate. The result includes only valid pairs, yet **the algorithm still evaluates all `m × n` pairs**. Filtering outputs does not automatically lower scanning complexity to `O(m + n)`.

### 18.3. Index by Key Before Joining

When two sets share a join key, build:

```text
productsBySku: Map<Sku, ProductInfo>
lines:         List<Line>

lines.map(line ->
    enrich(line, productsBySku.get(line.sku)))
```

Each `Line` looks up the `Map` by key instead of scanning all products. Even when matching output is **1 → 1**, explicitly specify handling for **missing `ProductInfo`**, duplicate keys in the product table, and deleted/versioned products.

### 18.4. One Input–Many Outputs Can Amplify with Business Data

One order has 2 lines while another has 100,000 lines, so `flatMap` cardinality varies drastically **even for the same order count**. Size batch processing around **total line count**, not just `Order` count. If each line spawns 5 events across 5 downstream targets, output multiplies further.

### 18.5. Keep Expansions Intentional

Not every one-to-many relationship should be `flatMap`-ed. If the use case wants **one total per `Order`**, prefer:

```java
Map<String, Long> revenueByOrder = orders.stream()
        .collect(Collectors.toMap(
                Order::id,
                order -> order.lines().stream()
                        .mapToLong(line -> Math.multiplyExact(
                                (long) line.quantity(),
                                line.unitPriceCents()))
                        .reduce(0L, Math::addExact),
                Math::addExact));
```

This **aggregates within each `Order`** before building a `Map` by Order ID. The merge function sums duplicate Order IDs (illustrative policy only; verify with business rules). If every `Order` instance must stay a distinct transaction, **merging duplicate Order IDs may be forbidden**. Choosing N → 1 scope must accompany identity contracts.

## 19. Complexity and Memory Cost by Cardinality

Transformations can have very different costs despite looking concise in code:

| Task | Elements Processed | Typical Cost | Notes |
|---|---|---|---|
| `map` on `List` of `n` elements | `n` | `O(n)` if mapper is `O(1)` | Mapper can cost more |
| `filter` on `List` of `n` elements | `n` in full scan | `O(n)` if predicate is `O(1)` | Output ≤ n |
| `flatMap` opening `k_i` items from item `i` | `L = \sum k_i` outputs | `O(n + L)` if sub-traversal is `O(k_i)` | Can grow rapidly |
| `reduce` over `L` elements | `L` | `O(L)` if combiner is `O(1)` | One final total |
| `groupingBy` with hash-based `Map` | `L` | **Average** `O(L)` with good hashes | Collisions/mappers/merges matter |
| `toMap` with `TreeMap` | `L` | `O(L log G)` for `G` distinct keys | Requires consistent comparator |
| Cartesian product `m × n` | `m × n` pairs | `O(mn)` minimum to materialize all pairs | Can exceed RAM |

These formulas are **algorithmic estimates**, not performance guarantees across every JDK, source, callback, or collector. If a mapper makes HTTP calls, I/O cost dominates the pipeline.

### 19.1. Materializing `Contribution` Has a Cost

Section 11's program builds a `List<Contribution>` containing line details, then runs multiple aggregations. Memory cost is `O(L)` for the list and `Contribution`s, plus `O(G)` for group maps.

If only SKU totals are needed without retaining individual lines, collect directly:

```java
Map<String, ProductTotal> totals = orders.stream()
        .flatMap(order -> order.lines().stream()
                .map(line -> Contribution.from(order, line)))
        .collect(Collectors.toMap(
                Contribution::sku,
                ProductTotal::from,
                ProductTotal::combine,
                TreeMap::new));
```

In this version, `Contribution` instances are still created transiently, yet **no separate `List<Contribution>`** is retained after aggregation. This is a good option when **output provenance is unnecessary**.

### 19.2. Is Single-Pass Multi-Metric Collection Harder?

To compute total revenue, units, per-SKU counts, and totals table in **one pass**, you can build an accumulator:

```text
Accumulator:
  revenueCents
  totalUnits
  Map<Sku, ProductTotal>
  Map<Sku, lineCount>
```

and a collector merging two accumulators under proper rules. This reduces traversal passes at the cost of extra complexity, especially around **overflow**, parallel combiners, `Map` ordering, and detail retention. Do not optimize it prematurely before measuring.

### 19.3. Default Collectors May Return Mutable Structures

`Collectors.toList()` in Java 8 promises neither an immutable `List` nor a specific `List` class. `groupingBy` creates internal `Map`/`List` structures for groups by default; before exposing them from public APIs, consider **defensive copying, immutable elements, and snapshot ownership**.

### 19.4. Do Not Judge Throughput by Counting `stream` Calls

Multiple short pipelines may re-traverse data or allocate intermediate lists, whereas a loop with a local accumulator may allocate less. Conversely, pure callbacks/Streams express rules cleanly and can be optimized by the JVM. When performance matters, measure representative workloads (e.g., JMH on the JVM) and verify **correctness first**.

## 20. Parallelism and Aggregation Correctness

A common question: "If `reduce` just sums, can I switch to `parallelStream`?"

### 20.1. Pure Mappers/Mergers Favor Parallel Execution

```java
long total = contributions.parallelStream()
        .mapToLong(Contribution::lineTotalCents)
        .reduce(0L, Math::addExact);
```

With immutable `Contribution`s, non-negative amounts, exact addition, and a total fitting in `long`, this reduction's value does not depend on parenthesization. That **does not mean parallel is faster**: splitting and merging overhead can outweigh benefits.

### 20.2. Never Mutate an External `Map` from `forEach`

```java
Map<String, Long> totals = new HashMap<>();

contributions.parallelStream().forEach(c -> {
    totals.merge(
            c.sku(), c.lineTotalCents(), Math::addExact);
});
```

This is an **anti-pattern**: `HashMap` is not thread-safe for concurrent updates. Data loss or structural corruption can happen. Do not merely swap in `ConcurrentHashMap` and assume business invariants, overflow, and ordering are automatically solved; using a proper collector is far easier to review.

### 20.3. `toConcurrentMap` Has Different Trade-Offs

`Collectors.toConcurrentMap` is a concurrent collector suited when `Map` ordering is unnecessary and merge rules fit. If **SKU ordering** or non-commutative merge logic is required, never switch collectors just for "speed" without verifying the output contract.

### 20.4. `groupingByConcurrent` Does Not Permit Arbitrary Downstream Concurrent Mutation

Concurrent collectors manage their own accumulators and concurrency; never share downstream `List`/`Map` containers and mutate them outside the contract. Having a concurrent result `Map` also **does not make mutable elements inside immutable or turn group updates into atomic business transactions**.

### 20.5. N → 1 Can Be Associative Yet Non-Commutative

String concatenation is associative yet order-dependent:

```java
String joined = Stream.of("A", "B", "C")
        .reduce("", String::concat);
// "ABC".
```

Switching to an unordered source or an unordered collector can break `"ABC"`. Document **ordering requirements**, not just associativity.

### 20.6. Side Effects in Mappers Break Parallel Reasoning

```java
List<Long> audit = new ArrayList<>();

contributions.parallelStream()
        .map(c -> {
            audit.add(c.lineTotalCents());
            return c;
        })
        .count();
```

This combines **non-thread-safe shared mutable state** with relying on callback counts that `count` may optimize away. Never use this to verify all lines were processed. When complete auditing is required, design a **separate I/O step** with locking/idempotency and error channels.

## 21. Testing Cardinality and Data Conservation

A test checking only that final revenue equals `6000` is insufficient to prove the pipeline is right. One line might be double-counted and another dropped while the sum happens to match.

### 21.1. Test Matrix for the Three Shapes

| Shape | Input | What to Verify |
|---|---|---|
| 1 → 1 | `[A, B, A]` | Output has **3 occurrences**, including duplicate codes |
| 1 → 0..1 | `[2, 3, 4]`, even filter | `[2, 4]`, no invented elements |
| 1 → 0..N | 3 orders with 2/2/0 lines | Total output **4 lines**, right order and provenance |
| N → 1 | `[1000, 2000, 1500, 1500]` | Sum `6000` |
| N → G | `[A, B, A, C]` | Exactly **3 SKUs**, `A` holds 2 lines |
| N → 1 per SKU | `A` with qty 2 and 3 | Qty for `A` is **5**, not 2 |
| Empty group | No orders/lines | Empty `Map`, total 0 |
| Duplicate key retention | Two lines with `A` | No lost money/revenue |
| Single-line overflow | `2 × Long.MAX_VALUE` | Fails accurately |
| Total overflow | `MAX + 1` | Fails, does not wrap negative |

### 21.2. Occurrence Conservation Invariant

If each `Order` holds `k_i` `Line`s and each `Line` produces one `Contribution` with no filtering or errors:

\[
|\operatorname{Contribution}|
=\sum_i |Order_i.lines|.
\]

In the example:

\[
4=2+2+0.
\]

A thorough test checks **element counts and element lists**, not just a final sum.

### 21.3. Money and Quantity Conservation Invariants

When every `Line` is assigned exactly one SKU without overflow and merges are valid:

\[
\sum_{c\in Contributions}c.amount
=
\sum_{s\in SKU}Totals[s].amount.
\]

Similarly:

\[
\sum_{c\in Contributions}c.quantity
=
\sum_{s\in SKU}Totals[s].units.
\]

These two invariants are independent: a bug can sum money right while dropping quantity or vice versa.

### 21.4. Group Invariants

For every SKU `s`:

\[
lineCountsBySku[s]
=|\{c:c.sku=s\}|.
\]

And:

\[
totalsBySku[s].amountCents
=\sum_{c.sku=s}c.lineTotalCents.
\]

For SKU `A` in the example: `lineCounts[A] = 2`, `totals[A].amount = 2500`, `units = 5`.

### 21.5. Expected Values Must Be Independent

Computing `expected` using `buildReport` itself and comparing against `buildReport` only verifies repeated execution. Compute `expected` by hand on a small fixture or use an **independent reference implementation**, such as a loop with exact addition.

### 21.6. Domain Property-Based Testing

Several properties can be generated automatically:

- `map(f)` on a stable, fully consumed source **preserves size**.
- `filter(p)` never outputs more elements than the source.
- `flatMap(Order::lines)` produces line count equal to the **sum of sublist lengths**.
- `groupingBy(sku)` gives group list sizes summing to `Contribution` count.
- Summing per-group amounts equals the grand total.
- Adding an `Order` **with no `Line`s** leaves total revenue and SKU maps unchanged, while increasing order count.
- Splitting one `Line` into two `Line`s with the same SKU and equal total quantity/amount preserves SKU totals and grand total **if unit price matches, arithmetic does not overflow, and rounding does not differ**, while increasing line count.
- Permuting `Order`s can alter `Contribution` encounter order without **changing totals** when merges are associative in the non-overflowing range.

In testing, separate **valid inputs** from **inputs expected to fail**. Never feed values beyond `long` and treat `Math.addExact` throwing as a collector bug.

### 21.7. Testing Ownership, Not Just Unmodifiable Wrappers

A `List` may block edits via its API while still backing onto a mutable source view. In our example:

1. `Order` copies its `Line` source list.
2. `Contribution` and `ProductTotal` are immutable values.
3. `Report` copies `List`/`Map` into fresh structures and wraps them unmodifiable.

Test mutating the **original `List` after construction**; try mutating the returned `List`/`Map`; and inspect child elements. A **shallow copy** is insufficient if child objects remain mutable.

### 21.8. "Adding a Zero-Price Line" Property Must Specify What Stays Constant

Adding a zero-price `Line` with quantity `3`:

- **Revenue** is unchanged.
- **Total units** increase by `3`.
- **Line count** increases by `1`.
- **Distinct SKU count** increases if it is a new SKU.

This is a classic illustration of why multiple aggregate metrics **cannot be treated as the same many-to-one operation**.

## 22. Refactoring Loops into Pipelines Without Changing Cardinality

An imperative implementation can be crystal clear:

```java
List<Contribution> contributions = new ArrayList<>();

for (Order order : orders) {
    for (Line line : order.lines()) {
        contributions.add(Contribution.from(order, line));
    }
}
```

This is a **nested loop**:

- Outer loop: each `Order`.
- Inner loop: each `Line` in the `Order`.
- Each `Line` maps to one `Contribution`.

### 22.1. Equivalent Stream Version

```java
List<Contribution> contributions = orders.stream()
        .flatMap(order -> order.lines().stream()
                .map(line -> Contribution.from(order, line)))
        .collect(Collectors.toList());
```

Cardinality-wise, both produce `\sum_i k_i` `Contribution`s, preserving Order IDs per source when `Order`/`Line` are stable. The `Stream` version highlights the **one-to-many expansion**; the loop version is easy to step through while constructing each `Contribution`.

### 22.2. Mistake: Using Only `map`

```java
List<List<Contribution>> nested = orders.stream()
        .map(order -> order.lines().stream()
                .map(line -> Contribution.from(order, line))
                .collect(Collectors.toList()))
        .collect(Collectors.toList());
```

Output is a **List of Lists**, not `List<Contribution>`. That is fine if the business wants **one group of contributions per `Order`**, yet wrong if callers expect a flat list.

### 22.3. Mistake: Taking `findFirst` from Each Order

```java
List<Contribution> onlyFirst = orders.stream()
        .map(order -> order.lines().stream()
                .findFirst()
                .map(line -> Contribution.from(order, line)))
        .filter(Optional::isPresent)
        .map(Optional::get)
        .collect(Collectors.toList());
```

This is **1 `Order` → 0..1 `Contribution`**, not 1 `Order` → all `Line`s. With two orders of two lines each, output has only **2 `Contribution`s**, losing two order lines.

### 22.4. Mistake: `distinct` on SKU Before Summing

```java
List<String> uniqueSkus = contributions.stream()
        .map(Contribution::sku)
        .distinct()
        .collect(Collectors.toList());
```

`uniqueSkus = [A, B, C]` keeps only codes, losing units and revenue per SKU. It cannot serve as a **revenue report**.

### 22.5. Mistake: `toMap` Without Specifying Duplicate Policy

```java
Map<String, Long> totals = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents));
```

On the sample data, duplicate key `A` **throws an exception**. When fixing it, never blindly pick `(old, new) -> new` just to make it compile; ask the business: **total revenue, latest price, or representative line?**

### 22.6. Reading Pipelines as Data Shape Transformations

Annotate every step yourself:

```text
OrderList
  | Stream (traverse source)
  | flatMap (0..N Lines/Order)
  | map (1 Contribution/Line)
  | collect (detailed List)
  |
  +-- group/merge (1 ProductTotal/SKU)
  +-- reduce (1 grand total)
```

If you cannot state the shape and type after each stage, the pipeline may have grown too abstract to test reliably.

## 23. Connection to Functor, Monad, and Fold

You do not need category theory to use Java Streams, yet these concepts clarify **why different operators exist**.

### 23.1. `map`: Transforming Values Inside a Context

For a container `F<A>`, `map` applies `A → B` to produce `F<B>` while preserving container shape:

\[
\operatorname{map}:(A\rightarrow B)
\rightarrow(F<A>\rightarrow F<B>).
\]

`List.map` (conceptually expressed via `Stream.map`) preserves occurrence count in a fully consumed pipeline; `Optional.map` preserves **presence/absence**. In theory, types with `map` obeying identity and composition laws are modeled as **Functors**.

### 23.2. `flatMap`: Callback Producing a Result Already in Context

A function:

\[
f:A\rightarrow F<B>
\]

applied via `flatMap` yields:

\[
F<A>\rightarrow F<B>
\]

instead of `F<F<B>>`. On `List`/`Stream`, it **concatenates subcontainers**; on `Optional`, it **avoids nested `Optional`s**; on `Future`, it **flattens a future-returning stage** per its own contract.

### 23.3. `reduce`/`fold`: Collapsing Structure into a Value

`fold` expresses how to **combine elements** using an operation:

\[
\operatorname{fold}:\;F<A>\times B\times(A\times B\rightarrow B)
\rightarrow B
\]

from a general perspective. In Java Streams, `reduce` overloads and collectors carry specific contracts for identity, accumulator, and combiner.

### 23.4. Laws Do Not Hold Automatically Just Because of Method Names

Java does not encode "pure function" in `Function`. A `map` calling a clock, a `flatMap` performing I/O, or a `reduce` mutating shared state cannot be reasoned about via pure mathematical laws. **Verify actual callback behavior and container contracts.**

### 23.5. Do Not Conflate Contexts

`List`/`Stream` yields **0..n results**; `Optional` yields **0..1 value**; `CompletableFuture` represents **an asynchronous completion that can succeed or fail**. All share conceptual `map`/`flatMap` operations, yet timing, errors, cancellation, and resources **differ markedly**.

## 24. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Calling every transformation `map` | Confusing 1→1 with 1→N and N→1 | Read signatures and cardinality |
| `map(Order::lines)` expecting a flat `List` | Type is `List<List<Line>>` | `flatMap` or keep groups intentionally |
| `flatMap` dropping Order ID | Lost provenance | Build context-carrying value before flattening |
| `distinct` instead of summing revenue | Drops lines and quantities | `groupingBy`/`toMap` merge |
| `toMap` without merge on duplicate keys | `IllegalStateException` | Explicit duplicate policy |
| Merging "keep last" without time ordering | Drops valid records | Sum/group or select by version |
| Grouping on unnormalized SKUs | One SKU splits into multiple groups | Canonicalize at boundary |
| Using null keys for invalid data | NPE / lost meaning | Validation or `Unknown` type |
| Filtering lines instead of group totals | Drops groups with high totals | Group first, then filter groups |
| Counting lines as units sold | Wrong unit reported | `count` vs. `sum(quantity)` |
| Using `int`/`double` carelessly for money | Overflow / precision error | Appropriate numeric type and unit |
| `sum()` ignoring overflow | Silent wraparound on money | `Math.addExact` / suitable `Money` |
| `reduce` with shared mutable identity | Parallel bugs / duplicate corruption | Proper `collect` contract |
| Updating external `Map` in parallel `forEach` | Races and corrupt state | Proper collector/ownership |
| Using `peek` for auditing | Callbacks may not run as expected | Separate shell I/O |
| Reusing a consumed `Stream` | `IllegalStateException` | Open fresh `Stream` or materialize |
| Unrecognized `m × n` Cartesian product | Memory/CPU explosion | Keyed/indexed join |
| Filtering errors via `Optional.empty` | Report silently misses rows | `Validation`/`Result` |
| Materializing every stage "for readability" | Extra lists/GC/multiple passes | Materialize only with reason |
| Blindly replacing sequential `Stream` with parallel | Different order/effects, not guaranteed faster | Verify laws, benchmark workload |

### 24.1. One Bug Can Corrupt Multiple Metrics at Once

If two `A` lines are merged by **keeping the last row**:

```text
A: 1000
A: 1500
=> A: 1500
```

Grand total revenue might still be `6000` if computed separately, while SKU `A`'s total is `1500` instead of `2500`. The system now shows **two inconsistent numbers**. A conservation invariant ("sum of group totals equals grand total") catches this bug immediately.

### 24.2. Side Effects Make Transformations Hard to Compose

If a mapper both computes prices and updates a cache or DB, reusing it in another pipeline can **write data multiple times**. Place I/O in the **imperative shell**, use the pure core to build immutable `Contribution`/`ProductTotal` values, and run a publish/commit step with explicit error and idempotency contracts.

## 25. Hands-On Practice: Lesson Tags

**Problem statement.** Each lesson has multiple tags. We need to count how many times each tag appears, **without removing repeated occurrences**, and **ignoring lessons with no tags**. Tags are normalized with `trim` and `toLowerCase(Locale.ROOT)` per the example's contract; blank tags are dropped.

Data:

```text
Lesson("L1", ["Java", " FP "])
Lesson("L2", ["java", "Streams"])
Lesson("L3", [])
Lesson("L4", ["FP", "fp"])
```

### 25.1. Analyzing Cardinality Before Coding

| Stage | Input | Output |
|---|---:|---:|
| Lesson | 4 | 4 Lessons |
| `flatMap(tags)` | 4 Lessons | 6 tag occurrences |
| `map(normalize)` | 6 tags | 6 normalized tags |
| `filter(notBlank)` | 6 tags | 6 tags (for sample input) |
| `groupingBy(tag, counting())` | 6 tags | 3 groups |

In the sample data: `java = 2`, `fp = 3`, `streams = 1`. Both `"FP"` and `"fp"` in the same `Lesson` are **counted twice** as specified; if the requirement changed to "number of lessons containing each tag", you would deduplicate **within each `Lesson`** before flattening, not `distinct` across the entire pipeline.

### 25.2. Clean and Expressive Java 8 Code

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class LessonTagCounts {
    static final class Lesson {
        final String id;
        final List<String> tags;

        Lesson(String id, List<String> tags) {
            this.id = Objects.requireNonNull(id, "id");
            this.tags = Collections.unmodifiableList(
                    new ArrayList<>(
                            Objects.requireNonNull(tags, "tags")));
            for (String tag : this.tags) {
                Objects.requireNonNull(tag, "tag");
            }
        }
    }

    static String normalizeTag(String raw) {
        return raw.trim().toLowerCase(Locale.ROOT);
    }

    static Map<String, Long> countTags(List<Lesson> lessons) {
        Objects.requireNonNull(lessons, "lessons");
        return Collections.unmodifiableMap(
                lessons.stream()
                        .flatMap(lesson -> lesson.tags.stream())
                        .map(LessonTagCounts::normalizeTag)
                        .filter(tag -> !tag.isEmpty())
                        .collect(Collectors.groupingBy(
                                tag -> tag,
                                TreeMap::new,
                                Collectors.counting())));
    }

    public static void main(String[] args) {
        List<Lesson> lessons = Arrays.asList(
                new Lesson("L1", Arrays.asList("Java", " FP ")),
                new Lesson("L2", Arrays.asList("java", "Streams")),
                new Lesson("L3", Collections.<String>emptyList()),
                new Lesson("L4", Arrays.asList("FP", "fp"))
        );
        Map<String, Long> counts = countTags(lessons);
        if (!Long.valueOf(3).equals(counts.get("fp"))
                || !Long.valueOf(2).equals(counts.get("java"))
                || !Long.valueOf(1).equals(counts.get("streams"))
                || counts.size() != 3) {
            throw new AssertionError(counts);
        }
        System.out.println("PASS: " + counts);
    }
}
```

Save `LessonTagCounts.java` and run:

```bash
javac -encoding UTF-8 LessonTagCounts.java
java LessonTagCounts
```

Expected output:

```text
PASS: {fp=3, java=2, streams=1}
```

### 25.3. Extension Exercise: Counting Distinct Lessons per Tag

Change the requirement to:

> Each tag is counted **at most once per Lesson**, even if the Lesson contains both `"FP"` and `"fp"`.

Then place `distinct()` **after normalization yet inside each Lesson's tag stream**:

```java
Map<String, Long> distinctLessonCounts = lessons.stream()
        .flatMap(lesson -> lesson.tags.stream()
                .map(LessonTagCounts::normalizeTag)
                .filter(tag -> !tag.isEmpty())
                .distinct())
        .collect(Collectors.groupingBy(
                tag -> tag,
                TreeMap::new,
                Collectors.counting()));
```

The result becomes `fp = 2` (`L1` and `L4`), `java = 2`, `streams = 1`. Placing `distinct()` **after the outer `flatMap`** keeps each tag only once across the whole dataset, making every count `1` — **changing cardinality at the wrong scope**.

### 25.4. Why Does This Example Matter?

With the exact same operators—`map`, `filter`, `flatMap`, `distinct`, and `groupingBy`—the placement of a single `distinct` changes the question being answered:

- **Count tag occurrences:** no `distinct`.
- **Count lessons having a tag:** `distinct` within each `Lesson`.
- **List unique tags:** `distinct` across the entire source.

There is no single "right" pipeline until the **counting unit** is defined. That is the essence of distinguishing one-to-one, one-to-many, and many-to-one in report design.

### 25.5. Acceptance Criteria

A solid solution must:

1. State accurate data types and cardinality at each stage.
2. Handle `Lesson`s with empty tag `List`s.
3. Normalize tags before comparing/matching keys.
4. Distinguish total **tag appearances** from total **Lessons per tag**.
5. Not use `peek`/external counters instead of collectors.
6. Include tests for duplicate tags within the same `Lesson` and across different `Lesson`s.
7. Define policies for `null` tags and concurrent mutation of input lists.

## 26. Self-Check Exercises

The questions below ask you to distinguish **transformation shapes**, **counting units**, **aggregation scopes**, and **associativity laws**. Predict output types and counts before reading the solutions.

**Question 1.** Does "one-to-one" in this lesson mean an **injective** function in mathematics? Give a counterexample.

**Question 2.** With `List<Integer> xs = [3, 4, 5]`, how many outputs does `xs.stream().map(x -> x % 2)` produce when fully collected? Which value repeats?

**Question 3.** Does `filter(x -> x > 0)` have shape 1→1 or 1→0..1? For source `[-2, 0, 3, 4]`, what is the output?

**Question 4.** Given three Orders with line counts `[2, 2, 0]`, what type and outer element count does `map(Order::lines)` produce?

**Question 5.** For the same three Orders, how many `Line`s does `flatMap(o -> o.lines().stream())` produce? What is the general formula?

**Question 6.** Why doesn't `map(Order::lines)` automatically turn `List<List<Line>>` into `List<Line>`?

**Question 7.** If an Order has `0` Lines, what is its contribution to `flatMap`'s output?

**Question 8.** Given quantities `[2, 1, 3, 2]`, distinguish `count()` from `sum(quantity)`.

**Question 9.** Given amounts `[1000, 2000, 1500, 1500]`, what is the grand total? At what scope is this N→1 transformation operating?

**Question 10.** Given SKUs `[A, B, A, C]`, how many groups does `groupingBy(sku)` yield? How many `Contribution`s remain across all group `List`s?

**Question 11.** How do `groupingBy(sku)` and `groupingBy(sku, counting())` differ in result type and meaning?

**Question 12.** On `[A:1000, B:2000, A:1500]`, how does `Collectors.toMap(key, value)` without a merge function behave?

**Question 13.** If using merge `(first, later) -> first`, what is the result for `A`? Why is this not revenue aggregation?

**Question 14.** If using merge `Math::addExact` per SKU, what is the result for `A`? When does addition throw an error?

**Question 15.** `distinct()` on SKU list `[A, B, A, C]` yields `[A, B, C]`. Why can't it replace `groupingBy` when total quantity is needed?

**Question 16.** Are SKUs `" a "` and `"A"` guaranteed to merge into the same key in `HashMap<String, ...>`? What should be done?

**Question 17.** Can a `TreeMap` with a case-insensitive comparator treat two Strings with unequal `equals` as the same key? What is the risk?

**Question 18.** A `groupingBy` classifier returns `null`. Should `null` be used as a default error group in Java 8?

**Question 19.** What does `reduce(0, Integer::sum)` return on `[2, 3, 4]`? What if identity is changed to `1`?

**Question 20.** What type and value does `reduce(Integer::max)` return on an empty `Stream`?

**Question 21.** Given `a = 10, b = 3, c = 2`, compare `(a - b) - c` with `a - (b - c)`. What does this imply about reducing with subtraction?

**Question 22.** How do associativity and commutativity differ? Which property does string concatenation satisfy?

**Question 23.** With `Math.addExact`, why must we define a non-overflowing range, and why do **non-negative** amounts aid merge reasoning?

**Question 24.** Why is `LongStream.sum()` insufficient when reports require **failing on overflow**?

**Question 25.** `collect(toList())` returns one `List` object; can it be called N→1 like summing money?

**Question 26.** Should you use `reduce(new ArrayList<>(), accumulator.add, combiner.addAll)` to build a `List` in parallel? Explain.

**Question 27.** Between filtering individual lines `amount >= 2000` before grouping and filtering group totals `sum >= 2000` after grouping, is SKU `A` with `1000 + 1500` kept?

**Question 28.** With `m` customers and `n` products, how many outputs does a `flatMap` pairing all combinations create? What is the main performance issue?

**Question 29.** How does joining via a `Map`-indexed key reduce cost compared to scanning the entire partner set per row?

**Question 30.** Does `Stream.map` guarantee side effects inside a mapper run once per element when the terminal is `count()` or `findFirst()`?

**Question 31.** After calling `once.count()`, can the same `Stream` `once` be used to `collect`? What is the right approach?

**Question 32.** Is `parallelStream().forEach(c -> hashMap.merge(...))` safe? Is swapping in a concurrent collection enough to prove business correctness?

**Question 33.** An `Optional.empty()` indicates a parse failure; the system must list every validation error. Should you simply use `filter(Optional::isPresent)` and drop bad rows?

**Question 34.** Does Java 8 have `Optional.stream()`? How can a `0..1` `Optional` be expanded into a `Stream`?

**Question 35.** With 3 Orders and 4 Lines, adding an Order with no Lines changes which metrics and leaves which unchanged?

**Question 36.** Adding a Line with quantity `3` and unit price `0` changes revenue, units, line count, and distinct SKU count how?

**Question 37.** In the tag exercise, `["Java", " FP "]`, `["java", "Streams"]`, `[]`, `["FP", "fp"]` yield what total occurrences for `fp` and `java`?

**Question 38.** If counting only **the number of Lessons containing a tag** (at most once per Lesson), where must `distinct` be placed? Why is source-wide `distinct` wrong?

**Question 39.** A problem needs **one total per Order**, without needing a list of all Lines. Should we flatten everything and drop Order IDs, or aggregate within each Order while keeping IDs? Explain.

**Question 40.** List at least six questions to answer before choosing `map`, `flatMap`, `reduce`, or `groupingBy` in a real report.

<details>
<summary>Answers and Explanations</summary>

1. No. Here 1→1 means **each input element produces exactly one output element**, without requiring injectivity. `x % 2` maps both `3` and `5` to `1`.
2. Three outputs `[1, 0, 1]`, with `1` appearing twice. `map` preserves occurrence counts when fully consumed and does not deduplicate.
3. It is `1→0..1` because each input is either kept or dropped. Output `[3, 4]`.
4. `List<List<Line>>` with **3 sublists**, of lengths `2, 2, 0`. `map` keeps the outer layer.
5. **4 Lines**. General formula `L = Σ_i k_i` where `k_i` is the line count of Order `i`; empty orders contribute `0`.
6. Because the mapper returns a **`List`** and `map` places the entire `List` as one element of the outer stream. Opening contents requires `flatMap` (or a separate `flatten` step).
7. **0** elements. `flatMap` does not invent a placeholder for an Order with no Lines.
8. `count() = 4` is **line count**; `sum(quantity) = 8` is **units sold**. Do not mix units.
9. **6000 cents**, an N→1 operation **across the entire** `Contribution` list, not a per-SKU total.
10. **3 groups** `A, B, C`, yet the group `List`s still hold **4 `Contribution`s** total, including both `A` rows.
11. `groupingBy(sku)` returns `Map<String, List<Contribution>>`, keeping per-group details; `groupingBy(sku, counting())` returns `Map<String, Long>`, giving only line count per group.
12. **Throws `IllegalStateException` on duplicate key `A`** under the non-merging overload. It does not silently overwrite earlier entries.
13. `A` gets **1000** in the sample traversal order, discarding `1500`. This is "keep a representative", not aggregating both transactions.
14. `A` equals **2500**. `Math.addExact` throws `ArithmeticException` if the sum exceeds `long` range.
15. `distinct` strips repeated occurrences by equality, losing quantities and amounts of duplicate lines. Summing quantities requires adding per SKU.
16. No. Raw strings `" a "` and `"A"` are not equal. Normalize/canonicalize at boundaries per domain contract, or use a `Sku` type with proper equality.
17. Yes, because `TreeMap` uses its comparator for key equivalence. If the comparator disagrees with `equals` or domain rules, keys can merge unexpectedly; verify business semantics and migration impact.
18. No. Java 8 `groupingBy` can throw when a classifier returns `null`. Validate inputs or represent Unknown with a meaningful key type; do not hide errors in `null`.
19. `9`. Identity `1` produces `10`, which is wrong because `1` is not the additive identity.
20. `Optional<Integer>` holding **empty** when the `Stream` is empty; there is no built-in identity for `max`.
21. `(10 − 3) − 2 = 5`, whereas `10 − (3 − 2) = 9`. Subtraction is **not associative**, making it unsafe to regroup arbitrarily in parallel reduction.
22. Associativity means regrouping parentheses does not change the result; commutativity means swapping operand order does not change the result. String concatenation is **associative**, yet not commutative.
23. `Math.addExact` can throw if intermediates overflow. With non-negative units/amounts whose final total fits in `long`, no subgroup sum ever exceeds the final total, keeping merging associative on the valid domain; totals exceeding range raise an error rather than wrapping.
24. `LongStream.sum()` uses ordinary `long` addition, silently wrapping on overflow per primitive semantics. Use `reduce(0L, Math::addExact)` or wider numeric types per contract.
25. It returns **one container**, yet that container holds **N elements** (including duplicates). In collection shape, it is unlike collapsing N rows into one scalar sum; distinguish Java object count from inner element count.
26. No. A mutable identity mutated by the accumulator violates `reduce` contracts, especially in parallel. Use `collect(Collectors.toList())` or a custom `Collector` with proper supplier/combiner.
27. Filtering lines: both `1000` and `1500` fail, so `A` is excluded. Grouping first then filtering groups: `A`'s total is `2500`, so `A` **is kept**.
28. **`m × n` pairs**. Materialization can require `O(mn)` time and space, which blows up when both sources are large.
29. Building an index once and looking up each `Line` by key avoids comparing all `m × n` pairs. Handle duplicate keys, missing matches, and index build cost.
30. No. `findFirst` short-circuits, `count` can optimize away mapper evaluation where allowed, and lazy callbacks do not run if the pipeline is never consumed.
31. No. A consumed `Stream` cannot be reused; open a new `Stream` from a stable source, materialize a `List`, or use a multi-metric collector.
32. `HashMap` is unsafe under concurrent updates. A concurrent map addresses low-level update races, yet **does not automatically guarantee order, merge rules, overflow handling, idempotency, or transactions**; use a contract-clear collector.
33. Not if all errors must be reported. `Optional.empty` drops error reasons and `filter` discards rows; use `Validation`/`Result` carrying error details and an accumulation policy.
34. `Optional.stream()` arrived in Java 9. In Java 8, use `filter(Optional::isPresent).map(Optional::get)` or `flatMap(o -> o.isPresent() ? Stream.of(o.get()) : Stream.empty())`.
35. Order count rises from 3 to 4; Line/`Contribution` count, total revenue, total units, and the SKU `Map` stay unchanged, assuming the new order is truly empty with no external side effects.
36. Revenue stays unchanged; units increase by `3`; line count increases by `1`; distinct SKU count increases if it is a new code, or stays unchanged if the SKU already exists.
37. `fp = 3` (`L1` has one, `L4` has two); `java = 2` (`L1` and `L2` each have one); `streams = 1`. Normalize then group.
38. `distinct()` must sit **inside each Lesson's inner tag stream**, after normalization and before outer flattening. Source-wide `distinct` leaves only one occurrence per tag globally rather than counting Lessons per tag.
39. Aggregate at the **per-Order** scope and keep Order IDs; flattening everything and dropping IDs loses the ability to report by order unless provenance is carried and regrouped properly.
40. For example: (1) How many outputs (0, 1, n) can each input yield? (2) Must duplicates and encounter order be preserved? (3) Is the counting unit lines, items, SKUs, or money? (4) Aggregate globally or per key? (5) How are keys normalized/compared? (6) How are overflow, `null`, and invalid inputs handled? (7) Is provenance needed? (8) Are identity/associativity and ownership guaranteed for parallel runs?

</details>

## 27. Key Takeaways

- **1 → 1 (`map`):** each element produces one new value. Preserves **occurrence count** when fully traversed; does not require distinct outputs (injectivity).
- **1 → 0..1 (`filter`):** keeps or drops each element by predicate. Not an aggregation, and dropped items are not automatically errors.
- **1 → 0..N (`flatMap`):** expands each element into a subcollection/substream and concatenates them. Output can be empty, equal to, or larger than input; watch provenance and `m × n` expansion risks.
- **N → 1 (`reduce`):** combines multiple values into **one result** via a combiner, requiring a proper identity element, associativity, and arithmetic/error contracts.
- **N → 1 per key (`groupingBy`/`toMap` merge):** each SKU gets one group or total, while overall output remains a **multi-key `Map`**. Distinguish **per-group** from **collection-wide**.
- **`count` differs from `sum(quantity)` and `sum(amount)`.** State units and aggregation scope explicitly; never conflate Order count, Line count, SKU count, and units sold.
- **Duplicates require a policy.** `distinct` drops duplicates; `groupingBy` retains members; `toMap` needs a merge function on duplicate keys to aggregate.
- **Stage ordering changes meaning:** filtering rows before grouping differs from filtering group totals after grouping; `distinct` inside each inner stream differs from source-wide `distinct`.
- **Pure functions and immutable data aid reasoning.** Avoid I/O inside mappers, avoid mutating shared accumulators in parallel streams, and do not rely on callback counts that optimizations can elide.
- **Test conservation invariants:** flattened line count equals sum of subcollection lengths, sum of group revenues equals grand total, sum of per-SKU units equals total units; test boundaries, errors, and empty inputs.

When approaching a new pipeline, start with two questions: **"How many outputs does each input element produce?"** and **"If aggregating, which elements are combined by what key and unit?"** Answering accurately before picking `map`, `flatMap`, `reduce`, or `groupingBy` leads to collection designs that are clear in meaning, conserve data faithfully, and can be tested and optimized on solid foundations.
