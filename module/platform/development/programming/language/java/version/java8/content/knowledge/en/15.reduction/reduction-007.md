# Reduction: Correctness Across Arbitrary Source Splits (Java 8+)

## 1. Problem: Same Data, Different Splits — Must the Result Be the Same?

When using **Stream.reduce(...)**, especially with **parallelStream()**, Java may split the data source into multiple parts, compute local results for each part, and combine those results. The number of parts, split points, and grouping during combination are implementation details: the programmer must not assume they are fixed.

Given ordered data **[1, 2, 3, 4]** and addition, we want **10** in all of the following cases:

| Processing scheme | Part results | Final combination |
| --- | --- | --- |
| Unsplit | 1 + 2 + 3 + 4 | 10 |
| [1, 2] / [3, 4] | 3 and 7 | 3 + 7 = 10 |
| [1] / [2, 3] / [4] | 1, 5 and 4 | 1 + 5 + 4 = 10 |
| [] / [1, 2, 3, 4] | 0 and 10 | 0 + 10 = 10 |
| [1, 2, 3, 4] / [] | 10 and 0 | 10 + 0 = 10 |

In the table, the parts preserve **encounter order** (the element order defined by the Stream source). Addition works because it is **associative** and has the neutral element **0**.

Core question of this lesson: **How do we design a reduction so that splitting the source in different ways and grouping intermediate results never corrupts the intended result?**

This is a current requirement of Java Stream, described in the API contract since Java 8 and still in effect in modern Java. It does not depend on the specific work-splitting algorithm of any particular JDK version.

## 2. Partial Computation and Combination Model

Suppose an ordered source **D** is split into contiguous segments **A**, **B**, **C**. Let:

- **R(P)**: the *reduction* result of segment **P**.
- **e**: the neutral element (*identity*) used for an empty segment and to initialize each local reduction.
- **⊗**: the operation combining two local results (*combiner*).
- **A ++ B**: concatenating two segments in order, A followed by B.

What we need is:

~~~text
R([]) = e

R(A ++ B) = R(A) ⊗ R(B)

R(A ++ B ++ C)
    = (R(A) ⊗ R(B)) ⊗ R(C)
    = R(A) ⊗ (R(B) ⊗ R(C))
~~~

That means regardless of how many segments a source is split into, including empty segments, after valid combination the result must be equivalent to processing the entire source continuously.

Correctness here **does not mean** Java must invoke lambdas in the same order, use the same number of threads, or create the same number of segments. It means **the observable result must obey the reduction contract** under the conditions specified by the API.

A practical way to understand this: to allow splitting and regrouping, the combining operation must permit **changing parentheses** without changing meaning. That is *associativity*. At the same time, an empty segment must not alter the result. That is the role of identity.

## 3. Three Forms of Stream.reduce to Distinguish

~~~java
// 1. With identity, input and result have the same type T
T reduce(T identity, BinaryOperator<T> accumulator);

// 2. Without identity, result may be empty
Optional<T> reduce(BinaryOperator<T> accumulator);

// 3. Input T, result can be a different type U
<U> U reduce(
        U identity,
        BiFunction<U, ? super T, U> accumulator,
        BinaryOperator<U> combiner);
~~~

The signatures above are API representations for learning; consult the official JDK documentation for full generic details.

| Form | When to use | Conditions related to splitting |
| --- | --- | --- |
| reduce(identity, accumulator) | A homogeneous combine operation, e.g., sum, product, or string concatenation | Neutral identity; associative accumulator |
| reduce(accumulator) | Might have no elements, e.g., finding min/max | Associative accumulator; empty source returns Optional.empty() |
| reduce(identity, accumulator, combiner) | Input and result differ in type; e.g., String to Integer total length | Associative combiner, neutral identity, accumulator compatible with combiner |

**reduce** is a *terminal operation*: once called, that Stream has been consumed and must not be reused. With a pure, contract-compliant **reduce**, switching from **stream()** to **parallelStream()** must not alter the semantic result.

Note: the **reduce(identity, accumulator)** form does not accept a separate combiner; during parallel execution, the **accumulator** combining operation itself must be able to combine results validly.

## 4. First Condition: The Combining Operation Must Be Associative

An operation **⊕** is associative when:

~~~text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
~~~

The difference lies in **parenthesization**, not in swapping elements.

Example with integer addition:

~~~text
(1 + 2) + 3 = 6
1 + (2 + 3) = 6
~~~

Example with subtraction:

~~~text
(10 - 5) - 2 = 3
10 - (5 - 2) = 7
~~~

**Subtraction is not associative**, so it is unsuitable as a reduction operation expected to work correctly under arbitrary splits/groupings. In Java:

~~~java
// Anti-pattern: do not use subtraction as the accumulator of
// a reduction requiring a grouping-independent result.
int unreliable = java.util.stream.Stream.of(10, 5, 2)
        .parallel()
        .reduce(0, (a, b) -> a - b);
~~~

Besides non-associativity, **0** is not a two-sided identity for subtraction because **0 - a** differs from **a**. A single sequential run producing a plausible-looking value does not prove the code is correct when split for parallel processing.

Common examples:

| Combining operation | Associative? | Suitable identity | Notes |
| --- | --- | --- | --- |
| Integer addition | Yes (under the chosen numeric type's arithmetic) | 0 | Watch for overflow if an exact mathematical sum is needed |
| Integer multiplication | Yes (under the chosen numeric type's arithmetic) | 1 | Watch for overflow if non-overflowing results are required |
| Min / Max | Yes over a data domain and consistent comparison relation | Domain-dependent, or use Optional | Do not fabricate an identity if no valid neutral value exists |
| String concatenation | Yes | Empty string "" | Associative but not commutative |
| Subtraction / Division | No | No suitable identity for this requirement | Replace with a different aggregation model |
| Direct average of two numbers | Generally no | No suitable identity | Accumulate sum and count, then divide at the end |

Example showing that "pairwise averaging" depends on grouping:

~~~text
(1 ⋄ 3) ⋄ 5 = ((1 + 3)/2 + 5)/2 = 3.5
1 ⋄ (3 ⋄ 5) = (1 + (3 + 5)/2)/2 = 2.5

Where a ⋄ b = (a + b) / 2.
~~~

Therefore, do not compute an average using **reduce** with a function that averages two intermediate values. For numeric data, use **IntStream.average()**, **DoubleStream.average()**, or a result holding **sum/count** with a valid combiner.

## 5. Second Condition: Identity Must Be Neutral in Every Segment

For a combining operation **⊕**, an element **e** is two-sided neutral when:

~~~text
e ⊕ x = x
x ⊕ e = x
~~~

Examples:

- Integer sum: **e = 0** because **0 + x = x + 0 = x**.
- Product: **e = 1** because **1 × x = x × 1 = x**.
- String concatenation: **e = ""** because **"" + s = s + "" = s**.

The **Stream.reduce(identity, BinaryOperator)** API requires `identity` to be an identity for `accumulator`; for valid combining operations used across multiple splits, two-sided neutrality is a safe and clear check.

Consider a wrong example:

~~~java
// WRONG: 10 is not the identity for addition.
int wrong = java.util.stream.Stream.of(1, 2, 3, 4)
        .parallel()
        .reduce(10, Integer::sum);
~~~

You cannot assume **10** is added exactly once. When evaluated sequentially, the program may yield **20 = 10 + (1 + 2 + 3 + 4)**. If the source is split into two segments **[1, 2]** and **[3, 4]**, each segment can start from identity 10:

~~~text
Segment 1: 10 + 1 + 2 = 13
Segment 2: 10 + 3 + 4 = 17
Combined: 13 + 17 = 30  (differs from 20)
~~~

This is an illustrative split, not a prediction that the JVM always splits into exactly two segments or always outputs 30.

**Especially:** identity is not "a value added once at the start of the whole problem." During parallel processing, it can be used to initialize **each local reduction**. If the business goal is **10 + data sum**, reduce with the true identity **0**, and then add 10 **once after the reduction finishes**:

~~~java
int total = java.util.stream.Stream.of(1, 2, 3, 4)
        .parallel()
        .reduce(0, Integer::sum);

int withOffset = 10 + total; // 20
~~~

Empty segments are very helpful for self-checking: on an empty source, **reduce(0, Integer::sum)** returns **0**, and **reduce(1, multiplication)** returns **1**. With the no-identity form, **Stream.empty().reduce(...)** returns **Optional.empty()**.

## 6. Third Condition: Accumulator Must Be Compatible with Combiner

The three-argument reduction form is especially important when **the source element type T differs from the result type U**:

~~~java
<U> U reduce(
        U identity,
        BiFunction<U, ? super T, U> accumulator,
        BinaryOperator<U> combiner);
~~~

- **identity**: default result of an empty segment, and also the initial value for local results.
- **accumulator(U, T)**: adds one element of type T into a local result of type U.
- **combiner(U, U)**: combines two local results of type U after splitting the source.

In addition to the combiner being associative and the identity being neutral, they must satisfy the following compatibility relation for every local result **u** and element **t**:

~~~text
combiner(u, accumulator(identity, t))
    = accumulator(u, t)
~~~

Meaning: "combining `u` with the result of a segment containing only `t`" must be equivalent to "adding `t` directly into `u`." If not, splitting a single element into its own segment can change the result.

### Correct Example: Summing Lengths from Stream<String>

~~~java
java.util.List<String> words =
        java.util.Arrays.asList("ab", "c", "def", "a");

int length = words.parallelStream().reduce(
        0,
        (sum, word) -> sum + word.length(),
        Integer::sum
); // 7
~~~

Here:

~~~text
T = String; U = Integer
identity = 0
accumulator(u, t) = u + t.length()
combiner(u, v) = u + v

combiner(u, accumulator(0, t))
    = u + (0 + t.length())
    = u + t.length()
    = accumulator(u, t)
~~~

Valid for every non-null `String` in the source, since integer addition is associative with a matching identity. Splitting the source into **["ab", "c"]** and **["def", "a"]** yields intermediate results **3** and **4**, combining to **7**. Splitting into **["ab"]**, **["c", "def"]**, **["a"]** yields **2 + 4 + 1 = 7**.

An equivalent, more readable way when the goal is simply mapping and summing:

~~~java
int length = words.parallelStream()
        .mapToInt(String::length)
        .sum(); // 7
~~~

**Choose mapToInt(...).sum() when appropriate** because it states the intent directly and uses a primitive stream; not every problem needs a hand-written three-argument reduction.

### Wrong Example: Combiner Drops Data

~~~java
int wrong = words.parallelStream().reduce(
        0,
        (sum, word) -> sum + word.length(),
        (left, right) -> left  // WRONG: discards the right segment result completely
);
~~~

With a left segment of length 3 and a right segment of length 4, the combiner returns **3** instead of **7**. When run sequentially, the combiner may not be called and the bug symptom will be masked. There is no guarantee that any particular parallel run will yield a specific value once the reduction contract is violated.

### Wrong Example: Combiner Must Follow the Same Aggregation Rule

Suppose the accumulator still sums lengths, but the combiner uses **Math.max**:

~~~java
int wrong = words.parallelStream().reduce(
        0,
        (sum, word) -> sum + word.length(),
        Math::max
);
~~~

The **max** operation by itself is associative, yet it is **incompatible** with an accumulator that sums lengths. With **u = 2** and an element of length 3:

~~~text
combiner(2, accumulator(0, t)) = max(2, 3) = 3
accumulator(2, t)              = 2 + 3 = 5
~~~

**Conclusion:** an associative combiner is not enough. For a three-argument reduction, you must have **all** of: a valid identity, an associative combiner, a compatible accumulator, and pure/non-interfering lambdas.

## 7. Runnable Example: Checking All 15 Ways to Split Into Three Segments

Create the file **ReductionPartitionDemo.java**. The example uses APIs available since Java 8 and runs on current JDK 17+. The **sum** method uses addition with identity 0; loops manually split the data across every pair of cut points **first <= second**. Because coincident cut points and cuts at the start/end are allowed, **empty segments** are also tested.

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;

public class ReductionPartitionDemo {
    static int sum(List<Integer> data) {
        return data.stream().reduce(0, Integer::sum);
    }

    static int wordLength(List<String> data) {
        return data.stream().reduce(
                0,
                (total, word) -> total + word.length(),
                Integer::sum
        );
    }

    public static void main(String[] args) {
        List<Integer> values = Arrays.asList(1, 2, 3, 4);

        System.out.println("sum sequential: " + sum(values));
        System.out.println("sum parallel: "
                + values.parallelStream().reduce(0, Integer::sum));

        int checked = 0;
        for (int first = 0; first <= values.size(); first++) {
            for (int second = first; second <= values.size(); second++) {
                int a = sum(values.subList(0, first));
                int b = sum(values.subList(first, second));
                int c = sum(values.subList(second, values.size()));

                if (Integer.sum(Integer.sum(a, b), c) != sum(values)) {
                    throw new AssertionError(
                            "Mismatch at " + first + ", " + second);
                }
                checked++;
            }
        }
        System.out.println("three-way splits checked: " + checked);

        List<String> words = Arrays.asList("ab", "c", "def", "a");

        System.out.println("length sequential: " + wordLength(words));
        System.out.println("length parallel: "
                + words.parallelStream().reduce(
                        0,
                        (total, word) -> total + word.length(),
                        Integer::sum
                ));

        System.out.println("concat ordered: "
                + Stream.of("A", "B", "C")
                        .parallel()
                        .reduce("", String::concat));

        System.out.println("subtraction groups: "
                + ((10 - 5) - 2) + " vs " + (10 - (5 - 2)));

        System.out.println("empty sum: "
                + Stream.<Integer>empty().reduce(0, Integer::sum));
    }
}
~~~

Compile and run:

~~~bash
javac ReductionPartitionDemo.java
java ReductionPartitionDemo
~~~

**Exact stdout:**

~~~text
sum sequential: 10
sum parallel: 10
three-way splits checked: 15
length sequential: 7
length parallel: 7
concat ordered: ABC
subtraction groups: 3 vs 7
empty sum: 0
~~~

Explanation of the checks:

1. For four elements, there are **15** pairs of cut points satisfying **0 <= first <= second <= 4**. The cases include three non-empty segments, one empty segment, and two empty segments.
2. **subList** preserves the order of elements within each segment. Combining **a + b + c** in segment order verifies the split invariance for the addition example.
3. The value **parallel = 10** is an execution check; the loop of 15 splits is a controlled check independent of the ForkJoinPool or JDK work-splitting schedule.
4. The **concat ordered** example outputs **ABC** because **Stream.of** has encounter order and **String::concat** is associative. This does not mean the lambdas ran in the order A, B, C.
5. The subtraction example yields two different values merely from changing parentheses; that is why subtraction is not used for arbitrary-grouping reductions.

A real-world problem may have millions of elements, so checking a small set is not a global mathematical proof. Combine tests with proving the identity, associativity, and compatibility laws across the entire valid data domain.

## 8. Order Preservation vs. Commutativity

Two concepts are often confused:

- **Associative**: parentheses can be changed, e.g., **(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)**.
- **Commutative**: two elements can be swapped, e.g., **a ⊕ b = b ⊕ a**.

String concatenation is associative but **not** commutative:

~~~text
("A" + "B") + "C" = "ABC"
"A" + ("B" + "C") = "ABC"

"A" + "B" = "AB"
"B" + "A" = "BA"
~~~

With a **Stream that has encounter order** and a valid reduction, the source can be split/regrouped while still preserving meaningful order. A commutative operation is not required to process an ordered source.

Conversely, with an **unordered** Stream, or after explicitly calling **unordered()**, do not assume a stable order if the source contract does not guarantee one. When order can vary, string concatenation can produce different outputs. If a task requires the same result regardless of element permutation, you need commutativity or an appropriate grouping/sorting mechanism.

~~~java
// Has encounter order: content result remains "ABC".
String ordered = Stream.of("A", "B", "C")
        .parallel()
        .reduce("", String::concat);

// No requirement to preserve encounter order in this pipeline.
// Do not rely on an incidental concatenation order observed in a test run.
String orderNotGuaranteed = Stream.of("A", "B", "C")
        .unordered()
        .parallel()
        .reduce("", String::concat);
~~~

**ordered** does not mean every step is processed sequentially or on a single thread. It constrains the observable result of order-sensitive operations. If you need a specific order, choose an ordered source or establish order via **sorted(...)** with an appropriate comparator, weighing the processing cost.

## 9. Bugs That Break Reduction When Splitting Changes

### 9.1. Using a Non-Associative Operation

~~~java
// WRONG: subtraction is not associative and the identity is also unsuitable.
int result = java.util.stream.Stream.of(10, 5, 2)
        .parallel()
        .reduce(0, (left, right) -> left - right);
~~~

The proper fix depends on intent. If you want to sum and then negate, aggregate with valid addition and negate **after** the reduction. If the operation genuinely depends on step-by-step sequence, do not pretend it is a reduction that can be split arbitrarily.

### 9.2. Non-Neutral Identity

~~~java
// WRONG: 10 is used as the seed of each segment and can be counted multiple times.
int result = java.util.stream.IntStream.of(1, 2, 3, 4)
        .boxed()
        .parallel()
        .reduce(10, Integer::sum);
~~~

Fix by using **reduce(0, Integer::sum)** and adding the offset after obtaining the final result.

### 9.3. Semantically Inconsistent Accumulator and Combiner

~~~java
// WRONG: sums lengths in each segment but takes max when merging segments.
int result = java.util.stream.Stream.of("aa", "bbb")
        .parallel()
        .reduce(
                0,
                (total, word) -> total + word.length(),
                Math::max
        );
~~~

Determine what the result represents (sum, max, count, set, statistics, ...), then design **both accumulator and combiner** around that exact quantity.

### 9.4. Using Shared State or Mutating the Source

~~~java
// WRONG: do not build a reduction via side effects on a shared variable.
int[] total = {0};
java.util.stream.IntStream.rangeClosed(1, 4)
        .parallel()
        .forEach(n -> total[0] += n); // Data race, no correctness guarantee
~~~

Proper **reduce**:

~~~java
int total = java.util.stream.IntStream.rangeClosed(1, 4)
        .parallel()
        .sum(); // 10
~~~

A locked shared variable or `AtomicInteger` still does not automatically turn a non-associative combining operation into a valid one. Adding synchronization can also erode parallel gains; it is better to design the aggregation from the input data with **non-interfering** and **stateless** functions.

Do not modify an **ArrayList**, **HashMap**, or source that does not support concurrent modification while the pipeline is running. Control the data source and concurrency rules before passing it into a reduction.

### 9.5. Using a Mutable Object as the Identity of reduce

The following example is an **anti-pattern**, not for application use:

~~~java
java.util.List<String> shared = new java.util.ArrayList<>();

java.util.List<String> wrong = java.util.stream.Stream.of("a", "b")
        .parallel()
        .reduce(
                shared,
                (acc, word) -> {
                    acc.add(word); // WRONG: mutates shared identity
                    return acc;
                },
                (left, right) -> {
                    left.addAll(right); // May merge the exact same object into itself
                    return left;
                }
        );
~~~

Reduction branches can receive **the same identity reference**, causing races, duplicate writes, or unpredictable results. This violates the immutable/functional reduction model. Use **collect**, which allocates separate containers for each part and provides an appropriate combining mechanism:

~~~java
java.util.List<String> list =
        java.util.stream.Stream.of("a", "b")
                .parallel()
                .collect(java.util.stream.Collectors.toCollection(
                        java.util.ArrayList::new));
~~~

When the result is a list, map, `StringBuilder`, or mutable aggregate object, **collect(...)** or an appropriate **Collector** is usually the right tool. If you need to join strings with a delimiter, use **Collectors.joining(",")** instead of a makeshift `reduce` that risks a wrong identity or creates too many intermediate strings.

### 9.6. Numeric Types and Precision Limits

**double** addition is not strictly associative under IEEE 754 floating-point arithmetic:

~~~text
(1e16 + (-1e16)) + 1 = 1.0
1e16 + ((-1e16) + 1) = 0.0
~~~

Because of rounding, changing the grouping can produce differences in the last digits or even stark ones in extreme examples. This matters when **bitwise identical** results are required, even though real-number addition is mathematically associative.

- For money or decimals requiring fixed precision, consider **BigDecimal** initialized from strings and exact addition; avoid per-step rounding rules if you want results independent of grouping.
- If floating-point error is acceptable, use an error-tolerance evaluation appropriate to the problem instead of always comparing bitwise **==** across execution schedules.
- **int/long** integers can overflow if they exceed range. Even though integer addition under Java overflow rules is associative, an overflowed sum can be wrong relative to the business mathematical sum expected. You can use **long**, **BigInteger**, or range checks as required.
- When using **Math.addExact** to report overflow, exception handling and merge order can affect where overflow is detected in local results; specify the problem precisely.

**Correctness across all splits does not replace proper requirements on numeric domain and precision.**

### 9.7. Sequential Tests Do Not Make the Contract Optional

A broken combiner may never execute when running **stream()**. A program can pass many sequential tests yet still fail when switched to **parallelStream()** or run on larger sources. Associativity/identity/compatibility must be proven independently of the execution schedule.

## 10. Source Splitting, Parallelism, and Real-World Costs

**parallelStream()** gives the runtime an opportunity to process data segments concurrently. Java can rely on the source's splitting capability (**Spliterator**) and pipeline characteristics to decide the execution strategy. You must not depend on segment count, segment size, execution thread, or accumulator/combiner call order in application code.

Correctness and performance are two separate questions:

- **Correct:** Pure, non-interfering functions; identity/combiner/accumulator satisfy the contract; encounter order is respected when required.
- **Fast:** Depends on data size, per-element operation cost, splitting/merging cost, and execution infrastructure; for small data, parallel can be slower.
- **Readable:** Purpose-built terminal operations like **sum()**, **count()**, **min()**, **max()**, **average()**, or **Collectors.joining(...)** should usually be chosen over hand-written equivalent reductions.
- **Ordered:** If encounter order is not needed, use **unordered()** only when it truly fits the semantics of the result; do not drop ordering guarantees merely hoping for speed.

A reduction algorithm that is broken does not become right because **parallel()** runs fast; conversely, a correct reduction is not automatically worth parallelizing at every problem size.

## 11. Self-Verification Workflow for a New Reduction

When designing a reduction to support source splitting, check in sequence:

**Step 1 — Define the desired result.** Is the result a sum, max, ordered concatenation, sum/count statistics, or an updatable structure? Write down element type **T**, result type **U**, and ordering requirements.

**Step 2 — Determine identity and the empty segment.** With no elements, what is the sensible result? Test **combine(identity, u)** and **combine(u, identity)**. If no valid identity exists, consider an **Optional** return form or a different algorithm.

**Step 3 — Prove the combiner is associative.** With at least three local results **a, b, c**, check both parenthesizations. Test edge values like 0, negatives, empty strings, and numeric type bounds.

**Step 4 — Check compatibility for three-argument reduce.** With several representative values **u** and elements **t**, check **combine(u, accumulate(identity, t)) = accumulate(u, t)**. This is the condition ensuring the result stays unchanged when `t` is placed into its own segment.

**Step 5 — Eliminate shared state.** Accumulator and combiner must not mutate the source, rely on wall-clock time/thread order/random state for the result, or mutate a shared identity.

**Step 6 — Test multiple controlled splits.** Compare direct reduction against the results of:
- A single segment.
- Two or three contiguous segments across all valid cut positions.
- Empty segments and single-element segments.
- Multiple combiner groupings, e.g., **(a ⊗ b) ⊗ c** and **a ⊗ (b ⊗ c)**.
- **stream()** and **parallelStream()** across multiple data sizes.

**Step 7 — Check ordering and numeric domain.** If encounter order is required, test on ordered sources. If the result must be independent of permutations, evaluate commutativity or another algorithm. If sums can overflow or floats can round, define acceptable bounds.

Test suites are necessary execution evidence, yet **do not replace** reasoning about the contract. Passing in one parallel run does not prove every split is correct.

## 12. Practice Exercises with Solutions

### Exercise 1 — Identity and Associativity

For **Stream.of(2, 3, 4)**, choose an identity and combining operation to compute the product even when the source is split:

~~~java
int product = java.util.stream.Stream.of(2, 3, 4)
        .parallel()
        .reduce(1, (a, b) -> a * b); // 24
~~~

**Explanation:** integer multiplication is associative under `int` arithmetic rules, and **1** is two-sided neutral. For large datasets, you still need to evaluate overflow risk for the problem.

### Exercise 2 — Detecting a Bug from a Wrong Identity

Why should you not write:

~~~java
int total = java.util.stream.Stream.of(1, 2, 3)
        .parallel()
        .reduce(5, Integer::sum);
~~~

**Solution:** 5 is not the identity for addition. The result can depend on the number of partitions because the seed value is used multiple times. If the requirement is **5 + 1 + 2 + 3**, use **reduce(0, Integer::sum)** first, then add 5 to the final result.

### Exercise 3 — Checking Compatibility

Given **T = String**, **U = Integer**, **identity = 0**, **accumulator(u, t) = u + t.length()**, and **combiner(u, v) = u * v**. Is this valid?

**Solution:** No. **identity = 0** is not neutral for multiplication either, and **u * (0 + len) != u + len** in general. The combiner must be addition **Integer::sum** to match the meaning of total length.

### Exercise 4 — Joining Strings with Commas

Why not use **reduce("", (a, b) -> a + "," + b)** to join words?

**Solution:** The empty string **""** is not neutral for that operation: **"" + "," + "a" = ",a"**. When segments are processed separately, leading commas on segments or empty segments make the result even worse. Use:

~~~java
String joined = java.util.stream.Stream.of("a", "b", "c")
        .parallel()
        .collect(java.util.stream.Collectors.joining(","));
// "a,b,c"
~~~

### Exercise 5 — When Is Commutativity Needed?

If you want **"abc"** from the words **"a", "b", "c"**, yet the source is unordered, is the associativity of **String::concat** alone enough to guarantee the right order?

**Solution:** Not yet. String concatenation is not commutative, so when order is not guaranteed, the resulting string is not guaranteed either. If a specific order is required, you must define order—for example, using **sorted()** before joining, or using a source with a stable encounter order.

## 13. Key Takeaways

1. **Correctness across source splits** means the result does not change when splitting elements into segments and validly combining local results, with input order preserved if the pipeline is ordered.
2. **Associativity** permits changing grouping; **identity** ensures empty segments do not affect the result. Identity can be used across multiple segments, not necessarily just once.
3. With **reduce(identity, accumulator, combiner)**, you must also satisfy **combiner(u, accumulator(identity, t)) = accumulator(u, t)**. An associative yet incompatible combiner still breaks the result.
4. **Associative differs from commutative**: string concatenation can be processed under different groupings, yet elements must not be reordered when the result is order-sensitive.
5. Avoid subtraction, pairwise averaging, wrong identities, combiners that drop data, mutable identities, and side effects inside reductions.
6. Test sequential and parallel execution, multiple cut points, empty segments, and numeric domains; verify via contract reasoning rather than relying on thread counts or JDK splitting schedules.

### Current Official Documentation

- **Stream.reduce** and identity/associativity/compatibility conditions (Java SE 25): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- **java.util.stream package summary** — reduction, parallelism, encounter order, stateless/non-interfering operations, and mutable reduction (Java SE 25): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
- **Collectors** and terminal operations for mutable results: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html