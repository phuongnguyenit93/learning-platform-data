# Stream.reduce(): Aggregating Elements With or Without Identity

`Stream.reduce()` is a **terminal operation** of Java Stream used to combine multiple elements into **a single aggregated value** (*reduction* or *fold*). For example: summing numbers, multiplying numbers, finding the maximum value, concatenating strings, or computing a result from elements. The `reduce` API was introduced in Java 8 and **remains in use in current Java versions**.

Two approaches to distinguish in this lesson:

- **With identity:** `reduce(identity, accumulator)` directly returns a value of type `T`; an empty Stream returns `identity`.
- **Without identity:** `reduce(accumulator)` returns `Optional<T>`; an empty Stream returns `Optional.empty()` because there are no elements to produce a result.

This lesson also briefly introduces the three-parameter overload `reduce(identity, accumulator, combiner)` to explain cases where the result type differs from the element type and the rules for parallel processing.

## 1. How Does Reduction Work?

Suppose the source is `[4, 7, 2]` and the combining operation is addition:

~~~text
With identity = 0:
  start at 0
  0 + 4  = 4
  4 + 7  = 11
  11 + 2 = 13
  result: 13

Without identity:
  take first element 4 as temporary result
  4 + 7  = 11
  11 + 2 = 13
  result: Optional[13]
~~~

This is a **sequential model for ease of understanding**, not a guarantee that the JVM always executes step by step in that exact form: a Stream can split data into multiple parts to run reduction in parallel. Correctness depends on the combining operation having the required properties.

The `accumulator` parameter is typically a function taking two values and returning a combined value, such as `Integer::sum`, which is equivalent to `(a, b) -> a + b`. When using the two-parameter overload, these two values share the same type `T`. The combining function **must not modify the source data or shared state**; it must satisfy the *associative*, *stateless*, and *non-interfering* requirements.

Both overloads terminate and consume the Stream. After calling `reduce` on a Stream, do not reuse that same Stream for another terminal operation; create a new Stream from the collection if you need to compute again.

## 2. The Two Primary Overloads and the Meaning of Identity

API signatures:

~~~java
T reduce(T identity, BinaryOperator<T> accumulator);

Optional<T> reduce(BinaryOperator<T> accumulator);
~~~

In the first overload, `identity` is the **neutral element** with respect to the combining operation. That means combining it with any valid value must keep that value unchanged. Denoting the combining operation by `⊕`, we want:

~~~text
identity ⊕ x = x
x ⊕ identity = x
~~~

Current examples:

| Combining operation | Accumulator | Suitable identity | Reason |
|---|---|---|---|
| Integer sum | `Integer::sum` | `0` | `0 + x = x` |
| Integer product | `(a, b) -> a * b` | `1` | `1 * x = x` |
| String concatenation | `String::concat` | `""` | Concatenating empty string does not change content |
| Boolean AND | `(a, b) -> a && b` | `true` | `true && x = x` |
| Boolean OR | `(a, b) -> a \|\| b` | `false` | `false \|\| x = x` |

**Identity is not an arbitrary value used to "initialize."** For example, if you want to compute the sum and then add 10, do not use `reduce(10, Integer::sum)` and expect equivalent behavior in a parallel Stream. `10` is not neutral with respect to addition: each parallel branch may use `identity`, causing 10 to be added multiple times. The clear approach is:

~~~java
int sumPlusTen = numbers.stream().reduce(0, Integer::sum) + 10;
~~~

The snippet above illustrates an expression when `numbers` is already a `List<Integer>`; it is not a standalone program.

## 3. Runnable Java Example: With and Without Identity

Create a file `ReduceIdentityDemo.java`:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

public class ReduceIdentityDemo {
    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(4, 7, 2);

        int sumWithIdentity = numbers.stream()
                .reduce(0, Integer::sum);

        Optional<Integer> sumWithoutIdentity = numbers.stream()
                .reduce(Integer::sum);

        int emptyWithIdentity = Stream.<Integer>empty()
                .reduce(0, Integer::sum);

        Optional<Integer> emptyWithoutIdentity = Stream.<Integer>empty()
                .reduce(Integer::sum);

        int product = numbers.stream()
                .reduce(1, (a, b) -> a * b);

        Optional<Integer> largest = numbers.stream()
                .reduce(Integer::max);

        System.out.println("Sum with identity: " + sumWithIdentity);
        System.out.println("Sum without identity: " + sumWithoutIdentity);
        System.out.println("Empty with identity: " + emptyWithIdentity);
        System.out.println("Empty without identity: " + emptyWithoutIdentity);
        System.out.println("Product: " + product);
        System.out.println("Largest: " + largest);
    }
}
~~~

Run command with JDK 17 or later (this code also uses only APIs available since Java 8):

~~~bash
javac -encoding UTF-8 ReduceIdentityDemo.java
java ReduceIdentityDemo
~~~

Program stdout:

~~~text
Sum with identity: 13
Sum without identity: Optional[13]
Empty with identity: 0
Empty without identity: Optional.empty
Product: 56
Largest: Optional[7]
~~~

Explanation:

1. `reduce(0, Integer::sum)` starts with the neutral number `0` and returns `int` after automatic unboxing from `Integer`.
2. `reduce(Integer::sum)` **does not take an identity**, so the return value is `Optional<Integer>`; with this data it holds `13`.
3. On an empty Stream, the version with identity returns `0`, whereas the version without identity returns `Optional.empty()`.
4. Product uses identity `1`: `4 × 7 × 2 = 56`.
5. Finding the maximum value requires no "initial" value that might overshadow real data; the overload without identity returns `Optional[7]`.

**Note on the example:** a new Stream must be created from `numbers.stream()` for each calculation. If you store a Stream in a variable and call `reduce`, that Stream variable has been consumed.

## 4. When Should You Omit Identity?

Choose `reduce(BinaryOperator<T>)` when **there is no natural identity**, or when you want to clearly distinguish **"no data"** from **"has data and the result equals a certain value."**

### 4.1. Handling an Empty Result with Optional

~~~java
Optional<Integer> max = java.util.stream.Stream.of(5, 9, 3)
        .reduce(Integer::max);

max.ifPresent(value -> System.out.println("Max = " + value));

int fallback = java.util.stream.Stream.<Integer>empty()
        .reduce(Integer::max)
        .orElse(-1);

System.out.println("Fallback = " + fallback);
~~~

This code snippet is runnable **when placed inside `main`**, using an imported `Optional` class name. The result is:

~~~text
Max = 9
Fallback = -1
~~~

`orElse(-1)` expresses an **application convention** when there is no result; `-1` is not the identity of finding a maximum and could be a valid value in real data. If you cannot choose a safe fallback, keep `Optional` and require the caller to handle the empty case via `ifPresent`, `isPresent`/`isEmpty`, or `orElseThrow(...)`. Note that `Optional.isEmpty()` was added in Java 11; in Java 8 you can use `!isPresent()`. With Java 17+, both approaches work.

### 4.2. Avoiding an Identity That Distorts max/min

Example:

~~~java
int wrongMax = java.util.stream.Stream.of(-8, -3)
        .reduce(0, Integer::max); // Result 0: wrong intent!
~~~

Because `0` is greater than every source element, the combine operation yields `0` even though the source only has `-8` and `-3`. If the goal is "the maximum value of the data," the clearer choice is:

~~~java
Optional<Integer> correctMax = java.util.stream.Stream.of(-8, -3)
        .reduce(Integer::max); // Optional[-3]
~~~

Or use the specialized API `max(Comparator.naturalOrder())` for `Stream<Integer>`. When there are no elements, both no-identity approaches represent absence with `Optional.empty()`, rather than arbitrarily introducing a value outside the data.

### 4.3. Comparing Empty and Single-Element Cases

| Stream | `reduce(0, Integer::sum)` | `reduce(Integer::sum)` |
|---|---|---|
| `[]` | `0` | `Optional.empty()` |
| `[7]` | `7` | `Optional[7]` |
| `[4, 7, 2]` | `13` | `Optional[13]` |

In the **single-element** case without identity, the result is that element itself; there is no need to invoke the combining function with another element. With an empty stream, an element that does not exist cannot be aggregated, so `Optional.empty()` is the consistent representation.

**Do not let the accumulator return `null`** in the no-identity version: the `reduce(BinaryOperator)` contract may throw `NullPointerException` when the reduction result is `null`. Design the combining function to return non-null values and handle null data from the source before reduction.

## 5. Associativity and Identity Determine Correctness

### 5.1. The Combining Operation Must Be Associative

For three values `a`, `b`, `c`, a valid combining operation for reduction must satisfy:

~~~text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
~~~

Integer addition is an intuitive example. Subtraction is **not** associative:

~~~text
(10 - 3) - 1 = 6
10 - (3 - 1) = 8
~~~

Therefore:

~~~java
int unreliable = java.util.stream.Stream.of(10, 3, 1)
        .parallel()
        .reduce(0, (a, b) -> a - b);
~~~

This is an **anti-pattern**, not to be used for calculations. The result has no guarantee of matching sequential subtraction because chunking/merging may differ. Only use combining operations that satisfy the API contract.

**Associative does not mean commutative.** String concatenation `String::concat` is associative, yet `"ab" + "cd"` differs from `"cd" + "ab"`. For a Stream with encounter order, reduction can merge by groups while still preserving the result in the logical order of the data; do not infer callback order or when branches execute.

### 5.2. Identity Must Be Truly Neutral in a Parallel Stream

The meaning of identity becomes clear when splitting into branches:

~~~text
Data: [4, 7, 2], identity = 0, addition

Branch 1: 0 + 4     = 4
Branch 2: 0 + 7 + 2 = 9
Merge:    4 + 9     = 13
~~~

This is an **illustration of one split**, not a prediction that the JVM will split in this exact manner. If `0` is replaced with `10`, each branch may add `10`, making the answer depend on how it was split. Thus "correct identity" is a mathematical requirement, not merely a habit of picking the number 0.

### 5.3. Do Not Use Side Effects to Accumulate

**Wrong:**

~~~java
// Anti-pattern: shared variable mutated inside accumulator.
java.util.concurrent.atomic.AtomicInteger total =
        new java.util.concurrent.atomic.AtomicInteger();

int result = java.util.stream.Stream.of(4, 7, 2)
        .parallel()
        .reduce(0, (a, b) -> {
            total.addAndGet(b);
            return a + b;
        });
~~~

Even though `AtomicInteger` has atomic operations, the `reduce` callback is no longer stateless. Invocations, splits, and execution order are not a protocol for updating external variables. **Do not use `peek` or side effects inside `reduce` to maintain business counters**; use the reduction result as the source of truth:

~~~java
int total = java.util.stream.Stream.of(4, 7, 2)
        .parallel()
        .reduce(0, Integer::sum); // 13
~~~

To uphold the contract, the accumulator must be **stateless**, **non-interfering**, associative, and not modify the Stream source while traversing.

### 5.4. Pay Attention to Numeric Types and Precision

`Integer::sum` uses `int` integers; if the limit of `int` is exceeded, the result overflows according to Java rules. When a sum may be large, switch to `long` or use an appropriate numeric type. With `double`/`float`, floating-point addition is not strictly associative due to rounding, so a parallel reduction may show small differences in the last digits compared to sequential execution. If the problem requires currency/decimal exactness, consider `BigDecimal` with an appropriate rounding strategy; do not assume `double` addition always produces bit-for-bit identical results across all groupings.

## 6. Three-Parameter Overload: When Output Type Differs from Element Type

Beyond the two approaches above, the current Stream API provides:

~~~java
<U> U reduce(
        U identity,
        BiFunction<U, ? super T, U> accumulator,
        BinaryOperator<U> combiner);
~~~

Here:

- `T` is the source element type; `U` is the aggregated result type, which may **differ from `T`**.
- `identity` is of type `U` and is neutral with respect to `combiner`.
- `accumulator` combines a partial result `U` with an element `T` to produce a new `U`.
- `combiner` merges two partial results `U`; especially needed for combining branches when running in parallel.
- `combiner` must be associative and compatible with `accumulator`: combining `u` with the result of a single element starting from `identity` must be equivalent to accumulating that element directly into `u`.

Example of computing the **total length** of strings; the source has type `String` while the result is `Integer`. Create file `ReduceThreeArgsDemo.java`:

~~~java
import java.util.Arrays;
import java.util.List;

public class ReduceThreeArgsDemo {
    public static void main(String[] args) {
        List<String> words = Arrays.asList("Java", "Stream", "API");

        int totalLength = words.parallelStream().reduce(
                0,
                (subtotal, word) -> subtotal + word.length(),
                Integer::sum
        );

        System.out.println("Total length: " + totalLength);
    }
}
~~~

~~~bash
javac -encoding UTF-8 ReduceThreeArgsDemo.java
java ReduceThreeArgsDemo
~~~

Stdout:

~~~text
Total length: 13
~~~

Calculation: `"Java".length() = 4`, `"Stream".length() = 6`, `"API".length() = 3`, summing to `13`. `0` is the identity for summing branch results; `Integer::sum` is both associative and compatible with the accumulator.

If you do not need to fuse mapping and reducing into one function, the following approach is usually **easier to read**:

~~~java
int totalLength = words.stream()
        .mapToInt(String::length)
        .sum(); // 13
~~~

`words` was declared in the previous example. `mapToInt(...).sum()` is a specialized API for primitive types, avoiding unnecessary boxing. If working with a general `Stream<String>`, you can also separate the two steps clearly with `map(String::length).reduce(0, Integer::sum)`.

## 7. Distinguishing reduce and collect: Avoiding Mutable Identity

`reduce` expresses **producing a new aggregated value on every combination**. When the result needs to mutate the state of a container, such as `ArrayList`, `HashMap`, or `StringBuilder`, **`collect` is the more appropriate choice**.

Dangerous anti-pattern:

~~~java
// DO NOT use: the same mutable StringBuilder as identity for parallel reduce.
StringBuilder broken = java.util.stream.Stream.of("A", "B", "C")
        .parallel()
        .reduce(
                new StringBuilder(),
                StringBuilder::append,
                StringBuilder::append
        );
~~~

`StringBuilder::append` **mutates its receiver object**. A mutable identity can be used across multiple branches, causing both accumulator and combiner to mutate state simultaneously; the code violates reduction expectations and can yield wrong data or contention behavior. Do not fix it by switching from `parallel()` to sequential and treating that as a valid reduction design.

Recommended approach for string concatenation:

~~~java
String joined = java.util.stream.Stream.of("A", "B", "C")
        .parallel()
        .collect(java.util.stream.Collectors.joining(", "));

System.out.println(joined); // A, B, C
~~~

`Collectors.joining` has been available since Java 8 and directly expresses the string-joining goal. The example above has encounter order, so the output string follows the order `A, B, C`. When you need to put elements into a collection, use `collect(Collectors.toList())` or `collect(Collectors.toCollection(ArrayList::new))` depending on requirements. `Stream.reduce("", String::concat)` remains valid in terms of result, but creates many `String` objects on large datasets; `Collectors.joining` is usually more suitable for this task.

## 8. Choosing the API by Problem

| Need | Suitable approach | Reason |
|---|---|---|
| Integer sum where empty means 0 | `reduce(0, Integer::sum)` or `mapToInt(...).sum()` | Identity `0` is natural |
| Product of numbers where empty means 1 | `reduce(1, (a, b) -> a * b)` | Identity `1` is natural |
| Combine elements while empty must be distinguished | `reduce(BinaryOperator)` | Returns `Optional<T>` |
| Find max/min | `max(...)` / `min(...)` or `reduce(Integer::max)` | No sentinel distorting the data |
| Output differs in type from input | `reduce(identity, accumulator, combiner)` or `map` then `reduce` | Expresses conversion and combining clearly |
| `int` sum of `String.length()` | `mapToInt(String::length).sum()` | Specialized API, readable |
| Join many strings | `collect(Collectors.joining(...))` | Efficient mutable reduction |
| Collect into `List`, `Set`, `Map`, or grouping | `collect(...)` | Accumulation container is the target |
| Count elements | `count()` | Specialized API, no manual reduction needed |

`reduce` is a general-purpose tool; use a specialized API when it states intent more clearly and offers performance benefits.

## 9. Common Mistakes

**Mistake 1: confusing return types.** `reduce(0, Integer::sum)` returns `Integer` (or `int` when unboxed), whereas `reduce(Integer::sum)` returns `Optional<Integer>`. Do not call `Optional.get()` unconditionally if the Stream might be empty.

**Mistake 2: non-neutral identity.** Using `0` for multiplication makes the result always `0`; using `1` for addition skews the sum and is especially prone to failure when running in parallel. Identity must match the **combining operation**, not just the data type.

**Mistake 3: using max with identity 0.** If all elements are negative, `reduce(0, Integer::max)` returns `0` from outside the dataset. Use `reduce(Integer::max)` or `max(...)` to get an `Optional` representing the absence of data.

**Mistake 4: non-associative combining operation.** Subtraction, division, and many order-dependent operations do not satisfy the contract. Running correctly on a sequential dataset does not prove the algorithm is safe for parallel reduction.

**Mistake 5: mutation inside the accumulator.** Writing to global variables, modifying the source, or using a mutable identity (e.g., `StringBuilder`) can cause wrong or unpredictable results. Switch to `collect` if accumulating with a mutable container is required.

**Mistake 6: forgetting that Streams are single-use.** Each terminal `reduce` call consumes the pipeline; recreate the Stream when you need to compute sum and max separately.

**Mistake 7: forcing `reduce` at all costs.** Primitive summation, element counting, min/max, and string joining all have specialized APIs. When such an API expresses the goal more simply and accurately, prefer it.

## 10. Practice Questions

1. For `Stream.<Integer>empty()`, what do `reduce(0, Integer::sum)` and `reduce(Integer::sum)` return? Why do the two return types differ?
2. Why is `Stream.of(2, 3).parallel().reduce(10, Integer::sum)` not a reliable way to compute `10 + 2 + 3`?
3. Which combining operation is suitable for `reduce` in both sequential and parallel execution: addition, subtraction, or string concatenation? Does string concatenation need to be commutative?
4. With all negative values, why can `reduce(0, Integer::max)` fail the intended goal?
5. For joining millions of strings, should you use `reduce("", String::concat)` or `Collectors.joining`?

**Suggested answers:** (1) `0` and `Optional.empty()`; the overload with identity always has a default value, while the overload without identity represents absence. (2) `10` is not neutral for addition; parallel branches may start with `identity`. (3) Integer addition and string concatenation are associative, subtraction is not; string concatenation does not need commutativity to be valid with ordered reduction. (4) The value `0` may be greater than all actual elements. (5) `Collectors.joining`, because it uses mutable reduction suited to string concatenation.

## Key Takeaways

- **With identity:** `reduce(identity, accumulator) → T`, an empty Stream returns `identity`. `identity` must be the exact neutral element for the combining operation.
- **Without identity:** `reduce(accumulator) → Optional<T>`, an empty Stream returns `Optional.empty()`. Suitable when absence of data must be recognized.
- **Parallel:** the combining operation must be associative; the accumulator must not depend on external state or mutate the source; do not use an arbitrary identity.
- **Different result type:** there is a three-parameter overload; when you only need to map then sum/max, prefer specialized APIs.
- **Mutable container:** choose `collect` and an appropriate collector instead of mutating an object inside `reduce`.

### Supported Java API References

- [Oracle Java SE 25 — `Stream.reduce`, all three overloads](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 25 — `java.util.stream`: reduction, associativity, and mutable reduction](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html)
- [Oracle Java SE 25 — `Collectors.joining`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html)