# Combining Two Sequences Positionally with `zip` and Mismatch Policies

When you have two related sequences, a common need is pairing elements at **the same position**: names and scores, product codes and quantities, x and y coordinates, or labels and sensor readings. This transformation is commonly called **zip**. Unlike `map`, which transforms elements of a single sequence, zip coordinates **two sequences together**, typically by index or iteration order.

The hard part is not writing a `for` loop. The real issue is **what should the application do when the two sequences have different lengths?** If zip stops at the shorter sequence, leftover data disappears. If it requires equal lengths, a mismatch is an input error. If it keeps all positions, unpaired positions must be explicitly represented using a missing-value type. Each policy fits a different problem and has distinct consequences for correctness, performance, and testing.

This lesson belongs to the **Collection Transformations** chapter of the **FUNCTIONAL_PROGRAMMING** module. Following functional programming thinking, we describe zip as a transformation from input data to output data, choose rules for missing data **explicitly**, keep combination pure when possible, use immutable data, and reason about ordering, side effects, lazy evaluation, and how zip rules participate in higher-order functions and composition.

**After this lesson, you can:**

- Explain positional zip accurately, distinguishing it from Cartesian products, `map`, keyed joins, and merging sorted sequences.
- Write and read zip functions in Java 17 using `List`, `Iterator`, and `IntStream`.
- Deliberately choose among three length-mismatch policies: **shortest/truncate**, **strict/exact**, and **pad/longest**.
- Model missing values with `Optional` or a sum type instead of mixing them with valid `null` values.
- Analyze index invariants, data integrity, transformation laws, and testable properties.
- Recognize risks from single-sided filtering, unstable sequence ordering, mutable sources, side effects, and concurrency.
- Know when a keyed join is required, when mismatched data must be rejected, and when zip is purely a display operation.

> **Core message:** Zip answers "**how does element `i` of sequence A pair with element `i` of sequence B?**" It does **not** answer "do these two records share the same identity?" When lengths differ, the policy must be part of the **business contract**, never an accidental consequence of a loop.

## 1. Defining Positional Zip

Given two finite sequences:

\[
A=[a_0,a_1,\ldots,a_{m-1}],
\qquad
B=[b_0,b_1,\ldots,b_{n-1}].
\]

Under the **truncate-to-shorter** policy, zip produces:

\[
\operatorname{zip}_{shortest}(A,B)
=[(a_i,b_i)\mid 0\le i<\min(m,n)].
\]

Example:

~~~text
A = ["An", "Bình", "Chi"]
B = [  8.5,   9.0,   7.5]

zip(A,B)
  = [("An",8.5), ("Bình",9.0), ("Chi",7.5)]
~~~

For two sequences of equal length, every element is paired exactly once. For sequences of unequal length:

~~~text
A = ["An", "Bình", "Chi", "Dũng"]
B = [  8.5,   9.0]

zipShortest(A,B)
  = [("An",8.5), ("Bình",9.0)]

"Chi" and "Dũng" do not appear in the output.
~~~

This policy is not wrong by itself; it is the contract of many `zip` functions in FP libraries. However, if `B` is a sequence of payment amounts, truncating the last two entries can be a serious bug due to silent data loss.

### What Zip Guarantees and Does Not Guarantee

- Preserves the **relative order** of pairs by position.
- Pairs elements at the same index **in the two given input sequences**.
- Does not swap positions to find "matching" or "nearby" values.
- Does not verify any business relationship between `a_i` and `b_i`.
- Does not dictate errors or leftover handling on its own; that is an API choice.

## 2. A Pair Is a Data Value

Java lacks a built-in generic two-element tuple like some FP languages, yet Java 17 has `record`:

~~~java
record Pair<A, B>(A first, B second) {}
~~~

Example:

~~~java
Pair<String, Integer> result =
        new Pair<>("An", 8);

System.out.println(result.first());  // An
System.out.println(result.second()); // 8
System.out.println(result); 
// Pair[first=An, second=8]
~~~

`record` gives pairs accessors, `equals`, `hashCode`, and `toString` based on field values. If `A` or `B` is mutable, the record only holds references and **does not automatically deep-copy**.

In domain code, a record with a **business name** is often clearer than `Pair`:

~~~java
record StudentScore(String studentId, int score) {}
~~~

You can zip into `Pair<String, Integer>` at the transformation layer and then convert to `StudentScore` after validation. Where the result has stable domain meaning, using `StudentScore` directly is often easier to read.

## 3. Zip Differs from `map`, `flatMap`, Cartesian Product, and Join

These operations all work on collections yet mean different things:

| Operation | Input | Meaning | Typical Size |
| --- | --- | --- | --- |
| `map(f,A)` | One sequence | Transform each element | Equal to `\|A\|` |
| `filter(p,A)` | One sequence | Keep elements passing predicate | At most `\|A\|` |
| `zipShortest(A,B)` | Two sequences | Pair elements at same index | `min(\|A\|,\|B\|)` |
| `zipStrict(A,B)` | Two sequences | Pair by position, require equal length | `\|A\|` or error |
| `zipLongest(A,B)` | Two sequences | Pair all positions, mark missing slots | `max(\|A\|,\|B\|)` |
| Cartesian product | Two sequences | All possible pairs | `\|A\| × \|B\|` |
| Keyed join | Two record sources | Pair by ID/key | Depends on keys, duplicates, join type |

Example:

~~~text
A = [1,2]
B = ["x","y","z"]

Zip shortest:
  [(1,"x"), (2,"y")]

Cartesian product:
  [(1,"x"), (1,"y"), (1,"z"),
   (2,"x"), (2,"y"), (2,"z")]

Keyed join:
  cannot be determined without keys/join rules.
~~~

**A common mistake:** thinking `zip` automatically matches records sharing the same `customerId`. It does not. If two sources are ordered differently, zip will **pair the wrong people**, even if both sources have the same length.

## 4. Length-Mismatch Policy Is a Domain Decision

Document the choice before writing code:

| Policy | Meaning | When to Use | Risk |
| --- | --- | --- | --- |
| **Shortest / truncate** | Stop when either ends | UI display, intentional prefixing, parallel streams where only common part matters | Leftover data silently lost |
| **Strict / exact** | Reject if counts differ | Corresponding monetary values, mathematical model inputs, row-wise integrity | Requires error handling and data-repair flow |
| **Pad / longest** | Keep all positions up to longer side | Comparisons, diffs, input forms with missing entries, data-quality metrics | Must distinguish "missing" from valid values |
| **Pad with default** | Fill missing slots with fixed value | Problems with a clearly defined neutral value | Easily masks errors if using `0`, empty, or dummy strings |
| **Keyed join** | Not positional | Independent data sources sharing an ID | Must handle duplicate IDs, unmatched records, ordering |

For example, two columns `productIds` and `quantities` building a purchase order: if lengths mismatch, silently dropping products may be unacceptable; **strict** usually fits better. Conversely, a line-by-line log diff tool may want **pad** to display lines present on only one side.

There is no "one right zip policy for every situation." APIs should use clear names or explicit policy parameters rather than hiding the choice behind an undescriptive `zip` name.

## 5. Zip Shortest Using a Java 17 Loop

An explicit implementation:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record Pair<A, B>(A first, B second) {}

static <A, B> List<Pair<A, B>> zipShortest(
        List<? extends A> left,
        List<? extends B> right
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");

    int count = Math.min(left.size(), right.size());
    List<Pair<A, B>> pairs = new ArrayList<>(count);

    for (int i = 0; i < count; i++) {
        pairs.add(new Pair<>(
                left.get(i),
                right.get(i)
        ));
    }

    return List.copyOf(pairs);
}
~~~

Example:

~~~java
List<String> names = List.of("An", "Bình", "Chi");
List<Integer> scores = List.of(8, 9);

System.out.println(zipShortest(names, scores));
// [Pair[first=An, second=8],
//  Pair[first=Bình, second=9]]
~~~

The function returns a `List` **unmodifiable through the `List.copyOf` API**. However, `Pair` and the `List` only hold references to `A`/`B` elements; if elements are mutable objects, callers can still mutate them via another alias.

One consideration: `left.get(i)` and `right.get(i)` are typically `O(1)` on `ArrayList`, yet can be `O(i)` on linked-list structures. Index loops on non-random-access lists can degrade to `O(n²)`. Later sections use `Iterator` for linear traversal across visited elements.

## 6. Loop Invariant of Zip Shortest

Let `k = min(left.size(), right.size())`. Invariant at the **start of iteration `i`**:

\[
0\le i\le k
\]

and:

\[
pairs=[(left[0],right[0]),\ldots,
       (left[i-1],right[i-1])].
\]

Three proof steps:

1. **Initialization:** `i = 0`, `pairs = []`, matching the empty prefix.
2. **Maintenance:** When `i < k`, appends `(left[i], right[i])`. The result list now matches the prefix of length `i + 1`.
3. **Termination:** When `i = k`, the result holds all `k` positional pairs; no element at index greater than `k - 1` is inspected.

The termination measure is `k - i`, decreasing by 1 each step. This argument holds **when the sources do not change order, contents, or size during traversal**. If two mutable collections are modified concurrently by another thread, invariants written over initial inputs no longer hold.

**Postcondition specification:**

\[
|\operatorname{zipShortest}(A,B)|=\min(|A|,|B|)
\]

and:

\[
\forall i<\min(|A|,|B|),\
\operatorname{zipShortest}(A,B)[i]=(A[i],B[i]).
\]

These are two key properties for building tests.

## 7. Zip Strict: Rejecting Instead of Losing Data

The strict variant requires inputs to have **equal element counts**. Otherwise, it fails before returning a pair list:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

static <A, B> List<Pair<A, B>> zipStrict(
        List<? extends A> left,
        List<? extends B> right
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");

    if (left.size() != right.size()) {
        throw new IllegalArgumentException(
                "Length mismatch: left="
                        + left.size()
                        + ", right=" + right.size()
        );
    }

    List<Pair<A, B>> result =
            new ArrayList<>(left.size());

    for (int i = 0; i < left.size(); i++) {
        result.add(new Pair<>(left.get(i), right.get(i)));
    }

    return List.copyOf(result);
}
~~~

~~~java
List<String> products = List.of("A", "B", "C");
List<Integer> quantities = List.of(2, 3);

try {
    zipStrict(products, quantities);
    throw new AssertionError(
            "Must reject unequal lengths");
} catch (IllegalArgumentException expected) {
    System.out.println(expected.getMessage());
}
~~~

`zipStrict` prevents silent "partial success." Yet **two equal-length sequences can still be misaligned**; strict checks length only, not identity correspondence.

### Where Does the Error Contract Live?

There are two common options:

- Throw an exception when length mismatch is a **precondition violation** or programming bug.
- Return `Result<List<Pair<A, B>>, LengthMismatch>` when user/file/external inputs may mismatch in length as an **expected failure**.

Do not catch exceptions and silently "fall back" to shortest, because that turns an integrity failure into silent data loss.

## 8. Zip Longest: Keeping Every Position and Representing Missing Slots

The *longest* variant returns `max(m, n)` pairs; slots without a partner are marked:

~~~text
A = ["An", "Bình", "Chi"]
B = [8, 9]

zipLongest(A,B):

  (Present("An"),   Present(8))
  (Present("Bình"), Present(9))
  (Present("Chi"),  Missing)
~~~

In Java, if **real elements are non-null**, `Optional<T>` can represent presence/absence:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

static <A, B>
List<Pair<Optional<A>, Optional<B>>> zipLongest(
        List<? extends A> left,
        List<? extends B> right
) {
    int count = Math.max(left.size(), right.size());

    List<Pair<Optional<A>, Optional<B>>> result =
            new ArrayList<>(count);

    for (int i = 0; i < count; i++) {
        Optional<A> a = i < left.size()
                ? Optional.of(left.get(i))
                : Optional.empty();

        Optional<B> b = i < right.size()
                ? Optional.of(right.get(i))
                : Optional.empty();

        result.add(new Pair<>(a, b));
    }

    return List.copyOf(result);
}
~~~

Note: this helper requires non-null `left`, `right`, and **non-null present elements**; `Optional.of` rejects `null`. The complete practice demo includes more consistent checks and snapshots.

### Why Not Simply Pad with `null`?

If both "no element at index `i`" and "element at `i` whose value is `null`" are represented as `null`, critical information is lost. `Optional.empty()` represents missing slots only when the contract forbids `null` in real data. If `null` is a **valid element value**, use a type like `Present<T>` / `Missing` separating the two cases rather than `Optional.ofNullable`, which conflates them.

## 9. Comparing Outputs of All Three Policies on the Same Input

Consider:

~~~text
left  = [L0, L1, L2]
right = [R0]

shortest:
  [(L0,R0)]

strict:
  ERROR: length 3 != 1

longest:
  [(Some(L0),Some(R0)),
   (Some(L1),None),
   (Some(L2),None)]
~~~

Quick comparison table:

| Input | Shortest | Strict | Longest |
| --- | --- | --- | --- |
| `[]` and `[]` | `[]` | `[]` | `[]` |
| `[A]` and `[1]` | `[(A,1)]` | `[(A,1)]` | `[(Some(A),Some(1))]` |
| `[A,B]` and `[1]` | `[(A,1)]` | Error | Adds `(Some(B),None)` |
| `[]` and `[1,2]` | `[]` | Error | Two pairs `(None,Some(...))` |
| `[A]` and `[]` | `[]` | Error | `(Some(A),None)` |
| `[A,B]` and `[1,2,3]` | Two pairs | Error | Three pairs, left missing at index 2 |

When both sequences are empty, all three policies return an empty sequence; there is no reason to throw merely for empty data—unless the business domain requires **non-empty lists**, which is a separate validation rule.

## 10. Padding with Defaults: Only When Domain-Meaningful

Another option is supplying a default value for missing positions:

~~~text
sales    = [10, 20, 30]
returns  = [ 1,  2]
defaults = 0 for missing returns

combined = [(10,1), (20,2), (30,0)]
~~~

This can make sense if the `returns` source **explicitly defines** "no record at that slot means 0 returns." However, if data is missing because a system has not entered it yet, substituting `0` turns "unknown" into "known to be zero."

A general API accepting two pad values:

~~~java
static <A, B> List<Pair<A, B>> zipWithDefaults(
        List<? extends A> left,
        List<? extends B> right,
        A leftDefault,
        B rightDefault
) {
    int count = Math.max(left.size(), right.size());

    List<Pair<A, B>> result =
            new java.util.ArrayList<>(count);

    for (int i = 0; i < count; i++) {
        A a = i < left.size()
                ? left.get(i)
                : leftDefault;
        B b = i < right.size()
                ? right.get(i)
                : rightDefault;
        result.add(new Pair<>(a, b));
    }

    return List.copyOf(result);
}
~~~

**Caution:** this API mixes real values with padded values, so **you can no longer distinguish** what came from the source. For legal/financial data, keep `Optional` or a sum type inside the pipeline, converting to defaults only at the exact point where business rules confirm it.

## 11. Zip with a Combining Function: `zipWith`

If the goal is not storing a `Pair` but producing a new value from two elements at the same position, accept a higher-order `BiFunction`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;

static <A, B, R> List<R> zipWithShortest(
        List<? extends A> left,
        List<? extends B> right,
        BiFunction<? super A, ? super B, ? extends R> combine
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    Objects.requireNonNull(combine, "combine");

    int count = Math.min(left.size(), right.size());
    List<R> result = new ArrayList<>(count);

    for (int i = 0; i < count; i++) {
        R value = combine.apply(left.get(i), right.get(i));
        result.add(Objects.requireNonNull(value));
    }

    return List.copyOf(result);
}
~~~

Example adding two sequences positionally:

~~~java
List<Integer> a = List.of(1, 2, 3);
List<Integer> b = List.of(10, 20, 30);

List<Integer> totals =
        zipWithShortest(a, b, Integer::sum);

System.out.println(totals); // [11, 22, 33]
~~~

Example mapping to a domain type:

~~~java
record Score(String studentId, int value) {}

List<Score> scores = zipWithShortest(
        List.of("S-01", "S-02"),
        List.of(8, 9),
        Score::new
);
~~~

Here **the combining function is passed as data**, in the spirit of higher-order functions: the positional traversal algorithm does not need to know the domain meaning of each pair.

**Null contract:** the version above rejects `null` results with `Objects.requireNonNull` and returns `List.copyOf`. If the domain permits null results, choose an explicit representation (such as `Optional<R>`, a sum type, or a mutable `List` with a documented contract), instead of implicitly allowing `null` and failing downstream.

### Side Effects of `combine`

If `combine` is pure, the same two stable sequences yield the same output. If `combine` logs, increments counters, sends requests, or mutates `left`/`right`, behavior also depends on **call order, state, and errors**. Do not call `zipWith` pure just because it accepts a `BiFunction`.

## 12. Zipping with `Iterator`: Fitting Lists Without Random Access

`List.get(i)` is not always `O(1)`. Using `Iterator` avoids repeated positional scans on `LinkedList`:

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

static <A, B> List<Pair<A, B>> zipWithIterators(
        List<? extends A> left,
        List<? extends B> right
) {
    Objects.requireNonNull(left);
    Objects.requireNonNull(right);

    Iterator<? extends A> a = left.iterator();
    Iterator<? extends B> b = right.iterator();
    List<Pair<A, B>> result = new ArrayList<>();

    while (a.hasNext() && b.hasNext()) {
        result.add(new Pair<>(a.next(), b.next()));
    }

    return List.copyOf(result);
}
~~~

Advantages:

- Reads only needed elements in iterator order.
- Requires no random access.
- Similar logic applies to an `Iterable<A>` whose size is unknown upfront.
- Preserves **shortest** semantics naturally: stops when **either iterator finishes**.

Assuming `next()` is `O(1)` and `hasNext()` is cheap, zipping `k = min(m, n)` elements takes `O(k)` time plus `O(k)` result space. For `LinkedList` or sequentially traversed sources, this is far easier to reason about cost-wise than a `get(i)` loop.

**Trade-off:** `Iterator` does not create a snapshot. If a mutable collection is modified during iteration, behavior may become inconsistent or throw `ConcurrentModificationException`; weakly consistent iterators have different semantics. Do not rely on fail-fast exceptions as a synchronization mechanism.

### What About Strict Mode with Unsized Iterators?

For two sources without a known `size()`, you can iterate in lockstep until one runs out, then **verify the other is also exhausted**. If not, fail. However, by the time a mismatch is detected, part of the source has already been consumed and cannot be "put back." With side-effecting sources, strict checking itself can cause side effects.

Therefore, when **all-or-nothing without consuming sources before validation** is required, buffer/snapshot the data first or use a source protocol supporting transactions/peek/rollback, rather than assuming every `Iterator` can be peeked for free.

## 13. Zipping Lists with `IntStream.range`

Java 17 has no built-in `Stream.zip` method in `java.util.stream.Stream`. For two `List`s supporting random access, `IntStream.range` can generate indices:

~~~java
import java.util.List;
import java.util.stream.IntStream;

static <A, B> List<Pair<A, B>> zipViaRange(
        List<? extends A> left,
        List<? extends B> right
) {
    int bound = Math.min(left.size(), right.size());

    return IntStream.range(0, bound)
            .mapToObj(i -> new Pair<>(
                    left.get(i), right.get(i)))
            .toList();
}
~~~

Its advantage is expressing the index definition directly:

\[
i=0,1,\ldots,\min(m,n)-1.
\]

Java 16+'s `Stream.toList()` returns an **unmodifiable** `List`, yet does not guarantee deep immutability of elements. `IntStream.range` produces indices only when the pipeline is consumed; the entire transformation completes when the terminal `toList()` runs.

**Performance warning:** on `LinkedList`, `get(i)` traverses nodes repeatedly, making this worse than iterators. With `ArrayList`/random-access `List`s it is usually reasonable; do not choose it merely because `Stream` syntax looks "functional."

**Mutable-source warning:** the index lambda reads contents when the pipeline executes. If a `List` is modified concurrently, results lack snapshot atomicity. `bound` is captured upfront, yet sizes and values inside the `List` can still change afterward.

## 14. Java Streams Are Single-Use Sources: Do Not Assume Built-In `zip`

For raw `Stream<T>`, Java 17 **does not provide `stream1.zip(stream2)` directly**. Writing a `Stream<Pair<A, B>>` from two iterators sounds simple, yet requires handling many concerns:

- **Consumption:** a `Stream` can be consumed by at most one pipeline/terminal operation.
- **Laziness:** when are `hasNext`/`next` called, and can they have side effects?
- **Length policy:** shortest stops automatically; strict can detect mismatches **late**, after consuming data.
- **Resource ownership:** do either or both `Stream`s need `close()`? Who closes them and when?
- **Parallelism:** two `Spliterator`s can split independently, breaking positional pairing if handled carelessly.
- **Ordering:** do both sources actually have encounter order?
- **Short-circuiting:** if downstream only takes 10 pairs, do not eagerly drain both entire sources unless the contract requires it.

A safe illustrative approach for **two small finite sources** is materializing into `List`s **once**, then zipping those `List`s:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<String> namesStream =
        Stream.of("An", "Bình", "Chi");

Stream<Integer> gradesStream =
        Stream.of(8, 9, 10);

List<String> names = namesStream.toList();
List<Integer> grades = gradesStream.toList();

List<Pair<String, Integer>> result =
        zipStrict(names, grades);
~~~

This is **eager materialization**, not lazy zip. It allocates memory for both sequences, and `toList()` does not automatically close I/O resources like `Files.lines` without proper closing protocols.

For file/DB/network streams, manage resources at boundaries with `try-with-resources`, and decide explicitly whether holding all data in memory is acceptable or a tested lazy zip with proper lifecycle handling is required.

## 15. Lazy Zip on `Iterable`: Specify the Source Policy Clearly

A basic lazy version can return `Iterable<Pair<A, B>>`, creating iterators when traversal begins:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

static <A, B> Iterable<Pair<A, B>> lazyZipShortest(
        Iterable<? extends A> left,
        Iterable<? extends B> right
) {
    Objects.requireNonNull(left);
    Objects.requireNonNull(right);

    return () -> new Iterator<Pair<A, B>>() {
        final Iterator<? extends A> a = left.iterator();
        final Iterator<? extends B> b = right.iterator();

        @Override
        public boolean hasNext() {
            return a.hasNext() && b.hasNext();
        }

        @Override
        public Pair<A, B> next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            return new Pair<>(a.next(), b.next());
        }
    };
}
~~~

Example:

~~~java
Iterable<Pair<String, Integer>> zipped =
        lazyZipShortest(
                List.of("A", "B", "C"),
                List.of(1, 2)
        );

for (Pair<String, Integer> pair : zipped) {
    System.out.println(pair);
}
// (A,1) and (B,2) per record's toString format.
~~~

**Limitations you must understand:**

- `lazyZipShortest` takes no snapshot, so mutable data changing **before traversal** affects results.
- Each `iterator()` call opens two fresh iterators. That makes sense for truly re-iterable `Iterable`s, yet can be invalid for one-shot sources.
- `hasNext` is called on `left` then `right`; for side-effecting iterators, querying availability itself can affect behavior.
- This `Iterator` **owns no resource-closing contract**. It fits demonstrating on `List`s and non-closable sources, not production I/O streaming libraries.
- If the second source's `Iterator.next()` throws after the first already consumed an element, there is no rollback; lazy zip does not make reading a pair atomic.
- Not equivalent to a proper parallel `Spliterator`; positional zip requires compatible splitting strategies to run in parallel.

For production-grade lazy zip, use a library with **explicit iteration/stream/resource contracts** or build a thoroughly tested abstraction tailored to the exact source kind.

## 16. Strict Result Instead of Exceptions: Modeling `LengthMismatch`

When length mismatch is an expected business outcome, an ADT models **success or mismatch** explicitly:

~~~java
sealed interface StrictZipResult<A, B>
        permits ZipMatched, ZipLengthMismatch {}

record ZipMatched<A, B>(
        List<Pair<A, B>> pairs
) implements StrictZipResult<A, B> {
    ZipMatched {
        pairs = List.copyOf(pairs);
    }
}

record ZipLengthMismatch<A, B>(
        int leftSize,
        int rightSize
) implements StrictZipResult<A, B> {
    ZipLengthMismatch {
        if (leftSize < 0 || rightSize < 0
                || leftSize == rightSize) {
            throw new IllegalArgumentException(
                    "Not a valid length mismatch");
        }
    }
}
~~~

A function returning this typed result:

~~~java
static <A, B> StrictZipResult<A, B> zipStrictResult(
        List<? extends A> left,
        List<? extends B> right
) {
    if (left.size() != right.size()) {
        return new ZipLengthMismatch<>(
                left.size(), right.size()
        );
    }
    return new ZipMatched<>(zipStrict(left, right));
}
~~~

Now the caller **must inspect the result branch** to access the pair list:

~~~java
StrictZipResult<String, Integer> outcome =
        zipStrictResult(
                List.of("A", "B"),
                List.of(10)
        );

if (outcome instanceof ZipMatched<?, ?> success) {
    System.out.println(success.pairs());
} else if (outcome instanceof ZipLengthMismatch<?, ?> mismatch) {
    System.out.println(
            "Mismatch: " + mismatch.leftSize()
                    + " / " + mismatch.rightSize());
}
~~~

In a real codebase, reuse the system's standard `Result`/`Validation` type instead of redefining an ADT per utility. This example highlights **error shape**: left and right lengths are structured facts, not an opaque `message` string hard to inspect programmatically.

### Result Design Principles

- **Success** holds the zipped list and no bogus error fields.
- **Failure** carries concrete data on both lengths.
- Callers do not rely on `null` to signal either branch.
- If sources can be mutated concurrently, `size()` calls at different moments can differ; this function still requires a snapshot or synchronization protocol for consistent conclusions.

## 17. Positional Zip Demands Meaningful Ordering

Two equal-length `List`s **do not automatically** pair correctly in business logic:

~~~text
orders:
  [Order(id=A), Order(id=B), Order(id=C)]

payments:
  [Payment(orderId=B), Payment(orderId=C), Payment(orderId=A)]
~~~

`zipStrict` will pair:

~~~text
A <-> B
B <-> C
C <-> A
~~~

Every pair is **index-correct**, yet **order-identity-wrong**.

For positional zip to be valid, preconditions typically include:

1. Both sequences were generated along the same index axis or via a correspondence-preserving process.
2. Encounter order of both sequences is well-defined and stable.
3. No **single-sided** filter/insert/delete shifted positions.
4. If sources are versioned, both belong to the matching snapshot/revision.
5. Where ID keys exist, positional alignment is verified or replaced with a keyed join.

**Zip does not sort or verify IDs.** When two independent sources share a key, join by key via a `Map`/database join or align data before zipping.

## 18. Filtering One Side Before Zipping Shifts Pairs

Suppose:

~~~text
names  = ["An", "Bình", "Chi"]
scores = [8, 5, 9]
~~~

To drop students scoring below 6, filtering only `scores` before zipping is wrong:

~~~java
List<Integer> passingScores = List.of(8, 5, 9)
        .stream()
        .filter(score -> score >= 6)
        .toList();

// [8,9] — if zipped with original names,
// "Bình" gets paired with "Chi"'s score of 9.
~~~

The right way is zip **first**, then filter on the **pairs**:

~~~java
List<Pair<String, Integer>> passing =
        zipStrict(
                List.of("An", "Bình", "Chi"),
                List.of(8, 5, 9)
        ).stream()
        .filter(pair -> pair.second() >= 6)
        .toList();

// [Pair[first=An, second=8],
//  Pair[first=Chi, second=9]]
~~~

The difference:

\[
\operatorname{filter}(p,\operatorname{zip}(A,B))
\]

is **not generally equivalent** to:

\[
\operatorname{zip}(A,\operatorname{filter}(p,B)).
\]

Filtering one side shifts **the positions of remaining elements**, whereas filtering after zipping preserves the bond between paired values. And when a condition depends on both name and score, filtering on `Pair` is the natural choice anyway.

## 19. Sorting One Side Before Zipping Also Changes Meaning

A similar mistake:

~~~java
List<String> names =
        List.of("Chi", "An", "Bình");

List<Integer> scores =
        List.of(9, 8, 7);

List<String> sortedNames = names.stream()
        .sorted()
        .toList();
~~~

`sortedNames` becomes `["An", "Bình", "Chi"]`, while `scores` stays in its old order. Zipping with `scores` pairs the wrong people.

To sort by name:

1. Build pairs or domain records first (after verifying alignment).
2. Sort **the entire record/pair as one unit**.

~~~java
List<Pair<String, Integer>> pairs =
        zipStrict(names, scores);

List<Pair<String, Integer>> sortedPairs =
        pairs.stream()
                .sorted(java.util.Comparator.comparing(
                        Pair<String, Integer>::first))
                .toList();
~~~

The invariant holds: after sorting, each score **stays attached to the right person**. We changed **the order of pairs**, not the pairing within each pair.

### `Map` Sources Do Not Provide Reliable Positional Order

Building two `List`s by iterating over **two separate `HashMap`s** gives no guarantee that their iteration orders align. Never rely on equal entry counts or test runs that happened to match.

Solution: iterate along a single fixed list of keys, or join by key. If ordering itself is a business fact, model it as a `List` with an explicit contract rather than guessing from a `HashMap`.

## 20. Zip Does Not Replace Keyed Joins by ID

When two sequences contain keyed records:

~~~java
record Order(String id, long amountCents) {}
record Payment(String orderId, String reference) {}
~~~

The proper approach is building a keyed lookup instead of pairing by index:

~~~java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Payment> paymentByOrderId =
        payments.stream().collect(
                Collectors.toMap(
                        Payment::orderId,
                        Function.identity()
                )
        );

List<Pair<Order, Payment>> matched =
        orders.stream()
                .filter(order ->
                        paymentByOrderId.containsKey(order.id()))
                .map(order -> new Pair<>(
                        order, paymentByOrderId.get(order.id())))
                .toList();
~~~

This example assumes **each `orderId` appears at most once** in `payments`; on duplicate keys, `Collectors.toMap` without a merge function throws an exception. That is a useful contract when duplicate payments are invalid, though production code needs explicit policies for unmatched records, duplicate IDs, source verification, and payment statuses.

**Core semantic distinction:** Zip returns `Pair(A[i], B[i])`. Join pairs records when **keys/relationships** match, regardless of position. Both can appear in data pipelines, yet they are never interchangeable when integrity depends on IDs.

## 21. When Should Both Sequences Be Snapshotted?

Suppose a caller passes two `ArrayList`s and modifies them after receiving the result:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> left =
        new ArrayList<>(List.of("A", "B"));
List<Integer> right =
        new ArrayList<>(List.of(1, 2));

List<Pair<String, Integer>> zipped =
        zipShortest(left, right);

left.clear();
right.set(0, 999);

// Because zip materialized Pairs from immutable String/Integer,
// zipped still reflects the created pairs.
System.out.println(zipped);
// [Pair[first=A, second=1], Pair[first=B, second=2]]
~~~

With `String` and `Integer` inputs, output pairs hold **immutable values**, so later structural edits to the sources leave already-created pairs unchanged. However, if elements are mutable:

~~~java
record MutableBox(java.util.List<String> values) {}

List<String> nested =
        new ArrayList<>(List.of("initial"));
MutableBox box = new MutableBox(nested);

List<Pair<MutableBox, Integer>> paired =
        zipShortest(List.of(box), List.of(1));

nested.add("changed");

System.out.println(
        paired.get(0).first().values()
); // [initial, changed]
~~~

Zip **does not deep-copy elements**. When results must be completely immutable snapshots, convert each item to a **value object** before or during combination.

### Snapshot Before Checking Strictness

A strict implementation might do:

~~~text
if (left.size() != right.size()) fail;
then iterate left and right;
~~~

If either source changes between the `size` check and traversal, the checked length equality **may no longer hold**. In snapshot-oriented APIs, copy both sources into isolated structures first and then check:

~~~java
List<String> leftSnapshot = List.copyOf(left);
List<Integer> rightSnapshot = List.copyOf(right);

if (leftSnapshot.size() != rightSnapshot.size()) {
    // mismatch on the two taken copies
}
~~~

Even so, two `List.copyOf` calls execute **sequentially**, not as an atomic transaction capturing **the exact same instant** across both sources. When both sources belong to one business version, capture the **same revision** at the data-loading layer, or use locking/version checks per contract.

## 22. Concurrency: Two Independent `List`s Do Not Form a Consistent Snapshot

In a multi-threaded system:

~~~text
Thread A: reads orders at revision=7
Thread B: updates orders and payments to revision=8
Thread A: reads payments at revision=8
Thread A: zips the two lists
~~~

Both lists can have the same length while holding data from **two different versions**. Even if copied into unmodifiable `List`s, that only keeps each list **stable after copying**, without guaranteeing they represent the same logical state.

A better design publishes **a single snapshot object** holding both sequences:

~~~java
import java.util.List;

record PairSourceSnapshot(
        long revision,
        List<String> names,
        List<Integer> scores
) {
    PairSourceSnapshot {
        names = List.copyOf(names);
        scores = List.copyOf(scores);
        if (names.size() != scores.size()) {
            throw new IllegalArgumentException(
                    "Sources have unequal lengths");
        }
    }
}
~~~

Once the snapshot is constructed from trusted/synchronized data, callers read both sides from **one value object**. Still, if the constructor is called with two `List`s being mutated concurrently, the constructor alone cannot prevent a race; the snapshot builder must ensure inputs stay stable while copying.

You can use an `AtomicReference<PairSourceSnapshot>` to **atomically swap one reference** to a new snapshot:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<PairSourceSnapshot> current =
        new AtomicReference<>(new PairSourceSnapshot(
                1L,
                List.of("A"),
                List.of(8)
        ));

PairSourceSnapshot observed = current.get();
// Both sequences and revision from the exact same snapshot.
~~~

Never publish `names` and `scores` via two separate `AtomicReference`s and expect every reader to observe the same revision. With databases, the counterpart is reading within a single transaction/snapshot isolation level or checking consistent version tags.

## 23. Nullable Elements: `Optional` Is Not Enough for Every Domain

`Optional.empty()` is often convenient to mean **no element on the left/right at index `i`**, yet `Optional.ofNullable(null)` also returns `Optional.empty()`. If `null` is a **real data value**, we lose the distinction:

~~~text
Case 1: source has no index i
Case 2: source has index i, with value null

Optional.ofNullable(...) turns both into empty.
~~~

In that case, use a **sum type expressing positional presence**:

~~~java
sealed interface Slot<T>
        permits Present, Missing {}

record Present<T>(T value) implements Slot<T> {}

// Missing carries no payload.
record Missing<T>() implements Slot<T> {}
~~~

Now the specification is clear:

- `new Missing<String>()`: the position genuinely does not exist in the source.
- `new Present<String>(null)`: the position exists and holds `null`, **if the domain permits `null`**.
- `new Present<String>("A")`: the position exists with value `"A"`.

In designs encouraging immutable, non-null domain data, it is usually simpler to **reject `null` upfront** and use `Optional<T>` for padding. Allow `Present(null)` only when **`null` carries explicit domain meaning**, not from missing validation rules.

### Why Not Use `0` to Represent Missing?

In quantities or monetary amounts, **`0` is often a valid value**. If `0` represents both "no record" and "record with value 0", downstream algorithms cannot distinguish the two after padding. That can corrupt reports, averages/ratios, and audits.

## 24. Complete Java 17 Program: `ZipPoliciesDemo`

The following program independently implements all three policies:

1. `shortest`: returns pairs until either side ends.
2. `strict`: returns a **typed result** `Matched` or `LengthMismatch`.
3. `longest`: returns all positions, using `Optional.empty()` for missing slots.

All three take **structural snapshots** of both sources before operating; real elements must be **non-null**. The demo uses immutable `String`/`Integer` to test caller source mutation after zipping without conflating structural snapshots with arbitrary deep object copying.

Save as **`ZipPoliciesDemo.java`**, run with JDK 17:

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class ZipPoliciesDemo {
    private ZipPoliciesDemo() {}

    record Pair<A, B>(A left, B right) {
        Pair {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    sealed interface StrictResult<A, B>
            permits Matched, LengthMismatch {}

    record Matched<A, B>(List<Pair<A, B>> pairs)
            implements StrictResult<A, B> {
        Matched {
            pairs = List.copyOf(pairs);
        }
    }

    record LengthMismatch<A, B>(
            int leftSize, int rightSize
    ) implements StrictResult<A, B> {
        LengthMismatch {
            if (leftSize < 0 || rightSize < 0
                    || leftSize == rightSize) {
                throw new IllegalArgumentException(
                        "Invalid mismatch lengths");
            }
        }
    }

    // Use only when both Lists are already non-null snapshots.
    private static <A, B> List<Pair<A, B>> zipStable(
            List<A> left,
            List<B> right
    ) {
        Iterator<A> a = left.iterator();
        Iterator<B> b = right.iterator();

        List<Pair<A, B>> output = new ArrayList<>();

        while (a.hasNext() && b.hasNext()) {
            output.add(new Pair<>(a.next(), b.next()));
        }
        return List.copyOf(output);
    }

    static <A, B> List<Pair<A, B>> shortest(
            List<? extends A> left,
            List<? extends B> right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");

        List<A> a = List.copyOf(left);
        List<B> b = List.copyOf(right);

        return zipStable(a, b);
    }

    static <A, B> StrictResult<A, B> strict(
            List<? extends A> left,
            List<? extends B> right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");

        List<A> a = List.copyOf(left);
        List<B> b = List.copyOf(right);

        if (a.size() != b.size()) {
            return new LengthMismatch<>(
                    a.size(), b.size()
            );
        }

        return new Matched<>(zipStable(a, b));
    }

    static <A, B>
    List<Pair<Optional<A>, Optional<B>>> longest(
            List<? extends A> left,
            List<? extends B> right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");

        List<A> a = List.copyOf(left);
        List<B> b = List.copyOf(right);

        int count = Math.max(a.size(), b.size());
        List<Pair<Optional<A>, Optional<B>>> output =
                new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            Optional<A> x = i < a.size()
                    ? Optional.of(a.get(i))
                    : Optional.empty();

            Optional<B> y = i < b.size()
                    ? Optional.of(b.get(i))
                    : Optional.empty();

            output.add(new Pair<>(x, y));
        }
        return List.copyOf(output);
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<String> sourceNames =
                new ArrayList<>(List.of("An", "Bình", "Chi"));

        List<Integer> sourceScores =
                new ArrayList<>(List.of(8, 9));

        List<Pair<String, Integer>> common =
                shortest(sourceNames, sourceScores);

        check(common.equals(List.of(
                new Pair<>("An", 8),
                new Pair<>("Bình", 9)
        )), "shortest must take exact two pairs");

        // Source snapshot: mutating structure after zip does not alter output.
        sourceNames.clear();
        sourceScores.set(0, 0);

        check(common.equals(List.of(
                new Pair<>("An", 8),
                new Pair<>("Bình", 9)
        )), "Output was affected by source mutation");

        StrictResult<String, Integer> mismatch = strict(
                List.of("A", "B"),
                List.of(10)
        );

        check(mismatch instanceof LengthMismatch<?, ?>,
                "Strict must report length mismatch");

        if (mismatch instanceof LengthMismatch<?, ?> err) {
            check(err.leftSize() == 2
                    && err.rightSize() == 1,
                    "Wrong mismatched lengths");
        }

        StrictResult<String, Integer> matched = strict(
                List.of("A", "B"),
                List.of(1, 2)
        );

        check(matched instanceof Matched<?, ?>,
                "Strict must succeed on equal lengths");

        if (matched instanceof Matched<?, ?> ok) {
            check(ok.pairs().equals(List.of(
                    new Pair<>("A", 1),
                    new Pair<>("B", 2)
            )), "Strict paired wrongly");
        }

        var padded = longest(
                List.of("A", "B", "C"),
                List.of(1)
        );

        check(padded.size() == 3,
                "Longest must have 3 positions");

        check(padded.equals(List.of(
                new Pair<>(
                        Optional.of("A"), Optional.of(1)),
                new Pair<>(
                        Optional.of("B"), Optional.empty()),
                new Pair<>(
                        Optional.of("C"), Optional.empty())
        )), "Longest must explicitly retain missing slots");

        check(shortest(
                List.<String>of(), List.<Integer>of()
        ).isEmpty(), "Two empty sequences");

        check(longest(
                List.<String>of(), List.of(1, 2)
        ).size() == 2, "Longest with one empty side");

        System.out.println(
                "PASS: shortest, strict, longest and snapshots");
    }
}
~~~

### Meaning of Each Result

| Operation | Result | Guarantees |
| --- | --- | --- |
| `shortest(names, scores)` | `List<Pair<String, Integer>>` | Common-prefix pairs; surplus dropped per contract |
| `strict(names, scores)` | `StrictResult<String, Integer>` | Either fully paired, or mismatch carrying counts |
| `longest(names, scores)` | `List<Pair<Optional<String>, Optional<Integer>>>` | No lost positions; missing marked explicitly |
| `List.copyOf(left/right)` | Two structural snapshots | Immune to source structural edits after copy completes |
| `Pair` | Typed two-sided data | Non-null fields and value equality |

**What the demo does not guarantee:** atomic snapshotting across **two** concurrently mutated collections; deep copying mutable elements; ID alignment; thread safety of external objects; meaningful source nulls; or whether pair counts are valid for business logic.

### A Limitation of Type-Level Design

`StrictResult<A, B>` cleanly separates **matched and mismatched branches**, yet by itself cannot ensure both sides share IDs or belong to the same revision. Constructors/factories also need full validation in critical domains. Types enforce only the **structure expressed in the type**, not other preconditions.

## 25. Traversal Order and Result Determinism

If both sequences have **fixed ordering** and the combiner is pure, zip is a deterministic transformation:

\[
\operatorname{zip}(A,B)
=\operatorname{zip}(A,B)
\]

over the same two inputs observed as values.

In practice, a `List` built from a database query **lacking `ORDER BY`** may not guarantee the intended order. A `Set` or `HashMap` lacks an ordering contract suitable for index alignment. Loading the same logical data twice can yield differently ordered sequences, causing zip to produce different pairs.

To ensure determinism:

- Establish a shared alignment axis at the source, such as one `orderIds` list.
- In SQL, use explicit `ORDER BY` when order matters—or better yet, join by key if that is the true relationship.
- Use version-consistent snapshots when both sides must match in time.
- Never depend on accidental iteration order of an implementation.
- Separate **pairing rules** from **data loading** so each can be tested independently.

Even when pair count matches expected row count, still verify that **each pair makes domain sense**. Index correctness does not guarantee identity correctness.

## 26. Zip with Index: Solving a Different Problem from Zipping Two Sequences

Sometimes each element must be paired with **its own index** (*zip with index*):

~~~java
import java.util.List;
import java.util.stream.IntStream;

record Indexed<T>(int index, T value) {}

static <T> List<Indexed<T>> withIndex(
        List<T> values
) {
    return IntStream.range(0, values.size())
            .mapToObj(i -> new Indexed<>(
                    i, values.get(i)
            ))
            .toList();
}
~~~

~~~java
List<Indexed<String>> rows =
        withIndex(List.of("A", "B", "C"));

// [Indexed[index=0, value=A],
//  Indexed[index=1, value=B],
//  Indexed[index=2, value=C]]
~~~

Here two independent sources are unnecessary. The second sequence is the index axis derived from `values` itself, so **counts and positions always stay aligned** as long as the source does not mutate during traversal.

For pagination numbering, display row numbers, or tagging row indices, `withIndex` is clearer than writing `IntStream.range` at every call site. However, it does not create a **stable business ID**: inserting or removing elements shifts indices; never use indices as persistent keys when data can reorder.

## 27. Zip and Immutable Structures: Where to Enforce Boundaries?

A pipeline can follow this pattern:

~~~text
Mutable sources
      |
      | validate + snapshot
      v
Stable List<A> / List<B>
      |
      | zip under explicit policy
      v
List<Pair<A,B>> or Result
      |
      | map/filter over whole pairs
      v
Immutable domain records
      |
      | pure computation
      v
Result
~~~

Copying the entire `List` at every step is unnecessary. Once inputs are immutable value collections with immutable elements, pure functions can share references safely; redundant copying wastes CPU and memory.

**Do not equate:**

- `Collections.unmodifiableList(source)` can be a **live view** over a mutable source.
- `List.copyOf(source)` produces an unmodifiable `List` structurally detached from a mutable source once copying finishes; elements may still be mutable.
- `record Pair<A, B>` provides accessors and field-based equality, yet does not freeze mutable fields.
- Zipping two independent snapshots does not guarantee they share the same business revision.
- Returning an unmodifiable `List` does not make **file reads, transactions, or authorization checks** pure.

Copy only mutable layers requiring protection under an **ownership contract**; for huge datasets, consider streaming while managing resources, ordering, and length semantics.

## 28. Complexity and Costs Beyond Pair Count

Let \(m=|A|\), \(n=|B|\), \(k=\min(m,n)\), \(M=\max(m,n)\).

| Approach | Typical Time | Output Memory | Notes |
| --- | --- | --- | --- |
| Zip shortest by index, random-access `List` | `O(k)` | `O(k)` | Excludes source snapshot cost |
| Zip shortest via linear `Iterator` | `O(k)` | `O(k)` | Depends on `hasNext`/`next` cost |
| Zip shortest after `List.copyOf` on both | `O(m+n+k)` | `O(m+n+k)` | Copies may be reused if sources already qualify |
| Zip strict after snapshot + traversal | `O(m+n)` | `O(m+n)` on success | Detects mismatch after copying |
| Zip longest after snapshot | `O(m+n+M)` | `O(m+n+M)` | Up to `M` pairs |
| Lazy `Iterable` zip | `O(k)` to consume `k` pairs | `O(1)` besides downstream results | Excludes data retained by sources |
| Index loop on `LinkedList` | Up to `O(k²)` | `O(k)` | `get(i)` traversal is costly |
| Keyed join via `Map` | Typically `O(m+n)` average | `O(m+n)` | Needs duplicate/missing policies; hash collisions vary |

Do not read Big-O formulas as exact byte allocations. On the JVM, `List.copyOf` may reuse an already-unmodifiable list, lambda/`Pair` allocations may be scalar-replaced by the JIT, and performance also depends on element types, cache locality, GC, iterators, and I/O sources. **Measure real workloads** before optimizing deeply.

If inputs are huge yet only the first 20 pairs are displayed, copying both entire `List`s into snapshots is wasteful; a lazy zip with an explicit resource contract fits better. If **strict all-or-nothing** is required over unsized sources, you must accept buffering/validation cost or source bounds; those goals can conflict.

## 29. Zip and `fold`/`reduce`: Combining Two Transformations

After zipping, we often want to **aggregate** rather than keep `Pair`s:

~~~java
import java.util.List;

List<Integer> quantities = List.of(2, 1, 3);
List<Long> unitPrices = List.of(10_000L, 5_000L, 8_000L);

List<Pair<Integer, Long>> lines =
        zipStrict(quantities, unitPrices);

long total = 0L;

for (Pair<Integer, Long> line : lines) {
    long amount = Math.multiplyExact(
            (long) line.first(),
            line.second()
    );
    total = Math.addExact(total, amount);
}

System.out.println(total); // 49_000
~~~

This problem **must use the strict policy** if every quantity must match exactly one unit price. Dropping a unit price and using shortest would silently undercount the total.

### Can You `zipWith` Then `reduce`?

~~~java
List<Long> amounts = zipWithShortest(
        quantities,
        unitPrices,
        (qty, price) -> Math.multiplyExact(
                (long) qty, price)
);

long total = amounts.stream()
        .reduce(0L, Math::addExact);
~~~

This snippet illustrates `zipWithShortest` using **shortest**, so it equals the strict sum only when we already **know both `List`s have equal length**. This shows why **policy contracts** are part of the computation, not just the arithmetic formula.

In real monetary applications, `long` and `Math.*Exact` are simplified models. Define currency, scale, overflow, rounding rules, and domain constraints explicitly.

## 30. Fundamental Laws of `zipShortest`

The laws below apply when `A` and `B` are **two finite, stable sequences** with value-based equality. Let:

\[
k=\min(|A|,|B|).
\]

### Size Law

\[
|\operatorname{zipShortest}(A,B)|=k.
\]

### Projection Laws Back to Both Sides

Define `firsts` as taking the first component of each pair, and `seconds` as taking the second:

\[
\operatorname{firsts}(\operatorname{zipShortest}(A,B))
=\operatorname{take}(k,A),
\]

\[
\operatorname{seconds}(\operatorname{zipShortest}(A,B))
=\operatorname{take}(k,B).
\]

This pinpoints **what is preserved**: two prefixes of equal length `k`, while surplus elements from the longer side **cannot be recovered from the shortest result**.

~~~java
List<Pair<String, Integer>> pairs =
        zipShortest(
                List.of("A", "B", "C"),
                List.of(1, 2)
        );

List<String> firsts = pairs.stream()
        .map(Pair::first)
        .toList();

List<Integer> seconds = pairs.stream()
        .map(Pair::second)
        .toList();

System.out.println(firsts);  // [A, B]
System.out.println(seconds); // [1, 2]
~~~

### Law with `take`

For `r >= 0`:

\[
\operatorname{take}(r,\operatorname{zipShortest}(A,B))
=
\operatorname{zipShortest}(
   \operatorname{take}(r,A),\operatorname{take}(r,B)).
\]

Taking at most `r` zipped pairs equals inspecting at most the first `r` elements of each sequence. Ensure `take` means "take at most `r`", not "throw when shorter than `r`."

### Empty Laws

\[
\operatorname{zipShortest}([],B)=[],
\]

\[
\operatorname{zipShortest}(A,[])=[].
\]

This law **does not transfer directly to longest**; with longest, an empty side still produces slots from the non-empty side paired with `Missing`.

## 31. `map` + `zip` Composition Law and a Counterexample with `reverse`

Suppose `f : A -> A'` and `g : B -> B'` are **pure** functions preserving order and count.

Then:

\[
\operatorname{zipShortest}(
    \operatorname{map}(f,A),
    \operatorname{map}(g,B)
)
=
\operatorname{map}(
    (a,b)\mapsto(f(a),g(b)),
    \operatorname{zipShortest}(A,B)
).
\]

Example:

~~~java
List<Integer> numbers = List.of(1, 2, 3);
List<String> letters = List.of("a", "b");

List<Pair<Integer, String>> leftSide =
        zipShortest(
                numbers.stream()
                        .map(x -> x * 10)
                        .toList(),
                letters.stream()
                        .map(String::toUpperCase)
                        .toList()
        );

List<Pair<Integer, String>> rightSide =
        zipShortest(numbers, letters)
                .stream()
                .map(p -> new Pair<>(
                        p.first() * 10,
                        p.second().toUpperCase()
                ))
                .toList();

// Both [(10,"A"), (20,"B")] under Pair equality.
System.out.println(leftSide.equals(rightSide)); // true
~~~

This is a useful **pipeline refactoring law**: with pure functions, mapping each side before zipping or mapping whole pairs after zipping produces equal values. However, callback execution order and whether surplus elements are mapped differ, so **if `f`/`g` have side effects or are very expensive**, the two forms are not equivalent in effects or cost.

### `reverse` Does Not Always Commute with `zipShortest`

For two sequences of **equal length**, reversing both before zipping matches reversing pairs after zipping:

\[
\operatorname{reverse}(\operatorname{zip}(A,B))
=
\operatorname{zip}(\operatorname{reverse}(A),\operatorname{reverse}(B)),
\quad |A|=|B|.
\]

When lengths differ, shortest **truncates to a prefix**, while `reverse` turns suffixes into prefixes. Example:

~~~text
A = [1,2,3]
B = ["x"]

reverse(zipShortest(A,B))
 = [(1,"x")]

zipShortest(reverse(A),reverse(B))
 = [(3,"x")]
~~~

Therefore, **never apply the `reverse` law unconditionally** to shortest zip. A small counterexample prevents faulty algebraic reasoning.

## 32. Structural Associativity Across Multiple Sequences

When combining three sequences, there are two ways to nest:

~~~text
zipShortest(zipShortest(A,B), C)
  -> Pair<Pair<A,B>,C>

zipShortest(A,zipShortest(B,C))
  -> Pair<A,Pair<B,C>>
~~~

The two results have **different shape types**. Yet under the reassociation mapping:

~~~text
((a,b),c) <-> (a,(b,c))
~~~

they contain the same positional triples **under shortest zip**, with length:

\[
\min(|A|,|B|,|C|).
\]

Example:

~~~text
A = [1,2,3]
B = ["x","y"]
C = [true,false,true]

left nested:
  [((1,"x"),true), ((2,"y"),false)]

right nested:
  [(1,("x",true)), (2,("y",false))]
~~~

This is **associativity up to reassociation/isomorphism**, not two Java `List`s of the same type directly comparable with `equals`.

### What If `strict` or `pad` Is Used?

- Under **strict**, each binary zip can fail/throw; to zip three sequences consistently, validate **all three lengths** before zipping so failure does not depend on grouping order.
- Under **longest**, missing positions must be tracked per side; deeply nested `Optional`s become hard to read. A `Triple<Optional<A>, Optional<B>, Optional<C>>` record can be clearer.
- If items align by ID, consider a keyed join across the three sources rather than zipping three independent `List`s.

**Takeaway:** transformations can obey useful algebraic laws, yet we must still account for **result types, length policies, and missing data**.

## 33. Property-Based Testing: Generating Varied Mismatched Lengths

To test `shortest`, `strict`, and `longest`, generators should produce:

- Two empty sequences.
- Two equal-length sequences.
- Left longer than right.
- Right longer than left.
- Single-element sequences.
- Sequences containing duplicates.
- Valid boundary elements such as `0` and negative integers.

Example using jqwik 1.x with JUnit Platform (configure the project dependency accordingly), assuming the test class resides in the **same package** as `ZipPoliciesDemo`:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.List;

class ZipPolicyProperties {
    @Provide
    Arbitrary<List<Integer>> smallInts() {
        return Arbitraries.integers()
                .between(-100, 100)
                .list()
                .ofMinSize(0)
                .ofMaxSize(50);
    }

    @Property(tries = 300)
    void shortestReturnsExactlyCommonPrefix(
            @ForAll("smallInts") List<Integer> left,
            @ForAll("smallInts") List<Integer> right
    ) {
        var pairs = ZipPoliciesDemo.shortest(left, right);
        int k = Math.min(left.size(), right.size());

        if (pairs.size() != k) {
            throw new AssertionError("Wrong pair count");
        }

        for (int i = 0; i < k; i++) {
            if (!pairs.get(i).left().equals(left.get(i))
                    || !pairs.get(i).right()
                            .equals(right.get(i))) {
                throw new AssertionError(
                        "Wrong pairing at index=" + i);
            }
        }
    }

    @Property(tries = 300)
    void strictMatchesOnlyEqualLengths(
            @ForAll("smallInts") List<Integer> left,
            @ForAll("smallInts") List<Integer> right
    ) {
        var result = ZipPoliciesDemo.strict(left, right);

        if (left.size() == right.size()) {
            if (!(result instanceof ZipPoliciesDemo.Matched<?, ?>)) {
                throw new AssertionError(
                        "Equal lengths yet strict did not match");
            }
        } else {
            if (!(result instanceof ZipPoliciesDemo.LengthMismatch<?, ?>)) {
                throw new AssertionError(
                        "Unequal lengths yet strict did not report error");
            }
        }
    }

    @Property(tries = 300)
    void longestNeverDropsExistingPositions(
            @ForAll("smallInts") List<Integer> left,
            @ForAll("smallInts") List<Integer> right
    ) {
        var pairs = ZipPoliciesDemo.longest(left, right);

        int m = left.size();
        int n = right.size();
        if (pairs.size() != Math.max(m, n)) {
            throw new AssertionError(
                    "Longest dropped positions");
        }

        for (int i = 0; i < pairs.size(); i++) {
            var pair = pairs.get(i);

            if (pair.left().isPresent() != (i < m)
                    || pair.right().isPresent() != (i < n)) {
                throw new AssertionError(
                        "Wrong presence at index=" + i);
            }

            if (i < m && !pair.left().orElseThrow()
                    .equals(left.get(i))) {
                throw new AssertionError(
                        "Wrong left value at index=" + i);
            }

            if (i < n && !pair.right().orElseThrow()
                    .equals(right.get(i))) {
                throw new AssertionError(
                        "Wrong right value at index=" + i);
            }
        }
    }
}
~~~

These properties verify **structure and positions**, not that both lists share business IDs. Nor do they test deep mutable aliasing or races during snapshotting; add separate tests when the domain requires them.

### Why Test Equal Lengths with Different Ordering?

A strict API can **pass** every count test while still pairing the wrong IDs. A domain integration test should construct two equal-length sequences with permuted order and verify that the alignment layer **rejects or joins by key** rather than zipping blindly.

## 34. Shrinking and Minimal Counterexamples for Zip

For a `shortest` policy bug, the smallest counterexample is often:

~~~text
left  = [A]
right = []

expected shortest = []
expected strict   = mismatch
expected longest  = [(Some(A),None)]
~~~

For an off-by-one loop bug, a single-pair input can suffice:

~~~text
left  = [A]
right = [1]

expected = [(A,1)]
~~~

For a **single-sided pre-zip filter** bug:

~~~text
names  = [An, Bình]
scores = [5, 9]

filter score >= 6
  -> [9]

zip(names, filteredScores)
  -> [(An,9)]  // wrong correspondence
~~~

When shrinking, preserve the **precondition under test**. If a property tests zipping two equal-length `List`s, the shrinker must not shrink one side to empty while leaving the other non-empty and claim a precondition failure. Likewise, when testing key ordering, retain keyed records so ordering bugs remain observable.

### An Important Regression Test Distinction

~~~java
List<Pair<String, Integer>> wrong =
        zipShortest(
                List.of("An", "Bình"),
                List.of(9)
        );

// This test does not prove score 9 belongs to An;
// it only proves the zip algorithm implemented
// positional pairing per policy.
~~~

To prove scores belong to the right students, write **tests for the ID-alignment layer**, not just tests for the `zipShortest` utility. Separating both test layers prevents expecting a generic utility to enforce relationships it was never given.

## 35. Handling Mismatches in Production Data

When two sources that ought to match diverge, the **failure handling decision** often matters more than the zip algorithm itself.

Operational options include:

- **Informative rejection:** report counts on each side, batch ID, revision, and source; avoid leaking sensitive data in logs.
- **Quarantine:** store the invalid batch for inspection rather than feeding incomplete pairs into financial calculations.
- **Snapshot retry:** if caused by transient desynchronization, re-read consistently by version/transaction with bounded retries and idempotency.
- **Re-align by key:** if the two sides simply differ in order, use trusted keys to join; handle duplicates and missing keys explicitly.
- **Pad with provenance:** in diff/reconciliation tools, keep markers indicating which side supplied each item so users can fix it.
- **Accept common prefix:** only when the business genuinely permits processing only the shared prefix, with metrics/logs for leftovers.

Do not write:

~~~text
try strictZip(...)
catch LengthMismatch:
    return shortestZip(...)
~~~

unless that is an **approved business contract**. Silent fallback turns an integrity failure into missing data, letting bugs linger and making them hard to reproduce.

### Idempotency and Re-Pairing Data

If zip is one step in a database-writing pipeline, determine:

- If pairing succeeds but commit fails, can the entire batch be retried safely?
- Could source data or versions change between retries?
- Does each pair have a stable ID or idempotency key?
- If only part of the result committed, how is recovery performed?
- Does a strict failure guarantee **zero side effects ran** before the mismatch was detected?

These belong to the **imperative shell/transaction** layer, not `List<Pair<A, B>>` itself. A pure functional core can take two snapshots, apply the explicit policy, and return a **plan or typed error**; the shell decides what to write and when.

## 36. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Zip pairs two records with matching IDs." | Zip pairs by position by default; it knows nothing about IDs. |
| "Two Lists of equal size guarantee valid pairs." | Size checks length only, not alignment. |
| "Zip and Cartesian product are the same." | Zip pairs matching indices; Cartesian product forms all pairs. |
| "`ZipShortest` never loses data." | It can silently drop surplus elements from the longer sequence. |
| "Strict is always safe." | It checks neither content, ordering, nor revision. |
| "Longest is always best." | It forces downstream to handle missing slots and increases data/cost. |
| "Padding with `0` equals `Optional.empty()`." | `0` can be a valid value, whereas `empty` means absent. |
| "`Optional.ofNullable` separates real `null` from missing." | Both become `empty`; use a sum type if `null` is valid data. |
| "`Pair` record is deeply immutable." | Fields can still hold references to mutable objects. |
| "`List.copyOf` snapshots two sources atomically." | Two separate copies do not guarantee the same revision. |
| "Unmodifiable list means the original source cannot change." | Views can stay live; mutable elements can still change. |
| "Index loops are always `O(n)`." | `get(i)` on `LinkedList` can be costly. |
| "Java 17 has standard `Stream.zip`." | `Stream.zip` is not in the standard Java 17 Stream API. |
| "Strict `Iterator` can roll back." | Iterators may already consume part of the source; needs a separate protocol. |
| "Lazy zip manages resource closing automatically." | `Iterable`/`Iterator` has no built-in I/O lifecycle. |
| "Parallel streams automatically zip positions correctly." | Splitting/ordering two sources requires specialized design. |
| "Filtering one side before zipping keeps correspondence." | Filtering shifts indices; zip first, then filter pairs. |
| "Sorting one side before zipping is harmless." | Sorting one side breaks original alignment. |
| "`HashMap`s with the same key count iterate in the same order." | No alignment guarantee; join by key instead. |
| "`ZipWith` is always pure." | The `combine` callback can have side effects. |
| "`reverse` and shortest zip always commute." | Unequal lengths make prefixes and suffixes differ. |
| "Testing pair count proves correctness." | Must test pair values and domain correspondence. |
| "Falling back from strict to shortest is always reasonable." | Can silently lose critical data. |
| "Every zip problem needs complex generics." | Sometimes a domain model or keyed lookup is clearer. |

## 37. Checklist for Designing a Reliable Zip

Before using zip in a pipeline, check:

1. **Do both sequences share a positional axis?** Does index `i` mean the same thing in both?
2. **Is there a shared ID key?** If yes, would a keyed join be the proper solution?
3. **Is encounter order guaranteed?** Never infer order from `HashMap`/`Set` or SQL lacking `ORDER BY`.
4. **Could one side be filtered or sorted before zipping?** If so, alignment can break.
5. **Which length policy is required?** Shortest, strict, longest, or domain default?
6. **On mismatch, what happens to surplus data?** Drop, fail, retain, retry, or quarantine?
7. **Is silent data loss acceptable?** For finance/payments the answer is usually "no."
8. **Can real data contain `null`?** Use `Optional` only when real `null`s are forbidden or handled separately.
9. **Does a default have a contract?** Do not turn "missing" into `0` if `0` is a valid value.
10. **Are sources mutable or immutable?** Must structural snapshots be taken before zipping?
11. **Are elements mutable?** `List.copyOf` does not deep-copy inner objects.
12. **Do both sources share the same revision?** Sequential copies are not an atomic snapshot.
13. **Are there side effects during iteration or combining?** Define ordering, errors, and rollback.
14. **Are there single-use sources or I/O resources?** Iterators/Streams may not be re-iterable or auto-closed.
15. **Is lazy or eager needed?** Eager checks strictness easily; lazy saves memory but surfaces errors late.
16. **Which `List` implementation is used?** Index loops on `LinkedList` can be `O(n²)`; iterators usually fit better.
17. **Is parallelism involved?** Never zip two parallel streams casually assuming index alignment.
18. **Are lengths known upfront?** Strict mode on unsized sources may require consuming/buffering.
19. **Have both-empty and one-empty cases been tested?**
20. **Have both left-longer and right-longer mismatches been tested?**
21. **Have duplicate values, `null`s, and boundary values been tested?**
22. **Have individual pair values been tested rather than size alone?**
23. **Are zip unit tests separated from domain ID-alignment integration tests?**
24. **Are typed errors/metadata returned when strict mode fails?**
25. **Are there safe metrics or logs for surplus/mismatches?**
26. **Should a domain value record replace `Pair` when the relationship needs a clear name?**
27. **Do `map`/`filter`/`fold` steps after zip preserve length and alignment contracts?**
28. **Do snapshot/materialization memory and GC costs fit the workload?**
29. **Are null, error, and mutation contracts clearly documented in the API?**
30. **Can you concisely state why this policy was chosen?** If not, revisit requirements.

## 38. Practice Exercises

Each exercise should answer three questions: **which length policy**, **which output type**, and **which edge cases to test**. For business data, clarify whether positional zip is truly valid or a keyed join is needed.

**Exercise 1 — Basic zip.** Given `A = [1, 2, 3]` and `B = ["x", "y", "z"]`, write the `zipShortest` result and pair count.

**Exercise 2 — Left longer.** With `A = [1, 2, 3]` and `B = ["x"]`, write results for shortest, strict, and longest. Which values are dropped in shortest?

**Exercise 3 — Right longer.** With `A = ["a"]` and `B = [10, 20]`, compute results under all three policies.

**Exercise 4 — Empty sequences.** Given `A = []`, `B = []`, what do the three policies return? What if `A = []`, `B = [1]`?

**Exercise 5 — `Pair`.** Write `record Pair<A, B>`. Why is a record holding a `MutableItem` not deeply immutable?

**Exercise 6 — `Iterator`.** Write `zipShortest` using two `Iterator`s and explain the loop termination condition. Why is it typically preferable to `get(i)` on `LinkedList`?

**Exercise 7 — `zipWith`.** Write `zipWithShortest` accepting `BiFunction<A, B, R>` and sum two number sequences positionally.

**Exercise 8 — Strict with `Result`.** Design `Matched(List<Pair<A, B>>)` vs. `LengthMismatch(leftSize, rightSize)`. Why is this better than returning `null` on failure?

**Exercise 9 — Pad with `Optional`.** Zip `["An", "Bình", "Chi"]` and `[8, 9]` using longest. In the output, what does the third pair mean?

**Exercise 10 — Valid `null`s.** Input sequences can legitimately contain `null` as a real value. Why is `Optional.ofNullable` insufficient to distinguish `null` from missing elements? Propose `Slot<T>`.

**Exercise 11 — Padding with `0`.** A revenue source has missing entries. Which business questions must be answered before filling with `0`?

**Exercise 12 — Filtering before vs. after.** Given names `[An, Bình, Chi]`, scores `[8, 5, 9]`, and threshold `6`, show why filtering only `scores` before zipping misaligns pairs. Write the right pipeline.

**Exercise 13 — One-sided sorting.** Two sequences are index-aligned. After sorting only `names`, what information is lost? Sort the `Pair` list instead of sorting one side.

**Exercise 14 — `HashMap` ordering.** Given two independent `HashMap`s with the same key set, why shouldn't you zip their `map.values()`? State a safe way to combine them.

**Exercise 15 — Zip is not join.** An `Order` `List` and a `Payment` `List` have equal lengths, yet payments are permuted. Choose `zipStrict` or join by `orderId`? Explain.

**Exercise 16 — Length and invariant.** Prove `size(zipShortest(A, B)) = min(size(A), size(B))` using a loop invariant.

**Exercise 17 — Prefix projection.** For sequences of lengths `m` and `n`, prove projecting first components of shortest zip returns `take(min(m, n), A)`.

**Exercise 18 — `map` and `zip`.** Write an example showing `map(f, A)` zipped with `map(g, B)` equals mapping pairs after zipping when `f`, `g` are pure.

**Exercise 19 — `reverse` does not commute.** Find a small counterexample showing `reverse(zipShortest(A, B))` differs from `zipShortest(reverse(A), reverse(B))`.

**Exercise 20 — Three sequences.** Shortest-zip three sequences of lengths `5, 3, 4`. How many triples result? Why is reshaping nested `Pair`s needed to compare the two groupings?

**Exercise 21 — Mutable `List`s.** Zip an `ArrayList` and mutate the source afterward. What stays stable, and what can still change if elements are mutable objects?

**Exercise 22 — Consistent snapshots.** Two equal-length `List`s were loaded at two different DB revisions. Why does copying both with `List.copyOf` still fail to prove they belong to the same snapshot?

**Exercise 23 — `Stream`.** Does Java 17 have standard `Stream.zip`? When is `IntStream.range` more appropriate than iterators?

**Exercise 24 — Lazy resources.** A lazy zip reads files via two `Iterator`s. If downstream takes only three pairs, who must close the files? Why is GC unreliable for this?

**Exercise 25 — Property tests.** Write properties generating arbitrary `List<Integer>` pairs and checking length, per-index pairing for shortest, and that strict succeeds if and only if lengths match.

**Exercise 26 — Input validation mini-project.** A system receives two columns `productIds` and `quantities`. Design a strict parser with indexed/length errors; once valid, map each pair into `OrderLine(ProductId, PositiveQuantity)`. State the risk if quantities are missing.

**Exercise 27 — Diff report.** Two versions of a configuration list differ in length. Design a longest output preserving missing slots while still distinguishing valid `null` from `missing`.

**Exercise 28 — Total amount.** Given `quantities = [2, 1, 3]`, `prices = [10000, 5000, 8000]`, compute the sum via strict zip then fold; state how overflow is handled.

**Exercise 29 — Optimization.** One source is a 1-million-element `LinkedList` and the other is a large iterator. Compare index-loop, iterator, and full `List` materialization costs.

**Exercise 30 — Final API contract.** Write API documentation for `zipStrict` and `zipLongest`: preconditions, outputs, missing-data representation, null handling, mutation, concurrency, and resource ownership.

### Reference Solutions

1. `[(1,"x"), (2,"y"), (3,"z")]`, three pairs.
2. Shortest gives only `[(1,"x")]`; strict reports mismatch `3/1`; longest adds two pairs with right missing. Values `2, 3` are lost in shortest.
3. Shortest `[("a", 10)]`; strict mismatch `1/2`; longest adds `(None, 20)`.
4. Two empty sequences yield `[]`; if one side has one element: shortest is empty, strict errors, longest has one position with one side missing.
5. `record` provides equality/accessors; references to mutable items can still be mutated via aliases.
6. `while (a.hasNext() && b.hasNext())`; iterators traverse each element once, whereas `LinkedList.get(i)` scans nodes repeatedly.
7. `(a, b) -> a + b`; output length equals the common prefix, and `combine` should be pure if value laws are desired.
8. Sum types force callers to handle branches; `null` conveys neither reason nor both lengths.
9. The third pair has name `Chi` with **no score at that slot**, and must not default to `0`.
10. `Optional.ofNullable(null)` yields empty; create `Present(value)`/`Missing` when `null` is valid.
11. Does missing truly mean zero or unrecorded? Are source-data audits required?
12. Filtering scores to `[8, 9]` then zipping with original names gives `9` to `Bình`; instead run `zipStrict` first, then filter `Pair`s by score.
13. Name–score pairing is lost; sort whole records/pairs instead.
14. `HashMap` offers no iteration-alignment guarantee; use shared keys to look up/join or sort along a common key axis.
15. Join by `orderId`; strict checks size only, not identity.
16. After `i` iterations, `i` pairs are built for prefix `i`; stops at `min(m, n)`.
17. Each pair `i` uses `A[i]` for `i < k`; projecting returns prefix `A` of length `k`.
18. E.g., `f(x) = x * 10`, `g(s) = s.toUpperCase()`; map-before and map-after equal by value when pure.
19. `A = [1, 2]`, `B = ["x"]`: reversing zip gives `[(1,"x")]`, zipping reversed inputs gives `[(2,"x")]`.
20. `min(5, 3, 4) = 3` triples; `Pair<Pair<A, B>, C>` and `Pair<A, Pair<B, C>>` require reassociation.
21. Materialized pairs keep `String`/`Integer` structure/values; mutable elements can still change contents.
22. Two independent copies need not share a revision; use transactional snapshots or publish one consistent value snapshot.
23. Java 17 lacks standard `Stream.zip`; `IntStream.range` fits random-access `List`s, while `Iterator` fits sequential sources.
24. The resource owner must close via explicit protocols, typically `try-with-resources`; GC is not a reliable closing mechanism.
25. Generate both equal and unequal lengths; check every index, not just size; verify strict branches by length.
26. Strict rejects missing quantities; construct `OrderLine` only after `ProductId`/`PositiveQuantity` validation.
27. `Slot` distinguishes `Present(null)` from `Missing` when `null` is a real value while preserving the index axis.
28. `2*10000 + 1*5000 + 3*8000 = 49000`; use `Math.multiplyExact`/`addExact` or an appropriate money type.
29. Index loop on `LinkedList` can be `O(n²)`; iterator is `O(k)`, full materialization costs `O(m+n)` memory and large sources need bounds.
30. Must specify semantics, lengths, nulls, shallow/deep snapshots, errors, side effects, and resource lifecycles—not just "pair two sequences."

## 39. Summary: Zip Is Positional Alignment with an Explicit Policy

~~~text
          SEQUENCE A          SEQUENCE B
        [a0,a1,a2,a3]          [b0,b1]
                 \               /
                  \   ZIP BY i  /
                   \           /
                    v         v
                   POSITIONAL PAIRS
                          |
            +-------------+-------------+
            |             |             |
            v             v             v
         SHORTEST       STRICT        LONGEST
         min(m,n)       m == n        max(m,n)
         truncate      or error     mark missing
            |             |             |
            v             v             v
       intentional   integrity    reconciliation
         prefix        check        / diffing

    If paired by ID: JOIN BY KEY, do not ZIP.
~~~

Zip is a useful transformation for combining two sequences **at matching positions**, fitting naturally into higher-order functions, `map`/`filter`/`fold` pipelines, and immutable data design. Yet it is business-valid only when **the positional axes** of both sides genuinely correspond.

**Three policies must be chosen deliberately:**

- **Shortest** takes \(\min(m, n)\) pairs: convenient when only the common prefix is needed, yet risks losing surplus items.
- **Strict** requires \(m = n\): detects count mismatches and fits data needing integrity, though equal counts do not prove equal IDs.
- **Longest** preserves \(\max(m, n)\) slots: fits diffs and displaying missing entries, requiring `Missing`/`Present` or `Optional` with explicit null contracts.

**Remember:** Choose the policy **before coding**, reflect it in API naming, and test mismatches on both sides. Zip is not a keyed join; single-sided filtering or sorting breaks alignment. `List.copyOf` stabilizes structure after copying without deep-copying elements or providing atomic cross-source snapshots. For large data or I/O, address complexity, laziness, failure timing, and resource ownership. An algorithmically correct zip can still be business-wrong if indices no longer align—that is the paramount invariant to verify at data boundaries.
