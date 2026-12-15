# Identity and associativity constraints when building a custom Collector

In Java Stream, a **custom `Collector`** describes how to gather elements into a result: creating a container, adding elements, merging containers, and transforming into the final result. For the same collector to yield **equivalent results** whether the Stream processes sequentially or splits into multiple parts in parallel, those functions must satisfy the **identity constraint** and the **associativity constraint**.

These two laws are a *correctness contract*, not merely performance optimization tips. A poorly written collector may happen to produce the right answer during sequential traversal yet overcount, drop data, or return partition-dependent results when `parallelStream()` is called.

## 1. How does a Collector work and get partitioned?

A `Collector<T, A, R>` consists of three types:

- **`T`**: the type of each element from the Stream.
- **`A`**: the mutable accumulation container type (mutable accumulation type).
- **`R`**: the final result type, which may be the same as or different from `A`.

The four core functional components:

| Component | Conceptual type | Responsibility |
| --- | --- | --- |
| `supplier` | `Supplier<A>` | Creates a **new container**, logically in an empty state. |
| `accumulator` | `BiConsumer<A,T>` | Inserts one element into a container. |
| `combiner` | `BinaryOperator<A>` | Merges two accumulated containers and returns a container holding the merged result. |
| `finisher` | `Function<A,R>` | Finalizes the result, such as constructing an immutable `Summary` object from the intermediate container. |

When using `Collector.of(supplier, accumulator, combiner, finisher)`, you provide the functions above. If `A` is also `R` and no separate finisher is needed, there is the `Collector.of(supplier, accumulator, combiner)` overload.

Simulating a **sequential** pipeline:

```text
e = supplier()
accumulator(e, t1)
accumulator(e, t2)
accumulator(e, t3)
result = finisher(e)
```

In **parallel** execution, the library is allowed to partition the data:

```text
a = supplier()                  b = supplier()
accumulator(a, t1)             accumulator(b, t2)
accumulator(a, t3)             accumulator(b, t4)
             \                 /
              combiner(a, b)
                    |
               finisher(...)
```

The number of containers created, how data is partitioned, and the combination order are not things you should hard-code. That is why `supplier`, `accumulator`, `combiner`, and `finisher` must agree on the *meaning* of the result.

## 2. The identity constraint

### 2.1. Exact statement of the law

Let `e = supplier.get()` be **a newly created empty container**. Let `a` be the state accumulated from any group of elements. Merging `a` with `e` must not alter the observable result:

```text
combine(a, e) ≈ a
```

The `≈` symbol means **result equivalence**, not necessarily being the exact same object reference. A combiner may mutate `a` in place and return it, or create another result container, as long as the final aggregation is equivalent.

Example of a collector counting lines and summing quantities:

```text
a = {lines=3, quantity=9}
e = {lines=0, quantity=0}

combine(a, e) = {lines=3, quantity=9}
combine(e, a) = {lines=3, quantity=9}
```

The `Collector` specification specifically states that combining `a` with `supplier.get()` on the right must yield an equivalent result. In typical additive/merging data designs, keep the empty element neutral on **both sides**, since an empty container can also appear as the left branch of combination when an implementation splits groups.

### 2.2. An empty container is not necessarily the number `0`

The neutral element depends on the aggregation operation:

| Aggregation | State from `supplier` | Merging with the empty state |
| --- | --- | --- |
| Sum of quantities | `0` | `a + 0 = a` |
| Record count | `0` | Adds no count. |
| Product | `1` | `a × 1 = a` |
| List concatenation | New, empty list | `a ++ [] = a` |
| Collecting into a `Map` | New, empty `Map` | Does not add or modify existing mappings. |
| Computing an average | `{sum=0, count=0}` | Leaves sum and count unchanged; do **not** initialize "average" to a fake meaningful number. |

`supplier` must create **an independent container on each call**. Never keep a single static `ArrayList` or accumulator object and return it from every `supplier` call: two parallel branches could mutate the same object simultaneously, breaking isolation.

### 2.3. Case violating the identity constraint

Suppose a collector sums monetary amounts, but `supplier` pre-populates a processing fee of `100` for **every container**:

```java
// Illustrative mistake in the context of Box and Purchase in section 5:
() -> {
    Box box = new Box();
    box.totalCents = 100;
    return box;
}
```

When partitioned into three groups, the `100` fee gets added three times; sequentially it might be added only once. Even merging with an "empty" container adds `100`, violating `combine(a, supplier.get()) ≈ a`.

If the business domain requires adding **one fee to the overall result**, initialize the container in a neutral state and add the fee **once** in the `finisher` step (or apply it after `collect`). Never put a one-time charge inside a supplier that may be called multiple times.

## 3. The associativity constraint

### 3.1. Parentheses can be placed anywhere

For accumulated states `a`, `b`, `c`, merging must not change the meaning when regrouping:

```text
combine(combine(a, b), c) ≈ combine(a, combine(b, c))
```

Example with addition:

```text
(2 + 3) + 4 = 2 + (3 + 4) = 9
```

Thanks to associativity, a Stream can accumulate data in parts and merge results independently of the merge tree shape.

**Do not confuse associativity with commutativity.** Ordered list or string concatenation is associative: `(a ++ b) ++ c` equals `a ++ (b ++ c)`, yet it is generally **not commutative**: `a ++ b` differs from `b ++ a`. If the result depends on element order, the collector must respect the Stream's encounter order; do not arbitrarily mark it `UNORDERED`.

### 3.2. Accumulator and combiner must also be compatible

Writing a `combiner` that merely looks "associative" is not enough. It must also represent **the same aggregation** as `accumulator`.

Suppose two source elements are `t1` and `t2`. The following two ways must produce **equivalent `R` results**:

```java
// Way A: accumulate both elements directly
A a1 = supplier.get();
accumulator.accept(a1, t1);
accumulator.accept(a1, t2);
R direct = finisher.apply(a1);

// Way B: accumulate each element into its own container, then merge
A a2 = supplier.get();
accumulator.accept(a2, t1);
A a3 = supplier.get();
accumulator.accept(a3, t2);
R split = finisher.apply(combiner.apply(a2, a3));

// direct must be equivalent to split
```

This is a test closely matching the `Collector` specification: **splitting the computation** must not alter the answer. If the accumulator **adds** quantities while the combiner takes `Math.max` of two partial sums, a pipeline with one container and a pipeline with multiple containers will produce different results.

### 3.3. Valid operations and error-prone ones

| Problem | Recommended merge operation | Reason |
| --- | --- | --- |
| Integer count/sum within valid range | Add partial totals | Has neutral element `0`, associative. |
| Finding maximum value | Take `max` with state tracking empty case | Result is independent of grouping. |
| Concatenating lists in encounter order | Concatenate left list then right list | Has empty list identity and associativity; order **must** be preserved. |
| Decimal currency total | `BigDecimal.add` | Exact decimal addition; specify scale if business rules require. |
| Computing average | Store **`sum` and `count`**, compute `sum/count` in finisher | Unweighted average of averages is usually wrong. |

**Unsuitable:** using `(a, b) -> (a + b) / 2` to "merge averages" of partitions with different element counts. For example, group A has `1` element with value `10`, group B has `3` elements with value `20`: the overall average is `(10+20+20+20)/4 = 17.5`, whereas the average of `10` and `20` is `15`. The right approach keeps both sum and count.

**Caution with floating-point numbers:** `double`/`float` addition is not strictly associative due to rounding, so sequential and parallel results can differ slightly. When aggregating currency, use `BigDecimal` or integer smallest units with overflow checks; when computing floating-point statistics, choose an acceptable tolerance and an appropriate numerical algorithm.

## 4. Verifying result equivalence

`Collector` does not require `combiner` to return the exact same object `a` or `b` by reference. What matters is the resulting value.

- For a collector **without the `UNORDERED` characteristic**, the specification evaluates equivalence via `finisher.apply(a1).equals(finisher.apply(a2))`. If `R` is a custom class, define `equals` properly based on the data to compare.
- For a collector declared **`UNORDERED`**, equivalence need not require the same element order in the result. Use this characteristic only if order truly carries no meaning.
- If `finisher` creates an immutable object `R` distinct from `A`, evaluate equivalence on **`R`**, not using `==` between two `A` containers.
- Test the collector on empty streams, single-element streams, multi-element streams, different partitionings, and both sequential and parallel runs. Matching results in a single parallel run is test evidence, not a mathematical proof for all inputs.

## 5. Complete Java example: Collector aggregating lines, units, and total cents

Problem: each purchase line contains a SKU, quantity, and unit price (in **cents**). We need to return a `Summary` containing:

- `lines`: number of purchase lines;
- `units`: total number of product units;
- `totalCents`: total amount in cents across all lines.

Instead of traversing the data three times, the collector uses a mutable `Box` container and then produces an immutable `Summary`. This section also checks both laws by merging with an empty container and changing parenthesization across three segments.

All the code below uses APIs compatible with **Java 8**, and runs on JDK 17+.

Save as **CollectorLawsDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collector;
import java.util.stream.Stream;

public class CollectorLawsDemo {
    static final class Purchase {
        final String sku;
        final long quantity;
        final long unitPriceCents;

        Purchase(String sku, long quantity, long unitPriceCents) {
            if (quantity < 0 || unitPriceCents < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
            this.sku = Objects.requireNonNull(sku, "sku");
            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }
    }

    static final class Box {
        long lines;
        long units;
        long totalCents;

        void accept(Purchase purchase) {
            long lineCents = Math.multiplyExact(
                purchase.quantity, purchase.unitPriceCents
            );
            lines = Math.addExact(lines, 1);
            units = Math.addExact(units, purchase.quantity);
            totalCents = Math.addExact(totalCents, lineCents);
        }

        Box merge(Box other) {
            lines = Math.addExact(lines, other.lines);
            units = Math.addExact(units, other.units);
            totalCents = Math.addExact(totalCents, other.totalCents);
            return this;
        }

        Summary finish() {
            return new Summary(lines, units, totalCents);
        }
    }

    static final class Summary {
        final long lines;
        final long units;
        final long totalCents;

        Summary(long lines, long units, long totalCents) {
            this.lines = lines;
            this.units = units;
            this.totalCents = totalCents;
        }

        @Override
        public boolean equals(Object obj) {
            if (!(obj instanceof Summary)) {
                return false;
            }
            Summary other = (Summary) obj;
            return lines == other.lines
                && units == other.units
                && totalCents == other.totalCents;
        }

        @Override
        public int hashCode() {
            return Objects.hash(lines, units, totalCents);
        }

        @Override
        public String toString() {
            return "Summary{lines=" + lines
                + ", units=" + units
                + ", totalCents=" + totalCents + "}";
        }
    }

    static Collector<Purchase, Box, Summary> collector() {
        return Collector.of(
            Box::new,       // supplier: new Box, 3 fields = 0
            Box::accept,    // accumulator: add one line
            Box::merge,     // combiner: sum two Boxes
            Box::finish     // finisher: build immutable Summary
        );
    }

    static Box accumulate(List<Purchase> source) {
        Box box = new Box();
        for (Purchase purchase : source) {
            box.accept(purchase);
        }
        return box;
    }

    public static void main(String[] args) {
        List<Purchase> purchases = Arrays.asList(
            new Purchase("NOTEBOOK", 2, 1550),
            new Purchase("PEN", 3, 200),
            new Purchase("BAG", 1, 4900),
            new Purchase("NOTEBOOK", 4, 1550),
            new Purchase("PEN", 1, 200)
        );

        Collector<Purchase, Box, Summary> aggregation = collector();

        Summary sequential = purchases.stream().collect(aggregation);
        Summary parallel = purchases.parallelStream().collect(aggregation);
        Summary empty = Stream.<Purchase>empty().collect(aggregation);

        Summary original = accumulate(purchases).finish();

        // Empty container e is neutral on both right and left.
        boolean rightIdentity = original.equals(
            accumulate(purchases).merge(new Box()).finish()
        );
        boolean leftIdentity = original.equals(
            new Box().merge(accumulate(purchases)).finish()
        );

        List<Purchase> p1 = purchases.subList(0, 2);
        List<Purchase> p2 = purchases.subList(2, 4);
        List<Purchase> p3 = purchases.subList(4, 5);

        // ((a + b) + c) compared with (a + (b + c)).
        Summary leftGrouping = accumulate(p1)
            .merge(accumulate(p2))
            .merge(accumulate(p3))
            .finish();
        Summary rightGrouping = accumulate(p1)
            .merge(accumulate(p2).merge(accumulate(p3)))
            .finish();

        System.out.println("Tuan tu: " + sequential);
        System.out.println("Song song: " + parallel);
        System.out.println("Rong: " + empty);
        System.out.println("Dong nhat phai: " + rightIdentity);
        System.out.println("Dong nhat trai: " + leftIdentity);
        System.out.println("Ket hop: "
            + leftGrouping.equals(rightGrouping));
        System.out.println("Ket qua tuong duong: "
            + sequential.equals(parallel));
        System.out.println("IDENTITY_FINISH: "
            + aggregation.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            ));
    }
}
```

Compile and run in the directory containing the file:

```bash
javac -encoding UTF-8 CollectorLawsDemo.java
java CollectorLawsDemo
```

Expected output (stdout):

```text
Tuan tu: Summary{lines=5, units=11, totalCents=15000}
Song song: Summary{lines=5, units=11, totalCents=15000}
Rong: Summary{lines=0, units=0, totalCents=0}
Dong nhat phai: true
Dong nhat trai: true
Ket hop: true
Ket qua tuong duong: true
IDENTITY_FINISH: false
```

**Why is this aggregation correct?**

1. Each `Box::new` creates a fresh counter with `lines=0`, `units=0`, `totalCents=0`. That is the **neutral state**.
2. `Box::accept` increments the line count, adds quantity, and adds `quantity × unitPriceCents` for **that line**; `Box::merge` adds **the exact same three quantities**, without using a different rule.
3. Adding partial sums is associative within the valid value range; `Math.addExact` and `Math.multiplyExact` fail fast if exceeding the `long` range, preventing silent wrong totals.
4. `Box` objects are mutable, yet each supplier invocation creates a separate object. The collector does **not** have `CONCURRENT`; parallel collection remains safe because sub-containers are isolated under the Stream contract.
5. `Summary` is read-only with respect to state; `equals`/`hashCode` enable verifying equivalence of two independent results. The collector has a **type-converting finisher** from `Box` to `Summary`, so it must not be marked `IDENTITY_FINISH`.
6. The program uses a small dataset for easy verification: `2+3+1+4+1=11` units; total cents is `2×1550 + 3×200 + 1×4900 + 4×1550 + 1×200 = 15000`.

## 6. Diagnosing buggy Collectors: why sequential tests are not enough

### Bug 1: supplier pre-populates fee data

```java
// Wrong if "100 cents" should only be added once for the whole set:
() -> {
    Box b = new Box();
    b.totalCents = 100;
    return b;
}
```

Each branch may receive such a `Box`; `merge` will add multiple `100` charges together. Fix it by having `supplier` return an empty state, and adding the fee once at the end if truly required.

### Bug 2: accumulator adds, combiner drops a field

```java
// Wrong: accumulator sums units, but combiner forgets to sum units.
(left, right) -> {
    left.lines += right.lines;
    left.totalCents += right.totalCents;
    return left;
}
```

With a single `Box`, `units` are summed properly. When merging multiple `Box` instances, the units from the right branch disappear. This breaks the requirement that **the result after partitioning and merging must match the unpartitioned result**.

### Bug 3: taking the "average of averages"

```java
// Wrong when the two groups have different element counts:
(leftAverage, rightAverage) -> (leftAverage + rightAverage) / 2.0
```

The solution is to store `sum` and `count` in state `A`, merge two pairs by **summing sum and summing count**, and compute the average in the finisher. When there are no elements, decide how to represent the empty result (e.g., `OptionalDouble.empty()` or a DTO with `count=0`) rather than dividing by `0`.

### Bug 4: sharing the same accumulation container

```java
// Wrong: supplier returns the exact same mutable list.
List<String> shared = new ArrayList<>();
Supplier<List<String>> supplier = () -> shared;
```

The supplier must return a **new** list each time: `ArrayList::new`. A non-`CONCURRENT` collector works on a parallel stream because the library manages separate containers per branch; if you force multiple branches to share `shared`, you break that isolation.

### Bug 5: relying on call order or side effects

Do not increment an external counter in `accumulator`, modify the source data while the stream is traversing it, or expect `combiner` to always be called once. Such behaviors easily make the result dependent on implementation or parallelism scheduling. Avoid side effects and keep merging semantics deterministic.

## 7. The identity constraint vs `IDENTITY_FINISH`

Similar names, **not the same concept**:

- **Identity constraint:** merging a partial result with an empty container must yield an equivalent result. *Every valid collector must satisfy this law.*
- **`Collector.Characteristics.IDENTITY_FINISH`:** the finisher is the identity function, so type `A` can be returned directly as `R`. This is a **descriptive characteristic** allowing the library to skip the finisher step. Declare it only when genuinely true.
- **`Collector.Characteristics.UNORDERED`:** the result does not promise encounter-order preservation; do not mark if the result requires source element order.
- **`Collector.Characteristics.CONCURRENT`:** the accumulator may be called concurrently on *the same* container. Mark only when the container and update logic handle concurrent access per contract.

Example of a list collector that can return `ArrayList` directly without type conversion:

```java
Collector<String, ?, List<String>> listCollector = Collector.of(
    ArrayList::new,
    List::add,
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
// The of(supplier, accumulator, combiner) form has IDENTITY_FINISH.
```

By contrast, the `Box -> Summary` collector in section 5 does **not** have `IDENTITY_FINISH`, because `Box` and `Summary` are two different types and the finisher performs real work.

## 8. Connection to `reduce` and a testing checklist

With `Stream.reduce(identity, accumulator)`, *identity* is a **neutral value** for the combining operation, such as `0` for addition. With `Collector`, the neutral state is typically a **fresh container from supplier**, and compatibility between accumulator and combiner must be considered. Do not convert an in-place mutating `Box` algorithm to `reduce` with a shared mutable initial value; `collect` is specifically the API for mutable reduction.

When designing a collector yourself, check against these points:

1. **Empty:** does `supplier.get()` create a meaningful empty state, returning an independent container each time?
2. **Identity:** does `combine(a, empty)` preserve the final result of `a`? For this aggregation, does `combine(empty, a)` as well?
3. **Associativity:** is `combine(combine(a, b), c)` equivalent to `combine(a, combine(b, c))` in `R`?
4. **Compatibility:** does accumulating `t1, t2` into one container match accumulating into two containers and merging?
5. **Finisher:** does it produce the final result of the right type, handle the empty case, and avoid a wrong `IDENTITY_FINISH` flag?
6. **Parallelism:** does it avoid shared state, side effects, arbitrary execution-order dependencies, and unfounded `CONCURRENT` declarations?
7. **Boundary data:** are overflow, `null`, negative/invalid inputs, and rounding error covered by clear policies?
8. **Testing:** have you tested empty sets, single elements, multiple partitions, sequential/parallel runs, and compared **values** rather than references?

Automated tests for a few partitionings are helpful, though they do not replace reasoning about the semantics of the merge operation. For **adding integer counts and cent totals within safe bounds**, a `(lines, units, totalCents)` state merged field by field is an easy model to reason about and verify.

## 9. Official documentation

The rules and APIs in this lesson were introduced in Java 8 and remain maintained in modern Java:

- [`Collector<T,A,R>` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html): formal definition of the identity constraint, associativity constraint, supplier/accumulator/combiner/finisher, and characteristics.
- [`Collector.Characteristics` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.Characteristics.html): `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH`.
- [`Stream.collect` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): requirements for sequential and parallel mutable reduction.
- [`Collectors` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): built-in collectors to prefer whenever they already express the requirement.