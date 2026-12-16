# Checking Laws That Must Hold Before Refactoring or Parallelizing

## 1. Why Can a “Seemingly Equivalent” Transformation Still Be Wrong?

A development team has a function summing a list:

```java
long total = amounts.stream()
    .reduce(0L, Long::sum);
```

They want to utilize multiple CPU cores:

```java
long total = amounts.parallelStream()
    .reduce(0L, Long::sum);
```

It seems obvious the result must stay the same. When the data is unmutated, `long` addition follows Java's overflow semantics, callbacks have no side effects, and the source is valid, this change has a sound algebraic foundation. Yet if the combine operation were **subtraction**, **averaging averages**, **floating-point addition with rounding error**, or **updating a shared mutable object**, the two executions could return different results or introduce data races.

The issue is not the `parallel` keyword. The issue is: **does the current transformation satisfy strong enough laws to change grouping or execution order?**

This lesson belongs to the **Design Evaluation** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module focuses on functional thinking at the language-model level: pure functions, immutable data, higher-order functions, composition, recursion, and lazy evaluation; as well as reasoning about side effects, Functor/Monad concepts, and trade-offs when applying functional style to real software. This lesson emphasizes **checking laws before refactoring or parallelizing**, rather than changing APIs and hoping tests catch bugs.

Examples use **Java 17** and JUnit Jupiter 5. The reasoning techniques also apply to Haskell, Scala, Kotlin, JavaScript, C#, and other languages, though exact semantics for overflow, floating point, streams, and effects must be checked against each runtime.

### After This Lesson, You Will Be Able To

1. Identify the **observable contract** of a transformation.
2. Verify **purity, determinism, associativity, identity elements**, and when **commutativity** is needed.
3. Distinguish the laws of two-argument `reduce`, three-argument `reduce`, and `collect`.
4. Detect invalid aggregation formulas when changing how data is partitioned and combined.
5. Explain why `double`, `Math.addExact`, and shared mutable state require separate analysis.
6. Verify Functor/Monad laws over suitable callback domains.
7. Preserve ordering, early exit, exceptions, resources, and side-effect semantics across refactors.
8. Design example-based tests, algebraic law tests, *metamorphic relations*, and sequential/parallel differential tests.
9. Choose safe parallelization strategies or keep execution sequential when preconditions are unmet.
10. Write a reviewable design evaluation record before making changes.

## 2. What Does “Law” Mean in This Lesson?

A **law** is a relationship that values or operations must satisfy within a **clearly stated domain**.

For example, mathematical integer addition:

```text
(a + b) + c = a + (b + c)
```

This is **associativity**. It allows changing parenthesization without changing the mathematical result. A parallel fold can split data into chunks, compute each chunk, and merge results; hence the combine operation must be associative.

However, with **floating-point numbers**, finite precision introduces rounding, so `double` addition is not strictly bitwise associative. With `Math.addExact`, addition may **throw an exception** on an intermediate step depending on grouping, even when the final sum is representable. Never broadly say “addition is always associative” without specifying:

- **Data type:** mathematical integers, wrapping `long`, `double`, `BigInteger`?
- **Input domain:** non-negative, negative allowed, extreme magnitudes?
- **Equivalence notion:** exact equality, bounded tolerance, same error class, same effect trace?
- **Operational conditions:** is the source immutable, callbacks pure, source ordered?
- **Observability:** final value only, or also exceptions, timing, storage state, and side-effect order?

### 2.1. Laws Need Just Enough Strength

To guarantee **total sum** when merging chunks in `reduce`, associativity and the right identity are key. To guarantee **payment command dispatch order**, proving addition is associative is irrelevant. To **swap two filters**, you must verify whether predicates throw, have side effects, or depend on state.

**Conclusion:** Proving one law does not automatically prove an entire refactor is valid.

## 3. Before Reading Code, Map What Must Be Preserved

A design change can affect multiple observable channels:

| Observation axis | Question before refactoring |
| --- | --- |
| Value | Does the result have identical content and rounding policy? |
| Valid domain | Which inputs are accepted or rejected? |
| Exceptions | Which exceptions are thrown and on which branches? |
| Ordering | Are encounter order, tie-breaking, or error order required? |
| Side effects | Are there DB/API calls, state mutations, or emitted events? |
| Concurrency | Is there shared mutable state or data races? |
| Laziness | Does it evaluate extra elements that were previously skipped? |
| Memory | Does it materialize the source or retain objects longer? |
| Resources | Are there files, sockets, or connections requiring `close`? |
| Interface | Does it change mutability, identity, or collection types? |
| Performance | Do speed and memory actually improve? |

An evaluation can distinguish two goals:

- **Behavior-preserving refactor (semantic-preserving):** public contract does not change.
- **Intentional contract change:** e.g., switching from wraparound to rejecting overflow, or from mutable `List` to immutable snapshot.

Never call the second goal a “syntax-only” refactor. When behavior changes, requirements and tests must be approved accordingly.

## 4. First Law: Is the Function Truly Pure?

A *pure function* can be reasoned about solely from its inputs:

```text
f(x) = y
Same x, same stated conditions → same y
Causes no externally observable state changes
```

Example:

```java
static long lineAmount(long price, int quantity) {
    return Math.multiplyExact(price, quantity);
}
```

It reads no clock, writes no DB, and mutates no caller state. Within non-overflowing inputs, it returns a deterministic value; on overflowing inputs, it deterministically throws `ArithmeticException`.

Conversely:

```java
static long currentDiscount(long price) {
    return price > 100
        ? System.currentTimeMillis() % 10
        : 0;
}
```

is not pure under the model above. Calling it again later with the same `price` can return a different result. Parallel execution can alter invocation timing and outputs.

### 4.1. Pure Does Not Mean “No Local Variables”

```java
static long sum(List<Long> input) {
    long total = 0L;

    for (long value : input) {
        total += value;
    }

    return total;
}
```

`total` is reassigned **locally**, yet no mutable state escapes. Given a stable input source, there are no external effects. Distinguish **encapsulated local mutation** from shared mutation observed across threads.

### 4.2. Callbacks Receiving Mutable Objects May Lack Stability

```java
record Entry(String id, java.util.List<Integer> values) {}
```

A record does not deep-copy `values`. If another thread mutates the `List` while the pipeline reads it, the same `Entry` reference does not guarantee identical data. “Immutable inputs during execution” must be enforced by snapshot/ownership design, not merely because an outer object is `final`.

## 5. Associativity: The Law Required to Regroup Operations

A binary operation `⊕` is associative if:

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
```

Examples over appropriate domains:

| Operation | Associative? | Notes |
| --- | --- | --- |
| `BigInteger` addition | Yes | Exact, no `long` overflow |
| String concatenation | Yes | Non-commutative; performance cost is a separate concern |
| List concatenation | Yes | Preserves order; copy cost if immutable |
| `max` on ordered numbers | Yes | Empty input requires separate handling |
| Boolean And/Or | Yes | `true`/`false` are identities |
| Integer subtraction | No | Regrouping changes result |
| Division | No | Not associative in general |
| “Average of two numbers” | No | Does not compute multi-element mean accurately |
| `double` addition | Not strictly | Rounding error changes results |

Example with subtraction:

```text
(10 - 3) - 2 = 5

10 - (3 - 2) = 9
```

Replacing a sequential subtraction loop with `parallel().reduce(...)` using subtraction as combiner can yield different answers across splits. **Never parallelize a non-associative operation by simply adding `parallel()`.**

### 5.1. Associativity Is Not Commutativity

Commutativity means:

```text
a ⊕ b = b ⊕ a
```

String concatenation is **associative**:

```text
("A" + "B") + "C" = "A" + ("B" + "C")
```

yet **not commutative**:

```text
"A" + "B" != "B" + "A"
```

This distinction is decisive when splitting work in parallel while preserving **element order**.

## 6. Identity Elements: Handling Empty Lists and Empty Sub-Partitions

An element `e` is an **identity** for `⊕` if:

```text
e ⊕ x = x
x ⊕ e = x
```

Examples:

| Operation | Identity |
| --- | --- |
| Addition | `0` |
| Multiplication | `1` |
| String concatenation | `""` |
| List concatenation | `[]` |
| And | `true` |
| Or | `false` |
| Set union | Empty set |

Reductions need an identity for **empty sub-partitions** created during merging, not just when the entire input is empty.

### 6.1. `reduce` with a Wrong Identity Cannot Be Saved by Happy-Path Tests

```java
int wrong = List.of(3, 5).stream()
    .reduce(1, Integer::sum);

// 9, whereas the intended sum is 8.
```

`1` is not the identity for addition. Similarly, using `0` for multiplication:

```java
int wrongProduct = List.of(2, 3).stream()
    .reduce(0, (a, b) -> a * b);

// 0, instead of 6.
```

### 6.2. Identity Must Hold on Both Left and Right

Some operations appear to have a “starting value” when folding left-to-right, yet fail:

```text
e ⊕ x = x
x ⊕ e = x
```

When parallel reduction splits the source into segments and merges them, checking only one side is insufficient. The general requirement is a **Monoid**: a type with an associative operation and a two-sided identity element.

## 7. No Business Identity: Use `Optional` Instead of Sentinels

Suppose a function needs the **minimum number in a list**, where the list might be empty.

```java
java.util.OptionalInt min =
    values.stream()
        .mapToInt(Integer::intValue)
        .min();
```

If empty, the result is `OptionalInt.empty()`. A naive `reduce(0, Integer::min)` fails on positive lists:

```java
int wrong = List.of(4, 7).stream()
    .reduce(0, Integer::min);

// 0, not 4.
```

You could use `Integer.MAX_VALUE` as the mathematical identity for `min` across **the entire `int` range**, because for every `int` `x`, `min(MAX_VALUE, x) = x`. Yet on an empty list, returning `Integer.MAX_VALUE` can be mistaken for **an actual data point equal to `MAX_VALUE`**. Thus, even when a technical identity exists, **the business contract for absence** must still be designed explicitly.

## 8. Commutativity: When Is It Required and When Is It Not?

A common misconception:

> “To run in parallel, the combine operation must be commutative.”

This statement is **too strong**. If a pipeline has **encounter order** and the framework preserves ordered reduction semantics, an **associative yet non-commutative** operation like string concatenation can still merge ordered chunks accurately.

Example:

```java
String result = List.of("A", "B", "C")
    .parallelStream()
    .reduce("", String::concat);

// Expected under ordered reduction: "ABC".
```

The key conditions are associativity, identity, and respecting source order. **Commutativity** becomes necessary if the design permits elements or chunks to be **reordered outside encounter order** while preserving the same result.

### 8.1. When Order Is Not Guaranteed

```java
Set<String> ids = new HashSet<>(
    List.of("A", "B", "C")
);
```

`HashSet` does not promise insertion encounter order. Concatenating strings from this source while expecting `"ABC"` is underspecified: you must **make ordering an explicit rule** (e.g., sort by ID) or accept order-independent outputs.

### 8.2. Commutativity Does Not Replace Duplicate Handling

Set union and numeric addition are both commutative, yet differ on duplicates: `A ∪ A = A` in sets, while `1 + 1 = 2`. Replacing a `List` with a `Set`, even with an associative and commutative operation, can lose **occurrence counts** that carry business meaning.

## 9. Basic Laws of `Stream.reduce(identity, accumulator)`

Java Streams support:

```java
T result = stream.reduce(
    identity,
    accumulator
);
```

In this two-argument overload, `accumulator` acts as the combine operator for elements of type `T`, requiring an identity and associativity matching the contract.

Example:

```java
long total = List.of(10L, 20L, 30L)
    .parallelStream()
    .reduce(0L, Long::sum);

// 60L
```

Visualizing parallel evaluation:

```text
[10, 20, 30, 40]
       │
       ├── [10, 20] → 30
       │
       └── [30, 40] → 70
                    │
                    ▼
                30 + 70 = 100
```

Different splits produce different parenthesizations. Associativity makes that difference irrelevant **within the proven domain**.

### 9.1. Do Not Swap in Subtraction Keeping the Same Identity

```java
int result = List.of(10, 3, 2)
    .parallelStream()
    .reduce(0, (a, b) -> a - b);
```

Subtraction is not associative, and `0` is not a two-sided identity for subtraction. The result is not protected by the reduction contract; passing a single test run proves nothing.

### 9.2. Do Not Use `reduce` to Force Side Effects

```java
AtomicInteger calls = new AtomicInteger();

int sum = numbers.parallelStream().reduce(
    0,
    (a, b) -> {
        calls.incrementAndGet();
        return a + b;
    }
);
```

`calls` is not part of the mathematical output. Chunking and accumulator call counts are implementation details; never expect a fixed count or use it for business writes. Verify `sum` correctness; if execution work must be measured, use dedicated instrumentation with clear measurement goals.

## 10. Three-Argument `reduce` Adds a Compatibility Law

Java provides the overload:

```java
U result = stream.reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
);
```

This allows the accumulated type `U` to differ from element type `T`. In return, you must verify **three conditions**:

1. **Identity for combiner:** `combine(e, u) = u` and `combine(u, e) = u`.
2. **Combiner associativity:** `combine(combine(a, b), c) = combine(a, combine(b, c))`.
3. **Accumulator–combiner compatibility:** accumulating `t` onto `u` must match combining `u` with accumulating `t` onto the identity.

Written as a law:

```text
combine(u, accumulate(e, t))
    =
accumulate(u, t)
```

Here `e` is the identity and `u` is any valid accumulated value. Functions must also be **non-interfering** with the source and **stateless** (free of shared mutable state per Stream contract).

### 10.1. Example: Summing String Lengths

```java
int totalLength = List.of(
    "Java", "FP", "Streams"
).parallelStream().reduce(
    0,
    (sum, text) -> sum + text.length(),
    Integer::sum
);

// 4 + 2 + 7 = 13
```

Element type is `String`, accumulated type is `Integer`. Within sums free of arithmetic overflow under the lesson's contract, identity `0`, addition associativity, and compatibility hold.

### 10.2. Example Breaking Compatibility

```java
int wrong = List.of("A", "BB", "CCC")
    .parallelStream().reduce(
        0,
        (sum, text) -> sum + text.length(),
        (left, right) -> left * right
    );
```

`accumulator` adds lengths while `combiner` multiplies subtotals. The two operations are **incompatible**. Results depend on chunking; compiling does not mean the reduction is valid.

## 11. Verifying Laws with Small Units and Partitions

Before benchmarking millions of elements, use tiny groups to reason:

```text
Input = [a, b, c]

Sequential reduction:
    acc(acc(acc(e,a),b),c)

One split:
    combine(
        acc(acc(e,a),b),
        acc(e,c)
    )

Another split:
    combine(
        acc(e,a),
        acc(acc(e,b),c)
    )
```

With proper addition:

```text
e = 0
acc(s,x) = s + x
combine(s1,s2) = s1 + s2
```

all merge trees produce equivalent values within the defined domain.

With a broken operation:

```text
acc(s,x) = (s + x) / 2
combine(a,b) = (a+b)/2
```

the result depends on group size and split points. A single-element list test easily misses this bug.

### 11.1. The Best Tests Often Use Sizes 0, 1, 2, 3

Test first with:

- Empty.
- Single element.
- Two elements.
- Three distinct elements.
- One empty partition and one non-empty partition.
- Reversed order and duplicate elements.
- Arithmetic boundaries near type limits.

If a law fails on three elements, you do not need a million-element parallel run to “prove” it is broken.

## 12. Common Mistake: Using a Mutable Accumulator in `reduce`

The following is **not a safe way to collect a `List`**:

```java
List<Integer> result = numbers.parallelStream().reduce(
    new ArrayList<Integer>(),
    (list, value) -> {
        list.add(value);
        return list;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
```

Main problems:

- The identity passed is **a mutable object**, not an immutable identity value.
- Multiple branches can interact with the same identity object or create invalid aliasing.
- Accumulator/combiner mutate the result object in place, violating `reduce` reasoning assumptions; causing races, duplicates, or corrupted data.
- Reduction guarantees are not preserved simply by having `ArrayList` and `addAll`.

**Never do mutable reduction with `reduce` like this.**

### 12.1. The Right Way: `collect` Manages Accumulator Containers

```java
List<Integer> result = numbers.parallelStream()
    .collect(
        ArrayList::new,
        List::add,
        List::addAll
    );
```

Three callbacks:

1. `supplier`: creates a **fresh container** for an accumulation segment.
2. `accumulator`: folds one element into a container.
3. `combiner`: merges two containers.

This is the **purpose-built mutable reduction API**, distinct from three-argument `reduce`. Never share one global container instance across workers, and never mark a collector `CONCURRENT` unless the accumulator safely supports concurrent updates from multiple threads.

## 13. Collector Laws: Supplier, Accumulator, Combiner, and Finisher

A `Collector<T,A,R>` has:

```text
supplier   : () → A
accumulate : (A,T) → void
combine    : (A,A) → A
finish     : A → R
```

With mutable accumulators, laws are no longer simple value identity checks on objects. We care about **equivalence of finished results** after feeding the same element sequence across valid splits/merges.

### 13.1. Container Identity

Given an empty accumulator `e` and populated accumulator `a`:

```text
finish(combine(a,e)) ≡ finish(a)

finish(combine(e,a)) ≡ finish(a)
```

`≡` denotes equivalence per **result contract**, not necessarily the same reference.

### 13.2. Associativity Across Merge Trees

```text
finish(combine(combine(a,b),c))
    ≡
finish(combine(a,combine(b,c)))
```

Avoid reusing **the same mutable accumulators** across both comparisons so one merge does not mutate the other test's state. Build **independent accumulator instances** from the same input before each check.

### 13.3. Element-Accumulation Compatibility

If `accept(e, t)` yields a container equivalent to accumulating a single element, merging that container into `a` must match adding `t` directly to `a`, where ordering and data types permit.

### 13.4. Characteristics Are Not Decorative Annotations

- `CONCURRENT` requires the accumulator to support safe, correct updates from multiple threads to the same result container.
- `UNORDERED` should only be declared if results do not depend on encounter order.
- `IDENTITY_FINISH` fits only when output `R` truly equals accumulator type `A` per finisher contract.

Misdeclaring characteristics lets the Stream framework apply assumptions the collector does not uphold.

## 14. Computing Averages: Average-of-Averages Is a Trap

Consider the list: `[2, 4, 100]`.

True average:

```text
(2 + 4 + 100) / 3 = 35.333...
```

Sequential folding with `avg(a,b) = (a+b)/2`:

```text
avg(avg(2,4),100)
    = avg(3,100)
    = 51.5
```

Grouped differently:

```text
avg(2,avg(4,100))
    = avg(2,52)
    = 27
```

“Averaging two values” **is not associative**, so it is not a valid combiner for multi-element averages.

### 14.1. Use a Summary Carrying Enough Information

Replace a single `average` number with a pair:

```text
Summary(sum, count)
```

Combine operation:

```text
combine(
    Summary(s1,n1),
    Summary(s2,n2)
)
=
Summary(s1+s2, n1+n2)
```

Identity:

```text
Summary(0,0)
```

Compute average only at the end:

```text
average = sum / count     if count > 0
average = missing         if count = 0
```

This is a **splittable/mergeable aggregation**, provided numeric types and addition rules are chosen appropriately.

## 15. Defining an Exact Summary with `BigInteger`

In Java 17, we can avoid sum overflow using `BigInteger`:

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.MathContext;
import java.util.Optional;

record IntSummary(
    BigInteger sum,
    long count
) {
    IntSummary {
        java.util.Objects.requireNonNull(sum);
        if (count < 0) {
            throw new IllegalArgumentException("negative count");
        }
    }

    static IntSummary empty() {
        return new IntSummary(BigInteger.ZERO, 0L);
    }

    static IntSummary single(long value) {
        return new IntSummary(
            BigInteger.valueOf(value),
            1L
        );
    }

    IntSummary combine(IntSummary other) {
        return new IntSummary(
            sum.add(other.sum),
            Math.addExact(count, other.count)
        );
    }

    Optional<BigDecimal> average() {
        if (count == 0L) {
            return Optional.empty();
        }

        BigDecimal total = new BigDecimal(sum);
        BigDecimal n = BigDecimal.valueOf(count);

        return Optional.of(
            total.divide(n, MathContext.DECIMAL64)
        );
    }
}
```

The **sum** is exact via `BigInteger`. Average uses `MathContext.DECIMAL64` and rounds **only once at the end**. If the domain requires exact decimal scaling, specify `RoundingMode`/scale explicitly rather than treating `DECIMAL64` as a default currency rule.

### 15.1. Count Still Has a Numeric Domain

`Math.addExact(count, other.count)` signals overflow rather than wrapping around. If true element counts can exceed `Long.MAX_VALUE`, `long` is no longer adequate for `count`; the model must change. For an in-memory Java `List`, sizes stay under `int` limits; for multi-day distributed streams, that assumption no longer holds.

## 16. A Law True in Pure Arithmetic Can Fail on Runtime Exceptions

Consider:

```java
long a = Long.MAX_VALUE;
long b = 1L;
long c = -1L;
```

In mathematical integers:

```text
(a + b) + c = a + (b + c) = Long.MAX_VALUE
```

Yet in Java using `Math.addExact`:

```java
// Throws ArithmeticException at MAX_VALUE + 1:
// long left = Math.addExact(
//     Math.addExact(a, b), c
// );

long right = Math.addExact(
    a,
    Math.addExact(b, c)
);

// right == Long.MAX_VALUE
```

Left grouping throws overflow; right grouping succeeds. Hence `Math.addExact` is a **partial operation** on `long` and does not satisfy associativity with respect to “whether an exception is thrown” over the entire `long` range.

### 16.1. Sufficiently Safe Domain

If every summand is **non-negative** and the final sum is `<= Long.MAX_VALUE`, no partial sum exceeds the final sum; exact addition can then be regrouped freely without overflow. With mixed positive and negative numbers canceling out, “final sum fits in `long`” **does not guarantee** intermediate partial sums are safe.

### 16.2. Two Policies That Must Be Distinguished

- **Exact sum rejecting `long` overflow at any evaluation step:** must specify evaluation order and allowed domain.
- **Exact mathematical sum checked for `long` range at the end:** accumulate in `BigInteger` and convert to `long` only after summing completes.

These two policies differ on `[Long.MAX_VALUE, 1, -1]`. Never switch from the first to the second inside a refactor described as “behavior-preserving”.

## 17. Wrapping `long` Addition: Bitwise Associative, Potentially Business-Wrong

Java primitive integers follow fixed-width overflow semantics. For `long`, standard `+` operates modulo \(2^{64}\); therefore **bitwise associativity and commutativity**:

```text
(a + b) + c
    ==
a + (b + c)
```

hold under Java primitive `long` overflow semantics.

That **does not mean the monetary total is right**.

```java
long total = Long.MAX_VALUE + 1L;
// total == Long.MIN_VALUE
```

An operation can have **valid algebraic laws for parallelization** while **violating business requirements** if the business expects exact mathematical sums. Design evaluation involves two separate questions:

1. Can we regroup under current semantics while preserving identical results?
2. Do the current semantics actually satisfy product requirements?

Never use algebraic laws to legitimize a broken overflow policy.

## 18. `double`: Addition Has Rounding Error and Grouping Changes Results

`double` uses finite floating-point representation and rounding. Example:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0
```

In the second expression, `b + c` rounds to `-1e16`, causing `1.0` to vanish.

With `parallelStream().sum()` or a `double`-summing collector, chunking affects rounding error. Never write tests demanding **bitwise equality** across parallel reductions when the arithmetic contract allows approximate floating-point answers.

### 18.1. Choose an Appropriate Equivalence Tolerance

You can specify:

```text
|actual - expected| <= absoluteTolerance
```

or:

```text
|actual - expected|
    <= max(absoluteTolerance,
           relativeTolerance * magnitude)
```

Tolerance must derive from **measurement units, scale, and acceptable accumulated error**. Do not pick `1e-6` blindly for every calculation.

### 18.2. NaN, Infinity, and Signed Zero

`double` also includes:

- `Double.NaN`.
- `Double.POSITIVE_INFINITY` / `NEGATIVE_INFINITY`.
- `+0.0` and `-0.0`.

These require explicit policies if the domain expects finite numbers. `Double.NaN == Double.NaN` evaluates to `false` with `==`; some object comparisons behave differently. Do not design reductions or comparators assuming “normal real numbers” while forgetting NaN/infinity at boundaries.

### 18.3. Money Should Not Rely on `double` When Exactness Matters

Use smallest integer units (like cents) or `BigDecimal` with explicit scale/rounding policies. Note that `BigDecimal` with a `MathContext` rounding **on every step** can still produce grouping-dependent results. For exact sums, perform unrounded additions at intermediate steps and round once at the contracted point.

## 19. Refactoring `map`: Composition Laws Require Pure, Total Functions

Given two pure functions:

```text
f : A → B
g : B → C
```

we expect:

```text
xs.map(f).map(g)
    ≡
xs.map(x -> g(f(x)))
```

Given the same element order and no side effects or unexpected exceptions, both pipelines produce the same values.

Example:

```java
List<String> resultA = values.stream()
    .map(String::strip)
    .map(String::toLowerCase)
    .toList();

List<String> resultB = values.stream()
    .map(value ->
        value.strip().toLowerCase()
    )
    .toList();

assertEquals(resultA, resultB);
```

### 19.1. Check the Null Domain

If `values` contains `null`, both concrete snippets above throw NPE on the null element; however, reordering, adding filters, or materializing intermediates can change when failure occurs. If the contract forbids nulls, state the precondition explicitly; if nulls are allowed, pick transformations meaningful on nulls.

### 19.2. Effectful Callbacks Break “Always Safe” Refactoring

```java
.map(value -> {
    audit.record(value);
    return value.strip();
})
```

When fusing, splitting, or parallelizing pipelines, the order and count of `audit.record` calls can change. Proving identical result lists does not prove identical audit traces.

## 20. Refactoring `filter`: Merging Predicates Differs from Reordering Predicates

For pure, deterministic, total predicates:

```text
filter(p).filter(q)
    ≡
filter(x -> p(x) && q(x))
```

over the same source selection.

Example:

```java
List<Integer> a = numbers.stream()
    .filter(n -> n > 0)
    .filter(n -> n % 2 == 0)
    .toList();

List<Integer> b = numbers.stream()
    .filter(n -> n > 0 && n % 2 == 0)
    .toList();
```

When `p` and `q` are pure, non-throwing, and stateless, outputs match.

**However, swapping order:**

```text
filter(p).filter(q)
    vs
filter(q).filter(p)
```

can alter callback invocation counts, failure timing, and performance cost. If `q` assumes `p` already filtered out invalid values, swapping them introduces new exceptions.

### 20.1. Divide-by-Zero Counterexample

```java
List<Integer> values = List.of(0, 2, 4);

List<Integer> safe = values.stream()
    .filter(n -> n != 0)
    .filter(n -> 10 / n > 2)
    .toList();
```

Swapping the two filters causes `10 / n` to run with `n = 0`, throwing `ArithmeticException`. You cannot justify this via “logical AND is commutative” when predicates are **partial operations that can throw**.

## 21. Distribution Law Over List Concatenation

For `map(f)` with a pure, total `f`:

```text
map(f, xs ++ ys)
    =
map(f, xs) ++ map(f, ys)
```

This is a useful *metamorphic relation* for verifying splitting a source into two segments before transforming.

Example:

```java
List<Integer> left = List.of(1, 2);
List<Integer> right = List.of(3);

List<Integer> together = Stream.concat(
    left.stream(),
    right.stream()
).map(n -> n * 2).toList();

List<Integer> separately = Stream.concat(
    left.stream().map(n -> n * 2),
    right.stream().map(n -> n * 2)
).toList();

assertEquals(together, separately);
```

Similarly, `filter` with a pure predicate distributes over list concatenation.

### 21.1. Do Not Apply This Law to Every Operation

`sorted(xs ++ ys)` **does not equal** `sorted(xs) ++ sorted(ys)` in general. Concatenating two separately sorted lists does not produce a globally sorted list.

Example:

```text
xs = [3, 1]  → sorted(xs) = [1, 3]
ys = [2]     → sorted(ys) = [2]

sorted(xs ++ ys) = [1, 2, 3]
sorted(xs) ++ sorted(ys) = [1, 3, 2]
```

Therefore, parallel sorting requires a proper **merge of sorted sequences**, not merely concatenating sub-results.

## 22. Swapping Stages Requires Preserving Preconditions

Consider the pipeline:

```java
data.stream()
    .filter(p)
    .map(f)
```

To rewrite it as:

```java
data.stream()
    .map(f)
    .filter(q)
```

we need the equivalence:

```text
p(x)  ⇔  q(f(x))
```

across the input domain, and `f` must be well-defined even on inputs previously filtered out by `p` if `f` now runs first.

For instance, if `f` parses integers and throws on bad strings while `p` drops blank strings:

```java
List<String> values = List.of("", "10");

// Original: filter blanks, then parse.
List<Integer> good = values.stream()
    .filter(s -> !s.isBlank())
    .map(Integer::parseInt)
    .toList();
```

Moving `map(Integer::parseInt)` earlier attempts to parse `""` and throws. Beyond predicate equivalence on values, you must check **the domain of definition of every stage**.

## 23. Functor Laws: Identity and Composition

A Functor provides `map` to transform inner values while preserving context structure. Two key laws:

**Identity**

```text
fa.map(identity) = fa
```

**Composition**

```text
fa.map(f).map(g)
    = fa.map(x -> g(f(x)))
```

With Java `Optional`:

```java
Optional<Integer> some = Optional.of(7);
Optional<Integer> none = Optional.empty();

assertEquals(
    some,
    some.map(java.util.function.Function.identity())
);

assertEquals(
    none,
    none.map(java.util.function.Function.identity())
);
```

### 23.1. Test Both `Some` and `None`

If you only test `Optional.of(7)`, a broken implementation mishandling the empty branch slips past. Use `Optional.empty()` as well to test absence.

### 23.2. Laws Do Not Permit Arbitrary Callbacks

In Java, `Optional.map` converts a `null` mapper return into `Optional.empty()`. `Optional.flatMap` forbids callbacks returning `null`. Therefore, abstract laws must be stated **over pure, total, non-null functions compatible with the contract**.

A callback that logs, reads the clock, mutates external variables, or throws state-dependent exceptions can break effect equivalence even when output values match.

## 24. Monad Laws: Three Laws of `flatMap`

For a context type with `pure` and `flatMap`, the standard laws are:

**Left identity**

```text
pure(a).flatMap(f) = f(a)
```

**Right identity**

```text
m.flatMap(pure) = m
```

**Associativity**

```text
m.flatMap(f).flatMap(g)
    =
m.flatMap(x -> f(x).flatMap(g))
```

`Optional` example:

```java
java.util.function.Function<Integer, Optional<Integer>>
    halfIfEven = n -> n % 2 == 0
        ? Optional.of(n / 2)
        : Optional.empty();

java.util.function.Function<Integer, Optional<String>>
    label = n -> Optional.of("n=" + n);

Optional<Integer> m = Optional.of(8);

Optional<String> left = m
    .flatMap(halfIfEven)
    .flatMap(label);

Optional<String> right = m.flatMap(n ->
    halfIfEven.apply(n).flatMap(label)
);

assertEquals(left, right);
```

### 24.1. Empty/Failure Branches Are Central

Test `m = Optional.empty()`, `m = Optional.of(8)`, and `m = Optional.of(7)` (where `halfIfEven` returns empty). Do not infer laws from happy paths alone.

### 24.2. Monad Laws Do Not Accumulate Errors Automatically

`flatMap` lets subsequent steps **depend on the previous step's success value**. For `Result`/`Validation`, this naturally yields fail-fast semantics. If the goal is **accumulating independent errors**, you need Applicative combination and an associative error-merging operation. Never conflate the two sets of laws.

## 25. Error-Accumulating Applicative: Error Merging Needs Laws Too

A `Validation<T>` with `Success(value)` or `Failure(errors)` can combine two independent outcomes:

```text
map2(Success(a), Success(b), f)
    = Success(f(a,b))

map2(Failure(e1), Failure(e2), f)
    = Failure(e1 ++ e2)
```

If `++` concatenating errors were not associative, grouping checks via `map3`/`map4` could alter the error list.

### 25.1. Error Ordering Can Be Part of the Contract

```text
[name.required] ++ [email.invalid]
    = [name.required, email.invalid]
```

Swapping operands yields a different list. Ordered error lists use an **associative, non-commutative** merge. If independent validators execute concurrently, **restore errors to canonical field order** rather than taking Future completion order.

### 25.2. Dependent Errors Cannot Be Built Without Prerequisite Values

If checking `province` requires a parsed `country`, province–country validation cannot run as a fully independent branch. Use Applicative for independent checks, then `flatMap`/`andThen` for dependent checks. Combinator laws must reflect **the actual data-dependency graph**.

## 26. Laws Do Not Erase Side Effects: Functional Core and Imperative Shell

A useful architecture:

```text
Input
  │
  ▼
Imperative shell
  │ read/store/network/time
  ▼
Stable snapshot
  │
  ▼
Functional core
  │ map/filter/fold/combine
  ▼
Pure result
  │
  ▼
Imperative shell
  │ persist/publish/respond
  ▼
Observed effects
```

Inside the functional core, associativity and composition laws apply once the data domain is established. In the shell, effect order carries business meaning: **save order before publishing event**, **never charge twice**, **never send email when validation fails**.

### 26.1. Do Not Use `parallelStream` to Replace an Ordered Command Queue

```java
orders.parallelStream()
    .forEach(order -> paymentGateway.charge(order));
```

Even when orders are data-independent, `charge` is an **external side effect** with rate limits, timeouts, retries, ordering, and idempotency constraints. Naive parallelization alters behavior. Any deliberate concurrency requires dedicated orchestration, transactions, idempotency, and load bounds.

**Laws of summing money are not laws of payment execution.**

## 27. Mutation, Aliasing, and Data Races: Valid Addition Can Still Produce Wrong Totals

Counterexample:

```java
long[] total = {0L};

values.parallelStream().forEach(value ->
    total[0] += value
);
```

`total[0] += value` is not an atomic read-modify-write. Threads can read stale values simultaneously and overwrite one another, producing wrong totals. Associativity of addition **cannot fix a race on a shared accumulator**.

Similarly:

```java
List<Integer> collected = new ArrayList<>();

values.parallelStream().forEach(collected::add);
```

`ArrayList` is unsafe for concurrent updates from multiple threads. Elements may be lost, corrupted, or crash. Switching to a synchronized list addresses only basic access safety, **not encounter order** or performance.

### 27.1. Safer Alternatives

```java
long total = values.parallelStream()
    .mapToLong(Long::longValue)
    .sum();
```

or:

```java
List<Long> copy = values.parallelStream()
    .toList();
```

When the source is an ordered `List`, `toList()` returns a structurally unmodifiable `List` in the Stream's encounter order. Do not automatically assume nested element objects are immutable.

## 28. Non-Interference: Do Not Mutate the Source During Traversal

This snippet is hazardous:

```java
List<Integer> values = new ArrayList<>(
    List.of(1, 2, 3)
);

values.stream()
    .peek(n -> {
        if (n == 2) {
            values.add(4);
        }
    })
    .forEach(System.out::println);
```

Modifying the source while the pipeline traverses it violates non-interference for standard collections and can trigger `ConcurrentModificationException` or undefined behavior.

Switching from a loop to a Stream does not permit mutating the same collection mid-traversal.

### 28.1. Design Immutable Inputs

A snapshot:

```java
List<Integer> snapshot = List.copyOf(values);

long total = snapshot.parallelStream()
    .mapToLong(Integer::longValue)
    .sum();
```

keeps the `List` structure stable. If elements are mutable entities, `List.copyOf` does not deep-copy internal state; value snapshots or explicit ownership rules are needed.

## 29. Laziness and Short-Circuiting: Refactoring Can Evaluate Extra Data

Consider:

```java
Optional<Integer> result = values.stream()
    .map(Parser::parse)
    .findFirst();
```

If the `List` has a valid first element followed by an invalid element, the pipeline can return the first value **without parsing later elements**.

If refactored to:

```java
List<Integer> parsed = values.stream()
    .map(Parser::parse)
    .toList();

Optional<Integer> result =
    parsed.stream().findFirst();
```

the new version traverses the entire source and throws on later invalid elements. The two pipelines **differ in error semantics** even though they agree on “all-valid” inputs.

### 29.1. Do Not Put Mandatory Side Effects Inside `peek`

```java
long count = values.stream()
    .peek(value -> audit.record(value))
    .count();
```

For sized sources, `count()` can skip traversing elements and omit calling `peek`. Auditing is a mandatory business behavior and must never sit in a stage the Stream is allowed to skip.

## 30. Exceptions in Parallel Streams: Error Type and “First” Error Need Re-Examination

A transformation can fail on multiple elements:

```java
static int parsePositive(String text) {
    int value = Integer.parseInt(text);

    if (value <= 0) {
        throw new IllegalArgumentException(
            "must be positive"
        );
    }

    return value;
}
```

With `["bad", "-1", "10"]`, a sequential pipeline encounters `"bad"` first. In a parallel pipeline, different tasks may fail on different elements, and exception propagation can differ.

If the contract requires **reporting the first error in source order**, do not rely on thrown exceptions from a parallel mapper. Instead, use validation returning **indexed errors** and merge by smallest index or collect all errors in order.

### 30.1. “Both Throw Some Error” Is Not Always Enough

A signup API may promise an exact error code; a batch importer may need to identify the failing row. When evaluating parallelization, inspect:

- Error type and code.
- Associated row/field.
- Cause/chaining if exposed.
- Whether side effects completed prior to failure.
- Cancellation policy for remaining tasks.

Never assume every parallel schedule throws **the exact same exception instance or first message**.

## 31. `findFirst`, `findAny`, and Source Order

`findFirst` means “the first element” with respect to encounter order. `findAny` may select any matching element; it helps when deterministic order is unnecessary.

```java
List<Integer> values = List.of(8, 3, 5);

Optional<Integer> first = values
    .parallelStream()
    .findFirst();

// Optional.of(8)
```

Replacing `findFirst` with `findAny` for speed allows `3` or `5` as valid results, **breaking the “first element” contract**.

### 31.1. Tie-Breaking Is Also an Ordering Rule

If the business wants the cheapest product and breaks ties by smallest ID, write an explicit comparator:

```java
record Product(String id, long price) {}

var comparator = Comparator
    .comparingLong(Product::price)
    .thenComparing(Product::id);

Optional<Product> cheapest = products.stream()
    .min(comparator);
```

Do not rely on accidental `HashMap` iteration order or worker completion timing.

## 32. When Is Switching to `unordered()` Safe?

`stream.unordered()` signals that the pipeline may drop encounter-order constraints. This can optimize certain parallel operations, but is valid only when outputs are **order-independent**.

For example, counting items satisfying a pure predicate:

```java
long count = values.parallelStream()
    .unordered()
    .filter(n -> n > 0)
    .count();
```

If only the count matters and the source is stable, element order does not affect the result.

Conversely, with:

```java
Optional<Integer> selected = values.parallelStream()
    .unordered()
    .findFirst();
```

encounter order needed to define “first” in the original source is discarded. Never add `unordered()` if the public API promises the first element.

### 32.1. A Verification Rule

**Drop ordering only after proving requirements do not care about order**, not merely because a benchmark runs faster.

## 33. Idempotency Is Not Associativity

An operation `f` is **idempotent** if:

```text
f(f(x)) = f(x)
```

For example, deduplicating a List under a consistent policy:

```text
distinct(distinct(xs)) = distinct(xs)
```

Idempotency is useful for retries, deduplication, and state updates. Yet it **does not replace** combiner associativity in a parallel `reduce`.

Similarly, **being able to safely retry a payment command** depends on idempotency keys and gateway semantics, not on the total-calculation function being pure.

### 33.1. Different Properties Answer Different Questions

| Law | Question |
| --- | --- |
| Associativity | Does regrouping preserve the result? |
| Identity | Do empty partitions preserve the result? |
| Commutativity | Does swapping operand order preserve the result? |
| Idempotency | Does repeating the same operation preserve the result? |
| Referential transparency | Is replacing a call with its value safe? |
| Non-interference | Do callbacks avoid mutating the traversed source? |
| Thread safety | Can multiple threads access state safely? |

Never use “thread-safe” as a substitute for “associative” or vice versa: they are distinct guarantees.

## 34. Partition Summary Law: A Key Design Target

When mapping to a summary `S`, we want:

```text
summarize(xs ++ ys)
    =
combine(summarize(xs), summarize(ys))
```

where `xs` and `ys` are two contiguous partitions of the same source and contract assumptions hold.

This is the **partition law**, essential in distributed systems and parallel processing.

Example sum-and-count summary:

```java
record Summary(
    BigInteger sum,
    long count
) {
    static Summary empty() {
        return new Summary(
            BigInteger.ZERO, 0L
        );
    }

    Summary combine(Summary other) {
        return new Summary(
            sum.add(other.sum),
            Math.addExact(count, other.count)
        );
    }
}
```

With negative and positive inputs, the `BigInteger` sum is exact and independent of grouping. `count` must fit within `long`.

### 34.1. Merging in Arbitrary Order

A `Summary` holding only sum/count is commutative, so merge order does not affect values. But if the summary also contains “list of IDs in appearance order”, the combiner must preserve order or canonicalize ordering at the end.

## 35. Safe Custom Collector Using Local Accumulators

A parallel-Stream-friendly structure:

```java
final class SummaryAcc {
    BigInteger sum = BigInteger.ZERO;
    long count = 0L;

    void accept(long value) {
        sum = sum.add(BigInteger.valueOf(value));
        count = Math.addExact(count, 1L);
    }

    SummaryAcc merge(SummaryAcc other) {
        sum = sum.add(other.sum);
        count = Math.addExact(count, other.count);
        return this;
    }

    Summary snapshot() {
        return new Summary(sum, count);
    }
}
```

And:

```java
Summary summary = values.parallelStream()
    .collect(
        java.util.stream.Collector.of(
            SummaryAcc::new,
            (acc, value) -> acc.accept(value),
            SummaryAcc::merge,
            SummaryAcc::snapshot
        )
    );
```

Conditions:

- `supplier` creates a **fresh** accumulator per partition.
- `accept` mutates only the accumulator assigned to that partition, never the source or a global accumulator.
- `merge` combines sums/counts independently of the merge tree.
- `snapshot` returns a value record.
- Do not declare `CONCURRENT` because `SummaryAcc` is not designed for concurrent mutation of **one instance**.

### 35.1. Why Never Cache One Accumulator in the Supplier?

```java
SummaryAcc shared = new SummaryAcc();

// Wrong idea:
Supplier<SummaryAcc> supplier = () -> shared;
```

Every `supplier` call returns **the same instance**, sharing mutable state across partitions. That violates partition isolation. A proper supplier constructs fresh instances:

```java
Supplier<SummaryAcc> supplier =
    SummaryAcc::new;
```

## 36. Case Study: Aggregating Transaction Amounts and Counts

Suppose a service produces a report over a `List` of transactions read from DB:

- Each entry has `id` and `deltaCents`, which can be negative (refunds) or positive.
- Requires the **exact mathematical sum** of all deltas; silent `long` overflow is unacceptable.
- Requires the **line count**.
- Input `List` must remain stable during computation and never be mutated.
- Final report is an **immutable value**, retaining no entities or repositories.
- Transaction order **does not affect sum or count**.
- Null elements must be rejected per contract, never silently skipped.

A naive implementation:

```java
long sum = 0L;

for (Transaction tx : transactions) {
    sum += tx.deltaCents(); // Can overflow.
}
```

This already risks **accuracy** sequentially. Adding `parallelStream` will not fix it.

### 36.1. Proper Summary Design

```text
Transaction(deltaCents)
          │
          ▼
     Accumulator
    (BigInteger sum,
     long count)
          │
          ▼
  Immutable Summary
          │
          ▼
   UI / report adapter
```

`BigInteger` sum is associative and commutative, `count` adds with bounds checks, local accumulators are unshared, and finisher produces a record.

### 36.2. Hand-Calculated Example

```text
Transaction A: +120 cents
Transaction B:  -20 cents
Transaction C:  +40 cents

sum = 120 - 20 + 40 = 140 cents
count = 3
```

Reordering transactions still yields total `140`, count `3`. If the report also displayed an **ordered transaction list**, that list field would need its own ordering law/criterion.

## 37. Complete Java 17 Solution: Comparing Sequential and Parallel

The following is a standalone program; for practice, save it as `ParallelDesignLawLab.java` in your own Java project. This document is instructional only and does not ask you to create extra source files inside the lesson module.

```java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collector;
import java.util.stream.Stream;

public final class ParallelDesignLawLab {
    private ParallelDesignLawLab() {}

    public record Transaction(
        String id,
        long deltaCents
    ) {
        public Transaction {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                    "transaction id required"
                );
            }
        }
    }

    public record Report(
        BigInteger totalCents,
        long count
    ) {
        public Report {
            Objects.requireNonNull(
                totalCents, "totalCents"
            );

            if (count < 0L) {
                throw new IllegalArgumentException(
                    "negative count"
                );
            }
        }
    }

    private static final class Accumulator {
        private BigInteger total =
            BigInteger.ZERO;

        private long count = 0L;

        void accept(Transaction transaction) {
            Objects.requireNonNull(
                transaction, "transaction"
            );

            total = total.add(
                BigInteger.valueOf(
                    transaction.deltaCents()
                )
            );

            count = Math.addExact(count, 1L);
        }

        Accumulator merge(Accumulator other) {
            Objects.requireNonNull(other, "other");

            total = total.add(other.total);
            count = Math.addExact(
                count, other.count
            );

            return this;
        }

        Report finish() {
            return new Report(total, count);
        }
    }

    public static Report aggregate(
        List<Transaction> transactions,
        boolean parallel
    ) {
        Objects.requireNonNull(
            transactions, "transactions"
        );

        Stream<Transaction> source = parallel
            ? transactions.parallelStream()
            : transactions.stream();

        return source.collect(
            Collector.of(
                Accumulator::new,
                Accumulator::accept,
                Accumulator::merge,
                Accumulator::finish
            )
        );
    }

    public static Report reference(
        List<Transaction> transactions
    ) {
        Objects.requireNonNull(
            transactions, "transactions"
        );

        BigInteger total = BigInteger.ZERO;
        long count = 0L;

        for (Transaction transaction : transactions) {
            Objects.requireNonNull(
                transaction, "transaction"
            );

            total = total.add(
                BigInteger.valueOf(
                    transaction.deltaCents()
                )
            );

            count = Math.addExact(count, 1L);
        }

        return new Report(total, count);
    }

    public static void main(String[] args) {
        List<Transaction> transactions = List.of(
            new Transaction("A", 120L),
            new Transaction("B", -20L),
            new Transaction("C", 40L)
        );

        Report expected = new Report(
            BigInteger.valueOf(140L),
            3L
        );

        Report sequential =
            aggregate(transactions, false);

        Report parallel =
            aggregate(transactions, true);

        Report reference =
            reference(transactions);

        if (!sequential.equals(expected)
            || !parallel.equals(expected)
            || !reference.equals(expected)) {
            throw new AssertionError(
                "aggregation mismatch"
            );
        }

        System.out.println("total=140, count=3");
    }
}
```

### 37.1. Why Does Using a Mutable Accumulator Here Still Respect FP Principles?

- `Accumulator` is a private class used internally by the Collector.
- Each `supplier` call creates a fresh instance; there is no shared global accumulator.
- `merge` combines sums/counts independently of merge trees.
- The public API returns an immutable `Report` record, exposing no mutable accumulator.
- Inputs are never mutated.
- Pure data aggregation is separated from DB, events, and HTTP.
- `BigInteger` prevents `long` overflow from corrupting totals.

This illustrates **encapsulated local mutation**: favoring immutability at public boundaries without allocating persistent structures per element unnecessarily.

### 37.2. What This Lab Has Not Proven

- It does not prove parallel is **faster** than sequential.
- It does not prove a live DB source can safely be traversed across threads.
- It does not address transactions, authorization, or cross-query consistency.
- It does not include full business validation for all `deltaCents` (e.g., negatives represent refunds).
- It does not guarantee results reflect latest data if another writer mutates the source `List` concurrently.

Proving combine laws is only **one part** of the design decision.

## 38. JUnit 5: Test Laws and Public Behavior Before Parallelizing

Place tests in `ParallelDesignLawLabTest.java` in the same package as the lab class.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigInteger;
import java.util.List;
import org.junit.jupiter.api.Test;

class ParallelDesignLawLabTest {
    @Test
    void emptyInputReturnsIdentity() {
        var expected = new ParallelDesignLawLab.Report(
            BigInteger.ZERO, 0L
        );

        assertEquals(
            expected,
            ParallelDesignLawLab.aggregate(
                List.of(), false
            )
        );

        assertEquals(
            expected,
            ParallelDesignLawLab.aggregate(
                List.of(), true
            )
        );
    }

    @Test
    void sequentialAndParallelMatchHandCheckedData() {
        var transactions = List.of(
            new ParallelDesignLawLab.Transaction(
                "A", 120L
            ),
            new ParallelDesignLawLab.Transaction(
                "B", -20L
            ),
            new ParallelDesignLawLab.Transaction(
                "C", 40L
            )
        );

        var expected = new ParallelDesignLawLab.Report(
            BigInteger.valueOf(140L),
            3L
        );

        assertEquals(
            expected,
            ParallelDesignLawLab.aggregate(
                transactions, false
            )
        );

        assertEquals(
            expected,
            ParallelDesignLawLab.aggregate(
                transactions, true
            )
        );

        assertEquals(
            expected,
            ParallelDesignLawLab.reference(
                transactions
            )
        );
    }
}
```

### 38.1. Testing the `long` Overflow Boundary

```java
@Test
void mathematicalTotalSurvivesLongOverflowBoundary() {
    var input = List.of(
        new ParallelDesignLawLab.Transaction(
            "A", Long.MAX_VALUE
        ),
        new ParallelDesignLawLab.Transaction(
            "B", 1L
        ),
        new ParallelDesignLawLab.Transaction(
            "C", -1L
        )
    );

    var expected = new ParallelDesignLawLab.Report(
        BigInteger.valueOf(Long.MAX_VALUE),
        3L
    );

    assertEquals(
        expected,
        ParallelDesignLawLab.aggregate(input, false)
    );

    assertEquals(
        expected,
        ParallelDesignLawLab.aggregate(input, true)
    );
}
```

`BigInteger` addition yields the **final mathematical total**. That is a deliberate contract choice distinct from throwing on intermediate `Math.addExact` steps.

### 38.2. Testing That the Input List Is Unmodified

```java
@Test
void aggregationDoesNotModifyInput() {
    var input = new java.util.ArrayList<>(
        List.of(
            new ParallelDesignLawLab.Transaction(
                "A", 3L
            )
        )
    );

    var before = List.copyOf(input);

    ParallelDesignLawLab.aggregate(input, true);

    assertEquals(before, input);
}
```

`Transaction` components are immutable, making content-snapshot checks straightforward. If elements are mutable entities, verify deep aliasing/snapshots per contract.

## 39. Testing Associativity and Identity on a Pure Summary

You can test the combine law **independently of `Collector`**:

```java
record Metric(BigInteger sum, long count) {
    Metric plus(Metric other) {
        return new Metric(
            sum.add(other.sum),
            Math.addExact(count, other.count)
        );
    }

    static Metric zero() {
        return new Metric(
            BigInteger.ZERO, 0L
        );
    }
}
```

Test:

```java
@Test
void identityAndAssociativityHoldForSafeCounts() {
    Metric a = new Metric(
        BigInteger.valueOf(100), 1L
    );

    Metric b = new Metric(
        BigInteger.valueOf(-30), 1L
    );

    Metric c = new Metric(
        BigInteger.valueOf(50), 1L
    );

    Metric zero = Metric.zero();

    assertEquals(a, a.plus(zero));
    assertEquals(a, zero.plus(a));

    assertEquals(
        a.plus(b).plus(c),
        a.plus(b.plus(c))
    );
}
```

Precondition: counts are non-negative and total count fits in `long`. If testing over arbitrary `long` counts, `Math.addExact` may throw and needs an explicit policy/domain.

### 39.1. Avoid “Law Tests” Without an Independent Oracle

Tests comparing only `aggregate(input, false)` with `aggregate(input, true)` pass even when both implementations share the same bug. Pair them with hand-calculated examples or an independent reference oracle.

## 40. Property-Based Testing: Focus on Lawful Transformations

Properties suited for `ParallelDesignLawLab.aggregate`:

1. **Empty:** `aggregate([]) = Report(0,0)`.
2. **Singleton:** a transaction of amount `a` → total `a`, count `1`.
3. **Partition:** aggregating `xs ++ ys` equals merging sum/count of the two parts.
4. **Permutation:** when only total/count matter, reordering inputs preserves the `Report`.
5. **Sequential/parallel:** identical stable `List` → identical `Report`.
6. **No mutation:** input remains unchanged.
7. **Boundary:** sum of `[Long.MAX_VALUE, 1, -1]` remains `BigInteger(MAX_VALUE)`.
8. **Failure:** a `null` is rejected per policy, never silently skipped.
9. **Repeatability:** repeating on the same stable snapshot yields the same result.
10. **Conservation:** total equals the `BigInteger` sum over individual amounts.

### 40.1. Generators Must Include Boundary Values

Generators picking only small positive numbers test only the “easy” region. Include:

```text
0
1
-1
Long.MIN_VALUE
Long.MAX_VALUE
many positive numbers
many negative numbers
canceling pairs
empty list
single element
many elements
reversed lists
lists with duplicates
```

If real sources can contain duplicate transaction IDs, define the policy: should duplicates sum twice or deduplicate? Never silently drop duplicates in tests simply because entries share an ID.

### 40.2. Shrinking to Find Minimal Counterexamples

When a faulty merge fails on a long random list, property-based tools can shrink it down to three elements like `[2, 4, 100]` to expose non-associative average-of-averages. Record **seed**, minimal input, and environment for reproduction.

## 41. Metamorphic Tests for List Partitions

Sometimes an independent oracle is costly. Instead, test relations across calls:

```text
f(xs ++ ys)
    =
combine(f(xs), f(ys))
```

Example on `Report`:

```java
var all = List.of(
    new ParallelDesignLawLab.Transaction("A", 3L),
    new ParallelDesignLawLab.Transaction("B", -1L),
    new ParallelDesignLawLab.Transaction("C", 7L)
);

var first = all.subList(0, 1);
var second = all.subList(1, all.size());

var onePass = ParallelDesignLawLab.aggregate(
    all, false
);

var left = ParallelDesignLawLab.aggregate(
    first, false
);

var right = ParallelDesignLawLab.aggregate(
    second, false
);

var combined = new ParallelDesignLawLab.Report(
    left.totalCents().add(
        right.totalCents()
    ),
    Math.addExact(left.count(), right.count())
);

assertEquals(onePass, combined);
```

This is a **domain law**: the summary of the whole must equal the combined summaries of its parts, because sum and count compose cleanly.

### 41.1. Try Every Split Point on Small Lists

For a list of length 5, try splitting at indices `0, 1, 2, 3, 4, 5`. Splitting at `0` and `5` checks **identity**; middle splits check **partition merging**. It is compact yet catches bugs early before parallelizing.

## 42. Differential Testing: Compare Old vs. New Beyond Return Values

For a real refactor, use a comparison matrix:

| Case | What to compare |
| --- | --- |
| Normal inputs | Values and units |
| Empty inputs | Identity / `Optional` per contract |
| Boundary inputs | Overflow, rounding, null |
| Ordered sources | Positions and tie-breaking |
| Mutable inputs | Before/after state |
| Multiple errors | Error types/codes and precedence policy |
| Resource-backed | Close scope and source open counts |
| Side effects | Counts, content, and order of required effects |
| Retries/time | Idempotency, timeouts, stale data |
| Parallel | Results, data races, appropriate error ordering |

### 42.1. Legacy Code Can Share the Same Bug as New Code

If both sum with wrapping `long` and both return negative numbers on large orders, differential tests pass yet **violate monetary accuracy**. Always anchor against an independent specification oracle, like `BigInteger` or hand-calculated tables.

### 42.2. Bug Fixes Change Behavior — Do Not Pretend Equivalence

If the new version intentionally begins rejecting overflow, old and new tests should differ per approved specification. Document the change in design notes rather than quietly editing tests and calling it a “parallel refactor”.

## 43. Passing Repeated Parallel Runs Does Not Prove Absence of Races

A loop:

```java
for (int run = 0; run < 100; run++) {
    assertEquals(
        sequential(),
        parallel()
    );
}
```

can catch some real bugs, yet **100 passes do not prove race-freedom**. Test scheduling may simply have low contention.

To evaluate concurrency:

- Audit ownership: which accumulators are shared?
- Audit publication/synchronization whenever shared state exists.
- Test across varied input sizes and partitionings.
- Use stress tests, profiling, and concurrency tooling for high-risk paths.
- Never rely on `Thread.sleep` to “provoke races” reliably.
- Keep the pure core free of I/O and shared mutable state as much as possible.

Correctness of a parallel program requires both **algebraic laws** and **concurrency discipline**.

## 44. Measure Performance After Verifying Correctness

`parallelStream` is not a free speed button. It incurs costs:

- Splitting the source into tasks.
- Allocating and merging accumulators.
- Scheduling/coordination overhead.
- CPU cache contention and memory bandwidth saturation.
- Boxing/allocation.
- GC and temporary object retention.
- Synchronization if a collector has contention.

Small pipelines or cheap per-element operations often run **slower** in parallel.

### 44.1. Measure on Representative Workloads

Use JMH for microbenchmarks with proper warm-up and result consumption; use profilers/JFR/load tests for real systems. Record:

```text
input size
data distribution
CPU cores / load
sequential latency
parallel latency
allocation
GC behavior
correctness checks
```

Never treat a single short `System.nanoTime()` reading inside a unit test as final performance evidence.

### 44.2. Design Trade-Offs

A `BigInteger`-based `Collector` is exact yet allocates more objects. If the domain has tight bounds, primitive types with explicit overflow checks may run faster. **Never optimize by discarding correctness**; prove bounds first before choosing a lighter representation.

## 45. When to Keep Execution Sequential

Not every pipeline warrants parallelization. Staying sequential is usually right when:

1. The combine operation is non-associative with no valid replacement summary.
2. Side-effect order is strict without a suitable parallel orchestration protocol.
3. Shared mutable state has not been eliminated.
4. The source is a single-threaded resource or transaction unsafe for concurrent access.
5. Input size is too small or per-element work too cheap, so parallel overhead dominates.
6. First error in encounter order is a hard requirement not preserved by parallel execution.
7. Floating-point `double` reproducibility under fixed order is required without a stable alternative algorithm.
8. Insufficient tests or measurements exist to assess change risk.

**Deciding to stay sequential is not an optimization failure.** It is a sound design evaluation outcome when preconditions are unmet.

## 46. Quick Decision Table Before Refactoring

| Question | If “no” | Remedy |
| --- | --- | --- |
| Callbacks pure and stateless? | Effects may shift | Separate core/shell, remove shared mutation |
| Accumulator has valid identity? | Fails on empty/partitions | Define monoid or `Optional` |
| Combiner is associative? | Result depends on merge tree | Change summary or algorithm |
| Accumulator–combiner compatible? | Wrong on 3-arg `reduce` | Fix operator pair |
| Encounter order preserved if needed? | Wrong order / tie-break | Keep ordered, use comparator |
| Numeric type fits precision needs? | Overflow/rounding diverges | `BigInteger`/`BigDecimal` or bounds |
| Source stable and unmutated? | Races / interference | Snapshot / ownership |
| Collector isolates containers? | Shared mutable state | Fresh supplier per partition |
| Error and resource contracts preserved? | Changed exceptions / close timing | Design effect boundary |
| Law and boundary tests present? | Lack of evidence | Write example/property tests |
| Measured on realistic load? | Unknown benefit | Controlled benchmark/profiling |

If any critical row fails, do not just add `parallel()`; satisfy the preconditions first.

## 47. Pitfalls to Catch Early

### Pitfall 1 — Assuming Every Arithmetic Operation Is Associative

Subtraction, division, and average-of-averages are not associative; `double` has rounding error; `Math.addExact` has grouping-dependent failure paths.

### Pitfall 2 — Assuming “Commutative” Is Required for All Parallelism

With ordered reduction, string concatenation works accurately despite being non-commutative. Commutativity is needed when order-ignoring reassociation is allowed.

### Pitfall 3 — Testing Only a List of Three Small Positive Numbers

Misses empty, identity, negatives, overflow, ordering, duplicates, and error paths.

### Pitfall 4 — Picking `0` for `min` or `1` for `sum`

Identities must match the **actual operation**, not a “memorable number”.

### Pitfall 5 — Replacing `Math.addExact` with `sum()`

Silently changes overflow policy from throwing to wraparound.

### Pitfall 6 — Passing a Mutable `ArrayList` as Identity in Parallel `reduce`

Shares aliases across branches, mutates shared state, and violates reduction laws.

### Pitfall 7 — Using `collect` with a Supplier Returning a Singleton Accumulator

Each partition requires an independent container under standard collector designs.

### Pitfall 8 — Declaring `CONCURRENT` on an Unsynchronized Accumulator

Lets the framework share one container under invalid concurrency assumptions.

### Pitfall 9 — Treating `findAny` as Identical to `findFirst`

Arbitrary selection has a different contract from “first in encounter order”.

### Pitfall 10 — Using `peek` for DB Writes, Audits, or Business Updates

Callbacks may be skipped by optimizations or short-circuiting; execution order is not a business command contract.

### Pitfall 11 — Swapping `filter` and `map` When `map` Is Partial

Can throw errors on inputs previously filtered out.

### Pitfall 12 — Reordering `filter` Predicates When One Can Throw

Pure boolean logic breaks when predicates are partial or stateful.

### Pitfall 13 — Assuming Records Are Deeply Immutable

Components holding mutable `List`/`Map`/entities still allow internal mutation.

### Pitfall 14 — Declaring Design Superior After One Fast Parallel Run

Speed never substitutes for semantic correctness; benchmark workloads must also be representative.

### Pitfall 15 — Assuming Old vs. New Comparison Alone Is Enough

Both can be identically wrong; independent oracles or domain laws are required.

### Pitfall 16 — Using `Thread.sleep` to Test for Races

Timing hacks do not prove thread safety. Use proper ownership/synchronization and stress testing.

## 48. Practice Exercises

### Exercise 1 — Classify Associative vs. Non-Associative Operations

Given: `BigInteger` addition, `String` concatenation, `int` subtraction, `double` division, `int` `min`, and average-of-two. Classify which are **associative** on which domains, and demonstrate using three-element examples.

### Exercise 2 — Pick Identities

Find the identities for addition, multiplication, string concatenation, list concatenation, boolean And, and Or. Write two-sided identity tests.

### Exercise 3 — Commutativity and Order

Show that string concatenation is associative but non-commutative. Design a parallel reduction preserving encounter order for `List<String>` and explain what changes with `HashSet`.

### Exercise 4 — Catching Average-of-Averages

On `[2, 4, 100]`, calculate the true average, left-grouped average, and right-grouped average. Design `Summary(sum, count)` and recompute.

### Exercise 5 — Laws for Three-Argument `reduce`

For `Stream<String>` with an accumulator summing string lengths, write the valid combiner. Then replace the combiner with multiplication and identify which compatibility law breaks.

### Exercise 6 — Refactor Mutable `reduce` to `collect`

Replace `reduce(new ArrayList<>(), add, addAll)` with `collect(ArrayList::new, List::add, List::addAll)`. Explain the supplier and container isolation.

### Exercise 7 — Custom Collector

Starting from `SummaryAcc` in section 35, implement a sum/count collector and test empty, single, multi-element, positive/negative inputs. Ensure no global accumulator is used.

### Exercise 8 — Overflow Boundary

On `[Long.MAX_VALUE, 1, -1]`, compare sums using `+`, `Math.addExact` under both groupings, and `BigInteger`. Write a spec choosing one policy.

### Exercise 9 — `double` Rounding Drift

Compute `(1e16 + -1e16) + 1` and `1e16 + (-1e16 + 1)`. Propose an oracle/tolerance for a measurement domain and state its limits.

### Exercise 10 — Refactoring `map`

Test `map(f).map(g)` vs. `map(g∘f)` on a `List` covering empty, one, and multiple elements. Add an effectful callback to show why value equivalence does not prove trace equivalence.

### Exercise 11 — Reordering Filters

Use `[0, 2, 4]` and predicates `n != 0`, `10 / n > 2`. Show how swapping order alters error semantics.

### Exercise 12 — Short-Circuiting

Compare `map(Parser::parse).findFirst()` with `map(Parser::parse).toList().stream().findFirst()` when the first element is valid and a later element fails.

### Exercise 13 — Functor Laws

Write identity and composition tests for `Optional` across `Some` and `None`. State preconditions requiring pure, non-null callbacks.

### Exercise 14 — Monad Laws

Write Left identity, Right identity, and Associativity tests for `Optional.flatMap` using “halve if even” and “format label”, covering valid `Some`, `Some` producing `None`, and `None`.

### Exercise 15 — Applicative Errors

Design a `Validation` accumulating `List<FormError>`. Show that error concatenation is associative but non-commutative, and test UI ordering.

### Exercise 16 — Parallel Payment Anti-Pattern

Analyze why `orders.parallelStream().forEach(gateway::charge)` cannot be justified solely because summing order totals is associative. Propose boundaries for idempotency and rate limits.

### Exercise 17 — Testing Mutable Sources

A `List` holding mutable entities is modified concurrently. Show why `List.copyOf` is insufficient for a deep snapshot and propose value DTOs or ownership rules.

### Exercise 18 — Differential Test

Write a comparison table checking sequential vs. parallel implementations of `ParallelDesignLawLab`: empty, single/many, negatives, `Long.MAX_VALUE`, null, and reversed order. Add hand-calculated expected results.

### Exercise 19 — Partition Property

Write the property `aggregate(xs ++ ys) = combine(aggregate(xs), aggregate(ys))` across every split point of a small list. Verify identity when `xs = []` or `ys = []`.

### Exercise 20 — Design Evaluation Report

Draft a review card covering: contract to preserve, combine/identity ops, associativity evidence, ordering requirements, numeric domain, side effects, source stability, collector concurrency, test plan, and benchmarking method.

## 49. Self-Assessment Questions

1. Why does associativity matter when changing `reduce` merge trees?
2. State precisely the associativity law of a binary operation.
3. How does commutativity differ from associativity?
4. Is `String` concatenation associative? Is it commutative?
5. Why can ordered reduction parallelize `String` concatenation?
6. When does dropping encounter order change results?
7. What are the identities for addition, multiplication, list concatenation, And, and Or?
8. Why test both left and right sides of an identity?
9. Why is `reduce(0, Integer::min)` usually wrong on positive lists?
10. What does `OptionalInt.empty()` help distinguish?
11. What law does `reduce(identity, accumulator, combiner)` require beyond associativity?
12. Write the compatibility law between accumulator and combiner.
13. Why is a mutable `ArrayList` identity unsuitable for parallel `reduce`?
14. What are the four components of `collect`?
15. What guarantee must a collector's `supplier` satisfy?
16. May `CONCURRENT` be declared on an unsynchronized accumulator?
17. Why is the average of two values not a valid combiner for multi-element averages?
18. How does `Summary(sum, count)` solve split/merge aggregation?
19. Why can `Long.MAX_VALUE + 1 - 1` behave differently under `Math.addExact` depending on grouping?
20. Why can `+` on `long` be bitwise associative yet wrong for money?
21. What discrepancy does `double` cause when regrouping additions?
22. When using `BigDecimal`, does intermediate rounding policy matter?
23. What is the composition law of `map`?
24. Is swapping two `filter` operations always safe?
25. Why should you not run a parser before a blank-input filter?
26. Does `sorted(xs ++ ys)` equal `sorted(xs) ++ sorted(ys)`?
27. What are the two standard Functor laws?
28. What are the three Monad laws of `flatMap`?
29. Why must Monad law tests include `None`/`Err` branches?
30. What property must error concatenation satisfy in error-accumulating Applicatives?
31. Why can UI error order matter even when error codes match?
32. How does purity differ from forbidding local mutable variables?
33. Why do records not automatically provide deep immutability?
34. What does Stream non-interference mean?
35. Does an atomic counter inside a lambda prove the computation is pure?
36. Why should `peek` never hold mandatory audits?
37. Does `findAny` preserve `findFirst`'s contract?
38. When multiple elements fail in a parallel mapper, can the reported error differ?
39. Does a parallel test passing 100 times prove there is no race condition?
40. Why must differential tests be paired with an independent oracle?
41. When should a pipeline remain sequential rather than parallelized?
42. What measurements beyond correctness are needed before deciding to parallelize?

## 50. Conclusion: Prove Preconditions First, Optimize Second

Changing a loop to a Stream, moving `reduce` to `collect`, or adding `parallel()` can look like a minor syntactic tweak. Yet correctness rests on **laws and contracts**:

```text
Specification
      │
      ▼
Pure / stable inputs?
      │
      ▼
Associative combine?
      │
      ▼
Correct identity?
      │
      ▼
Accumulator + combiner compatible?
      │
      ▼
Ordering required?
      │
      ▼
Numeric/error/side-effect semantics?
      │
      ▼
Property + boundary + differential tests
      │
      ▼
Benchmark on representative workload
      │
      ▼
Refactor / parallelize with evidence
```

Key takeaways:

- **Associativity** permits regrouping; **identity** protects empty cases.
- **Commutativity** is required only when reordering values is actually permitted, not for every parallel run.
- Three-argument `reduce` requires **accumulator–combiner compatibility**; for mutable state, use `collect` with isolated accumulators.
- Algebraic properties of `BigInteger`, exact `long`, wrapping `long`, and `double` **cannot be interchanged unconditionally**.
- Changes to exceptions, order, lazy evaluation, mutability, data sources, and I/O **are behavior changes**, even when happy paths return the same number.
- Testing laws, edge cases, and partition splits catches bugs; yet passing tests never replaces race and contract analysis.
- Measure and optimize performance **only after** verifying preconditions, and accept optimizations only when product requirements remain intact.
