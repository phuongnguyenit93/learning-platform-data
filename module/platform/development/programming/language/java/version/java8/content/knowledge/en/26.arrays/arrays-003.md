# Arrays.setAll and Index-Based Generator Functions in Java

`Arrays.setAll` is a static method in `java.util.Arrays`, available since **Java 8**, used to **assign all elements of an existing array** using a generator function based on **index**. Instead of writing a manual `for` loop and computing `array[i] = ...`, you express the initialization rule with a lambda that receives `i` and returns the value to place at that position.

~~~java
int[] squares = new int[5];
Arrays.setAll(squares, i -> i * i);
// squares = [0, 1, 4, 9, 16]
~~~

In the expression `i -> i * i`, `i` is the **index**, starting at 0, **not the old value** currently in the array. The call mutates the `squares` array directly and returns `void`, without creating or returning a new array.

`Arrays.setAll` and `Arrays.parallelSetAll` remain current APIs in modern Java. This lesson focuses on the index-based generator mechanism, the four overloads, primitive and reference types, correctness, exception handling, multidimensional arrays, comparing with `Arrays.fill`/`IntStream`, and limitations when using the parallel version. All primary examples are Java 8 compatible and runnable on JDK 17+.

## 1. Understanding the Meaning of the Generator

For an array of length `n`, the goal in terms of results is:

~~~text
array[0]     = generator(0)
array[1]     = generator(1)
...
array[n - 1] = generator(n - 1)
~~~

A **generator** is a function taking an `int` index and returning the value to assign at that position. Characteristics:

- Indices start at **0** and valid positions end at `array.length - 1`.
- `setAll` applies the generator to produce values for **every position** in the existing array, not just elements that are currently 0 or null.
- The array is **the output object mutated in place** (*in-place*); the method returns `void`.
- `setAll` does not change the array's **length**. To get an array of a different size, create a new array.
- For an empty array, there are no positions to assign, so the generator is not invoked for any element.
- The generator must be valid and non-null; the callback can throw an error if its own internal logic throws one.
- For ease of testing and switching to `parallelSetAll`, design `generator(i)` to depend only on `i` and input data that **does not change** during generation.

An important point: the generator **does not receive the element value** like `map(value -> ...)`. If you write:

~~~java
int[] numbers = {10, 20, 30};
Arrays.setAll(numbers, i -> i * 2);
// Result: [0, 2, 4], NOT [20, 40, 60].
~~~

This is a standalone illustrative expression, requiring `import java.util.Arrays;` when used in a Java class. The old array values are overwritten. If you want to transform **old values**, design another operation or explicitly read the needed values safely, instead of assuming the generator automatically receives the old element.

## 2. The Four Overloads of `Arrays.setAll`

Java provides the following exact common overloads:

| Array type | Signature | Functional interface receiving index |
| --- | --- | --- |
| Reference array `T[]` | `<T> void setAll(T[] array, IntFunction<? extends T> generator)` | `IntFunction<? extends T>` |
| `int[]` | `void setAll(int[] array, IntUnaryOperator generator)` | `IntUnaryOperator` |
| `long[]` | `void setAll(long[] array, IntToLongFunction generator)` | `IntToLongFunction` |
| `double[]` | `void setAll(double[] array, IntToDoubleFunction generator)` | `IntToDoubleFunction` |

All four have existed since **Java 8** and still work on modern JDKs. There are no direct `Arrays.setAll(byte[])`, `short[]`, `char[]`, `boolean[]`, or `float[]` overloads. For those types, you can use an indexed loop or `IntStream.range(0,n)` to assign as needed, while paying attention to proper casting.

### 2.1. `int[]` and `IntUnaryOperator`

~~~java
int[] even = new int[5];
Arrays.setAll(even, index -> index * 2);
// [0, 2, 4, 6, 8]
~~~

The function takes an `int` (index) and returns an `int`. `IntUnaryOperator` has the abstract method `applyAsInt(int operand)`. The lambda `index -> index * 2` is automatically inferred by Java from the overload's parameter type.

### 2.2. `long[]` and `IntToLongFunction`

~~~java
long[] squares = new long[4];
Arrays.setAll(squares, index ->
    (long) (index + 1) * (index + 1)
);
// [1, 4, 9, 16]
~~~

The input to the function **is still `int`** because Java array indices are `int`, while the return value is `long`. Casting `(long)` **before multiplying** avoids `int` multiplication overflow prior to assigning into `long` when indices are large.

Common mistake:

~~~java
// COUNTER-EXAMPLE when index is large: multiplying as int then casting.
(long) (index * index)

// Better: cast one operand before multiplying.
(long) index * index
~~~

These are illustrative expressions; `index` must be declared in scope. Use `Math.multiplyExact` or bounds checks if business logic needs to fail when the result exceeds the `long` range.

### 2.3. `double[]` and `IntToDoubleFunction`

~~~java
double[] fractions = new double[4];
Arrays.setAll(fractions, index -> index / 4.0);
// [0.0, 0.25, 0.5, 0.75]
~~~

The function takes an `int` index and returns a `double`. Write `index / 4.0` to perform floating-point division. If you write `index / 4`, Java performs **integer division** first, e.g. `1 / 4 == 0`, and then converts 0 to `0.0`; the result is no longer as desired.

### 2.4. `T[]` and `IntFunction<? extends T>`

~~~java
String[] labels = new String[3];
Arrays.setAll(labels, index -> "item-" + (index + 1));
// [item-1, item-2, item-3]
~~~

For reference arrays, the generator's result is an object or reference value compatible with `T`. Other valid examples:

~~~java
Integer[] ids = new Integer[3];
Arrays.setAll(ids, index -> 100 + index);

String[] optionalLabels = new String[3];
Arrays.setAll(optionalLabels, index ->
    index == 1 ? null : "A" + index
);
// [A0, null, A2]
~~~

`Integer[]` uses the reference-array overload and may incur boxing of `int` values. `String[]` can also hold `null` if the data policy permits; unlike primitive arrays, reference arrays can store null references. If the generator produces an object incompatible with the actual runtime element type of the array, assignment can cause `ArrayStoreException`; types should be defined clearly from the start.

## 3. How Does `setAll` Differ from a `for` Loop?

The following two approaches have the same outcome if the generator is pure and has no side effects:

~~~java
int[] a = new int[5];

for (int i = 0; i < a.length; i++) {
    a[i] = i * i;
}
~~~

~~~java
int[] b = new int[5];
Arrays.setAll(b, i -> i * i);
~~~

Both produce `[0,1,4,9,16]`. `setAll` is advantageous when the index-based rule is simple and can be passed as a lambda or method reference. A `for` loop remains completely appropriate when multi-step logic, detailed error handling, updating a subrange, or explicit sequential dependency on previous elements is required.

**The choice is not "for loops are obsolete, lambdas are right".** Both are valid programming styles in modern Java. `setAll` leans toward describing a value rule by index; a `for` loop can be easier to read for algorithms with sequential state.

### Using a Predefined Function as a Generator

~~~java
static int squareIndex(int i) {
    return i * i;
}

// Inside a method:
int[] data = new int[5];
Arrays.setAll(data, MyClass::squareIndex);
~~~

This is illustrative code, where `MyClass` is just the class name containing the `static` method. A method reference taking `int` and returning `int` satisfies `IntUnaryOperator`. If the function is used in multiple places, extracting it into its own method can improve readability, unit testing, and reuse.

### Reading Unchanged External Data

~~~java
final int step = 3;
int[] multiples = new int[4];
Arrays.setAll(multiples, i -> (i + 1) * step);
// [3, 6, 9, 12]
~~~

Lambdas can capture local variables that are `final` or *effectively final* (not reassigned after initialization). For configuration modified by another thread, ownership and synchronization must be designed; merely using a lambda does not automatically make shared data thread-safe.

## 4. Initializing from a Source Array: Using Index to Look Up Data

An application often needs to compute target values from an **existing source array**:

~~~java
int[] prices = {10, 20, 30};
int[] withTax = new int[prices.length];

Arrays.setAll(withTax, i -> prices[i] + 2);
// withTax = [12, 22, 32]
// prices  = [10, 20, 30]
~~~

The generator receives `i` and explicitly accesses `prices[i]`. This is a transparent way to transform source data while **keeping the source array intact**. An important condition is `prices.length == withTax.length` (or another handling policy) so every `prices[i]` access is valid.

If the generator accesses out of bounds, `ArrayIndexOutOfBoundsException` may be thrown and the target array may already have been written at some earlier positions. Therefore, verify lengths or mapping rules before starting.

**Do not confuse** with:

~~~java
Arrays.setAll(prices, i -> prices[i] + 2);
~~~

This overwrites **`prices` itself**. With sequential `setAll` and a formula reading only `prices[i]` at the same index, the code may yield the expected result; however, when you want to preserve the input or have cross-element dependencies, use a separate target array. Do not design generators that depend on changing state across multiple indices if you might later switch to `parallelSetAll`.

## 5. `Arrays.fill` vs. `Arrays.setAll`: Same Value or Index-Based?

`Arrays.fill` sets **one value for every position**; `Arrays.setAll` computes **each position by index**.

~~~java
int[] same = new int[4];
Arrays.fill(same, 7);
// [7, 7, 7, 7]

int[] different = new int[4];
Arrays.setAll(different, i -> i + 7);
// [7, 8, 9, 10]
~~~

If the generator does not use the index, both can produce the same values:

~~~java
Arrays.setAll(different, i -> 7);
~~~

However, `Arrays.fill(different, 7)` is usually clearer in intent when simply setting a constant. When each element must vary by position, `setAll` expresses the intent more accurately.

### Warning About Mutable Objects When Using `Arrays.fill`

~~~java
StringBuilder[] shared = new StringBuilder[2];
Arrays.fill(shared, new StringBuilder("X"));

// shared[0] and shared[1] reference the SAME object.
boolean sameRef = shared[0] == shared[1]; // true

StringBuilder[] distinct = new StringBuilder[2];
Arrays.setAll(distinct, i -> new StringBuilder("X"));

boolean differentRefs = distinct[0] != distinct[1]; // true
~~~

`fill` repeats the same **reference** to a single `StringBuilder`; it does not invoke the constructor multiple times. With `setAll` and a `new StringBuilder(...)` expression inside the generator, each position gets a separate instance. This is a meaningful difference when creating per-slot buffers, lists, or mutable objects.

Do not conclude that `setAll` always creates distinct objects: if the generator intentionally returns **the same pre-created instance**, positions can still share references. Independence comes from the **generator logic**, not a magical property of the API.

## 6. Empty Arrays, Sizes, Numeric Types, and Edge Cases

### 6.1. Empty Arrays

~~~java
int[] empty = new int[0];
Arrays.setAll(empty, i -> i * 10);
// empty.length remains 0; no elements generated.
~~~

If a counter were incremented inside the generator, the call count for **no elements** would still be 0. Even so, the passed generator must be valid; do not pass a null generator assuming parameter checks will be skipped because the array is empty.

### 6.2. Zero-Based Indexing

~~~java
String[] codes = new String[3];
Arrays.setAll(codes, i -> "code-" + (i + 1));
// [code-1, code-2, code-3]
~~~

If you want one-based labels, add 1 manually. Do not confuse index `i=0` with the 1st label or the old value at that position.

### 6.3. Length Does Not Grow Automatically

~~~java
int[] existing = {4, 5, 6};
Arrays.setAll(existing, i -> 100 + i);
// existing.length == 3; [100, 101, 102]
~~~

To add another slot, you must allocate a different array and decide how to copy/initialize values.

### 6.4. Numeric Overflow

~~~java
int[] large = new int[3];
Arrays.setAll(large, i -> i * 1_000_000_000);
~~~

At `i=2`, `2_000_000_000` still fits in `int`; when the index is large enough to exceed the `int` range, the multiplication can overflow. Array indices are `int`, which does not mean value calculations always fit in `int`.

If you want to generate large values, use `long[]` and cast properly before multiplication:

~~~java
long[] largeLong = new long[4];
Arrays.setAll(largeLong, i -> (long) i * 1_000_000_000L);
// [0, 1000000000, 2000000000, 3000000000]
~~~

Or use `Math.multiplyExact` to throw an error when the multiplication exceeds the needed range. Numeric type selection must match real data; `setAll` does not automatically check for overflow in the generator expression.

## 7. Two-Dimensional Arrays and Per-Row Initialization

In Java, `int[][]` is **an array of references to `int[]`**, not a forced rectangular matrix block. `Arrays.setAll` on the outer array uses the **`T[]`** overload with `T = int[]`: the generator receives the **row index** and returns an `int[]`.

~~~java
int[][] matrix = new int[2][];

Arrays.setAll(matrix, row -> {
    int[] cells = new int[3];
    Arrays.setAll(cells, col -> row * 10 + col);
    return cells;
});

// [[0, 1, 2], [10, 11, 12]]
~~~

The two steps are meaningful:

1. `Arrays.setAll(matrix, row -> ...)` creates a new row for each `row`.
2. `Arrays.setAll(cells, col -> ...)` generates each column's value in that row.

**Do not use `Arrays.fill(matrix, new int[3])`** if each row must be independent: all rows will point to the same `int[]` object. When one cell is modified, every row sharing that array sees the change.

If rows need different column counts (*jagged array*):

~~~java
int[][] staircase = new int[3][];
Arrays.setAll(staircase, row -> {
    int[] cells = new int[row + 1];
    Arrays.setAll(cells, col -> row + col);
    return cells;
});

// [[0], [1, 2], [2, 3, 4]]
~~~

For multidimensional arrays, use `Arrays.deepToString(matrix)` to print nested contents. `Arrays.toString(matrix)` only displays the row array references in implementation string form, not a readable matrix.

## 8. Assigning Only Part of an Array: No `setAll(from,to)` Overload

`Arrays.setAll` processes **the entire array**. It has no overload accepting `fromIndex` and `toIndex` like some other `Arrays` methods.

If you only want to assign positions in the half-open interval `[from, to)`, use a `for` loop or `IntStream.range`:

~~~java
int[] values = {7, 7, 7, 7, 7};

IntStream.range(1, 4)
    .forEach(i -> values[i] = i * 10);

// values = [7, 10, 20, 30, 7]
~~~

This is illustrative; it requires `import java.util.stream.IntStream;`. `range(1,4)` contains indices **1, 2, 3**, excluding 4.

When `from`/`to` are supplied by users, check:

- `0 <= from <= to <= array.length`.
- The computation rule does not access out of bounds on source arrays.
- Elements outside the half-open interval remain unchanged.

When you only need to fill the same constant in an array segment, `Arrays.fill(array, fromIndex, toIndex, value)` has its own overload and is usually shorter. When you need an index-based function over a segment, `IntStream.range` or a `for` loop is clear.

## 9. `parallelSetAll`: Same Indexed Result, Different Execution

Java 8 also introduced `Arrays.parallelSetAll` with **four corresponding overloads**: `T[]`, `int[]`, `long[]`, `double[]`. Instead of executing the generator sequentially, it allows elements to be computed **in parallel**, without promising the invocation order across indices.

~~~java
int[] result = new int[6];

Arrays.parallelSetAll(result, i -> i * i);
// [0, 1, 4, 9, 16, 25]
~~~

Because `i -> i*i` is a **pure** function, the final elements still match each index regardless of which worker processes which index first. Stable output does not prove a stable execution order.

### 9.1. Generators Must Be Safe for Parallel Execution

Avoid shared mutable state:

~~~java
// COUNTER-EXAMPLE: unsafe and does not preserve index -> value relationship.
int[] result = new int[5];
int[] counter = {0};

Arrays.parallelSetAll(result, i -> counter[0]++);
~~~

`counter[0]++` is a non-atomic read-increment-write operation. Multiple threads can lose updates, and even if switched to `AtomicInteger` to prevent races, distributing values to indices would depend on task scheduling, **not an index-based rule**. If you want `[0,1,2,3,4]`, write `i -> i`.

Avoid generators depending on values **being modified at other indices**:

~~~java
// COUNTER-EXAMPLE with parallel: current index depends on previous index.
int[] data = {1, 1, 1, 1};
Arrays.parallelSetAll(data, i ->
    i == 0 ? data[0] : data[i - 1] + 1
);
~~~

When a task computes position 3 before position 2, the result may not match a sequential accumulation algorithm. If a prefix sum is wanted, use a dedicated algorithm with the proper contract, such as `Arrays.parallelPrefix` when the operator meets requirements, or an explicit sequential loop. Do not disguise a computation with cross-element dependencies as an independent index-based initialization and expect automatic synchronization.

### 9.2. Do Not Assume Parallel Execution Is Faster

`parallelSetAll` has overhead for splitting work, scheduling, completion synchronization, and using multiple cores/memory bandwidth. For small arrays or very light generators, `Arrays.setAll` or a `for` loop can often be faster. For sufficiently large arrays and CPU-heavy generators, parallelism **has the potential** to help, but it must be measured on real workloads.

**Selection criteria:** use `parallelSetAll` when the generator is independent, has no side effects outside the target array, and benchmark data demonstrates a performance benefit. Do not use it merely because the name contains "parallel". When work involves I/O or updating external services, uncontrolled parallel initialization can cause contention or resource exhaustion.

### 9.3. Do Not Share an Array Being Written as a Snapshot

Although once `parallelSetAll` returns to the caller, the caller can safely use the result, **other** threads reading the array concurrently while the operation is running may observe some positions updated and others still old. A `setAll`/`parallelSetAll` call **is not an atomic transaction for the whole array**.

If you need to publish a fully initialized result to other threads, a simple approach is to build a **new array**, complete the operation, and then publish the reference using an appropriate safe publication mechanism (e.g. a `volatile` field or lock/executor by design). Do not pass a partially initialized array to multiple threads.

## 10. Exceptions: The Array May Be Partially Modified

According to the API contract, if the generator throws an exception in `Arrays.setAll`, the exception is propagated to the caller and **the array is left in an indeterminate state**. There is no default rollback mechanism.

~~~java
int[] output = {9, 9, 9, 9};

try {
    Arrays.setAll(output, i -> {
        if (i == 2) {
            throw new IllegalArgumentException("bad index");
        }
        return i;
    });
} catch (IllegalArgumentException ex) {
    System.out.println("failure=" + ex.getClass().getSimpleName());
}

// Do not assume output is still [9, 9, 9, 9],
// nor rely on a specific intermediate state as a contract.
~~~

This snippet is illustrative; `import java.util.Arrays` is required if used separately. `parallelSetAll` can also throw an unchecked exception if the generator fails, leaving the array in an indeterminate state; the exception is propagated to the caller, and **do not rely on which order of elements was updated**.

If you need an "all new results, or keep old results" guarantee, use a **temporary array**:

~~~java
int[] next = new int[output.length];
Arrays.setAll(next, i -> generateValue(i));

// Only after success, swap the reference
// where state is managed (with proper synchronization if multithreaded).
output = next;
~~~

This snippet is **illustrative code**, where `generateValue` is an application-defined method and `output` is an assignable variable. For a reference variable shared across threads, simply assigning the reference does not make all accesses safe; use an appropriate publication/synchronization mechanism.

### Other Exceptions

- `NullPointerException`: null generator; a null array also cannot be used validly.
- `ArrayIndexOutOfBoundsException`: can be caused by the generator accessing another source array with an invalid index.
- `ArithmeticException`: can occur in the generator, e.g. integer division by 0 or `Math.multiplyExact` detecting overflow.
- `ArrayStoreException`: the actual runtime reference array does not accept the object returned by the generator.
- Business exceptions from the generator itself: must be handled by the caller or validated beforehand.

**Do not use `setAll` where rollback is required without a temporary-array replacement strategy.** For critical data, whole-array consistency can be more important than concise syntax.

## 11. Complete Java Example: Four Overloads, 2D Array, Subrange, and Parallel

Save the entire code below into **`ArraysSetAllDemo.java`**. The code only uses APIs available since Java 8; compile and run with JDK 17+.

~~~java
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

public class ArraysSetAllDemo {

    public static void main(String[] args) {
        int[] even = new int[5];
        Arrays.setAll(even, i -> i * 2);
        System.out.println("even=" + Arrays.toString(even));

        long[] longSquares = new long[4];
        Arrays.setAll(longSquares, i ->
                (long) (i + 1) * (i + 1));
        System.out.println(
                "longSquares=" + Arrays.toString(longSquares));

        double[] quarters = new double[4];
        Arrays.setAll(quarters, i -> i / 4.0);
        System.out.println(
                "quarters=" + Arrays.toString(quarters));

        String[] labels = new String[3];
        Arrays.setAll(labels, i -> "item-" + (i + 1));
        System.out.println("labels=" + Arrays.toString(labels));

        String[] nullable = new String[3];
        Arrays.setAll(nullable, i -> i == 1 ? null : "A" + i);
        System.out.println(
                "nullable=" + Arrays.toString(nullable));

        int[] source = {10, 20, 30};
        int[] withTax = new int[source.length];
        Arrays.setAll(withTax, i -> source[i] + 2);
        System.out.println(
                "withTax=" + Arrays.toString(withTax));
        System.out.println(
                "source=" + Arrays.toString(source));

        int[][] matrix = new int[2][];
        Arrays.setAll(matrix, row -> {
            int[] cells = new int[3];
            Arrays.setAll(cells, col -> row * 10 + col);
            return cells;
        });
        System.out.println(
                "matrix=" + Arrays.deepToString(matrix));

        int[] parallelSquares = new int[6];
        Arrays.parallelSetAll(parallelSquares, i -> i * i);
        System.out.println("parallelSquares="
                + Arrays.toString(parallelSquares));

        int[] subset = {7, 7, 7, 7, 7};
        IntStream.range(1, 4)
                .forEach(i -> subset[i] = i * 10);
        System.out.println(
                "subset=" + Arrays.toString(subset));

        StringBuilder[] shared = new StringBuilder[2];
        Arrays.fill(shared, new StringBuilder("X"));

        StringBuilder[] distinct = new StringBuilder[2];
        Arrays.setAll(distinct, i -> new StringBuilder("X"));

        System.out.println("fillSharesObject="
                + (shared[0] == shared[1]));
        System.out.println("setAllIndependent="
                + (distinct[0] != distinct[1]));

        AtomicInteger calls = new AtomicInteger();
        int[] empty = new int[0];
        Arrays.setAll(empty, i -> {
            calls.incrementAndGet();
            return i;
        });
        System.out.println("emptyLength=" + empty.length
                + ", generatorCalls=" + calls.get());

        int[] potentiallyPartial = {9, 9, 9, 9};
        try {
            Arrays.setAll(potentiallyPartial, i -> {
                if (i == 2) {
                    throw new IllegalArgumentException("bad index");
                }
                return i;
            });
        } catch (IllegalArgumentException ex) {
            System.out.println("failure="
                    + ex.getClass().getSimpleName());
        }
        // Do not inspect intermediate state of the failed array:
        // the API does not guarantee which positions were updated.
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ArraysSetAllDemo.java
java ArraysSetAllDemo
~~~

**Deterministic expected output** (without lines displaying array state after the exception):

~~~text
even=[0, 2, 4, 6, 8]
longSquares=[1, 4, 9, 16]
quarters=[0.0, 0.25, 0.5, 0.75]
labels=[item-1, item-2, item-3]
nullable=[A0, null, A2]
withTax=[12, 22, 32]
source=[10, 20, 30]
matrix=[[0, 1, 2], [10, 11, 12]]
parallelSquares=[0, 1, 4, 9, 16, 25]
subset=[7, 10, 20, 30, 7]
fillSharesObject=true
setAllIndependent=true
emptyLength=0, generatorCalls=0
failure=IllegalArgumentException
~~~

Why are the results stable?

1. The lambdas creating `even`, `longSquares`, `quarters`, `labels`, and `nullable` depend only on the index; there is no external mutable state.
2. `withTax` reads **unchanged** `source`; the target array is long enough so there is no out-of-bounds access.
3. `matrix` creates a separate subarray for each row; `Arrays.deepToString` displays all nested contents.
4. `parallelSquares` may be computed in different orders across threads, yet each position `i` ultimately receives `i*i`; no dependence on execution schedule is needed.
5. `subset` assigns only at indices 1, 2, 3 thanks to `IntStream.range(1,4)`.
6. `Arrays.fill` on an object array shares the same reference; `Arrays.setAll` with `new StringBuilder` creates separate objects.
7. An empty array has no elements to invoke the generator on; the program counts 0 calls.
8. `IllegalArgumentException` is thrown intentionally by the generator; the program only verifies **the exception type**, without claiming the array remains intact or which parts were written.

## 12. Comparison with `IntStream.range`, `Stream.generate`, and `Arrays.fill`

| Goal | Suitable API | Key difference |
| --- | --- | --- |
| Assign the same value to the whole array | `Arrays.fill(array, value)` | Index-independent; for mutable objects, elements share the same reference. |
| Assign index-based values into an existing array | `Arrays.setAll(array, i -> ...)` | Mutates the entire array, returns `void`. |
| Assign index-based values into an existing array in parallel | `Arrays.parallelSetAll(array, i -> ...)` | Generator must be independent and parallel-safe; benchmark first. |
| Create a new `int[]` array from an index sequence | `IntStream.range(0,n).map(i -> ...).toArray()` | Returns a **new array**, no manual target allocation needed. |
| Assign only a segment by index | `IntStream.range(from,to).forEach(i -> array[i]=...)` | Explicitly specifies half-open interval; must manually check bounds and side effects. |
| Generate data not based on index | `Stream.generate(supplier)` with limit | Supplier does not receive index; watch out for infinite stream without a limit. |
| Sequential logic depending on prior elements | `for` loop or suitable prefix algorithm | Order-dependent relationships should be written explicitly instead of faking an index-independent generator. |

Example creating a new array:

~~~java
int[] generated = IntStream.range(0, 5)
        .map(i -> i * i)
        .toArray();
// [0, 1, 4, 9, 16]
~~~

Same intent of generating values by index, yet **different result ownership**: `IntStream.range(...).toArray()` allocates a new array; `Arrays.setAll` uses an already-allocated array.

Do not use `Stream.generate(() -> ...)` and assume the supplier knows which position it is at; a normal `Supplier` **does not receive an index**. To generate index-based IDs, `IntStream.range` or `Arrays.setAll` is more direct.

## 13. Common Mistakes

### Mistake 1 — Thinking the lambda parameter is the old value

~~~java
int[] a = {10, 20, 30};
Arrays.setAll(a, value -> value * 2);
// Actually [0, 2, 4], because value is 0, 1, 2.
~~~

Name the parameter `index` or `i` for clarity. If you want to transform old data, consider a separate target array and read from the source by index.

### Mistake 2 — Expecting a new array returned from `setAll`

~~~java
// Wrong, does not compile:
// int[] copy = Arrays.setAll(new int[5], i -> i + 1);
~~~

`setAll` returns `void`. The right way: keep the reference of the allocated array and call the method, or use `IntStream.range(...).toArray()`.

### Mistake 3 — Using the wrong generator type for the overload

`Arrays.setAll(int[], ...)` needs `IntUnaryOperator`, `long[]` needs `IntToLongFunction`, and `double[]` needs `IntToDoubleFunction`. The input to every generator is an `int` index. Arrays such as `boolean[]`, `float[]`, `byte[]`, etc. have no direct `setAll` overloads.

### Mistake 4 — Confusing `i / 4` with `i / 4.0`

For `double[]`, integer division is performed before converting to `double` if both operands are integers. Write a `double` divisor when a floating-point result is desired.

### Mistake 5 — Overflowing before converting to `long`

`(long)(i*i)` can hold an already-overflowed result of `int` multiplication. Write `(long)i*i` or use bounds checking.

### Mistake 6 — Creating the same mutable object for every position

`Arrays.fill(objects, new MutableObject())` uses **one instance**. If each position needs its own object, use `Arrays.setAll(objects, i -> new MutableObject())`; note that the generator itself determines whether a new instance is created.

### Mistake 7 — Stateful or side-effecting generator

A generator incrementing an external variable, logging by index, or updating a shared map may be incompatible with `parallelSetAll`. Even when using only `setAll`, logic depending on side effects can be hard to maintain. Prefer pure functions so one index always produces the same result.

### Mistake 8 — Depending on a value being written at another index

`parallelSetAll` does not guarantee earlier indices finish before later ones. If a prefix sum or recurrence is needed, use an algorithm designed for data dependencies; do not arbitrarily switch to parallel.

### Mistake 9 — Assuming the array remains intact if the callback throws

The API states the array is in an **indeterminate state** after a generator error. If business logic requires atomic replacement, initialize a temporary array and publish it only upon success.

### Mistake 10 — Thinking `setAll` allocates or grows the size

The array must exist and have a valid size before the call. `setAll` writes into all existing elements; it does not append elements.

### Mistake 11 — Forgetting null errors or ArrayStoreException

The generator must not be null. A reference array can contain null elements, yet the runtime type must still be compatible with the assigned value. If the generator tries to return an object of the wrong type relative to the actual component type, `ArrayStoreException` can occur.

### Mistake 12 — Using parallel solely because of the API name

For small arrays or cheap formulas, scheduling overhead can make `parallelSetAll` slower than `setAll`. Only use parallelism after verifying correctness and benchmarking with real data.

## 14. Performance and Testing Principles

For an array of `n` elements, `Arrays.setAll` must compute/write every position, so baseline time is roughly **O(n)** plus the generator's own cost. The API does not resize the array and does not need to store an intermediate list of all values to return, though the generator may allocate objects per element.

`Arrays.parallelSetAll` also processes `n` positions in total, potentially splitting work across multiple workers. Actual runtime is affected by:

- Element count, per-index generator cost, and splitability.
- Memory/cache, core count, CPU/JVM state, and other concurrent load.
- Whether the generator allocates many objects causing GC pressure.
- Contention from shared mutable state (if poorly designed).
- Time to publish/read the result after initialization.

**Do not claim a default speedup.** For serious optimization, use JMH to benchmark sequential vs. parallel across multiple sizes `n` and check equivalent output before evaluating speed.

The test suite should include:

1. Empty arrays and single-element arrays.
2. Arrays large enough to catch numeric overflow or wrong indexing.
3. Generating mutable objects: does each index need a separate instance or intentional sharing?
4. Different source and target data: is the source modified?
5. Multidimensional arrays: are rows independent, are column sizes right?
6. Target array where only a segment should change: is outside the segment preserved?
7. Generator throws an exception: caller does not rely on target array after failure.
8. Both `setAll` and `parallelSetAll` with a pure generator: contents upon completion must be equal.
9. When multithreaded: no unsynchronized concurrent mutation on the same source/target data.
10. Resources: measure memory, CPU, and GC if the generator allocates many objects.

## 15. Project Application Checklist

1. **Does the array already exist?** `Arrays.setAll` requires a pre-allocated output array; if a new array is needed, consider `IntStream.range(...).toArray()`.
2. **What does the generator receive?** It is the **`int` index**, from 0 to `length-1`, not the old element.
3. **Which overload?** `T[]`, `int[]`, `long[]`, or `double[]`.
4. **Is the result type right?** Avoid unintended integer division and overflow before widening to `long`.
5. **Is each element independent?** For mutable objects, use `new` inside the generator if each slot needs a separate instance.
6. **Preserving the source?** If needed, create a new target array and read the immutable source by index.
7. **Only a segment of the array?** Use a `for` loop or `IntStream.range(from,to)`; `setAll` has no subrange overload.
8. **Can it throw errors?** The array may be partially modified; if "all or nothing" is needed, use a temporary array.
9. **Want to run in parallel?** Only when the generator is pure, independent of other indices, and correctness/performance have been measured.
10. **Is the result ready for other threads?** Finish initialization and publish the reference via an appropriate mechanism when sharing across threads.

**Takeaway:** `Arrays.setAll(array, i -> value)` is a concise syntax to **generate values by index and write into an existing array**. `i` is the index, not the value. The API remains current; `parallelSetAll` should only be used with independent generators after verifying real-world benefits. When preserving the old array or rolling back on error is required, create a new array before putting it into use.

## Official Documentation

- [Oracle Java SE 26 — Arrays.setAll and Arrays.parallelSetAll, four overloads, exceptions when generator fails](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html)
- [Oracle Java SE 26 — IntUnaryOperator, IntToLongFunction, IntToDoubleFunction, and IntFunction](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/package-summary.html)
- [Oracle Java SE 26 — IntStream.range and toArray](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html)
- [Oracle Java SE 26 — Arrays.fill, Arrays.deepToString, and Arrays.parallelPrefix](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html)
