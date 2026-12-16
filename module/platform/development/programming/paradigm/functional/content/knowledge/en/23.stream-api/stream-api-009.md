# reduce and Requirements on Associative Operators and Identity Elements

In the **Java Stream API**, `reduce` transforms a stream of multiple elements into a single result by **combining values**. Computing sums, products, maxima, concatenating strings, or building statistics are familiar uses. Yet a syntactically valid reduction is not necessarily **semantically right**, especially when switching from `stream()` to `parallelStream()`.

The difference lies in two algebraic properties: **the combining operation must be associative**, and **the initial value must be an identity element**. If ignored, results can change when the Stream API splits the stream into chunks, regroups operations differently, or merges partial results. Conversely, obeying these laws lets us write calculations that are easy to test, reason about as pure functions, and safe under refactoring.

This lesson belongs to the **Stream API** chapter of the **FUNCTIONAL_PROGRAMMING** module. We approach `reduce` from the `fold` model in functional programming, clarify Java's three overloads, build numeric examples, and highlight traps involving **subtraction**, **floating-point numbers**, **mutable accumulators**, **combiners**, and **parallel execution**.

## Learning Objectives

After this lesson, you can:

1. Explain how `reduce` folds multiple elements into a single value, differing from `map` and `collect`.
2. Properly use all three `Stream.reduce` forms: without identity, with identity, and with identity/accumulator/combiner.
3. State and apply the laws of **associativity** and **two-sided identity**.
4. Distinguish associativity from commutativity; understand why non-commutative string concatenation still works in `reduce`.
5. Prove by counterexample why subtraction, wrong identity values, or mutable accumulators introduce bugs.
6. Design compatible `accumulator` and `combiner` functions when element type `T` differs from result type `U`.
7. Decide when to use `reduce` vs. `collect` or specialized aggregations.
8. Write tests verifying laws, purity, and parity between sequential and parallel streams.

## 1. What Is `reduce`?

Suppose we have a sequence of numbers:

```text
2, 3, 5, 7
```

To compute the sum, start from `0` and apply addition step by step:

```text
0
  + 2 = 2
  + 3 = 5
  + 5 = 10
  + 7 = 17
```

In Java:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(2, 3, 5, 7);

int total = numbers.stream()
        .reduce(0, (sum, number) -> sum + number);

System.out.println(total); // 17
```

Roles of each component:

- `numbers.stream()` creates a Stream from the list.
- `0` is the **identity** (initial value acting as a neutral element).
- `(sum, number) -> sum + number` is the **two-value combining operator**.
- `reduce` is a **terminal operation**: it consumes the Stream to produce a single result.

Here, `sum` is the accumulated value so far and `number` is the element currently being processed. However, do not treat this as a promise that Stream **always executes a strict left-to-right loop**. In parallel execution, the reduction may be split into groups and combined.

### 1.1. Connection to `fold` in Functional Programming

In functional models, reduction is often expressed using `fold`:

\[
\operatorname{fold}(e,\oplus,[a_1,\ldots,a_n])
=e\oplus a_1\oplus \cdots\oplus a_n.
\]

Here `e` is the identity element and `⊕` is the combining operator. The formula leaves parenthesization unspecified. For the result to stay invariant across regroupings, we need:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c).
\]

This is the **associativity law**, a core requirement of `reduce`.

### 1.2. Distinguishing `map`, `filter`, and `reduce`

| Operation | Purpose | Result shape |
|---|---|---|
| `map` | Transform each element | New Stream |
| `filter` | Keep elements matching a condition | New Stream |
| `reduce` | Combine elements via a rule | Single value or `Optional` |
| `collect` | Accumulate into a result container via a collector | List, Set, Map, statistics… |

`map` and `filter` are intermediate operations and are typically evaluated **lazily**. `reduce` and `collect` are terminal operations. A consumed Stream cannot be reused as an arbitrarily replayable source; to rerun the pipeline, obtain a fresh Stream from an appropriate source.

## 2. Three Forms of `Stream.reduce`

The `Stream<T>` interface has three key overloads. They differ in **empty-source handling**, **result type**, and **how partial results are merged**.

### 2.1. No Identity Provided: Returns `Optional<T>`

```java
Optional<T> reduce(BinaryOperator<T> accumulator)
```

Example finding the maximum value:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;

List<Integer> scores = Arrays.asList(12, 7, 30);

Optional<Integer> maximum = scores.stream()
        .reduce(Integer::max);

System.out.println(maximum); // Optional[30]

Optional<Integer> none = java.util.stream.Stream
        .<Integer>empty()
        .reduce(Integer::max);

System.out.println(none.isPresent()); // false
```

Because a source can be empty and no initial value was supplied, a `T` cannot always be returned. `Optional.empty()` expresses **nothing to combine**, instead of inventing a dummy identity value.

Note: the combining function in this overload must still be associative for parallel reduction. Do not return `null` from the accumulator; `reduce(BinaryOperator)` uses `Optional` and can throw `NullPointerException` if the reduced result is `null`.

### 2.2. With Identity and `BinaryOperator<T>`: Always Returns `T`

```java
T reduce(T identity, BinaryOperator<T> accumulator)
```

Example:

```java
int sum = java.util.stream.Stream.of(2, 3, 5)
        .reduce(0, Integer::sum);

int emptySum = java.util.stream.Stream.<Integer>empty()
        .reduce(0, Integer::sum);

System.out.println(sum);      // 10
System.out.println(emptySum); // 0
```

Here both the element type and result type **are `Integer`**. If the Stream is empty, the result is the identity `0`.

The identity must be a **true identity element of the operation**, not merely a “convenient initial value”.

### 2.3. With Identity, Accumulator, and Combiner: `T` May Differ from `U`

```java
<U> U reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
)
```

This is the more general form:

- `T`: Stream element type.
- `U`: accumulated result type.
- `identity: U`: identity element of the **`combiner`** operation.
- `accumulator: (U,T) → U`: incorporates one `T` element into a partial `U` result.
- `combiner: (U,U) → U`: merges **two partial `U` results**.

Example with a list of strings computing **total length**:

```java
import java.util.Arrays;
import java.util.List;

List<String> words = Arrays.asList("A", "BB", "CCC");

long totalLength = words.parallelStream()
        .reduce(
                0L,
                (length, word) -> length + word.length(),
                Long::sum
        );

System.out.println(totalLength); // 6
```

`accumulator` takes a `Long` and adds a `String`'s length. `combiner` adds two partial `Long` sums. Replacing `Long::sum` with an incompatible operation can break parallel output even if sequential runs appear right.

## 3. Associativity

A binary operation `⊕` is **associative** when:

\[
\forall a,b,c:\quad
(a\oplus b)\oplus c = a\oplus(b\oplus c).
\]

This allows changing **parenthesization** without altering the result:

```text
    (2 + 3) + (5 + 7) = 17
             |
             v
    2 + (3 + (5 + 7)) = 17
```

Thanks to associativity, splitting data into parts and combining partial results matches sequential evaluation.

### 3.1. Why Does `parallelStream` Require Associativity?

A parallel implementation may process:

```text
       [2, 3, 5, 7]
         /       \
     [2, 3]     [5, 7]
       |           |
       5          12
         \       /
           17
```

The diagram illustrates only one **possible split**, not a fixed Java execution schedule. The Stream API can choose different splits, chunk counts, and execution plans.

When the operator is associative and the identity is valid, different groupings yield equivalent results under the intended mathematical model.

### 3.2. Subtraction Is Not Associative

```java
int left = (10 - 4) - 2; // 4
int right = 10 - (4 - 2); // 8
```

Since `left != right`, subtraction is unsuitable as a `reduce` combiner when results must not depend on grouping:

```java
int result = java.util.stream.Stream.of(1, 2, 3)
        .reduce(0, (a, b) -> a - b);
```

In a typical sequential pass, this gives `-6`; in parallel, applying the same subtraction across partial chunks can yield a different number. This is **misusing the reduce contract**, not a scheduler bug.

Moreover, `0` is **not a two-sided identity** for subtraction:

\[
0-a=-a\ne a\quad\text{(in general)},\qquad a-0=a.
\]

**If sequential subtraction in exact order is needed**, write an explicitly ordered sequential calculation or change the model—for example, negating values to be subtracted and summing when semantically valid.

### 3.3. An Associative Operation Need Not Be Commutative

Two distinct concepts:

- **Associative:** `(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)`.
- **Commutative:** `a ⊕ b = b ⊕ a`.

For instance, **string concatenation** is associative:

```text
("A" + "B") + "C" = "ABC"
"A" + ("B" + "C") = "ABC"
```

yet **not commutative**:

```text
"A" + "B" = "AB"
"B" + "A" = "BA"
```

Hence:

```java
String text = java.util.stream.Stream.of("A", "B", "C")
        .parallel()
        .reduce("", String::concat);

System.out.println(text); // ABC, on this Stream with encounter order.
```

Concatenation works for reduction respecting the **encounter order** of an ordered Stream, provided the operator obeys the contract. **Commutativity is not a general requirement of reduce.** If the source **lacks deterministic order** or the pipeline drops ordering, a non-commutative operator may not produce the business-intended character sequence.

Repeatedly concatenating strings with `String::concat` also allocates many intermediate objects; when joining many strings, `Collectors.joining()` expresses intent better and accumulates more efficiently.

## 4. Identity Element

A value `e` is a **two-sided identity** of `⊕` when **both sides** leave any value unchanged:

\[
\forall a:\quad e\oplus a=a
\quad\text{and}\quad a\oplus e=a.
\]

Examples:

| Operation | Identity | Check |
|---|---|---|
| Integer addition | `0` | `0 + a = a + 0 = a` |
| Integer multiplication | `1` | `1 × a = a × 1 = a` |
| String concatenation | `""` | `"" + s = s + "" = s` |
| List concatenation | Empty list | `[] ++ xs = xs ++ [] = xs` |
| Boolean AND | `true` | `true && a = a && true = a` |
| Boolean OR | `false` | `false || a = a || false = a` |

Here list concatenation means **creating a new result list**, not mutating inputs. Integer examples represent value laws within the corresponding arithmetic domain; overflow and specific numeric types are discussed separately.

### 4.1. Identity Is Not a “Convenient Starting Offset”

```java
int wrong = java.util.stream.Stream.of(2, 3, 5)
        .reduce(10, Integer::sum);

System.out.println(wrong); // 20 in typical sequential execution.
```

If the goal is **the sum of elements**, using identity `10` is wrong because:

\[
10+a\ne a.
\]

A sequential run can look like “sum plus 10”. In a parallel reduction, however, the identity may initialize **multiple partial results**, causing the offset `10` to be added multiple times.

If the business rule is truly “sum plus a base fee of 10”, express it explicitly:

```java
int baseFee = 10;
int amount = java.util.stream.Stream.of(2, 3, 5)
        .reduce(0, Integer::sum);

int totalWithBaseFee = baseFee + amount; // 20
```

Now **the identity remains valid**, while the fixed fee is added **once outside the reduction**.

### 4.2. Identity Guarantees a Result on an Empty Stream

```java
int emptySum = java.util.stream.Stream.<Integer>empty()
        .reduce(0, Integer::sum);

int emptyProduct = java.util.stream.Stream.<Integer>empty()
        .reduce(1, (a, b) -> a * b);

System.out.println(emptySum);     // 0
System.out.println(emptyProduct); // 1
```

That is why a true identity carries clear business meaning: **the result of the aggregation when zero elements exist**. If no valid identity exists in the data domain, consider `reduce(BinaryOperator)` returning `Optional`.

### 4.3. Max/Min and the Danger of Choosing a Wrong Identity

```java
int wrongMax = java.util.stream.Stream.of(-8, -3, -6)
        .reduce(0, Integer::max);

System.out.println(wrongMax); // 0: not the maximum element in the data.
```

If the source is guaranteed to contain only non-negative numbers, `0` can serve as a valid identity for `max` **on that domain**. Over all `int`s, `0` is not an identity for `max`.

A way that avoids picking an identity manually:

```java
java.util.OptionalInt maximum =
        java.util.stream.IntStream.of(-8, -3, -6).max();

System.out.println(maximum.getAsInt()); // -3

java.util.OptionalInt none =
        java.util.stream.IntStream.empty().max();

System.out.println(none.isPresent()); // false
```

You could use `Integer.MIN_VALUE` as the identity for `max` over `int`, though that blurs **an empty source** with **all elements equal to the minimum integer**. `OptionalInt` expresses absence far more accurately.

## 5. Monoid: The Algebraic Model of Reduction

A set of values `M` together with a binary operation `⊕ : M × M → M` and element `e` forms a **monoid** when:

1. **Closure:** combining any two elements of `M` produces an element in `M`.
2. **Associativity:** `(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)`.
3. **Identity:** `e ⊕ a = a = a ⊕ e`.

`reduce(identity, accumulator)` when `T = U` mirrors **folding a sequence with a monoid**. For example, strings under concatenation with `""` form a monoid; integer addition with `0` is another.

This model answers a key design question:

> If we split data into segments, compute on each segment, and merge results, does the output preserve the meaning of the original computation?

With an associative combiner, a valid identity, and pure functions, we have a strong basis to answer “yes”, subject to data domain, numeric limits, and ordering conditions.

### 5.1. Not Every Reduction Has a Natural Identity

Finding **the longest element** in a list may lack a special string suitable as a “safe initial value” for all business cases. We can use identity-free reduction:

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.Optional;

Optional<String> longest = Arrays.asList("a", "abcd", "xy")
        .stream()
        .max(Comparator.comparingInt(String::length));

System.out.println(longest.get()); // abcd
```

`max` is the more appropriate terminal operation here, handling empty sources via `Optional`. When multiple items tie in length, the comparator treats them as **equal by criterion**; if tie-breaking must be deterministic, add a secondary comparator rule.

## 6. Three-Argument `reduce`: Compatibility Law Between `accumulator` and `combiner`

The form:

```java
<U> U reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
)
```

requires more than “passing three arguments”. Semantically, Java requires:

- `combiner` is an **associative** operation on `U` values.
- `identity` is an **identity element** of `combiner`.
- `accumulator` and `combiner` are **compatible** with each other.
- Functions used in reduction must be **non-interfering** with the source and **stateless** (no reliance on schedule-dependent mutable state) per the Stream contract.

### 6.1. The Compatibility Law to Remember

Let `a(u, t)` be the accumulator folding element `t : T` into result `u : U`, and `c(u1, u2)` be the combiner. The crucial condition is:

\[
\boxed{
c(u,\ a(e,t))=a(u,t)
}
\]

where `e` is the identity, for `u` and `t` within the reduction domain.

Meaning: **accumulating an element directly into an existing result** must equal **accumulating that element into an empty result and combining the two results**.

### 6.2. Proof on the Total String Length Example

Let:

\[
\begin{aligned}
e &= 0,\\
a(u,t) &= u+\operatorname{length}(t),\\
c(u,v) &= u+v.
\end{aligned}
\]

Then:

\[
\begin{aligned}
c(u,a(0,t))
&=u+(0+\operatorname{length}(t))\\
&=u+\operatorname{length}(t)\\
&=a(u,t).
\end{aligned}
\]

Thus accumulator and combiner are compatible, assuming addition stays within valid numeric bounds. Java can accumulate strings across groups and sum the partial length totals.

```java
import java.util.Arrays;
import java.util.List;

List<String> names = Arrays.asList("Lan", "An", "Binh");

long length = names.parallelStream()
        .reduce(
                0L,
                (sum, name) -> sum + name.length(),
                Long::sum
        );

System.out.println(length); // 9
```

**Performance note:** this example teaches the three-argument contract. If only total length is needed in Java, `mapToInt(String::length).sum()` or `mapToLong(...).sum()` is clearer depending on value range. In production systems, check the maximum sum bound.

### 6.3. Counterexample: Combiner Discards the Right Partial Result

```java
long wrong = names.parallelStream()
        .reduce(
                0L,
                (sum, name) -> sum + name.length(),
                (left, right) -> left // Wrong: drops the right side.
        );
```

When run sequentially, the combiner may **not be invoked** visibly; the program can still output the right number by accident. When parallelized across groups, `(left,right) -> left` discards all lengths accumulated on the right.

By the formula:

\[
c(u,a(0,t))=u,
\]

whereas:

\[
a(u,t)=u+\operatorname{length}(t).
\]

The two sides differ whenever `t` is non-empty. Hence **the compatibility law is violated**.

### 6.4. Wrong Identity Can Skew Results by Partition Count

```java
long notNeutral = names.parallelStream()
        .reduce(
                1L, // Wrong if intent is total length.
                (sum, name) -> sum + name.length(),
                Long::sum
        );
```

`1` is not the identity of `Long::sum`; it can appear in every processed partition. Never rely on a fixed partition count or worker configuration to make an unlawful computation appear right.

## 7. Purity and Non-Interference: Requirements Beyond Algebraic Laws

Even with an associative operator and valid identity, behavior becomes hard to reason about if a callback:

- mutates the source collection while Stream traverses it;
- writes to shared variables or lists;
- reads time-varying external state;
- depends on invocation order, invocation count, or executing thread;
- returns/mutates a single shared accumulator object without a safe contract.

### 7.1. Counterexample: Using `reduce` to Mutate a List

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> source = Arrays.asList("A", "B", "C");

List<String> bad = source.parallelStream()
        .reduce(
                new ArrayList<String>(),
                (list, item) -> {
                    list.add(item);  // Mutation on accumulator.
                    return list;
                },
                (left, right) -> {
                    left.addAll(right); // Mutation on intermediate result.
                    return left;
                }
        );
```

This is a **misuse of `reduce`**. The identity is a mutable object, partitions can share that initial instance, and callbacks mutate it. This pattern can produce duplicate data, wrong outputs, or race conditions in parallel execution; a sequential run producing the expected result **does not validate** the `reduce` contract.

`reduce` is designed for **value reduction**. When the goal is **accumulating into a mutable container**, use `collect` or a contract-compliant collector:

```java
List<String> good = source.parallelStream()
        .collect(java.util.stream.Collectors.toList());

System.out.println(good); // [A, B, C] on sources with encounter order.
```

`Collectors.toList()` does not promise a specific concrete List class or mutability. If a mutable `ArrayList` is specifically required:

```java
List<String> arrayList = source.parallelStream()
        .collect(java.util.stream.Collectors.toCollection(
                ArrayList::new
        ));
```

Collectors are built to instantiate **isolated accumulation containers** and merge them during parallel execution. That still does not make every custom collector or mutating step automatically safe; collector and source contracts must be respected.

### 7.2. Why “Not Mutating Input” Is Still Not Enough?

```java
java.util.concurrent.atomic.AtomicInteger callCount =
        new java.util.concurrent.atomic.AtomicInteger();

int total = source.stream()
        .map(s -> {
            callCount.incrementAndGet(); // External state.
            return s.length();
        })
        .reduce(0, Integer::sum);
```

This may compute the right sum in one run, yet `map` is no longer a pure function. Callback invocation counts can depend on execution strategy or optimizations; never treat intermediate callback counts as a **stable business contract**. With pure computations, regrouping or valid pipeline reordering holds few surprises.

### 7.3. Java Does Not Enforce Purity at the Type Level

`BinaryOperator<T>` and `BiFunction<U,T,U>` only specify **input/output types**. Java does not forbid a callback from calling `System.currentTimeMillis()` or mutating a `static` field. Therefore, statelessness, non-interference, and associativity **must be upheld via design, code review, and testing**, not lambda syntax alone.

## 8. Floating-Point Addition Is Not Strictly Associative

In real-number mathematics, addition is associative. On computers, `double` uses floating-point representation with **rounding after operations**, so:

\[
(a+b)+c \quad\text{can differ from}\quad a+(b+c).
\]

Example:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0 in standard double arithmetic.

System.out.println(left == right); // false
```

Hence:

```java
double sequential = java.util.stream.DoubleStream
        .of(1e16, -1e16, 1.0)
        .reduce(0.0, Double::sum);

double parallel = java.util.stream.DoubleStream
        .of(1e16, -1e16, 1.0)
        .parallel()
        .reduce(0.0, Double::sum);
```

**Do not assert that both results are always bit-for-bit identical.** Floating-point rounding changes with grouping; never rely on a specific parallel reduction outcome across all configurations.

### 8.1. Trade-Offs When Reproducible Results Are Required

Options depending on the problem:

- If wanting **fixed addition order**, perform a sequential calculation with an explicit ordering rule; floating-point error still exists.
- If wanting **improved numerical accuracy**, consider compensated summation or specialized numeric summation algorithms; do not assume simple compensated addition is associative enough for arbitrary parallel `reduce`.
- For **money**, use integer minor units with overflow checks, or `BigDecimal` with explicit scale and rounding policies.
- If **exact sums over huge integers** are required, `BigInteger` avoids overflow.

`BigDecimal` does not magically solve everything either: using `MathContext` rounding at intermediate steps can break exact associativity across groupings.

### 8.2. Integer Overflow Also Needs a Policy

Java `int` addition can overflow and wrap around modulo 32-bit bounds. That **does not make Java `int` addition non-associative under modulo 2³² semantics**, yet the result may **no longer be the intended business sum**.

Example:

```java
int wrapped = java.util.stream.IntStream
        .of(Integer.MAX_VALUE, 1)
        .sum();

System.out.println(wrapped); // -2147483648
```

If totals can exceed bounds, use a wider numeric type, check overflow, or use exact-precision arithmetic. **Satisfying algebraic laws at the machine-type level does not automatically satisfy business rules.**

## 9. Exact Summation Example with `BigInteger`

Suppose we want to reduce `long` values without worrying about overflow past `Long.MAX_VALUE`. The Stream element type is `Long`, while the result type is `BigInteger`.

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.List;

List<Long> values = Arrays.asList(
        Long.MAX_VALUE,
        1L,
        2L
);

BigInteger exactTotal = values.parallelStream()
        .reduce(
                BigInteger.ZERO,
                (sum, value) -> sum.add(BigInteger.valueOf(value)),
                BigInteger::add
        );

System.out.println(exactTotal);
// 9223372036854775810
```

Contract breakdown:

| Component | Type | Value/role |
|---|---|---|
| Element | `Long` | Input addend |
| Partial result | `BigInteger` | Arbitrary-precision sum |
| Identity | `BigInteger.ZERO` | `0 + x = x` |
| Accumulator | `(BigInteger,Long) → BigInteger` | Convert element to `BigInteger` and add |
| Combiner | `(BigInteger,BigInteger) → BigInteger` | Add two partial sums |

`BigInteger` is **immutable**. `sum.add(...)` returns a new value instead of mutating `sum`, fitting the value-reduction model cleanly.

### 9.1. Compatibility Law in This Example

For `u` a `BigInteger` and `t` a `Long`:

\[
\begin{aligned}
\operatorname{combine}(u,\operatorname{accumulate}(0,t))
&= u+(0+\operatorname{BigInteger}(t))\\
&=u+\operatorname{BigInteger}(t)\\
&=\operatorname{accumulate}(u,t).
\end{aligned}
\]

This is a solid design when the result type must be wider than the element type. It demonstrates that **three-argument reduce** is not just “reduce with an extra function”, but a contract enabling **independent partial results to be built and merged**.

## 10. Specialized Aggregations Are Often Clearer Than `reduce`

`reduce` is a general tool, yet not the best choice for every task. Java provides aggregations and collectors whose names state intent more clearly:

```java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.List;

List<Integer> values = Arrays.asList(2, 3, 5, 7);

int sum = values.stream().mapToInt(Integer::intValue).sum();
long count = values.stream().count();
java.util.OptionalInt max =
        values.stream().mapToInt(Integer::intValue).max();

IntSummaryStatistics stats = values.stream()
        .mapToInt(Integer::intValue)
        .summaryStatistics();
```

`IntSummaryStatistics` provides count, sum, min, max, and average. When business logic needs those metrics, it is usually clearer and cleaner than writing a custom reduction state class.

### 10.1. `reduce` and `collect` Differ in Accumulation Model

| Criterion | `reduce` | `collect` |
|---|---|---|
| Primary goal | Combine **values** | Accumulate into a **mutable container/result** via collector |
| Fitting examples | Sum, product, max, immutable concatenation | Lists, Maps, grouping, complex summaries |
| Combination rule | Operation with valid identity/associativity | Collector supplies supplier, accumulator, combiner, and characteristics |
| In-place accumulator mutation | Not the proper pattern for `reduce` | Can fit, under collector-managed ownership |
| Parallel execution | Depends on reduction laws | Depends on collector and source contracts |

Example building a list of squares:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> squares = values.parallelStream()
        .map(n -> n * n)
        .collect(Collectors.toCollection(ArrayList::new));
```

Do not allocate `new ArrayList<>()` and mutate it inside `reduce`. Here `collect` fits the semantics better and is easier to maintain.

### 10.2. `Optional` for Missing Data, Not Arbitrary Defaults

If a Stream is empty, `max` or `reduce(BinaryOperator)` returns `Optional.empty()`. Distinguish:

- **No scores exist:** a genuine missing-data state.
- **Highest score is 0:** elements exist and the maximum is 0.

```java
java.util.OptionalInt maxScore =
        java.util.stream.IntStream.empty().max();

if (maxScore.isPresent()) {
    System.out.println("Max: " + maxScore.getAsInt());
} else {
    System.out.println("No data");
}
```

Automatically using `orElse(0)` is only right if business rules confirm “no data” **may** be represented as 0.

## 11. Element Order and Non-Commutative Reductions

On an **ordered stream** from a `List`, encounter order is the element order committed by the source. An associative yet non-commutative operator—like string concatenation—can still reduce accurately in that order.

```java
import java.util.Arrays;
import java.util.List;

List<String> parts = Arrays.asList("A", "B", "C");

String joined = parts.parallelStream()
        .reduce("", String::concat);

System.out.println(joined); // ABC
```

Distinguish three concepts:

1. **Encounter order:** logical order defined by the source and pipeline.
2. **Execution order:** actual order in which tasks/lambdas run; may differ in parallel streams.
3. **Result order:** output data order committed by the computation, when the operator obeys laws and the source preserves order.

Never infer that lambdas ran in order A, B, C merely because the final output is `ABC`. A parallel reduction can compute segments independently and merge while preserving encounter order in the output.

### 11.1. What If the Stream Lacks Clear Encounter Order?

A source like `HashSet` does not promise stable iteration order like a `List`. Concatenating strings from such a source is still associative, yet **the order of fragments in the resulting string** must not be treated as a business contract.

If results must be independent of element arrangement, use an order-insensitive (typically **commutative**) operator, or **establish an explicit order first** (e.g., sort by a defined comparator).

## 12. Testing Associativity, Identity, and Compatibility

Type-checking in Java does not prove a callback obeys algebraic laws. Tests should target **input values**, **data domains**, and **observable properties**.

### 12.1. Checking Both Sides of Identity

```java
import java.util.function.BinaryOperator;

BinaryOperator<Integer> add = Integer::sum;
int identity = 0;

for (int value : new int[] { -3, 0, 2, 100 }) {
    if (add.apply(identity, value) != value) {
        throw new AssertionError("Wrong left identity");
    }
    if (add.apply(value, identity) != value) {
        throw new AssertionError("Wrong right identity");
    }
}
```

These checks illustrate the law on sample values. They do not replace **general reasoning** across all `int`s or arbitrary external functions.

### 12.2. Checking Associativity

```java
for (int a : new int[] { -2, 0, 5 }) {
    for (int b : new int[] { -3, 1, 7 }) {
        for (int c : new int[] { -1, 4, 8 }) {
            int left = add.apply(add.apply(a, b), c);
            int right = add.apply(a, add.apply(b, c));

            if (left != right) {
                throw new AssertionError("Associativity violated");
            }
        }
    }
}
```

For subtraction, a suitable triple immediately provides a counterexample:

```java
int subtractionLeft = (10 - 4) - 2; // 4
int subtractionRight = 10 - (4 - 2); // 8

if (subtractionLeft == subtractionRight) {
    throw new AssertionError("Example did not refute");
}
```

### 12.3. Checking the Three-Argument Compatibility Law

```java
import java.util.function.BiFunction;
import java.util.function.BinaryOperator;

BiFunction<Long, String, Long> accumulator =
        (total, word) -> total + word.length();
BinaryOperator<Long> combiner = Long::sum;
long identityLength = 0L;

for (long u : new long[] { 0L, 2L, 10L }) {
    for (String word : new String[] { "", "A", "Hello" }) {
        long lhs = combiner.apply(
                u,
                accumulator.apply(identityLength, word)
        );
        long rhs = accumulator.apply(u, word);

        if (lhs != rhs) {
            throw new AssertionError("Accumulator/combiner incompatible");
        }
    }
}
```

Testing both expressions directly is far more informative than running `parallelStream()` once, since a configuration might use too few tasks and mask a broken law.

### 12.4. Comparing Sequential and Parallel

```java
import java.util.Arrays;
import java.util.List;

List<Integer> sample = Arrays.asList(2, 3, 5, 7, 11);

int sequential = sample.stream().reduce(0, Integer::sum);
int parallel = sample.parallelStream().reduce(0, Integer::sum);

if (sequential != parallel) {
    throw new AssertionError("Reduction results differ");
}
```

This is a useful sanity check on sample data, yet **not sufficient proof** that callbacks always obey the laws. With floating-point numbers, bit-for-bit equality may also be overly strict when an error tolerance is intended.

### 12.5. Property-Based Testing and Business Laws

If a combining operator is a critical library component, generate many triples `(a,b,c)` and verify:

- `combine(identity,a) == a`.
- `combine(a,identity) == a`.
- `combine(combine(a,b),c) == combine(a,combine(b,c))`.
- For the three-argument form, `combine(u,accumulate(identity,t)) == accumulate(u,t)`.

For objects, use an appropriate **value equality** check rather than reference `==`. Testing across many samples helps uncover bugs, though it does not constitute formal proof across the entire domain.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using subtraction or division as reducer | Not associative; result varies by grouping | Use another model or explicitly ordered sequential processing |
| Using `1` as identity for addition | Wrong identity, especially across partitions | Use `0` and add fixed fee outside |
| Using `0` for `max` on possibly negative numbers | Result may not come from data | Use `max()`/`Optional` or domain-valid identity |
| Combiner drops one side | Loses partial results in parallel | Verify compatibility law |
| Mutating `ArrayList` in `reduce` accumulator | Races, duplicate/lost items, contract violation | Use `collect` |
| Logging/reading time inside callback | Depends on evaluation count/order | Isolate side effects |
| Treating `double` addition as exact associative | Results can vary by grouping | Pick an accuracy policy |
| Assuming `Collectors.toList()` is always unmodifiable | Unclear data contract | Pick an appropriate collector/snapshot |
| Assuming `parallel()` is always faster | Adds overhead, can run slower | Benchmark on real data and environment |
| Ignoring empty Streams | Wrong default or `NoSuchElementException` on `get()` | Use valid identity or handle `Optional` |

### 13.1. Do Not Use `reduce` to Simulate an Arbitrary Stateful Loop

If each step must read/write order-dependent state, no valid associative merge exists, and tasks must run sequentially, forcing `parallelStream().reduce(...)` **complicates the code and breaks semantics**.

A clean loop with explicit state, an ordered `fold`, or a `State` model can express the problem more clearly. Functional programming aims not to replace every loop with `reduce`, but to **make data structures and transition laws easy to reason about**.

## 14. Process for Designing a Reduction

Before writing `reduce`, follow these steps:

1. **Define the output:** do you need a number, an optional value, a string, or a data structure?
2. **Choose type domains:** what are `T` and `U`? Are there overflow, precision, `null`, or invalid-value risks?
3. **Define the combination rule:** can two partial results be merged without execution history?
4. **Check associativity:** does changing parenthesization preserve business meaning?
5. **Find the identity:** is there a two-sided neutral element? What should an empty source return?
6. **If using three arguments:** verify `combiner` has valid identity/associativity and is compatible with `accumulator`.
7. **Control side effects:** callbacks must not mutate the source, share mutable accumulators, or depend on execution order.
8. **Clarify ordering:** does output require encounter order or order independence?
9. **Compare other APIs:** are `sum`, `max`, `count`, `summaryStatistics`, `Collectors.joining`, or `collect` clearer?
10. **Test:** empty source, single element, multiple elements, edge cases, sequential vs. parallel parity, and algebraic laws.

Prefer **a simple reduction with clear laws** over a multi-statement lambda with hidden state. If laws cannot be verified, reconsider the model before parallelizing.

## 15. Self-Check Exercises

**Q1.** Explain what `reduce` turns a Stream into and why `reduce` is a terminal operation.

**Q2.** Sum `[2, 4, 6]` using `reduce(identity, accumulator)`. What should identity and accumulator be, and why?

**Q3.** Why does `reduce(0, (a,b) -> a-b)` fail the grouping-independence requirement? Give a counterexample using three numbers.

**Q4.** Distinguish **associativity** from **commutativity**. Why can `String::concat` be used to reduce an ordered stream even though it is not commutative?

**Q5.** What type does `stream.reduce(Integer::max)` return? Why must an empty source be represented differently from `0`?

**Q6.** Suppose you need a `long` total of word lengths. State the identity, accumulator, and combiner for three-argument `Stream<String>.reduce`.

**Q7.** Write the compatibility law between accumulator and combiner using `u`, `e`, and `t`. Explain its meaning.

**Q8.** A combiner `(left,right) -> left` is used in a parallel sum. Where is the design flaw and why might sequential runs not expose it?

**Q9.** Using a mutable `ArrayList` as identity and calling `add` in the accumulator: why is `reduce` the wrong choice? Which API should replace it?

**Q10.** Can we assert `(a+b)+c == a+(b+c)` for all Java `double`s? Give a counterexample triple.

**Q11.** Why can `int` addition obey associativity at the machine level yet still give the wrong monetary total past `Integer.MAX_VALUE`?

**Q12.** If joining thousands of strings, why is `Collectors.joining()` usually preferable to `reduce("", String::concat)`?

**Q13.** Two Streams share the same elements, yet one source lacks encounter order. When concatenating strings, can we guarantee the same output string? What must be done if order is a business requirement?

**Q14.** Can `0` be used as the identity for `Integer::max` over all signed integers? If not, what is a better expression when the source may be empty?

<details>
<summary>Suggested Answers</summary>

1. `reduce` folds elements into a single result or `Optional`, consuming the Stream—making it a terminal operation.
2. `reduce(0, Integer::sum)`. `0` is the two-sided identity of addition.
3. Subtraction is not associative: `(10 - 4) - 2 = 4`, whereas `10 - (4 - 2) = 8`; nor is `0` a left identity.
4. Associativity means regrouping does not change the result; commutativity means swapping operands does not change the result. String concatenation is associative, and an ordered stream preserves logical order via encounter order.
5. `Optional<Integer>`. An empty source means “no elements”, which is not equivalent to a maximum of 0.
6. `identity=0L`; `accumulator=(sum,word)->sum+word.length()`; `combiner=Long::sum`, within non-overflow length bounds.
7. `combiner(u,accumulator(e,t)) == accumulator(u,t)`. Merging a single-element result with an existing total must equal accumulating that element directly.
8. The combiner discards the entire right-hand sum, violating compatibility with the accumulator; a sequential execution may not invoke the combiner in an error-exposing way.
9. `reduce` expects value combination; mutating a shared mutable identity violates contract and risks races/duplicates. Use `collect` with an appropriate collector.
10. No. With `a=1e16`, `b=-1e16`, `c=1`, the two groupings can yield `1` and `0`.
11. `int` overflows and wraps modulo 2³²; the intended mathematical sum can exceed representable bounds. Choose a wider numeric domain or check overflow.
12. Because repeatedly concatenating immutable `String`s allocates many intermediate strings; the joining collector uses a more suitable accumulation mechanism.
13. You cannot rely on string order if the source lacks clear encounter order. Establish order explicitly via sorting by clear criteria before joining.
14. No; if all elements are negative, using `0` produces the wrong result. Use `max()`/`OptionalInt` or an identity valid for the specified numeric domain.

</details>

## Key Takeaways

- `reduce` is a **value-combination operation**; its three overloads differ by identity, `Optional`, and a combiner for partial results.
- **Associativity** permits regrouping without changing meaning; **identity** must be neutral on both sides of the operator.
- **Commutativity is not required**: string concatenation is associative yet non-commutative; source ordering still matters.
- `reduce(identity,accumulator,combiner)` requires an **associative combiner**, a **valid identity**, and **compatibility** with the accumulator.
- Reduction callbacks should be **stateless and non-interfering**; never use `reduce` to mutate a shared mutable list—use `collect` when accumulating into containers.
- `double` addition suffers grouping-dependent rounding; `int` sums can overflow, so **obeying machine-level laws does not guarantee business-domain correctness**.
- When specialized APIs like `sum`, `max`, `count`, or `Collectors.joining` express intent directly, prefer them over general `reduce`.
