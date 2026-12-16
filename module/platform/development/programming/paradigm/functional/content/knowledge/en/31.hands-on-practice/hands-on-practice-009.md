# Building a Custom Collector and Testing Data Partitioning Strategies

A Java Stream can be processed sequentially or split into multiple parts for parallel execution. If an aggregation is only correct when the data is traversed **from start to finish in a single way**, the result can be wrong when the Stream splits the source into segments, computes intermediate results, and then combines them. Therefore, building a custom `Collector` is not simply writing another loop in lambda form: we must understand the **accumulation state**, the **rule for combining two states**, and the **laws that guarantee the result does not depend on how the data is validly partitioned**.

This hands-on exercise walks through building an order-statistics Collector in Java. Learners will create `supplier`, `accumulator`, `combiner`, and `finisher` themselves; explain the meaning of `Characteristics`; and then test with empty data, boundary cases, every two-way split point, every pair of three-way split points, random split trees, and `parallelStream`. We also deliberately construct broken Collectors to see how a pipeline that **passes sequential tests** can still fail when split or combined.

In the **FUNCTIONAL_PROGRAMMING** module, this lesson connects **pure functional thinking, immutable data, higher-order functions, associative combining, controlled side effects, property-based testing, and parallelization**. In particular, a Collector can use **local mutation** to achieve performance while still returning an immutable result externally; the condition is that accumulation state must never leak or be shared improperly across threads.

> **Version:** Examples use Java 17 or later and require only standard JDK APIs. Code blocks marked "place inside `CustomCollectorLab`" are additional methods/parts for the complete class in section 13, not separate source files. Java `assert` tests require enabling `-ea`; in the main verification helpers of this lesson, we use explicit `AssertionError` so tests do not depend on that flag.

## 1. Practice Objectives

Upon completing this exercise, you can:

1. Explain the roles of **supplier, accumulator, combiner, finisher** and the three `Collector.Characteristics` flags.
2. Design a **locally owned mutable accumulator type**, separated from the **immutable result type**.
3. Build a Collector that computes row counts, accepted/rejected order counts, exact total cents, and min/max.
4. State the invariant of the accumulator and the conditions of **identity element, associativity, and split–combine safety**.
5. Write tests that create a **fresh accumulator** for each data partition, rather than accidentally sharing one state.
6. Test **every cut point**, **all three-way groupings**, **random partition trees**, **reversed data**, and **parallel Streams**.
7. Find counterexamples for a broken combiner even when sequential `stream().collect(...)` may still return the right result.
8. Distinguish **safe combining** from **concurrently updating the same accumulator from multiple threads**.
9. Understand when `UNORDERED`, `CONCURRENT`, and `IDENTITY_FINISH` may be declared, and when they must not be.
10. Verify correctness before benchmarking, handle large data, overflow, object retention, and know when to choose built-in collectors.

## 2. Problem Requirements: Summarizing a Sales Batch

The data source is a list of orders:

~~~java
record Sale(String id, long cents, boolean approved) {}
~~~

Assume a record is **accepted** when:

- `approved == true`.
- `cents > 0`.
- `id` is not empty or whitespace-only.

All other records are **rejected**. These are **exercise rules**, not a universal standard for sales business logic.

The required result type:

~~~java
record SaleSummary(
    long rows,
    long accepted,
    long rejected,
    java.math.BigInteger acceptedCents,
    java.util.OptionalLong minAcceptedCents,
    java.util.OptionalLong maxAcceptedCents
) {}
~~~

In the result:

- `rows` is the total number of records processed.
- `accepted` is the number of eligible records.
- `rejected` is the number of ineligible records.
- `acceptedCents` is the sum of amounts of eligible records, using `BigInteger` to avoid `long` addition overflow.
- Min/max consider accepted orders only; if there are no valid orders, both are `OptionalLong.empty()`.

Invariants:

\[
rows=accepted+rejected,\qquad
accepted\ge0,\ rejected\ge0.
\]

When `accepted == 0`:

\[
acceptedCents=0,\qquad \min=\varnothing,\quad \max=\varnothing.
\]

When `accepted > 0`:

\[
0 < \min \le \max,\quad acceptedCents>0.
\]

## 3. Sample Data and Expected Result

~~~java
import java.util.List;

List<Sale> sample = List.of(
    new Sale("A", 1_200, true),
    new Sale("B", 3_000, true),
    new Sale("C", -100, true),
    new Sale("D", 5_000, false),
    new Sale(" ", 900, true),
    new Sale("E", 200, true)
);
~~~

Result according to specification:

| Field | Value |
|---|---:|
| `rows` | 6 |
| `accepted` | 3 |
| `rejected` | 3 |
| `acceptedCents` | 4,400 |
| `minAcceptedCents` | 200 |
| `maxAcceptedCents` | 3,000 |

Reason: only A, B, and E are accepted; C is negative, D is not approved, and the order with a whitespace-only ID is rejected.

Try computing this table by hand **before** running any code. A Collector can be self-consistent while still violating the **specification**, so you need an oracle or several independent expected cases.

## 4. Why Does a Collector Need More Than One Accumulator?

In `java.util.stream`, the generic type is:

~~~java
Collector<T, A, R>
~~~

Where:

- `T` — element type of the input Stream.
- `A` — **intermediate accumulation container** type.
- `R` — **final result type returned to the caller**.

A Collector typically consists of four functions:

| Component | Conceptual signature | Responsibility |
|---|---|---|
| **supplier** | `() -> A` | Create a **fresh accumulator** for a branch |
| **accumulator** | `(A,T) -> void` | Add one element into a local accumulator |
| **combiner** | `(A,A) -> A` | Merge results from two data partitions |
| **finisher** | `A -> R` | Transform the final state into the published result |

~~~text
                Stream<Sale>
                     |
           split into partitions
         /         |         \
      chunk1     chunk2     chunk3
         |         |         |
     supplier  supplier  supplier
         |         |         |
      Acc1       Acc2       Acc3
         |         |         |
    accumulate accumulate accumulate
         \         |         /
             combiner
                 |
               Acc
                 |
              finisher
                 |
             SaleSummary
~~~

Never assume the runtime will create exactly two branches or invoke the combiner according to a fixed tree. `parallelStream` can split differently depending on source, size, machine load, and framework strategy; a small source may fail to expose a combiner bug.

## 5. A Sequential Collector That "Works" Can Still Be Wrong

An incorrect example:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<Integer, List<Integer>, List<Integer>> broken =
    Collector.of(
        ArrayList::new,
        List::add,
        (left, right) -> left // WRONG: discards the entire right side.
    );

List<Integer> input = List.of(1, 2, 3, 4);
List<Integer> result = input.stream().collect(broken);
~~~

In a sequential collection, the runtime **may not need to call the combiner**, so `result` still looks right. If it is actually split:

~~~text
fold([1,2]) -> [1,2]
fold([3,4]) -> [3,4]
combine(left,right) -> [1,2]   # LOST [3,4].
~~~

**Do not treat a passing `stream()` test as proof that the collector is correct.** We need to test the combiner **directly** on separate accumulators.

## 6. Correct Combining Must Preserve Partition Meaning

Let `fold(xs)` denote the state produced by accumulating every element of `xs` into a fresh accumulator. For two consecutive segments `xs` and `ys`, the result must satisfy:

\[
finish(combine(fold(xs),fold(ys)))
\equiv finish(fold(xs\mathbin{+\!\!+}ys)).
\]

The symbol \(\equiv\) means **equivalent under the result contract**; for the immutable `SaleSummary`, we use `equals`.

Important boundary cases:

\[
combine(emptyAcc,fold(xs))\equiv fold(xs)
\]

\[
combine(fold(xs),emptyAcc)\equiv fold(xs).
\]

For three segments:

\[
combine(combine(a,b),c)
\equiv combine(a,combine(b,c)).
\]

This is **associativity** of combining semantics, not necessarily requiring every accumulator object to have the **same reference identity**. If the combiner mutates the left accumulator, we must create **independent fresh accumulators** when checking the two parenthesizations.

## 7. Required Laws for Parallel Reduction

Algebraic thinking helps express the conditions:

- **Identity element:** an empty accumulator does not change the result.
- **Associativity:** partitions can be merged according to different trees while keeping equivalent results.
- **Accumulator–combiner compatibility:** combining a singleton from the supplier is equivalent to accumulating that element directly.
- **No state leakage:** branches do not mutate one another's containers.
- **Finisher consistency:** converts equivalent accumulators into the same published value.

One way to write the compatibility requirement:

\[
accumulate(a,t)
\equiv combine(a,accumulate(supplier(),t)).
\]

Both sides describe the **state/value after the operation**, not necessarily the same object; `accumulate` has type `BiConsumer<A,T>`, so it returns `void` itself.

### Commutativity Is Not Required Unless the Contract Ignores Order

**Associative** differs from **commutative**. For list concatenation:

~~~text
combine([A],[B]) = [A,B]
combine([B],[A]) = [B,A]
~~~

The two orders **differ**, yet grouping:

~~~text
([A] ++ [B]) ++ [C] = [A] ++ ([B] ++ [C])
~~~

preserves the result. If a Collector cares about **encounter order**, the combiner must respect the order of source partitions when invoked.

## 8. Immutability Separated from Implementation

A clean functional pipeline can use a **locally mutable accumulator**:

~~~java
final class CounterBox {
    long count;

    void addOne() {
        count = Math.addExact(count, 1L);
    }
}
~~~

This does not inherently violate the functional model when:

1. Each branch receives a **fresh** `CounterBox` from the supplier.
2. The accumulator mutates only the container it owns.
3. The combiner merges branch data according to the exact rule.
4. The caller receives only the **result value** produced by the finisher and does not hold a reference to the mutable box.

This is the **encapsulated local mutation** pattern; it differs from a mapper writing into a global `ArrayList` or multiple threads mutating an arbitrary shared box.

## 9. Designing the Immutable Result Type

In this exercise, the result should have a **concrete structure** rather than a `Map<String,Object>`:

~~~java
import java.math.BigInteger;
import java.util.OptionalLong;

record SaleSummary(
    long rows,
    long accepted,
    long rejected,
    BigInteger acceptedCents,
    OptionalLong minAcceptedCents,
    OptionalLong maxAcceptedCents
) {}
~~~

Benefits:

- The compiler knows `acceptedCents` is a `BigInteger`, not a string or `Object`.
- `OptionalLong.empty()` expresses **no min/max** when empty.
- `record` provides value equality across components, convenient for partition tests.
- The result type holds no reference to the internal mutable accumulator.

**Note:** a record is **shallowly immutable**; it does not freeze mutable objects inside it. Here `BigInteger` and `OptionalLong` are immutable types, making safe usage easier than with an `ArrayList` field.

## 10. Boundary Value Handling Rules

The `long` sum of two positive values can overflow:

~~~java
long x = Long.MAX_VALUE;
long y = 1L;
long wrong = x + y; // Long.MIN_VALUE due to overflow in Java.
~~~

If using `long sum`, a money-statistics collector can produce an incorrect value. Therefore:

~~~java
BigInteger sum = BigInteger.ZERO;
sum = sum.add(BigInteger.valueOf(x));
sum = sum.add(BigInteger.valueOf(y));
~~~

We **do not** automatically claim the entire Collector has infinite precision:

- `rows`/`accepted`/`rejected` remain `long`; this exercise uses `Math.addExact` and assumes the record count **does not exceed `Long.MAX_VALUE`**.
- `BigInteger` protects the **total amount** from overflow.
- Min/max are `long` because each `Sale.cents` has type `long`.
- Do not compute an average using `double` in this Collector, avoiding results that depend on rounding order.

Thus we clarify **data type domains and limits** before stating associativity.

## 11. Defining the Accumulator and Internal Invariant

We will use a container with the fields:

~~~java
long rows;
long accepted;
long rejected;
BigInteger sum = BigInteger.ZERO;
boolean hasAccepted;
long min;
long max;
~~~

**Internal invariant:**

\[
rows=accepted+rejected.
\]

`hasAccepted == false` means there is not yet a valid min/max value; at that time, the contents of the `min`/`max` fields have no meaning. When `hasAccepted == true`, they are the min/max of **all valid orders accumulated so far**.

An accumulator represents **intermediate** state, yet it must always remain consistent after every successful `add` or `merge` operation.

### Why Use a Boolean Flag Instead of a Sentinel?

`Long.MAX_VALUE` and `Long.MIN_VALUE` can appear in the input; if a sentinel is used to represent "no min yet", real data could be conflated with the empty state. `hasAccepted` expresses this more accurately and does not depend on any special `long` value.

## 12. Responsibilities of Each Accumulator Operation

**Supplier:** creates `new Acc()` with `rows=accepted=rejected=0`, `sum=0`, `hasAccepted=false`.

**Accumulator:** receives a `Sale`, increments `rows`; if eligible, increments `accepted`, adds cents, and updates min/max; otherwise increments `rejected`.

**Combiner:** adds counts and sum of `right` into `left`, updates min/max, and returns `left`. Does not mutate `right` and retains no reference to `right` inside the result.

**Finisher:** builds the immutable `SaleSummary`, converting `hasAccepted` into the two `OptionalLong` fields.

**Characteristics:** by default declares no special flags. This statistical summary does not depend on input order, but we will discuss `UNORDERED` **only after checking the laws**.

## 13. Complete Code: CustomCollectorLab

This is a **standalone example that can be placed in `CustomCollectorLab.java` in a Java 17+ project**. The exercise does not require learners to create that file in the current workspace; the code is presented for study and self-testing.

~~~java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;
import java.util.OptionalLong;
import java.util.stream.Collector;

public final class CustomCollectorLab {
    private CustomCollectorLab() {}

    record Sale(String id, long cents, boolean approved) {
        Sale {
            Objects.requireNonNull(id, "id");
        }
    }

    record SaleSummary(
        long rows,
        long accepted,
        long rejected,
        BigInteger acceptedCents,
        OptionalLong minAcceptedCents,
        OptionalLong maxAcceptedCents
    ) {}

    static boolean eligible(Sale sale) {
        return sale.approved()
            && sale.cents() > 0
            && !sale.id().isBlank();
    }

    static final class Acc {
        private long rows;
        private long accepted;
        private long rejected;
        private BigInteger sum = BigInteger.ZERO;
        private boolean hasAccepted;
        private long min;
        private long max;

        void add(Sale sale) {
            Objects.requireNonNull(sale, "sale");
            rows = Math.addExact(rows, 1L);

            if (eligible(sale)) {
                accepted = Math.addExact(accepted, 1L);
                sum = sum.add(BigInteger.valueOf(sale.cents()));
                if (!hasAccepted) {
                    min = sale.cents();
                    max = sale.cents();
                    hasAccepted = true;
                } else {
                    min = Math.min(min, sale.cents());
                    max = Math.max(max, sale.cents());
                }
            } else {
                rejected = Math.addExact(rejected, 1L);
            }
        }

        Acc merge(Acc other) {
            Objects.requireNonNull(other, "other");
            if (this == other) {
                throw new IllegalArgumentException(
                    "Cannot combine the same accumulator instance"
                );
            }

            rows = Math.addExact(rows, other.rows);
            accepted = Math.addExact(accepted, other.accepted);
            rejected = Math.addExact(rejected, other.rejected);
            sum = sum.add(other.sum);

            if (other.hasAccepted) {
                if (!hasAccepted) {
                    min = other.min;
                    max = other.max;
                    hasAccepted = true;
                } else {
                    min = Math.min(min, other.min);
                    max = Math.max(max, other.max);
                }
            }

            return this;
        }

        SaleSummary finish() {
            return new SaleSummary(
                rows,
                accepted,
                rejected,
                sum,
                hasAccepted
                    ? OptionalLong.of(min)
                    : OptionalLong.empty(),
                hasAccepted
                    ? OptionalLong.of(max)
                    : OptionalLong.empty()
            );
        }
    }

    static Collector<Sale, Acc, SaleSummary> summaryCollector() {
        return Collector.of(
            Acc::new,
            Acc::add,
            Acc::merge,
            Acc::finish
        );
    }

    static SaleSummary summarize(List<Sale> rows) {
        return rows.stream().collect(summaryCollector());
    }

    public static void main(String[] args) {
        List<Sale> rows = List.of(
            new Sale("A", 1_200, true),
            new Sale("B", 3_000, true),
            new Sale("C", -100, true),
            new Sale("D", 5_000, false),
            new Sale(" ", 900, true),
            new Sale("E", 200, true)
        );

        System.out.println(summarize(rows));
        System.out.println(
            rows.parallelStream().collect(summaryCollector())
        );
    }
}
~~~

### Analyzing the Actual Signatures

In `Collector.of`:

- `Acc::new` is the supplier `Supplier<Acc>`.
- `Acc::add` is equivalent to `(acc,sale) -> acc.add(sale)`, of type `BiConsumer<Acc,Sale>`.
- `Acc::merge` is equivalent to `(left,right) -> left.merge(right)`, of type `BinaryOperator<Acc>`.
- `Acc::finish` is `Function<Acc,SaleSummary>`.

`Collector<Sale,Acc,SaleSummary>` expresses **two distinct types** for the intermediate container and the final result. Therefore, we do **not** use `IDENTITY_FINISH`.

## 14. Sample Output and Invariant Checks

Equivalent output:

~~~text
SaleSummary[
  rows=6,
  accepted=3,
  rejected=3,
  acceptedCents=4400,
  minAcceptedCents=OptionalLong[200],
  maxAcceptedCents=OptionalLong[3000]
]
~~~

The exact single-line formatting is determined by `record.toString()`; here we wrap lines for readability.

Place the following method **inside `CustomCollectorLab`** to check invariants:

~~~java
static void assertValidSummary(SaleSummary summary) {
    if (summary.rows() != Math.addExact(
            summary.accepted(), summary.rejected())) {
        throw new AssertionError("count invariant failed");
    }
    if (summary.accepted() == 0) {
        if (summary.acceptedCents().signum() != 0
                || summary.minAcceptedCents().isPresent()
                || summary.maxAcceptedCents().isPresent()) {
            throw new AssertionError("empty summary invariant failed");
        }
    } else {
        if (summary.acceptedCents().signum() <= 0
                || summary.minAcceptedCents().isEmpty()
                || summary.maxAcceptedCents().isEmpty()
                || summary.minAcceptedCents().getAsLong()
                   > summary.maxAcceptedCents().getAsLong()) {
            throw new AssertionError("nonempty summary invariant failed");
        }
    }
}
~~~

**Caution:** an incorrect summary can **still satisfy invariants** (for example, always returning empty). Therefore, in addition to invariants, we must compare against **expected results from the problem specification** or an independent **reference model**.

## 15. Why Is Mutable State Still Safe Here?

Call:

~~~java
List<Sale> rows = List.of(
    new Sale("A", 100, true),
    new Sale("B", 200, true)
);

SaleSummary result = rows.parallelStream()
    .collect(CustomCollectorLab.summaryCollector());
~~~

**There is no shared `Acc` created by application code**. For a Collector **not declaring `CONCURRENT`**, the reduction mechanism uses independent accumulation containers to avoid multiple tasks mutating one unsafe container together; they are merged using the combiner.

It is **incorrect** to infer from this that every custom collector is thread-safe or that one `Acc` instance can safely accept concurrent `add` calls from multiple threads. `Acc` here is **not thread-safe**; safety relies on the ownership protocol and characteristics of `collect`.

### Externally Only Immutable Values Are Visible

`SaleSummary` uses primitives, `BigInteger`, and `OptionalLong`, so the caller holds no reference to mutate `Acc`. This is an important boundary between **controlled local mutation** and **side effects on shared state**.

## 16. First Check After Writing a Collector: Empty Data

An empty source must yield the identity element:

~~~java
// Place inside CustomCollectorLab.
static void testEmpty() {
    SaleSummary empty = summarize(List.of());

    SaleSummary expected = new SaleSummary(
        0L, 0L, 0L,
        BigInteger.ZERO,
        OptionalLong.empty(),
        OptionalLong.empty()
    );

    if (!expected.equals(empty)) {
        throw new AssertionError(
            "empty: expected=" + expected + ", actual=" + empty
        );
    }
}
~~~

Bugs commonly exposed by the empty case:

- Finisher calls `min` assuming an element always exists.
- Supplier initializes a counter to `1` instead of `0`.
- Combiner erroneously adds a record when merging empty containers.
- `OptionalLong` is created from an invalid sentinel.

**Empty data is not an afterthought:** it is central to the identity law of combining.

## 17. Checking Exactly One Element

With a valid order:

~~~java
static void testSingletonAccepted() {
    SaleSummary actual = summarize(List.of(
        new Sale("A", Long.MAX_VALUE, true)
    ));

    if (actual.rows() != 1
            || actual.accepted() != 1
            || actual.rejected() != 0
            || !actual.acceptedCents()
                .equals(BigInteger.valueOf(Long.MAX_VALUE))
            || actual.minAcceptedCents().orElseThrow()
                != Long.MAX_VALUE
            || actual.maxAcceptedCents().orElseThrow()
                != Long.MAX_VALUE) {
        throw new AssertionError("singleton accepted");
    }
}
~~~

With a rejected order:

~~~java
static void testSingletonRejected() {
    SaleSummary actual = summarize(List.of(
        new Sale("B", 0, true)
    ));

    if (actual.rows() != 1
            || actual.accepted() != 0
            || actual.rejected() != 1
            || actual.acceptedCents().signum() != 0
            || actual.minAcceptedCents().isPresent()) {
        throw new AssertionError("singleton rejected");
    }
}
~~~

Here we verify min/max, total amount, and counts, not just a single field. This forms the baseline before testing more complex partitions.

## 18. Building an Independent Reference Model

If the expected result is computed using `Acc.add` itself and then compared against `Collector.of(Acc::add)`, both sides can **share the same bug**. We need an **easy-to-understand reference implementation**, preferring built-in aggregation APIs.

Place the following method **inside `CustomCollectorLab`**:

~~~java
static SaleSummary referenceModel(List<Sale> rows) {
    List<Sale> acceptedRows = rows.stream()
        .filter(sale ->
            sale.approved()
                && sale.cents() > 0
                && !sale.id().isBlank()
        )
        .toList();

    BigInteger sum = acceptedRows.stream()
        .map(sale -> BigInteger.valueOf(sale.cents()))
        .reduce(BigInteger.ZERO, BigInteger::add);

    OptionalLong min = acceptedRows.stream()
        .mapToLong(Sale::cents)
        .min();

    OptionalLong max = acceptedRows.stream()
        .mapToLong(Sale::cents)
        .max();

    return new SaleSummary(
        rows.size(),
        acceptedRows.size(),
        rows.size() - acceptedRows.size(),
        sum, min, max
    );
}
~~~

This is an exercise-level oracle: the model is based on **filtering approved rows, extracting amounts, and using built-in reductions**. It does not use `Acc` or `merge`, helping catch bugs in the combiner and accumulator structure.

**Limit of independence:** the model still uses the same **business rules** (and therefore could share a misunderstanding of the rules). The hand-computed sample table and boundary-case tests serve as additional cross-checks.

## 19. Comparison Helper with Detailed Error Messages

~~~java
static void assertSame(
    SaleSummary expected,
    SaleSummary actual,
    String context
) {
    if (!expected.equals(actual)) {
        throw new AssertionError(
            context
            + "\nexpected: " + expected
            + "\nactual:   " + actual
        );
    }
    assertValidSummary(actual);
}
~~~

For `record SaleSummary`, `equals` checks each component; `BigInteger` and `OptionalLong` have value-equality semantics, so tests do not have to compare fields manually.

**Debugging tip:** `context` should include **seed, trial, cut point, partition tree**, or generated input so that from an assertion failure we know **how to reproduce it** rather than only seeing "expected != actual".

## 20. Testing Two-Way Splits at Every Cut Point

For a list \(xs\) of length \(n\), there are **\(n+1\)** cut points:

~~~text
[]          | [A, B, C]
[A]         | [B, C]
[A, B]      | [C]
[A, B, C]   | []
~~~

The two **one-side-empty** cases directly test the identity element.

Place inside `CustomCollectorLab`:

~~~java
static Acc fold(List<Sale> rows) {
    Acc acc = new Acc();
    for (Sale sale : rows) {
        acc.add(sale);
    }
    return acc;
}

static void testEveryTwoWayCut(List<Sale> rows) {
    SaleSummary expected = referenceModel(rows);

    for (int cut = 0; cut <= rows.size(); cut++) {
        Acc left = fold(rows.subList(0, cut));
        Acc right = fold(rows.subList(cut, rows.size()));

        SaleSummary actual = left.merge(right).finish();

        assertSame(
            expected,
            actual,
            "two-way cut=" + cut + ", rows=" + rows
        );
    }
}
~~~

Important design points:

- `fold` **creates a fresh `Acc`** every time.
- The two halves share no container.
- `subList` is used to read slices without mutating the source.
- `merge` may mutate `left`; after merging, do not use `left` as if it still held the **pre-merge** result.
- The test compares against `referenceModel(rows)` of the **entire list**, not against a result the combiner itself claims is right.

**Example:** For a six-element list, the test checks all seven cut points. If the combiner ignores `right`, `cut=0` and other cut points will fail.

## 21. Testing Both Empty Sides Separately

Beyond the general test, explicitly verify the two identities:

~~~java
static void testIdentity(List<Sale> rows) {
    SaleSummary expected = referenceModel(rows);

    SaleSummary emptyThenData = new Acc()
        .merge(fold(rows))
        .finish();

    SaleSummary dataThenEmpty = fold(rows)
        .merge(new Acc())
        .finish();

    assertSame(expected, emptyThenData, "empty + data");
    assertSame(expected, dataThenEmpty, "data + empty");
}
~~~

When one side has no valid orders, `hasAccepted` must still update properly from the other side. Test specifically:

~~~java
static void testRejectedOnlyThenAccepted() {
    List<Sale> rejectedOnly = List.of(
        new Sale("R", -1, true),
        new Sale("Q", 100, false)
    );
    List<Sale> acceptedOnly = List.of(
        new Sale("A", Long.MAX_VALUE, true)
    );

    Acc left = fold(rejectedOnly);
    Acc right = fold(acceptedOnly);
    SaleSummary combined = left.merge(right).finish();

    List<Sale> all = new java.util.ArrayList<>(rejectedOnly);
    all.addAll(acceptedOnly);
    assertSame(referenceModel(all), combined, "rejected + accepted");
}
~~~

If the combiner only examines min/max when `left.hasAccepted == true`, this test will immediately reveal the discrepancy.

### Checking Compatibility Between add and merge

A specific law to check: **adding one element directly** must be equivalent to **merging the accumulator with a singleton**. Place inside `CustomCollectorLab`:

~~~java
static void testAddMergeCompatibility(List<Sale> rows) {
    for (int i = 0; i < rows.size(); i++) {
        List<Sale> prefix = rows.subList(0, i);
        Sale next = rows.get(i);

        Acc direct = fold(prefix);
        direct.add(next);

        Acc split = fold(prefix);
        split.merge(fold(List.of(next)));

        assertSame(
            direct.finish(),
            split.finish(),
            "add/merge compatibility, index=" + i
        );
    }
}
~~~

This law focuses on **consistency between the two ways of processing an element**. It does not replace the reference model: if `add` and `merge` share the same bug, a standalone check like this can still pass.

## 22. Testing Every Three-Way Contiguous Split

For \(0\le i\le j\le n\), we have:

~~~text
A = rows[0 .. i)
B = rows[i .. j)
C = rows[j .. n)
~~~

Three-way splits test **parenthesization**:

\[
(A\oplus B)\oplus C
\equiv A\oplus(B\oplus C)
\equiv A\mathbin{+\!\!+}B\mathbin{+\!\!+}C.
\]

Place inside `CustomCollectorLab`:

~~~java
static void testEveryThreeWaySplit(List<Sale> rows) {
    SaleSummary expected = referenceModel(rows);
    int n = rows.size();

    for (int i = 0; i <= n; i++) {
        for (int j = i; j <= n; j++) {
            List<Sale> a = rows.subList(0, i);
            List<Sale> b = rows.subList(i, j);
            List<Sale> c = rows.subList(j, n);

            // Three fresh accumulators are created for each evaluation.
            SaleSummary leftAssociative = fold(a)
                .merge(fold(b))
                .merge(fold(c))
                .finish();

            SaleSummary rightAssociative = fold(a)
                .merge(fold(b).merge(fold(c)))
                .finish();

            String context =
                "three-way i=" + i + ", j=" + j + ", rows=" + rows;

            assertSame(expected, leftAssociative, context + " left");
            assertSame(expected, rightAssociative, context + " right");
        }
    }
}
~~~

**Do not write:**

~~~java
// Mutable test anti-pattern:
// Acc a = fold(partA);
// Acc b = fold(partB);
// Acc c = fold(partC);
//
// Acc left = a.merge(b).merge(c);
// Acc right = a.merge(b.merge(c));
//
// 'a' and 'b' have already been mutated, so the second check
// no longer starts from independent original states.
~~~

With `n` elements, the number of pairs `(i,j)` is around \(O(n^2)\). Use exhaustive three-way splits on **small data**; for larger data, sampling cut points is more reasonable.

## 23. Partitioning Is Not Just "Splitting Down the Middle"

An overly narrow check:

~~~java
int middle = rows.size() / 2;
Acc combined = fold(rows.subList(0, middle))
    .merge(fold(rows.subList(middle, rows.size())));
~~~

tests only **one** split. If one half contains only rejected records or `min` resides in the right branch, many bugs only surface at other cut points.

Cases to target:

- Cutting at the start and end (one side empty).
- Cutting right before/after the first valid record.
- Cutting between extreme values.
- Cutting so one branch has only rejected records.
- Cutting so the left branch has min while the right branch has max.
- Cutting where records have duplicate IDs or duplicate amounts.

**The goal of partition testing** is to produce diverse shapes of **intermediate states**, not merely to try different input rows.

## 24. Testing Random Merge Trees with a Seed

With multiple parts, the runtime can merge according to different trees:

~~~text
       ((A+B) + (C+D))

       (((A+B)+C)+D)

       (A+(B+(C+D)))
~~~

We can construct random yet **reproducible** trees from a seed. Place inside `CustomCollectorLab`:

~~~java
static Acc foldAsRandomTree(
    List<Sale> rows,
    int start,
    int end,
    java.util.SplittableRandom random
) {
    int length = end - start;
    if (length <= 1) {
        return fold(rows.subList(start, end));
    }

    int cut = random.nextInt(start + 1, end);

    Acc left = foldAsRandomTree(
        rows, start, cut, random.split()
    );
    Acc right = foldAsRandomTree(
        rows, cut, end, random.split()
    );

    return left.merge(right);
}
~~~

**Explanation:**

- `start` and `end` form a half-open range `[start,end)`.
- For length 0 or 1, `fold` creates a fresh state from the slice.
- For length greater than 1, pick a valid cut point between the endpoints.
- Both branches use split generators from `random.split()`, producing diverse replayable merge structures.
- Merge using `merge` in **left-before-right order**.

Do not call `Collections.shuffle` on the same source in this step, because we are testing **changing the merge tree while preserving encounter order**. Testing order permutations is a **different** property.

## 25. Random Data Rich in Boundary Values

Generate 0–40 records from these groups:

- `0`, `-1`, and negative amounts.
- `Long.MIN_VALUE`, `Long.MAX_VALUE`.
- Small positive/negative amounts within a bounded range.
- Blank whitespace-only IDs.
- Approval flag `true/false`.
- Some duplicate IDs to verify the Collector does not accidentally use `distinct`.

Place inside `CustomCollectorLab`:

~~~java
static List<Sale> randomSales(
    java.util.SplittableRandom random,
    int size
) {
    List<Sale> rows = new java.util.ArrayList<>();
    for (int i = 0; i < size; i++) {
        int kind = random.nextInt(8);
        long cents = switch (kind) {
            case 0 -> 0L;
            case 1 -> -1L;
            case 2 -> Long.MIN_VALUE;
            case 3 -> Long.MAX_VALUE;
            default -> random.nextLong(-100_000L, 100_001L);
        };

        String id = random.nextInt(6) == 0
            ? " "
            : "SALE-" + random.nextInt(4);

        rows.add(new Sale(id, cents, random.nextBoolean()));
    }
    return List.copyOf(rows);
}
~~~

`Long.MIN_VALUE` will be rejected because it is not positive. `Long.MAX_VALUE` is a valid order when `approved` and ID are valid, helping detect sum overflow if someone changes `BigInteger` back to `long`.

This generator is **not a production data distribution**; it intentionally emphasizes **boundary values** to catch bugs better than generating only positive random numbers.

## 26. Reproducible Comprehensive Test Loop

Place inside `CustomCollectorLab`:

~~~java
static void randomizedPartitionTests() {
    long seed = 20261207L;
    java.util.SplittableRandom random =
        new java.util.SplittableRandom(seed);

    for (int trial = 0; trial < 400; trial++) {
        List<Sale> rows = randomSales(
            random,
            random.nextInt(0, 41)
        );
        SaleSummary expected = referenceModel(rows);
        String context = "seed=" + seed
            + ", trial=" + trial
            + ", rows=" + rows;

        assertSame(expected, summarize(rows), context + " sequential");

        SaleSummary parallel = rows.parallelStream()
            .collect(summaryCollector());
        assertSame(expected, parallel, context + " parallel");

        testEveryTwoWayCut(rows);
        testIdentity(rows);
        testAddMergeCompatibility(rows);
        testReverseOrder(rows);

        // Exhaustive pairs of cut points only for small lists.
        if (rows.size() <= 8) {
            testEveryThreeWaySplit(rows);
        }

        for (int tree = 0; tree < 12; tree++) {
            SaleSummary actual = foldAsRandomTree(
                rows, 0, rows.size(), random.split()
            ).finish();
            assertSame(
                expected,
                actual,
                context + ", tree=" + tree
            );
        }
    }
}
~~~

This loop checks results through multiple ways of **creating and combining containers**:

1. Sequential collection.
2. Parallel collection.
3. Every two-way cut point.
4. Left and right identity elements.
5. Every three-way split point on small lists.
6. Twelve random merge trees per list.

**Seed and input logged in failure messages** help build regression tests when a counterexample is found. Finite tests **do not prove** all datasets are correct; they help uncover counterexamples against algebraically grounded design laws.

## 27. Verifying That the Supplier Truly Creates Independent State

A serious mistake:

~~~java
// DO NOT DO THIS:
// Acc shared = new Acc();
// Supplier<Acc> supplier = () -> shared;
~~~

In that case, different partitions receive **the same accumulator**. When merging, counters get double-counted or data races occur.

Test:

~~~java
static void testSupplierFreshness() {
    Collector<Sale, Acc, SaleSummary> collector =
        summaryCollector();

    Acc first = collector.supplier().get();
    Acc second = collector.supplier().get();

    if (first == second) {
        throw new AssertionError(
            "Supplier returned the same mutable accumulator"
        );
    }

    first.add(new Sale("A", 100, true));

    if (second.finish().rows() != 0) {
        throw new AssertionError(
            "Second accumulator was mutated through aliasing"
        );
    }
}
~~~

**Goal:** check not only reference inequality, but also confirm that mutating the first container does not affect the second.

## 28. Combiner Must Not Corrupt the Right Side

In this lesson's implementation, `merge` **mutates the left side** and **reads the right side**. We do not need to demand that every combiner in the world preserve the right side by contract, yet it is an **implementation convention** that makes combining easier to reason about and avoids cross-branch side effects.

~~~java
static void testRightSideUnchanged() {
    Acc left = fold(List.of(new Sale("A", 100, true)));
    Acc right = fold(List.of(new Sale("B", 200, true)));

    SaleSummary rightBefore = right.finish();
    SaleSummary combined = left.merge(right).finish();
    SaleSummary rightAfter = right.finish();

    assertSame(rightBefore, rightAfter, "right side after merge");
    if (!combined.acceptedCents().equals(BigInteger.valueOf(300))) {
        throw new AssertionError("incorrect merged sum");
    }
}
~~~

Why does this matter? If a combiner mutates the left side while also **clearing data from the right side**, a caller combining multiple branches—or a test checking parenthesizations by reusing state—could observe order-dependent test behavior.

**At the same time:** there is no reason to call `merge(left,right)` concurrently from multiple threads on the same `left`; the collector is not declared concurrent.

## 29. Counterexample 1: Combiner Drops a Field

Suppose we modify:

~~~java
// WRONG, standalone illustration:
// Acc mergeBroken(Acc other) {
//     rows = Math.addExact(rows, other.rows);
//     accepted = Math.addExact(accepted, other.accepted);
//     rejected = Math.addExact(rejected, other.rejected);
//     // Forgot: sum = sum.add(other.sum);
//     // Forgot to update min/max from other.
//     return this;
// }
~~~

A sequential Stream may only call `add`, so every field looks right. But with:

~~~text
left  = fold([Sale(A,100,true)])
right = fold([Sale(B,200,true)])
~~~

The correct result is:

~~~text
rows=2, accepted=2, acceptedCents=300,
min=100, max=200
~~~

The broken combiner may return `acceptedCents=100` and `max=100` even though counts are right. **Tests checking only counts will miss the bug.**

## 30. Counterexample 2: Combiner Uses Subtraction

~~~java
// Algebraically WRONG:
// sum = sum.subtract(other.sum);
~~~

Subtraction lacks the proper identity/associativity for this aggregation:

\[
(a-b)-c \ne a-(b-c)
\]

for many value triples. For example:

~~~text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

If segments are merged into different trees, results differ. This is a **combining-law error**, not merely "unpredictable parallelization".

## 31. Counterexample 3: Direct Average of Averages

An incorrect idea:

~~~java
// WRONG if two branches have different element counts:
// avg = (leftAvg + rightAvg) / 2.0;
~~~

Suppose:

~~~text
Branch A: 1 element [100]         -> avg = 100
Branch B: 3 elements [10,10,10]   -> avg = 10
True average: (100+10+10+10)/4 = 32.5
Average of averages: (100+10)/2 = 55   # WRONG
~~~

When an average is needed, keep a **`(sum,count)` pair** in the accumulator, combine sums and counts, and divide only in the finisher:

\[
average = \frac{sum}{count},\qquad count>0.
\]

For money or precision-sensitive data, use an explicit numeric type and rounding policy, such as `BigDecimal.divide(..., scale, RoundingMode)`. Do not treat `double` as an operation required to be **bit-for-bit** associative across all inputs.

## 32. Counterexample 4: Treating Double Addition as Exact Algebra

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0
~~~

`double` addition is not **strictly associative** due to IEEE 754 rounding. A collector using `double` for sums can yield slightly different values depending on partitioning.

There are three ways to handle this:

- Choose a **more exact numeric model** when the domain requires strict consistency, such as `BigInteger` for money in smallest currency units.
- Set an **error tolerance** appropriate for scientific/measurement requirements, and test equivalence within that tolerance.
- Use a summation algorithm with better numerical stability, while accepting that summation order can affect low-order bits.

**Do not claim `double` is wrong:** it has its own semantics; what is wrong is writing a property asserting that floating-point addition behaves like exact real-number addition.

## 33. Testing Order Independence

For `SaleSummary`, order of orders **does not affect** counts, sum, or min/max. We can add a stronger property:

~~~java
static void testReverseOrder(List<Sale> rows) {
    List<Sale> reversed = new java.util.ArrayList<>(rows);
    java.util.Collections.reverse(reversed);

    assertSame(
        summarize(rows),
        summarize(reversed),
        "reverse input order"
    );
}
~~~

**This is a property of this statistics problem**, not a general requirement for every Collector. For a Collector that builds an ordered list, `collect([A,B])` differing from `collect([B,A])` is completely valid behavior.

Do not conflate:

- **Associativity:** changing parenthesization when merging parts **while preserving order**.
- **Commutativity / order-insensitivity:** reordering parts or elements while still requiring an equivalent result.

## 34. Testing That the Source Is Not Mutated

A Collector must not mutate the source `List<Sale>` in a way that causes other steps to observe changed data:

~~~java
static void testInputUnchanged(List<Sale> rows) {
    List<Sale> before = List.copyOf(rows);

    summarize(rows);
    rows.parallelStream().collect(summaryCollector());

    if (!rows.equals(before)) {
        throw new AssertionError("source was mutated");
    }
}
~~~

This test is meaningful here because `Sale` is a record containing only `String`, `long`, and `boolean` (stable values by contract), and the list is checked structurally. For nested mutable elements, `List.copyOf` is a **shallow snapshot**, insufficient to detect mutations inside element properties.

**Purity lesson:** mutating `Acc` is local and allowed under the Collector contract; mutating `rows` or caller objects is **not allowed** when we promised a read-only source.

## 35. Three Collector.Characteristics

Java provides three important characteristics:

| Characteristic | Contract meaning | This exercise's Collector |
|---|---|---|
| `IDENTITY_FINISH` | The intermediate container can serve directly as the result without an actual finisher transformation | **No**: `Acc` and `SaleSummary` have different types |
| `UNORDERED` | The result is not required to preserve element encounter order | **Can** be used, because count/sum/min/max do not depend on order |
| `CONCURRENT` | The accumulator supports multiple threads accumulating **concurrently into the same container** | **No**: `Acc.add` mutates fields without synchronization |

When declared:

~~~java
static Collector<Sale, Acc, SaleSummary> unorderedSummaryCollector() {
    return Collector.of(
        Acc::new,
        Acc::add,
        Acc::merge,
        Acc::finish,
        Collector.Characteristics.UNORDERED
    );
}
~~~

Choosing `UNORDERED` is appropriate only **because this statistics problem does not preserve order**. It does not mean the Collector will sort or shuffle data. It is a **contract declaration** that element encounter order has no significance for the result.

### Do Not Add UNORDERED Out of Habit

For example, a collector emitting `List<String>` from events in order:

~~~text
input:  [A, B, C]
result: [A, B, C]
~~~

If the contract requires preserving order, **do not declare `UNORDERED`**. Source-permutation tests must match semantics: nobody expects an order-preserving list collector receiving `[B,A]` to return `[A,B]`.

## 36. Parallel Does Not Mean CONCURRENT

Two possibilities that are often confused:

**A. Parallel reduction without a concurrent collector:**

~~~text
Thread 1 -> Separate Acc 1 \
                            -> merge -> SaleSummary
Thread 2 -> Separate Acc 2 /
~~~

**B. Concurrent collector:**

~~~text
Thread 1 -----\
Thread 2 ------> SAME Acc (accumulator must be thread-safe)
Thread 3 -----/
~~~

`Collectors.toList()` and many ordinary collectors can be used with `parallelStream()` **without declaring `CONCURRENT`**. The framework uses separate accumulators under the reduction contract rather than requiring an `ArrayList` or `Acc` to handle all races on its own.

`CONCURRENT` allows calling the accumulator simultaneously on the same container. In that case:

- Counters need thread-safe operations or proper synchronization.
- Sum and min/max must also remain consistent.
- Visibility, atomicity, and multi-field invariants must be guaranteed.
- For ordered sources, concurrent reduction also depends on ordering and collector conditions in the Stream contract.

**Do not add `CONCURRENT` just to "go faster".** Our `Acc` code intentionally does **not** guarantee that.

## 37. Why Is IDENTITY_FINISH Wrong Here?

Intermediate type:

~~~java
CustomCollectorLab.Acc
~~~

Result type:

~~~java
CustomCollectorLab.SaleSummary
~~~

They are not the same. Mutable `Acc` has fields managing temporary min/max; immutable `SaleSummary` uses `OptionalLong` and only publishes values.

If we used:

~~~java
// WRONG:
// Collector.Characteristics.IDENTITY_FINISH
~~~

the runtime is permitted by contract to skip the finisher or treat it as identity, even though the result requires type conversion. That violates the contract, risking runtime cast failures or exposing the accumulator instead of the finalized result.

`Collector.of(supplier, accumulator, combiner)` (the overload without a finisher) is for situations where **`A` is also `R`** and elements collect directly into that container. However, it does not automatically make that container immutable.

### What If the Result Itself Is a Mutable Container?

A `Collector<T,List<T>,List<T>>` may return a mutable list as its result by contract, just as `Collectors.toList()` does not promise an immutable result. What matters is the **specification and collector contract**, not assuming every Collector yields an immutable object.

## 38. Composing a Custom Collector with Built-in Collectors

A well-behaved Collector can serve as a **downstream collector**:

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, SaleSummary> byApproval = rows.stream()
    .collect(Collectors.partitioningBy(
        Sale::approved,
        CustomCollectorLab.summaryCollector()
    ));
~~~

Each group is summarized using our Collector:

- The `true` group contains both accepted orders **and** approved rows with invalid amount/ID; inside the group both `accepted` and `rejected` exist.
- The `false` group contains unapproved orders; by the exercise rules, all of them are rejected.

**Do not mistakenly assume** the `true` group always has `rejected=0`. The responsibility of the grouping predicate and that of the statistics collector are **distinct**.

### When Should You Use Built-in Collectors?

If you only need a count:

~~~java
long count = rows.stream().filter(CustomCollectorLab::eligible).count();
~~~

If you only need a `BigInteger` sum:

~~~java
BigInteger sum = rows.stream()
    .filter(CustomCollectorLab::eligible)
    .map(sale -> BigInteger.valueOf(sale.cents()))
    .reduce(BigInteger.ZERO, BigInteger::add);
~~~

There is no need to write a custom Collector for a simple single aggregation. Our Collector is valuable because it gathers **multiple metrics in a single pass** and is systematically verified for split–combine laws.

## 39. How Do Collector and reduce with Mutable State Differ?

A familiar anti-pattern:

~~~java
// DO NOT DO THIS:
// ArrayList<Integer> result = source.parallelStream()
//     .reduce(
//         new ArrayList<>(),
//         (list, value) -> {
//             list.add(value);
//             return list;
//         },
//         (left, right) -> {
//             left.addAll(right);
//             return left;
//         }
//     );
~~~

`reduce(identity, accumulator, combiner)` carries requirements on **identity/associativity/compatibility**; using a **mutable identity that gets modified** and shared improperly causes `reduce` to violate its contract. Specifically, passing a single mutable instance as identity does not mean the framework will create independent copies.

`collect` is designed for **mutable reduction** where `supplier` creates separate containers, `accumulator` mutates a container, and `combiner` merges them.

**Mental distinction:**

- `reduce` fits combining **values** via an appropriate value operator.
- `collect` fits building a **result container** through an accumulation state with clear ownership.

This does not mean every `reduce` with objects is wrong, nor every collector is right; the issue is **combining algebra and state ownership**.

## 40. Complexity and Performance of the Collector

For \(n\) elements and assuming constant-time cost on counters/min/max:

- `add` performs \(O(1)\) operations per element, **except `BigInteger` arithmetic cost, which depends on the digit length of the sum**.
- Sequential accumulation makes \(n\) calls in total.
- `merge` merges counts, sums, and min/max without iterating over individual `Sale` records again.
- `finish` allocates one record and two `OptionalLong`s without traversing the source.

Because the sum uses `BigInteger`, one should not claim overall time is \(O(n)\) independent of bit-width when inputs and counts are unbounded. At practical monetary scales with clear bounds, the single-pass near-linear model is usually useful.

### Test Cost Also Differs from Production Workloads

- `testEveryTwoWayCut` calls `fold` again for every cut, so total work can be \(O(n^2)\) for a list of length \(n\).
- `testEveryThreeWaySplit` has about \(O(n^2)\) cut pairs, each folding the entire source, reaching up to \(O(n^3)\).
- Random merge trees fold roughly \(n\) elements per tree, with trial count as an additional multiplier.

Exhaustive tests are restricted to **small lists** to buy **high confidence in combining laws**, not run over millions of records.

### Parallel Is Not Always Faster

`parallelStream` incurs work splitting, accumulator allocation, merging, coordinator synchronization, and allocation overhead. For a few hundred rows and simple arithmetic, overhead can exceed useful work. Benchmark after verifying correctness, on representative machines and data.

## 41. Exceptions and Invalid-Data Policy

Our Collector does not throw business errors for `approved=false`, `cents<=0`, or `id.isBlank()`: it **counts rejected records**. However:

- `Sale.id == null` is rejected by the constructor with `NullPointerException` via `requireNonNull`.
- If a null `Sale` resides in a mutable source, `Acc.add` throws an error.
- If counters exceed the `long` domain, `Math.addExact` throws `ArithmeticException`.
- If the collector is used on a source undergoing invalid concurrent mutation, behavior lies outside Stream/source safety preconditions.

**Important:** a collector using a mutable accumulator **does not guarantee rollback of accumulation state** after an exception occurs midway through `add` or `merge`. For instance, if `rows` is incremented and then `accepted` overflows, part of the state has been mutated before throwing. This problem bounds counts within `long`; if **atomic failure** for an operation or transaction is required, it must be designed separately.

If the domain requires **recording individual errors**, a `SaleSummary` with only a `rejected count` may be insufficient. Design instead:

- A **parse/validate** pipeline returning `Result<Sale,SaleError>` per row.
- Or an extended Collector collecting errors by code/group with bounded memory.
- Or two stages: classify per record, then aggregate counts with a Collector that has a clear contract.

**Do not turn `catch(Exception)` inside an accumulator into silently "ignoring" data** if users need to know why failures occurred.

## 42. Comprehensive Test Suite for Practice

Once you have inserted the test methods from sections 14–34 into `CustomCollectorLab`, you can replace the example's `main` method with:

~~~java
public static void main(String[] args) {
    List<Sale> sample = List.of(
        new Sale("A", 1_200, true),
        new Sale("B", 3_000, true),
        new Sale("C", -100, true),
        new Sale("D", 5_000, false),
        new Sale(" ", 900, true),
        new Sale("E", 200, true)
    );

    SaleSummary expectedSample = new SaleSummary(
        6L, 3L, 3L,
        BigInteger.valueOf(4_400L),
        OptionalLong.of(200L),
        OptionalLong.of(3_000L)
    );

    assertSame(expectedSample, summarize(sample), "sample");
    assertSame(
        expectedSample,
        sample.parallelStream().collect(summaryCollector()),
        "sample parallel"
    );

    testEmpty();
    testSingletonAccepted();
    testSingletonRejected();
    testSupplierFreshness();
    testRightSideUnchanged();
    testRejectedOnlyThenAccepted();
    testEveryTwoWayCut(sample);
    testEveryThreeWaySplit(sample);
    testIdentity(sample);
    testAddMergeCompatibility(sample);
    testReverseOrder(sample);
    testInputUnchanged(sample);
    randomizedPartitionTests();

    System.out.println("All collector checks passed");
}
~~~

**Expected outcome:** checks finish without throwing `AssertionError`. If you deliberately break `merge` and rerun, one or more partition checks should fail. That is a **success of the test suite**, not a misuse of Streams.

### Additional Check Step: Do Not Confuse "Green Run" with Proof

Try injecting simulated bugs:

1. Remove `sum = sum.add(other.sum)` from `merge`.
2. Do not propagate `hasAccepted` when the right side holds the first min/max.
3. Increment `rows` twice per element.
4. Make `supplier` return one shared instance.
5. Change `merge` to subtract on one counter.

Each defect should be caught by a corresponding check. If an injected bug still passes, **strengthen the tests** rather than merely increasing random iterations.

## 43. A Workflow for Debugging a Failing Collector

When an error appears such as:

~~~text
seed=20261207, trial=57, cut=3
expected: accepted=4, sum=...
actual:   accepted=4, sum=...
~~~

follow this sequence:

1. **Preserve the input and seed** of the failing case.
2. Print/inspect the two accumulators before merging: counts, sum, min/max, `hasAccepted`.
3. Check whether the combiner drops a field, double-counts, or mutates the right branch.
4. Shrink the input down to a few failing elements; test empty list and singletons.
5. Check three-way groupings using **fresh containers** every time.
6. Recheck the reference model and business specification.
7. Save the shrunk counterexample as a regression test.
8. Only after correctness is verified, measure parallel performance.

### Diagnostic Heuristics

If **sequential passes, split fails**, suspect `combiner` or ownership/supplier.

If **both sequential and split fail**, suspect `accumulator`, eligibility rules, supplier, or finisher.

If **split passes yet parallel fails intermittently**, check shared state, concurrent source mutation, characteristics, and callbacks outside the Collector.

If **results are right yet memory grows**, check whether the accumulator retains references to the whole input, unbounded error lists, or result/source lifecycles.

These are **investigation priority hints**, not proof of a single root cause.

## 44. When Should You Stop at Built-in Collectors?

Before maintaining a custom Collector, ask:

- Do you only need `count()`, `summingLong()`, or `minBy()`?
- Can `Collectors.summarizingLong(...)` work when `long` arithmetic fits the domain and required metrics?
- Can `groupingBy`, `partitioningBy`, or `mapping` with a downstream collector suffice?
- Do you need to combine two independent results via `Collectors.teeing` (Java 12+)?
- Do you need to preserve encounter order or row-by-row error details?
- What measurable benefit will writing a custom combiner bring?

Our Collector was built to **learn split–combine algebra and state management**, while aggregating multiple metrics with `BigInteger`. In production systems, **simplicity and protective test suites** are worth just as much as saving one extra traversal.

## 45. Verifiable Practice Exercises

**Exercise 1 — Identify Collector components.** From `Collector.of(Acc::new,Acc::add,Acc::merge,Acc::finish)`, state types `T`, `A`, `R` in this exercise and why they need not be identical.

**Exercise 2 — Empty state.** Compute every field of `SaleSummary` for `List.of()`. Why are min/max `OptionalLong.empty()` instead of `0`?

**Exercise 3 — Record classification.** Given three rows `("A",100,true)`, `("B",0,true)`, `("C",200,false)`, compute counts, sum, and min/max by hand. Verify with `summarize`.

**Exercise 4 — Supplier.** Replace `Acc::new` with a supplier that always returns the same object. Predict what `testSupplierFreshness` will report and why that implementation fails when the source is split.

**Exercise 5 — Accumulator.** Modify `Acc.add` so blank IDs are rejected while still incrementing `rows` exactly once. Add tests covering IDs `""`, `" "`, and `"A"`.

**Exercise 6 — Combiner.** Deliberately remove `sum = sum.add(other.sum)`. Find the shortest two-partition input that exposes the bug during combining, and compare with sequential collection.

**Exercise 7 — Left/right identity.** Test `combine(empty, fold(xs))` and `combine(fold(xs), empty)`. Why must both sides be checked?

**Exercise 8 — Two-way split.** For a list of five orders, count how many contiguous cut points exist and write a loop checking all of them.

**Exercise 9 — Three-way split.** Given `A=[100]`, `B=[200]`, `C=[300]` (all approved, valid IDs), compute `(A⊕B)⊕C` and `A⊕(B⊕C)`.

**Exercise 10 — Mutable state in tests.** Why can you not reuse already-mutated `Acc a,b,c` when comparing the two parenthesizations? Rewrite using fresh `fold(...)` calls.

**Exercise 11 — Min/max.** Create a case where the left side has no valid rows and the right side has a valid `Long.MAX_VALUE`. Check `hasAccepted` and min/max after merge.

**Exercise 12 — Overflow.** Why is `Long.MAX_VALUE + 1` not an exact `long` sum? What aggregation type replaces it to report the right value?

**Exercise 13 — Average.** Two groups have different counts and averages of 100 and 10, respectively. Why is the average of the two averages generally not the average of the combined data? Propose the right state for the Collector.

**Exercise 14 — Commutativity vs associativity.** Distinguish `(a⊕b)⊕c=a⊕(b⊕c)` from `a⊕b=b⊕a`. Which law does a Collector concatenating lists in encounter order require?

**Exercise 15 — Random split trees.** With a fixed seed, generate multiple merge trees using `foldAsRandomTree`. Why can the same input with different trees expose a faulty combiner?

**Exercise 16 — Property-based tests.** Design a generator covering empty lists, singletons, blank IDs, negative amounts, duplicate IDs, and `Long.MAX_VALUE`. What should be saved when a counterexample is found?

**Exercise 17 — Reference model.** Why can testing `summarize(xs)==fold(xs).finish()` miss bugs? Which more independent oracle was built in this lesson?

**Exercise 18 — Parallel vs concurrent.** Do you need `CONCURRENT` to call `rows.parallelStream().collect(summaryCollector())`? Explain accumulator ownership.

**Exercise 19 — Characteristics.** In this lesson, why are `IDENTITY_FINISH` and `CONCURRENT` wrong, whereas `UNORDERED` can be valid?

**Exercise 20 — Ordered output.** If the Collector is changed to emit `List<String>` in source order, can the same property `summary(xs)==summary(reverse(xs))` be used? Why?

**Exercise 21 — Source mutation.** Build a test checking that the source collection is not modified by the Collector. Why is a shallow snapshot insufficient if elements contain a `StringBuilder`?

**Exercise 22 — Nested aggregation.** Use `Collectors.partitioningBy(Sale::approved,summaryCollector())`. Can the `approved=true` group contain `rejected` orders? Give an example.

**Exercise 23 — Speed.** List at least four measurements when comparing this Collector against built-in `Collectors` or a sequential loop. Why does "parallel" not automatically mean "faster"?

**Exercise 24 — Design another Collector.** Build `Collector<String,?,WordStats>` returning line count, total characters, and longest length. State identity and associativity, write two-way and three-way split tests, and specify the `null` handling contract.

### Answer Hints

1. `T=Sale`, `A=Acc`, `R=SaleSummary`. Mutable `Acc` is collector-owned; summary is the externally published value object.
2. `rows=accepted=rejected=0`, `sum=0`, min/max absent. `0` is a **concrete monetary value**, not the fact that "there are no accepted orders".
3. `rows=3`, `accepted=1`, `rejected=2`, `sum=100`, `min=max=100`.
4. The supplier fails to create fresh instances; branches share state, causing double counting or races. `testSupplierFreshness` detects identical references or mutation leaking into the second container.
5. Check `id.isBlank()` alongside `approved`/`cents`. Every `add` increments `rows` once; IDs `""`/`" "` are rejected, while ID `"A"` is valid if the remaining conditions hold.
6. Two accepted singleton partitions `[100]` and `[200]`. Omitting the right side's sum gives 100 instead of 300; sequential collect may not invoke the combiner.
7. Empty state is the left and right identity. Bugs in `hasAccepted` or empty-branch handling may appear on only one side.
8. There are `n+1=6` cut points for n=5, from `cut=0` to `cut=5`; `testEveryTwoWayCut` demonstrates this completely.
9. Both ways must give `accepted=3`, `sum=600`, `min=100`, `max=300`; total count is 3.
10. `merge` mutates the left object. The two checks need **fresh** `fold(partA)`, `fold(partB)`, `fold(partC)` for each merge tree.
11. After merging, `accepted=1`, `hasAccepted=true`, `min=max=Long.MAX_VALUE`; the left side's rejected count is still added properly.
12. `long` addition overflows into a negative value. Use `BigInteger` and add `BigInteger.valueOf(cents)`.
13. Store `sum` and `count` per group, merge each field, then divide once in the finisher using an appropriate numeric type and rounding mode.
14. Associativity lets you change the **merge tree**; commutativity lets you change operand **order**. A list collector must be associative in encounter order, not necessarily commutative.
15. Different parenthesization trees exercise associativity and empty/min/max state transitions. The seed replays the partition for debugging.
16. Intentionally generate boundary values, not just positive randoms. Save seed, trial, input, tree/cut, and shrunk counterexample.
17. Both sides calling `Acc.add` can share the same bug. `referenceModel` uses built-in Stream filtering and reductions, complemented by the hand-computed sample table.
18. No. Regular collectors can run in parallel using **separate** containers and then merging. `CONCURRENT` requires thread safety when multiple threads accumulate into a single container.
19. `Acc` differs from `SaleSummary` so not identity-finish; `Acc.add` is not thread-safe so not concurrent; statistics do not depend on encounter order so unordered can be valid.
20. No. For an ordered output list, reversing the input validly changes the output. Check order preservation rather than commutativity.
21. Copy the source beforehand and compare afterward. With mutable elements, snapshot nested fields or use immutable value objects to detect mutation.
22. Yes, e.g., `Sale("A",0,true)` is approved yet `cents <= 0`, so it is rejected by the accumulator rule.
23. Update/collect latency, throughput, allocation rate, retained heap, GC, peak memory, CPU. Parallelism adds split/merge/coordination overhead and does not automatically speed up small inputs.
24. Use `Acc{rows, totalChars, longest}`; supplier zeroes fields, accumulator processes one line, combiner sums rows/chars and takes max longest. For `null`, specify rejecting via exception or counting explicitly. Test all cuts and both three-way groupings.

## 46. Checklist Before Using a Custom Collector

1. **Contract:** Are `T`, `A`, `R`, and the expected result clearly documented?
2. **Supplier:** Does every call create an **independent** accumulator in the identity state?
3. **Accumulator:** Is every element processed once, updating all fields consistently?
4. **Combiner:** Does it merge **all** counts, sums, min/max, and required metadata?
5. **Identity:** Does merging with an empty container on **both sides** preserve an equivalent result?
6. **Associativity:** Do both three-way groupings produce equivalent results?
7. **Compatibility:** Is accumulating one element equivalent to merging a singleton from the supplier?
8. **Source:** Does the Collector avoid mutating the input or shared objects outside the contract?
9. **Ownership:** Is the mutable accumulator ever exposed or shared across branches?
10. **Finisher:** Is the result of the right type, safely readable, and handling empty sources?
11. **IDENTITY_FINISH:** Declared only when the finisher is genuinely an identity by contract?
12. **CONCURRENT:** Declared only when the accumulator safely supports concurrent writes?
13. **UNORDERED:** Declared only when output does not require encounter order?
14. **Numeric domain:** Have `long` overflow, `double` rounding, and extreme min/max values been considered?
15. **Errors:** Is there a clear contract for rejected data, `null`, and exceptions?
16. **Simple tests:** Have empty, singleton, accepted/rejected, and duplicate data been tested?
17. **Partition tests:** Have all two-way cuts and three-way groupings on small lists been tested?
18. **Tree tests:** Are multiple merge trees checked with seeds, saving counterexamples?
19. **Oracle:** Is there an independent reference model instead of only comparing the Collector with itself?
20. **Parallel:** Tested on ordered sources with semantically sound mappers/accumulators?
21. **Reproducibility:** Do failures print seed, trial, cut/tree, and input?
22. **Performance:** Benchmarked only after correctness verification, on realistically sized workloads?
23. **Simplicity:** Could a built-in Collector suffice if requirements are simple?
24. **Architecture:** Is mutation encapsulated, with a clear immutable result value?

## 47. Summary

In a Java Collector, the **accumulator** defines how each element is folded in, while the **combiner** defines how results built from data partitions are merged. A correct Collector must produce the same meaningful result whether the source is processed in a single pass, split at any valid cut point, or combined across different trees. Therefore, Collector correctness must be verified through **split–combine laws**, not merely by calling `stream().collect(...)` on a couple of lists.

This hands-on exercise built `Collector<Sale,Acc,SaleSummary>` using a **per-branch private mutable container**, `BigInteger` for total cents, empty-safe min/max tracking, and an immutable `SaleSummary` output. The verification suite covers a **reference model, identity, all two-way cuts, three-way parenthesizations, seeded random merge trees, reversed inputs, and parallel Streams**; the counterexamples show that omitting even a single field in the combiner drops data in ways sequential tests can miss.

**Core principle:** establish **the right contract and combining algebra**, confine **side effects within an explicitly owned accumulator**, test **diverse split and merge shapes**, and only then optimize for parallelism. That turns `Collector` from a convenient API into genuine, verifiable functional programming practice.
