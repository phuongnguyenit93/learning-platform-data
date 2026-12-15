# IntStream.range and IntStream.rangeClosed in Java

## 1. Purpose and Key Difference to Remember

In the Java Stream API, `java.util.stream.IntStream` is a stream of primitive `int` values. Two very common factory methods are:

~~~java
IntStream.range(startInclusive, endExclusive);
IntStream.rangeClosed(startInclusive, endInclusive);
~~~

Both are **static factory methods** available since **Java 8** and still used in modern Java. They generate consecutive integer values, incrementing by **1** per step, without requiring you to allocate an array or `List<Integer>` beforehand.

The difference is the **upper bound**:

- `IntStream.range(a, b)` generates values from **a up to before b**: half-open interval `[a, b)`.
- `IntStream.rangeClosed(a, b)` generates values from **a through b**: closed interval `[a, b]`.

Example:

~~~java
// Illustrative code snippet, with java.util.stream.IntStream imported.
IntStream.range(2, 6);       // 2, 3, 4, 5
IntStream.rangeClosed(2, 6); // 2, 3, 4, 5, 6
~~~

These expressions create the Stream source; to **inspect results**, call a terminal operation such as `toArray()`, `boxed().toList()`, `count()`, `sum()`, or `forEach(...)`.

Simply put:

~~~text
range(2, 6)         [2, 3, 4, 5]       excludes 6
rangeClosed(2, 6)   [2, 3, 4, 5, 6]    includes 6
range(4, 4)         []                empty
rangeClosed(4, 4)   [4]               one element
~~~

**Quick selection rule:** when iterating **indices from 0 to size - 1**, prefer `range(0, size)`; when iterating **numbers from m to n inclusive of n**, prefer `rangeClosed(m, n)`. Do not blur `endExclusive` and `endInclusive` into two vague concepts by calling both "end."

## 2. API Signatures and Return Types

The two signatures in `IntStream`:

~~~java
public static IntStream range(int startInclusive, int endExclusive);
public static IntStream rangeClosed(int startInclusive, int endInclusive);
~~~

These are API signatures for explanation, not methods you add to a class yourself.

| Property | `range(a, b)` | `rangeClosed(a, b)` |
| --- | --- | --- |
| Start bound | Inclusive of `a` | Inclusive of `a` |
| End bound | Exclusive of `b` | Inclusive of `b` |
| Step increment | 1 | 1 |
| `a < b` | `a, a+1, ..., b-1` | `a, a+1, ..., b` |
| `a == b` | Empty | Single element `a` |
| `a > b` | Empty | Empty |
| Element type | Primitive `int` | Primitive `int` |
| Return type | `IntStream` | `IntStream` |
| Can call `sum`, `average`, `count` | Yes | Yes |
| Works with negative numbers | Yes | Yes |

Passing two `int` arguments means we must account for the representable range of `int`. The element count of a very wide range can itself exceed `Integer.MAX_VALUE`, so the terminal `count()` returns **`long`**, not `int`.

### These Methods Are Sources, Not Terminals

~~~java
IntStream numbers = IntStream.range(1, 5);
~~~

That line creates an `IntStream`. No `List` has been returned yet. You can attach intermediate operations and then invoke a terminal:

~~~java
int sum = IntStream.range(1, 5)
        .filter(n -> n % 2 == 0)
        .map(n -> n * n)
        .sum(); // 4 + 16 = 20
~~~

Here `range` is the **source**, `filter` and `map` are **intermediate**, and `sum` is **terminal**. Separating these three parts prevents the misconception that a Range source pre-creates all elements inside a collection.

## 3. Complete Runnable Example 1: Closed Bounds, Half-Open Bounds, and Empty Ranges

Create file **IntRangeBasicsDemo.java**:

~~~java
import java.util.stream.IntStream;

public class IntRangeBasicsDemo {

    public static void main(String[] args) {
        System.out.println("exclusive=" +
                IntStream.range(2, 6).boxed().toList());

        System.out.println("inclusive=" +
                IntStream.rangeClosed(2, 6).boxed().toList());

        System.out.println("same-exclusive=" +
                IntStream.range(4, 4).count());

        System.out.println("same-inclusive=" +
                IntStream.rangeClosed(4, 4).boxed().toList());

        System.out.println("reversed=" +
                IntStream.rangeClosed(5, 2).count());

        System.out.println("negative=" +
                IntStream.range(-2, 2).boxed().toList());
    }
}
~~~

Compile/run on JDK 17+:

~~~bash
javac IntRangeBasicsDemo.java
java IntRangeBasicsDemo
~~~

**Exact stdout:**

~~~text
exclusive=[2, 3, 4, 5]
inclusive=[2, 3, 4, 5, 6]
same-exclusive=0
same-inclusive=[4]
reversed=0
negative=[-2, -1, 0, 1]
~~~

Analysis:

1. `range(2,6)`: takes 2, 3, 4, 5; excludes 6.
2. `rangeClosed(2,6)`: includes 6 because the upper bound is inclusive.
3. `range(4,4)`: yields no values because the half-open interval has length 0.
4. `rangeClosed(4,4)`: still has one value, 4.
5. `rangeClosed(5,2)`: start bound exceeds end bound, yielding an empty result; it does not auto-generate a descending sequence.
6. `range(-2,2)`: supports negative numbers, then -1, 0, 1; excludes 2.
7. `boxed()` converts `IntStream` to `Stream<Integer>`; `toList()` since Java 16 creates an unmodifiable list. The `range` and `rangeClosed` factories themselves only require Java 8.

If you need pure Java 8 support, replace the list-printing parts with `IntStream.range(...).boxed().collect(Collectors.toList())` (with matching imports) or `Arrays.toString(IntStream.range(...).toArray())`. Do not mistakenly claim `Stream.toList()` existed in JDK 8.

## 4. Why Does Java Use Half-Open Intervals `[start,end)`?

Most indexing constructs in Java follow the **start inclusive / end exclusive** convention. For example:

- Valid indices of a list with `size` elements: `0` to `size - 1`.
- `List.subList(fromIndex, toIndex)`: `fromIndex` inclusive, `toIndex` exclusive.
- Loop `for (int i = 0; i < size; i++)`: condition `i < size`.
- `IntStream.range(0, size)`: produces the exact same index range.

These are equivalent ways of stating index boundaries: the number of traversed elements is exactly `size` when `size >= 0`.

Example with a 4-element list:

~~~text
Values:  [A, B, C, D]
Indices:  0  1  2  3
size = 4
range(0, 4) -> 0, 1, 2, 3
~~~

**Off-by-one errors** often arise from writing this by mistake:

~~~java
// INTENTIONALLY illustrates a call that can throw IndexOutOfBoundsException:
IntStream.rangeClosed(0, items.size())
        .mapToObj(items::get)
        .toList();
~~~

Because the upper bound is inclusive, `rangeClosed(0,items.size())` feeds index `size` into the pipeline; `items.get(size)` is invalid when the list has elements. For an empty list, `rangeClosed(0,0)` even produces index 0 despite the list having no elements.

**Correct fix**:

~~~java
// Illustrative code snippet, items is List<T>:
IntStream.range(0, items.size())
        .mapToObj(items::get)
        .toList();
~~~

If you only want to traverse elements **without needing the index**, `items.stream()` or enhanced `for` is usually clearer and potentially more efficient. Do not use `range(0,size)` merely to imitate a pointless loop.

## 5. Prominent Use Case: Working with Indices

`IntStream.range` is useful when **the index is part of the problem**: printing ordinal positions, selecting elements by position, zipping two aligned lists, finding the first index matching a condition, or building a 2D table.

Example:

~~~java
List<String> labels = List.of("red", "blue", "green");

List<String> indexed = IntStream.range(0, labels.size())
        .mapToObj(i -> i + ":" + labels.get(i))
        .toList();
// [0:red, 1:blue, 2:green]
~~~

This is an illustrative snippet for JDK 17+.

Why `mapToObj`?

- `IntStream.map(IntUnaryOperator)` must return an `int`.
- `mapToObj(IntFunction<R>)` transforms each `int` index into an **object** such as a `String`, record, or domain object.
- `boxed()` only wraps `int` into `Integer`; if you want `"0:red"`, `mapToObj` expresses that intent directly.

### Do Not Lose Simplicity When You Do Not Need an Index

~~~java
List<String> uppercase = labels.stream()
        .map(String::toUpperCase)
        .toList();
~~~

When `i` is unneeded, `labels.stream()` is usually simpler than generating `0..size-1` and calling `get(i)`.

### Cost of Indexed Access

For `ArrayList`, `get(i)` is typically O(1). For `LinkedList`, `get(i)` may traverse many nodes; the pattern `IntStream.range(0,list.size()).mapToObj(list::get)` can degrade to O(n²) total cost on large lists. When indices are unnecessary, prefer `list.stream()` or enhanced `for`. If indexed processing on a linked structure is required, consider an iterator with an index counter or a suitable data structure.

## 6. Complete Runnable Example 2: Pairing Names with Indices and Finding Positions

Create file **IntRangeIndexDemo.java**:

~~~java
import java.util.List;
import java.util.stream.IntStream;

public class IntRangeIndexDemo {

    public static void main(String[] args) {
        List<String> labels =
                List.of("red", "blue", "green", "cyan");

        List<String> indexed = IntStream.range(0, labels.size())
                .mapToObj(i -> i + ":" + labels.get(i))
                .toList();

        int firstLongIndex = IntStream.range(0, labels.size())
                .filter(i -> labels.get(i).length() >= 5)
                .findFirst()
                .orElse(-1);

        long emptyCount =
                IntStream.range(0, List.<String>of().size()).count();

        System.out.println("indexed=" + indexed);
        System.out.println("first-long=" + firstLongIndex);
        System.out.println("empty-count=" + emptyCount);
    }
}
~~~

Run with JDK 17+:

~~~bash
javac IntRangeIndexDemo.java
java IntRangeIndexDemo
~~~

**Exact stdout:**

~~~text
indexed=[0:red, 1:blue, 2:green, 3:cyan]
first-long=2
empty-count=0
~~~

Explanation:

- Valid indices of the 4-element list are 0..3. `range(0,4)` produces exactly those positions.
- `"green"` has length 5 and sits at index 2; the previous two strings have lengths 3 and 4. `findFirst()` finds the first index meeting the condition.
- `OptionalInt.orElse(-1)` is used as an **intentional sentinel**: -1 means not found. To represent absence more explicitly, return `OptionalInt`.
- With an empty list, `range(0,0)` is empty so `count()` equals 0; no index is accessed.

### Pairing Two Lists at Matching Positions

When you have two lists of equal size:

~~~java
// Illustrative code snippet:
List<String> names = List.of("An", "Binh");
List<Integer> scores = List.of(8, 9);

List<String> rows = IntStream.range(0, names.size())
        .mapToObj(i -> names.get(i) + "=" + scores.get(i))
        .toList();
// [An=8, Binh=9]
~~~

Before using this in an application, **verify that both lists have the same size**. If `scores` is shorter, the code throws `IndexOutOfBoundsException` when accessing missing positions. If data should actually be joined by an ID rather than position, use a map keyed by ID; do not "zip by index" without an alignment guarantee.

## 7. Choosing `rangeClosed` for Natural Number Problems Including the Upper Bound

Many requirements read like **"from 1 to N"** inclusive of N: summing a series, counting trials, testing a condition across all values in an interval, or generating multiplication tables.

~~~java
int sum = IntStream.rangeClosed(1, 5).sum();
// 1 + 2 + 3 + 4 + 5 = 15
~~~

If you use `IntStream.range(1,5)`, the result will be `1+2+3+4=10`, missing value 5.

You could use `range(1, N+1)` to mimic including N, **but it is prone to off-by-one bugs and overflow if N is Integer.MAX_VALUE**. When the intent is **including the upper bound**, `rangeClosed(1,N)` is clearer and safer at boundary expressions.

### Do Not Mechanically Add 1

~~~java
// Avoid when end could be Integer.MAX_VALUE:
IntStream.range(start, end + 1);
~~~

In Java, `int` overflows using 32-bit wrap-around arithmetic. If `end == Integer.MAX_VALUE`, then `end + 1` becomes `Integer.MIN_VALUE`, making the resulting sequence empty or wrong relative to intent. Use `rangeClosed(start,end)` for closed intervals; the API handles the maximum upper bound properly.

### Validate Bounds When Business Logic Has Specific Requirements

`rangeClosed(1,0)` is an empty stream; Java **does not throw IllegalArgumentException** when the start bound exceeds the end bound. If a business API requires `n >= 1`, validate explicitly beforehand:

~~~java
// Illustrative code snippet:
if (n < 1) {
    throw new IllegalArgumentException("n must be positive");
}
int sum = IntStream.rangeClosed(1, n).sum();
~~~

Distinguish valid library behavior (empty range) from constraints required by **your domain**.

## 8. Complete Runnable Example 3: Terminal `sum`, `count`, `average`

Create file **IntRangeAggregationDemo.java**:

~~~java
import java.util.stream.IntStream;

public class IntRangeAggregationDemo {

    public static void main(String[] args) {
        int inclusiveSum =
                IntStream.rangeClosed(1, 100).sum();

        int exclusiveSum =
                IntStream.range(1, 100).sum();

        long count =
                IntStream.rangeClosed(1, 100).count();

        double average =
                IntStream.rangeClosed(1, 100)
                        .average().orElse(-1.0);

        int evenSquares =
                IntStream.range(0, 10)
                        .filter(n -> n % 2 == 0)
                        .map(n -> n * n)
                        .sum();

        System.out.println("inclusive-sum=" + inclusiveSum);
        System.out.println("exclusive-sum=" + exclusiveSum);
        System.out.println("count=" + count);
        System.out.println("average=" + average);
        System.out.println("even-squares=" + evenSquares);
    }
}
~~~

Commands:

~~~bash
javac IntRangeAggregationDemo.java
java IntRangeAggregationDemo
~~~

**Exact stdout:**

~~~text
inclusive-sum=5050
exclusive-sum=4950
count=100
average=50.5
even-squares=120
~~~

Analysis:

- From 1 to 100 inclusive of 100, the sum is `100 * 101 / 2 = 5050`.
- `range(1,100)` only goes up to 99, so the sum is `99 * 100 / 2 = 4950`.
- `count()` is a terminal returning `long`: there are 100 values in `rangeClosed(1,100)`.
- `average()` returns `OptionalDouble`, because a stream may be empty. With 100 values, the average is `50.5`. For an empty stream, `orElse(-1.0)` is an example fallback value, not a universal formula.
- Even numbers from 0 up to before 10 are 0, 2, 4, 6, 8; squaring and summing gives `0+4+16+36+64=120`.

### Why Does Each Calculation Use a New `IntStream`?

Streams are **one-shot**. After a terminal operation such as `sum()` or `count()`, you cannot call another terminal on the same Stream object:

~~~java
// INTENTIONALLY illustrates a runtime error:
IntStream stream = IntStream.range(1, 10);
int sum = stream.sum();
long count = stream.count(); // IllegalStateException
~~~

To retrieve multiple statistics in a single pass, use `summaryStatistics()`, or create a new Range source as in the complete program above. Range is an inexpensive source to recreate, so calling the factory multiple times is often clear.

## 9. `IntSummaryStatistics`: Multiple Results from One Terminal

`IntStream.summaryStatistics()` is a **terminal operation** returning `IntSummaryStatistics`, containing sum, count, min, max, and average. When all of these metrics are needed together, it is more readable than trying to reuse a finished Stream.

~~~java
// Illustrative code snippet:
java.util.IntSummaryStatistics stats =
        IntStream.rangeClosed(1, 4).summaryStatistics();

System.out.println(stats.getCount());   // 4
System.out.println(stats.getSum());     // 10
System.out.println(stats.getMin());     // 1
System.out.println(stats.getMax());     // 4
System.out.println(stats.getAverage()); // 2.5
~~~

It is also suitable for `int` data streams that are not contiguous sequences. For an empty stream, check the contract of `getMin()`, `getMax()`, and `getAverage()` rather than assuming results reflect an actual value in the source.

### Is `reduce` Necessary?

Example product from 1 to 5:

~~~java
int product = IntStream.rangeClosed(1, 5)
        .reduce(1, (a, b) -> a * b);
// 120
~~~

`1` is the identity for multiplication. However, `int` can overflow very rapidly when multiplying; do not use `reduce` just because it exists if requirements call for large integers or overflow detection. For simple operations like summation, `sum()` is clearer than `reduce(0,Integer::sum)`.

## 10. Limits of `int`: Overflow and Element Counts

This is an advanced but important point. Because `range` and `rangeClosed` accept **`int`**, readers often assume the stream's element count cannot exceed `Integer.MAX_VALUE`. That is false: the range from `Integer.MIN_VALUE` to `Integer.MAX_VALUE` contains **4,294,967,296** distinct integer values, larger than the positive `int` limit.

`IntStream.count()` returns `long`, so it can represent that large count. However:

- `sum()` returns **`int`**, which can overflow even when every element is a valid `int`.
- `average()` returns `OptionalDouble`; consider floating-point precision on large datasets.
- `rangeClosed(Integer.MAX_VALUE-2,Integer.MAX_VALUE)` must generate the last three values cleanly, without a naive `for` loop where `i++` overflows and malfunctions.
- If you truly need a `long` value domain, use `LongStream.range` or `LongStream.rangeClosed`; do not force domain bounds into `int`.
- Do not assign element counts into `int` when the range width can exceed `int`'s span.

### Why Can a `for (i <= MAX_VALUE)` Loop Be Dangerous?

~~~java
// INTENTIONALLY DO NOT RUN:
// When i reaches Integer.MAX_VALUE, i++ overflows to Integer.MIN_VALUE.
for (int i = Integer.MAX_VALUE - 2;
        i <= Integer.MAX_VALUE; i++) {
    System.out.println(i);
}
~~~

The condition `i <= Integer.MAX_VALUE` is always true for every `int` value, so the loop never terminates upon reaching `MAX_VALUE`. `IntStream.rangeClosed` expresses closed ranges without you manually incrementing an index past the maximum bound.

### Summing Safely with `long`

If the arithmetic sum may exceed `int`, convert to `long` **before** the `sum` terminal:

~~~java
long total = IntStream.rangeClosed(1, 65_536)
        .asLongStream()
        .sum();
~~~

`IntStream.asLongStream()` widens each `int` element to `long`; `LongStream.sum()` returns `long`. For sufficiently large ranges, even a `long` sum can overflow; when exactness for huge numbers is required, consider `BigInteger`, input limits, or overflow-checked algorithms.

## 11. Complete Runnable Example 4: Ranges Near `Integer.MAX_VALUE` and Safe Sums

Create file **IntRangeBoundaryDemo.java**:

~~~java
import java.util.stream.IntStream;

public class IntRangeBoundaryDemo {

    public static void main(String[] args) {
        int max = Integer.MAX_VALUE;

        System.out.println("max-tail=" +
                IntStream.rangeClosed(max - 2, max)
                        .boxed().toList());

        System.out.println("one-max=" +
                IntStream.rangeClosed(max, max).count());

        System.out.println("full-count=" +
                IntStream.rangeClosed(
                        Integer.MIN_VALUE, Integer.MAX_VALUE)
                        .count());

        System.out.println("int-sum=" +
                IntStream.rangeClosed(1, 65_536).sum());

        System.out.println("long-sum=" +
                IntStream.rangeClosed(1, 65_536)
                        .asLongStream().sum());
    }
}
~~~

Run on JDK 17+:

~~~bash
javac IntRangeBoundaryDemo.java
java IntRangeBoundaryDemo
~~~

**Exact stdout:**

~~~text
max-tail=[2147483645, 2147483646, 2147483647]
one-max=1
full-count=4294967296
int-sum=-2147450880
long-sum=2147516416
~~~

Explanation:

- `max-tail` contains the last three int values without wrapping negative.
- `rangeClosed(MAX,MAX)` contains exactly one element.
- The width of the full int range is `2^32 = 4,294,967,296`; `count()` returns `long`. On modern JDKs, counting can leverage the source's size metadata instead of materializing four billion elements.
- The mathematical sum `1+...+65536 = 2,147,516,416`, exceeding `Integer.MAX_VALUE = 2,147,483,647`.
- `IntStream.sum()` produces an `int` result under Java's wrapping overflow arithmetic, printing `-2147450880`.
- `asLongStream().sum()` preserves the mathematical result over this range.

**Do not treat the `int-sum` output as proof of a buggy algorithm**: the API is returning `int` per contract. The mistake is the caller choosing a result type too narrow for the requirement. For financial calculations or critical count checks, determine input limits and appropriate numeric types before choosing a terminal operation.

## 12. Primitive Types and Conversion to Object Streams

`IntStream` specializes in primitive integers, providing terminals like `sum`, `average`, `min`, `max`, and `summaryStatistics`; this avoids boxing each number when you only need numeric operations.

### When to Use `boxed()`?

~~~java
List<Integer> indexes =
        IntStream.range(0, 4).boxed().toList();
// [0, 1, 2, 3]
~~~

`boxed()` returns `Stream<Integer>` so collectors can be used or a `List<Integer>` created. Boxing carries object/representation overhead in some workloads; do not convert `IntStream` to an object stream just to sum and unbox again.

### When to Use `mapToObj`?

~~~java
List<String> labels = IntStream.range(0, 3)
        .mapToObj(i -> "item-" + i)
        .toList();
// [item-0, item-1, item-2]
~~~

`mapToObj` converts an int into an object you define, such as a String or a record.

### When to Use `asLongStream()`?

~~~java
long total = IntStream.rangeClosed(1, 100)
        .asLongStream()
        .sum();
~~~

Avoids `int` sum overflow for data within `long` limits. It differs from `boxed()` because `asLongStream` remains a **primitive stream**, simply widening elements to `long`.

### When to Choose `LongStream.range` from the Start?

If the inputs are `long start`, `long end`, or values can exceed int limits:

~~~java
// Illustrative code snippet:
java.util.stream.LongStream.range(
        3_000_000_000L, 3_000_000_003L);
// 3000000000, 3000000001, 3000000002
~~~

Do not cast `long` down to `int` before creating a range, as that loses the value domain. For ultra-wide ranges, traversing all elements can still take massive time; choosing a stream does not make algorithmic complexity disappear.

## 13. Laziness, Short-Circuiting, and Why Not Every Element Is Processed

An `IntStream.range` is the source of a pipeline. Intermediate operations like `filter`, `map`, `peek`, and `limit` construct the processing path; terminals like `sum`, `count`, `findFirst`, and `anyMatch` trigger evaluation.

Example:

~~~java
// Illustrative code snippet:
IntStream prepared = IntStream.range(0, 10)
        .filter(i -> i % 3 == 0)
        .map(i -> i * 2);
~~~

Up to here, normally no elements have been evaluated yet; only the source and pipeline are built. When calling:

~~~java
int first = prepared.findFirst().orElse(-1); // 0
~~~

it can stop as soon as the first element makes it through the pipeline.

### Beware `peek`

~~~java
// Illustrative code snippet, do not use for mandatory auditing:
long count = IntStream.range(0, 1_000)
        .peek(System.out::println)
        .count();
~~~

`count()` can use the `SIZED` characteristic of the source and pipeline to determine the result without traversing every element. Therefore, **there is no guarantee** `peek` runs 1,000 times. This is valid optimization behavior under the Stream API. Calling a terminal does not imply every intermediate lambda necessarily executes for every element.

If you must guarantee an action occurs for every number, use an explicit processing construct (`for` or `forEach` appropriately, with clear error/ordering rules) instead of placing mandatory side effects inside `peek`.

### A Large Range Does Not Mean Allocating a Giant Array

`IntStream.range(0,1_000_000)` does not allocate a one-million-element array the way `toArray()` does. However, if you call `toArray()`, `boxed().toList()`, or a terminal that retains all elements, memory still grows with the result size. Stream optimization is a processing model, **not an exemption from memory cost**.

## 14. Complete Runnable Example 5: Short-Circuiting on a Range

Create file **IntRangeShortCircuitDemo.java**:

~~~java
import java.util.stream.IntStream;

public class IntRangeShortCircuitDemo {

    public static void main(String[] args) {
        System.out.println("prepare");

        IntStream source = IntStream.range(1, 10)
                .filter(n -> {
                    System.out.println("test=" + n);
                    return n % 4 == 0;
                })
                .map(n -> {
                    System.out.println("map=" + n);
                    return n * 10;
                });

        System.out.println("before-terminal");
        int first = source.findFirst().orElse(-1);
        System.out.println("first=" + first);
    }
}
~~~

Run on JDK 17+:

~~~bash
javac IntRangeShortCircuitDemo.java
java IntRangeShortCircuitDemo
~~~

Stdout:

~~~text
prepare
before-terminal
test=1
test=2
test=3
test=4
map=4
first=40
~~~

Because this is a sequential stream with encounter order, `findFirst()` requests the first element passing the filter. `1,2,3` are rejected, `4` passes through the mapper to become `40`, and then the terminal completes. `5..9` are never processed in this example.

This example is for **understanding the mechanism**, not advice to put `System.out.println` inside production pipelines. If `parallel()` is enabled, evaluation order and side-effect logs can change; do not claim stdout remains identical.

## 15. `range` vs. `rangeClosed` When Building a 2D Grid

Sometimes you need all row/column pairs, such as a table with `rows` rows and `columns` columns, 0-indexed.

With two non-negative dimensions, use two half-open ranges:

~~~java
// Illustrative code snippet:
List<String> cells = IntStream.range(0, rows)
        .boxed()
        .flatMap(r -> IntStream.range(0, columns)
                .mapToObj(c -> "(" + r + "," + c + ")"))
        .toList();
~~~

Here:

- The outer range produces row indices from 0 to `rows-1`.
- The inner range produces column indices from 0 to `columns-1` for each row.
- `flatMap` flattens the rows into a single `Stream<String>` containing all `(r,c)` pairs.
- If `rows==0` or `columns==0`, the result is empty, matching a table with no cells.
- If dimensions are very large, building a `List` of all pairs can consume significant memory; process row by row with loops when materialization is unneeded.

### Complete Runnable Example 6: 2 × 3 Grid

Create file **IntRangeGridDemo.java**:

~~~java
import java.util.List;
import java.util.stream.IntStream;

public class IntRangeGridDemo {

    public static void main(String[] args) {
        int rows = 2;
        int columns = 3;

        List<String> cells = IntStream.range(0, rows)
                .boxed()
                .flatMap(r -> IntStream.range(0, columns)
                        .mapToObj(c -> "(" + r + "," + c + ")"))
                .toList();

        System.out.println("cells=" + cells);
        System.out.println("size=" + cells.size());

        long emptyGrid = IntStream.range(0, 0)
                .boxed()
                .flatMap(r -> IntStream.range(0, 3).boxed())
                .count();

        System.out.println("empty-grid=" + emptyGrid);
    }
}
~~~

Compile/run:

~~~bash
javac IntRangeGridDemo.java
java IntRangeGridDemo
~~~

Stdout:

~~~text
cells=[(0,0), (0,1), (0,2), (1,0), (1,1), (1,2)]
size=6
empty-grid=0
~~~

For large grids, the formula `rows * columns` in `int` can overflow before size checks; cast to `long` before multiplying when checking bounds: `(long) rows * columns`. Distinguish the **source model** (indices) from **storing results** (a List of pairs) to avoid unintended huge allocations.

## 16. Parallel Streams: Ordering and Correctness

`IntStream.range` and `rangeClosed` produce naturally ascending sequences, convenient for splitting independent work when parallel processing is needed. However, **`parallel()` does not automatically speed up every problem**.

Pure aggregation example:

~~~java
long total = IntStream.rangeClosed(1, 1_000)
        .parallel()
        .asLongStream()
        .sum(); // 500500
~~~

The `sum()` terminal fits associative reduction with an identity; over this range the result does not depend on worker execution order.

### Encounter Order Is Not Callback Execution Order

`range` has an encounter order. `boxed().toList()` on an ordered pipeline normally returns a list in that order, even when processed in parallel. However:

~~~java
IntStream.range(0, 5)
        .parallel()
        .forEach(System.out::println);
~~~

has no fixed stdout order. If printing in encounter order is actually required, `forEachOrdered` supports it (at the cost of potentially reducing parallel benefits).

Do not rely on `peek`, side-effecting `map`, or an `ArrayList` mutated across threads to enforce ordered processing. If a problem has step-to-step dependencies, a sequential `for` loop or an explicit state machine is often more accurate and maintainable.

### Complete Runnable Example 7: Parallel yet Ordered Results

Create file **IntRangeParallelDemo.java**:

~~~java
import java.util.List;
import java.util.stream.IntStream;

public class IntRangeParallelDemo {

    public static void main(String[] args) {
        long sum = IntStream.rangeClosed(1, 1_000)
                .parallel()
                .asLongStream()
                .sum();

        List<Integer> squares = IntStream.range(1, 6)
                .parallel()
                .map(n -> n * n)
                .boxed()
                .toList();

        System.out.println("sum=" + sum);
        System.out.println("squares=" + squares);
    }
}
~~~

Compile/run JDK 17+:

~~~bash
javac IntRangeParallelDemo.java
java IntRangeParallelDemo
~~~

**Exact stdout:**

~~~text
sum=500500
squares=[1, 4, 9, 16, 25]
~~~

This snippet uses pure computations with no shared mutation. `toList()` preserves the encounter order of the ordered source; the **execution** order of parallel tasks does not need to be predicted to determine the **result** order.

If the goal is merely summing 1..1000, a simple arithmetic formula is faster; the example is not meant to prove `parallel()` is a better performance choice. Measure real workloads with a benchmarking tool like JMH before optimizing.

## 17. `range` Only Steps by 1: What If You Need Another Step?

`IntStream.range(a,b)` and `rangeClosed(a,b)` always generate **consecutive integers incrementing by 1**. They have no `step` parameter.

To get even numbers, you can filter:

~~~java
IntStream.range(0, 10)
        .filter(n -> n % 2 == 0)
        .toArray(); // [0, 2, 4, 6, 8]
~~~

Or map an index range:

~~~java
IntStream.range(0, 5)
        .map(i -> 2 * i)
        .toArray(); // [0, 2, 4, 6, 8]
~~~

Mapping `map(i -> 2*i)` is convenient when the step count is known. Watch for overflow if multiplication can exceed int bounds.

`IntStream.iterate(seed, operator)` exists since Java 8 for transition-generated sequences, and the bounded `iterate(seed, hasNext, next)` overload since Java 9. Use `iterate` when an arithmetic progression or custom generator is genuinely needed, while checking stop conditions, overflow, and unbounded-stream risks.

~~~java
// Illustrative JDK 17+ snippet:
IntStream.iterate(0, i -> i < 10, i -> i + 2)
        .toArray(); // [0, 2, 4, 6, 8]
~~~

**Do not use `rangeClosed(10,0)` to create a descending sequence**. A start bound greater than the end bound yields an empty stream. To count down, use an index range and transform it, for example:

~~~java
IntStream.rangeClosed(1, 5)
        .map(i -> 6 - i)
        .toArray(); // [5, 4, 3, 2, 1]
~~~

Any transformation must check arithmetic limits and contracts when ranges are very large.

## 18. Comparison with `for` Loops: Choosing the API by Goal

Sometimes `IntStream.range` replaces an indexed `for` loop:

~~~java
for (int i = 0; i < list.size(); i++) {
    process(i, list.get(i));
}
~~~

and:

~~~java
IntStream.range(0, list.size())
        .forEach(i -> process(i, list.get(i)));
~~~

These two snippets are illustrative fragments requiring `list` and `process`.

**Choose Stream** when indices drive a clear data pipeline such as `mapToObj`, `filter`, `findFirst`, `count`, or `sum`. **Choose a loop** if:

- You need `break`, `continue`, or `return` from the enclosing method.
- You need per-element checked exception handling with `try/catch`.
- The work involves multiple state transitions, rollbacks, or checkpoints.
- Each element must produce ordered side effects under strict error rules.
- You need index adjustments other than simple step-1 increments or range changes during traversal.

Do not assume Stream's `forEach` is always synonymous with a classic `for` loop; especially with `parallel`, execution order and threads differ. Conversely, a pipeline like `range(0,n).map(...).sum()` can be far shorter and clearer than a loop with an accumulator.

## 19. Size, Memory Cost, and Performance

A range itself is a source described by bounds; it does not inherently allocate an array containing all numbers. However:

~~~java
int[] all = IntStream.range(0, 1_000_000).toArray();
~~~

requires a one-million-element array; and:

~~~java
List<Integer> boxed = IntStream.range(0, 1_000_000)
        .boxed()
        .toList();
~~~

requires a corresponding list of many `Integer` wrapper objects. Weigh memory cost before materializing large ranges.

Terminal pipelines like `sum`, `count`, `average`, and `anyMatch` normally do not need to retain all elements at once. However, stateful operations such as `sorted` or `distinct` can consume extra memory; do not label every Stream O(1) memory.

### `count()` Can Optimize

A `range` source knows its element count from its bounds, so `count()` can compute the count very quickly in suitable cases without generating every number. This also explains why **side effects inside `peek` must not be used for mandatory work** when the terminal does not need to execute them.

### `IntStream` vs. `Stream<Integer>`

In numeric workloads, `IntStream` reduces boxing/unboxing and provides `sum`, `average`, and `summaryStatistics` out of the box. Still, do not automatically conclude a Stream is always faster than a `for` loop. Performance also depends on JDK, JIT, data size, transformation type, memory, parallel overhead, and benchmarking methodology.

### When Should You Measure?

If code lies on a hot path or processes millions of elements, test with JMH and representative data. Do not draw general conclusions from a single `System.nanoTime()` check around two small snippets, as warm-up, JIT, and GC easily skew measurements.

## 20. Common Mistakes and How to Avoid Them

| Mistake / Misconception | Why It Is Wrong | Fix |
| --- | --- | --- |
| `range(1,5)` includes 5 | Upper bound is exclusive | Use `rangeClosed(1,5)` |
| `rangeClosed(0,list.size())` gives all valid indices | Includes `size`, past last index | Use `range(0,list.size())` |
| `range(a,a)` has one element | Half-open interval is empty | Use `rangeClosed(a,a)` if one number is wanted |
| `range(a,b)` with a > b counts down automatically | Both factories only generate ascending sequences | Transform values or use bounded `iterate` properly |
| `rangeClosed(1,n)` always errors when n <= 0 | Reversed bounds yield empty stream, not business validation | Validate `n` explicitly |
| `range(start,end+1)` is always equivalent to `rangeClosed` | `end+1` can overflow | Use `rangeClosed` directly |
| `sum()` always computes arbitrarily large sums | `IntStream.sum` returns `int` | `asLongStream().sum()` or wider type |
| `count()` returns `int` | API returns `long` | Use `long` |
| Using the same Stream for `sum` then `count` | Stream is one-shot | Create a fresh source or use `summaryStatistics` |
| `peek` always runs once per number | Terminal may optimize or short-circuit | Do not put mandatory side effects in `peek` |
| `range(0,linkedList.size()).mapToObj(linkedList::get)` is always fast | `get(i)` can be O(n) | Use an iterator/element stream |
| `boxed()` keeps primitive `int` | Converts to `Stream<Integer>` | Box only when objects are needed |
| `mapToObj` is like `map` | One returns an object stream, the other an int stream | Pick based on output type |
| Parallel `forEach` always runs in ascending order | No execution order promise | `forEachOrdered` or sequential |
| `IntStream.range` pre-allocates the whole list | Stream source does not imply materialization | Build list/array only if needed |
| Java 8 has `Stream.toList()` | Added in Java 16 | If targeting Java 8, use `collect(Collectors.toList())` |

## 21. Practice Exercises

**Exercise 1 — Reading bounds:** Predict `range(3,7)`, `rangeClosed(3,7)`, `range(5,5)`, `rangeClosed(5,5)`, `rangeClosed(7,3)`. Verify with `toArray()` and `Arrays.toString`.

**Exercise 2 — List indices:** Given `List.of("a","bb","ccc")`, build a `List<String>` formatted as `0:a,1:bb,2:ccc` using `range(0,size)`. Then use `filter` and `findFirst` to find the first index of a string with length at least 2.

**Exercise 3 — Fixing off-by-one:** Given `rangeClosed(0,list.size()).mapToObj(list::get)`, explain the error on a three-element list and on an empty list. Write the correct version using `range`.

**Exercise 4 — Sum and average:** Compute sum, count, and average of 1..N with `rangeClosed`. State the return type of each terminal. Test N=0, N=1, N=100. When should `summaryStatistics()` be used?

**Exercise 5 — Overflow:** Compute the sum of 1..65536 with `IntStream.sum()` and `asLongStream().sum()`. Explain why the two results differ, and when even `long` is insufficient.

**Exercise 6 — Large bounds:** Test `rangeClosed(Integer.MAX_VALUE-2,Integer.MAX_VALUE)`, `rangeClosed(MAX,MAX)`, and `rangeClosed(MIN,MAX).count()`. Do not use `for (int i=start; i<=MAX; i++)` because of the overflow risk preventing termination.

**Exercise 7 — Step 2:** Generate `0,2,4,6,8` using (a) `range` + `filter`, (b) `range` + `map`, and (c) Java 9+ bounded `iterate`. Compare clarity, ordering, and overflow risks.

**Exercise 8 — Grid:** Use two `range(0,n)` streams with `flatMap` to generate coordinates for a 3×2 grid. Explain the element count, order, and the case where one dimension equals 0.

**Exercise 9 — Parallel:** Compare `parallel().map(...).boxed().toList()` with `parallel().forEach(System.out::println)`. Why is the list result ordered whereas print order is not guaranteed? Try `forEachOrdered`.

**Exercise 10 — Choosing constructs:** Write the same algorithm to find the first error in a list using a `for` loop and using `IntStream.range(0,size).filter(...).findFirst()`. Compare readability when adding line numbers, checked exceptions, or multiple rollback steps.

**Exercise 11 — Do not rely on peek:** Create `IntStream.range(0,100).peek(log).count()` and read the specification on why logging is not a guaranteed side effect. Design a version guaranteeing processing for each index using a loop or appropriate action terminal.

## 22. Checklist When Using Ranges in Production

- Should the upper bound be **inclusive** or **exclusive**? Does the API reflect the exact requirement?
- For list indices, are you using `range(0,size)` and handling empty lists?
- Are you doing `end + 1` which can overflow when `end` may be `Integer.MAX_VALUE`?
- If `start>end` yields an empty stream, does business logic require raising a separate error?
- Do you need primitive `IntStream` or are you unnecessarily boxing to `Integer`?
- If object output is needed, should you use `mapToObj` or `boxed`?
- Can the sum exceed `int`? Are you using `long` or a larger type when needed?
- Do `count()` and size formulas use `long` when ranges are wide?
- Are you accidentally reusing a stream after a terminal or putting mandatory side effects in `peek`?
- The source is ordered; are parallel terminals/callbacks wrongly assuming execution order?
- For a `List` without efficient random access, is `get(i)` inside `range` causing O(n²)?
- Does materialization via `toArray()`/`boxed().toList()` fit memory limits?
- Are the APIs and syntax compatible with the target JDK? `range`/`rangeClosed` are from Java 8, `toList()` from Java 16.

## 23. Summary

`IntStream.range(startInclusive,endExclusive)` generates an `int` sequence **excluding the end bound**, while `IntStream.rangeClosed(startInclusive,endInclusive)` **includes the end bound**. Both exist since Java 8 and fit generating step-1 integer sources in modern Java.

`range(0,size)` is the natural choice for **valid indices**; `rangeClosed(1,n)` fits "from 1 to n inclusive of n" problems. Mind empty ranges, `Integer.MAX_VALUE` bounds, `int` sum overflow, `count()` returning `long`, single-use streams, and the fact that a source does not imply pre-materialized data.

Finally, pair ranges with appropriate terminals and keep lambdas non-interfering; use loops when control flow and side effects must be expressed explicitly. Understanding bounds, numeric types, and evaluation timing prevents most off-by-one bugs and unpredictable behavior.
