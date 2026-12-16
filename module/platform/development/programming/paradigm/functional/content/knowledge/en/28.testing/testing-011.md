# Testing Aggregations Across Multiple Data Partitionings

## Learning Objectives

An aggregation can compute the right result sequentially yet **fail when data is split into parts and merged back together**. Batch statistics, `parallelStream` partitions, sharded totals, or `Collector`s with `combiner`s all depend on one core question:

> If the exact same sequence of data is partitioned in different ways and merged along different valid trees, **does the observable output still honor the contract?**

In **Functional Programming**, this question connects directly to **identity elements**, **associativity**, **purity**, **non-interference**, and intermediate state design. Good tests do not merely run `stream.parallel()` once and compare with `stream.sequential()`, because a single run never guarantees exercising enough splits or `combiner` paths to expose defects.

This lesson builds test design from **inputs, expected outputs, and algebraic laws**, applying them to Java 17, Streams, `reduce`, `Collector.of`, and business aggregations.

After this lesson, you will be able to:

- Distinguish **input elements**, **partitions/chunks**, **intermediate accumulation state**, and **final output**.
- State **identity** and **associativity** laws, and explain why combining need not be **commutative**.
- Construct partitionings including **single chunk, multiple chunks, empty chunks, and skewed chunk sizes**, and merge across varied trees.
- Compare **direct accumulation** against **partial accumulation followed by combining**.
- Test `supplier`, `accumulator`, `combiner`, and `finisher` of a `Collector<T,A,R>` directly.
- Avoid test bugs from **reusing mutable accumulators**, merging out of order, or running `finisher` too early.
- Use **independent oracles**, test tables, property-based testing, and seeded generation for reproducible bugs.
- Recognize limits around **overflow, floating-point rounding, ordered results, parallel execution, and side effects**.
- Apply these techniques to reports such as **order counts and monetary totals**, ordered string joining, key-based grouping, and error-carrying inputs.

> **Version:** Most examples use Stream/Collector APIs available since Java 8; the full program targets **JDK 17+**, using `record` and `List.copyOf`. JUnit snippets use JUnit Jupiter 5 and require test dependencies. The focus is **contract-based test-case design**, not performance benchmarking or full-module QA workflows.

## 1. An Aggregation Can Work Sequentially Yet Fail When Split

Suppose we compute **the count and sum of integers** in a list:

```java
List<Integer> values = List.of(2, 4, 6, 8, 10);
```

Expected output, derived independently from data meaning:

```text
count = 5
sum   = 2 + 4 + 6 + 8 + 10 = 30
```

A sequential loop yields `(5, 30)`. Splitting into three chunks:

```text
[2, 4]  |  [6]  |  [8, 10]

Part 1 → (count=2, sum=6)
Part 2 → (count=1, sum=6)
Part 3 → (count=2, sum=18)

Merge  → (count=5, sum=30)
```

If a `combiner` **keeps only the left side** and drops the right side, sequential execution still succeeds because the implementation never invokes the combiner. When run across multiple chunks, data is lost.

### 1.1. One Dataset, Many Ways to Split

The same list can be partitioned as:

```text
Way A: [2, 4, 6, 8, 10]

Way B: [2] | [4, 6, 8, 10]

Way C: [2, 4] | [6] | [8, 10]

Way D: [2, 4, 6] | [8] | [10]

Way E: [2] | [4] | [6] | [8] | [10]

Way F: [] | [2, 4] | [] | [6, 8, 10] | []
```

If the aggregation contract supports chunked processing, every valid split must yield **the same semantic result**. For ordered aggregations, chunks in these examples preserve source encounter order.

### 1.2. Partitioning Differs from Permutation

**Partitioning** places boundaries inside a sequence; **permuting** changes element order. The two are not equivalent.

```text
Original data: A, B, C

Partitioned:   [A] | [B, C]       → still A, B, C
Permuted:      [B, C] | [A]       → becomes B, C, A
```

Order-preserving list concatenation tolerates arbitrary **regrouping**, yet rejects **swapping** two chunks. Good tests must know the ordering contract.

## 2. Three Layers to Distinguish: Elements, Accumulator, and Final Result

Consider Java's collector signature:

```java
Collector<T, A, R>
```

where:

| Type | Role | Example |
| --- | --- | --- |
| `T` | Single source element | `Integer` |
| `A` | Intermediate accumulation container | `MutableStats` |
| `R` | Observable final result | `Stats` |

A `Collector` defines four core functions:

```text
supplier    : ()     → A
accumulator : (A, T) → void
combiner    : (A, A) → A
finisher    : A      → R
```

When testing multiple partitionings, distinguish three stages:

1. **Accumulating per chunk:** obtain a fresh `A`, fold each `T` via `accumulator`.
2. **Merging `A` states:** call `combiner` to combine chunk states into one state representing all chunks.
3. **Finishing:** call `finisher` **only after all merges finish** to obtain `R`.

When `A` differs from `R`, never assume merging `R` values works like merging `A` states. For instance, taking the **average of chunk averages** fails whenever chunk sizes differ.

### 2.1. Split–Accumulate–Merge Diagram

```mermaid
flowchart TD
    A["Input sequence T"] --> P["Split into ordered partitions"]
    P --> P1["Partition 1"]
    P --> P2["Partition 2"]
    P --> P3["Partition 3"]
    P1 --> A1["supplier + accumulator → A1"]
    P2 --> A2["supplier + accumulator → A2"]
    P3 --> A3["supplier + accumulator → A3"]
    A1 --> M["combiner along valid tree → A"]
    A2 --> M
    A3 --> M
    M --> F["finisher(A) → R"]
```

Merge trees and chunking may be chosen dynamically by a parallel runtime. **Tests should construct those shapes explicitly** rather than leaving them to `parallel()` scheduling luck.

## 3. Identity Element: Merging with Empty Leaves Results Unchanged

A combining operator `⊕` generally requires an identity element `e`:

```text
e ⊕ a = a
a ⊕ e = a
```

Examples:

| Operation | Identity Element |
| --- | --- |
| Integer addition | `0` |
| Integer multiplication | `1` |
| String concatenation | `""` |
| List concatenation | `[]` |
| Set union | Empty set |
| Merging `(count, sum)` stats | `(0, 0)` |

With immutable stats:

```java
record Stats(long count, long sum) {

    Stats plus(Stats other) {
        return new Stats(
            Math.addExact(count, other.count()),
            Math.addExact(sum, other.sum())
        );
    }
}

Stats empty = new Stats(0, 0);
Stats partial = new Stats(2, 6);

System.out.println(empty.plus(partial)); // Stats[count=2, sum=6]
System.out.println(partial.plus(empty)); // Stats[count=2, sum=6]
```

Within the non-overflowing domain, we expect `empty.plus(partial).equals(partial)` and vice versa.

### 3.1. Mistake: Supplier Creates a Non-Neutral Value

```java
Supplier<List<String>> incorrect =
    () -> new ArrayList<>(List.of("DEFAULT"));
```

If collection splits into four partitions, `supplier` runs multiple times and injects `"DEFAULT"` repeatedly into the output. The result **depends on container count**, even though input never changed.

### 3.2. Empty Chunks Must Be Tested

Two splits:

```text
[A, B, C]

[] | [A, B] | [] | [C] | []
```

must produce identical output contents if empty chunks are permitted and the aggregation uses a true neutral identity. Never test only non-empty chunks: buggy supplier initialization or empty-chunk handling hides easily.

### 3.3. Collector Contracts Are Stated via Observational Equivalence

For a `Collector`, tests check:

```text
combiner(a, supplier()) ≈ a
```

`≈` means **equivalent results after `finisher`**, not necessarily identical Java object references. A combiner may mutate and return `a` itself; `==` is rarely the right oracle for business outputs.

## 4. Associativity: Parenthesization Does Not Alter Results

An operation is **associative** when:

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
```

For `(count, sum)` stats:

```text
A = (1, 2)
B = (2, 10)
C = (2, 18)

(A ⊕ B) ⊕ C
    = (3, 12) ⊕ (2, 18)
    = (5, 30)

A ⊕ (B ⊕ C)
    = (1, 2) ⊕ (4, 28)
    = (5, 30)
```

Parallel reduction builds different execution trees depending on dataset size, worker count, and splitting strategy. Associativity ensures changing **parenthesization** never changes the final meaning.

### 4.1. Subtraction Is a Counterexample

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Using subtraction as a combiner yields different answers for two merge trees. A test checking only one merge tree misses this defect.

### 4.2. Associativity Does Not Imply Commutativity

**Commutativity** is a different law:

```text
a ⊕ b = b ⊕ a
```

List concatenation:

```text
[A] ++ [B, C] = [A, B, C]
[B, C] ++ [A] = [B, C, A]
```

is associative yet **not commutative**. Therefore, tests for an ordered list-joining collector must test **varied regroupings preserving encounter order**, never permuting chunks and demanding equal lists.

### 4.3. When Should You Test Commutativity?

If business rules state output is **order-independent**—such as set union or valid-domain numeric sums—testing permutations can serve as an extra property. Never impose commutativity onto ordered contracts like CSV rows, history lists, or event logs.

## 5. Establish an Independent Oracle Before Testing Splits

A reliable test needs **expected values** derived independently of the combiner implementation under test.

For small inputs:

```java
List<Integer> input = List.of(2, 4, 6, 8, 10);

Stats expected = new Stats(5, 30);
```

`(5, 30)` is computed by hand. It can verify sequential collection, chunked runs, and every merge tree.

If a test instead writes:

```java
Stats expected = collectWithSameCombiner(input);
Stats actual = collectWithSameCombiner(input);
```

both calls can share the exact same bug. That test proves nothing about combiner correctness.

### 5.1. For Generated Data, Use a Simple Reference Model

```java
static Stats reference(List<Integer> values) {
    long sum = 0L;

    for (int value : values) {
        sum = Math.addExact(sum, value);
    }

    return new Stats(values.size(), sum);
}
```

This is a straightforward sequential **reference implementation** that uses neither `Collector.of` nor the combiner under test. Still, if the core summation rule itself mismatches the spec, the reference could fail too—always pair it with a few **hand-calculated expected cases**.

### 5.2. Which Outputs Count as Equivalent?

Depends on `R`:

- `record Stats`: value-based `equals`.
- `List<String>`: `equals` including **element order**.
- `Set<T>`: set membership, independent of iteration order.
- `Map<K,V>`: keys and values per contract; note null policies.
- `double`: define error tolerance rules **before** testing.
- Typed errors: compare both **variant** and **error payload**, not just any exception.

"Close enough" is not a universal standard for aggregations; your oracle must match domain semantics.

## 6. Generating All Contiguous Partitionings of a Small Sequence

For `[A, B, C, D]`, there are three gaps between adjacent elements where cuts can be placed:

```text
A  |  B  |  C  |  D
  ^     ^     ^
  1     2     3
```

Each gap can either **cut** or **not cut**. Thus there are `2^(n-1)` ways to partition into **non-empty contiguous segments** when length `n ≥ 1`.

For `n=4`, there are `2^3 = 8` partitionings:

```text
[A, B, C, D]
[A] | [B, C, D]
[A, B] | [C, D]
[A, B, C] | [D]
[A] | [B] | [C, D]
[A] | [B, C] | [D]
[A, B] | [C] | [D]
[A] | [B] | [C] | [D]
```

### 6.1. Encoding Cuts as a Bit Mask

For `n=4`, each mask has three bits:

```text
000 → no cuts
001 → cut after A
010 → cut after B
011 → cut after A and B
...
111 → cut after A, B, and C
```

Java implementation:

```java
static <T> List<List<T>> splitByMask(
    List<T> input,
    int mask
) {
    if (input.isEmpty()) {
        return List.of(List.of());
    }

    List<List<T>> parts = new ArrayList<>();
    List<T> current = new ArrayList<>();

    for (int i = 0; i < input.size(); i++) {
        if (i > 0 && (mask & (1 << (i - 1))) != 0) {
            parts.add(List.copyOf(current));
            current = new ArrayList<>();
        }

        current.add(input.get(i));
    }

    parts.add(List.copyOf(current));
    return List.copyOf(parts);
}
```

This helper targets **small inputs** to enumerate every `int` bitmask. As `n` grows, partition counts grow exponentially and `int` bit shifts overflow. Never brute-force all masks for a million-element dataset.

### 6.2. Exhaustive Partition Testing on Small Inputs

```java
List<Integer> values = List.of(2, 4, 6, 8, 10);

int choices = 1 << (values.size() - 1); // 16 ways.

for (int mask = 0; mask < choices; mask++) {
    List<List<Integer>> parts =
        splitByMask(values, mask);

    // Test merging across parts.
}
```

For 5 elements, 16 partitionings is small enough to check **exhaustively**. At 30 elements, there are over 500 million partitionings, requiring sampling instead.

### 6.3. Empty Partitions Must Be Added Explicitly

The `2^(n-1)` formula counts only **non-empty contiguous chunks**. To test identity, insert empty chunks before, between, and after non-empty chunks:

```java
List<List<Integer>> withEmpties = List.of(
    List.of(),
    List.of(2, 4),
    List.of(),
    List.of(6, 8, 10),
    List.of()
);
```

Removing empty chunks and concatenating the rest in order still yields `[2,4,6,8,10]`. Tests must expect identical results.

## 7. Do Not Just Split Differently: Merge Along Different Trees Too

Given three segments `A`, `B`, `C`:

```text
Left-associated tree:
    combine(combine(A, B), C)

Right-associated tree:
    combine(A, combine(B, C))
```

With four segments, add a balanced tree:

```text
    combine(
        combine(A, B),
        combine(C, D)
    )
```

If the combining operation is non-associative, these trees produce differing outputs **even when the input segments stay identical**.

### 7.1. Three-Strategy Overview

| Strategy | Grouping | Testing Strength |
| --- | --- | --- |
| Left-fold merge | `(((A⊕B)⊕C)⊕D)` | Catches errors during cumulative merging |
| Right-fold merge | `(A⊕(B⊕(C⊕D)))` | Catches associativity violations |
| Balanced merge | `((A⊕B)⊕(C⊕D))` | Resembles parallel divide-and-conquer trees |

For a **mutable** combiner, **create fresh accumulators for every strategy**. Reusing accumulators already mutated by the left-fold tree when running the right-fold tree causes the test itself to duplicate data and produce false conclusions.

### 7.2. Merge Tree Diagram

```mermaid
flowchart TD
    A["Part 1"] --> L["Left combiner"]
    B["Part 2"] --> L
    C["Part 3"] --> R["Right combiner"]
    D["Part 4"] --> R
    L --> M["Final combiner"]
    R --> M
    M --> F["Finisher"]
```

This illustrates **one sample merge tree**, not a guarantee that the JDK picks this exact tree on every `parallelStream()` call.

### 7.3. Output Equivalence Is the Goal

A collector might allocate a new `ArrayList`, or mutate `left` and return `left`. Tests must compare **meaningful results** after `finisher`, without demanding every tree return the same reference under `==`. What matters is never dropping, duplicating, or reordering data outside the contract.

## 8. Checking Associativity Directly on an Immutable Accumulator

Before moving to mutable `Collector`s, an immutable model clarifies the laws:

```java
record Stats(long count, long sum) {
    Stats plus(Stats other) {
        return new Stats(
            Math.addExact(count, other.count()),
            Math.addExact(sum, other.sum())
        );
    }
}
```

Three-part test:

```java
Stats a = new Stats(1, 2);
Stats b = new Stats(2, 10);
Stats c = new Stats(2, 18);

Stats left = a.plus(b).plus(c);
Stats right = a.plus(b.plus(c));

if (!left.equals(right)) {
    throw new AssertionError("Not associative");
}
```

### 8.1. Identity Test

```java
Stats neutral = new Stats(0, 0);

if (!neutral.plus(a).equals(a)) {
    throw new AssertionError("Left identity failed");
}

if (!a.plus(neutral).equals(a)) {
    throw new AssertionError("Right identity failed");
}
```

### 8.2. Test Richer Input Sets

Cases worth testing:

- `(0, 0)` paired with any state.
- States where `sum == 0` yet `count > 0`.
- Negative sums, positive sums, canceling values.
- One huge chunk and many tiny chunks.
- Tuples within non-overflowing arithmetic bounds.

Never confuse `Stats(count=0,sum=0)` with a no-data report **if business logic also tracks minimum, maximum, or errors**. When extra fields exist, the intermediate type must store enough data for merging to remain lawful.

## 9. When Accumulators Are Mutable, Tests Need Independent Objects

Java `Collector`s commonly use a mutable container `A`. Example:

```java
final class MutableStats {
    long count;
    long sum;

    void add(Integer value) {
        count = Math.addExact(count, 1L);
        sum = Math.addExact(sum, value.longValue());
    }

    MutableStats merge(MutableStats other) {
        count = Math.addExact(count, other.count);
        sum = Math.addExact(sum, other.sum);
        return this;
    }

    Stats finish() {
        return new Stats(count, sum);
    }
}
```

`merge` **mutates `this`** and returns it. That is a valid combiner pattern when containers are owned solely by the collection pipeline and never shared unintentionally.

### 9.1. Complete Collector

```java
static Collector<Integer, MutableStats, Stats> statsCollector() {
    return Collector.of(
        MutableStats::new,
        MutableStats::add,
        MutableStats::merge,
        MutableStats::finish
    );
}
```

Here:

- `T = Integer`: input elements.
- `A = MutableStats`: counting and summing container.
- `R = Stats`: result record.
- No `IDENTITY_FINISH` characteristic, because `finisher` **converts the mutable accumulator into an immutable record**.

### 9.2. Helper to Accumulate a Single Partition

```java
static MutableStats accumulate(
    List<Integer> part,
    Collector<Integer, MutableStats, Stats> c
) {
    MutableStats acc = c.supplier().get();

    for (Integer value : part) {
        c.accumulator().accept(acc, value);
    }

    return acc;
}
```

Every call creates a fresh `MutableStats`. That is essential so tests never accidentally **merge a container with itself**.

### 9.3. Force the Combiner to Execute

```java
var c = statsCollector();

MutableStats left = accumulate(
    List.of(2, 4), c
);

MutableStats right = accumulate(
    List.of(6, 8, 10), c
);

MutableStats merged = c.combiner().apply(left, right);
Stats result = c.finisher().apply(merged);

// result must equal Stats(5, 30).
```

This test **guarantees the combiner runs**, without waiting on parallel-stream scheduler decisions.

## 10. Bugs That Surface Only When Merging Chunks

### 10.1. Combiner Drops the Right Side

```java
BinaryOperator<List<Integer>> broken =
    (left, right) -> left;
```

Sequential collection may skip calling `combiner` and look fine. Splitting into `[2,4]` and `[6,8,10]` yields only `[2,4]`.

**Required test:** two non-empty containers, call `combiner` directly, and assert all elements appear.

### 10.2. Combiner Appends the Right Side Twice

```java
BinaryOperator<List<Integer>> duplicate =
    (left, right) -> {
        left.addAll(right);
        left.addAll(right); // Bug: appended a second time.
        return left;
    };
```

**Required test:** segments with at least one element; assert both count and exact content. Checking only `containsAll` misses duplicated elements.

### 10.3. Combiner Reverses Order

```java
BinaryOperator<List<String>> reverseOrder =
    (left, right) -> {
        right.addAll(left);
        return right;
    };
```

If encounter order must be preserved, this combiner is wrong. Merging `[A]` and `[B,C]` gives `[B,C,A]` instead of `[A,B,C]`.

**Required test:** position-sensitive elements like `A,B,C` and assert ordered `List` equality.

### 10.4. Supplier Returns a Mutable Singleton

```java
List<Integer> shared = new ArrayList<>();

Supplier<List<Integer>> brokenSupplier = () -> shared;
```

Every "container" in the pipeline actually aliases the exact same object. Combining two chunks duplicates the whole container and causes data races in parallel.

**Required test:** call `supplier` twice, assert the two accumulators are not the same mutable instance, then accumulate and merge. **Ownership tests** complement value laws.

### 10.5. Finisher Runs Too Early

Suppose the accumulator tracks `(sum,count)` and `finisher` computes `average=sum/count`. Finishing each chunk into an average early and averaging those averages unweighted produces wrong results:

```text
Part 1: [2]          → avg = 2
Part 2: [8, 10, 12]  → avg = 10

Wrong:
(2 + 10) / 2 = 6

Right:
(2 + 8 + 10 + 12) / 4 = 8
```

**Required test:** chunks with **unequal sizes**. Equal-sized chunks can mask the average-of-averages bug.

## 11. Merging Ordered Data: Associativity Is Not Enough If Positions Swap

Given input:

```java
List<String> events = List.of(
    "CREATED",
    "PAID",
    "SHIPPED"
);
```

If merging is ordered list concatenation:

```java
static List<String> concat(
    List<String> left,
    List<String> right
) {
    List<String> result = new ArrayList<>(left);
    result.addAll(right);
    return List.copyOf(result);
}
```

Check:

```java
List<String> a = List.of("CREATED");
List<String> b = List.of("PAID");
List<String> c = List.of("SHIPPED");

List<String> left = concat(concat(a, b), c);
List<String> right = concat(a, concat(b, c));

left.equals(right); // true
```

Yet swapping segment order breaks it:

```java
concat(b, a); // ["PAID", "CREATED"], not ["CREATED", "PAID"].
```

### 11.1. Encounter Order and Merge Trees

On an ordered `List` source, collection must preserve encounter order when the collector and terminal operation promise it. **Merge trees constructed in tests must preserve chunk order**.

Results of `Collectors.joining(",")` on an ordered stream can be compared as exact ordered strings. Never attach `UNORDERED` to a collector if order actually matters.

### 11.2. Delimiter-Separated String Joining: Watch Chunk Boundaries

If writing a custom CSV combiner, handle delimiters carefully at chunk boundaries:

```text
Part 1: "A,B"
Part 2: "C,D"

Right merge: "A,B,C,D"
Wrong:       "A,BC,D"
Wrong:       "A,B,,C,D"
```

Instead of error-prone raw string math, use `Collectors.joining(",")` or `StringJoiner` to track delimiters cleanly. Test with **empty, single-element, and multi-element** chunks.

### 11.3. Ordered Output Does Not Mean Sequential Callbacks

`parallelStream` can process chunks on different threads in arbitrary schedules even while `toList()` or `joining` outputs preserve source order per contract. Never use log order or `System.out.println` inside a mapper as an oracle for encounter order.

## 12. Merging Unordered Groups: Add Appropriate Checks

Some outputs do not depend on encounter order, such as the set of unique customer IDs:

```java
Set<String> ids = Stream.of(
    "u-1", "u-2", "u-1"
).collect(Collectors.toSet());

// Set contents: {"u-1", "u-2"}.
```

**Set union** has the empty set as identity and is associative; it is also commutative and idempotent in content:

```text
A ∪ ∅ = A
(A ∪ B) ∪ C = A ∪ (B ∪ C)
A ∪ B = B ∪ A
A ∪ A = A
```

Thus you can also test **swapping chunk order** when checking `Set` membership, while avoiding assertions on `HashSet` iteration order.

### 12.1. Grouping by Key

Suppose partial results return:

```text
Part A: {"Hanoi": 2, "Hue": 1}
Part B: {"Hanoi": 3, "Da Nang": 1}

Merged result:
{"Hanoi": 5, "Hue": 1, "Da Nang": 1}
```

Merging must **sum values for overlapping keys**. Using naive `putAll` overwrites one side and loses counts.

Conceptual helper:

```java
static Map<String, Long> mergeCounts(
    Map<String, Long> first,
    Map<String, Long> second
) {
    Map<String, Long> result = new HashMap<>(first);

    second.forEach((key, count) ->
        result.merge(key, count, Math::addExact)
    );

    return Map.copyOf(result);
}
```

**Tests to include:** keys only on the left, only on the right, on both sides, empty maps, and unevenly sized chunks. `Map.copyOf` forbids null keys/values; choose another representation if nulls are allowed.

### 12.2. Do Not Rely on Map Iteration Order Generally

`HashMap` makes no encounter-order promises, so compare via `Map.equals` (content) rather than `toString()` strings whose key order can vary. If business rules require sorted keys, use an ordered map type and collector with an explicit contract and test accordingly.

## 13. Partition Edge Cases: Empty, Single-Element, Skewed, and Many Chunks

A helpful test matrix:

| Data | Split Shape | What It Catches |
| --- | --- | --- |
| `[]` | `[]` or one empty chunk per test protocol | Supplier/finisher on empty source |
| `[A]` | `[A]` | Accumulator on single element |
| `[A]` | `[] \| [A] \| []` | Identity element |
| `[A,B]` | `[A] \| [B]` | Combiner actually merges both sides |
| `[A,B,C]` | `[A] \| [B] \| [C]` | Left-fold vs. right-fold trees |
| `[A,B,C,D]` | `[A] \| [B,C,D]` | Skewed chunk sizes |
| `[A,B,C,D]` | `[A,B,C] \| [D]` | Opposite skew |
| Data with duplicates | Splits around duplicates | No dropped or doubled duplicates |
| Negative numbers and 0 | Splits at various points | No false positive-only assumptions |
| Large dataset | Seeded random splits | Coverage beyond small exhaustive sets |

### 13.1. Schedulers Do Not Guarantee Empty Chunks

In `parallelStream`, the JDK does not promise to create accumulators for empty partitions in any test-controlled way. Therefore, **construct empty chunks manually** when testing combiner identity.

### 13.2. Even One Element Has Multiple Trees with Empty Chunks

```text
[A]
[A] | []
[] | [A]
[] | [A] | []
```

These expose non-neutral suppliers or broken empty-chunk handling.

### 13.3. Random Sets Do Not Replace Boundary Cases

If a generator picks numbers from 1 to 100, it never tests `0`, negatives, empty lists, or overflow. Generators must **deliberately inject boundary cases**, rather than hoping uniform randomness hits them.

## 14. When Does Merging Need More Intermediate Information?

A classic example is **the arithmetic mean**. Tracking only:

```java
record AverageOnly(double average) {}
```

cannot merge two groups of **different sizes**. You must track at least `sum` and `count`:

```java
record SumCount(long sum, long count) {
    SumCount plus(SumCount other) {
        return new SumCount(
            Math.addExact(sum, other.sum()),
            Math.addExact(count, other.count())
        );
    }

    double average() {
        return count == 0
            ? 0.0
            : (double) sum / count;
    }
}
```

With `[2]` and `[8, 10, 12]`:

```text
Part 1: (sum=2, count=1)
Part 2: (sum=30, count=3)

Merged:  (sum=32, count=4)
Average: 32 / 4 = 8
```

### 14.1. Testing Groups with Equal Averages Is Not Enough

If both groups happen to average `5`, taking the unweighted average of averages coincidentally yields `5` despite the bug. Use groups with **different averages and different sizes** to expose the flaw.

### 14.2. `finisher` Computes the Final Output

In `Collector<T, SumCountAcc, Double>`, `finisher` calculates the average. When testing split-and-merge, keep **intermediate states until the end** and invoke `finisher` once. Never finish chunks early and merge finished outputs as accumulators.

### 14.3. Domain Errors Need Their Own Contract

With zero elements, the mathematical mean is undefined. The snippet above returns `0.0` by convention; another API might return `OptionalDouble.empty()` or a typed result. Tests must follow **the published contract**, never assuming empty always averages to 0.

## 15. Overflow and Floating-Point Risks When Testing Associativity

Algebraic laws hold over **values and operations with clearly defined domains**. Machine numeric types are bounded.

### 15.1. Integer Addition in Java

With ordinary `long` addition, numbers wrap silently on overflow rather than obeying infinite mathematical integers. With `Math.addExact`, addition **throws `ArithmeticException`** whenever an intermediate step overflows.

Noteworthy edge case:

```java
long a = Long.MAX_VALUE;
long b = 1L;
long c = -1L;

// Math.addExact(Math.addExact(a, b), c)
// throws ArithmeticException at a+b.

// Math.addExact(a, Math.addExact(b, c))
// returns Long.MAX_VALUE because b+c=0.
```

Therefore **never claim** every merge tree using `Math.addExact` returns identical results or throws identically across all `long` inputs, even when the final mathematical sum fits. Property-based tests must either:

- Bound inputs so **no intermediate partial sum** overflows; or
- Switch to an exact unbounded model like `BigInteger`; or
- Specify explicit overflow-detection rules and merge order if required.

### 15.2. `double` Addition Is Not Exact-Associative

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c; // 1.0
double right = a + (b + c); // Usually 0.0
```

Floating-point operations have finite precision, so changing merge trees alters rounding. For floating-point statistics:

- Define domain-justified tolerances.
- Test `NaN`, infinity, negatives, and mixed magnitudes.
- Consider compensated summation algorithms or appropriate numeric types.
- Never demand bit-for-bit `assertEquals` if the API promises only approximate results.

### 15.3. Value Equality May Be Insufficient for Error-Carrying Aggregations

If an aggregation returns `Result<Stats, Error>`, tests must specify **error-merging policy**: stop at first error in encounter order, prioritize errors, or accumulate all errors. Each choice behaves differently under partitioning. Never silently discard error values as "empty chunks."

## 16. Property-Based Testing: Generating Splits with Reproducible Seeds

Enumerating every split works only on short inputs. For larger inputs, use **fixed-seed randomness** to vary:

- Sequence lengths.
- Values within the valid domain.
- Cut positions.
- Empty-chunk insertions.
- Merge-tree shapes (left, right, balanced).
- Extreme magnitudes and heavily skewed chunk sizes.

A simple Java 17 test loop:

```java
Random random = new Random(2026L);

for (int round = 0; round < 1_000; round++) {
    int size = random.nextInt(0, 13);

    List<Integer> sample = new ArrayList<>();

    for (int i = 0; i < size; i++) {
        sample.add(random.nextInt(-1_000, 1_001));
    }

    int mask = size < 2
        ? 0
        : random.nextInt(1 << (size - 1));

    List<List<Integer>> parts =
        splitByMask(sample, mask);

    // Compare sequential oracle against multiple merge trees.
}
```

This illustrates **max size 12**, keeping bit shifts safe and sums small so `long` cannot overflow. Re-evaluate bounds when adapting to real data.

### 16.1. Random Does Not Mean Non-Deterministic Tests

Seed `2026L` ensures `Random` emits the exact same sequence on the same implementation per `Random`'s contract. If round 472 fails, print **seed, input, mask, and merge tree** for reproduction.

To widen coverage, run multiple documented seeds in CI. Never use an unlogged wall-clock seed that disappears when a test fails.

### 16.2. Property-Based Frameworks

Libraries like **jqwik** or **QuickTheories** provide generators, data distributions, coverage reports, and **shrinking** of counterexamples. These are external to the JDK.

Conceptual property:

```text
For all valid lists xs
and for all valid contiguous partitions p of xs:

    finish(combine(accumulate(each partition p)))
        == oracle(xs)
```

Such a sketch **is not runnable code** until concrete generators and assertions are supplied. The complete Java program in Section 19 works before introducing any framework.

### 16.3. Shrinking Simplifies Complex Failures

Suppose a 100-element dataset triggers a combiner bug. Shrinking might simplify it to `[A,B]` where the right side is dropped—far faster to debug.

Ensure shrinking preserves **valid input preconditions and meaningful element order**. Arbitrary shrinking must not erase the bug or change the tested law.

## 17. Why Is Comparing Sequential vs. Parallel Not Enough?

A helpful check:

```java
Stats sequential = values.stream()
    .collect(statsCollector());

Stats parallel = values.parallelStream()
    .collect(statsCollector());

assertEquals(sequential, parallel);
```

This catches some bugs, yet has clear limitations:

1. On small inputs, the runtime may **skip splitting** in ways that trigger the defect.
2. One run observes only **one split/schedule**, not all trees.
3. If **both sequential and parallel share the same logic bug**, outputs match anyway.
4. Side effects, races, or unguaranteed callback order may not surface immediately.
5. Asserting only `count` and skipping `sum` lets data-loss bugs hide.

### 17.1. Stronger Three-Layer Strategy

- **Independent oracle:** hand-calculated small cases; simple reference implementation for generated cases.
- **Manual splitting/merging:** build fresh containers per chunk and force `combiner` across multiple merge trees.
- **Real pipeline:** compare `stream()` and `parallelStream()` to verify Stream integration contracts.

All three layers complement each other. None alone proves correctness across every thread schedule in concurrent systems.

### 17.2. Never Depend on Scheduler Combiner Call Counts

Adding an `AtomicInteger` to count `combiner` calls inside `parallelStream` helps explore behavior, yet **call counts are not a business contract**. Asserting exactly 4 combiner calls breaks easily across JDK upgrades, input sizes, or parallelism levels.

### 17.3. Parallelism Does Not Fix Broken Associativity

Pure per-element callbacks do not save a broken combiner. Conversely, an associative combiner cannot rescue an accumulator that mutates source inputs or reads shared mutable globals.

## 18. Domain Example: Merging Batched Order Reports

Suppose each order has an ID and a validated non-negative payable amount in **cents**:

```java
record Order(String id, long payableCents) {
    Order {
        Objects.requireNonNull(id, "id");

        if (id.isBlank() || payableCents < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}
```

Target summary report:

```java
record RevenueSummary(long orderCount, long totalCents) {}
```

Immutable merge operation:

```java
RevenueSummary plus(
    RevenueSummary a,
    RevenueSummary b
) {
    return new RevenueSummary(
        Math.addExact(a.orderCount(), b.orderCount()),
        Math.addExact(a.totalCents(), b.totalCents())
    );
}
```

This is a **conceptual definition** of `plus` inside a class or service; it mutates neither input summary.

### 18.1. Hand-Calculated Example Set

```text
O-1: 20,000 cents
O-2: 30,000 cents
O-3:  5,000 cents
O-4: 45,000 cents

Expected:
  orderCount = 4
  totalCents = 100,000
```

Partitions:

```text
[O-1, O-2] | [O-3, O-4]
[O-1] | [O-2, O-3, O-4]
[] | [O-1, O-2, O-3] | [O-4]
```

must all yield `RevenueSummary(4,100_000)` when merged properly without overflow.

### 18.2. Critical Distinction: Order Count vs. Line-Item Count

If order `O-1` contains three line items, **order count** is still `1`. An accumulator operating at the `LineItem` level that increments `orderCount` per line item computes the wrong count.

Tests must state **the input element unit `T`** explicitly and include multi-line orders to catch order-vs-line confusion.

### 18.3. Never Let Report Combiners Perform I/O

If a combiner writes to a database, emits events, or calls a payment system, repartitioning changes **how many side effects happen**. Internal merging should compute purely over in-memory data; persisting reports belongs in a separate step outside the core.

### 18.4. Snapshot Consistency

Correct algebraic merging cannot fix a report if half the orders were queried before a DB update and half afterward. Establish snapshot, timestamp, transaction, or version boundaries when reading sources. **Sound algebra does not replace consistent source data.**

## 19. Complete Java 17+ Program: Exhaustive Partitioning and Multiple Merge Trees

Save the following code into `PartitionMergeTestingDemo.java` and run with **JDK 17+**. It defines `Stats`, a `Collector` with a local mutable accumulator, and tests **independent of parallel-stream scheduling**, with zero external dependencies.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.stream.Collector;
import java.util.stream.IntStream;

public class PartitionMergeTestingDemo {

    record Stats(long count, long sum) {}

    static final class MutableStats {
        long count;
        long sum;

        void add(Integer value) {
            count = Math.addExact(count, 1L);
            sum = Math.addExact(sum, value.longValue());
        }

        MutableStats merge(MutableStats other) {
            count = Math.addExact(count, other.count);
            sum = Math.addExact(sum, other.sum);
            return this;
        }

        Stats finish() {
            return new Stats(count, sum);
        }
    }

    static Collector<Integer, MutableStats, Stats> collector() {
        return Collector.of(
            MutableStats::new,
            MutableStats::add,
            MutableStats::merge,
            MutableStats::finish
        );
    }

    // Simple oracle: does not use the combiner.
    static Stats reference(List<Integer> values) {
        long sum = 0L;

        for (int value : values) {
            sum = Math.addExact(sum, value);
        }

        return new Stats(values.size(), sum);
    }

    static <T> List<List<T>> splitByMask(
        List<T> input,
        int mask
    ) {
        if (input.isEmpty()) {
            return List.of(List.of());
        }

        List<List<T>> parts = new ArrayList<>();
        List<T> current = new ArrayList<>();

        for (int i = 0; i < input.size(); i++) {
            if (i > 0 && (mask & (1 << (i - 1))) != 0) {
                parts.add(List.copyOf(current));
                current = new ArrayList<>();
            }

            current.add(input.get(i));
        }

        parts.add(List.copyOf(current));
        return List.copyOf(parts);
    }

    static MutableStats accumulate(List<Integer> values) {
        var c = collector();
        MutableStats acc = c.supplier().get();

        for (int value : values) {
            c.accumulator().accept(acc, value);
        }

        return acc;
    }

    static Stats mergeFromLeft(
        List<List<Integer>> parts
    ) {
        MutableStats merged = new MutableStats();

        for (List<Integer> part : parts) {
            merged = merged.merge(accumulate(part));
        }

        return merged.finish();
    }

    static Stats mergeFromRight(
        List<List<Integer>> parts
    ) {
        MutableStats merged = new MutableStats();

        for (int i = parts.size() - 1; i >= 0; i--) {
            merged = accumulate(parts.get(i)).merge(merged);
        }

        return merged.finish();
    }

    // Range [start, end), preserving partition order.
    static MutableStats balancedAccumulator(
        List<List<Integer>> parts,
        int start,
        int end
    ) {
        if (start == end) {
            return new MutableStats();
        }

        if (end - start == 1) {
            return accumulate(parts.get(start));
        }

        int middle = start + (end - start) / 2;

        MutableStats left = balancedAccumulator(
            parts, start, middle
        );

        MutableStats right = balancedAccumulator(
            parts, middle, end
        );

        return left.merge(right);
    }

    static Stats mergeBalanced(
        List<List<Integer>> parts
    ) {
        return balancedAccumulator(
            parts, 0, parts.size()
        ).finish();
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void checkPartitions(
        List<Integer> values
    ) {
        Stats expected = reference(values);
        Stats sequential = values.stream()
            .collect(collector());

        Stats parallel = values.parallelStream()
            .collect(collector());

        check(sequential.equals(expected),
            "Sequential collector failed: " + values);
        check(parallel.equals(expected),
            "Parallel collector failed: " + values);

        int choices = values.size() < 2
            ? 1
            : 1 << (values.size() - 1);

        for (int mask = 0; mask < choices; mask++) {
            List<List<Integer>> parts =
                splitByMask(values, mask);

            check(mergeFromLeft(parts).equals(expected),
                "Left merge failed: " + parts);

            check(mergeFromRight(parts).equals(expected),
                "Right merge failed: " + parts);

            check(mergeBalanced(parts).equals(expected),
                "Balanced merge failed: " + parts);
        }
    }

    public static void main(String[] args) {
        List<Integer> fixed =
            List.of(2, 4, 6, 8, 10);

        Stats expected = new Stats(5, 30);

        check(reference(fixed).equals(expected),
            "Hand-calculated oracle mismatch");

        checkPartitions(fixed);  // 2^4 = 16 partitions.
        checkPartitions(List.of());
        checkPartitions(List.of(7));
        checkPartitions(List.of(-5, 2, 0, 7, -4));

        // Verify identity with empty partitions before,
        // between, and after non-empty chunks.
        List<List<Integer>> withEmpties = List.of(
            List.of(),
            List.of(2, 4),
            List.of(),
            List.of(6, 8, 10),
            List.of()
        );

        check(mergeFromLeft(withEmpties).equals(expected),
            "Empty chunks broke left merge");

        check(mergeFromRight(withEmpties).equals(expected),
            "Empty chunks broke right merge");

        check(mergeBalanced(withEmpties).equals(expected),
            "Empty chunks broke balanced merge");

        // Fixed seed enables reproducing failing cases.
        Random random = new Random(2026L);

        for (int round = 0; round < 1_000; round++) {
            int size = random.nextInt(0, 13);
            List<Integer> sample = new ArrayList<>();

            for (int i = 0; i < size; i++) {
                sample.add(random.nextInt(-1_000, 1_001));
            }

            checkPartitions(sample);
        }

        // A good collector does not depend on callback order;
        // verify value equivalence.
        Stats countAndSum = IntStream.rangeClosed(1, 1_000)
            .parallel()
            .boxed()
            .collect(collector());

        check(
            countAndSum.equals(new Stats(1_000, 500_500)),
            "Large sum failed"
        );

        System.out.println("PASS: partition merge tests");
        System.out.println(expected);
        System.out.println(countAndSum);
    }
}
```

Expected output:

```text
PASS: partition merge tests
Stats[count=5, sum=30]
Stats[count=1000, sum=500500]
```

### 19.1. What Does This Program Verify?

- A **hand-calculated oracle** pinning the base case at `(5,30)`.
- A **sequential reference implementation** independent of `combiner`.
- All `16` non-empty contiguous splits for `5` elements.
- Three merge strategies: **left, right, balanced**.
- Empty input, single element, negative numbers, positive numbers, and `0`.
- Empty chunks at the start, middle, and end.
- Fixed-seed generated inputs within a non-overflowing range.
- Real collection via both `stream()` and `parallelStream()`.

### 19.2. Why Not Reuse the Same Accumulators Across All Three Strategies?

`MutableStats.merge` mutates its receiver. Calling `accumulate(part)` inside `mergeFromLeft`, `mergeFromRight`, and `mergeBalanced` creates **fresh containers**. If a test caches one list of `MutableStats` and reuses it across trees, the second tree merges already-mutated accumulators.

That is a **test bug**, not a collector bug.

### 19.3. Why Is This Still Not Universal Proof for Every Input?

- Generated inputs cover a small finite range.
- Bugs might still appear only for other types or huge sizes.
- The three tested trees cover three key shapes, **not every possible binary tree** for larger chunks.
- Tested merges contain no I/O; external races and transactions still require separate tests.
- No benchmarking runs here; comparing sequential and parallel verifies **correctness**, not speed.

To widen coverage further, generate random binary tree shapes, check unbounded math with `BigInteger`, and use a property-based framework with shrinking.

## 20. JUnit 5: Clear Test Names and Verification Data

For Section 19's program, create a test class **in the same package** to access package-private methods.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class PartitionMergeTestingDemoTest {

    static Stream<Arguments> examples() {
        return Stream.of(
            Arguments.of(
                List.of(),
                new PartitionMergeTestingDemo.Stats(0, 0)
            ),
            Arguments.of(
                List.of(7),
                new PartitionMergeTestingDemo.Stats(1, 7)
            ),
            Arguments.of(
                List.of(2, 4, 6, 8, 10),
                new PartitionMergeTestingDemo.Stats(5, 30)
            ),
            Arguments.of(
                List.of(-5, 2, 0, 7, -4),
                new PartitionMergeTestingDemo.Stats(5, 0)
            )
        );
    }

    @ParameterizedTest
    @MethodSource("examples")
    void all_contiguous_partitions_match_hand_calculated_result(
        List<Integer> values,
        PartitionMergeTestingDemo.Stats expected
    ) {
        int choices = values.size() < 2
            ? 1
            : 1 << (values.size() - 1);

        for (int mask = 0; mask < choices; mask++) {
            var parts = PartitionMergeTestingDemo
                .splitByMask(values, mask);

            assertAll(
                () -> assertEquals(
                    expected,
                    PartitionMergeTestingDemo.mergeFromLeft(parts)
                ),
                () -> assertEquals(
                    expected,
                    PartitionMergeTestingDemo.mergeFromRight(parts)
                ),
                () -> assertEquals(
                    expected,
                    PartitionMergeTestingDemo.mergeBalanced(parts)
                )
            );
        }
    }

    @Test
    void empty_segments_are_neutral() {
        var parts = List.of(
            List.<Integer>of(),
            List.of(2, 4),
            List.<Integer>of(),
            List.of(6, 8, 10),
            List.<Integer>of()
        );

        var expected =
            new PartitionMergeTestingDemo.Stats(5, 30);

        assertAll(
            () -> assertEquals(
                expected,
                PartitionMergeTestingDemo.mergeFromLeft(parts)
            ),
            () -> assertEquals(
                expected,
                PartitionMergeTestingDemo.mergeFromRight(parts)
            ),
            () -> assertEquals(
                expected,
                PartitionMergeTestingDemo.mergeBalanced(parts)
            )
        );
    }

    @Test
    void parallel_collection_matches_oracle() {
        var values = List.of(2, 4, 6, 8, 10);

        var result = values.parallelStream()
            .collect(PartitionMergeTestingDemo.collector());

        assertEquals(
            new PartitionMergeTestingDemo.Stats(5, 30),
            result
        );
    }

    @Test
    void ordered_concat_preserves_encounter_order() {
        var a = List.of("A");
        var b = List.of("B", "C");
        var c = List.of("D");

        var left = PartitionMergeTestingDemoTest
            .concat(concat(a, b), c);

        var right = concat(a, concat(b, c));

        assertEquals(List.of("A", "B", "C", "D"), left);
        assertEquals(left, right);
    }

    static List<String> concat(
        List<String> first,
        List<String> second
    ) {
        var result = new java.util.ArrayList<>(first);
        result.addAll(second);
        return List.copyOf(result);
    }
}
```

### 20.1. Note on `@MethodSource` and Loop Messages

`@MethodSource("examples")` reads the `examples` method returning `Stream<Arguments>`. These values are **concrete cases** with independent expectations, never computed from the collector itself.

To report the exact failing `mask`, use `assertEquals(expected, actual, () -> "mask=" + mask + ", parts=" + parts)`. Inside a Java loop where `mask` mutates, capture a **`final` copy of `mask` per iteration** for the lambda message supplier (or build the message string directly) to avoid "local variables referenced from a lambda expression must be final or effectively final."

### 20.2. Using a Property-Based Framework

You can express generating `values` and `mask` as arbitraries/generators bounded against overflow, then compare merge trees. Frameworks like **jqwik** report seeds and shrink counterexamples; this requires separate dependencies and configuration. Exact usage depends on library version, so never treat pseudocode `forAll` as built-in Java API.

### 20.3. Good Tests Are Easy to Diagnose

A useful failure message reports:

- Source input.
- Partitioning or mask.
- Merge tree (left, right, balanced).
- Expected vs. actual.
- Seed/iteration index if randomly generated.

Never report only `"aggregation failed"` and force maintainers to trace millions of records to reproduce.

## 21. Common Misconceptions

1. **"If a Collector passes sequentially, its combiner is right."** False: sequential runs may never call `combiner`.
2. **"Comparing `stream` and `parallelStream` once suffices."** Insufficient: it does not control splits or merge counts.
3. **"Associativity allows reordering partitions."** False: associativity does not imply commutativity.
4. **"Left merge and right merge always give the same result."** Only when associativity holds over the tested domain.
5. **"Returning one shared mutable `ArrayList` from `supplier` saves memory safely."** False: shared accumulators cause self-merging and races.
6. **"Empty chunks never affect anything, so skip testing them."** False: identity bugs multiply default values per chunk.
7. **"Merging two parts just needs returning `left`."** False: drops right-hand data.
8. **"Asserting `containsAll` suffices for lists."** Weak: misses duplicates and wrong ordering.
9. **"When merging statistics, averaging the chunk averages is right."** False whenever chunk sizes differ.
10. **"Only the result type `R` matters, not `A`."** False: `finisher` may need intermediate fields like sum and count.
11. **"You can finish each chunk first and merge with the same combiner."** Never assume that if `A` and `R` differ in type or rules.
12. **"A combiner must return a new instance."** No: mutable combiners may mutate and return `left`.
13. **"Test trees by reusing already-merged mutable accumulators."** False: causes tests to duplicate data themselves.
14. **"We can test every partition of a million elements."** Impractical: partition counts grow exponentially.
15. **"Random tests automatically cover empty and extreme cases."** Not unless generators explicitly emit them.
16. **"An unlogged clock-based random seed is still easy to replay."** False: record both seed and counterexample.
17. **"`Math.addExact` guarantees every grouping gives the same result or exception."** False: intermediate overflow can depend on tree shape.
18. **"`double` addition is strictly associative like mathematical integers."** False: rounding introduces discrepancies.
19. **"One element-count test verifies report merging."** False when monetary sums, error types, or ordering also matter.
20. **"Reordering maps never matters because `Map.equals` ignores order."** Only when encounter order is outside the contract; ordered maps may need order checks.
21. **"When merging two `Result`s, discard errors to keep successes."** False: specify error-priority or error-accumulation policies.
22. **"Pure per-worker functions automatically make the combiner right."** False: combining laws still need separate testing.
23. **"Pure aggregators need no integration tests."** False: source snapshots, transactions, serialization, and real partitioning need integration tests.
24. **"Passing on 3 merge trees proves all trees work."** No: it tests three key families; expand with law tests or random trees.
25. **"Parallel streams are always faster."** No: splitting, merging, and contention overhead can outweigh gains.

## 22. Practice Exercises

**Exercise 1 — Meaning of partitions.** For `[1,2,3,4]`, list at least four **contiguous** partitionings and explain why `[3,4] | [1,2]` breaks source encounter order.

**Exercise 2 — Partition count.** For a sequence of length `n=5`, how many non-empty contiguous partitionings exist? Explain the formula using the `n−1` gaps.

**Exercise 3 — Identity.** For `(count, sum)` stats merged by fieldwise addition, name the neutral element. Write two tests for left and right identity.

**Exercise 4 — Associativity.** Given states `(1,2)`, `(2,10)`, `(2,18)`, compute both left- and right-associated merge trees. Why is this good for catching non-associative combiners?

**Exercise 5 — Non-commutativity.** Use strings `"A"`, `"B"`, `"C"` to illustrate that string concatenation is associative yet changes when operands reorder.

**Exercise 6 — Combiner dropping `right`.** A collector uses `(left,right) -> left`. Construct two populated accumulators forcing a test to detect lost right-hand data without calling `parallelStream`.

**Exercise 7 — Test mutability.** Why should you avoid accumulating once and reusing the same two `MutableStats` objects to test both `combine(combine(A,B),C)` and `combine(A,combine(B,C))`? Write how to create independent inputs.

**Exercise 8 — Empty chunks.** Given `[2,4,6]`, construct chunks `[] | [2,4] | [] | [6] | []`. Compare against direct aggregation and identify which supplier bug this catches.

**Exercise 9 — Weighted averages.** One group holds `[2]`, another holds `[8,10,12]`. Compute the right average, the wrong average-of-averages, and design an accumulator type `A` holding enough info.

**Exercise 10 — Ordered collector.** For `["CREATED","PAID","SHIPPED"]`, write order-preserving left/right merge tests. Should you permute chunks and assert identical lists?

**Exercise 11 — Grouping map.** Two partitions hold counts `{"A":2,"B":1}` and `{"A":3,"C":1}`. Write a combiner that preserves key `"A"` and a test verifying the right output.

**Exercise 12 — Java `Collector`.** Create `Collector<Integer, MutableStats, Stats>` with supplier, accumulator, combiner, and finisher. Identify its four type/component roles and explain why `IDENTITY_FINISH` is omitted.

**Exercise 13 — Independent oracle.** For `[2,4,6,8,10]`, write the hand-calculated expectation. Why is calling `collect(...)` on the collector under test weak as an oracle?

**Exercise 14 — Bit masks.** For `n=4` and mask `101` (bits 0 and 2 set), list the segments generated by `splitByMask` from Section 6.

**Exercise 15 — Seeded random.** Write a loop generating inputs of length 0–12 with values in `[-1000, 1000]`, using a fixed seed and testing all three trees. On failure, what metadata must be logged?

**Exercise 16 — Overflow.** With `(Long.MAX_VALUE,1,-1)`, analyze why two merge trees using `Math.addExact` behave differently. Propose domain bounds or numeric types to test associativity cleanly.

**Exercise 17 — `double`.** Given `(1e16,-1e16,1)`, compute both groupings. Can exact equality be asserted for all `double` inputs?

**Exercise 18 — Parallel.** Why is `stream.collect(c).equals(parallelStream.collect(c))` helpful yet insufficient to prove a combiner obeys laws?

**Exercise 19 — Revenue.** Given four orders of 20,000, 30,000, 5,000, and 45,000 cents, design `RevenueSummary` merging and at least four meaningful partition cases.

**Exercise 20 — Comprehensive test matrix.** Build a test matrix for an order-count and total-amount aggregator covering: empty, singleton, multiple chunks, empty chunks, skewed sizes, negatives if allowed, large values, ordered/unordered, sequential/parallel. Classify which belong to combiner unit tests vs. integration/concurrency tests.

### Suggested Answers

- **Exercise 1:** `[1,2,3,4]`, `[1] | [2,3,4]`, `[1,2] | [3,4]`, `[1] | [2] | [3,4]`; `[3,4] | [1,2]` reorders the source.
- **Exercise 2:** `2^(5−1)=16` ways because there are four independent gaps to cut or leave intact.
- **Exercise 3:** `Stats(0,0)`; both `empty.plus(a)` and `a.plus(empty)` equal `a` by value.
- **Exercise 4:** Both trees yield `Stats(5,30)` within non-overflow bounds; comparing two groupings catches faulty combiners.
- **Exercise 5:** `("A"+"B")+"C" = "A"+("B"+"C") = "ABC"`, yet `"AB" != "BA"`.
- **Exercise 6:** Populate `left` with `[2,4]` and `right` with `[6]`; post-combiner expectation must contain all three. A combiner returning only `left` drops `6`.
- **Exercise 7:** A mutable combiner mutates its receiver; construct fresh `A,B,C` per tree or use immutable values in law comparisons.
- **Exercise 8:** Expected `Stats(3,12)`; a supplier adding a `"DEFAULT"` value or non-neutral count/sum makes results depend on chunk count.
- **Exercise 9:** True average is `(2+8+10+12)/4=8`; wrong average-of-averages gives `(2+10)/2=6`. Store `sum` and `count`, finishing after merging.
- **Exercise 10:** Test `concat(concat(a,b),c)` and `concat(a,concat(b,c))` matching source order; do not require permutation invariance if order is meaningful.
- **Exercise 11:** Use `result.merge(key,count,Long::sum)` or `Math::addExact` per domain; expected `{"A":5,"B":1,"C":1}`.
- **Exercise 12:** `T=Integer`, `A=MutableStats`, `R=Stats`; `finisher` converts mutable accumulator to record so it is not identity finish.
- **Exercise 13:** `Stats(5,30)` computed independently from data; using the combiner under test as oracle can repeat the bug under test.
- **Exercise 14:** `101` cuts after elements 1 and 3 of `[A,B,C,D]` → `[A] | [B,C] | [D]`.
- **Exercise 15:** `Random(2026L)`, generate sample/mask, check left/right/balanced; on failure log seed, round, input, mask, segments, and tree.
- **Exercise 16:** `MAX+1` overflows and throws, whereas `1+(-1)=0` then `MAX+0=MAX` succeeds. Restrict domain so no partial sum overflows, or use `BigInteger` for general associativity.
- **Exercise 17:** `(1e16 + -1e16) + 1 ≈ 1`; `1e16 + (-1e16 + 1) ≈ 0` due to rounding. Pick an appropriate error policy or algorithm.
- **Exercise 18:** Scheduling may skip certain splits; both paths can share a bug. Add independent oracles and manual merging.
- **Exercise 19:** `RevenueSummary(4,100_000)`; test single chunk, two balanced chunks, two skewed chunks, one chunk per order, and empty chunks.
- **Exercise 20:** Unit tests: supplier/accumulator/combiner/finisher, identity/associativity/ordering across concrete partitions; integration tests: real Streams, parallelism, DB snapshots, transactions, and infrastructure errors.

## Conclusion

**Testing aggregations across multiple data partitionings** turns Functional Programming's algebraic laws into **executable checks**. A trustworthy aggregation preserves output meaning as chunk boundaries move and valid merge trees change: **neutral identities add no information, associativity stays invariant under regrouping**, and for ordered data, **chunks never swap positions**.

A strong test suite starts from **independent oracles**, exercises **multiple partitions including empty chunks**, invokes **`combiner` directly** on independent accumulators, compares **left/right/balanced trees**, and adds **sequential/parallel Streams** plus seeded property-based tests. For statistics, retain sufficient intermediate state like `(sum,count)` instead of merging already-finished unweighted values. For machine numbers, define overflow domains and floating-point tolerances before demanding exact equality.

The payoff is not merely more test cases, but **a clear aggregation contract**. When merging logic is pure, intermediate data is cleanly owned, and laws are systematically verified, batch sizes and parallelization strategies can evolve with high confidence—while keeping I/O, transactions, and source-snapshot consistency tested in their proper layers.
