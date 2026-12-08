# Parallel Reduction and the Associativity Requirement

**Parallel reduction** transforms a sequence of elements into **a single aggregated result** by having multiple tasks process independent slices of data and then **combining the intermediate results**. Common examples include sum, product, minimum/maximum, element counting, summary statistics, and multiplying a sequence of matrices in order.

The most important mathematical condition for **freely regrouping parentheses** during reduction is the **associativity** of the operator. When local results start from an initial value, we also need an appropriate **identity element**. If the algorithm is allowed to **reorder elements**, associativity alone is **not enough**: the operator must also be **commutative**, or the system must preserve the original order. For floating-point numbers, even addition is **not strictly associative** under IEEE 754 semantics due to rounding.

This lesson belongs to the **Parallel Algorithms** group in Computer Science Algorithms, titled **"Parallel Reduction and the Associativity Requirement"**. It progresses from sequential fold and reduction trees, states exact conditions for regrouping or reordering, proves correctness, distinguishes `reduce`/`scan`/`collect`, analyzes work–span and fork/join overhead, demonstrates concepts with Java 17+, and illustrates easy-to-hit counterexamples. The end includes property tests and exercises with solutions.

## 1. What Does Reduction Mean?

Given an ordered sequence:

\[
x_0,x_1,\ldots,x_{n-1}
\]

and a binary operator \(\otimes\). A reduction typically computes:

\[
x_0\otimes x_1\otimes\cdots\otimes x_{n-1}.
\]

If an identity element \(e\) exists, the reduction of an empty sequence is defined as \(e\).

**Examples:**

| Data | Operator | Identity element | Result |
| --- | --- | --- | --- |
| [3,−2,7,4] | Exact addition | 0 | 12 |
| [2,3,4] | Exact multiplication | 1 | 24 |
| ["An"," ","Binh","!"] | Ordered string concatenation | Empty string | "An Binh!" |
| [5,2,7] | Minimum | \(+\infty\) on the appropriate domain | 2 |
| [5,2,7] | Maximum | \(-\infty\) on the appropriate domain | 7 |
| Records | Merge (count,sum,min,max) | Empty summary | One summary record |

Data can be reduced across multiple threads, CPU cores, distributed nodes, or GPUs. However, **being able to split work** does not automatically imply **being able to combine results correctly**. The combining operator must satisfy specific algebraic conditions.

### Why View This Algebraically?

One slice of data can be reduced to an intermediate value \(a\), and the next slice to \(b\). To combine the two slices, we need `combine(a,b)` to produce the exact result of the concatenated sequence.

If the operator breaks when parentheses shift, the output will depend on task scheduling or the reduction tree shape. It can then differ from the sequential result even without any race condition.

## 2. Sequential Reduction (Sequential Fold)

Given operator \(\otimes\) and initial value \(e\), a left fold is:

~~~text
acc = e
for x in input in original order:
    acc = acc ⊗ x
return acc
~~~

This corresponds to:

\[
(((e\otimes x_0)\otimes x_1)\otimes\cdots)
\otimes x_{n-1}.
\]

For example, summing 3, −2, 7, 4 starting from e=0:

\[
((((0+3)+(-2))+7)+4)=12.
\]

Complexity with an O(1) combining operator:

- **Work**: \(\Theta(n)\) combinations.
- **Span/critical path**: \(\Theta(n)\), since each step waits for the previous accumulator.
- **Auxiliary space**: O(1) if the accumulator has fixed size.

This approach is simple, easy to debug, and often faster than parallel reduction on small inputs because it avoids **task creation, forking, joining, synchronization, and chunking**.

## 3. Tree Reduction

Split the sequence into **two contiguous segments**:

\[
X=L\mathbin{\|}R.
\]

Reduce L and R **independently**, then combine the results:

\[
\operatorname{reduce}(X)=
\operatorname{reduce}(L)\otimes\operatorname{reduce}(R).
\]

The two halves can run on different workers. Recurse down to short segments and run a sequential fold on each leaf segment.

For example, with data `[3,−2,7,4]` and addition:

~~~text
             12
           /    \
          1      11
         / \    /  \
        3  -2  7    4
~~~

Mathematically:

\[
(3+(-2))+(7+4)=1+11=12.
\]

The parenthesization differs from the sequential loop, yet exact integer addition **is associative**, so the result is unchanged.

### Preserving Left-to-Right Order

In the tree above, **the left half must precede the right half** in the combination. Even if one task finishes later, running slower **does not allow** replacing the formula with `combine(right,left)`.

By fixing the order `combine(leftResult,rightResult)`, we can support operators that are **associative but non-commutative**, such as string concatenation or matrix multiplication.

### Reduction Is Not Sorting

Reduction neither permutes elements in the sequence nor returns a sorted array. It computes **a single value**. Distributing data across tasks does not grant permission to reorder elements when the combining operator is non-commutative.

## 4. Associativity

An operator \(\otimes\) is **associative** over domain S when:

\[
\forall a,b,c\in S:\quad
(a\otimes b)\otimes c
=a\otimes(b\otimes c).
\]

This is the condition that allows **re-parenthesization**.

For a long sequence, one can transform a left fold into a balanced binary tree via successive re-parenthesizations while preserving element order.

### Associative Operators

- **Mathematical integer addition**: \((a+b)+c=a+(b+c)\).
- **Mathematical integer multiplication**: \((ab)c=a(bc)\).
- **Min/max** over a consistently defined domain.
- **String concatenation**: `("a"+"b")+"c" == "a"+("b"+"c")`; character order is preserved.
- **Matrix multiplication** for compatible sizes: \((AB)C=A(BC)\), though in general \(AB\ne BA\).
- **Set union**: associative, commutative, with empty set as identity.
- **Summary (count, sum, min, max)** by merging components properly.

### Non-Associative Operators

**Subtraction:**

\[
(20-5)-2=13,\quad
20-(5-2)=17.
\]

**Division:**

\[
(24/6)/2=2,\quad
24/(6/2)=8.
\]

**Two-number average:**

\[
\operatorname{avg}(\operatorname{avg}(1,3),9)=5.5,
\]

whereas:

\[
\operatorname{avg}(1,\operatorname{avg}(3,9))=3.5.
\]

Because `avg(a,b)=(a+b)/2` is not associative, you **cannot** arbitrarily take the "average of two averages" when groups have different sizes.

**The right way** is for each segment to return `(sum,count)` and merge via:

\[
(s_1,c_1)\oplus(s_2,c_2)
=(s_1+s_2,c_1+c_2),
\]

then finally compute `mean=sum/count` if count>0.

## 5. Identity Element and Monoid Structure

An element \(e\in S\) is a **two-sided identity** of \(\otimes\) if:

\[
e\otimes x=x\otimes e=x
\quad\forall x\in S.
\]

If S is closed under the operator, the operator is associative, and a two-sided identity exists, the tuple \((S,\otimes,e)\) forms a **monoid**.

Monoids are especially convenient for parallel reduction because any empty sub-segment can return the identity. Combining segments is unaffected by empty segments.

| Operator | Valid identity | Reason |
| --- | --- | --- |
| Addition | 0 | 0+x=x+0=x |
| Multiplication | 1 | 1×x=x×1=x |
| String concatenation | "" | ""+s=s+""=s |
| Min | \(+\infty\) or safe sentinel | min(+∞,x)=x |
| Max | \(-\infty\) or safe sentinel | max(−∞,x)=x |
| Set union | Empty set | ∅∪X=X∪∅=X |
| Square matrix multiplication | Identity matrix I | IA=AI=A |
| Count/sum statistics | (count=0,sum=0) | Componentwise addition |

**Note:** the identity of multiplication is **not 0**. If every task initializes its product to 0, all local products become 0 regardless of input.

### Empty Reduction Examples

- Sum reduction of `[]` → 0.
- Product reduction of `[]` → 1.
- String concatenation reduction of `[]` → `""`.
- Summary statistics reduction of `[]` → `count=0, sum=0`, with min/max **having no real data value**.

For `min` over `long` in Java, `Long.MAX_VALUE` can serve as a technical sentinel, but when no elements exist, pair it with **count=0** to explicitly represent "no min exists" instead of exposing the sentinel as a business value.

### Why Must Identity Hold on Both Left and Right?

In divide-and-conquer, a sub-segment may be empty. When combining results:

\[
\operatorname{reduce}(L)\otimes
\operatorname{reduce}(\varnothing)
\]

must equal `reduce(L)`; and symmetrically on the other side. A value that is only a **left identity** may not suffice for arbitrary grouping and merging.

## 6. Commutativity Differs from Associativity

An operator is commutative if:

\[
a\otimes b=b\otimes a.
\]

The two properties are **conceptually independent**:

- **Associativity**: changing **parentheses**.
- **Commutativity**: changing **operand order**.

Exact integer addition is both associative and commutative. **String concatenation** is associative but **not commutative**:

`"ab"+"CD" = "abCD"`, whereas `"CD"+"ab" = "CDab"`.

**Matrix multiplication** is associative but not commutative.

### Parallel Design Rule

If you split only into **contiguous segments** and always merge **left before right**, **associativity + identity** suffices to regroup parentheses while preserving the result.

If workers can return in any order and the system merges "first-finished first," you need:

1. An operator that is both associative and commutative; **or**
2. A mechanism preserving **encounter order**, block sequence numbers, and merge order.

**Example:** concatenating `["An"," ","Binh","!"]`. A valid balanced tree yields `"An Binh!"`. Merging the right half before the left half can yield `"Binh!An "`, even though `String::concat` is associative.

## 7. Proof of Correctness for Parallel Reduction

Suppose \((S,\otimes,e)\) is a monoid and the algorithm splits the sequence into **contiguous segments**, always calling:

\[
\operatorname{combine}(
\operatorname{reduce}(L),
\operatorname{reduce}(R))
\]

in exact order L then R.

**Base case:** an empty segment returns e; a single-element segment x folds to `e⊗x=x`, which is correct.

**Inductive step:** assume each half L and R reduces accurately to the reduction of its elements **in original order**. By associativity, parentheses between the two halves' results can be removed or regrouped without altering the value of the concatenated sequence L∥R. Combining left then right produces the exact result for the entire segment.

**Conclusion:** for any sequence length, any contiguous split, and left-to-right combination, parallel reduction yields the same algebraic result as sequential fold.

**Scope of the proof:** it assumes the operator is genuinely associative, the identity is valid, element processing mutates no shared state, and calls to `combine` behave as pure value functions. Operators with side effects or floating-point rounding require separate analysis.

## 8. Subtraction: Results Change Even Without Races

Consider:

`[20,5,2,1]` and a putative identity 0 with subtraction `a−b`.

Sequential fold:

\[
(((0-20)-5)-2)-1=-28.
\]

A tree split into two leaves, each starting from 0:

- Left leaf `[20,5]` → `(0−20)−5=−25`.
- Right leaf `[2,1]` → `(0−2)−1=−3`.
- Combine both results → `−25−(−3)=−22`.

The two results **−28 and −22 differ**, even though tasks only read input and share no accumulator.

In fact, 0 is **not a two-sided identity for subtraction** since `0−x≠x` in general. Subtraction is also non-associative, so the example violates **both** monoid axioms.

**Do not "fix" this merely by setting threshold=1**: changing tree shape or splitting still breaks guarantees. If you truly need a "sequential subtraction" expression, preserve order and grouping; if the semantics are `x₀−x₁−⋯`, express it as a signed sum after formally defining the transformation rather than feeding raw subtraction into an arbitrary reduction.

## 9. IEEE 754 Floating-Point: Addition Can Also Be Non-Associative

Over mathematical real numbers, addition is associative. However, Java `double` performs rounding and does not guarantee:

\[
(a+b)+c=a+(b+c)
\]

for all a, b, c under IEEE 754.

Example:

`a=1e16`, `b=−1e16`, `c=1.0`.

One grouping gives:

\[
(1e16+(-1e16))+1=1.0.
\]

Whereas:

\[
1e16+((-1e16)+1)=0.0,
\]

because `(-1e16)+1` rounds back to `−1e16` in `double` precision.

Therefore:

- Sequential fold of `[1e16,−1e16,1.0]` from accumulator 0.0 returns **1.0**.
- A tree splitting left `[1e16]` and right `[−1e16,1.0]` can return **0.0**.

This is a **systematic numerical discrepancy**, not a race condition. Using `Double::sum` does not magically turn `double` addition into an exact monoid.

### Practical Guidelines

1. Accept bounded rounding error and test against a domain-appropriate tolerance.
2. If **byte-for-byte reproducibility** is required, fix tree shape, data order, algorithm, and arithmetic environment; do not rely on an unspecified merge order.
3. For currency or exact integers, use `BigInteger`/`BigDecimal` with explicit scale and `MathContext` policies suited to the domain.
4. For numerical computing, consider pairwise summation, compensated/Kahan summation, or binned/superaccumulators—without claiming they always match left fold or make `double` addition associative.
5. Watch out for `NaN`, `+∞`, `−∞`, and `+0.0/−0.0`, which complicate min/max, equality, and identity definitions; specify the input domain explicitly.

**Different answers do not automatically mean a synchronization bug; matching answers on a few tests do not prove associativity.**

## 10. Integer Sums: Overflow and Intended Semantics

Mathematically, integer addition is associative. In Java `long`, addition can **overflow and wrap around in two's complement**. Addition modulo \(2^{64}\) remains associative, so different groupings usually produce the same **bit pattern**, yet that result may **no longer equal the true mathematical sum**.

Example:

`Long.MAX_VALUE + 1` does not produce \(2^{63}\); it wraps to `Long.MIN_VALUE`.

If the domain needs exact sums, use `BigInteger::add` (as in the demo) or prove the sum fits in `long`. If using `Math.addExact`, different trees check intermediate overflow at different points, so one grouping might throw an exception while another yields a valid final sum; specify your overflow policy explicitly.

**Associativity in a particular algebra** does not replace checking product-level correctness requirements.

## 11. Combining Functions Must Be Pure and Thread-Safe

An ideal `combine(a,b)`:

- Does not mutate `a`, `b`, or input data.
- Does not touch shared state without synchronization.
- Returns a result depending solely on its two arguments.
- Satisfies associativity and identity.
- Has identical semantics regardless of which thread executes it.

**Valid:** `BigInteger::add`, `String::concat`, immutable `Summary.merge` records, and immutable matrix multiplication in small examples.

**Unsafe as a shared reduce accumulator:** creating one mutable `ArrayList` as the identity and calling `add` directly inside the accumulator; multiple tasks may mutate the same object concurrently. Even though `List.addAll` is conceptually associative, a **single shared mutable object** is not an independent identity value per branch.

To collect large lists or sets, consider a `Collector` whose supplier creates **per-worker containers**, with properly contracted accumulator and combiner functions; never pass one shared mutable identity container to every branch assuming thread safety.

### Side Effects and External I/O

If `combine` sends emails, writes files, or increments global counters, changing the reduction tree can alter **the count or order of side effects**. Even if the return value is correct, system behavior may violate business rules. Separate **pure aggregation** from **side-effect execution**.

In distributed systems, retries and at-least-once delivery can process **the same input twice**. Associativity **does not imply idempotence**: `x+x≠x` in general. An associative sum counter still double-counts replayed events. Ensure exactly-once semantics or proper deduplication.

## 12. Associative Yet Non-Commutative Example: Matrix Multiplication

Consider two 2×2 matrices:

\[
A=\begin{pmatrix}1&2\\0&1\end{pmatrix},
\quad
B=\begin{pmatrix}1&0\\3&1\end{pmatrix}.
\]

Then:

\[
AB=\begin{pmatrix}7&2\\3&1\end{pmatrix},
\quad
BA=\begin{pmatrix}1&2\\3&7\end{pmatrix}.
\]

Clearly \(AB\ne BA\); matrix multiplication is **not commutative**.

Yet it is **associative**:

\[
(AB)A=A(BA)=
\begin{pmatrix}7&16\\3&7\end{pmatrix}.
\]

Hence reducing `[A,B,A]` can split as:

- Left `[A]`, right `[B,A]` and multiply left×right; **or**
- Left `[A,B]`, right `[A]` and multiply left×right.

Both yield the same result, provided the sequence stays **A then B then A**. Reordering to `[B,A,A]` is not proven valid.

The identity of matrix multiplication is:

\[
I=\begin{pmatrix}1&0\\0&1\end{pmatrix}.
\]

Key takeaway: **divide-and-conquer trees do not require a commutative merge**; commutativity is only needed if the algorithm or API **is allowed to permute inputs or combine results out of source order**.

## 13. Reducing Multiple Statistics Simultaneously

A practical scenario: for each numeric segment, compute:

- `count`: number of elements;
- `sum`: exact sum;
- `min`: minimum;
- `max`: maximum.

Define an immutable record:

`Summary(count,sum,min,max)`.

Identity element:

`Summary(0,0,+∞,−∞)`.

A single value x maps to:

`Summary(1,x,x,x)`.

Combine:

\[
(c_1,s_1,m_1,M_1)\oplus(c_2,s_2,m_2,M_2)
=(c_1+c_2,s_1+s_2,\min(m_1,m_2),\max(M_1,M_2)).
\]

Count addition, sum addition, min, and max are all associative on the chosen domain, so merging `Summary` values is associative. With the identity above, `Summary` forms a monoid.

After reduction, if count>0 we can compute the mean:

\[
\mathrm{mean}=\frac{\mathrm{sum}}{\mathrm{count}}.
\]

If count=0, **do not divide by 0** and **do not print min/max sentinels as real values**.

For `[3,−2,7,4]`, the result is:

`count=4, sum=12, min=−2, max=7`.

This is the proper way to compute multiple statistics in parallel instead of taking unweighted "averages of averages."

## 14. Work, Span, and Speedup Potential

Suppose each combination costs O(1), input has n elements, each leaf sequentially processes at most t elements, and the split tree is balanced.

### Work W(n)

Total element operations remain:

\[
W(n)=\Theta(n),
\]

plus task-creation and branch-combining overhead of roughly \(O(n/t)\). For any positive constant t, total work remains \(\Theta(n)\).

**Parallel reduction does not eliminate the work of summing elements**: it reorganizes the work across multiple workers to shorten the dependency chain.

### Span S(n)

Leaves take O(t), and each tree level performs one combine after both halves complete. With roughly \(\log_2(n/t)\) levels, for n>t:

\[
S(n)=O(t+\log(n/t)).
\]

When t=1 and n is large, span is roughly O(log n) instead of O(n). This represents the exploitable **parallelism**.

### On p Processors

Under ideal scheduling and bounded overhead, a work–span/Brent bound suggests:

\[
T_p=O(W/p+S).
\]

This does not mean real runtime always equals the formula: fork/join, object allocation, cache misses, scheduler overhead, memory bandwidth, NUMA, and GC can dominate execution time.

**Work efficiency:** combining `BigInteger`, strings, or matrices does not necessarily cost O(1). With `String::concat`, each concatenation copies characters; total tree work can grow with output size. For large strings, use an appropriate builder/collector rather than concatenating many strings with a naive reduction.

### Why Choose a Threshold?

- t too small: many tasks, heavy fork/join and object overhead.
- t too large: too few tasks, underutilizing cores.
- Optimal values depend on input size, combine cost, core count, and hardware.

To evaluate performance, compare on identical data, identical JVM warmup, and fixed thread counts, measuring elapsed time and GC across multiple runs; never claim "parallel is always faster than sequential."

## 15. Java 17: ForkJoinPool and RecursiveTask

To make the reduction tree and merge order explicit, **`ParallelReductionDemo.java`** implements a custom `RecursiveTask<T>`:

1. If `[lo,hi)` has length ≤threshold, sequentially fold from identity.
2. Otherwise, split at `mid` into `[lo,mid)` and `[mid,hi)`.
3. Fork the left branch, compute the right branch, then join the left branch.
4. Return **`op.apply(leftResult,rightResult)`**, never reversing order based on which branch finished first.

All tasks only read an unmodified `List<T>`, and accumulators are **immutable** values. The `ForkJoinPool` is shared across checks rather than recreating a pool per operation.

### Why Fork One Branch and Compute the Other?

Forking both branches at every node inflates the number of queued tasks. The pattern `left.fork(); right.compute(); left.join()` keeps the current worker busy on the right branch while allowing other workers to steal the left branch. This **does not** affect final combine order because code explicitly calls `combine(left,right)`.

### Distinguishing Two Java API Patterns

- `Stream.reduce(identity, accumulator)`: suited for reductions using an associative operator, valid identity, and no side effects.
- `Stream.collect(supplier, accumulator, combiner)`: suited for building independent mutable containers per task. Must obey the `Collector` contract.

In particular, `parallelStream().forEach(...)` does not preserve element encounter order. If encounter order matters, use an appropriate API or enforce tree order explicitly; never assume associativity permits arbitrary permutations.

## 16. Complete Java 17+ Program

The file **`ParallelReductionDemo.java`** below uses only the JDK standard library. It performs:

- Exact `BigInteger` sum reduction compared against sequential fold and `parallelStream().reduce`.
- Product reduction with proper identity 1.
- Associative yet non-commutative string concatenation reduction preserving source order.
- 2×2 matrix multiplication reduction represented with an immutable record.
- `Summary(count,sum,min,max)` reduction including empty-input verification.
- **Deliberate** demonstrations showing subtraction and `double` addition diverging between left fold and tree splits.
- 500 randomized property tests against an independent oracle for sums, string concatenation, `Summary`, and matrices across varying input sizes and thresholds.
- Rejection of invalid thresholds.

### Source Code

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Random;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.function.BinaryOperator;

public class ParallelReductionDemo {

    // Immutable values and pure operators are expected.
    static final class ReduceTask<T> extends RecursiveTask<T> {
        private final List<T> values;
        private final int lo, hi, threshold;
        private final T identity;
        private final BinaryOperator<T> op;

        ReduceTask(List<T> values, int lo, int hi,
                T identity, BinaryOperator<T> op,
                int threshold) {
            this.values = values;
            this.lo = lo;
            this.hi = hi;
            this.identity = identity;
            this.op = op;
            this.threshold = threshold;
        }

        @Override
        protected T compute() {
            if (hi - lo <= threshold) {
                T acc = identity;
                for (int i = lo; i < hi; i++)
                    acc = op.apply(acc, values.get(i));
                return acc;
            }

            int mid = lo + (hi - lo) / 2;
            ReduceTask<T> left = new ReduceTask<>(
                    values, lo, mid, identity, op, threshold);
            ReduceTask<T> right = new ReduceTask<>(
                    values, mid, hi, identity, op, threshold);

            left.fork();
            T rightResult = right.compute();
            T leftResult = left.join();

            // Encounter order is left before right.
            return op.apply(leftResult, rightResult);
        }
    }

    static <T> T parallelReduce(ForkJoinPool pool,
            List<T> values, T identity,
            BinaryOperator<T> op, int threshold) {
        Objects.requireNonNull(pool, "pool");
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(identity, "identity");
        Objects.requireNonNull(op, "op");
        if (threshold < 1)
            throw new IllegalArgumentException(
                    "threshold must be >= 1");

        return pool.invoke(new ReduceTask<>(
                values, 0, values.size(),
                identity, op, threshold));
    }

    static <T> T sequentialFold(List<T> values,
            T identity, BinaryOperator<T> op) {
        T acc = identity;
        for (T value : values)
            acc = op.apply(acc, value);
        return acc;
    }

    record Mat2(long a, long b, long c, long d) {
        static Mat2 identity() {
            return new Mat2(1, 0, 0, 1);
        }

        static Mat2 multiply(Mat2 x, Mat2 y) {
            return new Mat2(
                    x.a * y.a + x.b * y.c,
                    x.a * y.b + x.b * y.d,
                    x.c * y.a + x.d * y.c,
                    x.c * y.b + x.d * y.d);
        }

        String pretty() {
            return "[" + a + "," + b
                    + ";" + c + "," + d + "]";
        }
    }

    record Summary(long count, BigInteger sum,
            long min, long max) {
        static Summary empty() {
            return new Summary(0, BigInteger.ZERO,
                    Long.MAX_VALUE, Long.MIN_VALUE);
        }

        static Summary of(long x) {
            return new Summary(
                    1, BigInteger.valueOf(x), x, x);
        }

        static Summary merge(Summary x, Summary y) {
            return new Summary(
                    x.count + y.count,
                    x.sum.add(y.sum),
                    Math.min(x.min, y.min),
                    Math.max(x.max, y.max));
        }

        String describe() {
            return "count=" + count
                    + " sum=" + sum
                    + " min="
                    + (count == 0 ? "empty"
                            : Long.toString(min))
                    + " max="
                    + (count == 0 ? "empty"
                            : Long.toString(max));
        }
    }

    static <T> void requireSame(T got, T expected,
            String label) {
        if (!Objects.equals(got, expected))
            throw new AssertionError(
                    label + ": expected=" + expected
                    + ", got=" + got);
    }

    static void randomizedChecks(ForkJoinPool pool) {
        Random random = new Random(5242026L);

        for (int test = 0; test < 500; test++) {
            int n = random.nextInt(65);
            int threshold = 1 + random.nextInt(8);

            List<BigInteger> numbers = new ArrayList<>();
            List<Summary> partial = new ArrayList<>();
            List<String> words = new ArrayList<>();

            BigInteger exactSum = BigInteger.ZERO;
            StringBuilder expectedText = new StringBuilder();
            long minimum = Long.MAX_VALUE;
            long maximum = Long.MIN_VALUE;

            for (int i = 0; i < n; i++) {
                int value = random.nextInt(201) - 100;
                numbers.add(BigInteger.valueOf(value));
                partial.add(Summary.of(value));

                String token = value + "|";
                words.add(token);
                expectedText.append(token);

                exactSum = exactSum.add(
                        BigInteger.valueOf(value));
                minimum = Math.min(minimum, value);
                maximum = Math.max(maximum, value);
            }

            requireSame(
                    parallelReduce(pool, numbers,
                            BigInteger.ZERO,
                            BigInteger::add, threshold),
                    exactSum, "BigInteger sum");

            requireSame(
                    parallelReduce(pool, words, "",
                            String::concat, threshold),
                    expectedText.toString(),
                    "Ordered concatenation");

            Summary expectedSummary = new Summary(
                    n, exactSum, minimum, maximum);
            requireSame(
                    parallelReduce(pool, partial,
                            Summary.empty(),
                            Summary::merge, threshold),
                    expectedSummary, "Statistics monoid");

            Mat2 upper = new Mat2(1, 1, 0, 1);
            Mat2 lower = new Mat2(1, 0, 1, 1);
            Mat2 diagonal = new Mat2(2, 0, 0, 1);
            List<Mat2> matrices = new ArrayList<>();
            Mat2 expectedMatrix = Mat2.identity();

            int count = random.nextInt(10);
            for (int i = 0; i < count; i++) {
                Mat2 item = switch (random.nextInt(3)) {
                    case 0 -> upper;
                    case 1 -> lower;
                    default -> diagonal;
                };
                matrices.add(item);
                expectedMatrix =
                        Mat2.multiply(expectedMatrix, item);
            }

            requireSame(
                    parallelReduce(pool, matrices,
                            Mat2.identity(),
                            Mat2::multiply, threshold),
                    expectedMatrix, "Ordered matrix product");
        }

        System.out.println(
                "randomProperties=PASS (500 cases)");
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(4);
        try {
            List<BigInteger> numbers = List.of(
                    BigInteger.valueOf(3),
                    BigInteger.valueOf(-2),
                    BigInteger.valueOf(7),
                    BigInteger.valueOf(4));

            BigInteger sequential = sequentialFold(
                    numbers, BigInteger.ZERO, BigInteger::add);
            BigInteger parallel = parallelReduce(
                    pool, numbers, BigInteger.ZERO,
                    BigInteger::add, 2);
            BigInteger stream = numbers.parallelStream()
                    .reduce(BigInteger.ZERO, BigInteger::add);

            System.out.println("input=[3, -2, 7, 4]");
            System.out.println("sum sequential=" + sequential
                    + " parallel=" + parallel
                    + " stream=" + stream);

            BigInteger product = parallelReduce(
                    pool,
                    List.of(BigInteger.valueOf(2),
                            BigInteger.valueOf(3),
                            BigInteger.valueOf(4)),
                    BigInteger.ONE, BigInteger::multiply, 2);
            System.out.println("product parallel=" + product);

            List<String> texts =
                    List.of("An", " ", "Binh", "!");
            String textSequential = sequentialFold(
                    texts, "", String::concat);
            String textParallel = parallelReduce(
                    pool, texts, "", String::concat, 2);
            System.out.println("text sequential="
                    + textSequential
                    + " parallel=" + textParallel);

            Mat2 a = new Mat2(1, 2, 0, 1);
            Mat2 b = new Mat2(1, 0, 3, 1);
            Mat2 ab = Mat2.multiply(a, b);
            Mat2 ba = Mat2.multiply(b, a);
            Mat2 aba = parallelReduce(
                    pool, List.of(a, b, a),
                    Mat2.identity(), Mat2::multiply, 1);
            System.out.println("matrix AB=" + ab.pretty()
                    + " BA=" + ba.pretty()
                    + " ABA=" + aba.pretty());

            List<Summary> mapped = List.of(
                    Summary.of(3), Summary.of(-2),
                    Summary.of(7), Summary.of(4));
            Summary summary = parallelReduce(
                    pool, mapped, Summary.empty(),
                    Summary::merge, 2);
            System.out.println("summary " + summary.describe());

            BigInteger emptySum = parallelReduce(
                    pool, List.<BigInteger>of(),
                    BigInteger.ZERO, BigInteger::add, 2);
            BigInteger emptyProduct = parallelReduce(
                    pool, List.<BigInteger>of(),
                    BigInteger.ONE, BigInteger::multiply, 2);
            String emptyText = parallelReduce(
                    pool, List.<String>of(),
                    "", String::concat, 2);
            Summary emptySummary = parallelReduce(
                    pool, List.<Summary>of(), Summary.empty(),
                    Summary::merge, 2);
            System.out.println("empty sum=" + emptySum
                    + " product=" + emptyProduct
                    + " text=\"" + emptyText + "\""
                    + " summary=" + emptySummary.describe());

            // Intentionally INVALID reduction operator.
            List<Long> subtract = List.of(20L, 5L, 2L, 1L);
            BinaryOperator<Long> subtraction = (x, y) -> x - y;
            long subSequential = sequentialFold(
                    subtract, 0L, subtraction);
            long subTree = parallelReduce(
                    pool, subtract, 0L, subtraction, 2);
            System.out.println("subtraction sequential="
                    + subSequential + " tree=" + subTree);

            // Double arithmetic is not truly associative.
            List<Double> decimals =
                    List.of(1e16, -1e16, 1.0);
            double doubleSequential = sequentialFold(
                    decimals, 0.0, Double::sum);
            double doubleTree = parallelReduce(
                    pool, decimals, 0.0, Double::sum, 1);
            System.out.println("floating sequential="
                    + doubleSequential + " tree=" + doubleTree);

            try {
                parallelReduce(pool, numbers,
                        BigInteger.ZERO, BigInteger::add, 0);
                throw new AssertionError(
                        "Expected bad threshold");
            } catch (IllegalArgumentException expected) {
                System.out.println("invalidThreshold=rejected");
            }

            randomizedChecks(pool);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 ParallelReductionDemo.java
java ParallelReductionDemo
~~~

### Expected Output

~~~text
input=[3, -2, 7, 4]
sum sequential=12 parallel=12 stream=12
product parallel=24
text sequential=An Binh! parallel=An Binh!
matrix AB=[7,2;3,1] BA=[1,2;3,7] ABA=[7,16;3,7]
summary count=4 sum=12 min=-2 max=7
empty sum=0 product=1 text="" summary=count=0 sum=0 min=empty max=empty
subtraction sequential=-28 tree=-22
floating sequential=1.0 tree=0.0
invalidThreshold=rejected
randomProperties=PASS (500 cases)
~~~

### Explaining the Output

**sum:** sequential fold, ForkJoin tree, and `parallelStream().reduce` all use exact `BigInteger` addition with identity 0, so all return 12.

**product:** uses `BigInteger.ONE` rather than `ZERO`, giving 2×3×4=24.

**text:** string concatenation is associative but non-commutative. Because the tree splits **contiguous segments** and combines left before right, the result stays `An Binh!`.

**matrix:** \(AB\ne BA\), yet \(ABA\) matches across parenthesizations. Running in parallel does not allow swapping A and B.

**summary:** count/sum/min/max combine as a monoid, returning `count=4, sum=12, min=−2, max=7`.

**empty:** identities remain valid for empty inputs. Min/max sentinels are not printed as meaningful statistics; `empty` is printed instead.

**subtraction:** an invalid monoid yields −28 for left fold versus −22 for the split tree. This is a **deliberate counterexample**, not a desired output of a valid reduction.

**floating:** re-parenthesizing alters `double` rounding, so left fold yields 1.0 while the balanced tree yields 0.0. Never assume `double` results match bit-for-bit across tree shapes.

**invalidThreshold:** threshold must be at least 1; the function rejects 0 before forking any tasks.

**randomProperties:** 500 seeded inputs of length 0..64 and threshold 1..8. Compares sums against exact sequential addition, concatenation against `StringBuilder`, summary against a direct loop, and matrices against ordered sequential multiplication. These properties catch implementation bugs, but **do not replace algebraic proofs for all inputs**.

## 17. Testing Associativity and Identity Properties

A parallel-reduce test suite should have **two layers**:

### 17.1. Testing Algebraic Laws

Over many triples in domain S:

\[
\operatorname{op}(\operatorname{op}(a,b),c)
=\operatorname{op}(a,\operatorname{op}(b,c)).
\]

Check identity:

\[
\operatorname{op}(e,a)=a,\quad
\operatorname{op}(a,e)=a.
\]

If either fails, **do not** assume changing the reduction tree preserves results.

Examples:

- `BigInteger` addition always holds mathematically.
- String concatenation satisfies associativity and empty-string identity, but not commutativity.
- Square matrix multiplication satisfies associativity and identity I, but not commutativity.
- Subtraction and division fail associativity.
- `double` addition is only "nearly associative" within rounding error in certain ranges, not bitwise equal in general.

**Finite testing cannot prove a law for infinitely many values**, yet a single counterexample suffices to disprove general correctness.

### 17.2. Testing Reduction Against an Independent Oracle

For short sequences and multiple thresholds:

1. Compute the expected result via a clear sequential procedure or independent exact formula.
2. Run the reduction tree with threshold=1, 2, 3, ... to vary tree shapes.
3. Test empty, single-element, odd-length, duplicate-filled, negative, and extreme values.
4. Check outputs and ensure the input is unmodified.
5. Guard against side effects or races in the operator by design (pure, immutable), not by tests alone.

If an API runs with multiple workers, repeat the same input to check **reproducibility**, distinguishing floating-point grouping differences from data races.

**Do not equate** "same result in many random runs" with "mathematically associative." Justify via algebraic laws and data-type specifications.

## 18. How Do Reduce, Map-Reduce, Scan, and Collect Differ?

### Reduce

Turns n elements into **one value**:

`[3,−2,7,4] → 12`.

### Map Then Reduce

Transforms each element into an intermediate value, then combines them:

`x → Summary(1,x,x,x)`, then reduce using `Summary.merge`.

This suits statistics, histograms, and many data-processing pipelines. The map step must be suitably independent to run across elements in parallel.

### Scan (Prefix Reduction)

Scan returns **all prefix results**, not just the final value:

`[3,−2,7,4] → [3,1,8,12]`

under addition with clearly defined exclusive/inclusive semantics. Parallel scan algorithms typically have multiple phases (upsweep/downsweep or variants) and manage output indices carefully; scan is **not** just a renamed reduce.

### Collect

Gathers elements into a mutable container such as a list, map, or frequency table. Java's `Collector` defines supplier, accumulator, and combiner. Never pass a single shared `ArrayList` into `Stream.reduce` and mutate it from workers.

### All-Reduce in Distributed Systems

All-reduce not only computes an aggregate but **distributes the result back to all participants**. Algebraically it still requires a suitable operator, plus network, synchronization, and node-failure handling. An intra-JVM tree reduce does not cover retry correctness in distributed deployments.

## 19. Designing a Correct Combining Operator from Problem Requirements

Before choosing `parallelStream` or `ForkJoinPool`, write down explicitly:

1. What is the **domain S** of segment results?
2. What is the **identity e**, and does it hold on both sides?
3. Is the **combine operator** genuinely associative?
4. Must **input order** be preserved?
5. If mapping inputs into S, can the map run independently?
6. Does the operation have **side effects** or mutate input objects?
7. How is the empty sequence handled?
8. Does the result require mathematical exactness or bounded approximation?
9. When running distributed or on GPU, might the engine permute elements?
10. Is combine cost constant or proportional to data size?

### Example: Mean and Variance

**Mean** should not be combined as `avg(avg(a),avg(b))` when group sizes differ. Use `(sum,count)` and divide at the end.

**Variance** also needs an associative summary state, such as maintaining `(count,sum,sumSquares)` when numeric range and stability permit, or using a weighted online merge like the Chan–Golub–LeVeque algorithm with appropriate rounding analysis. Never merge two variances by a simple unweighted average when group sizes or means differ.

### Example: Top-k

A segment state can be a list of the k largest items; the combiner keeps the top-k from the union of two lists. This can be made associative if **priority order and tie-breaking are defined consistently**, though combine costs O(k log k) or O(k) depending on implementation, not O(1).

### Example: Boolean

AND has identity `true`; OR has identity `false`; both are associative and commutative. In some programs, short-circuiting and side effects make "evaluate every operand in parallel" differ from sequential behavior even when the **final boolean value** matches. Value correctness alone does not preserve how many times side effects execute.

## 20. Common Mistakes

1. Calling subtraction associative just because it is a binary operator.
2. Using identity=0 for multiplication instead of identity=1.
3. Using an identity that fails on either the left or the right.
4. Forgetting to handle empty sequences.
5. Confusing associativity with commutativity.
6. Merging the right half before the left half during string concatenation.
7. Combining in task completion order when the operator is non-commutative.
8. Assuming `String::concat` is commutative.
9. Assuming matrix multiplication is commutative.
10. Computing averages by averaging two averages without weights.
11. Sharing mutable accumulator state across workers.
12. Mutating inputs inside `combine` without synchronization.
13. Putting side effects inside `combine` and being surprised when call counts or order change.
14. Inferring general associativity from a handful of successful test runs.
15. Using `double` addition and demanding bitwise equality with left fold.
16. Ignoring `NaN`, `Infinity`, and `±0` in floating-point reductions.
17. Using `long` for overflowing sums while claiming "exact mathematical sum."
18. Adding `Math.addExact` to a tree without analyzing intermediate overflows.
19. Using `parallelStream().forEach` and assuming it preserves encounter order.
20. Calling a single-output reduction a prefix scan.
21. Passing a shared mutable `ArrayList` identity to `Stream.reduce`.
22. Combining two accumulators that alias the same reference while assuming independence.
23. Making tasks too small so overhead exceeds useful work.
24. Creating too few tasks, underutilizing cores.
25. Measuring speedup without warm-up, skewing numbers with JIT/GC.
26. Measuring CPU alone while ignoring memory bandwidth, cache misses, and allocation.
27. Using O(length) string concatenation while assuming O(1) combine span.
28. Claiming parallel reduction lowers total work to O(log n).
29. Failing to re-verify merge order after changing schedulers.
30. Lacking an independent oracle for alternative groupings.
31. Skipping inputs of size 0, 1, 2, and odd lengths.
32. Assuming associativity prevents double-counting on retries in distributed systems.
33. Leaving the domain/type where the operator is associative undefined.
34. Blaming a floating-point grouping difference on a race condition.
35. Treating a single benchmark result as a universal speed guarantee across machines.
36. Omitting threshold, worker count, and accumulator type when comparing results.

## 21. Exercises with Solutions

**Exercise 1.** What does reduce do? **Answer:** combines a sequence of elements into one aggregated result.

**Exercise 2.** How does sequential fold differ from tree reduction? **Answer:** fold has a linear dependency chain; a tree computes halves independently and combines them.

**Exercise 3.** What is the associativity equation? **Answer:** `(a⊗b)⊗c=a⊗(b⊗c)`.

**Exercise 4.** What is the commutativity equation? **Answer:** `a⊗b=b⊗a`.

**Exercise 5.** Is commutativity needed to swap two elements' positions? **Answer:** yes, unless another property is proven to preserve the result.

**Exercise 6.** Splitting a sequence into two contiguous segments and merging left-before-right—is commutativity required? **Answer:** no; associativity and identity suffice for re-parenthesization.

**Exercise 7.** Identity for addition? **Answer:** 0.

**Exercise 8.** Identity for multiplication? **Answer:** 1.

**Exercise 9.** Identity for string concatenation? **Answer:** the empty string `""`.

**Exercise 10.** Identity for square matrix multiplication? **Answer:** the identity matrix I.

**Exercise 11.** What conditions define a monoid? **Answer:** closed domain, associative operator, and a two-sided identity.

**Exercise 12.** Sum reduction of `[]`? **Answer:** 0.

**Exercise 13.** Product reduction of `[]`? **Answer:** 1.

**Exercise 14.** Why must min of `[]` not be printed as a real value? **Answer:** there is no minimum element; the sentinel is purely a technical identity.

**Exercise 15.** Sum of `[3,−2,7,4]`? **Answer:** 12.

**Exercise 16.** Product of `[2,3,4]`? **Answer:** 24.

**Exercise 17.** Ordered concatenation reduction of `["An"," ","Binh","!"]`? **Answer:** `"An Binh!"`.

**Exercise 18.** Is string concatenation associative? **Answer:** yes, when order is preserved.

**Exercise 19.** Is string concatenation commutative? **Answer:** no.

**Exercise 20.** What is `(20−5)−2`? **Answer:** 13.

**Exercise 21.** What is `20−(5−2)`? **Answer:** 17.

**Exercise 22.** Left fold of subtraction from 0 on `[20,5,2,1]`? **Answer:** −28.

**Exercise 23.** Two-leaf tree `[20,5]` and `[2,1]` with bogus identity 0 and subtraction? **Answer:** −22, illustrating violated reduction preconditions.

**Exercise 24.** Proper way to parallelize an average? **Answer:** reduce `(sum,count)`, divide after merging, and check count>0.

**Exercise 25.** What is `avg(avg(1,3),9)`? **Answer:** 5.5, different from the true average of `[1,3,9]`, which is 13/3.

**Exercise 26.** Why does `1e16+(-1e16+1)` differ from left grouping? **Answer:** 1 is lost to `double` rounding in the inner addition.

**Exercise 27.** What does left fold of `double` `[1e16,−1e16,1.0]` typically give in Java? **Answer:** 1.0.

**Exercise 28.** What does the half-splitting tree in the demo give? **Answer:** 0.0.

**Exercise 29.** Why is `BigInteger::add` helpful here? **Answer:** integer sums do not overflow within `BigInteger`'s arbitrary precision, preserving mathematical associativity.

**Exercise 30.** Does `long` overflow make Java addition non-associative in bit patterns? **Answer:** no; addition modulo \(2^{64}\) stays associative, though it may fail the intended mathematical sum.

**Exercise 31.** For A=[[1,2],[0,1]] and B=[[1,0],[3,1]], what is AB? **Answer:** [[7,2],[3,1]].

**Exercise 32.** What is BA? **Answer:** [[1,2],[3,7]]; AB≠BA.

**Exercise 33.** What is ABA? **Answer:** [[7,16],[3,7]].

**Exercise 34.** Summary of `[3,−2,7,4]`? **Answer:** count 4, sum 12, min −2, max 7.

**Exercise 35.** What count does an empty Summary have? **Answer:** 0; sentinels for min/max must be distinguished from real data.

**Exercise 36.** For large n and O(1) combine, what is the work of balanced reduction? **Answer:** \(\Theta(n)\).

**Exercise 37.** Ideal span of tree reduction with leaf size 1? **Answer:** \(\Theta(\log n)\).

**Exercise 38.** Ideal span with leaf threshold t? **Answer:** O(t+log(n/t)) when n>t.

**Exercise 39.** Why might more tasks not run faster? **Answer:** fork/join, allocation, contention, and memory bandwidth overhead.

**Exercise 40.** How do `reduce` and `scan` differ? **Answer:** `reduce` produces one aggregate; `scan` returns all prefix aggregates.

**Exercise 41.** Does `parallelStream().forEach` guarantee encounter order? **Answer:** no.

**Exercise 42.** Should one shared mutable `ArrayList` identity be used in parallel reduce? **Answer:** no; aliasing, races, and identity violations can occur.

**Exercise 43.** Does associativity eliminate duplicate event counts on retries in distributed systems? **Answer:** no; idempotence, deduplication, or exactly-once mechanisms are required separately.

**Exercise 44.** Does testing 500 inputs prove an operator is associative for all values? **Answer:** no; you must prove the law or state the guaranteed domain.

## 22. Pre-Implementation Checklist for Parallel Reduction

1. Have you precisely defined the value domain S and combining operator?
2. Is the combining operator closed on S and genuinely associative?
3. Does identity e hold on **both the left and the right**?
4. Do empty and single-element sequences produce valid results?
5. Must **encounter order** of inputs be preserved?
6. If order is not preserved, is the operator commutative?
7. Do all tasks only read immutable input during execution?
8. Are accumulators and local results independent, with no shared mutable objects?
9. Is `combine` pure/thread-safe without unintended side effects?
10. Have averages been split into `(sum,count)` or an associative summary?
11. Are empty min/max handled without exposing bogus sentinels?
12. Are IEEE 754 `double`/`float` associativity limits understood?
13. Is there an explicit policy for `NaN`, `±∞`, and `±0`?
14. Can sums overflow the chosen integer type?
15. If exactness is required, is `BigInteger`/`BigDecimal` used or bounds proven?
16. Does the tree merge **left before right** when the operator is non-commutative?
17. Is threshold ≥1 and large enough to avoid excessive tiny tasks?
18. Have fork/join paths been checked against deadlocks or shared mutable references?
19. Is the implementation tested against an independent oracle across multiple thresholds?
20. Are empty, odd-length, negative, extreme, and adversarial-order inputs tested?
21. Are algebraic unit tests separated from performance benchmarks?
22. Are work, span, and practical overhead compared rather than just counting tasks?
23. If using Java Streams, are `reduce`/`collect` contracts obeyed?
24. If distributed, are node failures, retries, duplicates, and merge order addressed?
25. Is single-value reduction distinguished from multi-value prefix scan?
26. Is it documented when floating-point results are approximate?

**Conclusion:** parallel reduction can turn a linear dependency chain into a tree with \(O(\log n)\) span when combine is O(1) and leaves are bounded. Correctness under re-parenthesization requires **associativity**, plus a **two-sided identity** to handle empty branches. **Commutativity is needed only when element reordering is allowed**; merging left-before-right still allows string concatenation and matrix multiplication to be reduced in parallel. Subtraction, unweighted averages of averages, and rounding `double` addition are classic pitfalls. Design operators algebraically, isolate side effects, test against oracles, and benchmark in reality before claiming speedup.
