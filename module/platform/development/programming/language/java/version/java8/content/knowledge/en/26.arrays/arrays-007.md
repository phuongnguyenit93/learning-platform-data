# Arrays.stream and Spliterator: Traversing, Splitting Sources, and Processing Arrays in Java

> **Topic:** Java 8 — Arrays. This lesson focuses on creating Streams with `Arrays.stream(...)` and obtaining and operating on a `Spliterator` from an array with `Arrays.spliterator(...)`. The APIs presented below remain supported in current Java; the main examples compile under Java 8 standards.

## 1. Big Picture

Java arrays (`T[]`, `int[]`, `long[]`, `double[]`, etc.) store elements indexed from `0` to `length - 1`. Since Java 8, array contents can be accessed using the **Stream API** and **Spliterator API**:

- **`Arrays.stream(array)`**: creates a data stream for writing pipelines such as `filter`, `map`, `sum`, `sorted`, and `collect`. Stream is a high-level data-processing interface; intermediate steps are usually lazy.
- **`Arrays.spliterator(array)`**: creates an object supporting **traversal** and **splitting element ranges** into independently processable parts; this is a data-source mechanism that Stream can use.
- **`StreamSupport.stream(...)` / `intStream(...)`**: connects a Spliterator to a Stream, with a parameter deciding sequential or parallel mode.

Starter example:

~~~java
int[] numbers = {3, 1, 4, 1, 5, 9};

int total = Arrays.stream(numbers).sum(); // 23

Spliterator.OfInt source = Arrays.spliterator(numbers);
long size = source.getExactSizeIfKnown(); // 6
~~~

This is an **illustrative snippet**, requiring `import java.util.Arrays;` and `import java.util.Spliterator;`. `Arrays.stream(numbers)` creates an `IntStream`; `Arrays.spliterator(numbers)` returns a `Spliterator.OfInt`. The two objects serve two different abstraction levels, not two names for the same object.

~~~text
int[] array
   |
   +-- Arrays.stream(array) --> IntStream --> filter/map/sum/collect
   |
   +-- Arrays.spliterator(array) --> Spliterator.OfInt
                                          |
                                          +-- tryAdvance / forEachRemaining
                                          +-- estimateSize / characteristics
                                          +-- trySplit --> prefix + remainder
                                          |
                                          +-- StreamSupport.intStream(...)
~~~

The diagram illustrates API usage paths. It **does not promise** the JVM will always create a specific task count or use a fixed splitting strategy when running in parallel.

## 2. Overloads of Arrays.stream

`java.util.Arrays` provides the following overloads since Java 8:

| Input | Result | Example |
| --- | --- | --- |
| `T[]` | `Stream<T>` | `Arrays.stream(String[])` |
| `T[], int startInclusive, int endExclusive` | `Stream<T>` | `Arrays.stream(words, 1, 3)` |
| `int[]` | `IntStream` | `Arrays.stream(ints)` |
| `int[], int startInclusive, int endExclusive` | `IntStream` | `Arrays.stream(ints, 1, 4)` |
| `long[]` | `LongStream` | `Arrays.stream(longs)` |
| `long[], int startInclusive, int endExclusive` | `LongStream` | `Arrays.stream(longs, 0, 2)` |
| `double[]` | `DoubleStream` | `Arrays.stream(doubles)` |
| `double[], int startInclusive, int endExclusive` | `DoubleStream` | `Arrays.stream(doubles, 2, 5)` |

The names `String[]` and `int[]` in the table are only **parameter-type illustrations**, not Java expressions you can write directly in a call. The key point to remember is the specialized Streams for the three primitive numeric types `int`, `long`, and `double`.

### 2.1. Object Arrays Produce Stream<T>

~~~java
String[] names = {"An", "Binh", "Chi"};

List<String> upper = Arrays.stream(names)
        .map(s -> s.toUpperCase(Locale.ROOT))
        .collect(Collectors.toList());
~~~

This is an **illustrative snippet**, requiring imports for `Arrays`, `List`, `Locale`, and `Collectors`. The result is `[AN, BINH, CHI]`, without mutating the strings in the original array. `Locale.ROOT` keeps the uppercase conversion independent of the machine's locale configuration.

`Stream<T>` supports operations like `map`, `flatMap`, `distinct`, `sorted`, `collect`, and `toArray`. Pick a terminal operation matching the desired output; do not assume `Arrays.stream` makes a copy of the array.

### 2.2. int[] Arrays Produce IntStream

~~~java
int[] values = {2, 3, 5, 7};

int sum = Arrays.stream(values).sum();                 // 17
double average = Arrays.stream(values).average()
        .orElse(0.0);                                 // 4.25
long count = Arrays.stream(values).filter(n -> n > 3)
        .count();                                      // 2
~~~

This is an **illustrative snippet**. `IntStream` has specialized terminal operations such as `sum`, `average`, `min`, `max`, `summaryStatistics`, and `toArray`; there is no need to box every element into `Integer` just to sum or count.

**Note:** `IntStream.average()` returns `OptionalDouble` because the source can be empty. Using `orElse(0.0)` supplies an **application fallback policy**, not the mathematical average of an empty set. Depending on business rules, you can keep `OptionalDouble` and handle missing data explicitly.

### 2.3. long[] and double[]

~~~java
long[] milliseconds = {100L, 200L, 300L};
long totalMillis = Arrays.stream(milliseconds).sum(); // 600

double[] readings = {1.5, 2.5};
double readingTotal = Arrays.stream(readings).sum();   // 4.0
~~~

This is an **illustrative snippet**. `LongStream`/`DoubleStream` also have several aggregate operations for numeric data.

Do not assume `long`/`int` sums never overflow; check value ranges. With `double`, floating-point additions can differ slightly due to rounding, especially when evaluation order is rearranged or run in parallel. When handling currency, consider an appropriate numeric type instead of defaulting to `double`.

### 2.4. Other Primitive Arrays

`Arrays.stream` **has no direct overloads for** `byte[]`, `short[]`, `char[]`, `float[]`, and `boolean[]`. For example:

~~~java
char[] letters = {'A', 'B', 'C'};
int[] codeUnits = IntStream.range(0, letters.length)
        .map(i -> letters[i])
        .toArray();
~~~

This is an **illustrative snippet** requiring `java.util.stream.IntStream`. `codeUnits` is an `int[]` holding `[65, 66, 67]`, corresponding to the **UTF-16 code units** of the three ASCII characters. For Unicode outside the BMP, a single character can consist of **two surrogate `char`s**, so iterating `char[]` does not automatically iterate Unicode code points.

For `float[]`, you can use `IntStream.range(0, a.length).mapToDouble(i -> a[i])` if widening to `double` fits; for `boolean[]`, you can iterate by index or build a `Stream<Boolean>` if needed, accounting for boxing. Do not call `Arrays.stream(booleanArray)` because **no such overload exists**.

## 3. Subarrays: startInclusive and endExclusive

Range-accepting overloads process the segment **[startInclusive, endExclusive)** by **original array index**.

~~~java
int[] numbers = {10, 20, 30, 40, 50};

int sum = Arrays.stream(numbers, 1, 4).sum();
// Traversed indices: 1, 2, 3.
// Values: 20, 30, 40.
// sum == 90.
~~~

Exact meaning:

- `startInclusive` **is included** if less than end.
- `endExclusive` **is excluded**.
- `Arrays.stream(a, 0, a.length)` is equivalent to creating a Stream covering the whole array.
- `Arrays.stream(a, i, i)` creates an empty Stream if `i` is a valid boundary index.
- The range **does not create a new array**; the Stream reads elements from the **source array** within the requested index bounds.

| Array | Selected indices | Result |
| --- | --- | --- |
| `[10,20,30,40,50]` | `(0,5)` | `[10,20,30,40,50]` |
| `[10,20,30,40,50]` | `(1,4)` | `[20,30,40]` |
| `[10,20,30,40,50]` | `(2,2)` | Empty |
| `[10,20,30,40,50]` | `(5,5)` | Empty, valid |
| `[10,20,30,40,50]` | `(4,2)` | Error because `from > to` |
| `[10,20,30,40,50]` | `(-1,2)` or `(1,6)` | Error because index out of bounds |

Per the bounds-checking contract of `Arrays.stream(array,startInclusive,endExclusive)`, `startInclusive > endExclusive` throws `IllegalArgumentException`; `startInclusive < 0` or `endExclusive > array.length` throws `ArrayIndexOutOfBoundsException`. Distinguish these two cases and never use exceptions for normal control flow.

### 3.1. Difference from copyOfRange

~~~java
int[] source = {1, 2, 3, 4, 5};

int[] copied = Arrays.copyOfRange(source, 1, 4);
int[] streamed = Arrays.stream(source, 1, 4).toArray();
~~~

This is an **illustrative snippet**. Both yield a new `int[]` containing `[2,3,4]`, yet work differently:

- `Arrays.copyOfRange` directly creates a copy of the range.
- `Arrays.stream(source,1,4)` **only creates a pipeline/spliterator covering the range**; `toArray()` then creates the result array from the Stream.
- If you only need `sum()` over the range, `Arrays.stream(...).sum()` works without creating an intermediate array.

Do not confuse "creating a Stream from an array" with "copying an array".

### 3.2. How Ranges Affect Encounter Order

With `int[] {10,20,30,40,50}`, `Arrays.stream(a,1,4)` has encounter order `20` → `30` → `40`. Calling `parallel()` can run tasks out of chronological order, yet output operations contracted to preserve ordering must still respect the range's encounter order.

## 4. Arrays.stream vs. Stream.of and Arrays.asList

### 4.1. Primitive Arrays: A Very Common Pitfall

~~~java
int[] numbers = {3, 1, 4};

long countA = Arrays.stream(numbers).count(); // 3
long countB = Stream.of(numbers).count();     // 1
~~~

This is an **illustrative snippet**, requiring `java.util.stream.Stream` and `Arrays`.

- `Arrays.stream(numbers)` creates an `IntStream` with **three integer elements**.
- `Stream.of(numbers)` creates a `Stream<int[]>` containing **one element, which is the entire array object**.

Consequently, writing:

~~~java
Stream.of(new int[] {1, 2, 3})
        .mapToInt(Integer::intValue); // DOES NOT COMPILE
~~~

is a type error: the Stream element is `int[]`, not `Integer`. When a pipeline over `int` numbers is needed, use `Arrays.stream(intArray)` or `IntStream.of(intArray)`.

### 4.2. Object Arrays: Stream.of Varargs Behavior Differs from Primitives

~~~java
String[] words = {"red", "green"};

long a = Arrays.stream(words).count(); // 2
long b = Stream.of(words).count();     // 2
long c = Stream.of((Object) words).count(); // 1
~~~

This is an illustrative snippet. When `String[]` is passed directly to the varargs `Stream.of(T... values)`, the `String` elements become Stream elements. When cast to `Object`, the argument becomes a single **array-object element**. For the clearest API and intent when the source is an existing array, **prefer `Arrays.stream(array)`**.

### 4.3. Arrays.asList Is Not a Stream

`Arrays.asList(T... a)` returns a `List` backed by the passed array; the List has fixed size, and `set` reflects onto the array. It is not a `Stream` and is not like creating a copy with `new ArrayList<>(...)`.

With `int[]`, `Arrays.asList(intArray)` creates a `List<int[]>` containing **one primitive-array element**, not a `List<Integer>`. Use:

~~~java
List<Integer> boxedNumbers = Arrays.stream(numbers)
        .boxed()
        .collect(Collectors.toList());
~~~

This is an **illustrative snippet** requiring `numbers` to be `int[]`, plus imports for `List` and `Collectors`. `boxed()` converts primitive values into `Integer` wrappers; it incurs boxing/memory cost so use it only when an API genuinely requires objects/`List`.

## 5. What Is a Spliterator and Why Do Arrays Split Well?

`Spliterator<T>` supports **traversing elements** like a higher-level iterator, while also allowing **splitting the traversal range**. Its name comes from **split + iterator**.

Core methods:

| Method | Role |
| --- | --- |
| `tryAdvance(Consumer<? super T>)` | If a next element exists, passes it to `action` and returns `true`; if exhausted, returns `false` |
| `forEachRemaining(Consumer<? super T>)` | Traverses all remaining elements into `action` |
| `trySplit()` | Attempts to split off a new Spliterator covering part of the data and updates the current Spliterator |
| `estimateSize()` | Estimates the number of remaining elements |
| `getExactSizeIfKnown()` | Returns exact size per `SIZED` if known; otherwise returns `-1` |
| `characteristics()` | Returns bit flags describing the Spliterator's contract |
| `hasCharacteristics(flags)` | Checks whether all requested flags are present |

For **fixed-length arrays**, the implementation knows index bounds and can efficiently divide them into disjoint ranges. Hence, a Spliterator returned by `Arrays.spliterator` reports the key characteristics `ORDERED`, `SIZED`, and `SUBSIZED`.

~~~java
int[] data = {10, 20, 30, 40, 50};
Spliterator.OfInt sp = Arrays.spliterator(data);

System.out.println(sp.estimateSize());        // 5
System.out.println(sp.getExactSizeIfKnown()); // 5
System.out.println(sp.hasCharacteristics(
        Spliterator.ORDERED | Spliterator.SIZED
                | Spliterator.SUBSIZED));      // true
~~~

This is an **illustrative snippet**, importing `Arrays` and `Spliterator`.

**Do not infer** from `SIZED` or `SUBSIZED` that array contents are immutable, non-null, duplicate-free, or sorted. An object array can contain nulls; array contents can be reassigned by application code even though length is fixed.

### 5.1. The ORDERED Characteristic

`ORDERED` means the source has an encounter order, which for arrays is **ascending index order** within the selected range. When `trySplit()` succeeds on an ordered Spliterator, the returned Spliterator covers a **prefix** (leading segment) of the untraversed elements, while the remainder stays in the original Spliterator.

Thus, splitting and then traversing the **prefix first, remainder second** reconstructs the exact array order.

### 5.2. The SIZED and SUBSIZED Characteristics

- `SIZED`: a fresh Spliterator (under contract conditions, without unauthorized structural modification of the source) knows its exact **finite size**.
- `SUBSIZED`: child Spliterators created via `trySplit()` also have `SIZED` and `SUBSIZED`; upon a successful split, the estimated sizes of both parts sum to the previous size.

Example with a six-element array:

~~~text
[10, 20, 30, 40, 50, 60]  size = 6
             |
          trySplit
          /       \
  prefix [10,20,30]    remainder [40,50,60]
    size = 3                size = 3
~~~

**Note:** The diagram is one illustrative case. The contract does not promise every Spliterator splits evenly in half or that `trySplit` always returns non-null. `SUBSIZED` guarantees exact/summing sizes upon splitting, **not** a fixed partitioning scheme.

### 5.3. Primitive Spliterators Avoid Boxing

For primitive numbers, the specialized interfaces are:

- `Spliterator.OfInt`, accepting `IntConsumer`.
- `Spliterator.OfLong`, accepting `LongConsumer`.
- `Spliterator.OfDouble`, accepting `DoubleConsumer`.

Using an action with primitive type:

~~~java
Spliterator.OfInt sp = Arrays.spliterator(new int[] {1, 2, 3});
sp.forEachRemaining((int value) -> System.out.println(value));
~~~

This is an **illustrative snippet**, printing `1`, `2`, `3` in order. Typing the lambda parameter explicitly as `int` selects the specialized overload, avoiding unnecessary boxing.

## 6. Arrays.spliterator: Whole-Array and Range Overloads

`Arrays.spliterator` also has matching overloads for:

| Input | Return type |
| --- | --- |
| `T[]` or `T[], from, to` | `Spliterator<T>` |
| `int[]` or `int[], from, to` | `Spliterator.OfInt` |
| `long[]` or `long[], from, to` | `Spliterator.OfLong` |
| `double[]` or `double[], from, to` | `Spliterator.OfDouble` |

Example:

~~~java
String[] cities = {"Ha Noi", "Da Nang", "Can Tho"};
Spliterator<String> all = Arrays.spliterator(cities);
Spliterator<String> subset = Arrays.spliterator(cities, 1, 3);
~~~

This is an **illustrative snippet**. `all` traverses all three cities; `subset` covers only `"Da Nang"` and `"Can Tho"`. Creating two Spliterators from the same array does not create two copies of the array.

**Do not share a single Spliterator across two terminal-operation pipelines**. To traverse again, create a fresh Spliterator using `Arrays.spliterator(array)`, provided the array remains valid.

### 6.1. The tryAdvance Method

~~~java
int[] values = {10, 20};
Spliterator.OfInt sp = Arrays.spliterator(values);

boolean first = sp.tryAdvance((int n) ->
        System.out.println("value = " + n));
boolean second = sp.tryAdvance((int n) ->
        System.out.println("value = " + n));
boolean third = sp.tryAdvance((int n) ->
        System.out.println("value = " + n));
~~~

This is an illustrative snippet; stdout is `value = 10` then `value = 20`, while the booleans are `true`, `true`, `false` respectively. An element passed to the action is considered consumed; subsequent calls move to remaining elements.

### 6.2. forEachRemaining

~~~java
int[] values = {10, 20, 30};
Spliterator.OfInt sp = Arrays.spliterator(values);

sp.tryAdvance((int n) -> System.out.println(n));
sp.forEachRemaining((int n) -> System.out.println(n));
~~~

This is an **illustrative snippet**; it prints `10` on the first call, then `20` and `30` from the remainder. Do not call `forEachRemaining` on an already-exhausted Spliterator expecting to iterate from the start again.

## 7. trySplit: Splitting Sources Without Duplicating or Dropping Elements

To observe the splitting contract directly:

~~~java
int[] data = {1, 2, 3, 4, 5, 6};
Spliterator.OfInt remainder = Arrays.spliterator(data);
long initial = remainder.estimateSize();

Spliterator.OfInt prefix = remainder.trySplit();
long leftSize = prefix == null ? 0L : prefix.estimateSize();
long rightSize = remainder.estimateSize();

System.out.println(initial == leftSize + rightSize); // true
~~~

This is an **illustrative snippet**. For arrays with `SUBSIZED`, upon a successful split the sum of both parts' sizes equals the initial size. If `trySplit()` returns `null`, all elements stay in `remainder`, so the check still holds true.

You can then traverse both parts in prefix-then-remainder order:

~~~java
List<Integer> joined = new ArrayList<>();
if (prefix != null) {
    prefix.forEachRemaining((int n) -> joined.add(n));
}
remainder.forEachRemaining((int n) -> joined.add(n));

System.out.println(joined);
// [1, 2, 3, 4, 5, 6]
~~~

This is an **illustrative snippet continuing the previous code**, requiring imports for `List` and `ArrayList`. `joined` is a List updated **sequentially**; this example does not require a thread-safe `ArrayList`.

**Being able to split a source does not mean every branch immediately runs on its own thread**. Parallel Stream is a model that can split tasks and merge results; task count, branch sizes, and thread scheduling are decided by the runtime. `Spliterator.trySplit` is not an API to name threads or guarantee a level of parallelism.

### 7.1. Do Not Traverse the Same Spliterator on Multiple Threads

A Spliterator is not thread-safe by default. Avoid two workers calling `tryAdvance`/`trySplit` on **the same instance** unless the implementation explicitly states such a guarantee. When parallel processing is needed, the standard pattern is splitting into **separate Spliterators**, with each task owning its portion of data.

### 7.2. Mutating the Source Array During Traversal

An array's length is fixed, yet its elements can still be modified:

~~~java
int[] values = {1, 2, 3};
values[1] = 99; // Valid while no pipeline is running.
~~~

With Streams/Spliterators over arrays, do not modify source elements while traversal or reduction is executing without proper synchronization and consistency guarantees. Streams require ordinary callbacks to be **non-interfering** and **stateless**; mutating the underlying array concurrently with traversal can make results unreliable, especially in parallel runs.

To process a snapshot, make a copy **before** creating the Stream/Spliterator:

~~~java
int[] snapshot = Arrays.copyOf(values, values.length);
int sum = Arrays.stream(snapshot).sum();
~~~

This is an illustrative snippet. If the source is being modified by another thread, copying itself also needs an appropriate synchronization/snapshot policy; `Arrays.copyOf` does not automatically guarantee a consistent snapshot against concurrent writes.

## 8. From Spliterator to Stream with StreamSupport

`Arrays.stream(array)` is the direct choice when you only need to process elements. When you already have a Spliterator or want to choose parallel mode at Stream creation time, use `StreamSupport`:

~~~java
int[] numbers = {3, 1, 4, 1, 5, 9};
Spliterator.OfInt sp = Arrays.spliterator(numbers);

IntStream stream = StreamSupport.intStream(sp, false);
int sum = stream.sum(); // 23
~~~

This is an **illustrative snippet**, with `java.util.stream.IntStream`, `java.util.stream.StreamSupport`, and imports for `Arrays`/`Spliterator`.

For object arrays:

~~~java
String[] words = {"Java", "Stream"};
Spliterator<String> sp = Arrays.spliterator(words);

Stream<String> stream = StreamSupport.stream(sp, false);
List<Integer> lengths = stream.map(String::length)
        .collect(Collectors.toList());
// [4, 6]
~~~

This is an **illustrative snippet** (requiring imports for `Stream`, `List`, `Collectors`). Note that `"Stream"` has **six** ASCII characters. You do not have to use `StreamSupport` to create a Stream from an ordinary array: `Arrays.stream(words)` is shorter and clearer.

### 8.1. Corresponding StreamSupport Methods

| Input Spliterator | StreamSupport factory |
| --- | --- |
| `Spliterator<T>` | `StreamSupport.stream(spliterator, parallel)` |
| `Spliterator.OfInt` | `StreamSupport.intStream(spliterator, parallel)` |
| `Spliterator.OfLong` | `StreamSupport.longStream(spliterator, parallel)` |
| `Spliterator.OfDouble` | `StreamSupport.doubleStream(spliterator, parallel)` |

`parallel` is a boolean selecting the **mode**. `false` means sequential; `true` means parallel. It does not guarantee using a specific thread count and does not make stateful lambdas thread-safe.

### 8.2. A Spliterator Cannot Be Automatically Reused

~~~java
Spliterator.OfInt sp = Arrays.spliterator(numbers);
int sum = StreamSupport.intStream(sp, false).sum();

// Do not reuse sp as though it were unconsumed.
// Create a fresh source to compute another result.
int max = Arrays.stream(numbers).max().orElseThrow(
        IllegalStateException::new);
~~~

This is an **illustrative snippet**. The `OptionalInt.orElseThrow(Supplier)` form has existed since Java 8; do not use the no-arg `orElseThrow()` overload when targeting Java 8 compilation.

**A Stream supports only a single terminal operation.** To compute sum, count, and max from the same data, create fresh Streams or use the `summaryStatistics` terminal operation to gather multiple metrics in one pass.

## 9. Running in Parallel from an Array

Two readable ways:

~~~java
int[] values = {1, 2, 3, 4, 5, 6};

int a = Arrays.stream(values).parallel().sum();

int b = StreamSupport.intStream(
        Arrays.spliterator(values), true).sum();

// a == 21, b == 21
~~~

This is an **illustrative snippet**. Both expressions execute a parallel pipeline over a splittable array source, though the runtime may choose different task-splitting strategies. Do not write logic assuming the task count equals the element count.

### 9.1. Why Are Arrays Typically Favorable for Parallelism?

Arrays support random access by index and have a known size. An array's Spliterator reports `SIZED` and `SUBSIZED`, enabling creation of subranges with known sizes upfront. Splitting the source is usually cheaper than with a source that must be read sequentially or whose size is hard to estimate.

Even so, performance still depends on:

- Is the array large enough?
- Is per-element work CPU-intensive enough to offset overhead?
- Is the merge operation associative with low contention?
- Does the terminal operation require preserving encounter order?
- Are other threads competing for CPU or memory?

Parallel does not mean faster; measure with representative data and workloads before using in production.

### 9.2. Parallel forEach and Ordering

~~~java
Arrays.stream(values)
        .parallel()
        .forEach(System.out::println);
~~~

This is an **illustrative snippet**: print order is not guaranteed when running in parallel. If the array's encounter order is required, use:

~~~java
Arrays.stream(values)
        .parallel()
        .forEachOrdered(System.out::println);
~~~

`forEachOrdered` guarantees action order for ordered sources, though it can reduce parallel optimization opportunities. Do not conclude that all `map`/`filter` callbacks also run strictly sequentially from start to finish; what is guaranteed is the action order of the terminal operation.

### 9.3. Contract-Compliant Reduction

~~~java
int total = Arrays.stream(values)
        .parallel()
        .reduce(0, Integer::sum);
~~~

This is an **illustrative snippet**. Integer addition with small non-overflowing example values has identity `0` and can be computed across chunks and merged validly. Using subtraction or an accumulator with shared mutable state can make results depend on partitioning. Calling `parallel()` does not fix a non-associative reduction.

### 9.4. Sorted Results vs. Original Array

~~~java
int[] sorted = Arrays.stream(values)
        .parallel()
        .sorted()
        .toArray();
~~~

This is an **illustrative snippet**. The `sorted` array is a new result and does not mutate the source array. To sort **in place**, use `Arrays.sort(values)` or `Arrays.parallelSort(values)` when justified. These are different APIs with respect to side effects.

## 10. Multidimensional Arrays: Streaming Rows, flatMap to Flatten

An `int[][]` array is an **array of `int[]` arrays**, not a 2D structure automatically deep-traversed by Java Streams.

~~~java
int[][] matrix = {
        {1, 2},
        {3},
        {4, 5}
};

long rows = Arrays.stream(matrix).count(); // 3
int total = Arrays.stream(matrix)
        .flatMapToInt(Arrays::stream)
        .sum(); // 15
~~~

This is an **illustrative snippet**. `Arrays.stream(matrix)` has type `Stream<int[]>`, so the element count is **three rows**. `flatMapToInt(Arrays::stream)` turns each `int[]` into an `IntStream` and flattens them into a stream of integers to sum the entire matrix.

### 10.1. Traversing Rows and Indices

~~~java
int[][] matrix = {{1, 2}, {3}, {4, 5}};

List<Integer> rowSums = Arrays.stream(matrix)
        .map(row -> Arrays.stream(row).sum())
        .collect(Collectors.toList());
// [3, 3, 9]
~~~

This is an **illustrative snippet**. With ragged matrices (rows of unequal lengths), `Arrays.stream(row)` still works provided every row is non-null. If null rows are possible, define an explicit handling policy (skip, treat as empty, or fail) instead of assuming every row exists.

### 10.2. Do Not Confuse with deepToString

`Arrays.toString(int[])` prints the contents of a primitive array. For `int[][]`, `Arrays.toString(matrix)` does not display nested contents; use `Arrays.deepToString(matrix)` for a string showing the rows. That is a matter of **display**, not how `Arrays.stream` determines elements.

## 11. Nulls, Empty Sources, and Exceptions to Know

### 11.1. The Array Itself Is Null

~~~java
int[] data = null;
Arrays.stream(data); // Throws NullPointerException.
~~~

This is an **illustrative snippet**. `Arrays.stream` requires a valid array reference. It does not automatically produce an empty Stream when the caller passes null.

If business rules treat null as an empty array, express that explicitly:

~~~java
int[] safe = data == null ? new int[0] : data;
int total = Arrays.stream(safe).sum();
~~~

This is an **illustrative snippet**. The null-to-empty rule is an **application-layer** choice, not automatic API behavior.

### 11.2. Null Elements Inside T[]

~~~java
String[] values = {"A", null, "BB"};

List<Integer> lengths = Arrays.stream(values)
        .filter(Objects::nonNull)
        .map(String::length)
        .collect(Collectors.toList());
// [1, 2]
~~~

This is an **illustrative snippet**, requiring imports for `Objects`, `List`, `Collectors`. `Arrays.stream(values)` may contain null elements; writing `map(String::length)` without null checks can throw `NullPointerException`.

**Do not equate `Spliterator.NONNULL` with reference arrays never containing null.** A `T[]` array can hold nulls, and a Spliterator's reported characteristics must be understood per the source's contract.

### 11.3. Empty Arrays and Optional

~~~java
int[] empty = {};
long count = Arrays.stream(empty).count(); // 0
int sum = Arrays.stream(empty).sum();       // 0

OptionalInt min = Arrays.stream(empty).min();
System.out.println(min.isPresent());        // false
~~~

This is an **illustrative snippet**. `min()` returns an empty `OptionalInt`, rather than inventing an `int` value. `sum()` has identity `0`, though in many business cases a sum of 0 and missing data must be distinguished.

### 11.4. Do Not Assume Size Equals length in a Filtered Pipeline

`length` and `Arrays.spliterator(a).estimateSize()` report the source element count in the range, **not** the count after `filter`/`flatMap`. To get the count after a condition, use the `count()` terminal operation on the pipeline.

Some known-size pipelines allow `count()` to optimize away `peek`/`map` callbacks that cannot affect the count. Therefore, **do not put mandatory side effects inside intermediate callbacks** relying on how many times they are invoked.

## 12. Complete Program and Deterministic Stdout

Save as **`ArraysStreamSpliteratorDemo.java`**. Every API and syntax construct in the program is **Java 8** compatible. The program intentionally avoids printing concrete branch sizes after `trySplit()`, because split sizes are implementation details.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Spliterator;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;
import java.util.stream.StreamSupport;

public class ArraysStreamSpliteratorDemo {
    public static void main(String[] args) {
        int[] numbers = {3, 1, 4, 1, 5, 9};

        System.out.println("sum = "
                + Arrays.stream(numbers).sum());
        System.out.println("range [1,5) = "
                + Arrays.stream(numbers, 1, 5)
                        .boxed().collect(Collectors.toList()));
        System.out.println("even count = "
                + Arrays.stream(numbers)
                        .filter(n -> n % 2 == 0).count());
        System.out.println("sorted stream = "
                + Arrays.stream(numbers)
                        .sorted().boxed().collect(Collectors.toList()));
        System.out.println("source unchanged = "
                + Arrays.toString(numbers));

        System.out.println("Stream.of(int[]) count = "
                + Stream.of(numbers).count());
        System.out.println("Arrays.stream(int[]) count = "
                + Arrays.stream(numbers).count());

        String[] names = {"An", "Binh", "Chi"};
        System.out.println("uppercase = "
                + Arrays.stream(names)
                        .map(s -> s.toUpperCase(Locale.ROOT))
                        .collect(Collectors.toList()));
        System.out.println("name lengths = "
                + Arrays.stream(names).mapToInt(String::length)
                        .boxed().collect(Collectors.toList()));

        String[] nullable = {"An", null, "Chi"};
        System.out.println("non-null names = "
                + Arrays.stream(nullable)
                        .filter(Objects::nonNull)
                        .collect(Collectors.toList()));

        Spliterator.OfInt remainder = Arrays.spliterator(numbers);
        System.out.println("spliterator ordered/sized/subsized = "
                + remainder.hasCharacteristics(
                        Spliterator.ORDERED | Spliterator.SIZED
                                | Spliterator.SUBSIZED));
        long beforeSplit = remainder.estimateSize();
        System.out.println("estimate initially = " + beforeSplit);
        System.out.println("exact initially = "
                + remainder.getExactSizeIfKnown());

        Spliterator.OfInt prefix = remainder.trySplit();
        long prefixSize = prefix == null
                ? 0L : prefix.estimateSize();
        long remainderSize = remainder.estimateSize();
        System.out.println("sizes rejoin = "
                + (beforeSplit == prefixSize + remainderSize));

        List<Integer> reconstructed = new ArrayList<>();
        if (prefix != null) {
            prefix.forEachRemaining(
                    (int n) -> reconstructed.add(n));
        }
        remainder.forEachRemaining(
                (int n) -> reconstructed.add(n));
        System.out.println("reconstructed = " + reconstructed);

        Spliterator.OfInt sub = Arrays.spliterator(numbers, 1, 5);
        System.out.println("subrange exact = "
                + sub.getExactSizeIfKnown());

        int supportSum = StreamSupport.intStream(
                Arrays.spliterator(numbers), false).sum();
        int parallelSum = StreamSupport.intStream(
                Arrays.spliterator(numbers), true).sum();
        System.out.println("StreamSupport sequential sum = "
                + supportSum);
        System.out.println("StreamSupport parallel sum = "
                + parallelSum);

        long[] timeMs = {100L, 200L, 300L};
        System.out.println("long sum = "
                + Arrays.stream(timeMs).sum());

        double[] measurements = {1.5, 2.5};
        System.out.println("double sum = "
                + Arrays.stream(measurements).sum());

        int[][] matrix = {{1, 2}, {3}, {4, 5}};
        System.out.println("matrix row count = "
                + Arrays.stream(matrix).count());
        System.out.println("matrix flat sum = "
                + Arrays.stream(matrix)
                        .flatMapToInt(Arrays::stream).sum());
    }
}
~~~

Compile and run with JDK 17+ (still verifying Java 8 language and API limits):

~~~bash
javac --release 8 ArraysStreamSpliteratorDemo.java
java ArraysStreamSpliteratorDemo
~~~

**Exact expected stdout:**

~~~text
sum = 23
range [1,5) = [1, 4, 1, 5]
even count = 1
sorted stream = [1, 1, 3, 4, 5, 9]
source unchanged = [3, 1, 4, 1, 5, 9]
Stream.of(int[]) count = 1
Arrays.stream(int[]) count = 6
uppercase = [AN, BINH, CHI]
name lengths = [2, 4, 3]
non-null names = [An, Chi]
spliterator ordered/sized/subsized = true
estimate initially = 6
exact initially = 6
sizes rejoin = true
reconstructed = [3, 1, 4, 1, 5, 9]
subrange exact = 4
StreamSupport sequential sum = 23
StreamSupport parallel sum = 23
long sum = 600
double sum = 4.0
matrix row count = 3
matrix flat sum = 15
~~~

### 12.1. Why Are the Results Reliable?

1. `numbers` has `6` elements. Sum `3+1+4+1+5+9 = 23`, with only one even number `4`.
2. `Arrays.stream(numbers,1,5)` covers indices `1,2,3,4`, producing `[1,4,1,5]`.
3. `sorted()` orders values inside the **Stream**, while `Arrays.toString(numbers)` prints the original array in its initial order; no callback mutates the array.
4. `Stream.of(numbers)` has one `int[]` element, while `Arrays.stream(numbers)` has six `int` elements.
5. `Locale.ROOT` keeps uppercase deterministic; `String::length` counts ASCII characters in these names: `2,4,3`.
6. The array Spliterator reports `ORDERED`, `SIZED`, and `SUBSIZED`. Initial size is six.
7. With `SUBSIZED`, the two post-split ranges sum to the pre-split range. If no split occurred, all elements remain in `remainder` and the check still passes.
8. `trySplit` on an `ORDERED` Spliterator returns a prefix; traversing prefix before remainder reconstructs the array in encounter order without relying on branch counts.
9. Range `[1,5)` has exactly four elements, so `getExactSizeIfKnown()` returns `4`.
10. `StreamSupport` with `parallel=false/true` both compute valid sums; small numbers avoid overflow and eliminate thread-scheduling assumptions.
11. `long[]` sums to `600`, `double[]` sums to `4.0`, and `int[][]` has three **rows** whose flattened total is `15`.

In this lesson, all key stdout lines **do not depend on thread count, parallel `forEach` print order, or split branch shapes**.

## 13. Common Mistakes and Fixes

### Mistake 1 — Calling Arrays.stream on an array type without an overload

~~~java
boolean[] flags = {true, false};
// Arrays.stream(flags); // No boolean[] overload.
~~~

**Fix:** Traverse by index or use an appropriate API; if an object stream is needed, explicitly map to `Boolean`.

### Mistake 2 — Using Stream.of(int[]) expecting an IntStream

~~~java
int[] values = {1, 2, 3};
Stream<int[]> oneArray = Stream.of(values);
IntStream numbers = Arrays.stream(values);
~~~

**Fix:** When the goal is operating on each `int`, pick `Arrays.stream(int[])` or `IntStream.of(int[])`.

### Mistake 3 — Treating endExclusive as the last included index

`Arrays.stream(values,1,4)` reads only indices `1,2,3`, not index `4`. **Fix:** follow `[start,end)` rules and verify `0` and `length` bounds.

### Mistake 4 — Thinking Arrays.stream copies the array

Creating a Stream does not copy the underlying data. **Fix:** call `Arrays.copyOf` if a snapshot is needed and ensure the source does not mutate illegally during traversal.

### Mistake 5 — Confusing Spliterator with Collection

`Spliterator` is purely a traversal/splitting tool and has no `add`/`remove` API like `Collection`. **Fix:** use `Stream` for pipeline processing; manage source data on arrays or collections directly.

### Mistake 6 — Reusing a consumed Stream or Spliterator

A `Stream` supports only one terminal operation per instance. **Fix:** create a fresh Stream/Spliterator from the array to run again; do not keep calling an exhausted source.

### Mistake 7 — Assuming trySplit always splits evenly and always succeeds

`trySplit` may return `null` and makes no fixed-size promise. **Fix:** check for null and follow `ORDERED`/`SUBSIZED` contracts instead of assuming specific split shapes.

### Mistake 8 — Sharing an external ArrayList in parallel forEach

~~~java
List<Integer> results = new ArrayList<>();
Arrays.stream(values).parallel().forEach(results::add);
~~~

This is a **counter-example**; `ArrayList.add` is not thread-safe. **Fix:**

~~~java
List<Integer> results = Arrays.stream(values).parallel()
        .boxed().collect(Collectors.toList());
~~~

Collectors are managed by the framework under the reduction contract, rather than multiple tasks mutating an external `List`. If encounter order must be preserved, `collect(toList())` on an ordered stream produces ordered results.

### Mistake 9 — Confusing forEach with forEachOrdered

`parallel().forEach` does not guarantee action order; `forEachOrdered` preserves action order for ordered sources but may reduce performance. **Fix:** choose based on actual requirements, not a single run's behavior.

### Mistake 10 — Failing on null elements inside T[]

`Arrays.stream(T[])` can contain nulls. **Fix:** apply `filter(Objects::nonNull)` or appropriate null logic before invoking methods on elements.

### Mistake 11 — Using getExactSizeIfKnown as the post-filter count

Original array length does not reveal how many elements match a predicate. **Fix:** use `filter(...).count()` or an appropriate reduction.

### Mistake 12 — Calling Stream.sorted and expecting the source array to be sorted

`Arrays.stream(values).sorted()` only builds a pipeline step; `toArray()` creates a new result. **Fix:** use `Arrays.sort(values)` to mutate the original array directly.

### Mistake 13 — Assuming parallel is always faster

Task splitting, scheduling, merging, and contention carry overhead. **Fix:** prioritize correctness; benchmark both sequential and parallel on representative array sizes.

### Mistake 14 — Iterating char[] thinking you are iterating Unicode code points

`char` is a UTF-16 code unit, not necessarily a complete Unicode character. **Fix:** if input is text and code points are needed, consider `String.codePoints()` instead of splitting/traversing `char[]` as code points.

### Mistake 15 — Mutating the source while a Stream is processing

A lambda modifying elements of the traversed array can violate non-interference. **Fix:** use pure functions and collect new results separately; if mutating the source is required, design algorithms and synchronization outside the pipeline.

### Mistake 16 — Sharing one Spliterator across multiple threads

Do not assume a single Spliterator can be traversed/split concurrently. **Fix:** let the framework manage parallel pipelines or split into separate instances; do not invent thread-safety guarantees.

## 14. Choosing APIs in Practice

| Goal | Preferred API | Notes |
| --- | --- | --- |
| Sum, filter, aggregate `int[]` elements | `Arrays.stream(intArray)` | Returns `IntStream`, no boxing |
| Process `T[]` objects | `Arrays.stream(objectArray)` | Returns `Stream<T>` |
| Process only a segment of an array | `Arrays.stream(array,from,to)` | Range `[from,to)`, no array copy |
| Low-level source traversal/splitting | `Arrays.spliterator(array)` | Flags `ORDERED/SIZED/SUBSIZED` |
| Create Stream from existing Spliterator | `StreamSupport.stream(spliterator,false)` | Choose specialized overloads for primitives |
| Process large array across CPUs | `Arrays.stream(array).parallel()` | Measure performance; side-effect-free callbacks |
| Collect primitive results into an array | `IntStream.toArray()` | Returns new `int[]` |
| Collect primitives into wrapper List | `boxed().collect(toList())` | Incurs boxing and memory cost |
| Sort source array in place | `Arrays.sort(array)` | Mutates original array |
| Flatten `int[][]` | `Arrays.stream(matrix).flatMapToInt(Arrays::stream)` | Each source element is an `int[]` |
| Snapshot data before processing | `Arrays.copyOf(array,array.length)` | Needs synchronization if source mutates concurrently |

### 14.1. Production Readiness Checklist

1. **Which array type?** `T[]` or one of `int[]`/`long[]`/`double[]`? If `char[]`/`boolean[]`, design a different source.
2. **Only a segment needed?** Verify `startInclusive` and `endExclusive`, handle bounds.
3. **Can the array be null?** Define null-to-error or null-to-empty policy explicitly; avoid silent bugs.
4. **Can elements be null?** If `T[]`, handle before dereferencing.
5. **Need a copy or just processing?** `stream`/`spliterator` are not copy operations.
6. **Shared data across threads?** Never mutate the source illegally while running.
7. **Ordering required?** Distinguish encounter order from thread schedule/`forEach`.
8. **What is the terminal operation?** Streams are lazy, require a terminal op to execute, and are single-use.
9. **Is data large and CPU-bound?** Only consider `parallel` when appropriate.
10. **Using primitive specializations?** Avoid unnecessary boxing, check overflow/precision.

## 15. Exercises and Answers

**Question 1.** What do `Arrays.stream(new int[]{2,4,6}).count()` and `Stream.of(new int[]{2,4,6}).count()` return?

**Answer:** `3` and `1` respectively. The first is an `IntStream` of three numbers; the second is a `Stream<int[]>` containing one array.

**Question 2.** With `int[] a={10,20,30,40,50}`, what is `Arrays.stream(a,1,4).sum()`?

**Answer:** `90`, because it selects indices `1`, `2`, `3`, corresponding to `20`, `30`, `40`.

**Question 3.** Does `Arrays.stream(a,2,2)` fail if the array has at least two elements?

**Answer:** No, as long as boundary indices are valid; it creates an empty Stream. Having `endExclusive` equal `startInclusive` is valid.

**Question 4.** Can `Arrays.spliterator(new int[]{1,2,3})` report its exact size?

**Answer:** Yes. Array Spliterators have `SIZED`, so `getExactSizeIfKnown()` initially returns `3`.

**Question 5.** Which part does `trySplit()` on an `ORDERED` Spliterator return?

**Answer:** When a split succeeds, it returns a Spliterator covering a **prefix** of the untraversed portion; the remainder stays in the original Spliterator.

**Question 6.** Why do the two post-split parts sum to the pre-split count for arrays?

**Answer:** Array Spliterators report `SUBSIZED`, guaranteeing sub-branches also know exact sizes and splitting preserves total size.

**Question 7.** To create a Stream from `Spliterator.OfInt`, do you use `StreamSupport.stream` or `StreamSupport.intStream`?

**Answer:** `StreamSupport.intStream`, to obtain an `IntStream` with specialized primitive operations.

**Question 8.** What elements does `Arrays.stream(matrix)` contain when `matrix` has type `int[][]`?

**Answer:** It creates `Stream<int[]>`, where each element is a row. Use `flatMapToInt(Arrays::stream)` to stream all `int` values across all rows.

**Question 9.** Does `Arrays.stream(a).sorted().toArray()` modify `a`?

**Answer:** No. It creates a new result array; to mutate the source array, use `Arrays.sort(a)` or an appropriate algorithm.

**Question 10.** Can you call `Arrays.stream(char[])` or `Arrays.stream(boolean[])` in Java 8?

**Answer:** No, neither overload exists. Use indexed traversal or explicit conversion as needed.

**Question 11.** For a reference array containing null elements, is `Arrays.stream(values).map(String::length)` always safe?

**Answer:** No. Upon encountering null, `String::length` can throw NPE. Check/filter nulls beforehand if business rules permit.

**Question 12.** Why is `Arrays.stream(a).parallel()` not guaranteed to be faster?

**Answer:** Because splitting, scheduling, merging, and hardware limits can exceed computation cost. It needs a large enough, independent workload and reliable benchmarks.

## 16. Summary

- `Arrays.stream` creates a Stream from an **object array**, or a primitive Stream from **`int[]`/`long[]`/`double[]`**; there are no overloads for `boolean[]`, `char[]`, `float[]`, or other primitive arrays.
- Range overloads use **`[startInclusive, endExclusive)`** and do not automatically copy the array.
- `Arrays.spliterator` provides an object for **traversing and splitting ranges**; for arrays it reports `ORDERED`, `SIZED`, and `SUBSIZED`.
- `trySplit()` may return a prefix; array Spliterators expose exact branch sizes, yet are not required to always split evenly on a fixed schedule.
- `StreamSupport.stream/intStream/longStream/doubleStream` connects a Spliterator to a Stream and chooses sequential/parallel mode.
- **`Arrays.stream(int[])` differs from `Stream.of(int[])`:** the former streams the numbers, while the latter holds one element that is the whole array.
- Streams are lazy in intermediate steps, consumed by a terminal operation, and cannot be reused; do not depend on side effects in `peek`/`map`.
- **Do not mutate the source array during traversal** without proper synchronization and consistency design; do not share a mutable `List` via `parallel().forEach`.
- These core APIs have existed since **Java 8** and remain the standard approach for array processing.

### Official References

- [Oracle Java SE 8 — Arrays: stream and spliterator](https://docs.oracle.com/javase/8/docs/api/java/util/Arrays.html)
- [Oracle Java SE 26 — Arrays](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html)
- [Oracle Java SE 8 — Spliterator and characteristics](https://docs.oracle.com/javase/8/docs/api/java/util/Spliterator.html)
- [Oracle Java SE 26 — Spliterator: trySplit, SIZED, SUBSIZED](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.html)
- [Oracle Java SE 8 — StreamSupport](https://docs.oracle.com/javase/8/docs/api/java/util/stream/StreamSupport.html)
- [Oracle Java SE 8 — IntStream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/IntStream.html)
- [Oracle Java SE 26 — Stream API and terminal operations](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
