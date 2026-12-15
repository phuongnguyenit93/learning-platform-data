# Arrays.parallelPrefix and Associative Accumulation in Java

`java.util.Arrays.parallelPrefix(...)` is an API introduced in **Java 8 and still applicable in current Java**. It transforms an array into a sequence of **cumulative prefix results** (*inclusive prefix scan*) using a binary operation, utilizing parallel processing when appropriate. The elements of the array **are mutated in place**, rather than returning a new array.

For example, with the initial array:

~~~text
[2, 1, 0, 3]
~~~

and addition, the result is:

~~~text
[2, 3, 3, 6]
~~~

Because the `i`-th element of the result represents adding elements **from the start of the array up to `i` itself**. For the accumulation to be split and combined across multiple threads while retaining a deterministic meaning, the operation must **be associative and side-effect-free**. That **does not mean** commutativity, does not make integer overflow safe, and does not eliminate `double` rounding error.

This lesson explains the mechanism, whole-array vs. range variants, suitable operators, parallel grouping of computations, numeric and object data, API limits, testing, and performance design.

## 1. What Is a Prefix Scan?

Given an initial array `a[0], a[1], ..., a[n-1]` and an associative binary operation `op(left, right)`.

After calling:

~~~java
Arrays.parallelPrefix(a, op);
~~~

the result at each position has the **inclusive prefix** meaning:

~~~text
a[0]  = original[0]
a[1]  = op(original[0], original[1])
a[2]  = op(op(original[0], original[1]), original[2])
...
a[i]  = accumulation of original elements from 0 to i
~~~

This is a **mathematical specification of meaning**, not a description of the actual call order of `op` in the parallel algorithm. When the operation is associative, different parenthesizations over the same element order yield the same result under that operation.

### 1.1. Step-by-Step Accumulation Example

~~~text
Original array:  [2, 1, 0, 3]
Prefix 0:         2              = 2
Prefix 1:         2 + 1          = 3
Prefix 2:         2 + 1 + 0      = 3
Prefix 3:         2 + 1 + 0 + 3  = 6
Result array:    [2, 3, 3, 6]
~~~

Java:

~~~java
int[] amounts = {2, 1, 0, 3};
Arrays.parallelPrefix(amounts, Integer::sum);
System.out.println(Arrays.toString(amounts));
// [2, 3, 3, 6]
~~~

This is a **code snippet running inside a method** with `import java.util.Arrays;`. `Integer::sum` matches `IntBinaryOperator`. `parallelPrefix` returns `void` and mutates `amounts` directly.

### 1.2. Inclusive vs. Exclusive Scan

`Arrays.parallelPrefix` produces an **inclusive scan**: the first result element is **the first source element**, without inserting an initial identity value.

Addition example:

~~~text
Original data:     [2, 1, 0, 3]
Inclusive prefix:  [2, 3, 3, 6]
Exclusive prefix:  [0, 2, 3, 3]  (if identity = 0 is chosen)
~~~

An **exclusive prefix** in this example is the sum of elements **preceding** the current position. `Arrays.parallelPrefix` **has no identity parameter** and **does not automatically produce an exclusive result**. If an application needs an exclusive prefix, you must construct it with your own rule, such as filling index 0 with the identity and shifting the inclusive prefixes; you cannot treat the API output directly as exclusive.

An operation like `Math.max` often has no single obvious identity fitting all data domains; an inclusive scan is convenient because it starts directly from the first element.

## 2. Supported Overloads

`Arrays.parallelPrefix` has the following main forms:

| Array type | Whole array | Range only |
|---|---|---|
| `int[]` | `parallelPrefix(int[], IntBinaryOperator)` | Add `fromIndex, toIndex` before operator |
| `long[]` | `parallelPrefix(long[], LongBinaryOperator)` | Add `fromIndex, toIndex` before operator |
| `double[]` | `parallelPrefix(double[], DoubleBinaryOperator)` | Add `fromIndex, toIndex` before operator |
| `T[]` (object array) | `parallelPrefix(T[], BinaryOperator<T>)` | Add `fromIndex, toIndex` before operator |

These overloads have existed since Java 8. Current Java still uses them directly.

Usage syntax:

~~~java
Arrays.parallelPrefix(ints, Integer::sum);
Arrays.parallelPrefix(ints, fromIndex, toIndex, Integer::sum);

Arrays.parallelPrefix(longs, Long::sum);
Arrays.parallelPrefix(longs, fromIndex, toIndex, Long::sum);

Arrays.parallelPrefix(doubles, Double::sum);
Arrays.parallelPrefix(doubles, fromIndex, toIndex, Double::sum);

Arrays.parallelPrefix(objects, binaryOperator);
Arrays.parallelPrefix(objects, fromIndex, toIndex, binaryOperator);
~~~

These are **syntax templates**, assuming arrays and variables are declared with valid types. The corresponding functional interfaces live in `java.util.function`: `IntBinaryOperator`, `LongBinaryOperator`, `DoubleBinaryOperator`, and `BinaryOperator<T>`.

**There are no direct overloads for `byte[]`, `short[]`, `char[]`, `float[]`, or `boolean[]`.** If the source has one of those types, the right option is converting the data to a supported array type when business rules allow, or writing your own prefix algorithm on the original type. Do not cast `float[]` to `double[]`: those are incompatible array types.

Conversions not permitted by the API remain compile-time type errors; `parallelPrefix` does not automatically box primitive arrays into `T[]`.

## 3. Computing Prefix Within a Range [fromIndex, toIndex)

The bounded overload processes only a **half-open** segment:

~~~java
Arrays.parallelPrefix(array, fromIndex, toIndex, op);
~~~

Rules:

- `fromIndex` is **inclusive**.
- `toIndex` is **exclusive**.
- The first element of **the segment** becomes the accumulation starting point: `array[fromIndex]`.
- The result at `fromIndex + 1` is computed from the original elements at `fromIndex` and `fromIndex + 1`.
- Positions **outside the segment** remain unchanged.
- **Do not add the value at `fromIndex - 1`** into the new segment. That would be a different accumulation rule, not the contract of this overload.

Example:

~~~java
int[] values = {100, 2, 1, 3, 200};
Arrays.parallelPrefix(values, 1, 4, Integer::sum);

System.out.println(Arrays.toString(values));
// [100, 2, 3, 6, 200]
~~~

Index breakdown:

~~~text
Index:    0     1  2  3    4
Before: 100  |  2  1  3 | 200
              +----------------+
               Range [1,4)
Prefix:       [2, 3, 6]
After:  100  |  2  3  6 | 200
~~~

Indices 0 and 4 are unchanged. `100` **does not participate in summing** segment `[1,4)`. Even if the initial array already held prefixes from an earlier segment, a new call does not automatically join two segments into one whole-array prefix.

### 3.1. Valid and Invalid Bounds

Given `int[] a` of length `n`:

| Bounds | Meaning | Effect |
|---|---|---|
| `[0, n)` | Whole array | Accumulates entire array |
| `[2, 5)` when `n >= 5` | Positions 2, 3, 4 | Modifies only this segment |
| `[k, k)` when `0 <= k <= n` | Empty segment | Array unchanged |
| `[k, k+1)` when bounds valid | Single element | That element stays unchanged |
| `[n, n)` | Empty segment at end | Valid, unchanged |
| `fromIndex > toIndex` | Reversed bounds | `IllegalArgumentException` |
| `fromIndex < 0` | Negative index | `ArrayIndexOutOfBoundsException` |
| `toIndex > n` | End bound past array | `ArrayIndexOutOfBoundsException` |

If you want to process the **entire** array of length `n`, the bounds must be `[0,n)`, not `[0,n-1)`. In programming terms, `n` is the length, whereas `n-1` is the index of the last element.

When bounds come from users, check `0 <= from <= to <= array.length` **before** calling. If computing the end bound via `from + count`, avoid `int` overflow: verify `from >= 0`, `count >= 0`, and `count <= array.length - from` (after checking `from <= array.length`) before adding.

### 3.2. Two Range Calls Do Not Automatically Equal Whole-Array Prefix

Example:

~~~java
int[] separate = {1, 2, 3, 4};
Arrays.parallelPrefix(separate, 0, 2, Integer::sum);
Arrays.parallelPrefix(separate, 2, 4, Integer::sum);
// [1, 3, 3, 7], not [1, 3, 6, 10]
~~~

This snippet runs inside a method. Each call starts its prefix from the beginning of **that call's segment**; the second calculation does not use the sum from the first segment.

If a whole-array prefix is needed, invoke the whole-array overload once or design a mathematically valid segment-prefix merge algorithm. Do not simply split the array and assume independent calls will carry state across boundaries.

## 4. What Is an "Associative Accumulation"?

Two parenthesizations of an operation `op` are considered equivalent if:

~~~text
op(op(a, b), c) = op(a, op(b, c))
~~~

for all valid elements in the handled domain. This is **associativity**.

Associativity allows a parallel algorithm to **partition the array into groups**, compute partial results, and combine groups differently while preserving the exact meaning of every prefix.

Arithmetic addition example:

~~~text
(2 + 1) + 3 = 2 + (1 + 3) = 6
~~~

`max` example:

~~~text
max(max(3, 1), 4) = max(3, max(1, 4)) = 4
~~~

`Arrays.parallelPrefix` does not promise to invoke the operator in the same temporal order or parenthesization as a loop. Therefore, **you cannot infer the call count or exact callback order** simply from output positions.

### 4.1. Associative Does NOT Mean Commutative

**Commutative** means swapping two operands leaves the result unchanged: `op(a,b) == op(b,a)`.

`String::concat` is an example that is **associative but not commutative**:

~~~text
("A" + "B") + "C" = "A" + ("B" + "C") = "ABC"
"A" + "B" = "AB" but "B" + "A" = "BA"
~~~

Java:

~~~java
String[] steps = {"A", "B", "C"};
Arrays.parallelPrefix(steps, String::concat);

// [A, AB, ABC]
~~~

The snippet assumes `import java.util.Arrays`. Prefixes always preserve the source's element order: `"A"`, then `"AB"`, then `"ABC"`. The API **does not require a commutative operator**, and it is never permitted to swap element order into `"BA"` while combining prefixes. What is required is associativity and no side effects.

### 4.2. Suitable and Unsuitable Operations

| Operator | Associative? | Notes |
|---|---|---|
| `int`/`long` addition under Java overflow rules | Yes modulo integer width | Can still overflow, producing wrong mathematical sums out of range |
| `int`/`long` multiplication under overflow rules | Yes modulo integer width | Overflows easily, do not use if exact integer products are needed |
| `Math.max` / `Math.min` on `int`/`long` | Yes | Computes running min/max along prefixes |
| Bitwise OR/AND/XOR on integers | Yes | Tracks flags, merges prefix bitmasks |
| Immutable string concatenation `String::concat` | Yes | Preserves order, though can allocate many intermediate strings |
| `BigInteger::add` | Yes | Arbitrary-precision exact integer sum; uses object array |
| Subtraction or division | No | Result depends on grouping |
| `double` addition | **Not strictly associative** due to rounding | Parallel result may diverge from sequential |
| Operator mutating shared state | Violates side-effect-free requirement | Can race and yield unpredictable results |

Distinguish **operator associativity under Java type rules** from **business-domain correctness**. Although integer addition with overflow remains associative modulo word size, the result may be a negative number that makes no sense for inventory counts. A consistently running algorithm does not mean it is valid in the real data domain.

### 4.3. Why Cannot Subtraction Be Used for Parallel Prefix?

Suppose:

~~~text
a = 10, b = 3, c = 2

(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

The two results differ. If you pass `(a,b) -> a-b` to `parallelPrefix`, the result **has no contract equivalence to a sequential accumulation loop** because the operator is non-associative. Do not test a few small arrays, see it "look right", and conclude the code is safe when data scales up and the library uses parallel groups.

**An operation merely "seeming associative" on small inputs is not enough.** You must prove associativity across the entire input domain and real arithmetic conditions, or pick a sequential strategy with deterministic ordering if the problem genuinely requires a non-associative calculation.

## 5. Typical Accumulation Patterns

### 5.1. Running Sum

~~~java
int[] sales = {2, 1, 0, 3};
Arrays.parallelPrefix(sales, Integer::sum);
// [2, 3, 3, 6]
~~~

Meaning: each position is the **sum of all amounts from the start of the array up to that position**. Useful in cumulative total reports, converting incremental data into cumulative series, or preparing range-sum queries.

If totals can exceed `Integer.MAX_VALUE`, **do not stick with `int[]` just because individual elements are `int`**: convert to `long[]` *before accumulating*, and if totals can exceed `long`, consider `BigInteger[]`.

### 5.2. Running Max/Min

~~~java
int[] peaks = {3, 1, 4, 2};
Arrays.parallelPrefix(peaks, Math::max);
// [3, 3, 4, 4]
~~~

Each position is the maximum value observed from the start of the segment. `Math::min` works similarly for cumulative minimums. Both min and max on integers are associative and do not require sorting the array beforehand.

### 5.3. Cumulative Bitmask

~~~java
int[] flags = {1, 2, 4, 8};
Arrays.parallelPrefix(flags, (left, right) -> left | right);
// [1, 3, 7, 15]
~~~

Each prefix is the set of bits enabled from the start of the source up to that position. Bitwise OR is associative and commutative, fitting well when aggregating status flags. If business logic needs intersection/consensus of bits, bitwise AND is also associative; XOR works for parity states.

These operate at the bit level of `int`; when true/false logic on `boolean[]` is needed, `parallelPrefix` has no primitive boolean overload, so another representation can be used if genuinely needed.

### 5.4. Running Product

~~~java
long[] factors = {2L, 3L, 4L};
Arrays.parallelPrefix(factors, (left, right) -> left * right);
// [2, 6, 24]
~~~

Integer multiplication is associative under Java integer arithmetic, yet `long` overflow can invalidate real-domain results. Do not multiply large factors without an overflow policy.

### 5.5. Ordered Information Concatenation Prefix

~~~java
String[] segments = {"A", "B", "C"};
Arrays.parallelPrefix(segments, String::concat);
// [A, AB, ABC]
~~~

Useful for demonstrating an **associative yet non-commutative** operator. In practice, storing every prefix of a long string sequence can consume significant memory and string-creation time; do not use it at high volume if the problem only needs the single final string. Other suitable data structures can be designed.

## 6. In-Place: The Input Array Is the Result

The contract of `Arrays.parallelPrefix` updates the passed-in array directly. It **does not return a new array**:

~~~java
int[] input = {2, 1, 3};
Arrays.parallelPrefix(input, Integer::sum);
System.out.println(Arrays.toString(input));
// [2, 3, 6]
~~~

Therefore, do not write `int[] result = Arrays.parallelPrefix(...);`: the method returns `void` and cannot be assigned like that.

If you need to keep raw data for multiple queries or comparisons, copy **before** accumulating:

~~~java
int[] source = {2, 1, 3};
int[] prefix = Arrays.copyOf(source, source.length);
Arrays.parallelPrefix(prefix, Integer::sum);

// source = [2, 1, 3]
// prefix = [2, 3, 6]
~~~

`Arrays.copyOf` or `clone()` creates a new array copy. With `T[]`, this is only a **shallow copy**: element objects are still shared. If the operator also mutates an object referenced by both arrays, you no longer preserve independent source data. **Operators should be side-effect-free and respect immutability/ownership**.

After one call, the array now holds **prefixes**, not the original elements. Calling `parallelPrefix` a second time on the same array is generally not idempotent; it accumulates **again over the already-generated prefix sequence**. For instance, a sum prefix of `[2,3,6]` produces `[2,5,11]`, not `[2,3,6]`.

## 7. Special Arithmetic Notes: Overflow and double

### 7.1. int/long Addition Is Associative Yet Still Overflows

Example:

~~~java
int[] numbers = {Integer.MAX_VALUE, 1};
Arrays.parallelPrefix(numbers, Integer::sum);

// [2147483647, -2147483648]
~~~

The second result **is not the exact mathematical sum**; it is `int` overflow. Java does not throw an exception on ordinary `int` addition, and `parallelPrefix` does not turn that addition into big-integer math.

If initial terms are `int` yet sums can exceed `int`, create a `long[]` first:

~~~java
int[] input = {Integer.MAX_VALUE, 1};
long[] widened = Arrays.stream(input)
        .asLongStream()
        .toArray();
Arrays.parallelPrefix(widened, Long::sum);

// [2147483647, 2147483648]
~~~

This snippet sits inside a method with `Arrays` imported. **Widen types before accumulating**: once overflow happens during `int` processing, casting the result to `long` afterward cannot recover the true value.

If sums exceed even `long`, use arbitrary-precision numbers:

~~~java
java.math.BigInteger[] exact = {
        java.math.BigInteger.valueOf(Long.MAX_VALUE),
        java.math.BigInteger.ONE,
        java.math.BigInteger.TEN
};

Arrays.parallelPrefix(exact, java.math.BigInteger::add);
// [9223372036854775807,
//  9223372036854775808,
//  9223372036854775818]
~~~

`BigInteger::add` is an associative operation over arbitrary-size integers and returns a new object. It fits when the application requires **exact integer sums**, in exchange for object allocation and memory overhead.

### 7.2. Do Not Use Math.addExact Assuming Parallel Scan Safety

`Math.addExact` throws `ArithmeticException` when **an intermediate addition** overflows. It catches errors in some algorithms, yet during parallel prefix merging, operations can be grouped differently from a left-to-right loop.

For example, a temporary group might overflow `int` even though the final mathematical sum after adding opposite-sign values remains within `int` range. Thus `Math::addExact` is not a general solution for turning `parallelPrefix` into an "all exact prefix sums" algorithm on every input. When exact integer results independent of grouping are needed, use a wide enough numeric domain such as `BigInteger[]`.

If the application intentionally detects overflow in **a fixed addition sequence**, use a sequential algorithm with `Math.addExact` and document the sequence; do not rely on the unspecified internal ordering of parallel prefix.

### 7.3. Double Is Not Strictly Associative

`double` addition is finite-precision floating-point arithmetic with rounding. In general:

~~~text
(a + b) + c can differ from a + (b + c)
~~~

Accordingly, the documentation for `Arrays.parallelPrefix(double[], op)` explicitly notes that results **may differ from sequential addition** when floating-point operators are not strictly associative. Do not make false promises that every prefix value will have identical result bits across all thread counts, sizes, and JDK versions.

Example with data **exactly representable in binary**:

~~~java
double[] sample = {1.5, 2.0, 3.5};
Arrays.parallelPrefix(sample, Double::sum);
// [1.5, 3.5, 7.0]
~~~

This is a stable-output example, not proof that all `double` additions are associative. With inputs like `0.1`, `0.2`, or very large numbers mixed with very small ones, intermediate values can drift due to rounding. `NaN`, `Infinity`, and signed zero also require explicit input policies.

If monetary amounts must be exact to decimal places, choose an appropriate representation such as integer smallest units in a sufficiently wide range or `BigDecimal[]` with a controlled rounding policy, rather than trusting `parallelPrefix` to fix `double` rounding errors.

## 8. Side-Effect-Free: As Critical as Associativity

The `Arrays.parallelPrefix` documentation states the operator must be **side-effect-free** and associative (with `double` carrying a specific note about floating-point limitations).

This means callbacks **should not**:

- Append data to a shared `ArrayList`.
- Increment a counter as business logic.
- Write logs expecting one line per element or strict ordering.
- Mutate the array currently being processed by `parallelPrefix`.
- Call external side-effecting services, write to databases, or send messages.
- Read mutable state modified by another thread, making the operation inconsistent.

Counter-example:

~~~java
int[] values = {1, 2, 3, 4};
java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

Arrays.parallelPrefix(values, (a, b) -> {
    calls.incrementAndGet(); // Do not use to infer prefix count.
    return a + b;
});
~~~

This code can run, yet it is **an anti-pattern**. Even though `AtomicInteger` avoids data races on the counter, it is still a side effect; grouping strategy and operator call counts must not be treated as a contract for counting elements. **Thread-safe side effects do not make an operator side-effect-free**.

### 8.1. Must the Operator Be Commutative?

No. Element ordering is part of prefix semantics. `String::concat` is non-commutative yet produces `[A, AB, ABC]` properly when input strings are `[A,B,C]`. The operator only needs to be **associative in that order** and produce no side effects.

If an operator needs index information, timestamps, external state, or non-fixed conditions, consider preprocessing the data into independent values before running the prefix. The operator should simply combine two result representations according to a clear rule.

### 8.2. Mutable Objects and Aliasing

With `T[]`, the operator may receive objects also referenced elsewhere. If it mutates `left` and returns `left`, other elements might hold the same reference or another computation branch might access it, causing semantic errors and races.

Prefer immutable types like `String`, `BigInteger`, immutable records/value objects (records are current Java APIs), or a new result instance constructed from the two operands without mutating them. Avoid returning a single mutable object shared across every array slot.

### 8.3. Errors Mid-Computation

If the operator throws an exception after one branch finishes, **do not assume the array is fully rolled back** to its pre-call state. This is an **in-place** operation, not a transaction. Depending on when the exception occurs, part of the array may already be updated.

For critical data, validate beforehand, compute on a copy, and publish the result only after success. Keep protecting the original via copying distinct from other concurrency concerns.

## 9. Standalone Java Example: Multiple Accumulation Styles

Create the file **`ParallelPrefixDemo.java`**. The program runs on **JDK 17+** and uses only still-supported Java APIs with no external libraries. Each example checks a clear contract: inclusive scan, half-open range, running max, bitwise OR, `long` product, `double` on exact-binary values, string concatenation, overflow, `BigInteger`, empty array, singleton array, and index errors.

~~~java
import java.math.BigInteger;
import java.util.Arrays;

public class ParallelPrefixDemo {
    public static void main(String[] args) {
        int[] sums = {2, 1, 0, 3};
        Arrays.parallelPrefix(sums, Integer::sum);
        System.out.println("Sums: " + Arrays.toString(sums));

        int[] partial = {100, 2, 1, 3, 200};
        Arrays.parallelPrefix(partial, 1, 4, Integer::sum);
        System.out.println("Range [1,4): " + Arrays.toString(partial));

        int[] maxes = {3, 1, 4, 2};
        Arrays.parallelPrefix(maxes, Math::max);
        System.out.println("Running max: " + Arrays.toString(maxes));

        int[] flags = {1, 2, 4, 8};
        Arrays.parallelPrefix(flags, (left, right) -> left | right);
        System.out.println("Flags OR: " + Arrays.toString(flags));

        long[] products = {2L, 3L, 4L};
        Arrays.parallelPrefix(products, (a, b) -> a * b);
        System.out.println("Long products: "
                + Arrays.toString(products));

        double[] decimals = {1.5, 2.0, 3.5};
        Arrays.parallelPrefix(decimals, Double::sum);
        System.out.println("Double sums: "
                + Arrays.toString(decimals));

        String[] text = {"A", "B", "C"};
        Arrays.parallelPrefix(text, String::concat);
        System.out.println("Concat: " + Arrays.toString(text));

        String[] textRange = {"start", "a", "b", "c", "end"};
        Arrays.parallelPrefix(textRange, 1, 4, String::concat);
        System.out.println("Text range: "
                + Arrays.toString(textRange));

        int[] overflows = {Integer.MAX_VALUE, 1};
        Arrays.parallelPrefix(overflows, Integer::sum);
        System.out.println("Int overflow: "
                + Arrays.toString(overflows));

        BigInteger[] precise = {
                BigInteger.valueOf(Long.MAX_VALUE),
                BigInteger.ONE, BigInteger.TEN
        };
        Arrays.parallelPrefix(precise, BigInteger::add);
        System.out.println("Exact big sum: "
                + Arrays.toString(precise));

        int[] empty = {};
        long[] single = {7};
        Arrays.parallelPrefix(empty, Integer::sum);
        Arrays.parallelPrefix(single, Long::sum);
        System.out.println("Empty: " + Arrays.toString(empty));
        System.out.println("Single: " + Arrays.toString(single));

        try {
            Arrays.parallelPrefix(partial, 4, 3, Integer::sum);
        } catch (IllegalArgumentException expected) {
            System.out.println("Reversed range rejected");
        }

        try {
            Arrays.parallelPrefix(partial, -1, 3, Integer::sum);
        } catch (ArrayIndexOutOfBoundsException expected) {
            System.out.println("Negative index rejected");
        }

        try {
            Arrays.parallelPrefix(sums,
                    (java.util.function.IntBinaryOperator) null);
        } catch (NullPointerException expected) {
            System.out.println("Null operator rejected");
        }

        System.out.println("Prefix verified: "
                + Arrays.equals(sums, new int[]{2, 3, 3, 6}));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ParallelPrefixDemo.java
java ParallelPrefixDemo
~~~

Verified stdout:

~~~text
Sums: [2, 3, 3, 6]
Range [1,4): [100, 2, 3, 6, 200]
Running max: [3, 3, 4, 4]
Flags OR: [1, 3, 7, 15]
Long products: [2, 6, 24]
Double sums: [1.5, 3.5, 7.0]
Concat: [A, AB, ABC]
Text range: [start, a, ab, abc, end]
Int overflow: [2147483647, -2147483648]
Exact big sum: [9223372036854775807, 9223372036854775808, 9223372036854775818]
Empty: []
Single: [7]
Reversed range rejected
Negative index rejected
Null operator rejected
Prefix verified: true
~~~

**Explanation:**

1. `Sums: [2, 3, 3, 6]`: every position is the sum **including that element itself**.
2. `Range [1,4): [100, 2, 3, 6, 200]`: indices 0 and 4 are unchanged; the accumulation starts at value 2 without adding 100.
3. `Running max` and `Flags OR` respectively use two genuinely associative operations to track running maximums and merge observed bits.
4. `Long products: [2, 6, 24]`: cumulative multiplication, not `sum`.
5. `Double sums: [1.5, 3.5, 7.0]` uses small exactly representable values, without negating rounding warnings for other data.
6. `Concat: [A, AB, ABC]` shows an operator can be **associative yet non-commutative**; `Text range` highlights the segment's fresh starting point.
7. `Int overflow` wraps around to `Integer.MIN_VALUE`, whereas `Exact big sum` keeps exact integers larger than `long`.
8. `Empty` and `Single` keep their data unchanged because there are fewer than two elements to combine; the operator must still be non-null.
9. Invalid bound calls are rejected with `IllegalArgumentException` and `ArrayIndexOutOfBoundsException`, respectively. A null operator is rejected with `NullPointerException`.
10. The `Prefix verified: true` line checks only one concrete result via `Arrays.equals`, without assuming or counting how many times the framework invoked the operator.

The program prints arrays using `Arrays.toString`. Do not print an array directly expecting Java to format the element list automatically.

## 10. Comparison with `for`, `Stream.reduce`, and `parallelSetAll`

### 10.1. A Sequential Loop Can Also Compute Prefixes

Addition example when parallel processing is not needed:

~~~java
int[] input = {2, 1, 0, 3};
int[] output = new int[input.length];
int acc = 0;

for (int i = 0; i < input.length; i++) {
    acc += input[i];
    output[i] = acc;
}
// output = [2, 3, 3, 6]
~~~

This snippet runs inside a method. It **computes sequentially in deterministic order** and keeps the input array intact by writing to a separate array. For addition, identity 0 works. For a general operation, computing an inclusive prefix without an identity requires initializing from the first element when the array is non-empty.

`Arrays.parallelPrefix` can be convenient and leverage parallelism on large arrays, yet is not automatically faster than a small loop. Benchmark with real data and environments.

### 10.2. Reduce Returns One Final Result, Prefix Produces All Intermediate Results

~~~java
int[] values = {2, 1, 0, 3};
int total = Arrays.stream(values).sum(); // 6
~~~

Stream's `sum()`/`reduce()` typically produces **a single aggregate result**. Conversely, `parallelPrefix` keeps **one result per position**:

~~~text
reduce/sum:           6
parallelPrefix:       [2, 3, 3, 6]
~~~

If you only need the final total, there is no need to turn the whole array into prefixes; consider Stream `sum` or a loop with a suitable numeric type. When all cumulative totals are required, prefix is the direct data structure.

`Stream` does not provide a `scan(...)` call equivalent to `Arrays.parallelPrefix` in the commonly used standard Stream API; other libraries or custom pipeline designs may offer it, yet do not replace standard `Arrays` calls with an API unavailable in the target JDK.

### 10.3. ParallelSetAll Differs from parallelPrefix

~~~java
int[] numbers = new int[4];
Arrays.parallelSetAll(numbers, i -> i * 2);
// [0, 2, 4, 6]
~~~

`parallelSetAll` computes **each element's value from its index** independently of preceding elements, whereas `parallelPrefix` combines **the values of prefixes**. The two methods are not interchangeable merely because both share the "parallel" prefix in their names.

`Arrays.parallelSort`, meanwhile, performs **ordering**, not accumulation. If you want an ascending list of values, use sort; if you want a running total, use prefix.

## 11. Performance: When Should You Use parallelPrefix?

In parallel algorithms, data can be split into chunks, accumulated per chunk, and combined with prefix information from earlier chunks. This structure allows many operations to execute in parallel when the operator is associative.

Yet that **does not guarantee it is faster than a sequential loop**:

- **Small arrays**: task-splitting and coordination overhead can exceed parallel benefits.
- **Cheap operators**: e.g., adding `int` on a short array, memory read/write speed may dominate; benchmark before choosing.
- **Expensive operators**: greater potential benefit from multiple cores, provided the operator is thread-safe and side-effect-free.
- **Object arrays**: computation may allocate intermediate objects, raising GC/memory pressure; especially prefixes building many long strings.
- **Busy systems**: CPU resources and parallelism settings affect throughput; speed cannot be inferred from the API name alone.
- **Memory access**: many prefix workloads read/write every element and coordinate chunks; memory bandwidth can be the bottleneck.

The JDK may use ForkJoin tasks and parallel execution mechanisms, yet **there is no guarantee** that a call on a small array will run on a specific number of threads, nor that the operator is invoked exactly once per position.

To benchmark, use an empirical measurement tool like JMH with proper warm-up and inputs; always create **a copy of the input data** for each run because `parallelPrefix` mutates the array in place. If a benchmark loops over the same array already turned into prefixes, later iterations process different data and the comparison becomes meaningless.

## 12. Testing Against the Contract, Not the Scheduler

### 12.1. Test Case Table

| Scenario | Expectation |
|---|---|
| Empty array | Unchanged, no prefixes |
| Single element | That element remains unchanged |
| Whole array, addition | Result at `i` is original sum from 0 to `i` |
| Range `[from,to)` | Outside segment unchanged, inside computed from `from` |
| Empty range `[k,k)` | Array unchanged |
| `from > to` | Throws `IllegalArgumentException` |
| `from < 0` or `to > length` | Throws `ArrayIndexOutOfBoundsException` |
| Null operator | Throws `NullPointerException` |
| Running max | Each prefix is max seen so far |
| String concatenation | Preserves element order, even though operator is non-commutative |
| `int` addition near bounds | Verify modulo overflow or choose a wider type |
| Integer sum beyond `long` | `BigInteger[]` preserves exact results |
| `double` values causing rounding | Use error tolerance policy, do not demand exact bitwise equality with sequential |
| Stateful or side-effecting operator | Redesign operator, do not test a fixed callback order |
| Same array mutated by external thread | No safety assumptions; use ownership/snapshots |
| Operator throws exception | Do not assume array rolls back automatically |

### 12.2. Sequential Oracle for Comparison

For an **associative and side-effect-free** operator, compute a reference result from an **unmodified** original:

~~~java
int[] original = {4, 1, 3, 2};
int[] expected = original.clone();

for (int i = 1; i < expected.length; i++) {
    expected[i] = Integer.sum(expected[i - 1], original[i]);
}

int[] actual = original.clone();
Arrays.parallelPrefix(actual, Integer::sum);

if (!Arrays.equals(expected, actual)) {
    throw new AssertionError("Prefix mismatch");
}
~~~

This code can run inside a method with `Arrays` imported. The reference loop uses the **original** element at `original[i]`, avoiding accidentally reading an already-modified element. Expected output here is `[4,5,8,10]`.

For another general operator, the oracle must follow the same **element order** and associativity contract. For `double`, compare with a tolerance and handle `NaN`/`Infinity` per problem rules; do not always use `Arrays.equals` to enforce exact bitwise equality between parallel and left fold if rounding occurs.

### 12.3. Range Testing

For `[from,to)`:

1. Take a copy of the data before calling.
2. Check positions `i < from` and `i >= to` after the call: they must remain unchanged.
3. For a non-empty segment, position `from` keeps its original element value.
4. For subsequent positions in the segment, compare against an oracle accumulating only from **from** to **i**.
5. Test `from == to`, `to == array.length`, and invalid bounds.

In particular, **do not require the second segment's prefix to include the first segment's sum** unless the application explicitly connects segment totals in a separate step.

### 12.4. Testing Operator Associativity

For a custom operator on a domain type, write representative tests:

~~~java
int left = Math.max(Math.max(3, 1), 4);
int right = Math.max(3, Math.max(1, 4));

if (left != right) {
    throw new AssertionError("max must be associative");
}
~~~

This is a simple snippet. Testing a few samples **does not prove associativity for all inputs**; rely on mathematical properties and the contract of the type and operator. For operators with state or overflow boundaries that vary by grouping, analyze more carefully.

Do not write tests that check only the final total and conclude all prefixes are right: a buggy operator can yield a plausible final total while corrupting intermediate prefixes. Tests must verify **every position**, including ranges.

## 13. Common Mistakes and How to Avoid Them

**Mistake 1 — Confusing `parallelPrefix` with `parallelSort`.** Prefix accumulates elements; it does not sort them. Running max is not sorting either: `[3,3,4,4]` is a prefix-max sequence, not a sorted version of `[3,1,4,2]`.

**Mistake 2 — Using subtraction or division and expecting loop equivalence.** They are non-associative; parallel execution may parenthesize differently. Choose a sequential algorithm or design an associative operator representation.

**Mistake 3 — Requiring the operator to be commutative.** The API only requires associativity and no side effects. `String::concat` is valid for non-null strings and preserves prefix order.

**Mistake 4 — Writing an operator with side effects.** Callbacks may be invoked from multiple threads under arbitrary strategies. Do not write to a DB, mutate shared `Map`/`ArrayList`, or count callbacks as business logic.

**Mistake 5 — Forgetting the method mutates the array in place.** No new array is returned. Clone/copy beforehand if you need to keep original data or prevent callers from seeing mutated state.

**Mistake 6 — Thinking prefixes are exclusive.** The first element is `a[0]`, not zero; there is no identity parameter in current overloads.

**Mistake 7 — Treating the end bound as inclusive.** `parallelPrefix(a, 1, 4, op)` processes only indices 1, 2, 3. Do not include index 4 in the prefix.

**Mistake 8 — Joining two segment prefixes without carrying state.** Two independent range calls do not create a whole-array prefix; a separate merge step is needed for cumulative totals across segments.

**Mistake 9 — Using `int`/`long` for sums that exceed their range.** Primitive addition can still overflow and wrap. Convert to `long` before accumulating if its range suffices; use `BigInteger` if larger exact integers are needed.

**Mistake 10 — Assuming parallel `double` addition is always bitwise identical to sequential addition.** Floating-point math is not strictly associative due to rounding; design tolerances or specialized algorithms/numeric types.

**Mistake 11 — Benchmarking multiple iterations on the same array.** After the first iteration, the input data has already become prefixes. Reset/copy the source before each measurement.

**Mistake 12 — Using `parallelPrefix` on aliased mutable objects with an operand-mutating operator.** This breaks side-effect-free requirements and can cause races. Prefer immutable values or construct new result objects without modifying inputs.

**Mistake 13 — Treating "parallel" as guaranteed fast and multi-threaded.** Performance depends on data size, operator, machine, contention, and overhead; there is no guarantee every call runs across multiple threads.

**Mistake 14 — Assuming the array reverts to its old state if the operator throws.** There is no transactional rollback in the contract; use a copy when data integrity is critical.

## 14. Self-Practice Exercises

1. Given `int[] a = {3, 2, 4, 1}`, predict the result of `Arrays.parallelPrefix(a, Integer::sum)`.
2. Given `int[] a = {50, 2, 3, 4, 60}`, with `Arrays.parallelPrefix(a, 1, 4, Integer::sum)`, do positions outside the segment change? What is the result inside the segment?
3. Why must `(x,y) -> x-y` not be used as a proper parallel prefix operator?
4. Does `String::concat` need to be commutative? Is it associative for non-null strings?
5. Distinguish the outputs of `Arrays.parallelPrefix`, `Arrays.parallelSort`, and `Arrays.parallelSetAll`.
6. If `int[]` contains `Integer.MAX_VALUE` and `1`, what is the second prefix element? How do you preserve the exact mathematical sum?
7. Why can `Double::sum` produce results differing from a loop when datasets are large and vary widely in magnitude?
8. A program needs to keep the original array for another component. What should it do before calling `parallelPrefix`?
9. If range `[4,4)` on a length-6 array is passed, what happens? What about `[5,4)`?
10. Describe a test suite checking **every** prefix for the `Math::max` operator, not just the final value.
11. Why should an operator containing `AtomicInteger.incrementAndGet()` still not be used to count "business operations"?
12. When exact integer sums exceeding `long` limits are needed, which object array and operator should be used?

**Suggested answers:**

1. `[3, 5, 9, 10]`.
2. Indices 0 and 4 stay unchanged; result `[50, 2, 5, 9, 60]`.
3. Because subtraction is non-associative; changing grouping can change the result.
4. It does not need to be commutative; concatenation of non-null strings is associative and preserves element order.
5. Prefix computes cumulative sequence; sort orders elements; setAll computes each element independently by index.
6. Overflows to `Integer.MIN_VALUE`; widen to `long` beforehand or use `BigInteger`.
7. Because `double` addition has rounding error and is therefore not strictly associative.
8. Copy the array beforehand, then run `parallelPrefix` on the copy.
9. `[4,4)` is empty and valid; `[5,4)` has `from` greater than `to`, throwing `IllegalArgumentException`.
10. Loop over each position of the original copy to compute the running max, then compare every element.
11. `AtomicInteger` only protects the count from data races, yet side effects still violate the operator contract; invocation count and timing are not guaranteed.
12. `BigInteger[]` and `BigInteger::add`.

## Takeaways

- `Arrays.parallelPrefix` **computes an inclusive cumulative prefix** and **mutates the array in place**.
- Overloads exist for `int[]`, `long[]`, `double[]`, and `T[]`; both whole-array and `[fromIndex, toIndex)` range variants.
- A range starts its prefix **at `fromIndex`**, without carrying state from preceding elements; outside positions are preserved.
- The operator must be **associative and side-effect-free**. It **does not need to be commutative**; element order is preserved in prefix semantics.
- Integers can overflow; `double` is not strictly associative due to rounding; choose data types and error policies according to business needs.
- Do not assume it is faster than a sequential `for` loop, do not rely on thread/callback counts, and do not mutate the same array elsewhere during computation.

### Official Documentation, Current APIs

- [Oracle Java SE 26 — Arrays.parallelPrefix and overloads](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html)
- [Oracle Java SE 26 — IntBinaryOperator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/IntBinaryOperator.html)
- [Oracle Java SE 26 — LongBinaryOperator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/LongBinaryOperator.html)
- [Oracle Java SE 26 — DoubleBinaryOperator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/DoubleBinaryOperator.html)
- [Oracle Java SE 26 — BinaryOperator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/BinaryOperator.html)
- [Oracle Java SE 26 — BigInteger](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html)
