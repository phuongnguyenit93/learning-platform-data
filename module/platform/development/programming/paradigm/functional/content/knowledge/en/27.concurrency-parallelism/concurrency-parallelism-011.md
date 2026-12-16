# Proving Equivalence Between Sequential and Parallel Results

A computation that returns the right result sequentially **does not automatically** return an equivalent result in parallel. A program may get the right sum on the first test run yet fail under a different task count; another may return the exact same value yet send an email twice; and `double` addition can differ by several digits when grouped differently. To conclude "running in parallel does not change semantics," we need more than comparing two runs once.

In **Functional Programming**, we have a powerful tool: **proving via algebraic laws**. If data is partitioned cleanly, each part is processed by a function with a stable contract, and partial results are combined using an **associative** operator with a suitable **identity** element, changing how work is grouped does not alter the result under the **chosen equivalence relation**. This underpins `fold`, `reduce`, certain `Collector`s, and many *map-reduce* algorithms.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is **proving equivalence between sequential and parallel results**, rather than just knowing how to call `parallelStream()`. We will state the theorem precisely, prove it for ordered sequences, extend it to accumulators differing from element types, examine observable-result equivalence, inspect counterexamples, and build tests that catch violated assumptions.

Examples use **Java 8 and above**, except where noted otherwise. The complete Java program in section 11 compiles standalone. Code labeled **counterexample** exists solely to explain bugs.

## Learning Objectives

After this lesson, you will be able to:

1. State clearly **by what criterion two programs are equivalent**: values, ordering, exceptions, external state, or resources.
2. Prove **`fold(P ++ Q) = combine(fold(P), fold(Q))`** using associativity and identity element laws.
3. Generalize equivalence to arbitrary numbers of partitions by induction, including empty partitions.
4. Prove the laws for `reduce(identity, accumulator, combiner)` when element type `T` differs from result type `U`.
5. Identify proof obligations for **data partitioning, ordering, purity, source stability, and combination laws**.
6. Distinguish **associative** combiners from **commutative** combiners, as well as encounter-ordered vs. unordered processing.
7. Recognize when sequential and parallel results **cannot be promised equal**, especially regarding `double`, rounding, overflow, or mutable state.
8. Write Java code and systematic tests covering sequential/parallel outputs, every split point, and algebraic laws.
9. Evaluate limits of the proof: **value equivalence does not imply I/O safety, rollback, faster execution, or identical execution order**.

## 1. First, What Does "Equivalence" Mean?

We have two ways to process the same input data `D`:

```text
                    D
                  /   \
                 /     \
       Sequential       Parallel
          fold          split + fold + combine
            |                     |
            v                     v
         resultS               resultP
                  \           /
                   compare
```

A commonly desired statement is:

\[
\operatorname{resultS}(D)=\operatorname{resultP}(D).
\]

Yet the equals sign must have a **defined meaning**. For example:

- **Value equality:** both return the number 17.
- **Structural equality:** both return the list `["A","B","C"]` in the same order.
- **Set/multiset equality:** order does not matter, yet no element is dropped or added.
- **Business-outcome equality:** two reports match in counts, totals, and groups, without requiring identical implementation classes.
- **Observable behavior equivalence:** beyond return values, also covers I/O, logs, exceptions, external state, and side effects executed.

For **pure** computations with immutable inputs and zero side effects, we can focus on **result values**. For programs with I/O or mutation, proving value equality alone may be **insufficient**.

### 1.1. Do Not Confuse Results With Execution Sequence

Ordered Stream example:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(2, 3, 5, 7);

int a = numbers.stream().reduce(0, Integer::sum);
int b = numbers.parallelStream().reduce(0, Integer::sum);

System.out.println(a); // 17
System.out.println(b); // 17
```

Identical values **do not mean** lambdas ran in the same order or on the same threads. Java may split data and merge results in various ways as long as it fulfills the reduction contract.

### 1.2. Equivalence Relation Must Be Chosen Upfront

If two Maps contain identical mappings yet iterate in different orders, they may be equal under `Map.equals` yet **not equivalent** for a report requiring first-seen display order.

Similarly, if two `double` computations differ by a tiny error, they are **not bit-for-bit equal**; treating them as equivalent within a tolerance is a **mathematical/business decision**, never something tweaked silently just to make a test pass.

Here we prove equality of **mathematical value under a deterministic combiner**, then state the extra conditions required when translating the proof into real Java code.

## 2. Modeling Data and Reduction

Let `M` be a set of values, `⊕ : M × M → M` a binary combiner, and `e ∈ M` an initial value. For a sequence:

\[
D=[d_1,d_2,\ldots,d_n],
\]

define left-to-right `fold`:

\[
\begin{aligned}
\operatorname{fold}([])&=e,\\
\operatorname{fold}(D\mathbin{+\!\!+}[x])
&=\operatorname{fold}(D)\oplus x,
\end{aligned}
\]

where `++` denotes **order-preserving sequence concatenation**.

For example, let `M` be mathematical integers, `⊕` be addition, and `e=0`:

```text
fold([2,3,5,7])
 = (((0 + 2) + 3) + 5) + 7
 = 17
```

To split a sequence into parts and combine results, we need the laws below.

### 2.1. Associativity Law

\[
\forall a,b,c\in M:\quad
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

This is **associativity**: changing **parentheses** does not change the result.

Example:

```text
(2 + 3) + (5 + 7) = 17
2 + (3 + (5 + 7)) = 17
```

### 2.2. Identity Law

\[
\forall a\in M:\quad
e\oplus a=a,\qquad a\oplus e=a.
\]

This is a **two-sided identity**. In addition, `0` is identity; multiplication has `1`; string concatenation has `""`.

### 2.3. Closure and Monoid

The combiner must be **closed over the result domain**: if `a,b∈M` then `a⊕b∈M`, or an explicit error policy handles out-of-domain cases.

A set `M` with an associative `⊕` and identity `e` is a **Monoid**. This concept is valuable because many splittable/combinable aggregations rely on Monoid structure:

| Result Domain | Combiner | Identity |
|---|---|---|
| Mathematical integers | Addition | 0 |
| Strings | String concatenation | Empty string |
| Ordered lists | List concatenation | Empty list |
| Booleans | AND | `true` |
| Booleans | OR | `false` |
| Sets | Set union | Empty set |
| Stats `(sum,count)` | Component-wise addition | `(0,0)` |

**Crucial:** laws over mathematical domains must be re-verified when Java representations involve `null`, floating-point, integer overflow, mutable objects, or exceptions.

## 3. Splitting Theorem: `fold(P ++ Q) = fold(P) ⊕ fold(Q)`

This is the central proposition for equivalence of sequential and parallel reductions.

**Assumptions:**

1. `⊕` is associative on `M`.
2. `e` is a two-sided identity of `⊕`.
3. `P` and `Q` are finite sequences of elements in `M`.
4. `fold` uses `e` and `⊕` without side effects altering results.

**Conclusion:**

\[
\boxed{
\operatorname{fold}(P\mathbin{+\!\!+}Q)
=\operatorname{fold}(P)\oplus\operatorname{fold}(Q)
}
\]

We prove this by **induction on the length of `Q`**.

### 3.1. Base Case: `Q=[]`

Left-hand side:

\[
\operatorname{fold}(P\mathbin{+\!\!+}[])
=\operatorname{fold}(P).
\]

Right-hand side:

\[
\operatorname{fold}(P)\oplus\operatorname{fold}([])
=\operatorname{fold}(P)\oplus e
=\operatorname{fold}(P).
\]

Both sides match by the **right identity** law.

### 3.2. Inductive Hypothesis

Assume the proposition holds for an arbitrary sequence `Q`:

\[
\operatorname{fold}(P\mathbin{+\!\!+}Q)
=\operatorname{fold}(P)\oplus\operatorname{fold}(Q).
\]

### 3.3. Inductive Step: Appending Element `x`

Consider `Q ++ [x]`. By definition of `fold`:

\[
\begin{aligned}
&\operatorname{fold}\bigl(P\mathbin{+\!\!+}
(Q\mathbin{+\!\!+}[x])\bigr)\\
&=\operatorname{fold}\bigl((P\mathbin{+\!\!+}Q)
\mathbin{+\!\!+}[x]\bigr)\\
&=\operatorname{fold}(P\mathbin{+\!\!+}Q)\oplus x.
\end{aligned}
\]

Applying the inductive hypothesis:

\[
=\bigl(\operatorname{fold}(P)\oplus
\operatorname{fold}(Q)\bigr)\oplus x.
\]

Applying **associativity**:

\[
=\operatorname{fold}(P)\oplus
\bigl(\operatorname{fold}(Q)\oplus x\bigr).
\]

By definition of `fold`:

\[
=\operatorname{fold}(P)\oplus
\operatorname{fold}(Q\mathbin{+\!\!+}[x]).
\]

Thus the proposition holds for `Q++[x]`. By mathematical induction, the theorem holds for all finite sequences `Q`.

### 3.4. What Did the Theorem Prove?

We **do not** need to know where the cut point is. As long as `P++Q` equals the input sequence and the combiner obeys the laws, **computing two halves independently and combining** with `⊕` equals **folding the entire sequence**.

Yet this proves **value equality** over an algebraic structure. It **does not** yet prove the Java source is not mutated concurrently, the spliterator drops no elements, callbacks perform no I/O, or `double` addition is exact.

## 4. Generalization: Any Number of Partitions

If data is split into `k` contiguous partitions in encounter order:

\[
D=P_1\mathbin{+\!\!+}P_2
\mathbin{+\!\!+}\cdots
\mathbin{+\!\!+}P_k,
\]

then applying the two-way splitting theorem repeatedly yields:

\[
\boxed{
\operatorname{fold}(D)=
\operatorname{fold}(P_1)\oplus
\operatorname{fold}(P_2)\oplus\cdots\oplus
\operatorname{fold}(P_k).
}
\]

Because `⊕` is associative, an implementation can vary the **merge tree**:

```text
D = [a, b, c, d, e, f]

                  D
            /           \
         [a,b,c]       [d,e,f]
          /  \           /   \
       [a]  [b,c]     [d,e]  [f]
        |     |         |     |
       Ra    Rbc       Rde    Rf
          \   /          \   /
           Rabc          Rdef
                \       /
                 Rfinal
```

Partition count, balance, and merge structure can vary **without altering the value**, as long as the stated assumptions hold.

### 4.1. Empty Partitions Must Not Corrupt Results

If a worker receives an empty partition:

\[
\operatorname{fold}([])=e.
\]

When merging:

\[
r\oplus e=r,\qquad e\oplus r=r.
\]

That is why the identity cannot be replaced by an arbitrary "convenient initial value."

### 4.2. Contiguous Partitions vs. Arbitrary Partitions

If `⊕` is **non-commutative**, **merge order** matters. Partitions can be computed on any threads, yet merging must restore logical order if encounter order is required.

If `⊕` is also **commutative**, elements or groups can be reordered while preserving the value:

\[
a\oplus b=b\oplus a.
\]

**Commutativity is an extra requirement when order-independent results are needed**, not a requirement for every parallel reduction.

## 5. Table Distinguishing Proof Assumptions

Do not lump every failure under "wrong reduce." Separate:

| Assumption | Verification Question | If Violated |
|---|---|---|
| Right source | Does all processed data belong to the input set? | Output contains extraneous items |
| Complete data | Was any element omitted? | Under-counted/incomplete result |
| No unintended duplicates | Was any element counted more than once? | Inflated sums/counts |
| Valid ordering | Is the operation order-sensitive? | Scrambled strings/lists |
| Associativity | Does regrouping preserve value? | Results vary by merge tree |
| Identity | Do empty parts remain neutral? | Bias added per partition |
| Purity/non-interference | Do callbacks mutate source/shared state? | Races or other side effects |
| Value domain | Overflow, null, NaN, exceptions? | Math laws fail to apply directly |
| Publication | Is a consistent version snapshot observed? | Reading inconsistent state |

**Associativity is necessary for the standard proof, not sufficient for an entire parallel system.**

## 6. Three Partitioning Bugs a Valid Combiner Cannot Fix

### 6.1. Omission

```text
Source:   [2,3,5,7]
P1:       [2,3]
P2:       [7]
Sum:      5+7=12    // Forgot 5.
```

Associativity of addition cannot restore a dropped element.

### 6.2. Double-Counting

```text
Source:   [2,3,5,7]
P1:       [2,3,5]
P2:       [5,7]
Sum:      10+12=22  // 5 counted twice.
```

When using overlap/halo regions for sliding windows, distinguish what is **read-only context** from what is **emitted/contributed to the output**.

### 6.3. Reordering an Order-Sensitive Combiner

```text
Source:       ["A","B","C","D"]
P1:           ["A","B"] -> "AB"
P2:           ["C","D"] -> "CD"

Right:        "AB" + "CD" = "ABCD"
Swapped:      "CD" + "AB" = "CDAB"
```

String concatenation is **associative** yet **non-commutative**. Hence obtaining `"ABCD"` requires both full coverage and **proper merge order**.

## 7. From Mathematical Model to Java `Stream.reduce`

`Stream<T>` provides two overloads where accumulator and element share type `T`:

```java
T reduce(T identity, BinaryOperator<T> accumulator);

Optional<T> reduce(BinaryOperator<T> accumulator);
```

For `reduce(identity, accumulator)`, Java requires a valid identity and an associative, **stateless**, **non-interfering** accumulator.

Example:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(2, 3, 5, 7);

int sequential = numbers.stream()
        .reduce(0, Integer::sum);

int parallel = numbers.parallelStream()
        .reduce(0, Integer::sum);

System.out.println(sequential == parallel); // true
```

Explanation via the theorem:

1. The `List` source supplies elements in encounter order.
2. Java `int` addition is associative under 32-bit modular `int` semantics.
3. `0` is the additive identity.
4. `Integer::sum` depends on no external mutable state.
5. Splitting into valid partitions and summing with the same addition matches sequential output.

**Limitation:** `int` results can wrap on overflow and fail **business arithmetic sum** requirements. Machine-type correctness does not guarantee "unbounded exact sum."

### 7.1. Identity-Less Form and Empty Sources

```java
import java.util.Optional;

Optional<Integer> maximum = numbers.parallelStream()
        .reduce(Integer::max);

Optional<Integer> empty = java.util.stream.Stream
        .<Integer>empty()
        .reduce(Integer::max);

System.out.println(maximum); // Optional[7]
System.out.println(empty);   // Optional.empty
```

Without an identity, empty sources yield **`Optional.empty()`**. The combiner must still be associative to allow regrouping.

### 7.2. `map` Then `reduce`

```java
int squaredSum = numbers.parallelStream()
        .map(x -> x * x)
        .reduce(0, Integer::sum);

System.out.println(squaredSum); // 87
```

We have a per-element transform `f(x)=x²` followed by combiner `⊕=+`. When `f` is a **pure function**, mapping partitions yields identical transformed values; the combiner governs splitting/merging.

### 7.3. Java Does Not Mandate Specific Thread Counts or Cut Points

`parallel()` requests parallelizable pipeline execution, **not a fixed assignment** of threads to elements. A lawful computation must never depend on:

- Having exactly four workers.
- `combiner` being invoked an exact number of times.
- The first element's callback finishing before the last element's callback.
- Thread names or fixed partition sizes.

That is why proofs rely on **algebra and API contracts**, rather than guessing schedules from single-run logs.

## 8. Generalization: `reduce` With Accumulator Type Different From Element Type

In Java, the three-argument form:

```java
<U> U reduce(
        U identity,
        BiFunction<U, ? super T, U> accumulator,
        BinaryOperator<U> combiner
);
```

allows:

- Stream elements of type `T`.
- Per-partition summary result of type `U`.
- `accumulator: (U,T) → U` folding an element into a summary.
- `combiner: (U,U) → U` merging two summaries.

Define `A(u,D)` as folding elements `D` onto starting summary `u∈U` via `accumulator`. Let `C(u,v)` be `combiner` and `e` be `identity`.

To prove equivalence, we need:

**Law 1 — Combiner identity:**

\[
C(e,u)=u,\quad C(u,e)=u.
\]

**Law 2 — Combiner associativity:**

\[
C(C(x,y),z)=C(x,C(y,z)).
\]

**Law 3 — Compatibility:**

\[
\boxed{C\bigl(u,A(e,[t])\bigr)=A(u,[t])}
\]

or closer to Java signatures:

\[
\boxed{
\operatorname{combiner}
(u,\operatorname{accumulator}(e,t))
=\operatorname{accumulator}(u,t)
}
\]

for values in the contract domain. Callbacks must also be **stateless/non-interfering** per Stream rules.

### 8.1. Extended Theorem

From those three laws, we want to prove:

\[
\boxed{
A(e,P\mathbin{+\!\!+}Q)
=C(A(e,P),A(e,Q)).
}
\]

Unlike section 3, `T` can be `String` while `U` is `Long`, or `T` an order while `U` is a statistical summary.

### 8.2. Lemma: Starting From `u` Equals Combining With a Summary From `e`

First prove:

\[
\forall u,D:\quad
A(u,D)=C(u,A(e,D)).
\]

**Base case `D=[]`:**

\[
A(u,[])=u=C(u,e)=C(u,A(e,[])).
\]

**Inductive step:** assume true for `D`. For `D++[t]`:

\[
\begin{aligned}
A(u,D\mathbin{+\!\!+}[t])
&=\operatorname{accumulator}(A(u,D),t)\\
&=\operatorname{accumulator}(C(u,A(e,D)),t)\\
&=C(C(u,A(e,D)),\operatorname{accumulator}(e,t))\\
&=C(u,C(A(e,D),\operatorname{accumulator}(e,t)))\\
&=C(u,\operatorname{accumulator}(A(e,D),t))\\
&=C(u,A(e,D\mathbin{+\!\!+}[t])).
\end{aligned}
\]

Steps three and five apply **compatibility**; step four applies **associativity**. Hence the lemma holds for all finite sequences.

### 8.3. Conclusion for Two Parts

From sequential fold properties:

\[
A(e,P\mathbin{+\!\!+}Q)=A(A(e,P),Q).
\]

Applying the lemma with `u=A(e,P)`:

\[
A(A(e,P),Q)=C(A(e,P),A(e,Q)).
\]

The extended theorem is proven. This is why three-argument `reduce` **cannot** accept an arbitrary `combiner`: it must be compatible with how the accumulator builds partial results.

## 9. Extended Example: Total String Length

Source holds `String`s, yet result is `long`:

```java
import java.util.Arrays;
import java.util.List;

List<String> words = Arrays.asList("Lan", "An", "Binh");

long sequential = words.stream().reduce(
        0L,
        (sum, word) -> sum + word.length(),
        Long::sum
);

long parallel = words.parallelStream().reduce(
        0L,
        (sum, word) -> sum + word.length(),
        Long::sum
);

System.out.println(sequential); // 9
System.out.println(parallel);   // 9
```

Pick:

\[
\begin{aligned}
e &= 0,\\
A(u,[t]) &= u+\operatorname{length}(t),\\
C(u,v) &= u+v.
\end{aligned}
\]

Check compatibility:

\[
\begin{aligned}
C(u,A(0,[t]))
&=u+(0+\operatorname{length}(t))\\
&=u+\operatorname{length}(t)\\
&=A(u,[t]).
\end{aligned}
\]

The combiner has identity 0 and is associative over the chosen numeric domain. Each partition can compute length sums independently and combine.

### 9.1. A Broken Combiner

```java
// COUNTEREXAMPLE: do not use in production code.
long wrong = words.parallelStream().reduce(
        0L,
        (sum, word) -> sum + word.length(),
        (left, right) -> left
);
```

With `C(u,v)=u`, we get:

\[
C(u,A(0,[t]))=u,
\]

whereas:

\[
A(u,[t])=u+\operatorname{length}(t).
\]

These differ in general, so **compatibility fails**. Sequentially, the combiner may not run in a way exposing the bug; in parallel, right-side results are discarded.

### 9.2. Wrong Identity

```java
// COUNTEREXAMPLE if the goal is total length.
long wrongIdentity = words.parallelStream().reduce(
        10L,
        (sum, word) -> sum + word.length(),
        Long::sum
);
```

`10` does not neutralize addition. If each partition starts at 10, the extra offset is added repeatedly. To add a fee of 10, sum with identity `0` **first**, then add `10` **once afterward**.

## 10. From Local Summaries to Business Outputs: The Finisher Function

Not every partial summary is already the final answer.

For example, computing an **average**. Given groups:

```text
D = [10, 20, 100]
P1 = [10,20]  -> average = 15
P2 = [100]    -> average = 100
```

Averaging the two averages gives:

\[
\frac{15+100}{2}=57.5,
\]

while the true average is:

\[
\frac{10+20+100}{3}=43.333\ldots
\]

You cannot merge two bare averages via "mean of two numbers" when group sizes differ.

### 10.1. Choose a Sufficiently Informative Summary

Define:

\[
S=(\text{sum},\text{count}).
\]

Combiner:

\[
(s_1,n_1)\oplus(s_2,n_2)
=(s_1+s_2,n_1+n_2).
\]

Identity:

\[
e=(0,0).
\]

Summaries of both partitions:

```text
P1 -> (30, 2)
P2 -> (100, 1)
               combine
      (130, 3)
               finish: average = 130 / 3
```

Now combination is **associative component-wise**, while division moves to the **finisher** step:

\[
\operatorname{average}(D)
=\operatorname{finish}
\bigl(\operatorname{foldSummary}(D)\bigr).
\]

### 10.2. Proving Equivalence Through a Finisher

If:

\[
\operatorname{summarySeq}(D)
=\operatorname{summaryPar}(D),
\]

and `finish` is a **deterministic function** of the summary, then:

\[
\operatorname{finish}(\operatorname{summarySeq}(D))
=\operatorname{finish}(\operatorname{summaryPar}(D)).
\]

This is a key principle for reports: **prove the sufficiently informative summary combines properly**, then apply one pure finisher afterward. Never round or finalize too early per partition.

## 11. Complete Java 8 Program: Verifying Parallel Statistics

The example below implements an immutable summary with **`BigInteger` for both sum and count**. Thus it avoids `long` overflow when merging stats; the average is rounded **only at the final step**. Place the entire code in **`EquivalenceDemo.java`**, compiling and running on Java 8 and above.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.MathContext;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public final class EquivalenceDemo {
    private EquivalenceDemo() {}

    static final class Summary {
        private final BigInteger sum;
        private final BigInteger count;

        Summary(BigInteger sum, BigInteger count) {
            this.sum = Objects.requireNonNull(sum, "sum");
            this.count = Objects.requireNonNull(count, "count");
            if (count.signum() < 0) {
                throw new IllegalArgumentException("count < 0");
            }
        }

        static Summary zero() {
            return new Summary(BigInteger.ZERO, BigInteger.ZERO);
        }

        Summary add(Long number) {
            Objects.requireNonNull(number, "number");
            return new Summary(
                    sum.add(BigInteger.valueOf(number)),
                    count.add(BigInteger.ONE)
            );
        }

        Summary combine(Summary other) {
            Objects.requireNonNull(other, "other");
            return new Summary(
                    sum.add(other.sum),
                    count.add(other.count)
            );
        }

        BigDecimal average(MathContext precision) {
            if (count.signum() == 0) {
                throw new IllegalStateException("No values");
            }
            return new BigDecimal(sum).divide(
                    new BigDecimal(count),
                    precision
            );
        }

        BigInteger sum() { return sum; }
        BigInteger count() { return count; }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Summary)) return false;
            Summary other = (Summary) obj;
            return sum.equals(other.sum)
                    && count.equals(other.count);
        }

        @Override
        public int hashCode() {
            return Objects.hash(sum, count);
        }

        @Override
        public String toString() {
            return "Summary(sum=" + sum
                    + ", count=" + count + ")";
        }
    }

    static Summary summarize(Stream<Long> stream) {
        return stream.reduce(
                Summary.zero(),
                (summary, value) -> summary.add(value),
                Summary::combine
        );
    }

    static void verifyEveryCut(List<Long> input) {
        Summary expected = summarize(input.stream());

        for (int cut = 0; cut <= input.size(); cut++) {
            List<Long> left = input.subList(0, cut);
            List<Long> right = input.subList(cut, input.size());

            Summary combined = summarize(left.stream())
                    .combine(summarize(right.stream()));

            if (!expected.equals(combined)) {
                throw new AssertionError(
                        "Wrong cut " + cut + ": " + combined
                );
            }
        }
    }

    public static void main(String[] args) {
        List<Long> values = Arrays.asList(
                Long.MAX_VALUE, 1L, -2L, 10L
        );

        Summary sequential = summarize(values.stream());
        Summary parallel = summarize(values.parallelStream());

        System.out.println(sequential);
        // Summary(sum=9223372036854775816, count=4)

        if (!sequential.equals(parallel)) {
            throw new AssertionError(
                    "Sequential and parallel differ"
            );
        }

        verifyEveryCut(values);
        verifyEveryCut(new ArrayList<Long>());
        verifyEveryCut(Arrays.asList(42L));

        System.out.println(
                parallel.average(MathContext.DECIMAL64)
        );
        System.out.println("All checks passed");
    }
}
```

### 11.1. Why Does This Code Match the Proof?

**Data:**

- `values` is never modified during execution.
- Every element is an immutable `Long`.
- `subList` in `verifyEveryCut` is a **view**, yet the source is unmutated so sequences stay stable.

**Functions:**

- `Summary.add` returns a **new Summary** without mutating the receiver.
- `Summary.combine` returns a **new Summary** without mutating either operand.
- No callback reads clocks, randomness, thread-locals, or mutates shared lists.

**Laws:**

- `Summary.zero()` is the identity for `combine`.
- Component-wise `BigInteger` addition is associative.
- Adding one `Long` is compatible with combining Summaries.
- `average` runs **only after** the complete Summary is obtained.

### 11.2. Purpose of `verifyEveryCut`

With `n` elements, there are `n+1` two-way cut points, including empty leading/trailing segments:

```text
[] | [a,b,c]
[a] | [b,c]
[a,b] | [c]
[a,b,c] | []
```

Testing every cut checks a **finite dataset**. It provides empirical evidence for the **splitting theorem**, without replacing general reasoning or multi-dataset testing.

### 11.3. Do Not Rely on Two Summaries Being the Same Object

`Summary.equals` compares **`sum` and `count` values**. The program never uses `==` to check reference identity; parallel reduction is completely free to allocate many distinct intermediate objects.

## 12. A Proof for `Collector`

`reduce` merges **values**. `collect` often builds results using **mutable containers** like `ArrayList`, `HashMap`, or internal stats objects. This implementation difference adds a **container ownership** obligation to the proof.

A collector has:

- **Supplier:** creates a fresh accumulation container.
- **Accumulator:** folds each element into a partition's container.
- **Combiner:** merges two partial containers.
- **Finisher:** converts the accumulated container into the public result.
- **Characteristics:** declares properties like `UNORDERED`, `CONCURRENT`, `IDENTITY_FINISH`.

Value-equivalence theorems still apply at **observable output level**, yet never base equations on **reference identity** of mutable containers.

### 12.1. Example `collect` Preserving Order From an Ordered Source

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> words = Arrays.asList("A", "B", "C");

List<String> sequential = words.stream()
        .collect(Collectors.toList());

List<String> parallel = words.parallelStream()
        .collect(Collectors.toList());

System.out.println(sequential.equals(parallel)); // true
```

Here we compare **list elements in order**. `Collectors.toList()` promises neither a concrete class, mutability, nor serializability; the conclusion relies solely on the **value and order contract** of the collector for encounter-ordered sources.

### 12.2. Why Does `collect` Permit Internal Mutation?

`Collectors.toList()` can use **independent mutable `ArrayList`s per partition** and merge them. Internal mutation is **encapsulated inside the collector** per reduction contract, never leaking a shared accumulator across workers unexpectedly.

Three-function collector example:

```java
List<String> result = words.parallelStream().collect(
        java.util.ArrayList::new,
        java.util.List::add,
        java.util.List::addAll
);
```

Supplier creates a **new `ArrayList` every time**. Accumulator appends to its assigned container; combiner merges containers per list-concatenation semantics.

### 12.3. Broken Collector When Supplier Returns the Same List

```java
// COUNTEREXAMPLE: supplier shares one object.
List<String> shared = new java.util.ArrayList<>();

// List<String> wrong = words.parallelStream().collect(
//     () -> shared,
//     java.util.List::add,
//     java.util.List::addAll
// );
```

If supplier returns the **same instance** repeatedly, containers lose independence. Merging can merge a list with itself or race. Operations valid on **mathematical lists** do not carry over to **a single aliased mutable object**.

### 12.4. Unordered Collectors

`Collectors.toSet()` collects results without list-style ordering. When order is not part of the contract, compare by **set equality** rather than printed strings or incidental iterator order.

`Collectors.toConcurrentMap` is **concurrent, unordered**: with non-commutative merges and "keep first seen" rules, results have no deterministic meaning by encounter order. Pick an **order-insensitive** merge or a different algorithm.

## 13. Counterexample: Using a Mutable Accumulator in `reduce`

A very common bug:

```java
import java.util.ArrayList;
import java.util.List;

List<String> words = java.util.Arrays.asList("A","B","C");

// COUNTEREXAMPLE — do not use for parallel execution.
List<String> wrong = words.parallelStream().reduce(
        new ArrayList<String>(),
        (list, word) -> {
            list.add(word);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
);
```

Why it fails:

1. `identity` is **one mutable object**, not a supplier creating new containers.
2. `accumulator` mutates the passed list in place.
3. `combiner` also mutates lists, potentially receiving aliased references to the same object.
4. The operation is no longer combining **immutable values**, breaking the simple Monoid proof.
5. Passing sequentially once **proves nothing** about parallel correctness.

Replace with:

```java
List<String> correct = words.parallelStream()
        .collect(java.util.stream.Collectors.toList());
```

Or if a guaranteed mutable `ArrayList` is needed:

```java
List<String> mutableCopy = words.parallelStream()
        .collect(java.util.stream.Collectors.toCollection(
                ArrayList::new
        ));
```

**Do not try to fix this by wrapping in `synchronizedList`**. Locking makes individual calls thread-safe, without fixing **shared identity**, accumulator/combiner compatibility, or aliasing.

## 14. Counterexamples: Subtraction and Non-Identity Initial Values

### 14.1. Subtraction Is Non-Associative

```java
int left = (10 - 4) - 2; // 4
int right = 10 - (4 - 2); // 8
```

Since `left != right`, subtraction cannot establish merge-tree-independent results.

### 14.2. `0` Is Not an Identity for Subtraction

\[
0-a=-a\ne a,\qquad a-0=a.
\]

A two-sided identity does not exist when choosing `0` for ordinary subtraction.

### 14.3. `reduce(10, Integer::sum)` Lacks a Valid Identity

```java
// COUNTEREXAMPLE if the goal is sum plus 10 once.
int total = java.util.stream.Stream.of(2, 3, 5)
        .parallel()
        .reduce(10, Integer::sum);
```

`10` does not neutralize addition; intermediate partitions may each start at `10`. Right way:

```java
int sum = java.util.stream.Stream.of(2, 3, 5)
        .parallel()
        .reduce(0, Integer::sum);

int totalWithBase = 10 + sum;
```

Key point: **identity is part of the proof**, not an arbitrary starting constant.

## 15. Floating-Point: "Same Meaning" Yet Different Bits

In mathematical reals, addition is associative. On computer `double`, **per-step rounding** can cause:

\[
(a+b)+c\ne a+(b+c).
\]

Example:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c); // 0.0

System.out.println(left == right); // false
```

A parallel reduction can choose a different grouping than sequential execution. Therefore, **never infer `double` results are always bit-for-bit identical** simply because real addition is associative.

### 15.1. Common Equivalence Criteria

| Goal | Suitable Statement |
|---|---|
| Bit-exact | Results have identical bit representation under a fixed algorithm/order |
| Absolute tolerance | `abs(actual-expected) <= epsilon`, when domain permits |
| Relative tolerance | `abs(a-b) <= eps * scale`, handling near-zero cases |
| Exact decimal currency | Use defined decimal representation and rounding policies |
| Exact integer total | Use sufficiently wide type or `BigInteger` |

Comparison formulas in the table describe algorithms, not built-in Java APIs. Explicitly handle **NaN, infinities, and signed zero** if they can appear; simple tolerance checks do not cover all `double` edge cases.

### 15.2. Do Not Bump `epsilon` Just to Pass Tests

Tolerances must derive from **data precision, algorithms, and business requirements**. If exact currency down to the smallest unit is required, accepting arbitrary floating-point accumulation errors in parallel reductions is inappropriate.

### 15.3. `Math.addExact` and Grouping-Dependent Exceptions

`Math.addExact` throws `ArithmeticException` when any intermediate sum overflows. The final total may fit in `long` while one grouping hits an oversized intermediate sum:

```java
long a = Long.MAX_VALUE;
long b = 1L;
long c = -1L;

// Math.addExact(Math.addExact(a,b),c) throws on a+b.
// Math.addExact(a,Math.addExact(b,c)) returns Long.MAX_VALUE.
```

This shows an operation **capable of throwing on intermediate values** is not a total associative operator over the domain if equivalence must cover both success and failure. Using `BigInteger` as the summary and checking bounds **after merging** fits better when exact totals are needed regardless of splits.

### 15.4. `BigDecimal` Also Has Conditions

`BigDecimal.add` without a `MathContext` computes exact decimal sums over its operands' decimal representations. However, **rounding at every merge step** makes results depend on the merge tree. If rounding is required, define **when rounding occurs**, typically in the finisher once the full sum is computed.

## 16. Proving Order: Ordered vs. Unordered

With string concatenation:

```java
import java.util.Arrays;

String sequential = Arrays.asList("A", "B", "C")
        .stream()
        .reduce("", String::concat);

String parallel = Arrays.asList("A", "B", "C")
        .parallelStream()
        .reduce("", String::concat);

System.out.println(sequential); // ABC
System.out.println(parallel);   // ABC
```

String concatenation:

- Is **associative**.
- Has identity `""`.
- Is **non-commutative**.

When the source is an encounter-ordered `List`, merging segments in proper logical order yields the same string even when worker **execution order** differs.

### 16.1. Encounter Order Differs From Execution Order

```text
Encounter order: A -> B -> C
Execution order: task(C), task(A), task(B)  // possible
Result order:    A -> B -> C               // preserved by contract
```

Never conclude callback `A` always runs before `B` just because the result is `"ABC"`.

### 16.2. What If the Source Is a `HashSet`?

`HashSet` promises no `List`-like encounter order. String concatenation remains associative, yet applications must not promise a specific string order when **input order is undefined**.

If permutation-invariant outputs are desired:

- Choose a **commutative** combiner such as addition, max, or set union when suitable.
- Or establish an **explicit** sort order before reducing.

### 16.3. `unordered()` Is a Contract Change

Adding `unordered()` permits pipelines to drop encounter-order constraints where possible. When results signify "earliest record," "first N," or "concatenated in order," never drop ordering constraints just hoping parallel runs faster.

## 17. When Partitions Are Not Data-Independent

The splitting theorem applies directly when a partition's summary depends solely on **that partition's own data** and merges via a lawful operator. Some problems need cross-partition information or multiple phases.

### 17.1. Prefix Sum

```text
Input: [2,3,5,7]
Prefix: [2,5,10,17]
```

If cut into `[2,3]` and `[5,7]`, the second part's local prefix is `[5,12]`. To get the global prefix `[10,17]`, we must add the **sum of the preceding part**, 5. This is a **scan** problem, not a single-value `reduce`.

Java 8 provides `Arrays.parallelPrefix` for suitable arrays and operations:

```java
int[] values = { 2, 3, 5, 7 };
java.util.Arrays.parallelPrefix(values, Integer::sum);

System.out.println(java.util.Arrays.toString(values));
// [2, 5, 10, 17]
```

By contract, the operation passed to `parallelPrefix` must be associative for splitting/merging to make sense.

### 17.2. Sliding Windows

```text
Input: [1,2,3,4,5,6]
Sum3:  [6,9,12,15]
```

Splitting at `[1,2,3] | [4,5,6]` leaves windows `[2,3,4]` and `[3,4,5]` crossing the boundary. You need **overlap/halo** reads around boundaries or a sufficiently informative prefix/suffix summary. Also assign **single ownership for emitting each window result** to prevent double counting.

### 17.3. Top-k and Ranking

Local top-k summaries can merge into a global top-k if:

- Each partition keeps enough candidates.
- Comparator and tie-breaking policies are well-defined.
- Summary merging is proven compatible with full processing.

Never treat worker completion order as business ranking.

### 17.4. General Lesson

When data has cross-partition dependencies, the fix is **not necessarily abandoning parallelism**, but **defining provable summaries or multi-phase algorithms**. A local `map` blind to neighbors cannot compute cross-boundary windows by itself.

## 18. Mutable Sources and Snapshot Consistency

Suppose a thread mutates an `ArrayList` while workers run `parallelStream` over it:

```java
java.util.List<String> source =
        new java.util.ArrayList<>();

// Thread A: source.parallelStream().map(...).collect(...)
// Thread B: source.add(...) / source.remove(...) concurrently.
```

This violates source/Stream contracts, risking inconsistent outputs, dropped elements, or exceptions. `ConcurrentModificationException`, if thrown, is only **best-effort** detection, not a guarantee every race is caught.

### 18.1. Capturing the Source Before Running

If the source is stable during capture and elements are immutable like `String`:

```java
java.util.List<String> snapshot =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source)
        );

int total = snapshot.parallelStream()
        .mapToInt(String::length)
        .sum();
```

Results depend on a **structural snapshot** unaffected by subsequent edits to `source`.

### 18.2. Copying Does Not Fix Races Happening During the Copy

If another thread modifies `source` **during `new ArrayList<>(source)` itself**, the copy need not reflect a consistent version. You need a **synchronization protocol**, a source snapshot API, or versioning.

### 18.3. Shallow Snapshots Differ From Deep Snapshots

An unmodifiable `List<Product>` can still hold mutable `Product` instances. If another thread mutates element state mid-computation, the calculation can observe mixed versions. When reproducible results must be proven, pass **immutable value objects** or snapshot elements to sufficient depth.

## 19. Value Equivalence Excludes I/O Without Extra Assumptions

A mapper that compiles yet does this:

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

int total = java.util.stream.IntStream.range(0, 100)
        .parallel()
        .map(x -> {
            counter.incrementAndGet(); // Side effect.
            return x;
        })
        .sum();
```

The sum may still match addition, yet **external state** changed. `AtomicInteger` makes incrementing atomic, not the callback pure. Intermediate callback call counts and schedules must never serve as business contracts across pipelines or Stream optimizations.

### 19.1. A More Dangerous Counterexample: Parallel Payments

```java
// Hazard illustration, not a standalone runnable program:
// orders.parallelStream()
//       .forEach(order -> gateway.charge(order));
```

If one task fails, others may **already have sent payment requests**. `parallelStream` provides no transactions or global rollback. Proving a pure `reduce` correct **proves nothing** about safe I/O retries.

### 19.2. Functional Core and Imperative Shell

A sound structural split:

1. **Imperative shell:** read sources, manage versions/snapshots, load config, handle I/O errors.
2. **Functional core:** process immutable data into pure decisions or summaries, provable across splits and merges.
3. **Imperative shell:** persist outputs, coordinate transactions, retries, idempotency, and cancellation.

This does not ban parallel I/O, yet keeps **computation equivalence** distinct from **side-effect protocol safety**.

## 20. When Exceptions Are Also Observable Outcomes

When caring only about outcomes where **all operations succeed**, algebraic proofs over a clean domain may suffice. When equivalence also requires **matching exception types, failure timing, or zero post-error side effects**, deeper analysis is required.

### 20.1. Partial Operations and Exceptions

Like `Math.addExact` in section 15: one grouping overflows while another succeeds. Ordinary associativity cannot prove success/failure equivalence on an operation **undefined for some domain pairs**.

### 20.2. Throwing Callbacks

```java
java.util.stream.Stream.of("1", "bad", "3")
        .parallel()
        .map(Integer::parseInt)
        .reduce(0, Integer::sum);
```

The pipeline may throw `NumberFormatException`. Never infer other callbacks **had not run** before the error surfaced. With pure callbacks, that only affects wasted work; with I/O, side effects may already have happened.

### 20.3. Choose Structured Error Contracts When Needed

If parse failures are an **expected** business branch, map elements to a result type like `Result<Integer, ParseError>` and specify:

- Accumulate **all errors** or **stop on first error**?
- Must errors preserve source order?
- Can errors from multiple partitions combine?
- Is the error-combiner associative?

Avoid slapping `try/catch` inside a lambda to return `0` when that turns invalid data into valid numbers.

## 21. A Testing Process Guided by the Proof

The proof yields a **checklist of obligations**. Tests should verify each obligation rather than running parallel once:

1. **Left/right identity:** `combine(e,x)==x` and `combine(x,e)==x`.
2. **Associativity:** `combine(combine(a,b),c)==combine(a,combine(b,c))`.
3. **Compatibility:** `combine(u,accumulate(e,t))==accumulate(u,t)`.
4. **Partitioning:** every cut point on small sample inputs gives the same summary.
5. **Empty/single-element sources:** boundary partitions work cleanly.
6. **Ordering:** if non-commutative, merging honors encounter order.
7. **State independence:** callbacks do not vary with threads, clocks, or unexpected mutable data.
8. **Numerics and errors:** test overflow, rounding, nulls, and exceptions.
9. **Sequential/parallel comparison:** verify results under the **defined business equivalence relation**.

### 21.1. Testing Identity and Associativity

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.List;

List<BigInteger> samples = Arrays.asList(
        BigInteger.valueOf(-3),
        BigInteger.ZERO,
        BigInteger.valueOf(7)
);

for (BigInteger a : samples) {
    if (!a.add(BigInteger.ZERO).equals(a)
            || !BigInteger.ZERO.add(a).equals(a)) {
        throw new AssertionError("Identity failed");
    }

    for (BigInteger b : samples) {
        for (BigInteger c : samples) {
            BigInteger left = a.add(b).add(c);
            BigInteger right = a.add(b.add(c));

            if (!left.equals(right)) {
                throw new AssertionError("Associativity failed");
            }
        }
    }
}
```

Sample checks catch implementation bugs, **without replacing general proofs over the full domain**.

### 21.2. Testing Compatibility

```java
java.util.function.BiFunction<BigInteger, Long, BigInteger>
        accumulate =
                (sum, value) -> sum.add(
                        BigInteger.valueOf(value)
                );

java.util.function.BinaryOperator<BigInteger> combine =
        BigInteger::add;

for (long t : new long[] { -2L, 0L, 5L }) {
    for (BigInteger u : samples) {
        BigInteger lhs = combine.apply(
                u, accumulate.apply(BigInteger.ZERO, t)
        );
        BigInteger rhs = accumulate.apply(u, t);

        if (!lhs.equals(rhs)) {
            throw new AssertionError("Compatibility failed");
        }
    }
}
```

### 21.3. Testing Multiple Cuts and Datasets

Section 11 checked every cut point for one list. Expand this with **property-based testing**: generate many small sequences, multiple cut points, three- or four-way splits, and boundary values.

A solid test suite covers:

- `[]`, `[x]`, `[x,y]`.
- Odd/even lengths, empty partitions, single-element partitions.
- Negative values, zero, max/min values.
- Duplicate elements, duplicate keys when collecting Maps.
- Ordered/unordered sources per business rules.
- Inputs prone to floating-point rounding drift.
- Prohibited I/O or mutation scenarios.

### 21.4. Why "Passing 1,000 Times" Is Still Not a Proof

An implementation with a broken combiner **might happen not to trigger the combiner** on observed runs, or miss splits exposing the bug. Testing proves **specific cases did not fail**; algebraic reasoning explains **why every valid grouping preserves the result**.

Good engineering pairs **law proofs/checks** with **regression tests on realistic data** and separate performance benchmarks.

## 22. When Absolute Equivalence Cannot or Should Not Be Claimed

| Situation | Safer Statement |
|---|---|
| `double` addition across different merge trees | Equivalent within tolerance policy, not bit-exact by default |
| `Math.addExact` can fail on intermediates | Bound non-overflowing domain or aggregate with wider types |
| Source mutated concurrently | Unproven; needs snapshots/sync protocol |
| Behavior depends on time, randomness, or threads | Not pure with respect to stated inputs |
| `collect` returns an unordered Map | Compare mapping contents, not iteration order |
| Non-commutative combiner on unordered source | Needs deterministic order or order-insensitive combiner |
| I/O failure on one worker | Failure does not imply rollback or cancellation of other tasks |
| Speedup desired | Needs benchmarking; correctness does not prove performance |

### 22.1. Equivalence by Specification, Not Always Implementation

Two runs can return identical business values while using:

- Different task counts.
- Different intermediate container classes.
- Different allocation orders.
- Different compiler/JIT paths.

Such differences **need not** belong to the equivalence relation the API guarantees. Conversely, if the app measures or persists them as observable side effects, they cannot be ignored silently.

## 23. Proof Checklist Before Using `parallel()`

To review a splittable/combinable computation, answer in order:

1. **What defines a right result?** Value equality, order equality, Map equality, set equality, or also exceptions/I/O?
2. **Which version of the input is used?** Is the source stable and safely published?
3. **Are partitions complete and non-overlapping?** Is read-only overlap separated from emitted results?
4. **What is each partition's summary?** Does it retain enough information to compute the final result?
5. **Is the combiner closed over the result domain?**
6. **Is the combiner associative?** Any counterexamples under regrouping?
7. **Is the identity neutral on both sides?** Especially for empty partitions.
8. **Is the accumulator compatible with the combiner?** For three-arg reductions.
9. **Does order matter?** If non-commutative, does merging honor encounter order?
10. **Are callbacks pure/stateless/non-interfering?** Any mutable aliases, I/O, clocks, or global state?
11. **Do numeric types preserve needed laws?** Overflow, rounding, `NaN`, error checks.
12. **Is the finisher applied cleanly once?** E.g., dividing sum by count after merging.
13. **Does the Java API fit?** `reduce` for values, `collect` for containers, scan or multi-stage algorithms for cross-partition dependencies.
14. **Have laws and edge cases been tested?** Comparing sequential vs. parallel is only one test layer.
15. **Is parallelism actually needed?** Benchmark split, compute, merge, memory, and contention costs after proving correctness.

Only when these conditions are clear does a team have sound grounds to **state and defend equivalence claims** across changes in core counts, schedules, or data sizes.

## 24. Self-Check Exercises

**Question 1.** Sequential and parallel runs both return `Map<String,Integer>` with identical mappings yet different iteration orders. When are they equivalent, and when are they not?

**Question 2.** State the three algebraic assumptions of a Monoid and explain their roles in parallel reduction.

**Question 3.** Prove the base case of `fold(P++Q)=fold(P)⊕fold(Q)` when `Q=[]`.

**Question 4.** In the inductive step, why can `(fold(P)⊕fold(Q))⊕x` be rewritten to `fold(P)⊕(fold(Q)⊕x)`?

**Question 5.** Given five contiguous partitions `P1...P5`, why does the two-part theorem generalize to all five parts?

**Question 6.** A sum uses `reduce(10,Integer::sum)`. Why can we not prove `10` is added only once when running in parallel?

**Question 7.** Write the compatibility law relating accumulator, combiner, and identity for three-argument `Stream.reduce`; explain its meaning.

**Question 8.** Given `accumulator(u,t)=u+t.length()`, `identity=0`, `combiner(u,v)=u+v`, prove compatibility algebraically.

**Question 9.** Why cannot `(left,right)->left` be a valid combiner when the accumulator sums string lengths?

**Question 10.** Why can string concatenation work in ordered parallel reductions despite being non-commutative? What changes if the source has no encounter order?

**Question 11.** A program splits input into `[1,2,3]` and `[3,4]` to sum. Which condition fails even with `Integer::sum`?

**Question 12.** Why can "average of group averages" be wrong? State an appropriate summary and finisher.

**Question 13.** Pick three `double` numbers forming a counterexample to associativity. How does that affect comparing sequential vs. parallel results?

**Question 14.** With `Math.addExact`, how can one grouping throw an error while another succeeds, even when the final total is valid?

**Question 15.** Why is passing a mutable `ArrayList` as `reduce`'s identity wrong? What API fits better?

**Question 16.** An `ArrayList` source is mutated concurrently during `parallelStream()`. Is a proof about addition enough to conclude the result is right? Why?

**Question 17.** Why is `Summary(sum,count)` with immutable fields easier to prove right than mutating one shared object?

**Question 18.** List at least six test types beyond comparing one sequential and parallel run.

**Question 19.** If a parallel task throws an exception after another task sent an email, does value equality of two `reduce` results say anything about the sent email?

**Question 20.** When should an algebraically valid computation still avoid `parallel()`? Name at least three cost factors.

<details>
<summary>Suggested Answers</summary>

1. Equivalent if the contract only requires key-value mappings under `Map.equals`; not equivalent if business logic requires deterministic display order.
2. Combiner is closed, associative, and has a two-sided identity. Closure keeps values in domain, associativity permits regrouping, identity keeps empty partitions neutral.
3. `fold(P++[])=fold(P)` and `fold(P)⊕fold([])=fold(P)⊕e=fold(P)`.
4. Because `⊕` is associative; that is precisely the assumption permitting re-parenthesization.
5. Apply the theorem to the first two parts, then combine successively with parts three, four, and five; associativity allows changing the merge tree.
6. `10` is not the additive identity; each partition may initialize with 10, adding the offset multiple times. Use identity 0 and add 10 after reduction.
7. `combiner(u,accumulator(identity,t))=accumulator(u,t)`. Merging a single-element summary for `t` onto `u` must equal adding `t` directly to `u`.
8. `u+(0+length(t))=u+length(t)`, matching direct accumulation.
9. It drops the entire right-hand summary and violates compatibility, losing partition data in parallel merges.
10. String concatenation is associative with empty-string identity; encounter order defines merge sequence. Unordered sources give no business-ordered string unless explicitly sorted or contracted differently.
11. Element 3 is counted twice: violates non-overlapping partition coverage.
12. Group sizes differ; merge `(sum,count)`, then divide `sum/count` once in the finisher.
13. E.g., `(1e16,-1e16,1.0)`: `(a+b)+c=1`, `a+(b+c)=0`. Do not default to bit-exact comparison; specify tolerance policies or higher-precision arithmetic.
14. For `a=Long.MAX_VALUE,b=1,c=-1`, `addExact(a,b)` overflows while `addExact(b,c)=0` then adding to `a` succeeds. Checked addition is not total across all `long` pairs.
15. Identity is a shared object mutated by accumulators; aliasing/races break value combination. Use `collect` with a supplier returning fresh containers.
16. No. Mutating the source during traversal violates source stability assumptions; associativity cannot fix data races.
17. Immutable Summaries merge into fresh values; no mutable aliases let workers corrupt shared objects. Proofs rely cleanly on component-wise addition and clear identity.
18. Two-sided identity, associativity, compatibility, every cut point, empty source, single element, boundary values, ordering, overflow/NaN, mutable sources, side effects, errors.
19. No. The sent email is an external side effect; parallel streams neither roll back nor cancel all tasks when one throws.
20. E.g., small datasets, trivial per-element work, expensive source splitting, large combiners, high object allocation, memory contention, costly stateful/ordered pipelines.

</details>

## Key Takeaways

- **Equivalence requires definition:** equal values, equal order, equal external state, or equal errors are distinct requirements.
- **Core theorem:** if the combiner is associative, identity is valid, and data is split/merged properly, then `fold(P++Q)=fold(P)⊕fold(Q)`. Induction extends this to any finite number of partitions.
- **Three-argument `reduce`** additionally requires accumulator-combiner compatibility, provable via a lemma folding onto an arbitrary summary.
- **Pick informative summaries and proper finishers:** averages use `(sum,count)` before dividing once; never merge averages of unequally sized groups.
- **Algebraic correctness is not enough:** stable sources, complete non-overlapping splits, right ordering, pure callbacks, and clear numeric/exception contracts are also essential.
- **Parallelism does not make `double` bit-identical**, fix shared mutable state, or roll back I/O on exceptions.
- **Test proof obligations** — identity, associativity, compatibility, every cut point, edge cases — before benchmarking to decide whether `parallel()` is worthwhile.
