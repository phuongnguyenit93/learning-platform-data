# Arrays.stream for Objects and Primitives: Stream Sources from Arrays in Java

`java.util.Arrays.stream(...)` is the standard way to create a **Stream from a Java array**. It provides overloads for reference-element arrays (`T[]`) and exactly three primitive array types: `int[]`, `long[]`, and `double[]`. The result is not always `Stream<T>`: primitive numeric arrays have specialized streams to avoid unnecessary boxing.

This mechanism appeared in Java 8 and is still used in modern Java. This lesson uses current API semantics and favors standalone **Java 17+** examples that compile and run directly; features introduced after Java 8 such as `Stream.toList()` are explicitly noted. There is no need to use tricks depending on JDK internal structures.

**After this lesson, you should be able to answer accurately:**

1. When does `Arrays.stream(array)` produce `Stream<T>`, `IntStream`, `LongStream`, or `DoubleStream`?
2. Why does `Arrays.stream(new int[]{1,2,3})` differ from `Stream.of(new int[]{1,2,3})`?
3. Which elements do the `Arrays.stream(array, startInclusive, endExclusive)` overloads select, and which bounds cause errors?
4. How do you convert via `boxed()`, `mapToInt`, or `mapToObj` when an API requires a different type?
5. Why can't `byte[]`, `short[]`, `char[]`, `boolean[]`, and `float[]` be passed directly to `Arrays.stream`?
6. Is a two-dimensional array streamed by **rows** or by **inner elements**?
7. When should you use `sum`, `average`, `summaryStatistics`, `toArray`, or `toList`?
8. What should be avoided regarding `null`, modifying the array during traversal, side effects, and parallel streams?

## 1. Distinguishing the Data Array from the Stream Pipeline

An array is a structure storing elements in memory:

```java
String[] languages = {"Java", "Kotlin", "Scala"};
```

A Stream is **a way to describe and execute a traversal/processing pass** over data from a source. It does not copy the array into a new collection just because `stream` is called:

```java
Stream<String> words = Arrays.stream(languages);
```

These two snippets are **illustrative**, requiring imports `java.util.Arrays` and `java.util.stream.Stream`. `words` is a sequential Stream backed by the `languages` array. It can be chained with intermediate operations:

```java
List<Integer> lengths = Arrays.stream(languages)
        .map(String::length)
        .toList();
System.out.println(lengths); // [4, 6, 5]
```

This illustrative snippet requires `java.util.List`. `map` is an intermediate operation and executes through the pipeline when the terminal operation `toList()` requests the result. `Stream.toList()` was added in Java 16 and returns a list that does not support content/structure modifications; it fits when you only need results for reading.

**Three distinct concepts:**

- **Array**: the element source, with indices and fixed length.
- **Stream**: a processing pipeline over elements from the source, potentially lazy and consumed only once.
- **Terminal operation result**: a scalar, `Optional`, `List`, new array, or other effect, depending on the terminal method.

The array still exists after the stream is consumed; you can call `Arrays.stream(languages)` **again** to create a fresh stream. However, you cannot run a second terminal operation on **the same Stream instance** that has already been consumed.

## 2. Table of Important Arrays.stream Overloads

| Passed argument | Resulting stream type | Stream element type |
| --- | --- | --- |
| `String[]` | `Stream<String>` | `String` |
| `Person[]` | `Stream<Person>` | `Person` |
| `Integer[]` | `Stream<Integer>` | `Integer` wrapper |
| `int[]` | `IntStream` | `int` primitive |
| `long[]` | `LongStream` | `long` primitive |
| `double[]` | `DoubleStream` | `double` primitive |
| `String[][]` | `Stream<String[]>` | Each element is a `String[]` row |
| `int[][]` | `Stream<int[]>` | Each element is an `int[]` row |
| `byte[]`, `char[]`, `float[]`, `boolean[]`, `short[]` | **No direct overload** | Requires a different approach |

The overloads also have variants taking an **index range**:

```java
Arrays.stream(T[] array, int startInclusive, int endExclusive)
Arrays.stream(int[] array, int startInclusive, int endExclusive)
Arrays.stream(long[] array, int startInclusive, int endExclusive)
Arrays.stream(double[] array, int startInclusive, int endExclusive)
```

These four lines are **API descriptive signatures**, not direct Java calls: `T` is the type parameter of the generic method. Each method returns a **sequential stream** with encounter order matching the sequence of elements/indices in that slice of the array.

**Memory tip:** Java only has standard primitive stream specializations for `IntStream`, `LongStream`, and `DoubleStream`. Do not assume from `byte`, `boolean`, or `char` that the JDK also has `ByteStream`, `BooleanStream`, or `CharStream` — no such specialized stream types exist in `java.util.stream`.

## 3. Object Arrays: Arrays.stream(T[]) Returns Stream<T>

`Arrays.stream(T[])` applies to arrays whose **component type is a reference type**, such as `String[]`, `Integer[]`, `Customer[]`, or `List<String>[]` (when such an array validly exists).

```java
String[] names = {"An", "Binh", "Chi"};

List<String> selected = Arrays.stream(names)
        .filter(s -> s.length() > 2)
        .toList();

System.out.println(selected); // [Binh, Chi]
```

This is an illustrative snippet requiring `Arrays` and `List`. The lambda parameter `s` is inferred as `String`; `filter` preserves the encounter order of elements passing the condition; `toList()` produces a list in that order.

### Generic Type Is Inferred from the Array

```java
record Product(String id, int price) {}

Product[] products = {
    new Product("A", 20),
    new Product("B", 30)
};

List<String> codes = Arrays.stream(products)
        .map(Product::id)
        .toList();
```

This is an illustrative snippet that needs to be placed inside an appropriate class/method. `record` was standardized in Java 16 and works on Java 17+. `Arrays.stream(products)` has type `Stream<Product>`, `Product::id` returns `String`, and `codes` is `[A, B]`.

**Note:** `Arrays.stream(T[])` does not strip out `null`. If the array has a null element, the stream can still pass null to the mapper. Calling `String::length` on a null element can throw `NullPointerException`. With data that may contain null, decide on an explicit handling policy before using method references.

```java
String[] raw = {"A", null, "B"};

List<String> clean = Arrays.stream(raw)
        .filter(Objects::nonNull)
        .toList();

System.out.println(clean); // [A, B]
```

This illustration requires `java.util.Objects`. Do not silently discard null if null carries business meaning; filter only when an appropriate data rule applies.

## 4. int[]: Arrays.stream Returns IntStream, Not Stream<Integer>

```java
int[] scores = {5, 2, 7, 1};

IntStream values = Arrays.stream(scores);
int total = values.sum();

System.out.println(total); // 15
```

This illustration requires importing `java.util.stream.IntStream`. `IntStream` provides specialized terminal operations: `sum()`, `average()`, `min()`, `max()`, `summaryStatistics()`, and transformations on primitive values.

Why not `Stream<Integer>`? A `Stream<Integer>` holds references to `Integer` wrappers, whereas `IntStream` processes `int` values directly in specialized operations, avoiding per-element boxing/unboxing in steps where it is unnecessary.

### Common Computations

```java
int[] data = {4, 1, 3, 2};

int sum = Arrays.stream(data).sum();                 // 10
long count = Arrays.stream(data).count();            // 4
double avg = Arrays.stream(data).average()
        .orElseThrow();                              // 2.5
int min = Arrays.stream(data).min().orElseThrow();   // 1
int max = Arrays.stream(data).max().orElseThrow();   // 4
```

This illustrative snippet requires `Arrays`. Each computation creates a **fresh** stream from the same array because an `IntStream` cannot be reused after a terminal operation.

### Empty Array and Optional

```java
int[] empty = {};

System.out.println(Arrays.stream(empty).sum()); // 0
System.out.println(Arrays.stream(empty).count()); // 0
System.out.println(Arrays.stream(empty).average().isPresent()); // false
```

This is an illustration. `sum()` returns the identity `0` for an empty set, whereas `average()` returns `OptionalDouble.empty()` because there is no mathematical average of 0 elements. Similarly, `min()`/`max()` return `OptionalInt.empty()` when there are no elements.

Do not write `average().getAsDouble()` without checking if the array could be empty; use `orElse(...)`, `orElseThrow()`, or branch on `isPresent()` per business requirements.

## 5. long[]: LongStream and Long Integer Aggregations

```java
long[] amounts = {1_000_000_000L, 2_000_000_000L, 3_000_000_000L};

long total = Arrays.stream(amounts).sum();
System.out.println(total); // 6000000000
```

This is an illustration. Trying to store the sum `6_000_000_000` in an `int` exceeds the 32-bit integer range; `LongStream` allows the sum to operate with `long`.

`LongStream` has `sum`, `min`, `max`, `average`, and `summaryStatistics` just like `IntStream`. However, **`long` still has limits**, and `long` integer addition overflow can also occur. Do not treat `LongStream.sum()` as an unbounded numeric type. For accounting problems needing specific precision/scale, consider `BigDecimal` or an appropriate arithmetic strategy instead of `double` or arbitrary integer sums.

### When int[] Risks Summing Beyond int

```java
int[] measurements = {1_500_000_000, 1_500_000_000};

long safeTotal = Arrays.stream(measurements)
        .asLongStream()
        .sum();

System.out.println(safeTotal); // 3000000000
```

This is an illustration. `asLongStream()` widens each `int` value to `long` before summing. Do not call `IntStream.sum()` and cast the result to `long`, because if the `int` sum has already overflowed, casting **afterward** does not recover the exact value.

## 6. double[]: DoubleStream for Floating-Point Computations

```java
double[] weights = {1.5, 2.0, 2.5};

double sum = Arrays.stream(weights).sum();
double avg = Arrays.stream(weights).average().orElseThrow();

System.out.println(sum); // 6.0
System.out.println(avg); // 2.0
```

This is an illustrative snippet. `DoubleStream` uses primitive `double`, providing `sum`, `average`, `min`, `max`, `summaryStatistics`, and appropriate mappings.

### Beware Floating-Point Precision

`double` addition is subject to IEEE 754: `0.1 + 0.2` has no exact binary representation of decimal fractions. With multi-element computations, different groupings can produce rounding differences; libraries may also use compensated summation techniques to improve accuracy. Do not test `double` by assuming every decimal number has an exact representation.

`DoubleStream` is not a substitute for `BigDecimal` in monetary calculations. If domain-exact decimal/rounding rules are required, use the appropriate numeric model.

### NaN and Infinity

A `double[]` array can contain `Double.NaN`, `POSITIVE_INFINITY`, or `NEGATIVE_INFINITY`. Arithmetic operations have contracts for these cases. When external data may contain special values, define an explicit filtering/rejection policy before reporting an average or sum, rather than assuming every `double` is finite.

## 7. Range Variants: [startInclusive, endExclusive)

Each `Arrays.stream` overload above also has a variant traversing only **a contiguous slice** of the array.

```java
int[] values = {10, 20, 30, 40, 50};

int[] middle = Arrays.stream(values, 1, 4).toArray();

System.out.println(Arrays.toString(middle)); // [20, 30, 40]
```

This is an illustration. Index `1` is **included**, index `4` is **excluded**. The length formula of the slice is `endExclusive - startInclusive` when both bounds are valid.

| Call | Selected elements | Result |
| --- | --- | --- |
| `Arrays.stream(values,0,5)` | All 5 elements | `[10,20,30,40,50]` |
| `Arrays.stream(values,1,4)` | Indices 1,2,3 | `[20,30,40]` |
| `Arrays.stream(values,3,3)` | Empty slice | `[]` |
| `Arrays.stream(values,5,5)` | Empty slice at end | `[]` |
| `Arrays.stream(values,-1,2)` | Negative bound | Throws `ArrayIndexOutOfBoundsException` |
| `Arrays.stream(values,4,3)` | `endExclusive < startInclusive` | Throws `ArrayIndexOutOfBoundsException` |
| `Arrays.stream(values,0,6)` | `endExclusive > length` | Throws `ArrayIndexOutOfBoundsException` |

**Note:** because these are arrays, boundary violations on `Arrays.stream(array,start,end)` are documented by the API as throwing `ArrayIndexOutOfBoundsException`, not necessarily a generic `IndexOutOfBoundsException` in every description.

### Range on object[]

```java
String[] letters = {"A", "B", "C", "D"};

List<String> slice = Arrays.stream(letters, 1, 3).toList();

System.out.println(slice); // [B, C]
```

This is an illustration. The result is built from elements at indices 1 and 2. Range itself **does not return an array copy**, it creates a stream over the requested portion of the array; `toList` is the terminal operation producing the new result.

### Range on long[] and double[]

```java
long[] times = {10L, 20L, 30L};
double[] rates = {1.5, 2.5, 3.5};

System.out.println(Arrays.stream(times, 1, 3).sum());  // 50
System.out.println(Arrays.stream(rates, 0, 2).sum());   // 4.0
```

These are illustrations. When computing over an array window with known start/end indices, the range overload states intent more clearly than creating a full stream and calling `skip`/`limit`. For complex queries, the choice also depends on pipeline performance and readability.

## 8. Arrays.stream vs. Stream.of: The Primitive Array Trap

`Stream.of(...)` and `Arrays.stream(...)` are not completely interchangeable.

### With Object Arrays

```java
String[] words = {"Java", "API"};

Stream<String> a = Arrays.stream(words);
Stream<String> b = Stream.of(words);
```

This illustration requires `Stream`. With a `String[]` reference array, both expressions normally yield a `Stream<String>` of two strings thanks to `Stream.of`'s varargs overload.

### With int[]: Completely Different Types

```java
int[] numbers = {1, 2, 3};

IntStream ints = Arrays.stream(numbers);
Stream<int[]> oneArray = Stream.of(numbers);

System.out.println(ints.count());       // 3
System.out.println(oneArray.count());   // 1
```

This illustration requires `IntStream` and `Stream`. `Stream.of(numbers)` treats the entire `int[]` as **one reference element**, rather than creating an `IntStream` of 1, 2, 3.

Conclusion:

- To traverse **each int**, use `Arrays.stream(int[])` or `IntStream.of(1,2,3)`.
- To get a stream **containing only the int[] object as an element**, `Stream.of(numbers)` can fit if the intent is explicit.
- Do not write `Stream<Integer> s = Stream.of(numbers);` expecting each `int` to be boxed — they are not the same type.

### Arrays.asList and Primitive Arrays

A similar trap:

```java
int[] numbers = {1, 2, 3};

List<int[]> list = Arrays.asList(numbers);
System.out.println(list.size()); // 1
```

This is an illustration. `Arrays.asList(numbers)` has one element of type `int[]`, not a three-element `List<Integer>`. If you genuinely need a `List<Integer>`, use `Arrays.stream(numbers).boxed().toList()`.

## 9. Boxing/Unboxing When Converting Between Primitive Streams and Object Streams

`IntStream`, `LongStream`, and `DoubleStream` provide `boxed()`:

```java
int[] numbers = {4, 1, 3};

List<Integer> boxed = Arrays.stream(numbers)
        .boxed()
        .toList();

System.out.println(boxed); // [4, 1, 3]
```

This is an illustration. `boxed()` returns `Stream<Integer>`, after which `toList` creates `List<Integer>`. Similarly, `LongStream.boxed()` returns `Stream<Long>` and `DoubleStream.boxed()` returns `Stream<Double>`.

**When should you box?** When the target API genuinely requires object references, such as `List<Integer>` or a mapper needing wrappers. If you only compute `sum`, `average`, or `max`, stay in `IntStream` to avoid pointless boxing.

### mapToObj Is Not the Same as boxed

```java
String[] labels = Arrays.stream(new int[] {3, 5, 7})
        .mapToObj(n -> "ID-" + n)
        .toArray(String[]::new);

System.out.println(Arrays.toString(labels)); // [ID-3, ID-5, ID-7]
```

This is an illustration. `mapToObj` turns each `int` into **an object created by the lambda**, here a `String`. `boxed()` only wraps into the corresponding wrapper type, not creating labels or DTOs.

### From Stream<Integer> Back to IntStream

```java
Integer[] numbers = {2, 4, 6};

int sum = Arrays.stream(numbers)
        .mapToInt(Integer::intValue)
        .sum();

System.out.println(sum); // 12
```

This is an illustration. `Integer[]` is an object array, so `Arrays.stream(numbers)` returns `Stream<Integer>`. `mapToInt(Integer::intValue)` performs unboxing to convert to `IntStream`.

If the `Integer[]` array contains a null element, calling `intValue()` on null throws `NullPointerException`. Filter/validate nulls before unboxing if the domain allows them.

## 10. Primitive Arrays Without Direct Arrays.stream Overloads

Java has eight primitive types, yet only three specialized primitive stream types for `int`, `long`, and `double`. Therefore, the calls below **do not compile**:

```java
// WRONG: no overload Arrays.stream(byte[]).
// Arrays.stream(new byte[] {1, 2});

// WRONG: no overload Arrays.stream(short[]).
// Arrays.stream(new short[] {1, 2});

// WRONG: no overload Arrays.stream(char[]).
// Arrays.stream(new char[] {'A', 'B'});

// WRONG: no overload Arrays.stream(float[]).
// Arrays.stream(new float[] {1.5f, 2.5f});

// WRONG: no overload Arrays.stream(boolean[]).
// Arrays.stream(new boolean[] {true, false});
```

**Do not cast the whole array** `(int[]) bytes` to "promote" `byte[]` to `int[]`. Primitive array types are distinct runtime array classes; there is no element-wise numeric cast for an entire array.

### byte[] and short[]: Use IntStream.range Over Indices

```java
byte[] bytes = {1, 2, 3};

int total = IntStream.range(0, bytes.length)
        .map(i -> bytes[i])
        .sum();

System.out.println(total); // 6
```

This is an illustration. `bytes[i]` is **widened** from `byte` to `int` inside the mapper. Do the same for `short[]`, or use a simple loop when a pipeline brings no clear benefit.

### char[]: Each char Is a UTF-16 Code Unit

```java
char[] letters = {'A', 'B'};

int[] units = IntStream.range(0, letters.length)
        .map(i -> letters[i])
        .toArray();

System.out.println(Arrays.toString(units)); // [65, 66]
```

This is an illustration. A `char` is a **UTF-16 code unit**, not synonymous with a Unicode code point or a grapheme cluster. If the goal is to process Unicode text by code points, you can use `String.codePoints()`, whereas text by code units uses `String.chars()`. Do not take a `char[]` and assume every visible character on screen occupies a single `char`.

### float[]: Use DoubleStream or a Loop Depending on Semantics

```java
float[] readings = {1.5f, 2.5f, 3.0f};

double total = IntStream.range(0, readings.length)
        .mapToDouble(i -> readings[i])
        .sum();

System.out.println(total); // 7.0
```

This is an illustration. Each `float` is widened to `double`. Converting to `double` does not recover decimal precision already lost when reading a `float`; it merely performs Java's standard numeric conversion.

### boolean[]: Count or Filter by Index

```java
boolean[] flags = {true, false, true, true};

long enabled = IntStream.range(0, flags.length)
        .filter(i -> flags[i])
        .count();

System.out.println(enabled); // 3
```

This is an illustration. If you only need a simple counting loop, a `for` loop is also very readable and can have less overhead. You are not required to force every array into a Stream.

### Creating an Object Stream for Unsupported Primitive Arrays

If you genuinely need `Stream<Byte>` or `Stream<Character>`, you can use `IntStream.range(0,array.length).mapToObj(i -> array[i])`; the primitive values will be boxed into the appropriate wrapper per the target type. However, this incurs boxing overhead and is unnecessary for simple numeric computations.

## 11. Two-Dimensional Arrays: Stream Rows Before Flattening

`int[][]` is an array of `int[]`. Because **each `int[]` row is a reference**, the generic overload `Arrays.stream(T[])` is selected and produces `Stream<int[]>`.

```java
int[][] grid = {
    {1, 2},
    {3},
    {4, 5, 6}
};

Stream<int[]> rows = Arrays.stream(grid);
List<Integer> rowLengths = rows
        .map(row -> row.length)
        .toList();

System.out.println(rowLengths); // [2, 1, 3]
```

This is an illustration. `Arrays.stream(grid)` **does not** automatically produce an `IntStream` containing the numbers 1,2,3,4,5,6.

### Flattening into an IntStream

```java
int[][] grid = {
    {1, 2},
    {3},
    {4, 5, 6}
};

int[] flat = Arrays.stream(grid)
        .flatMapToInt(Arrays::stream)
        .toArray();

System.out.println(Arrays.toString(flat)); // [1, 2, 3, 4, 5, 6]
```

This is an illustration. `flatMapToInt(Arrays::stream)` applies `Arrays.stream(int[])` to each row and merges the primitive elements into a single `IntStream`.

### With String[][], Use flatMap

```java
String[][] words = {
    {"a", "b"},
    {"c"}
};

List<String> all = Arrays.stream(words)
        .flatMap(Arrays::stream)
        .toList();

System.out.println(all); // [a, b, c]
```

This is an illustration. For `String[][]`, `Arrays.stream(words)` creates `Stream<String[]>`, and `flatMap(Arrays::stream)` creates `Stream<String>`.

**Watch out for null rows:** a two-dimensional array in Java can contain a null row. `Arrays::stream` receiving a null row cannot process it as a valid array. If external data may have null rows, validate first or explicitly define that null rows are treated as empty:

```java
int[][] possibleNullRows = {{1, 2}, null, {3}};
int[] flat = Arrays.stream(possibleNullRows)
        .flatMapToInt(row ->
                row == null ? IntStream.empty() : Arrays.stream(row))
        .toArray();
```

This is an illustration; the result is `[1,2,3]`. Choose this policy only if business rules allow skipping null rows; in strict data systems, failing fast may be more appropriate.

## 12. Stream.toArray(): Exact Array Result Types

Primitive streams have `toArray()` returning the corresponding primitive array:

| Stream | `toArray()` |
| --- | --- |
| `IntStream` | `int[]` |
| `LongStream` | `long[]` |
| `DoubleStream` | `double[]` |

Example:

```java
int[] doubled = Arrays.stream(new int[] {1, 2, 3})
        .map(x -> x * 2)
        .toArray();

System.out.println(Arrays.toString(doubled)); // [2, 4, 6]
```

This is an illustration. For object `Stream<T>`, it is different: the no-arg `toArray()` returns `Object[]`, whereas the overload taking `IntFunction<A[]>` can create the exact component type:

```java
String[] upper = Arrays.stream(new String[] {"a", "b"})
        .map(String::toUpperCase)
        .toArray(String[]::new);

System.out.println(Arrays.toString(upper)); // [A, B]
```

This is an illustration. `String[]::new` is an array constructor reference; if the pipeline yields `Integer`, you cannot arbitrarily pass a `String[]::new` generator to store incompatible values expecting automatic conversion.

### toList() or toArray()?

- **`toList()`:** when the target needs a read-only list, convenient for modern APIs. Added in Java 16, it returns an unmodifiable List.
- **`toArray()` on primitive Stream:** when a primitive array is needed to interoperate with APIs/high-performance code.
- **`toArray(T[]::new)` on object Stream:** when the exact runtime array component type is needed.
- **`Collectors.toCollection(ArrayList::new)`:** when a mutable list of an explicit type is genuinely needed.

Do not treat `Stream.toList()` as a drop-in replacement for `Collectors.toList()` across an application if legacy code relies on mutating the resulting list; by contract, `Collectors.toList()` does not guarantee a fixed type/mutability, so state collection requirements explicitly.

## 13. summaryStatistics(): Reducing Multiple Traversals When Several Metrics Are Needed

Instead of creating separate streams for `sum`, `min`, `max`, and `count`, you can use `summaryStatistics()`:

```java
int[] scores = {4, 1, 3, 2};

IntSummaryStatistics stats = Arrays.stream(scores)
        .summaryStatistics();

System.out.println(stats.getCount());   // 4
System.out.println(stats.getSum());     // 10
System.out.println(stats.getMin());     // 1
System.out.println(stats.getMax());     // 4
System.out.println(stats.getAverage()); // 2.5
```

This illustration requires importing `java.util.IntSummaryStatistics`. `LongSummaryStatistics` and `DoubleSummaryStatistics` exist analogously.

Notes:

- `getCount()` returns `long`; for very large arrays, keep the API's type.
- `getAverage()` is `double`; do not cast it to int and call it the average.
- `getMin()`/`getMax()` on summary statistics of an **empty set** have sentinel values per contract; if you need to distinguish "no data" from a real value, check `getCount()==0` first.
- `IntStream`'s `sum()` can overflow int; `IntSummaryStatistics` stores the sum as `long` and has its own semantics for summing many values.

**When is it worth using?** When you genuinely need multiple statistics over the same data in a single logical traversal. If you only need the sum, `Arrays.stream(values).sum()` is clearer.

## 14. Ordered Source, Sequential by Default, and Optional Parallel

`Arrays.stream(...)` creates a **sequential stream**. To allow parallel processing:

```java
int[] data = {1, 2, 3, 4};

int total = Arrays.stream(data)
        .parallel()
        .sum();

System.out.println(total); // 10
```

This is an illustration. Parallel mode does not mean every operation is guaranteed faster, does not promise a specific thread count, and does not promise callback execution order. With an array source, encounter order by index still exists; an order-preserving terminal operation such as `toArray` or `toList` can produce results in source order despite parallel computation.

### Avoid Side Effects on Shared Mutable State

```java
List<Integer> destination = new ArrayList<>();

// DO NOT: ArrayList is not thread-safe.
Arrays.stream(new int[] {1, 2, 3})
        .parallel()
        .forEach(destination::add);
```

This is a **counter-example snippet**, requiring `List`/`ArrayList`. The invocation order of `forEach` is not guaranteed on a parallel stream; a shared `ArrayList` also risks race conditions.

The right way when you want a result array:

```java
int[] doubled = Arrays.stream(new int[] {1, 2, 3})
        .parallel()
        .map(x -> x * 2)
        .toArray();
```

The resulting array is `[2,4,6]` in encounter order. No shared mutable collection across threads is needed.

### Do Not Modify the Source Array While Using the Stream

The `Arrays.stream` documentation expects the input array to remain **unmodified during use**. Streams do not guarantee correct behavior when the source is improperly interfered with during traversal. Example:

```java
int[] values = {1, 2, 3};

// DO NOT: callback modifies the source itself inside the pipeline.
int[] unsafe = Arrays.stream(values)
        .map(x -> {
            values[0] = 99;
            return x;
        })
        .toArray();
```

This is a **counter-example**; do not treat a fixed stdout as standard. It violates non-interference with the source; the result also depends on when elements are read. Transform into a new array or complete mutations before creating/consuming the pipeline.

If a snapshot is needed to protect against changes from other code, create an appropriate copy beforehand:

```java
int[] snapshot = Arrays.copyOf(values, values.length);
int[] output = Arrays.stream(snapshot).map(x -> x * 2).toArray();
```

This is an illustration. Copying separates array storage, though for **object[]**, `clone`/`copyOf` only copies the reference array (shallow copy) and does not deep-copy the referenced objects.

## 15. Why Does Array Stream Differ from Collection.stream()?

A Java array does not implement `Collection` and does not have an instance `stream()` method. Therefore:

```java
int[] numbers = {1, 2, 3};

// WRONG: arrays do not have .stream().
// numbers.stream();

// RIGHT:
int total = Arrays.stream(numbers).sum();
```

This is an illustrative snippet. With `List<Integer>`, `list.stream()` creates an object `Stream<Integer>`; with `int[]`, `Arrays.stream(numbers)` creates an `IntStream`.

| Need | Approach to consider |
| --- | --- |
| Already have `String[]` | `Arrays.stream(strings)` |
| Already have `int[]` and need sum | `Arrays.stream(ints).sum()` |
| Already have `List<String>` | `list.stream()` |
| Want a few ints in a pipeline | `IntStream.of(1,2,3)` |
| Want a contiguous integer sequence | `IntStream.range(start,end)` |
| Want variadic arguments as an object stream | `Stream.of(obj1,obj2,...)` |
| Want to view `int[][]` row by row | `Arrays.stream(matrix)` |
| Want all `int` elements in `int[][]` | `Arrays.stream(matrix).flatMapToInt(Arrays::stream)` |

Do not call `Arrays.asList(intArray).stream()` believing you will get individual `int` numbers; that yields a `Stream<int[]>` with one element being the entire array.

## 16. Empty Arrays, Null Arrays, and Validation

### Empty Array Is Valid

```java
int[] none = {};

System.out.println(Arrays.stream(none).count()); // 0
System.out.println(Arrays.stream(none).sum());   // 0
```

No intermediate empty collection needs to be created. Streaming from an empty array is valid; `min`, `max`, and `average` return empty Optionals accordingly.

### A Null Array Is Not an Empty Array

```java
int[] missing = null;

// Throws NullPointerException when called:
 // Arrays.stream(missing);
```

This is an **error-illustration snippet**, with the call commented out. You should not present `Arrays.stream(null)` as a call that always resolves to one specific overload, because Java has multiple overloads for array types with no suitable subtype relation, and a literal `null` can cause a **compile-time overload ambiguity error**. Use a typed variable `int[] missing` to illustrate a runtime `NullPointerException` when the function contract requires a non-null array.

If the application contract treats a null array as empty, convert it at an explicit boundary:

```java
int[] safe = missing == null ? new int[0] : missing;
long count = Arrays.stream(safe).count();
```

This is an illustration. This policy **should not be applied silently** if null means "data not yet loaded," "access denied," or an error the caller needs to know about.

### Null Elements in object[] Are a Separate Issue

`Arrays.stream(new String[] {null})` is a valid stream with **one null element**, not an empty stream. Some terminal operations such as `findFirst` can throw `NullPointerException` if the selected element is null because `Optional` cannot hold null; validate/filter per domain rules before using such operations.

## 17. Performance: How Does Primitive Specialization Help?

With an `int[]` already in memory, `IntStream` does not have to allocate an `Integer` wrapper for each element just to perform primitive operations. This can reduce allocation and boxing/unboxing cost compared to a `Stream<Integer>` pipeline.

However, "primitive stream is always faster than every `for` loop" is a claim with **no general guarantee**. Performance depends on:

- Array size and repetition frequency.
- Mapper/filter cost and JVM optimization capability.
- Boxing when using `boxed` or APIs requiring object streams.
- Lambda capture, allocation, and pipeline construction overhead.
- Sequential/parallel mode and element count.
- Data characteristics and cache/locality.

For an array of a few elements and a very simple sum, a `for` loop can be clear and fast. For complex transformation/aggregation chains, streams express the goal clearly. When performance optimization matters, use a reliable benchmark such as JMH with warmup and controlled side effects; do not decide on gut feeling alone.

### Avoid Premature Boxing

```java
int[] numbers = {1, 2, 3, 4};

// Directly on primitives:
int sum = Arrays.stream(numbers).sum();

// Box only when List<Integer> is actually needed:
List<Integer> list = Arrays.stream(numbers).boxed().toList();
```

This is an illustration. If the end of the pipeline only uses sum/min/max, prefer keeping a primitive stream throughout.

## 18. Complete Java 17+ Program

The following program tests:

- An object array and a slice of an object array;
- `int[]` with sum and range slice;
- `long[]`, `double[]`, and aggregations;
- `Integer[]` vs. `int[]`;
- `boxed()`, `mapToObj()`, `toArray(String[]::new)`;
- `int[][]` treated as a stream of rows and how to flatten it;
- `char[]`/`boolean[]` where no `Arrays.stream` overload exists;
- `Stream.of(int[])` having **one array element**, unlike `IntStream`;
- empty arrays and a parallel pipeline preserving encounter order.

Save verbatim as **ArraysStreamDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class ArraysStreamDemo {

    public static void main(String[] args) {
        String[] words = {"java", "stream", "api"};

        List<String> wordList = Arrays.stream(words).toList();
        List<String> wordSlice = Arrays.stream(words, 1, 3).toList();
        List<Integer> lengths = Arrays.stream(words)
                .map(String::length)
                .toList();

        System.out.println("objects=" + wordList);
        System.out.println("objectSlice=" + wordSlice);
        System.out.println("lengths=" + lengths);

        int[] numbers = {4, 1, 3, 2};
        System.out.println("intSum=" + Arrays.stream(numbers).sum());
        System.out.println("intSlice=" + Arrays.toString(
                Arrays.stream(numbers, 1, 3).toArray()));
        System.out.println("intAverage=" +
                Arrays.stream(numbers).average().orElseThrow());

        List<Integer> boxed = Arrays.stream(numbers)
                .boxed()
                .toList();
        System.out.println("boxed=" + boxed);

        String[] labels = Arrays.stream(numbers)
                .mapToObj(n -> "N" + n)
                .toArray(String[]::new);
        System.out.println("labels=" + Arrays.toString(labels));

        long[] longs = {
                1_000_000_000L, 2_000_000_000L, 3_000_000_000L
        };
        double[] doubles = {1.5, 2.0, 2.5};

        System.out.println("longSum=" + Arrays.stream(longs).sum());
        System.out.println("doubleSum=" + Arrays.stream(doubles).sum());
        System.out.println("doubleAverage=" +
                Arrays.stream(doubles).average().orElseThrow());

        Integer[] wrappers = {2, 4, 6};
        System.out.println("wrapperSum=" +
                Arrays.stream(wrappers)
                        .mapToInt(Integer::intValue)
                        .sum());

        int[][] matrix = {{1, 2}, {3}, {4, 5}};
        int[] rowLengths = Arrays.stream(matrix)
                .mapToInt(row -> row.length)
                .toArray();
        int[] flattened = Arrays.stream(matrix)
                .flatMapToInt(Arrays::stream)
                .toArray();

        System.out.println("rows=" + Arrays.toString(rowLengths));
        System.out.println("flattened=" + Arrays.toString(flattened));

        char[] letters = {'A', 'B'};
        int[] codeUnits = IntStream.range(0, letters.length)
                .map(i -> letters[i])
                .toArray();
        System.out.println("charUnits=" + Arrays.toString(codeUnits));

        boolean[] flags = {true, false, true};
        long trueCount = IntStream.range(0, flags.length)
                .filter(i -> flags[i])
                .count();
        System.out.println("trueCount=" + trueCount);

        Stream<int[]> singleton = Stream.of(numbers);
        System.out.println("streamOfPrimitiveArrayCount=" +
                singleton.count());

        String[] possibleNulls = {"A", null, "B"};
        System.out.println("nonNull=" +
                Arrays.stream(possibleNulls)
                        .filter(Objects::nonNull)
                        .toList());

        System.out.println("emptyAveragePresent=" +
                Arrays.stream(new int[0]).average().isPresent());

        List<String> parallelOrdered = Arrays.stream(words)
                .parallel()
                .map(String::toUpperCase)
                .toList();
        System.out.println("parallelOrdered=" + parallelOrdered);
    }
}
```

Compile/run:

```bash
javac ArraysStreamDemo.java
java ArraysStreamDemo
```

**Deterministic stdout:**

```text
objects=[java, stream, api]
objectSlice=[stream, api]
lengths=[4, 6, 3]
intSum=10
intSlice=[1, 3]
intAverage=2.5
boxed=[4, 1, 3, 2]
labels=[N4, N1, N3, N2]
longSum=6000000000
doubleSum=6.0
doubleAverage=2.0
wrapperSum=12
rows=[2, 1, 2]
flattened=[1, 2, 3, 4, 5]
charUnits=[65, 66]
trueCount=2
streamOfPrimitiveArrayCount=1
nonNull=[A, B]
emptyAveragePresent=false
parallelOrdered=[JAVA, STREAM, API]
```

### Checking Each Output Group

1. **`objects` and `objectSlice`**: the object array yields `Stream<String>`, full array has three elements; range `[1,3)` takes `stream` and `api`.
2. **`lengths`**: mapper `String::length` gives character counts 4, 6, and 3.
3. **`intSum`/`intSlice`/`intAverage`**: `int[] {4,1,3,2}` has sum 10, slice `[1,3)` is `[1,3]`, average is 2.5.
4. **`boxed` and `labels`**: `boxed()` creates `Integer` wrapper values, while `mapToObj` creates `String` values of pattern `N...`.
5. **`longSum`**: sum of 1 + 2 + 3 billion is 6 billion, computed in `LongStream` with type `long`.
6. **`doubleSum`/`doubleAverage`**: values 1.5, 2.0, 2.5 have sum 6.0 and average 2.0.
7. **`wrapperSum`**: `Integer[]` creates an object Stream; `mapToInt` unboxes to sum, total 12.
8. **`rows`**: two-dimensional array with three rows of lengths 2, 1, 2.
9. **`flattened`**: `flatMapToInt(Arrays::stream)` merges row values into `[1,2,3,4,5]`.
10. **`charUnits`**: `'A'` and `'B'` have UTF-16 code units 65 and 66.
11. **`trueCount`**: filters indices whose boolean value is true, result is 2.
12. **`Stream.of(numbers)`**: stream has one element which is **the entire int[] array**, so `count()` is 1.
13. **`nonNull`**: `filter(Objects::nonNull)` drops the single null element.
14. **`emptyAveragePresent`**: an empty `int[]` array has no average value.
15. **`parallelOrdered`**: `parallel()` enables parallel computation, while `toList()` preserves the object array's encounter order, giving `[JAVA, STREAM, API]`.

The program prints no non-deterministic `parallel().forEach(...)` operations and uses no side effects inside mappers. Therefore, the output above does not depend on how the JVM schedules parallel tasks.

## 19. Designing Pipelines for Real-World Problems

### Keeping Only Elements Above a Threshold

```java
int[] measurements = {7, 12, 4, 18, 9};

int[] above10 = Arrays.stream(measurements)
        .filter(x -> x > 10)
        .toArray();

System.out.println(Arrays.toString(above10)); // [12, 18]
```

Illustrative snippet. `IntStream.filter` takes an `IntPredicate`, preserving primitive values and encounter order.

### Counting Matching Object Records

```java
String[] keys = {"A-1", "B-2", "A-3"};

long aCount = Arrays.stream(keys)
        .filter(key -> key.startsWith("A-"))
        .count();

System.out.println(aCount); // 2
```

This is an illustration. If the array may contain null, check before calling `startsWith`.

### Choosing Statistics Instead of Creating Unnecessary Collections

```java
int[] costs = {5, 8, 3};

int largest = Arrays.stream(costs)
        .max()
        .orElseThrow();

System.out.println(largest); // 8
```

There is no need for `boxed().sorted().toList()` just to find the max of a numeric array. The `max` terminal expresses the exact intent without materializing an intermediate list.

### Processing an Explicit Index Slice

```java
double[] temperatures = {16.0, 18.0, 20.0, 22.0};

double windowAverage = Arrays.stream(temperatures, 1, 3)
        .average()
        .orElseThrow();

System.out.println(windowAverage); // 19.0
```

This is an illustration. Bounds `1` and `3` are understood as array indices, not temperature values or element counts. When indices are computed from external input, validate `0 <= start <= end <= array.length` before calling to produce contextual application errors.

## 20. Common Mistakes

| Issue | Cause | Fix |
| --- | --- | --- |
| Assigning `Arrays.stream(int[])` to `Stream<Integer>` | Overload returns `IntStream` | Keep `IntStream` or call `boxed()` |
| `Stream.of(intArray).count()` returns 1 | Entire array is one reference element | Use `Arrays.stream(intArray)` |
| `Arrays.asList(intArray)` becomes a one-element list | Varargs does not box each int to Integer | Use `Arrays.stream(intArray).boxed().toList()` |
| `Arrays.stream(char[])` does not compile | No overload for `char[]` | `IntStream.range`/`String.chars()` depending on data |
| `Arrays.stream(float[])` does not compile | No `FloatStream` | `IntStream.range(...).mapToDouble(...)` if needed |
| Converting `int[]` to `long[]` by casting | Primitive array types are distinct | `Arrays.stream(ints).asLongStream().toArray()` |
| Reading `Arrays.stream(int[][])` as stream of ints | Generic overload returns `Stream<int[]>` | `flatMapToInt(Arrays::stream)` |
| Range accidentally includes last element | `endExclusive` is excluded | Use `[start,end)` bounds |
| Calling `average().getAsDouble()` on empty array | `OptionalDouble.empty()` | Check presence or specify explicit fallback |
| `NullPointerException` with `Integer[]` | Unboxing null | Validate/filter before `mapToInt` |
| `NullPointerException` with `String[]` | Mapper calls method on null | Define a null policy |
| Modifying array while stream is traversing | Violates non-interference | Complete mutation beforehand or copy |
| Summing large ints then casting to long | Int sum has already overflowed | Promote via `asLongStream` before sum |
| Comparing parallel `forEach` output order | No ordering guarantee | Use `toArray`/`toList` or `forEachOrdered` if needed |
| Using a stream once then running a second terminal | Stream is single-use | Create a fresh stream from the array |
| Treating `toList()` as mutable | `Stream.toList()` returns unmodifiable list | Choose an explicit mutable collection |

### Dangerous Mistake: Testing Based on Unguaranteed Order

`Arrays.stream(array)` has encounter order by indices, and many terminal operations preserve order. However, if you call `unordered()` or use `parallel().forEach(...)`, do not treat console output as a deterministic sequence merely because a few runs look identical.

**Proper testing:** compare result arrays/lists when the operation commits to preserving encounter order; if order does not matter, compare sorted lists/multisets or contractual aggregations rather than relying on thread scheduling.

## 21. Choosing a Solution: Primitive Stream or Loop?

You should never force Streams where a loop is clearer. For example, with byte data:

```java
byte[] bytes = {1, 2, 3};
long sum = 0;

for (byte b : bytes) {
    sum += b;
}

System.out.println(sum); // 6
```

This is an illustration. This approach is valid, readable, and avoids creating an `IntStream.range` just to iterate over a few elements.

**Choose Stream when** the task is a transformation/filtering/aggregation pipeline easily expressed with functional operations, or when a downstream API takes a Stream.

**Choose a loop when** you need complex index manipulation with local mutable state, controlled break/continue handling, or benchmarks show stream overhead is unsuitable.

Using primitive arrays does not automatically make functional style better. The goal is **code that obeys contracts, is readable, testable, and fits the workload**.

## 22. Checklist for Reading an Arrays.stream Call

When you see a line `Arrays.stream(input)`, ask yourself:

1. **What is the static type of input?** `T[]`, `int[]`, `long[]`, `double[]`, or a two-dimensional array?
2. **Which overload is selected?** Determine the exact return type rather than guessing `Stream<T>` in every case.
3. **Does the pipeline need primitives or wrappers?** If only summing/min/max, keep primitives; if `List<Integer>` is needed, use `boxed`.
4. **Is an array slice needed?** Use the `[startInclusive,endExclusive)` overload with valid bounds.
5. **Can null appear?** Null array and null element are two different risks.
6. **Is there a multidimensional array?** Do you want rows or all inner values?
7. **Is there numeric type conversion?** Promote to `long`/`double` at the right time to avoid overflow or unwanted precision issues.
8. **Is the source modified during traversal?** If so, eliminate interference.
9. **What is the terminal output?** `int[]`, `List<String>`, `OptionalDouble`, or a scalar?
10. **Are parallel execution and side effects present?** Do not share unsynchronized mutable state; do not infer callback invocation order.
11. **Could the API receive an empty array?** Check Optionals for min/max/average.
12. **Do you actually need a Stream?** Sometimes a loop or `Arrays.copyOfRange` is easier to read.

## 23. Self-Practice Exercises with Answers

**Exercise 1 — Stream types.** What types do `Arrays.stream(new int[]{1,2,3})`, `Arrays.stream(new Integer[]{1,2,3})`, and `Arrays.stream(new double[]{1.0,2.0})` return? **Answer:** `IntStream`, `Stream<Integer>`, `DoubleStream`.

**Exercise 2 — Stream.of with primitives.** Why can `Stream.of(new long[]{1,2}).count()` equal 1? **Answer:** the sole element is the `long[]` object; for individual `long` values, use `Arrays.stream(longArray)` or `LongStream.of(...)`.

**Exercise 3 — Slice.** Given array `{10,20,30,40,50}`, what does `Arrays.stream(a,2,5).toArray()` return? **Answer:** `[30,40,50]`, taking indices 2,3,4.

**Exercise 4 — Empty bounds.** What is `Arrays.stream(a,3,3).count()` on an array with at least 3 elements? **Answer:** `0`, because the half-open slice is empty.

**Exercise 5 — Boxing.** Write a pipeline converting `int[] {5,6,7}` into `List<Integer>`. **Answer:** `Arrays.stream(a).boxed().toList()`.

**Exercise 6 — Double precision.** Should `Arrays.stream(new double[]{0.1,0.2}).sum()` be used to guarantee exact monetary decimal arithmetic? **Answer:** no; IEEE 754 and floating-point arithmetic do not provide exact decimals like `BigDecimal`.

**Exercise 7 — Two-dimensional array.** What does `Arrays.stream(new int[][]{{1,2},{3}}).count()` return? **Answer:** `2` (number of rows), not the inner integer count of 3.

**Exercise 8 — Flatten.** How do you get each `int` from `int[][]`? **Answer:** `Arrays.stream(matrix).flatMapToInt(Arrays::stream)`.

**Exercise 9 — char[].** Why is there no `Arrays.stream(char[])`, and why do code points differ from char values? **Answer:** the JDK only has three standard primitive stream specializations; `char` holds a UTF-16 code unit, whereas a code point can span multiple code units.

**Exercise 10 — byte[].** Write the sum of `byte[]` using `IntStream.range`. **Answer:** `IntStream.range(0, bytes.length).map(i -> bytes[i]).sum()`. When using `byte` as unsigned binary data, explicitly specify unsigned conversion rules such as `Byte.toUnsignedInt` if appropriate for the domain.

**Exercise 11 — Empty array.** Does `Arrays.stream(new long[0]).average()` have a value? **Answer:** `OptionalDouble.empty()`.

**Exercise 12 — int overflow.** How should `int[]{1_500_000_000,1_500_000_000}` be summed? **Answer:** `Arrays.stream(a).asLongStream().sum()` to widen before addition.

**Exercise 13 — Creating String[] after map.** Write `Arrays.stream(words).map(String::toUpperCase).toArray(String[]::new)`. Why is the generator needed? **Answer:** no-arg object `Stream.toArray()` returns `Object[]`, whereas the generator requests a `String[]` array.

**Exercise 14 — Parallel.** Does `Arrays.stream(a).parallel().map(...).toArray()` necessarily order elements by task completion order? **Answer:** no; with an ordered array source, terminal `toArray` preserves encounter order even though map may run concurrently.

**Exercise 15 — Null array.** Is there a difference between a `null` array and an empty array? **Answer:** yes. A typed null array is not a valid source for `Arrays.stream`, whereas an empty array produces a 0-element stream. Avoid literal `Arrays.stream(null)` calls with ambiguous overloads.

## 24. Conclusion

- **Object/reference array `T[]` → `Stream<T>`**; **`int[]` → `IntStream`**, **`long[]` → `LongStream`**, **`double[]` → `DoubleStream`**.
- Overloads of the form `(array,startInclusive,endExclusive)` use a **half-open index range** and validate array bounds.
- Primitive streams support `sum`, `min`, `max`, `average`, `summaryStatistics`, and `toArray` of the exact array type, usually without boxing.
- `boxed()` converts primitive values to wrappers when the target API requires them; `mapToObj` lets you transform to other object types.
- `Stream.of(primitiveArray)` has one element being **the entire array**, unlike `Arrays.stream(primitiveArray)`.
- Multidimensional arrays stream by **rows** first; to flatten, use `flatMap`/`flatMapToInt`.
- Types `byte[]`, `short[]`, `char[]`, `float[]`, and `boolean[]` have no direct overload; use `IntStream.range` or a loop.
- Do not modify the array during traversal, do not assume null is empty, and do not build logic depending on the execution order of parallel callbacks.
- Choose the stream type and terminal operation based on **data type, precision, and business contract**, not merely to write shorter code.

### Official Documentation

- [Java SE 25 — Arrays.stream overloads](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html)
- [Java SE 25 — IntStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html)
- [Java SE 25 — LongStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/LongStream.html)
- [Java SE 25 — DoubleStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/DoubleStream.html)
- [Java SE 25 — Stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Java SE 25 — Streams package summary (non-interference, ordering)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html)
