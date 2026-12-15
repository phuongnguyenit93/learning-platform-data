# Accumulator, Combiner, and Three-Argument `reduce` in Java Stream

> **Scope:** This lesson explains `Stream.reduce(identity, accumulator, combiner)` in the Java Stream API introduced in Java 8, which **remains the current API** on modern JDKs. The examples use syntax and library features available since Java 8 and can be compiled with `javac --release 8` on JDK 17+. It does not use deprecated mechanisms or rely on implementation details of a single JDK.

## Objectives

After this lesson, you can:

- State the exact roles of **identity**, **accumulator**, **combiner**, and how input type `T` differs from result type `U`.
- Trace each intermediate result in a sequential stream and understand why a parallel stream requires a `combiner`.
- Verify the three essential properties: neutral identity, associative combiner, and accumulator compatible with the combiner.
- Write a three-argument reduction that produces a sum or an **immutable** aggregated object, executing correctly on both `stream()` and `parallelStream()`.
- Recognize when to use `mapToLong(...).sum()` or `collect(...)` instead of forcing `reduce` onto an unsuitable problem.

## 1. What Is Three-Argument Reduction?

**Reduction** transforms a stream of elements into a single aggregated value. Java provides the general overload:

```java
<U> U reduce(
        U identity,
        BiFunction<U, ? super T, U> accumulator,
        BinaryOperator<U> combiner
);
```

Here `Stream<T>` holds elements of type `T`, while the returned result has type `U`. These two types **do not have to be the same**.

| Component | Function/Value Type | Role |
| --- | --- | --- |
| `identity` | `U` | Neutral value; also the result for an empty stream |
| `accumulator` | `(U, T) -> U` | Accepts a partial result and **one source element**, producing a new partial result |
| `combiner` | `(U, U) -> U` | Merges **two partial results**, critical during parallel reduction |
| `reduce` result | `U` | A single final value; not wrapped in `Optional` in this overload |

For example, with `Stream<String>` and a requirement to compute total length, `T` is `String` while `U` is `Long`:

```java
List<String> words = Arrays.asList("Java", "Stream", "API");

long total = words.stream().reduce(
        0L,                                  // identity: Long
        (sum, word) -> sum + word.length(), // accumulator: Long + String -> Long
        Long::sum                            // combiner: Long + Long -> Long
);
// total == 13
```

Here `"Java"` has length 4, `"Stream"` has length 6, `"API"` has length 3; the total is **13**. `String.length()` counts UTF-16 code units, so if a real-world problem requires counting Unicode code points or visible grapheme clusters, you must define an appropriate counting method; in this ASCII example, the meaning is clear.

### Role of Each Parameter

**`identity = 0L`:** starts with zero length. If the stream is empty, the resulting value is `0L`. The neutral value must match the combining operation: `0 + x = x`.

**`accumulator = (sum, word) -> sum + word.length()`:** reads a `String`, gets its length, and adds it to a partial `Long` result. It combines **two different types** (`Long` and `String`).

**`combiner = Long::sum`:** adds two `Long` results that were accumulated separately. Do not confuse `combiner` with a function taking a new `String`; both parameters of `combiner` have type `U`.

`reduce` is a **terminal operation**. On a finite source, it performs the reduction to produce a result; it is not an arbitrary short-circuiting operation like `findFirst()`. A stream already consumed by a terminal operation cannot be consumed a second time; create a new stream if you want to run it again.

## 2. Sequential and Parallel Mechanics

### 2.1. With a Sequential Stream

For the total-length example, you can think about the reduction in the following order:

| Step | New element `T` | Prior `U` result | `accumulator` produces |
| --- | --- | --- | --- |
| Init | — | — | `identity = 0` |
| 1 | `"Java"` | 0 | 4 |
| 2 | `"Stream"` | 4 | 10 |
| 3 | `"API"` | 10 | 13 |

An equivalent description in terms of **value** is:

```java
long result = 0L;
for (String word : words) {
    result = result + word.length();
}
// result == 13
```

This is a way to **understand the result**, not a guarantee that the Stream implementation is required to execute this exact loop. With a simple sequential stream, `combiner` often does not need to be invoked, because there is only one chain of partial results. **Do not write logic that depends on how many times `combiner` is actually called.**

### 2.2. With a Parallel Stream

In `words.parallelStream()`, the library may split the source into multiple parts and reduce each part:

```text
Source ["Java", "Stream", "API"]
                 |
      (Illustrative split)
          /             \
 ["Java", "Stream"]      ["API"]
          |                |
 identity = 0         identity = 0
 acc("Java") = 4      acc("API") = 3
 acc("Stream") = 10         |
          \                /
           combiner(10, 3)
                  |
                 13
```

This is **one illustrative partitioning**; Java does not guarantee the number of branches, branch sizes, call order, or number of `combiner` invocations. The answer must remain stable **regardless of any valid partitioning**.

Therefore, the reduction must produce the same correct result whether executed by:

- Accumulating all data in one pass; or
- Accumulating segments independently starting from `identity` and then merging them with `combiner`.

That is why testing `parallelStream()` is an important part, yet **a single passing run does not by itself prove the algebraic laws hold**.

## 3. Mandatory Laws for Correct Reduction

Let `e` denote `identity`, `a(u,t)` denote `accumulator`, and `c(u,v)` denote `combiner`. The JavaDoc requires `combiner` to be associative, have a matching identity, and be compatible with the accumulator.

### 3.1. Identity Must Be Neutral for the Combiner

For every partial result value `u`:

```text
c(e, u) = u
c(u, e) = u
```

With `e = 0` and `c = addition`, both `0 + u` and `u + 0` equal `u`.

**Wrong:** initializing with `10L` while still using addition and expecting the result to equal the pure total length. In a sequential stream, the example above produces `23` instead of `13`; in parallel, `10` may be introduced into multiple branches and cause discrepancies that depend on partitioning.

### 3.2. Combiner Must Be Associative

For all `a`, `b`, `c` (used as `U` results):

```text
combine(combine(a, b), c)
    = combine(a, combine(b, c))
```

Integer addition satisfies this grouping rule. Subtraction is not associative; for example, `(10 - 4) - 2 = 4` whereas `10 - (4 - 2) = 8`. Because Java can vary how elements are grouped, using subtraction as a combiner typically yields inconsistent results.

**Associativity is not the same as commutativity.** Concatenating strings in order can be grouped associatively, yet elements cannot be reordered arbitrarily: `"a" + "b"` differs from `"b" + "a"`. For ordered data (an ordered stream), preserving order requires designing a combining operation consistent with encounter order; do not replace that with arbitrary permutation. If you only want to join strings with a delimiter, `Collectors.joining(...)` is usually easier to read and more efficient.

### 3.3. Accumulator and Combiner Must Be Compatible

For every `u` of type `U` and `t` of type `T`:

```text
combine(u, accumulate(identity, t))
    = accumulate(u, t)
```

Applying this to the example: `u=7`, `t="Java"`. The left-hand side equals `7 + (0 + 4) = 11`; the right-hand side equals `7 + 4 = 11`.

A **subtle bug** is keeping an accumulator that adds lengths while replacing the combiner with `Math::max`:

```java
// Invalid: accumulator sums, combiner takes max.
long broken = words.parallelStream().reduce(
        0L,
        (sum, word) -> sum + word.length(),
        Math::max);
```

`Math.max` is associative and `0` is neutral for non-negative results, yet it is **incompatible with the accumulator**: `max(7, 4) = 7` differs from `7 + 4 = 11`. Even if it appears to work on some sequential runs, this reduction does not satisfy the contract for parallel execution.

### 3.4. Functions Must Be Stateless and Non-Interfering

`accumulator` and `combiner` must be **stateless**, **non-interfering**, must not modify the source collection being traversed, and must not rely on mutable state shared between workers. The safe approach is to return a new value or use immutable values, such as `Long` and the `Summary` class in the next section.

Do not use an `AtomicInteger` to count combiner invocations to derive a business result. An atomic counter only records updates synchronously; it does not make invocation order or frequency part of the Stream contract.

## 4. Complete, Runnable Example: Total Length and an Immutable `Summary` Object

The following example demonstrates **two `U` types**: `Long` to compute a sum, and `Summary` to simultaneously aggregate *word count* and *total length*. Both cases have compatible combining operations and work on both sequential and parallel streams.

Create the file **`ThreeArgumentReductionDemo.java`**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;

public class ThreeArgumentReductionDemo {

    // Immutable: do not mutate fields after creation; each merge returns a new object.
    static final class Summary {
        final long words;
        final long characters;

        Summary(long words, long characters) {
            this.words = words;
            this.characters = characters;
        }

        // Accumulator: Summary (U) + String (T) -> Summary (U).
        Summary add(String word) {
            return new Summary(words + 1, characters + word.length());
        }

        // Combiner: Summary (U) + Summary (U) -> Summary (U).
        Summary merge(Summary other) {
            return new Summary(
                    words + other.words,
                    characters + other.characters);
        }

        @Override
        public String toString() {
            return "Summary(words=" + words + ", chars=" + characters + ")";
        }
    }

    static Summary summarize(Stream<String> source) {
        return source.reduce(
                new Summary(0, 0),                   // identity
                (partial, word) -> partial.add(word), // accumulator
                (left, right) -> left.merge(right)   // combiner
        );
    }

    public static void main(String[] args) {
        List<String> words = Arrays.asList("Java", "Stream", "API");

        long sequentialLength = words.stream().reduce(
                0L,
                (total, word) -> total + word.length(),
                Long::sum);

        long parallelLength = words.parallelStream().reduce(
                0L,
                (total, word) -> total + word.length(),
                Long::sum);

        Summary sequential = summarize(words.stream());
        Summary parallel = summarize(words.parallelStream());
        Summary empty = summarize(Stream.<String>empty());

        System.out.println("Length sequential: " + sequentialLength);
        System.out.println("Length parallel: " + parallelLength);
        System.out.println("Summary sequential: " + sequential);
        System.out.println("Summary parallel: " + parallel);
        System.out.println("Summary empty: " + empty);

        if (sequentialLength != 13 || parallelLength != 13
                || sequential.words != 3 || sequential.characters != 13
                || parallel.words != 3 || parallel.characters != 13
                || empty.words != 0 || empty.characters != 0) {
            throw new AssertionError("Invalid reduction result");
        }
        System.out.println("Checks passed.");
    }
}
```

Compile with JDK 17+ while **verifying Java 8 API/language compatibility**:

```bash
javac --release 8 ThreeArgumentReductionDemo.java
java ThreeArgumentReductionDemo
```

Or use `javac ThreeArgumentReductionDemo.java` / `java ThreeArgumentReductionDemo` if you do not need the `--release 8` constraint. **Verified stdout on OpenJDK 24:**

```text
Length sequential: 13
Length parallel: 13
Summary sequential: Summary(words=3, chars=13)
Summary parallel: Summary(words=3, chars=13)
Summary empty: Summary(words=0, chars=0)
Checks passed.
```

**Explanation:**

- For `Long`, `identity=0L` and addition as both accumulator and combiner satisfy all three laws.
- For `Summary`, the identity is `Summary(0,0)`. Each word increments `words` by one and adds the word's length to `characters`; `merge` adds the two components separately. Both additions are associative and have a neutral identity.
- The `Summary` class is immutable, so there is never a case where multiple parallel branches add data into a single shared object.
- For an empty stream, there are no words to accumulate; `reduce` returns the supplied identity (`Summary(0,0)`).
- The check at the end of `main` confirms the outputs of the test cases. These checks do not depend on how many times `combiner` is called or how Java partitions parallel tasks.

## 5. How to Self-Check the Laws of an Accumulator/Combiner

Before putting it into a program, write the operation as equations and test with representative datasets:

1. **Empty:** `reduce(e, a, c)` must return `e` per business semantics.
2. **Single element:** `a(e, t)` must be the result for a single element `t`.
3. **Two data segments:** `c(reduce(A), reduce(B))` must equal the reduction of `A` concatenated with `B` in the valid order.
4. **Identity:** `c(e, u)` and `c(u, e)` must equal `u`.
5. **Associativity:** `c(c(u,v),w)` and `c(u,c(v,w))` must be equal.
6. **Compatibility:** `c(u, a(e,t))` and `a(u,t)` must be equal.
7. **Parallel run:** compare results **by value**, not by callback invocation count or order.

For example, checking compatibility for total length can be worked out by hand:

```text
e = 0, u = 10, t = "API" (length = 3)

combine(10, accumulate(0, "API"))
= combine(10, 3)
= 13

accumulate(10, "API")
= 10 + 3
= 13
```

In real unit tests, compare `stream()` and `parallelStream()` against a simple oracle (a loop or a deterministic sum) on **empty streams, single-element streams, multi-element streams, repeated data, and various source sizes**. For aggregated object types, verify each field or provide meaningful `equals`/`hashCode`. Do not conclude algebraic correctness solely from a coinciding parallel run.

### Short JUnit Jupiter Example (Project Requires JUnit 5)

This test snippet illustrates an independent oracle for three-argument `reduce`. It is **code in a test class within a project that has JUnit**, not a standalone runnable program:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;

class ThreeArgumentReductionTest {

    @Test
    void parallelReductionMatchesExpectedLength() {
        List<List<String>> datasets = Arrays.asList(
                Collections.<String>emptyList(),
                Arrays.asList("Java"),
                Arrays.asList("a", "bb", "ccc", "d"),
                Collections.nCopies(1000, "abc"));

        for (List<String> data : datasets) {
            long expected = data.stream()
                    .mapToLong(String::length).sum();

            long sequential = data.stream().reduce(
                    0L, (sum, s) -> sum + s.length(), Long::sum);
            long parallel = data.parallelStream().reduce(
                    0L, (sum, s) -> sum + s.length(), Long::sum);

            assertEquals(expected, sequential);
            assertEquals(expected, parallel);
        }
    }
}
```

These assertions check the **final value**. If the operation itself is not associative/compatible, fix the operation definition first; merely increasing the number of parallel test runs does not substitute for proving the laws.

## 6. Why You Should Not Use `reduce` to Accumulate Mutable Objects

The following approach violates the reduction contract, even though it may sometimes appear to work with a sequential stream:

```java
// ANTI-PATTERN: do not use in application code.
List<String> unsafe = words.parallelStream().reduce(
        new java.util.ArrayList<String>(),
        (list, word) -> {
            list.add(word);     // Mutates the identity/partial list itself.
            return list;
        },
        (left, right) -> {
            left.addAll(right); // May merge with the very same shared object.
            return left;
        });
```

Problems:

- `reduce` takes an **identity value**, not a `Supplier` that creates an independent container for each branch. A single `ArrayList` can be shared across branches; mutating it violates the stateless/non-interfering requirements and easily causes data races, duplicated elements, or wrong results.
- `add`/`addAll` mutate the existing object, preventing the value-based identity/compatibility properties from holding as an immutable reduction.
- The number of parallel partitions is not fixed. "Passing a few test runs" does not make this approach safe.

For **mutable reduction**, use `collect`:

```java
List<String> safe = words.parallelStream()
        .collect(java.util.stream.Collectors.toList());

String csv = words.parallelStream()
        .collect(java.util.stream.Collectors.joining(", "));
// csv == "Java, Stream, API" for a source with encounter order
```

The three-argument `collect` is a different API:

```java
<R> R collect(
        Supplier<R> supplier,
        BiConsumer<R, ? super T> accumulator,
        BiConsumer<R, R> combiner
);
```

`supplier` creates the result container; `accumulator`/`combiner` of `collect` **may update the container** under the mutable reduction contract. Despite sharing two parameter names, its signature and usage **differ** from `Stream.reduce(U, BiFunction, BinaryOperator)`. When you need a list, map, grouping, or string, prefer built-in collectors rather than writing a combiner by hand.

## 7. Comparing the Three Overloads of `reduce` and Choosing an API

| API | Result | When appropriate |
| --- | --- | --- |
| `reduce(BinaryOperator<T>)` | `Optional<T>` | No natural identity; empty stream returns `Optional.empty()` |
| `reduce(T identity, BinaryOperator<T>)` | `T` | Input and result share the same type, with associative operation and identity |
| `reduce(U identity, BiFunction<U,T,U> accumulator, BinaryOperator<U> combiner)` | `U` | Combining `T` elements into a different result type `U`, or fusing map and reduce |

In the table, `BiFunction<U,T,U>` is shorthand for readability; the actual signature uses the wildcard `? super T` as in Section 1.

Examples:

```java
// No identity: returns Optional<String>.
java.util.Optional<String> longest = words.stream().reduce(
        (a, b) -> a.length() >= b.length() ? a : b);

// With identity and T = U = Integer.
int sum = Arrays.asList(2, 4, 6).stream()
        .reduce(0, Integer::sum);

// T = String, U = Long.
long lengths = words.stream().reduce(
        0L, (total, w) -> total + w.length(), Long::sum);
```

**Do not force the three-argument overload when a specialized API is clearer.** Summing lengths is usually cleaner and avoids repeated `Long` boxing with:

```java
long lengths = words.stream().mapToLong(String::length).sum();
```

For count, min/max, sum, and average statistics, consider `Collectors.summarizingInt` and `Collectors.summarizingLong`; when aggregating multiple fields, design an immutable result type and evaluate the cost of object allocation at each `reduce` step.

## 8. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Identity holds a business default that is not neutral | Value repeated when splitting parallel branches | Choose the right identity for the combiner; apply business default after reduction if needed |
| Combiner uses subtraction or a non-associative operation | Result changes depending on grouping | Use an associative operation or design a different aggregation model |
| Combiner is valid alone but incompatible with accumulator | Wrong when split into partial results | Verify `combine(u, accumulate(e,t)) = accumulate(u,t)` |
| Mutating `ArrayList`/`StringBuilder` inside `reduce` | Contract violation; possible races or duplicate data | Use `collect`/`Collectors` for mutable containers |
| Logging/counting in `combiner` and asserting invocation counts | Depends on implementation strategy | Assert the final value; do not rely on callback frequency |
| Using `parallelStream()` assuming it is always faster | Added overhead; splitting and merging are not free | Benchmark on realistic loads and sources |
| Using `Integer` for sums that can exceed 32-bit range | Integer overflow | Choose `long`/`BigInteger` per data; check bounds |
| Treating `String.length()` as visible character count | Wrong for emojis/complex Unicode | Clarify whether counting UTF-16 code units, code points, or graphemes |
| Executing a terminal operation and calling another on the same stream | `IllegalStateException` in many cases | Create a new stream for each reduction |

**Performance reality:** A valid three-argument reduction can be parallelized, but it is not guaranteed to run faster. For small sources, splitting/merging overhead often outweighs the benefit; for large immutable objects, allocation overhead can be significant. Base sequential vs. parallel decisions on profiling/benchmarking with the actual workload, not simply on CPU core count.

## 9. Self-Check Exercises

1. `Stream<String>` reduced to a `Long` total length: identify `T`, `U`, identity, accumulator type, and combiner type.
2. Why does `reduce(10L, (n,s) -> n+s.length(), Long::sum)` fail to compute *total length* accurately when split across multiple branches?
3. Given `identity=0`, an accumulator adding 1 per element, and a combiner taking `max`. The combiner is associative, so what law is missing?
4. Give two reasons not to pass `new ArrayList<>()` into `reduce` and call `add` on the same list.
5. With `Summary(words,characters)`, write the result for an empty stream, a stream containing only `"API"`, and the three-word stream in the example.
6. When should you use `collect(Collectors.toList())` instead of `reduce`?

**Answers:**

1. `T=String`; `U=Long`; identity `0L`; accumulator `(Long,String)->Long`; combiner `(Long,Long)->Long`.
2. `10` is not the neutral element of addition; it can be added again in each branch.
3. Missing **compatibility**: `max(u, 1)` does not always equal `u + 1`.
4. A mutable identity may be shared; side effects break the laws and cause data races. `collect` creates containers according to contract.
5. `(0,0)`, `(1,3)`, and `(3,13)`.
6. Whenever you need a mutable container as output, especially with parallel streams.

## Official Documentation (Current APIs)

- [Oracle Java SE 26 — `Stream.reduce`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): three-argument overload, identity/associativity/compatibility rules, and terminal operations.
- [Oracle Java SE 26 — `java.util.stream` package](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html): reduction, parallel reduction, non-interference, and mutable reduction.
- [Java SE 8 — Original `Stream` API](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Stream.html): confirming that the three-argument API has existed since Java 8.

**Key takeaway:** `accumulator` folds each element of type `T` into a result of type `U`; `combiner` merges results of type `U`. Correctness comes from **the laws of identity, associativity, and compatibility**, not from merely passing on one specific data partition.