# Cartesian Products and Expanding Multi-Axis Data Combinations

A clothing store sells shirts in three colors, two sizes, and two packaging styles. To inspect **every possible variant**, we pair **each color** with **each size**, and then with **each packaging style**. That yields \(3\times2\times2=12\) configurations. A test suite faces a similar problem: combining three browsers, two login methods, and four permission levels to cover scenarios. In data processing, generating all such combinations is modeled by the **Cartesian product**.

Writing one loop over a single list is straightforward. Yet when inputs span multiple sources, carry constraints, or grow in dimensionality, we must understand:

- Does a **combination** here distinguish positional order?
- Can inputs contain duplicates, and should multiplicity be preserved?
- When should we **materialize the entire output list**, and when should we **lazily iterate** one tuple at a time?
- How do we express products with `map`, `flatMap`, or higher-order functions?
- Why can output counts explode rapidly as the **product of source sizes**?
- How can early filtering, upfront counting, or switching to a **join** avoid generating millions of useless tuples?

This lesson belongs to the **Collection Transformations** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module builds functional programming thinking: pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, and reasoning about side effects and software trade-offs. The Cartesian product cleanly demonstrates **composing transformations across multiple data sources** using functions returning fresh structures, while illustrating why a **cost model** must accompany semantics.

Primary examples use **Java 17** with `List`, `record`, `Stream`, `flatMap`, `BiFunction`, and immutable types. SQL and TypeScript comparisons distinguish Cartesian products from conditional joins and lazy generators. Standalone programs include filenames; short snippets belong in appropriate classes and imports as described; broken examples are explicitly marked *anti-pattern*. No external FP library is needed.

## Learning Objectives

After this lesson, you will be able to:

1. Define the Cartesian product \(A\times B\) of two sets and recognize elements as **ordered pairs**.
2. Compute product cardinality: \(|A\times B|=|A||B|\) for finite sets, and \(\prod_i |A_i|\) across multiple axes.
3. Distinguish **mathematical set products** from traversing two `List`s that may contain duplicates.
4. Implement two-source products using **nested loops** and `Stream.flatMap`.
5. Explain why plain `map` yields nested structures while `flatMap` flattens into one stream of pairs.
6. Determine traversal order—**outer axis slowest, inner axis fastest**—on ordered sources.
7. Handle **empty axes**, **zero axes**, `null`s, and result types accurately.
8. Write generic `cartesian` and `cartesianMap` helpers using `Pair<A,B>` and `BiFunction`.
9. Scale to three and \(k\) axes, designing immutable tuple/list outputs.
10. Distinguish **Cartesian product**, `zip`, combinations, permutations, cross joins, and equi-joins.
11. Recognize **combinatorial explosion** and estimate cardinality safely before allocating.
12. Choose appropriately among eager materialization, lazy streams, iterators/generators, and direct tuple consumption.
13. Push **independent** constraints before the product, while handling cross-axis constraints at the proper stage.
14. Explain algebraic laws such as empty annihilation, unit identity, distributivity over set union, and type differences when swapping axes.
15. Understand performance, ordering, short-circuiting, parallelism, mutable aliasing, and side effects.
16. Implement and verify a multi-option product configuration problem checking combination counts and valid values.

## 1. Cartesian Product in Mathematics

Given two sets \(A\) and \(B\), the Cartesian product is defined as:

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
\]

Each output element is an **ordered pair** \((a,b)\): position one comes from \(A\), position two from \(B\). For example:

\[
A=\{\mathrm{red},\mathrm{blue}\},\quad
B=\{S,M,L\}.
\]

Then:

\[
\begin{aligned}
A\times B=\{&
(\mathrm{red},S),(\mathrm{red},M),(\mathrm{red},L),\\
&(\mathrm{blue},S),(\mathrm{blue},M),(\mathrm{blue},L)\}.
\end{aligned}
\]

There are \(2\times3=6\) pairs: for each of the **2** choices along axis A, there are **3** independent choices along axis B.

### 1.1. Row–Column Grid

| Color / Size | S | M | L |
| --- | --- | --- | --- |
| Red | (Red,S) | (Red,M) | (Red,L) |
| Blue | (Blue,S) | (Blue,M) | (Blue,L) |

Each cell is **one pair**. A grid visualizes nested iteration: rows correspond to values of A, columns to values of B.

### 1.2. Ordered Pairs Are Not Two-Element Sets

\((a,b)\) and \((b,a)\) assign **distinct positional roles**. If A holds employee names and B holds roles, positions cannot be swapped arbitrarily.

```text
(employee="An", role="Reviewer")
        differs in role from
(role="Reviewer", employee="An")
```

\(A\times B\) and \(B\times A\) share the **same cardinality** when finite, yet generally differ in **pair type and domain meaning**. A bijection \((a,b)\leftrightarrow(b,a)\) maps between them without making them identical.

### 1.3. Cardinality Formula

For finite A and B:

\[
|A\times B|=|A|\cdot|B|.
\]

Consequences:

- If \(A=\varnothing\) or \(B=\varnothing\), then \(A\times B=\varnothing\).
- If each axis has one element, the product has one pair.
- Growing one axis scales total pairs proportionally.

This counts the **outputs that must be produced when fully enumerated**, excluding any extra cost inside callbacks or I/O.

## 2. Mathematical Sets, Lists, and Duplicate Data

Mathematical sets **contain no duplicates**. A Java `List`, however, is a sequence allowed to hold equal values at multiple indices. Looping over `List`s emits **a pair per occurrence** without deduplicating automatically.

### 2.1. Example: Two Lists with Duplicate Elements

```java
List<String> colors = List.of("red", "red");
List<String> sizes = List.of("S", "M");
```

Two nested loops produce four iterations:

```text
(red, S)
(red, M)
(red, S)
(red, M)
```

The **sequence length** is \(2\times2=4\), yet only **two distinct pairs by equality** exist. If inputs represent unique sets, deduplicate axes upfront or use a `Set` model with matching equality semantics.

### 2.2. Three Models to Distinguish

| Model | What Is Counted? | Order | Example |
| --- | --- | --- | --- |
| **Set product** | Distinct value pairs | Mathematically unordered | \(\{a\}\times\{1,2\}\) has 2 pairs |
| **List product** | Each positional occurrence pair | Defined by encounter order | `["a","a"] × [1,2]` yields 4 entries |
| **Bag/multiset product** | Preserves element multiplicity | Not necessarily ordered | Pair `(a,1)` has multiplicity 2 |

Never plug **distinct value counts** into \(|A\times B|=|A||B|\) and confuse that with List iteration counts; pick the cardinality model matching your data structure.

### 2.3. `distinct()` Changes the Problem

```java
List<String> uniqueColors = colors.stream()
    .distinct()
    .toList();
```

Now color choices shrink from 2 occurrences to 1 value. Deduplicating makes sense if the rule is "one variant per color," yet is wrong if duplicate lines represent **two distinct records with differing IDs** or separate trials. Do not call `distinct()` out of habit just to shrink output.

### 2.4. Value Equality Can Differ from Business Identity

Two records sharing `sku` and `size` match under `record.equals`, whereas two entities sharing a label yet differing in ID are independent choices. Deduplication rules must rely on **domain keys**, not display strings.

## 3. Real-World Use Cases for Cartesian Products

### 3.1. Product Variant Expansion

```text
Colors:  [red, blue, green]  (3)
Sizes:   [S, M]             (2)
Packs:   [box, bag]         (2)

Total = 3 × 2 × 2 = 12 variants
```

Each variant can carry a derived SKU, packaging config, price, or inventory rule. Yet the **theoretical** combination count can exceed the **valid** variants remaining after constraints (e.g., green has no size S).

### 3.2. Test Matrices

```text
Browser: [Chrome, Firefox, Edge]    (3)
Login:   [password, SSO]            (2)
Role:    [viewer, editor, admin]    (3)

3 × 2 × 3 = 18 test cases
```

A product fits when testing **every combination** is the goal. In larger systems, counts grow unwieldy, making sampling, pairwise coverage, or risk-based selection preferable over blindly running the full Cartesian product.

### 3.3. Scheduling and Slot Pairing

Crossing **day × timeslot × room** yields all candidate booking slots before filtering by room rules. This models the search space—it **does not guarantee availability at commit time**. Final availability still requires transactional verification at the source of truth.

### 3.4. Combining Multiple Configuration Feeds

Crossing **pricing rules × products**, **locales × templates**, or **feeds × adapters** builds multi-dimensional computations. However, when items from one feed only pair with matching keys in another, a **keyed join** or index lookup beats a full Cartesian product.

## 4. Java 17: Two-List Product via Nested Loops

A simple pair model:

```java
import java.util.Objects;

record Pair<A, B>(A left, B right) {
    Pair {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
    }
}
```

A pure boundary-safe helper (assuming inputs are not mutated concurrently):

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

static <A, B> List<Pair<A, B>> cartesian(
    List<? extends A> left,
    List<? extends B> right
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");

    List<Pair<A, B>> result = new ArrayList<>();
    for (A a : left) {
        for (B b : right) {
            result.add(new Pair<>(a, b));
        }
    }
    return List.copyOf(result);
}
```

Usage:

```java
List<Pair<String, String>> variants = cartesian(
    List.of("red", "blue"),
    List.of("S", "M", "L")
);

System.out.println(variants);
// [Pair[left=red, right=S], Pair[left=red, right=M],
//  Pair[left=red, right=L], Pair[left=blue, right=S],
//  Pair[left=blue, right=M], Pair[left=blue, right=L]]
```

### 4.1. Why Does Output Appear in This Order?

The outer loop holds `a="red"` while the inner loop sweeps S, M, L. Then the outer loop advances to `"blue"` and the inner loop restarts. Because `List` sources carry encounter order, the output follows **positional lexicographic order**:

```text
for a in [red, blue]:
    for b in [S, M, L]:
        emit (a,b)

red-S → red-M → red-L → blue-S → blue-M → blue-L
```

This is an enumeration convention, **not** a mathematical rule claiming set products are ordered that way. If inputs are `HashSet`s, do not assume fixed output order.

### 4.2. `null` Policy

In the implementation above:

- Null `left` or `right` → `NullPointerException` via `requireNonNull`.
- Null element inside an axis → `Pair` constructor throws `NullPointerException`.
- Output via `List.copyOf` → structurally unmodifiable list.

These policies are **choices for this example**, not intrinsic properties of mathematical Cartesian products. Applications permitting null components must redesign the pair type and storage policy accordingly.

### 4.3. Structural Immutability Does Not Mean Deep Immutability

`Pair<A,B>` has `final` fields and `List.copyOf` locks the outer list, yet `A` and `B` can still be mutable objects. External mutations to those objects change what the pairs observe. With `String` or immutable value objects, values remain safely stable.

### 4.4. Time and Memory

For `m=left.size()` and `n=right.size()`:

- **Pair count:** \(m\cdot n\).
- **`Pair` allocations:** \(m\cdot n\).
- **Time:** \(\Theta(mn)\) assuming \(O(1)\) amortized list appends and pair creation.
- **Result memory:** \(\Theta(mn)\) pair objects/references, alongside shared `A`/`B` references.

When either axis is empty, pair count is 0. This eager helper **should not be used** when \(m n\) is too large for heap memory.

## 5. Java Streams: Nested `map` vs. Flattening `flatMap`

We can view the Cartesian product as:

1. For each `a`, produce a **list/stream of pairs** `(a,b)` across every `b`.
2. **Concatenate** the sub-streams into a single output stream.

### 5.1. Plain `map` Produces Nested Structures

```java
import java.util.List;

List<String> colors = List.of("red", "blue");
List<String> sizes = List.of("S", "M");

List<List<Pair<String, String>>> nested = colors.stream()
    .map(color -> sizes.stream()
        .map(size -> new Pair<>(color, size))
        .toList())
    .toList();
```

The type is `List<List<Pair<String,String>>>`: each color holds its own list of variants. This is a **grouped structure by color**, useful when an API needs nested groups, yet requiring flattening if a **flat list** of all pairs is desired.

### 5.2. `flatMap` Produces a Flat Stream of Pairs

```java
import java.util.List;

List<Pair<String, String>> flat = colors.stream()
    .flatMap(color -> sizes.stream()
        .map(size -> new Pair<>(color, size)))
    .toList();

System.out.println(flat.size()); // 4
```

Diagram:

```text
colors.stream()
    |
    +-- red  --> [red-S, red-M] --+
    |                            |
    +-- blue --> [blue-S,blue-M] -+
                                 |
                              flatMap
                                 |
                                 v
             [red-S, red-M, blue-S, blue-M]
```

`map` transforms each outer item **one-for-one**; `flatMap` expands each outer item into **0, 1, or more items** and flattens one level.

### 5.3. Never Reuse the Same `Stream` Instance Inside `flatMap`

```java
// ANTI-PATTERN — A Stream can only be consumed once.
//
// Stream<String> sizesStream = sizes.stream();
// colors.stream().flatMap(color ->
//     sizesStream.map(size -> new Pair<>(color, size))
// ).toList();
```

In Java, a `Stream` cannot be reused once consumed or linked to another pipeline. Always create a **fresh inner stream per outer item** via `sizes.stream()` inside the lambda. This rule is crucial when expanding multiple axes.

### 5.4. `flatMap` Does Not Snapshot Input Sources

Each inner stream reads from the same `List sizes`. No automatic `List.copyOf` happens per item, so avoid mutating source axes while streaming. When snapshot isolation is needed, copy the axes **upfront** before streaming.

### 5.5. Lazy Intermediate Operations

`flatMap` and `map` merely **describe the pipeline**; evaluation occurs only on terminal operations like `toList()`, `count()`, `findFirst()`, or `forEach()`. Calling `.limit(5)` can short-circuit after a handful of pairs depending on the pipeline/source/implementation without building all \(mn\) pairs.

Never place a side effect **expected to run exactly \(mn\) times** inside a mapper assuming every terminal behaves identically. Streams may short-circuit or optimize steps away.

## 6. Generalizing: Producing Any Result Type per Pair

We do not always want a `Pair<A,B>`. Often we want an SKU string, notification message, business record, or test parameter. Passing a **combiner function** makes this direct:

\[
\operatorname{productMap}:
List<A>\times List<B>\times(A\to B\to R)
\longrightarrow List<R>.
\]

The notation \((A\to B\to R)\) expresses a two-input combiner concept; in Java we use `BiFunction<A,B,R>`, without forcing currying.

### 6.1. `cartesianMap` Helper with Output Limit

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;

static <A, B, R> List<R> cartesianMap(
    List<? extends A> left,
    List<? extends B> right,
    BiFunction<? super A, ? super B, ? extends R> combine,
    int maxResults
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    Objects.requireNonNull(combine, "combine");
    if (maxResults < 0) {
        throw new IllegalArgumentException("Negative limit");
    }

    long count = Math.multiplyExact(
        (long) left.size(),
        (long) right.size()
    );
    if (count > maxResults) {
        throw new IllegalArgumentException(
            "Too many combinations: " + count
        );
    }

    List<R> result = new ArrayList<>((int) count);
    for (A a : left) {
        for (B b : right) {
            result.add(Objects.requireNonNull(
                combine.apply(a, b),
                "Combined value"
            ));
        }
    }
    return List.copyOf(result);
}
```

Usage:

```java
List<String> labels = cartesianMap(
    List.of("red", "blue"),
    List.of("S", "M"),
    (color, size) -> color + "-" + size,
    100
);
System.out.println(labels);
// [red-S, red-M, blue-S, blue-M]
```

### 6.2. Why Check Result Count Upfront?

For two Java `List`s, each size is an `int`. Casting to `long` **before multiplying** prevents 32-bit integer overflow:

```java
// Anti-pattern:
// int count = left.size() * right.size(); // Can overflow.

// Better:
long count = (long) left.size() * right.size();
```

While the product of two non-negative `int`s fits in `long`, allocating billions of objects exhausts heap well below `Integer.MAX_VALUE`. An explicit **business/resource budget** like `maxResults` matters far more than overflow checking alone.

`maxResults` caps **item count**, not byte size or execution time: each `R` could be large, and `combine` could be CPU- or I/O-heavy. Production APIs under SLAs should add time, payload-size, and cancellation guards.

### 6.3. Type Parameters Preserve Input–Output Relationships

`A` and `B` type the axes; `R` types the output elements. The compiler guarantees:

- `combine` accepts `A` and `B` (or supertypes).
- Produced outputs match `R`.
- `List<R>` flows downstream without casts.

This applies **parametric polymorphism** so one generic enumeration algorithm works across many domains without tangling combinatorial mechanics with business logic.

### 6.4. Combiner Functions May Be Impure

`combine` could send HTTP requests, log, read mutable fields, or throw exceptions. The type `BiFunction` **does not enforce purity**. When callbacks carry side effects:

- Eager materialization executes the callback across the helper's loop.
- If a callback throws mid-way, no result list is returned, yet **prior side effects are not rolled back automatically**.
- Retrying the product repeats already-executed effects.

FP designs generally prefer building **immutable execution plans** first, then letting an orchestration layer execute effects with transactions or idempotency.

### 6.5. Counting Upfront Does Not Eliminate Materialization Cost

Even when output count is **below `maxResults`**, allocating `count` objects can still overwhelm memory if `R` holds large subgraphs. For huge datasets, prefer a **lazy** iterator or a consumer callback API instead of materializing a full `List<R>`.

## 7. Complexity and Combinatorial Explosion

For two axes of sizes \(m\) and \(n\), total pairs are:

\[
N=m\cdot n.
\]

For \(k\) finite axes \(A_1,A_2,\ldots,A_k\):

\[
N=\prod_{i=1}^{k}|A_i|.
\]

If **every axis has \(q\) choices**, then:

\[
N=q^k.
\]

This **exponential growth in the number of axes** turns configuration generators and test builders into resource bottlenecks even when each axis looks tiny.

### 7.1. Scale Table to Feel the Numbers

| Axes \(k\) | Options per Axis | Total Combinations \(N\) |
| ---: | ---: | ---: |
| 2 | 3 | 9 |
| 4 | 3 | 81 |
| 8 | 3 | 6,561 |
| 12 | 3 | 531,441 |
| 15 | 3 | 14,348,907 |
| 20 | 3 | 3,486,784,401 |
| 10 | 5 | 9,765,625 |

With 20 axes of 3 options each, **total combinations exceed 32-bit signed `int`**. Even at one 8-byte reference per result, billions of outputs consume tens of gigabytes for references alone, before counting tuple instances, object headers, collections, and nested values.

### 7.2. Tuple Allocation Cost Depends on Axis Count

When each result is a \(k\)-element tuple, **copying tuples** independently takes \(\Theta(k)\) time and memory per combination. Thus:

\[
\text{Total time to construct all tuples}= \Theta(kN)
\]

assuming \(O(1)\) element reference copies and no expensive per-tuple combiner. Memory to store all tuples is likewise \(\Theta(kN)\) beyond source axes.

With two fixed axes, \(k=2\) is constant, usually written \(\Theta(mn)\).

### 7.3. You Cannot Produce \(N\) Records in Less Than \(N\) Work

If callers **genuinely require all \(N\) combinations**, any algorithm needs at least \(\Omega(N)\) emissions; if every emitted tuple writes out \(k\) fields, the lower bound reaches \(\Omega(kN)\). Optimizations can only:

- Reduce object allocation/retention overhead.
- Avoid generating combinations **disallowed by constraints**.
- Stream/yield items on demand.
- Count or aggregate **without enumerating** when only statistics are required.
- Switch algorithms to locate valid candidates directly.

No `flatMap` trick turns **materializing every pair** into \(O(m+n)\).

### 7.4. Exact Cardinality via `BigInteger` Without Overflow

```java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;

static BigInteger combinationCount(
    List<? extends List<?>> axes
) {
    Objects.requireNonNull(axes, "axes");
    BigInteger count = BigInteger.ONE;
    for (List<?> axis : axes) {
        Objects.requireNonNull(axis, "axis");
        count = count.multiply(
            BigInteger.valueOf(axis.size())
        );
    }
    return count;
}
```

Example:

```java
var axes = List.of(
    List.of("red", "blue"),
    List.of("S", "M", "L"),
    List.of("bag", "box")
);

System.out.println(combinationCount(axes)); // 12
```

`BigInteger` computes products arbitrarily larger than `long`. The loop inspects axis **sizes only**, never enumerating tuples. Note that arithmetic cost grows with operand bit-width, so avoid assuming `BigInteger` multiplication is \(O(1)\) for astronomical numbers.

### 7.5. Any Empty Axis Makes the Product Empty

If even one axis has 0 choices, full configuration count is 0 **regardless of how huge other axes are**. Check for emptiness early to exit before allocating or expanding prefixes.

## 8. Expanding to Three Axes: Color × Size × Packaging

For three sources, outputs take the form of **ordered triples**:

\[
A\times B\times C
=\{(a,b,c)\mid a\in A,b\in B,c\in C\}.
\]

With 2 colors, 3 sizes, and 2 packaging options:

\[
2\cdot3\cdot2=12.
\]

### 8.1. Java `record Triple`

```java
record Triple<A, B, C>(A first, B second, C third) {}
```

### 8.2. Three Nested Loops

```java
List<String> colors = List.of("red", "blue");
List<String> sizes = List.of("S", "M", "L");
List<String> packages = List.of("bag", "box");

List<Triple<String, String, String>> variants =
    new java.util.ArrayList<>();

for (String color : colors) {
    for (String size : sizes) {
        for (String packaging : packages) {
            variants.add(new Triple<>(
                color, size, packaging
            ));
        }
    }
}

System.out.println(variants.size()); // 12
```

The **outermost** axis varies slowest; the **innermost** varies fastest. You can reorder loops to change grouping order, remembering that **observable output order changes accordingly**.

### 8.3. Nested `flatMap` and `map`

```java
List<Triple<String, String, String>> viaStream =
    colors.stream()
        .flatMap(color -> sizes.stream()
            .flatMap(size -> packages.stream()
                .map(packaging -> new Triple<>(
                    color, size, packaging
                ))))
        .toList();

System.out.println(viaStream.equals(variants)); // true
```

The first two `flatMap` stages expand color → size → packaging; the innermost `map` emits one `Triple` per packaging choice. Inner streams must be opened **fresh** on every lambda invocation.

### 8.4. When Axes Have Distinct Domain Types

```java
record Color(String name) {}
record Size(String code) {}
record Packaging(String code) {}

record Variant(Color color, Size size, Packaging pack) {}
```

`Variant` provides meaningful field names unlike `Triple<String,String,String>`. Generics excel for reusable helpers, while **domain outputs should name each dimension explicitly**.

### 8.5. Avoid Casting Every Axis to `Object`

`List<List<Object>>` accepts mixed types at the cost of erasing per-axis type safety. For fixed product shapes, use a typed record; for **dynamic** metadata-driven axes, either a uniform choice type `T` or a tagged `AxisValue` model works cleaner.

## 9. Product of \(k\) Axes: Extending Prefixes Step by Step

To scale to 3, 4, or 20 dynamic axes, accumulate a list of **chosen prefixes**.

Before processing any axis, there is **one empty prefix**:

```text
R0 = [[]]
```

At each axis, extend every existing prefix with every option in the new axis:

```text
Axis 1 = [red, blue]
R1 = [[red], [blue]]

Axis 2 = [S, M]
R2 = [[red,S], [red,M], [blue,S], [blue,M]]

Axis 3 = [bag, box]
R3 = [[red,S,bag], [red,S,box],
      [red,M,bag], [red,M,box],
      [blue,S,bag], [blue,S,box],
      [blue,M,bag], [blue,M,box]]
```

### 9.1. Why Initialize with `[[]]` Instead of `[]`?

Starting with `[]` leaves no prefix to extend, so even non-empty subsequent axes would yield zero results. The **identity element** for iterated product is *one empty choice tuple*, not *zero configurations*.

In mathematics, the **zero-axis** empty product is defined as containing **one empty tuple**, making fold/product algebra consistent:

\[
\prod_{i=1}^{0}|A_i|=1.
\]

This algebraic convention is helpful, though a store application might explicitly **reject zero axes** rather than returning an empty variant—state and enforce the domain policy clearly.

### 9.2. Implementing `productAll` with an Output Limit

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

static <T> List<List<T>> productAll(
    List<? extends List<? extends T>> axes,
    int maxTuples
) {
    Objects.requireNonNull(axes, "axes");
    if (maxTuples < 1) {
        throw new IllegalArgumentException(
            "maxTuples must be positive"
        );
    }

    // Check all axes before generating combinations.
    BigInteger count = BigInteger.ONE;
    boolean anyEmpty = false;
    for (List<? extends T> axis : axes) {
        Objects.requireNonNull(axis, "axis");
        if (axis.isEmpty()) {
            anyEmpty = true;
        }
        count = count.multiply(
            BigInteger.valueOf(axis.size())
        );
    }
    if (anyEmpty) {
        return List.of();
    }
    if (count.compareTo(
        BigInteger.valueOf(maxTuples)
    ) > 0) {
        throw new IllegalArgumentException(
            "Too many combinations: " + count
        );
    }

    // Identity element: one empty prefix.
    List<List<T>> prefixes = List.of(List.of());
    for (List<? extends T> axis : axes) {
        List<List<T>> next = new ArrayList<>();
        for (List<T> prefix : prefixes) {
            for (T value : axis) {
                List<T> tuple = new ArrayList<>(prefix);
                tuple.add(value);
                next.add(List.copyOf(tuple));
            }
        }
        prefixes = List.copyOf(next);
    }
    return prefixes;
}
```

Usage:

```java
List<List<String>> choices = List.of(
    List.of("red", "blue"),
    List.of("S", "M"),
    List.of("bag", "box")
);

List<List<String>> all = productAll(choices, 100);
System.out.println(all.size()); // 8
System.out.println(all.get(0)); // [red, S, bag]
System.out.println(all.get(7)); // [blue, M, box]
```

### 9.3. Empty Axis vs. Zero Axes

```java
System.out.println(
    productAll(List.of(), 100)
);
// [[]] — one empty tuple.

System.out.println(
    productAll(
        List.of(List.of("A"), List.<String>of()),
        100
    )
);
// [] — an empty axis yields no complete tuples.
```

Distinguishing **one empty tuple** from an **empty list of tuples** is essential for multi-dimensional APIs; confusing them breaks folds and configuration generators.

### 9.4. Correctness via Prefix Invariant

After processing the first \(j\) axes, the invariant holds:

> `prefixes` contains exactly the tuples picking one value from each of the first \(j\) axes, in the specified enumeration order.

**Base case:** for \(j=0\), there is one empty tuple. **Inductive step:** every prefix pairs with **every** item in axis \(j+1\), generating all tuples of length \(j+1\) without omissions or spurious elements. If any axis is empty, no complete tuples exist.

### 9.5. Cost of Iterated Prefix Expansion

If axes have sizes \(n_1,\ldots,n_k\) and final tuple count is \(P=\prod_i n_i\), step \(j\) creates \(\prod_{i=1}^{j} n_i\) prefixes of length \(j\) and copies them. Total time sums across **all prefix levels**:

\[
\sum_{j=1}^{k} O\!\left(
j\prod_{i=1}^{j} n_i
\right).
\]

With every \(n_i\geq1\), final tuple count is at least as large as any intermediate level, giving an upper bound of \(O(k^2P)\) for level-by-level materialization; when axes have \(\ge 2\) choices, exponential growth makes the final layer dominate closer to \(O(kP)\). No algorithm materializing all length-\(k\) tuples can write references in less than \(\Omega(kP)\) work.

Regarding memory: this implementation retains **two prefix generations** simultaneously per loop iteration; peak memory tracks the largest level and tuple length. Checking `anyEmpty` upfront prevents **generating millions of prefixes only to collapse to empty** when a late axis is empty.

## 10. Lazy Cartesian Product: Producing Tuples Only as Consumed

If 5 million combinations exist yet a UI renders only the top 20, materializing the whole list is wasteful. A **lazy iterator** tracks the **current index per axis** and constructs each tuple only on `next()`.

### 10.1. Mixed-Radix Counter

Suppose:

```text
A = [red, blue]
B = [S, M, L]
C = [bag, box]
```

Maintain indices:

```text
[i, j, k] initially = [0,0,0].

[0,0,0] -> red, S, bag
[0,0,1] -> red, S, box
[0,1,0] -> red, M, bag
[0,1,1] -> red, M, box
[0,2,0] -> red, L, bag
[0,2,1] -> red, L, box
[1,0,0] -> blue,S, bag
...
[1,2,1] -> blue,L, box
```

Increment the **last axis** first; on wrap-around, reset to 0 and **carry** leftward, like a multi-radix odometer whose digit bases equal each axis length.

### 10.2. Java 17 `Iterable<List<T>>` Implementation

Create `CartesianLazyDemo.java`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class CartesianLazyDemo {
    private CartesianLazyDemo() {}

    static <T> Iterable<List<T>> cartesianLazy(
        List<? extends List<? extends T>> axes
    ) {
        Objects.requireNonNull(axes, "axes");

        // Snapshot structure of each axis once.
        List<List<T>> copied = new ArrayList<>();
        for (List<? extends T> axis : axes) {
            copied.add(List.copyOf(
                Objects.requireNonNull(axis, "axis")
            ));
        }
        List<List<T>> snapshot = List.copyOf(copied);

        return () -> new Iterator<>() {
            private final int[] positions =
                new int[snapshot.size()];
            private boolean available =
                snapshot.stream().noneMatch(List::isEmpty);

            @Override
            public boolean hasNext() {
                return available;
            }

            @Override
            public List<T> next() {
                if (!available) {
                    throw new NoSuchElementException();
                }

                List<T> tuple =
                    new ArrayList<>(positions.length);
                for (int axis = 0;
                     axis < positions.length;
                     axis++) {
                    tuple.add(snapshot.get(axis).get(
                        positions[axis]
                    ));
                }

                // Increment last axis first, carrying leftward
                // when reaching the axis size limit.
                boolean overflowed = true;
                for (int axis = positions.length - 1;
                     axis >= 0;
                     axis--) {
                    positions[axis]++;
                    if (positions[axis] <
                        snapshot.get(axis).size()) {
                        overflowed = false;
                        break;
                    }
                    positions[axis] = 0;
                }

                if (overflowed) {
                    available = false;
                }
                return List.copyOf(tuple);
            }
        };
    }

    public static void main(String[] args) {
        List<List<String>> axes = List.of(
            List.of("red", "blue"),
            List.of("S", "M"),
            List.of("bag", "box")
        );

        int seen = 0;
        for (List<String> tuple : cartesianLazy(axes)) {
            System.out.println(tuple);
            seen++;
            if (seen == 3) {
                break; // Never constructs the remaining 5 tuples.
            }
        }

        System.out.println("generated=" + seen); // 3
        System.out.println(
            cartesianLazy(List.<List<String>>of())
                .iterator()
                .next()
        ); // [] — one empty tuple.
        System.out.println("PASS");
    }
}
```

### 10.3. Edge-Case Verification of the Iterator

- **Zero axes:** `snapshot.size()==0`, `noneMatch` on an empty Stream returns true, emitting **one empty tuple**; then `overflowed=true`, terminating the iterator.
- **Empty axis:** `noneMatch(List::isEmpty)` returns false, so `hasNext()` is false immediately.
- **All axes non-empty:** emits tuples with the first axis varying slowest and the last fastest.
- **Calling `next()` after exhaustion:** throws `NoSuchElementException`, obeying the `Iterator` contract.
- **Iterating twice:** each `iterator()` call returns a fresh `Iterator` starting at index 0; no single-use `Stream` reuse issue arises.

### 10.4. Iterator Memory and Time

If total source items across axes equal \(S=\sum_i |A_i|\), snapshotting axis structure takes \(O(S)\) references plus \(O(k)\) index counters. Per `next()` call:

- Reading \(k\) items and building one length-\(k\) tuple takes \(O(k)\) time and \(O(k)\) memory for **the yielded tuple**.
- Counter increment takes worst-case \(O(k)\) and amortized less when the last axis has multiple options.
- **Does not retain previously emitted tuples** unless the caller keeps them.

If the caller collects everything into a `List`, total retained memory still scales as \(O(kP)\). Laziness **defers work**, rather than making full materialization free.

### 10.5. Snapshot Immutability Boundary

`List.copyOf(axis)` captures **structural snapshots of axes**, yet if `T` is mutable, element references remain shared. Using immutable `String`s keeps generated configurations value-stable.

### 10.6. When to Choose `Iterable` Over `Stream`?

`Iterable` lets callers iterate with `for-each`, exit early via `break`, and reopen fresh iterators. `Stream` shines for `map/filter/limit` composition, though a **single Stream instance is consumed once**. Pick the abstraction matching caller contracts rather than forcing every case into one pattern.

## 11. Adding Constraints: Filter Early or Filter Late?

Not all pairs or tuples are valid. Green might lack size XS, or a region might disallow a packaging style.

### 11.1. Independent Single-Axis Constraints

Suppose we have axes A and B, wanting `a` matching `p(a)` and `b` matching `q(b)`. Two options exist:

**Option 1:** take product first, then filter:

```java
List<Pair<String, Integer>> selected =
    cartesian(
        List.of("red", "blue", "green"),
        List.of(1, 2, 3, 4)
    ).stream()
        .filter(pair ->
            !pair.left().equals("green") &&
            pair.right() % 2 == 0
        )
        .toList();
```

**Option 2:** filter each axis first, then take product:

```java
List<String> colors = List.of("red", "blue", "green")
    .stream()
    .filter(c -> !c.equals("green"))
    .toList();

List<Integer> sizes = List.of(1, 2, 3, 4)
    .stream()
    .filter(n -> n % 2 == 0)
    .toList();

List<Pair<String, Integer>> selectedEarly =
    cartesian(colors, sizes);

System.out.println(selected.equals(selectedEarly)); // true
```

When predicates are pure and axis-independent, both produce the **same values in the same List traversal order**. Option 2 generates \(2\times2=4\) pairs instead of \(3\times4=12\).

### 11.2. Independent Filter Law

For pure \(p:A\to Boolean\) and \(q:B\to Boolean\):

\[
\{(a,b)\in A\times B\mid p(a)\land q(b)\}
=\{a\in A\mid p(a)\}\times\{b\in B\mid q(b)\}.
\]

Meaning: **push independent predicates down onto their source axis** before multiplying. In databases this is **predicate pushdown**, clarifying semantics while slashing intermediate cardinality.

### 11.3. Cross-Axis Constraints Cannot Be Pushed Fully to One Axis

```java
record Color(String name) {}
record Size(String code) {}

static boolean supported(Color color, Size size) {
    return !(color.name().equals("green")
        && size.code().equals("XS"));
}
```

`supported(color,size)` **depends simultaneously on both dimensions**; you cannot filter `colors` or `sizes` alone without losing valid pairs. Check as soon as both dependent values are bound:

```java
List<Pair<Color, Size>> valid = colorsTyped.stream()
    .flatMap(color -> sizesTyped.stream()
        .filter(size -> supported(color, size))
        .map(size -> new Pair<>(color, size)))
    .toList();
```

`colorsTyped` and `sizesTyped` are Lists defined by the caller. Placing `filter` **before constructing `Pair`** skips allocating invalid pair objects, though candidate pairs still get evaluated in general.

### 11.4. Pruning Across Multiple Axes

For \(A\times B\times C\), if `(a,b)` already violates compatibility so no `c` could succeed, **prune the entire subtree** before scanning `C`:

```java
for (A a : axisA) {
    for (B b : axisB) {
        if (!compatibleAB(a, b)) {
            continue;
        }
        for (C c : axisC) {
            if (compatibleABC(a, b, c)) {
                emit(a, b, c);
            }
        }
    }
}
```

This is **illustrative** pseudocode with hypothetical `A/B/C` types and `compatibleAB`/`emit` helpers. The core lesson is evaluating **conditions once their prefix dependencies are known** before expanding remaining axes.

### 11.5. Do Not Reorder Predicates Carrying Side Effects

If `p(a)` or `q(b)` logs, updates counters, reads a clock, or throws, pushing filters down alters **execution counts and order** relative to filtering generated pairs. The distributive law above governs **pure result sets**, not arbitrary side-effect traces.

### 11.6. Selectivity and Result Estimation

If A has \(m\) items and B has \(n\), filtering down to \(m'\) and \(n'\) shrinks raw pairs from \(mn\) to \(m'n'\). When a join predicate couples both axes, estimate condition **selectivity** to project output size; no universal constant says half will pass.

## 12. Operations Easily Confused with Cartesian Products

### 12.1. `zip`: Positional Pairing, Not All-Pairs

```text
A = [a,b,c]
B = [1,2]

Cartesian A×B:
(a,1),(a,2),(b,1),(b,2),(c,1),(c,2)
=> 3×2 = 6 pairs.

Zip(A,B):
(a,1),(b,2)
=> min(3,2) = 2 pairs under truncation policy.
```

`zip` may **truncate**, **pad**, or **fail on mismatched lengths** depending on the library; read the API carefully. Cartesian products pair **every** A with **every** B rather than aligning indices.

### 12.2. Combinations: Unordered Selection

Given set \(S=\{a,b,c\}\), choose 2 distinct elements **without regard to order**:

```text
Combinations of size 2:
{a,b}, {a,c}, {b,c}  => C(3,2)=3
```

Using \(S\times S\) produces \(3^2=9\) **ordered pairs allowing repeats**, including \((a,a)\), \((a,b)\), and \((b,a)\)—a different problem.

### 12.3. Permutations: Ordered Arrangements Without Reuse

With 3 distinct elements, ways to arrange all 3 equal \(3!=6\):

```text
(a,b,c), (a,c,b),
(b,a,c), (b,c,a),
(c,a,b), (c,b,a)
```

Whereas \(S^3=S\times S\times S\) has \(3^3=27\) tuples because **elements may repeat across positions**. Permutations require **distinct items across positions**.

### 12.4. Quick Comparison Table

| Operator | Rule | For \(n\) Distinct Elements |
| --- | --- | --- |
| Product \(S\times S\) | Ordered pairs, repeats allowed | \(n^2\) |
| Ordered pairs without repeats | \((a,b), a\neq b\) | \(n(n-1)\) |
| 2-combinations without repeats | Unordered subset \(\{a,b\}\) | \(\binom n2\) |
| 2-combinations with repeats | Allows \(\{a,a\}\) | \(\binom{n+1}{2}\) |
| Full permutations | Ordering all \(n\) distinct items | \(n!\) |
| Zip two Lists | Index-by-index pairing | Typically \(\min(m,n)\) with truncation |

Combination/permutation formulas assume **distinct** items and a clearly defined selection model. If duplicates appear in sources, define item identity and semantics before applying formulas.

## 13. Self-Product: Pairing a Source with Itself

A common need is pairing elements from one source: employee pairs for schedule conflict checks, point pairs for distances, or object pairs for comparisons.

### 13.1. All Ordered Pairs

```java
List<String> people = List.of("An", "Bình", "Chi");
List<Pair<String, String>> pairs =
    cartesian(people, people);
System.out.println(pairs.size()); // 9
```

Output includes `(An,An)`, `(An,Bình)`, `(Bình,An)`, etc.: both the **diagonal** and **both directions** appear.

### 13.2. Distinct People Only, Both Directions Preserved

```java
List<Pair<String, String>> directed = people.stream()
    .flatMap(a -> people.stream()
        .filter(b -> !a.equals(b))
        .map(b -> new Pair<>(a, b)))
    .toList();

System.out.println(directed.size()); // 6
```

If two people can share a name yet have distinct IDs, do not check "same person" using name equality: compare stable IDs or positions per domain rules.

### 13.3. Undirected Pairs Without Self-Pairs: Index Condition \(i<j\)

```java
List<Pair<String, String>> undirected =
    new java.util.ArrayList<>();
for (int i = 0; i < people.size(); i++) {
    for (int j = i + 1; j < people.size(); j++) {
        undirected.add(new Pair<>(
            people.get(i),
            people.get(j)
        ));
    }
}

System.out.println(undirected.size()); // 3
```

Index condition \(i<j\) emits each **pair of distinct positions** once, excluding `(An,An)` and reverse duplicates. Count equals \(\binom n2=n(n-1)/2\). Note that if two distinct indices store equal text values, equal-value pairs can still occur; deduplicate first if selecting by distinct value.

### 13.4. Undirected Pairs Allowing Self-Pairs: \(i\leq j\)

Changing `j=i+1` to `j=i` includes diagonal pairs, totaling \(n(n+1)/2\)—positional **combinations with replacement**. Choosing the right index bounds upfront avoids generating \(n^2\) pairs only to `distinct()` later.

## 14. SQL `CROSS JOIN` vs. `INNER JOIN`: Same Concept, Different Query Intent

In SQL, `CROSS JOIN` combines every row from the left source with **every row from the right source**. For tables of \(m\) and \(n\) rows, output row count is \(mn\), keeping duplicate rows under SQL's default bag semantics.

### 14.1. `CROSS JOIN` Example

```sql
SELECT
    c.color_code,
    s.size_code
FROM colors AS c
CROSS JOIN sizes AS s;
```

If `colors` has 3 rows and `sizes` has 4 rows, the result has 12 rows **before** any `WHERE`/`HAVING` filtering. Without `ORDER BY`, SQL **guarantees no row order**; never infer from Java nested loops that a database returns left rows sequentially with inner right rows.

### 14.2. With Cross-Axis Constraints: Joins

Suppose only combinations present in `supported_variants` are allowed:

```sql
SELECT
    c.color_code,
    s.size_code
FROM colors AS c
CROSS JOIN sizes AS s
WHERE EXISTS (
    SELECT 1
    FROM supported_variants AS v
    WHERE v.color_code = c.color_code
      AND v.size_code = s.size_code
);
```

Or express it as keyed joins when the support table lists valid pairs:

```sql
SELECT
    c.color_code,
    s.size_code
FROM supported_variants AS v
JOIN colors AS c
  ON c.color_code = v.color_code
JOIN sizes AS s
  ON s.size_code = v.size_code;
```

The two queries can differ in **row multiplicity** if duplicate rows exist or `supported_variants` is non-unique on `(color_code, size_code)`. Real systems need primary/unique keys and explicit set/bag goals before assuming equivalence.

### 14.3. SQL Optimizers Do Not Necessarily Materialize Full Cross Joins

Writing `CROSS JOIN ... WHERE ...` does not force the database to **materialize all \(mn\) rows** first. Optimizers can push predicates down, choose hash joins, nested loops, or index plans using statistics and constraints. Nonetheless, when the actual query output spans all pairs, **producing/streaming \(mn\) rows** remains a major cost.

### 14.4. Avoiding Accidental Cartesian Joins

Omitting a join predicate between two tables can blow up row counts from thousands to millions:

- State join conditions explicitly.
- Inspect estimated vs. actual row counts.
- Apply query bounds and pagination appropriately.
- Never assume `LIMIT 100` makes a query cheap: sorting or filtering may still scan huge intermediates.
- Include `ORDER BY` whenever consumers depend on row order.

### 14.5. SQL `NULL` and Java `null` Differ in Semantics

SQL uses three-valued logic for `NULL` comparisons; `JOIN ON a=b` typically rejects matching two `NULL`s under standard equality. Java `Objects.equals(null,null)` returns true. Translating set/join rules between Java and SQL requires careful alignment of **null semantics**, **bag vs. set multiplicity**, and **collation**.

## 15. Java 17 Case Study: Generating Product Variants and Filtering Invalid Configs

### 15.1. Business Context

A store offers products configured with:

- **Colors:** RED, BLUE, GREEN.
- **Sizes:** S, M.
- **Packaging:** BAG, BOX.
- **Base price:** 1,000 cents.
- Color BLUE adds 100 cents; GREEN adds 200 cents.
- Size M adds 50 cents.
- Packaging BOX adds 25 cents.

Raw Cartesian product produces \(3\times2\times2=12\) candidates. Two constraints apply:

1. GREEN does not support size S.
2. BOX is available only for size M.

Hence **8** valid variants remain:

| Color | Size | Packaging | Price (cents) |
| --- | --- | --- | ---: |
| RED | S | BAG | 1,000 |
| RED | M | BAG | 1,050 |
| RED | M | BOX | 1,075 |
| BLUE | S | BAG | 1,100 |
| BLUE | M | BAG | 1,150 |
| BLUE | M | BOX | 1,175 |
| GREEN | M | BAG | 1,250 |
| GREEN | M | BOX | 1,275 |

Our code should:

- **Never mutate** input lists.
- Use validated **records** for configuration values.
- Check a cardinality cap before enumerating candidates.
- Apply constraints **early at the right axis** to avoid constructing useless `Variant`s.
- Use integer cents with `Math.addExact` to catch overflow.
- Return a **structurally unmodifiable** list in deterministic encounter order.

### 15.2. Standalone Java 17 Program

Create `ProductVariantCartesianDemo.java`:

```java
import java.util.List;
import java.util.Objects;

public final class ProductVariantCartesianDemo {
    private ProductVariantCartesianDemo() {}

    record Color(String code, long extraCents) {
        Color {
            Objects.requireNonNull(code, "code");
            if (code.isBlank() || extraCents < 0) {
                throw new IllegalArgumentException("Invalid color");
            }
        }
    }

    record Size(String code, long extraCents) {
        Size {
            Objects.requireNonNull(code, "code");
            if (code.isBlank() || extraCents < 0) {
                throw new IllegalArgumentException("Invalid size");
            }
        }
    }

    record Packaging(String code, long extraCents) {
        Packaging {
            Objects.requireNonNull(code, "code");
            if (code.isBlank() || extraCents < 0) {
                throw new IllegalArgumentException("Invalid packaging");
            }
        }
    }

    record Policy(long baseCents, int maxCandidates) {
        Policy {
            if (baseCents < 0 || maxCandidates < 1) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    record Variant(
        Color color,
        Size size,
        Packaging packaging,
        long priceCents
    ) {
        Variant {
            Objects.requireNonNull(color, "color");
            Objects.requireNonNull(size, "size");
            Objects.requireNonNull(packaging, "packaging");
            if (priceCents < 0) {
                throw new IllegalArgumentException("Negative price");
            }
        }

        String sku() {
            return color.code() + "-" + size.code() +
                "-" + packaging.code();
        }
    }

    static boolean allowedColorSize(Color color, Size size) {
        return !(color.code().equals("GREEN") &&
            size.code().equals("S"));
    }

    static boolean allowedSizePackaging(
        Size size,
        Packaging packaging
    ) {
        return !packaging.code().equals("BOX") ||
            size.code().equals("M");
    }

    static Variant makeVariant(
        Policy policy,
        Color color,
        Size size,
        Packaging packaging
    ) {
        long extras = Math.addExact(
            color.extraCents(),
            Math.addExact(
                size.extraCents(),
                packaging.extraCents()
            )
        );
        long price = Math.addExact(
            policy.baseCents(), extras
        );

        return new Variant(
            color, size, packaging, price
        );
    }

    static List<Variant> generate(
        Policy policy,
        List<Color> colors,
        List<Size> sizes,
        List<Packaging> packages
    ) {
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(colors, "colors");
        Objects.requireNonNull(sizes, "sizes");
        Objects.requireNonNull(packages, "packages");

        // Upper bound prior to business filtering.
        long candidates = Math.multiplyExact(
            Math.multiplyExact(
                (long) colors.size(),
                (long) sizes.size()
            ),
            (long) packages.size()
        );
        if (candidates > policy.maxCandidates()) {
            throw new IllegalArgumentException(
                "Too many candidates: " + candidates
            );
        }

        return colors.stream()
            .flatMap(color -> sizes.stream()
                .filter(size ->
                    allowedColorSize(color, size)
                )
                .flatMap(size -> packages.stream()
                    .filter(packaging ->
                        allowedSizePackaging(size, packaging)
                    )
                    .map(packaging -> makeVariant(
                        policy, color, size, packaging
                    ))
                )
            )
            .toList();
    }

    public static void main(String[] args) {
        List<Color> colors = List.of(
            new Color("RED", 0),
            new Color("BLUE", 100),
            new Color("GREEN", 200)
        );
        List<Size> sizes = List.of(
            new Size("S", 0),
            new Size("M", 50)
        );
        List<Packaging> packages = List.of(
            new Packaging("BAG", 0),
            new Packaging("BOX", 25)
        );

        Policy policy = new Policy(1_000, 100);
        List<Variant> variants = generate(
            policy, colors, sizes, packages
        );

        if (variants.size() != 8) {
            throw new AssertionError("Expected 8 variants");
        }
        if (!variants.get(0).sku().equals("RED-S-BAG") ||
            !variants.get(7).sku().equals("GREEN-M-BOX")) {
            throw new AssertionError("Unexpected order");
        }

        for (Variant variant : variants) {
            if (!allowedColorSize(
                variant.color(), variant.size()
            ) || !allowedSizePackaging(
                variant.size(), variant.packaging()
            )) {
                throw new AssertionError("Invalid combination");
            }
            System.out.println(
                variant.sku() + " " + variant.priceCents()
            );
        }

        long total = variants.stream()
            .mapToLong(Variant::priceCents)
            .reduce(0L, Math::addExact);

        if (total != 9_075L) {
            throw new AssertionError("Unexpected total");
        }

        // Stream.toList() returns an unmodifiable List.
        try {
            variants.clear();
            throw new AssertionError("Expected unmodifiable List");
        } catch (UnsupportedOperationException expected) {
            // Success: List structure cannot be mutated.
        }

        System.out.println("candidateCount=12");
        System.out.println("validCount=8");
        System.out.println("priceSum=" + total);
        System.out.println("PASS");
    }
}
```

### 15.3. Running and Final Output

With JDK 17:

```bash
javac ProductVariantCartesianDemo.java
java ProductVariantCartesianDemo
```

The program prints the eight SKU/price lines matching the table, followed by:

```text
candidateCount=12
validCount=8
priceSum=9075
PASS
```

### 15.4. Pipeline Breakdown

```text
3 Color
   |
   +--> 2 Size
           |
           +-- filter allowedColorSize
           |
           +--> 2 Packaging
                   |
                   +-- filter allowedSizePackaging
                   |
                   +-- map -> Variant
                                |
                                v
                            8 results
```

For RED and BLUE, both sizes pass; among four `Size × Packaging` pairs only `S-BOX` fails, giving **3** variants per color. For GREEN, only M passes, giving **2** variants (BAG/BOX). Total \(3+3+2=8\).

### 15.5. Limitations of the Case Study

1. The `candidates` guard is a **conservative pre-filter cap**. It may reject huge input axes even when only a handful of configurations are valid; in such cases cap **valid emitted count**, apply stronger pruning, or query directly.
2. The program assumes **color, size, and packaging codes** are unique valid domain identifiers. Duplicate axis entries create duplicate SKUs; commercial catalogs need uniqueness checks.
3. Records store `String`s and primitives, acting as immutable values. Input `List`s must not be mutated concurrently during streaming; copy via `List.copyOf` at boundaries for snapshot safety.
4. Pricing depends solely on policy and the three axes, **ignoring** stock, time windows, shipping fees, or exchange rates. Additional dependencies must enter explicitly via inputs/snapshots.
5. Output lists all valid configurations per sample rules; it **does not** reserve inventory, guarantee stock at checkout, or handle transactions.
6. `Math.addExact` surfaces overflow loudly. `reduce(0L,Math::addExact)` avoids silent wrap-around of plain `long` addition.
7. Output order follows **Color → Size → Packaging** and input `List` encounter order. Replacing inputs with unordered `Set`s or calling `.unordered()` alters print order.

### 15.6. Why Does This Fit Functional Thinking?

**Validity rules** are factored into small testable predicates; `makeVariant` computes results purely from value objects; `flatMap` and `map` express multi-axis expansion declaratively. Generation never mutates input collections or global counters. While functional syntax aids reasoning, it **does not absolve** the developer from managing cardinality and overflow.

## 16. Generating Combinations in TypeScript Using Generators

JavaScript/TypeScript provides generator syntax `function*` with `yield`, building iterators that yield tuples lazily without full materialization.

### 16.1. Two-Axis Generator

```ts
function* cartesian<A, B>(
  left: readonly A[],
  right: readonly B[]
): Generator<readonly [A, B]> {
  for (const a of left) {
    for (const b of right) {
      yield [a, b] as const;
    }
  }
}

const gen = cartesian(
  ["red", "blue"],
  ["S", "M"]
);

for (const [color, size] of gen) {
  console.log(color + "-" + size);
}
// red-S, red-M, blue-S, blue-M
```

`readonly A[]` and `readonly [A,B]` enforce **compile-time** TypeScript constraints; they do not deep-freeze arrays or elements at JavaScript runtime. External mutations via aliases during iteration can still alter yielded items.

### 16.2. Multi-Axis Generator via Backtracking Recursion

```ts
function* productAll<T>(
  axes: readonly (readonly T[])[]
): Generator<readonly T[]> {
  const prefix: T[] = [];

  function* walk(index: number): Generator<readonly T[]> {
    if (index === axes.length) {
      yield [...prefix]; // Snapshot of one tuple.
      return;
    }
    for (const item of axes[index]) {
      prefix.push(item);
      try {
        yield* walk(index + 1);
      } finally {
        prefix.pop();
      }
    }
  }

  yield* walk(0);
}

const values = productAll([
  ["red", "blue"],
  ["S", "M"],
  ["bag", "box"]
]);

console.log(values.next().value); // ["red","S","bag"]
console.log(values.next().value); // ["red","S","box"]
```

`prefix` serves as an **internal mutable buffer**, while `yield [...prefix]` emits a fresh array per tuple so earlier yields do not get overwritten. `try/finally` ensures `prefix` pops cleanly if a consumer aborts early or leaves the loop.

### 16.3. Cost and Limitations

- Generators compute each tuple only when consumers call `next()`.
- Working space for the **prefix/call stack** is \(O(k)\) (excluding source axes, yielded tuples retained by caller, and runtime frame overhead).
- Full consumption still takes \(\Omega(kP)\) time when copying \(k\) items per tuple.
- For very large \(k\), recursive generators risk exceeding JavaScript call-stack depth; mixed-radix iterators avoid recursion stacks.
- Snapshot axes before constructing the generator if inputs might mutate; TypeScript `readonly` is not a snapshot.

### 16.4. Do Not Force Generators When a Full `List` Is Immediately Needed

If business logic needs **random access** to the \(i\)-th tuple or must sort/aggregate everything upfront, a generator saves little memory once materialized anyway. Choose abstractions based on consumer access patterns, not aesthetic "functional" syntax.

## 17. Algebraic Laws of Cartesian Products and List Caveats

Algebraic laws guide safe refactoring, provided we distinguish:

- **Set equality:** identical sets of distinct element values, ignoring order and multiplicity.
- **List equality:** two sequences with **identical length, positions, and `equals` values**.
- **Observable behavior:** callback invocation order, exceptions, side effects, mutable state, and evaluation timing.

A law holding for sets **does not automatically guarantee** identical List encounter order.

### 17.1. Empty-Set Law (Annihilator)

\[
A\times\varnothing=\varnothing,
\qquad
\varnothing\times B=\varnothing.
\]

Without an element from one side, no complete pair can exist. In Java:

```java
System.out.println(cartesian(
    List.of("A"), List.<Integer>of()
).isEmpty()); // true
```

If a helper executes callbacks on A even when B is empty, its observable effects differ from a **pure product**. Keep side effects out of positions whose call counts and order lack contracts.

### 17.2. Identity Element of Multi-Axis Products

**Zero axes** yield one empty tuple:

\[
\operatorname{product}()=\{()\}.
\]

With a single axis A:

\[
\operatorname{product}(\{()\},A)
\cong A
\]

via "appending A onto the empty tuple." \(\cong\) denotes **structural isomorphism**, not type identity in Java between a 1-element tuple and a bare `A`.

### 17.3. Associativity Up to Re-Grouping

\[
(A\times B)\times C
\cong A\times(B\times C).
\]

One side yields nested pairs `((a,b),c)`, the other `(a,(b,c))`; both represent the triple `(a,b,c)`. Yet in Java:

```java
Pair<Pair<String, Integer>, Boolean> leftGrouped =
    new Pair<>(new Pair<>("A", 1), true);

Pair<String, Pair<Integer, Boolean>> rightGrouped =
    new Pair<>("A", new Pair<>(1, true));
```

They have **incompatible Java types**. Direct comparison requires flattening both to `Triple<String,Integer,Boolean>`. Never assert `leftGrouped.equals(rightGrouped)` is true.

### 17.4. Swapping Axes Is a Bijection, Not Equality

\[
A\times B\cong B\times A
\]

via \((a,b)\mapsto(b,a)\). For `List`s, **enumeration order** also diverges:

```text
A=[a1,a2], B=[b1,b2]

product(A,B):
(a1,b1), (a1,b2), (a2,b1), (a2,b2)

product(B,A):
(b1,a1), (b1,a2), (b2,a1), (b2,a2)
```

Applying `map(swap)` to `product(A,B)` recovers the **same swapped pair values**, yet not necessarily in the same sequence order as `product(B,A)`. The bijection holds under **set semantics**; List order is an extra dimension.

### 17.5. Distributivity Over Set Union

\[
(A\cup B)\times C
=(A\times C)\cup(B\times C).
\]

Elements on the left belong to A or B and pair with every C. Under set semantics duplicates collapse; under List semantics duplicates stay.

### 17.6. Distributivity Over List Concatenation: Watch Which Side Splits

With list concatenation `++`:

```text
(A ++ B) × C
    =
(A × C) ++ (B × C)
```

holds **including order** for outer-first helpers. However:

```text
A × (B ++ C)
```

and

```text
(A × B) ++ (A × C)
```

**do not preserve identical order**. For `A=[a1,a2]`, `B=[x]`, `C=[y]`:

```text
A × [x,y]:
(a1,x),(a1,y),(a2,x),(a2,y)

(A×[x]) ++ (A×[y]):
(a1,x),(a2,x),(a1,y),(a2,y)
```

Both hold identical **pairs and multiplicities**, yet differ in encounter order. That explains why you must state which equality holds when applying set laws to Lists and Streams.

### 17.7. Result Laws Do Not Preserve Side-Effect Traces

If mappers have side effects, swapping axes changes **execution order**; pushing predicates down alters **invocation counts**. Algebraic equivalences apply cleanly only when functions are **pure** over stable values.

## 18. Property Testing: Cardinality, Ordering, Boundaries, and Laws

A Cartesian product implementation should be verified beyond pretty-printed demos using **explicit stated properties**:

1. Given two Lists of sizes \(m,n\), exactly \(m\times n\) pairs are emitted.
2. Every emitted tuple picks one item from each source.
3. Given ordered sources and sequential implementation, output follows outer/inner loop order.
4. Any empty axis produces an empty result.
5. Input List duplicates are retained according to **occurrence multiplicity**.
6. Generic helpers require no knowledge of domain types `A`/`B`.
7. With \(k\) axes, every emitted tuple has length \(k\).
8. Zero axes emit **one empty tuple** under the algebraic unit convention.
9. Resource limits trip **before materialization** per contract.
10. When snapshots are required, mutating inputs after iterator creation does not alter iterator **choice structure**.

### 18.1. Java 17 Program Checking Two-List Laws

Create `CartesianLawsDemo.java`:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;

public final class CartesianLawsDemo {
    private CartesianLawsDemo() {}

    record Pair<A, B>(A left, B right) {}

    static <A, B> List<Pair<A, B>> product(
        List<A> left,
        List<B> right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");

        List<Pair<A, B>> result = new ArrayList<>();
        for (A a : left) {
            for (B b : right) {
                result.add(new Pair<>(a, b));
            }
        }
        return List.copyOf(result);
    }

    static <T> List<T> concat(List<T> a, List<T> b) {
        List<T> out = new ArrayList<>(a);
        out.addAll(b);
        return List.copyOf(out);
    }

    static void same(
        Object actual,
        Object expected,
        String name
    ) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(
                name + ": expected=" + expected +
                ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        List<String> left = List.of("a", "b");
        List<Integer> right = List.of(1, 2, 3);

        List<Pair<String, Integer>> all =
            product(left, right);
        same(all.size(), 6, "cardinality");
        same(
            all,
            List.of(
                new Pair<>("a", 1),
                new Pair<>("a", 2),
                new Pair<>("a", 3),
                new Pair<>("b", 1),
                new Pair<>("b", 2),
                new Pair<>("b", 3)
            ),
            "encounter order"
        );

        same(
            product(List.<String>of(), right),
            List.of(),
            "empty left"
        );
        same(
            product(left, List.<Integer>of()),
            List.of(),
            "empty right"
        );

        // Distributivity holding under List order:
        // (A ++ B) × C = (A×C) ++ (B×C).
        List<String> partA = List.of("a");
        List<String> partB = List.of("b");
        same(
            product(concat(partA, partB), right),
            concat(
                product(partA, right),
                product(partB, right)
            ),
            "left concatenation"
        );

        // Duplicates preserved by List occurrence count.
        List<Pair<String, Integer>> repeated =
            product(List.of("a", "a"), List.of(1, 2));
        same(repeated.size(), 4, "list multiplicity");
        same(
            new HashSet<>(repeated).size(),
            2,
            "distinct pairs"
        );

        // Same values yet differing order:
        List<Pair<String, Integer>> first =
            product(left, List.of(1, 2));
        List<Pair<String, Integer>> second =
            concat(
                product(left, List.of(1)),
                product(left, List.of(2))
            );
        if (first.equals(second)) {
            throw new AssertionError(
                "Expected different encounter order"
            );
        }
        same(
            new HashSet<>(first),
            new HashSet<>(second),
            "same set of pairs"
        );

        System.out.println("ALL CARTESIAN CHECKS PASSED");
    }
}
```

Run with:

```bash
javac CartesianLawsDemo.java
java CartesianLawsDemo
```

Final output:

```text
ALL CARTESIAN CHECKS PASSED
```

### 18.2. Dedicated Multi-Axis Checks

For `productAll` taking 3 axes of sizes 2, 3, and 4, verify:

```text
count = 2*3*4 = 24
every tuple has length = 3
first tuple = [a1,b1,c1]
last tuple = [a2,b3,c4]
```

Construct concrete axes in the test, then verify edge cases:

- Empty axis 1 → 0 tuples.
- Empty axis 2 → 0 tuples.
- Empty axis list → one empty tuple (if matching contract).
- `maxTuples` below cardinality → throws **before allocating outputs**.
- Null inside an axis → throws per `List.copyOf` policy.

### 18.3. Property-Based Testing

Generate small random `List` pairs with a fixed seed and check:

\[
\operatorname{size}(\operatorname{cartesian}(A,B))
=\operatorname{size}(A)\operatorname{size}(B).
\]

For every in-bounds index \(i\) and \(j\), check:

\[
\operatorname{result}[i\cdot n+j]
=\bigl(A[i],B[j]\bigr)
\]

where \(n=|B|>0\) under outer-first traversal. This equation **specifies exact indexing order** and catches index-increment bugs. When \(n=0\), there are no valid indices \(j\) to test.

### 18.4. Testing Limits Without Generating Millions of Tuples

To test cardinality guards without hitting OOM, either mock `size()` consistently in a test harness or use `BigInteger` helpers over small axes stacked across enough dimensions to exceed the budget. Never crash heap just to demonstrate guard checks.

## 19. Filtering, Taking Top Few, and Searching the Product Space

Many use cases **do not need all of \(A\times B\)**:

- Find **one** valid pair.
- Take **at most N** pairs in order.
- Count pairs matching a predicate.
- Find the **highest-scoring** pair.
- Check whether **any** matching pair exists.

Choosing the right terminal operation avoids massive allocations.

### 19.1. Taking Only the First 5 Pairs

```java
List<String> colors =
    List.of("red", "blue", "green");
List<Integer> sizes =
    List.of(1, 2, 3, 4);

List<Pair<String, Integer>> five =
    colors.stream()
        .flatMap(color -> sizes.stream()
            .map(size -> new Pair<>(color, size)))
        .limit(5)
        .toList();

System.out.println(five);
// [Pair[left=red, right=1], ...,
//  Pair[left=blue, right=1]]
```

Because `List` sources are ordered and `flatMap` runs outer-first, the first five pairs are `red-1, red-2, red-3, red-4, blue-1`. `limit(5)` can short-circuit early without materializing all 12 pairs.

### 19.2. Does Any Valid Pair Exist?

```java
boolean exists = colors.stream()
    .anyMatch(color -> sizes.stream()
        .anyMatch(size ->
            color.equals("blue") && size == 3
        ));

System.out.println(exists); // true
```

Here we avoid allocating any `Pair` objects, short-circuiting once a match is found. `anyMatch` can short-circuit and does not promise calling every callback. When only existence is needed, it expresses intent much better than building all pairs and calling `contains`.

### 19.3. Counting Without Enumerating

With **no cross-axis constraints**, count is simply:

```java
long total = (long) colors.size() * sizes.size();
```

With a two-axis predicate, evaluate candidate pairs without allocating tuples:

```java
long countValid = colors.stream()
    .flatMap(color -> sizes.stream()
        .filter(size ->
            color.equals("blue") || size % 2 == 0
        ))
    .count();
```

Stream counting avoids creating `Pair`s, though it still generally evaluates \(O(mn)\) candidates. Algebraic structure, indexes, or joins can speed this up for structured predicates.

### 19.4. Finding the "Best Pair" May Require Full Search

Maximizing an arbitrary score function over pairs generally inspects every candidate. Monotonicity, sorting, branch-and-bound, or indexes can prune hopeless subtrees early. Never slap `limit` onto an enumeration before scoring when seeking a **global optimum**—it can discard the best pair.

### 19.5. Some Terminal/Intermediate Stages Break Laziness Expectations

Placing `sorted` before `limit` requires inspecting and buffering much or all of the stream to identify the smallest items; stateful intermediate stages buffer before emitting. Thus "`limit` in a Stream" does not guarantee \(O(limit)\) cost—inspect the **entire pipeline**.

## 20. Cartesian Products in Functor, Applicative, and Monad Thinking

The Cartesian product intuitively illustrates **branching over multiple choices**. In FP style, "a value having multiple possibilities" is commonly modeled by a structure like `List`.

### 20.1. `map` Transforms Each Choice

```java
List<Integer> values = List.of(1, 2, 3);
List<Integer> doubled = values.stream()
    .map(x -> x * 2)
    .toList();
```

`map` preserves one result per source item. In Functor terms, it lifts a function \(A\to B\) into `List<A>` to yield `List<B>`, expected to satisfy identity and composition laws.

### 20.2. `flatMap` Expands One Choice into Many

```java
List<Integer> numbers = List.of(1, 2, 3);
List<Integer> expanded = numbers.stream()
    .flatMap(x -> java.util.stream.Stream.of(
        x, -x
    ))
    .toList();

System.out.println(expanded); // [1, -1, 2, -2, 3, -3]
```

In a Cartesian product, each `a` expands into **every** `(a,b)` across B, which is why:

```java
aValues.stream()
    .flatMap(a -> bValues.stream()
        .map(b -> combine(a, b)))
```

arises so naturally. `aValues`, `bValues`, and `combine` come from the caller.

### 20.3. List Product as Combining Independent Choices

When A and B are **data-independent**, a product lifts a binary function over all pairs:

\[
\operatorname{lift2}(f,A,B)
=\{f(a,b)\mid a\in A,\ b\in B\}.
\]

This captures the **Applicative** intuition: combining values across contexts without B's choice set **depending on** A's selected value. `flatMap` goes further and supports **dependent** expansion:

```java
colors.stream()
    .flatMap(color -> sizesFor(color).stream()
        .map(size -> new Pair<>(color, size)))
```

`sizesFor(color)` is a caller domain helper. Because B varies with `a`, this is a **dependent expansion**, no longer a rectangular product \(A\times B\).

### 20.4. Applicative Does Not Mean Automatic Parallel Execution

Data-independent axes **enable** parallel evaluation, yet neither the signature nor `flatMap` guarantees the runtime runs in parallel. Parallelism requires an explicit execution model (schedulers, thread safety, ordering, cancellation, resource caps), and side-effecting callbacks can alter semantics if execution order changes.

### 20.5. List Monad Laws and Ordering

In languages featuring a List Monad, `flatMap` acts as **bind**, applying a choice-returning function and concatenating results. Identity and associativity hold cleanly when list concatenation order is respected. Java `Stream`, however, is a **one-shot**, lazy pipeline with resource lifecycles—do not casually equate laws on **List values** with guarantees about **Stream instances** across re-consumption.

### 20.6. When Are Higher-Level Abstractions Worth It?

For two or three small axes, nested loops or `flatMap` suffice. If building a library abstracting across multiple choice contexts (`List`, `Optional`, `Result`, `Future`), Applicative/Monad patterns clarify reusable combinators. Because Java 17 lacks direct higher-kinded type syntax `F<_>`, encoding full abstractions often yields verbose APIs. Prefer **clean, testable contracts** over abstractions added solely for terminology.

## 21. Ordering, Parallelism, Infinite Sources, and Side Effects

### 21.1. List Encounter Order in Sequential Streams

Given ordered `List` inputs and a sequential `flatMap` pipeline, `toList()` preserves encounter order: outer axis slowest, inner fastest. Switching inputs to unordered sets or calling `unordered()` removes that ordering guarantee.

### 21.2. Parallel Streams Forbid Ad-Hoc Shared Mutation

```java
// ANTI-PATTERN:
//
// List<Pair<String, Integer>> shared = new ArrayList<>();
// colors.parallelStream().forEach(color ->
//     sizes.forEach(size ->
//         shared.add(new Pair<>(color, size))
//     )
// );
```

`ArrayList` is unsafe under concurrent `add` calls—causing data races, lost writes, or structural corruption. In parallel streams, use proper **collectors/`toList` with stateless non-interfering mappers**, carefully weighing memory, order, and effect costs.

### 21.3. `forEach` and `toList` Have Different Ordering Contracts

On a parallel ordered Stream:

- `toList()` preserves encounter order when the pipeline has one, even though workers compute items concurrently.
- `forEach()` makes no encounter-order commitment for action execution.
- `forEachOrdered()` enforces ordering at the expense of parallelism.
- `findAny()` may return any matching item; `findFirst()` respects encounter order when defined.

Never rely on log order or counter increments inside parallel `forEach` as stable identifiers.

### 21.4. Infinite Sources and Fairness

Consider two infinite streams in a lazy loop:

```text
A = [0,1,2,3,...]
B = [0,1,2,3,...]

Nested product:
for a in A:
    for b in B:
        emit (a,b)
```

For `a=0`, the inner traversal of B **never ends**, so pairs with `a=1` never appear. Fairly enumerating **every pair** from two countably infinite streams requires **diagonal enumeration** (`i+j=0,1,2,...`) or another fair scheduling scheme.

Finite `List` APIs here do not hit this bug directly, yet it proves nested `flatMap` alone does not guarantee eventual reachability on infinite inputs.

### 21.5. Side Effects Break Safe Axis Swapping

```java
List<String> a = List.of("x", "y");
List<Integer> b = List.of(1, 2);

a.stream().flatMap(x -> b.stream().map(n -> {
    System.out.println(x + ":" + n);
    return new Pair<>(x, n);
})).toList();
```

Swapping axes and adjusting the callback preserves the **pair set**, yet changes **log order**. If callbacks send emails or write to a DB, reordering is no longer semantics-preserving. Keep transactional/retryable effects separate from data generation.

### 21.6. Some Stream Pipelines May Skip Invoking Mappers

`Stream.map` is lazy/intermediate. On sized sources like `List` followed by `.count()`, the runtime may compute size directly without executing `map` if prior steps preserve cardinality. `flatMap` alters sizes differently, yet the overarching rule stays the same: **never treat callback call counts as business metrics**.

### 21.7. Resource Lifecycles

If an axis is an I/O-backed `Stream` rather than an in-memory `List`:

- Who owns and closes the resource?
- Can every outer iteration safely reopen a fresh inner stream?
- Is the source replayable?
- Do exceptions or `limit` short-circuits close handles reliably?
- How are backpressure and cancellation handled?

Java `Stream` supports `onClose` and `try-with-resources` for resource streams, though not every source auto-closes on terminal completion. Manage resource **lifecycles explicitly** instead of turning resource streams into repeatedly consumed inner generators.

## 22. When Not to Build a Full Cartesian Product?

### 22.1. Keyed Equi-Join: Avoid Checking All \(m\times n\) Pairs

Suppose users need permissions matching their own team. Generating every `user × permission` pair and filtering `user.team == permission.team` wastes work. Group permissions by team upfront:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record User(String id, String team) {}
record Permission(String team, String action) {}

List<User> users = List.of(
    new User("u1", "A"),
    new User("u2", "B")
);
List<Permission> permissions = List.of(
    new Permission("A", "read"),
    new Permission("A", "write"),
    new Permission("B", "read")
);

Map<String, List<Permission>> byTeam =
    permissions.stream().collect(
        Collectors.groupingBy(Permission::team)
    );

List<Pair<User, Permission>> joined = users.stream()
    .flatMap(user ->
        byTeam.getOrDefault(
            user.team(), List.of()
        ).stream().map(permission ->
            new Pair<>(user, permission)
        )
    )
    .toList();

System.out.println(joined.size()); // 3, not 6.
```

Expected cost with good hashing:

- Building the group map: \(O(n)\) for \(n\) permissions, assuming constant average hash lookup.
- Scanning \(m\) users and emitting \(r\) matched pairs: \(O(m+r)\).
- Total typically \(O(m+n+r)\) instead of testing \(O(mn)\) pairs.

This is a **simple hash join**, not a full Cartesian product. Output still preserves multiplicity across multiple permissions per team or users per team.

### 22.2. Only Counting Needed

To count unconstrained candidates, compute \(\prod |A_i|\) with `BigInteger` without generating tuples. Under cross-axis constraints, per-key counts or combinatorial formulas can often count matches directly.

### 22.3. Only One Valid Configuration Needed

Try prefixes and stop at the first match using `findFirst`/`anyMatch` or backtracking—never build the full list just to pick element zero.

### 22.4. Sufficient Interaction Testing

With dozens of parameters, full products explode exponentially. **Pairwise testing** covers every pair of parameter values in a compact suite, though it is **not** exhaustive: bugs triggered by three-way interactions can slip through. Match coverage depth to risk.

### 22.5. Top-\(k\) Results

To find highest-scoring configurations, exploit score structure, branch-and-bound, priority queues, or indexes instead of generating everything. Note that arbitrary `.limit(k)` on enumeration order is **not** top-\(k\) by score.

### 22.6. Aggregating Without Enumerating

When pair value decomposes as \(f(a,b)=p(a)+q(b)\), total sum across all pairs simplifies to:

\[
\sum_{a\in A}\sum_{b\in B}
(p(a)+q(b))
=|B|\sum_{a\in A}p(a)
+|A|\sum_{b\in B}q(b).
\]

No need to materialize \(mn\) pairs. This holds for finite inputs with clean axis-separable arithmetic; for bounded `long` sums or per-item rounding policies, verify overflow/rounding equivalence carefully.

### 22.7. Decision Table

| Goal | Typical Best Approach |
| --- | --- |
| Need every tuple, small count | Nested loops or `flatMap(...).toList()` |
| Need every tuple, processed one at a time | Lazy iterator/generator or consumer callback |
| Need only first few tuples | Lazy stream + `limit` without blocking stateful stages |
| Need one valid tuple | `anyMatch` / `findFirst` / backtracking |
| Independent per-axis constraints | Filter each axis upfront |
| Prefix-based cross-axis constraints | Early pruning |
| Matching by key | Hash or index join |
| Need only cardinality | Multiply sizes / `BigInteger` |
| Need decomposable aggregate | Closed-form per-axis algebraic sum |
| Vast configuration space | Sampling / covering arrays / constraint solvers |

Optimize **only after defining the exact required output**. Fewer combinations that miss valid cases is not a valid optimization.

## 23. Common Misconceptions and Bugs

| Misconception / Anti-Pattern | Why It Fails | Correct Reasoning |
| --- | --- | --- |
| "Cartesian product concatenates two Lists." | Concatenation gives \(m+n\); product gives \(mn\). | Use nested iteration or `flatMap`. |
| "Cartesian product equals `zip`." | `zip` aligns positions. | Product pairs every combination. |
| "\((a,b)=(b,a)\) because values match." | Pairs are ordered. | Positions carry distinct roles. |
| "A×B has a single canonical mathematical order." | Sets are unordered. | Encounter order comes from containers/loops. |
| "Equal-size axes yield the same product." | Element values differ. | Sizes govern count only, not content. |
| "List duplicates collapse automatically." | Lists keep multiple occurrences. | Use Sets/`distinct` only when domain wants it. |
| "A List product yields \(mn\) **distinct** values." | Duplicate inputs create equal pairs. | Occurrence count differs from distinct count. |
| "An empty axis still keeps the other axis's items." | No complete pair can form. | \(A\times\varnothing=\varnothing\). |
| "Zero axes equals one empty axis." | Unit `[[]]` differs from `[]`. | Distinguish zero axes from an empty axis. |
| "`map` automatically flattens nested lists." | `map` wraps one result per outer item. | Use `flatMap` for flat streams. |
| "You can reuse `Stream<B>` inside an inner lambda." | Java Streams are one-shot. | Open fresh `bList.stream()` per outer item. |
| "Swapping `flatMap` for `map` keeps types the same." | Nesting depth changes. | Track `Stream<Stream<R>>` vs. `Stream<R>`. |
| "Any `flatMap` is pure." | Callbacks can mutate state or run I/O. | Purity depends on the callback. |
| "`Stream.toList` and `List.copyOf` handle nulls identically." | `toList` permits null; `copyOf` throws. | Design explicit null policy. |
| "`record` deep-copies generic fields." | Records retain references. | Use immutable nested values or defensive copies. |
| "`final List` cannot mutate through aliases." | `final` locks only the variable reference. | Enforce immutability/ownership. |
| "Adding axes grows tuples linearly." | With \(q\) options per axis, growth is \(q^k\). | Estimate cardinality upfront. |
| "`int` always suffices for combination counts." | \(2^{31}\) overflows `int`; many axes overflow `long`. | Use `long` or `BigInteger` appropriately. |
| "No integer overflow means enough heap." | Counts below `Integer.MAX_VALUE` can still OOM. | Enforce explicit resource budgets. |
| "Lazy iterators make full output fit in \(O(k)\) memory." | Collecting everything still takes \(O(kP)\). | Separate working space from retained output. |
| "`limit(5)` always takes \(O(5)\) work." | Upstream `sorted` or rare filters can scan all. | Analyze the full pipeline. |
| "`count()` lets a mapper audit every pair." | Short-circuiting/sizing optimizations may skip calls. | Put audits at explicit effect boundaries. |
| "Post-product and pre-product filters are always identical." | Side effects, exceptions, and cross-axis predicates differ. | Push down only pure independent predicates. |
| "Joint A/B rules can filter A in isolation." | Some B options may work with an A while others fail. | Filter once all dependencies are bound. |
| "Running `distinct()` after product guarantees proper uniqueness." | Can drop distinct entities sharing display fields. | Define domain identity first. |
| "Self-product excludes diagonal pairs." | Diagonal \((a,a)\) is included. | Filter indices or IDs explicitly. |
| "Self-product gives unordered pairs." | Both \((a,b)\) and \((b,a)\) appear. | Use `i<j` for unordered distinct positions. |
| "Permutations allow reusing items across slots." | Standard permutations forbid repetition. | Products allow repetition; permutations restrict it. |
| "SQL `CROSS JOIN` always builds a huge temp table." | Optimizers push predicates and rewrite plans. | Inspect query plans and output cardinality. |
| "SQL `CROSS JOIN` guarantees Java loop row order." | SQL promises no order without `ORDER BY`. | Add `ORDER BY` when order matters. |
| "Omitting a join condition adds just a few rows." | Output explodes to \(m\times n\). | Verify join keys and cardinality. |
| "Hash joins are always fastest regardless of data." | Hashing overhead, skew, and tiny tables vary. | Measure actual plans and workloads. |
| "Adding `parallel()` speeds up small products." | Thread/merge overhead dominates. | Benchmark and protect shared state. |
| "Shared `ArrayList.add` is safe when lambda captures `final`." | `final` reference does not synchronize writes. | Use collectors or per-worker buffers. |
| "Nested infinite streams explore fairly." | Infinite inner loops starve outer steps beyond index 0. | Use diagonal/fair enumeration when needed. |
| "Nulls behave identically in Java tuples and SQL joins." | Java `Objects.equals` vs. SQL 3-valued `NULL` differ. | Define explicit null semantics. |
| "Checking output `size` proves product correctness." | Missing or swapped pairs can pass count checks. | Test indices, values, duplicates, and emptiness. |
| "Set product laws preserve exact List order." | Distribution/commutativity reorder elements. | Distinguish set equality from sequence equality. |
| "A valid configured variant guarantees checkout stock." | Operational inventory races concurrently. | Re-verify at commit/transaction time. |
| "Independent axes mean Applicative runs in parallel." | Data independence does not imply scheduling. | Parallelism is an execution choice. |

## 24. Practice Exercises with Solutions

Exercises progress from definitions and counting to writing pipelines, constraints, and resource reasoning. Short snippets reuse `Pair`, `cartesian`, `productAll`, or records introduced earlier; place them inside an appropriate scope/imports if executing. Huge counts **do not require materializing tuples**.

### Exercise 1 — Enumerating a Small Two-Set Product

Given \(A=\{x,y\}\) and \(B=\{1,2,3\}\), write \(A\times B\) and its size.

**Answer:**

\[
A\times B=\{(x,1),(x,2),(x,3),
(y,1),(y,2),(y,3)\}.
\]

There are \(2\times3=6\) pairs. They are ordered; you cannot flip \((x,1)\) to \((1,x)\) and keep the same typed pair.

### Exercise 2 — One Empty Axis

Given `A=List.of("red","blue")` and `B=List.<String>of()`, how many elements does `cartesian(A,B)` have?

**Answer:** 0. B provides no elements to complete a pair. Likewise `cartesian(B,A)` is empty.

### Exercise 3 — Duplicate Occurrences

```java
List<String> a = List.of("x", "x");
List<Integer> b = List.of(1, 2);
```

**Question:** How many items does the List product produce, and how many **distinct pairs by equality** exist?

**Answer:** 4 emitted items: `x-1, x-2, x-1, x-2`. Only 2 distinct pairs exist. Using a Set product over unique values gives 2 pairs.

### Exercise 4 — Encounter Order

```java
List<String> a = List.of("A", "B");
List<Integer> b = List.of(10, 20);
```

**Question:** With A outer and B inner, what is the output order?

**Answer:** `(A,10), (A,20), (B,10), (B,20)`. Outer axis varies slowest.

### Exercise 5 — Product vs. `zip`

```text
A = [a,b,c]
B = [1,2]
```

**Question:** How many outputs do product and truncating `zip` produce?

**Answer:** Product gives \(3\times2=6\). Truncating `zip` gives \(\min(3,2)=2\) pairs: `(a,1), (b,2)`. Never use `zip` to check all pairs.

### Exercise 6 — `map` vs. `flatMap` Types

```java
var a = List.of("red", "blue");
var b = List.of("S", "M");
var nested = a.stream()
    .map(x -> b.stream()
        .map(y -> new Pair<>(x, y))
        .toList())
    .toList();
```

**Question:** What is the structural type of `nested`?

**Answer:** `List<List<Pair<String,String>>>`—one inner List per color. Replace outer `map` with `flatMap` and drop the inner `.toList()` to obtain flat `List<Pair<String,String>>`.

### Exercise 7 — Reusing a Consumed `Stream`

```java
Stream<String> inner = sizes.stream();
colors.stream()
    .flatMap(color -> inner.map(size ->
        new Pair<>(color, size)))
    .toList();
```

**Question:** What goes wrong?

**Answer:** `inner` is a **one-shot** `Stream` consumed on the first color and illegal to reuse for subsequent colors. Open `sizes.stream()` freshly inside the lambda per color (assuming `colors`/`sizes` exist in scope).

### Exercise 8 — Generic Result Type

Given `List<Color> colors`, `List<Size> sizes`, and:

```java
BiFunction<Color, Size, Variant> make;
```

**Question:** With `cartesianMap`, what is the return type?

**Answer:** `List<Variant>`, matching type parameter `R=Variant` inferred from `A=Color`, `B=Size`, and `make`'s return type (`Variant` being a caller-defined domain type).

### Exercise 9 — Zero Axes

**Question:** Under the lesson's convention, what does `productAll(List.of(), 100)` return vs. `productAll(List.of(List.of()), 100)`?

**Answer:** **Zero axes** returns `[[]]`: one empty tuple. **One empty axis** returns `[]`: zero tuples. The outer List sizes differ (1 vs. 0).

### Exercise 10 — Three Axes

There are 2 colors, 3 sizes, and 4 packaging styles. What is the cardinality?

**Answer:** \(2\times3\times4=24\) tuples. Storing each as a 3-element list holds 72 element slot references across the 24 tuples before counting collection headers.

### Exercise 11 — High Dimensionality

15 independent feature flags each have 3 states. How many total configurations exist?

**Answer:** \(3^{15}=14\,348\,907\) configurations. If representative testing suffices, use covering arrays or pairwise testing instead of generating everything blindly.

### Exercise 12 — Exceeding 32-Bit Signed `int`

31 independent binary flags (2 options per axis). How many tuples?

**Answer:** \(2^{31}=2\,147\,483\,648\), one above `Integer.MAX_VALUE=2_147_483_647`. Count using `long`/`BigInteger` and avoid materializing a heap `List`.

### Exercise 13 — Counting Without Enumerating

**Prompt:** You only need the cardinality of 100 axes of 3 options each. Should you generate tuples?

**Answer:** No. Use `BigInteger.valueOf(3).pow(100)` or multiply axis sizes. The number is astronomical; enumerating accomplishes nothing useful.

### Exercise 14 — Result Budget Limit

```java
cartesianMap(
    List.of("a", "b", "c"),
    List.of(1, 2, 3, 4),
    (a, b) -> a + b,
    10
);
```

**Question:** What does the helper in Section 6 do?

**Answer:** It computes \(3\times4=12>10\) upfront and throws `IllegalArgumentException` **before calling `combine` or allocating results**. This caps result count, though it is not a full CPU/heap quota.

### Exercise 15 — Pre-Filtering Axes

Source A has 100 items with 10 matching pure `p`; source B has 50 items with 5 matching pure `q`. We want pairs satisfying both. How many pairs materialize if filtered upfront?

**Answer:** \(10\times5=50\) instead of \(100\times50=5\,000\) before filtering. Predicate evaluation cost still occurs, yet allocated pairs drop sharply.

### Exercise 16 — Cross-Axis Constraints

Size S is allowed only with RED, while size M works with every color. Can we pre-filter the `Size` axis down to just M?

**Answer:** No—that would lose valid pair `(RED, S)`. Validity depends on **both Color and Size**; filter at pair level inside `flatMap` or look up supported pairs via an index.

### Exercise 17 — Verifying the Case Study

In `ProductVariantCartesianDemo`: RED/BLUE/GREEN × S/M × BAG/BOX, with GREEN-S and S-BOX forbidden. How many valid variants result?

**Answer:** 8 variants: RED and BLUE each produce 3 (`S-BAG, M-BAG, M-BOX`), and GREEN produces 2 (`M-BAG, M-BOX`), totaling \(3+3+2=8\) out of 12 raw candidates.

### Exercise 18 — Pricing a Combination

Base price is 1,000 cents, BLUE +100, M +50, BOX +25. What is `BLUE-M-BOX`?

**Answer:** \(1000+100+50+25=1175\) cents. Use `Math.addExact` or safe monetary types when `long` inputs could grow large.

### Exercise 19 — Self-Product Counts

A `List` has 4 distinct items. Give the counts for:

1. All ordered pairs allowing \((a,a)\).
2. Ordered pairs excluding same-index pairs.
3. Unordered pairs excluding same-index pairs.
4. Unordered pairs allowing same-index pairs.

**Answer:** Respectively \(4^2=16\); \(4\cdot3=12\); \(\binom42=6\); \(\binom52=10\) (over **distinct items/indices**).

### Exercise 20 — Avoiding Symmetric Duplicates

```java
List<String> people = List.of("An", "Bình", "Chi");
```

**Prompt:** Emit only `(An,Bình), (An,Chi), (Bình,Chi)` by position, omitting reverses.

**Answer:** Use two index loops:

```java
for (int i = 0; i < people.size(); i++) {
    for (int j = i + 1; j < people.size(); j++) {
        System.out.println(
            people.get(i) + "," + people.get(j)
        );
    }
}
```

Condition `i<j` visits every pair of distinct indices once.

### Exercise 21 — Product or Permutation?

Given letters A, B, C, pick a 3-letter sequence using **each letter at most once**. Is \(3^3=27\) right?

**Answer:** No. \(3^3=27\) allows repeated characters. Without reuse, there are \(3!=6\) permutations. You could filter a 3D product for distinct positions, though a permutation algorithm avoids generating invalid repeats.

### Exercise 22 — SQL `JOIN` Ordering

A query `SELECT ... FROM A CROSS JOIN B` omits `ORDER BY`. Is the first row of A guaranteed to pair through all of B before the second row of A appears?

**Answer:** No. SQL makes no row-order guarantee without `ORDER BY`, even though the logical set is the cross join. Only ordered Java loops guarantee that traversal sequence.

### Exercise 23 — Accidental Cross Join

`users` has 10,000 rows and `permissions` has 500 rows. Omitting the join predicate produces how many cross-join rows?

**Answer:** \(10\,000\times500=5\,000\,000\) rows before other filters. Proper key indexing/hash joining avoids scanning all pairs when only a fraction match.

### Exercise 24 — Keyed Hash Join

Two users belong to teams A and B; there are 2 team-A permissions and 1 team-B permission. How many rows do full product vs. team equi-join produce?

**Answer:** Full product yields \(2\times3=6\). Team equi-join yields 3: user A gets 2 team-A permissions, user B gets 1 team-B permission. Group permissions by team upfront to inspect only matching keys.

### Exercise 25 — Lazy Iterator with Empty Axes

**Question:** What does `cartesianLazy` from Section 10 yield for (a) zero axes, (b) one empty axis, and (c) two axes of sizes 2 and 3?

**Answer:** (a) One empty tuple; (b) zero tuples; (c) 6 tuples. In all cases `hasNext()`/`next()` obey the `Iterator` contract, throwing `NoSuchElementException` past the end.

### Exercise 26 — `limit` and `sorted`

A Stream generates many pairs, followed by `sorted(comparator).limit(5)`. Can we guarantee only 5 pairs are evaluated?

**Answer:** No. Finding the smallest 5 under `comparator` generally inspects and buffers much or all of the upstream stream. Trailing `limit(5)` does not imply \(O(5)\) upstream work; use dedicated top-\(k\) algorithms when needed.

### Exercise 27 — Parallel Streams and Side Effects

```java
List<Pair<String, String>> shared = new ArrayList<>();
colors.parallelStream().forEach(color ->
    sizes.forEach(size ->
        shared.add(new Pair<>(color, size))
    )
);
```

**Question:** What is the bug?

**Answer:** Multiple worker threads concurrently mutate an unsynchronized `ArrayList`. `shared` being effectively final does not stop data races. Collect cleanly via `toList` / collectors without writing shared mutable state inside callbacks.

### Exercise 28 — Summing Without Forming Pairs

Given \(A=\{1,2\}\), \(B=\{10,20,30\}\), and \(f(a,b)=a+b\), compute the sum of \(f\) over all pairs in two ways.

**Answer:** Enumeration:

```text
11 + 21 + 31 + 12 + 22 + 32 = 129.
```

Algebraic formula:

\[
|B|\sum_{a\in A} a
+|A|\sum_{b\in B} b
=3(1+2)+2(10+20+30)
=9+120=129.
\]

No need to materialize six pairs just for the sum. For currency or per-line rounding policies, prove arithmetic equivalence carefully first.

### Exercise 29 — Two Infinite Sources

If A and B are both infinite, does `for a in A: for b in B: emit(a,b)` ever reach `(1,0)` after `(0,0)`?

**Answer:** No. The inner loop over B for `a=0` never finishes, starving `a=1` forever. Fair coverage needs diagonal traversal (`i+j=0,1,2,...`) or a fair enumerator. Finite `List` APIs here do not encounter this.

### Exercise 30 — Designing a Multi-Parameter Test Generator

An API takes 4 parameters: HTTP method (2 choices), auth mode (3), locale (2), and response format (2). Format XML does not support locale `vi`. Propose a pipeline and valid case count assuming no other restrictions.

**Answer:**

1. Raw cardinality is \(2\times3\times2\times2=24\).
2. Across all methods and auth modes, `locale=vi, format=XML` is invalid, excluding \(2\times3\times1\times1=6\) cases.
3. **18** valid cases remain.
4. Order pipeline as method → auth → locale → format, filtering format right after locale with `supported(locale, format)`, then building immutable `TestCase` values.
5. Verify every `TestCase` populates all four fields, check uniqueness keys, assert count 18, ensure no `vi/XML`, and enforce resource caps upfront.
6. When executing live API calls, decouple **test case generation** from **effectful HTTP execution**, handling retries, timeouts, and reporting separately.

Here Cartesian expansion ensures **parameter-space coverage**, while cross-axis constraints and execution policies control what actually runs.

## 25. Advanced: Direct Rank Access Without Enumerating Predecessors

When axes support indexed random access, you can convert a **combination ordinal (rank)** directly into **axis indices** via mixed-radix division—the inverse of Section 10's counter.

Suppose axes have lengths \(n_0,n_1,\ldots,n_{k-1}\). With the **last axis varying fastest**, the rank of index tuple \((i_0,\ldots,i_{k-1})\) is:

\[
\operatorname{rank}(i_0,\ldots,i_{k-1})
=i_0\prod_{j=1}^{k-1}n_j
+i_1\prod_{j=2}^{k-1}n_j
+\cdots+i_{k-2}n_{k-1}+i_{k-1}.
\]

Ranks run from \(0\) to \(P-1\) where \(P=\prod_j n_j\), **assuming all axes are non-empty**.

### 25.1. Decoding Rank Right-to-Left

To fetch tuple rank 5 from:

```text
A=[red,blue]  size 2
B=[S,M]       size 2
C=[bag,box]   size 2
```

Divide sequentially by radix:

```text
rank=5
indexC = 5 % 2 = 1; rank = 5 / 2 = 2
indexB = 2 % 2 = 0; rank = 2 / 2 = 1
indexA = 1 % 2 = 1

Tuple = [blue, S, box].
```

No need to construct ranks 0 through 4 first.

### 25.2. Java 17 Rank Lookup Using `BigInteger`

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

static <T> List<T> tupleAt(
    List<? extends List<? extends T>> axes,
    BigInteger ordinal
) {
    Objects.requireNonNull(axes, "axes");
    Objects.requireNonNull(ordinal, "ordinal");
    if (ordinal.signum() < 0) {
        throw new IndexOutOfBoundsException(
            "Negative ordinal"
        );
    }

    BigInteger total = BigInteger.ONE;
    for (List<? extends T> axis : axes) {
        Objects.requireNonNull(axis, "axis");
        total = total.multiply(
            BigInteger.valueOf(axis.size())
        );
    }
    if (ordinal.compareTo(total) >= 0) {
        throw new IndexOutOfBoundsException(
            "Ordinal outside Cartesian product"
        );
    }

    BigInteger remaining = ordinal;
    List<T> reversed = new ArrayList<>(axes.size());

    for (int axisIndex = axes.size() - 1;
         axisIndex >= 0;
         axisIndex--) {
        List<? extends T> axis = axes.get(axisIndex);
        BigInteger[] qr = remaining.divideAndRemainder(
            BigInteger.valueOf(axis.size())
        );
        int index = qr[1].intValueExact();
        reversed.add(axis.get(index));
        remaining = qr[0];
    }

    Collections.reverse(reversed);
    return List.copyOf(reversed);
}
```

Usage:

```java
List<List<String>> axes = List.of(
    List.of("red", "blue"),
    List.of("S", "M"),
    List.of("bag", "box")
);

System.out.println(
    tupleAt(axes, BigInteger.valueOf(5))
);
// [blue, S, box]

System.out.println(
    tupleAt(axes, BigInteger.valueOf(7))
);
// [blue, M, box]
```

### 25.3. Empty Cases and Complexity

- If **any axis is empty**, `total=0`, so any non-negative ordinal is rejected **before dividing by radix 0**.
- If **zero axes**, `total=1`; ordinal 0 yields an empty tuple and any other ordinal fails.
- On `ArrayList` or \(O(1)\) random-access `List`s, fetching \(k\) elements takes \(O(k)\) lookups plus `BigInteger` divisions. On `LinkedList`, `get(index)` is linear per axis, changing cost.
- Since the output is one length-\(k\) tuple, result memory is \(O(k)\) beyond source axes.
- `List.copyOf` forbids null elements; change output policy if nulls are permitted.

### 25.4. Direct Pagination Without Scanning Prior Pages

For a configuration catalog with stable axis ordering, rendering ranks 1000–1019 can invoke `tupleAt` directly without generating ranks 0–999. Still:

- **Axes and their internal orders** must be pinned to the same snapshot version across pages, otherwise identical ordinals shift across edits.
- Filtering by cross-axis constraints makes **valid-list rank** differ from **raw-product rank**; rank 1000 in the raw product does not equal rank 1000 after filtering.
- If each tuple requires expensive I/O joins or pricing, random access still pays that per-tuple domain cost.
- For vast candidate spaces, apply authorization, rate limits, cancellation, and endpoint latency caps.

Hence mixed-radix indexing suits **finite unconstrained products over version-pinned ordered snapshots**, rather than replacing proper query indexes under complex filters.

## 26. Checklist for Designing and Testing Cartesian Products

### 26.1. Clarifying the Data Model

1. **Are inputs Sets, Lists, or multisets?** Must duplicate occurrences stay?
2. **Are pairs ordered?** Distinguish \((a,b)\) from \((b,a)\).
3. **Should output be `Pair`/`Triple` or a domain record?** Do not erase field meanings.
4. **Do axes carry distinct types?** Use typed generics/records instead of raw `Object`.
5. **What defines selection equality/identity?** ID or value fields?
6. **Are `null`s allowed in axes or tuples?** Specify policy upfront.
7. **Must encounter order be kept?** `List` and `Set` carry different contracts.
8. **Must output SKUs/keys be unique?** Duplicate axis entries generate duplicate outputs.
9. **Can inputs mutate mid-iteration?** Enforce snapshots or ownership rules.
10. **Does output need deep immutability?** Unmodifiable Lists do not deep-copy elements.

### 26.2. Cardinality and Boundary Correctness

11. **Did you verify \(m\cdot n\) for two axes?** Never confuse with \(m+n\) or \(\min(m,n)\).
12. **Did you verify \(\prod_i n_i\) for \(k\) axes?** Watch exponential blow-up.
13. **Are empty axes handled?** Any empty axis yields zero complete tuples.
14. **How are zero axes handled?** Decide between `[[]]` and a domain error.
15. **Did you test singleton axes?** Preserve exact multiplicity.
16. **Did you test duplicate inputs?** Occurrence count differs from distinct count.
17. **Did you check first and last emitted items?** Verify traversal order.
18. **Did you verify `result[i*n+j]` indexing on small Lists?** Ensures outer/inner ordering.
19. **Did you widen to `long` before multiplying two `int` sizes?** Prevents 32-bit overflow.
20. **Can multi-axis counts exceed `long`?** Use `BigInteger` for exact cardinality.

### 26.3. Resource Bounds and Enumeration Strategy

21. **Is there a materialization budget cap?** Never rely solely on `int` limits.
22. **Have you accounted for per-tuple memory/CPU cost?** Records and mappers add overhead.
23. **Are all tuples truly required?** Counting, existence, and top-\(k\) often avoid full generation.
24. **Did you match eager vs. lazy to consumer usage?** Laziness still hits \(O(kP)\) if collected into a List.
25. **Is `limit` placed without blocking stateful stages?** `sorted` upstream disables early savings.
26. **Did you avoid reusing consumed inner `Stream`s?** Call `list.stream()` freshly each time.
27. **Would rank-based direct indexing help?** Mixed-radix avoids generating prefixes.
28. **Do axes support \(O(1)\) random access?** `List.get` is not always \(O(1)\).
29. **Do paginated results stay pinned to one version?** Reordered axes shift ordinals.
30. **Can a keyed join/index replace a full product?** Crucial whenever equality matching applies.
31. **Can closed-form axis formulas compute aggregates directly?** Exploit separable functions.
32. **Should vast parameter spaces use sampling?** Pick risk-appropriate test coverage.

### 26.4. Filtering and Semantic Preservation

33. **Are single-axis predicates pushed down?** Reduces generated pairs.
34. **Do cross-axis predicates wait until both values are bound?** Avoid dropping valid pairs.
35. **Can invalid prefixes be pruned before deeper expansion?** Cuts dead subtrees early.
36. **Would pushing filters change side-effect counts?** Algebraic rewrites assume purity.
37. **Do caps distinguish raw candidates from valid results?** Conservative caps can over-reject valid narrow cases.
38. **Are SQL 3-valued `NULL` rules aligned if translating joins?** Prevent subtle predicate bugs.
39. **Is SQL bag multiplicity accounted for?** SQL retains duplicate rows by default.
40. **Is `ORDER BY` used in SQL when order is needed?** Never rely on execution plans.
41. **Are constraints covered by negative tests?** E.g., GREEN-S and S-BOX.
42. **Do tests verify outputs never invent items outside source axes?** Catch corrupted mappings.

### 26.5. Composition, Concurrency, and APIs

43. **Does `map` vs. `flatMap` match desired nesting?** Nested lists vs. flat stream.
44. **Does `BiFunction<A,B,R>` cleanly type combinations?** Preserves downstream type safety.
45. **Are combiners pure?** Side effects invalidate refactoring equivalences.
46. **What happens if an exception fires mid-pipeline?** Prior effects do not roll back automatically.
47. **Did you avoid parallel `forEach` appending to shared `ArrayList`?** Avoid data races.
48. **Are parallel ordering contracts respected?** `toList`, `forEach`, and `findAny` differ.
49. **Are resource-backed streams closed properly?** Manage inner I/O stream lifecycles.
50. **Could nested infinite streams starve?** Use fair diagonal enumeration if unbounded.
51. **Are cancellation and backpressure supported?** Prevent runaway generators.
52. **Are Applicative independence and parallel scheduling kept distinct?** Data shape doesn't pick threads.

### 26.6. Testing, Laws, and Operations

53. **Tested empty annihilation?** \(A\times\varnothing=\varnothing\).
54. **Tested zero-axis unit?** `[[]]` per convention.
55. **Distinguished Set vs. List equality?** Reordering alters sequence equality.
56. **Tested outer concatenation distributivity?** `(A++B)×C` preserves List order.
57. **Tested inner concatenation with Set equality?** Do not assume identical List order.
58. **Tested self-product, \(i<j\), and \(i\leq j\)?** Guard combination/pair tasks.
59. **Tested case study cardinality and uniqueness?** Verify beyond one sample price.
60. **Tested overflow and budget guards before allocating?** Essential for multi-axis inputs.
61. **Tested iterator `next()` past exhaustion?** Must throw `NoSuchElementException`.
62. **Tested source mutations after snapshot?** Confirm structural stability.
63. **Monitored raw candidate vs. valid output metrics?** Spot combinatorial explosions early.
64. **Measured real workloads before adding concurrency?** Core count alone misleads.
65. **Documented resource caps and timeouts in the API?** Guard against runaway OOM.
66. **Verified correctness before adding caches, indexes, or pruning?** Optimizations must never drop valid pairs.

## 27. Conclusion: Every Way to Pick One Value per Axis

The Cartesian product cleanly captures the requirement: **"pair every value from axis A with every value from axis B."** Across multiple axes, each tuple chooses one value from **every axis**, yielding a finite total count of:

\[
\boxed{N=\prod_{i=1}^{k}|A_i|}.
\]

From the mathematical model, select the right implementation strategy:

```text
Two axes:
    for a in A:
        for b in B:
            emit (a,b)

Higher-order:
    A.flatMap(a -> B.map(b -> combine(a,b)))

Multi-axis:
    [[]] -> extend axis by axis -> all tuples

Lazy:
    track axis positions -> yield one tuple at a time

Count only:
    multiply axis sizes -> BigInteger

Constrained:
    filter independent axes -> prune prefixes -> emit

Key-matched:
    group/index -> emit matching pairs only
```

Still, **computing the right pairs** is only half the story: you must account for duplicate inputs, ordering requirements, null rules, mutable aliasing, and resource bounds. Across \(k\) axes, adding just a few options per axis multiplies total tuples as \(q^k\). Neither `flatMap` nor recursion makes allocating millions of objects cheap.

Functional thinking organizes solutions around **composable data transformations**: `map` transforms individual items, `flatMap` expands one choice into many, immutable value objects keep outputs stable, and pure predicates let you push filters down to sources without breaking equivalence. Whenever results trigger side effects—creating orders, calling APIs, persisting rows—separate **combination planning** from **effect execution**, backed by proper retries, transactions, and resource controls.

**Core takeaway:** before writing nested loops or `flatMap`, ask **"Do we need every combination, or only outputs meeting a focused goal?"** If you need them all, check cardinality, enforce a cap, and choose eager vs. lazy emission. If you only need a slice, apply filter pushdown, pruning, keyed joins, closed-form counting, or direct rank access. Doing so turns the Cartesian product into a **clear, controlled multi-axis modeling tool**, rather than an accidental data explosion.
