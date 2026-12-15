# Sorting a Whole Array or a Range in Java

`java.util.Arrays.sort(...)` is the standard API for sorting elements **directly in the original array**, available for a long time and still supported in current Java. For an `int[]`, `double[]`, `String[]`, or an object array, you can request:

- **Sort the whole array:** `Arrays.sort(a)`.
- **Sort a contiguous range:** `Arrays.sort(a, fromIndex, toIndex)`.
- **Define an order for objects:** `Arrays.sort(objects, comparator)` or `Arrays.sort(objects, fromIndex, toIndex, comparator)`.
- **Consider parallel processing:** `Arrays.parallelSort(...)`, which also has whole-array and range overloads.

Two core points are: **the sorting range is half-open `[fromIndex, toIndex)`** and **sort mutates the passed-in array itself**. This lesson clearly explains the syntax, contract, stability, comparators, null handling, special floating-point values, index bounds, preserving original data, and testing.

## 1. Choosing the Right Overload

Common call forms:

~~~java
Arrays.sort(numbers);                     // Whole primitive array.
Arrays.sort(numbers, fromIndex, toIndex); // A primitive range.

Arrays.sort(words);                       // Whole object array, natural order.
Arrays.sort(words, fromIndex, toIndex);   // Object range, natural order.

Arrays.sort(tasks, byPriority);           // Whole object array, comparator.
Arrays.sort(tasks, fromIndex, toIndex, byPriority); // Object range.

Arrays.parallelSort(numbers);             // Depending on implementation, may use parallelism.
Arrays.parallelSort(numbers, fromIndex, toIndex);
~~~

These are **syntax templates**; they require `import java.util.Arrays`, existing arrays/variables `numbers`, `words`, `tasks`, `byPriority`, and valid indices.

| Data and goal | Appropriate method | Order used |
|---|---|---|
| `int[]`, `long[]`, `double[]`, etc., whole array | `Arrays.sort(a)` | Natural ascending order of the primitive type |
| `int[]` or other primitive type, only a segment | `Arrays.sort(a, from, to)` | Ascending within the segment |
| `String[]` or `Comparable` objects | `Arrays.sort(a)` | Natural order determined by `compareTo` |
| `T[]` in business order | `Arrays.sort(a, comparator)` | Order from `Comparator` |
| `T[]`, only a segment, with comparator | `Arrays.sort(a, from, to, comparator)` | Modifies only the specified segment |
| Large arrays, requiring actual performance measurement | `Arrays.parallelSort(...)` | May execute part of the work in parallel |

`Arrays.sort` supports primitive arrays with numeric ordering such as `byte[]`, `short[]`, `char[]`, `int[]`, `long[]`, `float[]`, `double[]`, and object arrays. **There is no `Arrays.sort(boolean[])` overload**, because `boolean` does not have a natural arithmetic order like the types above.

In the remainder of the lesson, all code requires `import java.util.Arrays;` (and `java.util.Comparator` when using a comparator), unless explicitly noted as a standalone example.

## 2. Sorting a Whole Primitive Array

Simple example:

~~~java
int[] scores = {9, 1, 5, 3};
Arrays.sort(scores);

System.out.println(Arrays.toString(scores));
// [1, 3, 5, 9]
~~~

This snippet is placed inside a method. `Arrays.sort(scores)` rearranges **the elements of `scores` itself**, rather than returning a different array. This is a *mutating* operation and the return type of `sort` is `void`.

For an ordinary `int[]` array, the result is ascending order: smaller elements precede larger ones. Equal values are preserved with their full occurrence count; `sort` does not deduplicate and does not convert the array into a `Set`.

~~~java
int[] numbers = {4, -2, 4, 0};
Arrays.sort(numbers); // [-2, 0, 4, 4]
~~~

Note: `Arrays.toString(a)` is used to **visibly print a one-dimensional array**; printing an array directly with `System.out.println(a)` does not produce a readable element list.

### 2.1. Other Primitives: char, long, double

- `long[]` is sorted by signed `long` value, ascending.
- `char[]` is sorted by `char` value (UTF-16 code unit), **not Vietnamese alphabetical sorting according to linguistic rules**; if alphabetic text order is needed, choose an appropriate string/locale comparison solution.
- `float[]` and `double[]` have a special total-order rule to handle `NaN` and the two zeros, rather than relying solely on the `<` operator.
- `boolean[]` has no valid `Arrays.sort` call.

For primitive arrays, `Arrays.sort(a, comparator)` **does not exist**. If a custom order via comparator is wanted, you typically have to use an object array such as `Integer[]`, or use a specialized algorithm on `int[]`. Weigh boxing and memory overhead if the dataset is very large.

## 3. Sorting a Range: [fromIndex, toIndex)

The `[fromIndex, toIndex)` notation means:

- `fromIndex` is **inclusive**.
- `toIndex` is **exclusive**.
- Only positions where `fromIndex <= i < toIndex` are rearranged.
- Positions **outside the range** remain unchanged.

Example:

~~~java
int[] data = {9, 7, 4, 1, 8, 2};
Arrays.sort(data, 1, 5);

System.out.println(Arrays.toString(data));
// [9, 1, 4, 7, 8, 2]
~~~

Here, the array has indices 0 through 5; only the segment at indices **1, 2, 3, 4** is sorted.

~~~text
Index:    0  1  2  3  4  5
Before:   9  7  4  1  8  2
             |--------|
Sort:        [7, 4, 1, 8]  ->  [1, 4, 7, 8]
After:    9  1  4  7  8  2
          ^              ^
      unchanged      unchanged
~~~

The `[from, to)` convention is commonly used by many other Java APIs like `Arrays.copyOfRange` or `List.subList`, but read each API's contract; do not rely on method names "looking similar".

### 3.1. Common Ranges

Suppose `n = array.length`:

| Range | Meaning | Result |
|---|---|---|
| `[0, n)` | Whole array | Equivalent in sorted region to `Arrays.sort(array)` |
| `[1, n - 1)` | Exclude first and last element | Only the middle part changes |
| `[k, k)` | Empty range | No elements change |
| `[k, k + 1)` | Single element | Result unchanged |
| `[0, 0)` | Empty range at start | Unchanged |
| `[n, n)` | Valid empty range at end | Unchanged |
| `[2, 1)` | `from` greater than `to` | `IllegalArgumentException` |
| `[-1, 2)` | Negative start index | `ArrayIndexOutOfBoundsException` |
| `[0, n + 1)` | End index out of bounds | `ArrayIndexOutOfBoundsException` |

Do not use `array.length - 1` as `toIndex` when you want to include the last element: because the end index is **exclusive**, to sort the whole array, `toIndex = array.length`.

### 3.2. Computing the Exact Element Count of a Range

The number of elements in a valid range is:

\[
\text{length of range} = \text{toIndex} - \text{fromIndex}
\]

For example, from index 2 to before index 6 there are **4 elements**, not 5. Converting from a start index and element count:

~~~java
int from = 2;
int count = 3;
int to = from + count;
Arrays.sort(data, from, to);
~~~

This snippet runs when `data` has at least 5 elements. Before computing `from + count` from untrusted data, avoid `int` overflow and verify bounds; the safe rule is `0 <= from <= data.length` and `0 <= count <= data.length - from`, and only then compute `to`.

### 3.3. Does Range Sorting Modify Other Elements?

No. When a valid range is specified, positions outside `[from, to)` **are not permuted or overwritten by the range sort**.

This is suitable when the array has a header, sentinel, fixed elements, or multiple sections requiring separate ordering. However, **the entire array afterward is not necessarily sorted ascending**; only the specified segment is ordered according to the comparator.

For example, after `Arrays.sort(data, 1, 5)`, the value `9` at the start is still greater than `1` right after it. Do not call `Arrays.binarySearch(data, target)` on the **whole** array expecting correct results when only a segment was sorted. To search within the sorted segment, use the `Arrays.binarySearch(data, from, to, target)` overload.

## 4. Object Arrays: Natural Ordering and Comparable

A `String[]` array can use the overload without a comparator:

~~~java
String[] fruits = {"pear", "apple", "kiwi"};
Arrays.sort(fruits);

System.out.println(Arrays.toString(fruits));
// [apple, kiwi, pear]
~~~

Object arrays are sorted according to the **natural ordering** of their elements, relying on `Comparable.compareTo`. For `String`, natural ordering is not localized Vietnamese dictionary order; `String.compareTo` compares by UTF-16 code units. If linguistic ordering is desired, choose an appropriate comparator, possibly using `java.text.Collator` with a `Locale`.

If a business class has a sensible natural order, it can implement `Comparable<T>`. When there is no single natural order fitting every context, **do not force the class to implement Comparable just to sort one screen**; using an explicit comparator is easier to extend.

Signature examples:

~~~java
Arrays.sort(items);            // Elements must be mutually comparable.
Arrays.sort(items, from, to);   // Also uses natural ordering.
~~~

These two calls are illustrative templates, not standalone code.

### 4.1. Choosing Business Order with a Comparator

For example, sorting tasks by `priority`:

~~~java
Arrays.sort(tasks, Comparator.comparingInt(
        task -> task.priority));
~~~

This is a code snippet with `tasks` as `Task[]` and class `Task` having field `priority`. `Comparator.comparingInt` avoids boxing `int` values during comparison and is easy to read.

For descending order:

~~~java
Arrays.sort(tasks, Comparator.comparingInt(
        (Task task) -> task.priority).reversed());
~~~

In the complete program below, `Task` has `id` and `priority`. Simply reversing the priority comparator **does not naturally create a secondary ordering** among tasks with the same priority.

If you want a deterministic order among elements with the same key value:

~~~java
Comparator<Task> byPriorityThenId =
        Comparator.comparingInt((Task t) -> t.priority)
                  .thenComparing(t -> t.id);

Arrays.sort(tasks, byPriorityThenId);
~~~

`thenComparing` applies a secondary key when the primary comparison returns 0; this fits when business logic needs a list ordered **by a secondary key**, rather than relying solely on sort stability.

### 4.2. Sorting an Object Range with a Comparator

Overload:

~~~java
Arrays.sort(tasks, fromIndex, toIndex, comparator);
~~~

For example, if `tasks` initially is `[A:2, B:1, C:2, D:1]`, sorting **[1, 4)** by **descending** priority:

~~~java
Arrays.sort(tasks, 1, 4,
        Comparator.comparingInt(
                (Task t) -> t.priority).reversed());
~~~

The result is `[A:2, C:2, B:1, D:1]`. The element at index 0 remains `A:2`. Within the sorted range, `C:2` precedes the two priority-1 tasks. `B` and `D` have the same priority and keep their original relative order because object sorting is stable.

## 5. Stable Sort and Its Meaning for Object Arrays

`Arrays.sort(Object[])` and the object overloads are **stable sorts** by the Java contract: if the comparator considers two elements equal (`compare(a,b) == 0`), their relative order is not reversed simply by sorting.

Example tasks entered in order:

~~~text
[A:2, B:1, C:2, D:1]
~~~

Sorted ascending by priority:

~~~text
[B:1, D:1, A:2, C:2]
~~~

The priority-1 group still has `B` before `D`; the priority-2 group still has `A` before `C`. This is an important benefit when data has **equal sort keys** and you want to preserve arrival order.

Distinguish carefully:

- **Stable:** for elements the comparator considers equal, preserves their original relative order.
- **Deterministic by secondary key:** define `thenComparing(...)` to enforce an explicit order even when the input has a different order.
- **Distinct:** removes duplicates. `Arrays.sort` does not do this.
- **Does not mutate the array:** false. A stable sort can still swap elements with different keys; it only preserves relative order within equal-key groups.

For primitive arrays, **there is no object identity** to observe two identical values in the same way. Do not write logic that relies on the stability of a primitive sorting algorithm; the API guarantees value ordering, while implementation algorithms can vary across JDKs.

## 6. Writing a Contract-Compliant Comparator to Avoid Wrong Results

A `Comparator` must have a consistent ordering. For a standard comparator, the sign of the comparison result indicates whether the first element is less than, equal to, or greater than the second; this relation must satisfy proper sign symmetry and transitivity.

### 6.1. Do Not Subtract Integers to Compare

Counter-example:

~~~java
Comparator<Task> wrong = (a, b) ->
        a.priority - b.priority;
~~~

This is an illustrative snippet prone to **`int` overflow** if two values are very large and very small, causing the comparator to return the wrong sign.

Prefer:

~~~java
Comparator<Task> correct = Comparator.comparingInt(
        task -> task.priority);
~~~

Or `Integer.compare(a.priority, b.priority)` when writing a manual lambda. For `long`, use `Long.compare` or `Comparator.comparingLong`; for `double`, use `Double.compare` or `comparingDouble` to handle `NaN`/zero per the API.

### 6.2. Object Array Nulls Need an Explicit Policy

`Arrays.sort(objects)` under ordinary natural order **does not automatically accept `null`** as an ordered element. If a `null` element appears and the comparator does not handle it, comparison may throw `NullPointerException`.

To place nulls first or last using a comparator:

~~~java
Integer[] boxed = {null, 3, 1, null, 2};

Arrays.sort(boxed,
        Comparator.nullsLast(Comparator.naturalOrder()));

// [1, 2, 3, null, null]
~~~

This snippet is inside a method with `import java.util.*;`. `nullsFirst` and `nullsLast` are `Comparator` APIs from Java 8 and remain valid.

For an object array that might contain `null`, **explicitly decide whether `null` is a valid value or an error**. If `null` means incomplete data, sometimes it must be rejected before sorting rather than silently pushed to the end.

### 6.3. Comparators That Violate the Contract

A comparator that is non-transitive, depends on changing state, or returns different results across calls can cause unstable sorting, confusing output, or `IllegalArgumentException` depending on the implementation. Do not catch that exception and treat it as a random `Arrays` bug; fix the comparator or redefine the business rule.

Avoid comparators with side effects such as reading the clock, incrementing a counter used for ordering, calling random generators, or mutating the data being sorted. A comparator lambda should be a consistent function during a sort.

## 7. Special float/double Values

`Arrays.sort(float[])` and `Arrays.sort(double[])` follow a total ordering rule equivalent to `Float.compareTo`/`Double.compareTo`, rather than relying solely on the `<` operator:

- `-Infinity` precedes all finite values.
- `-0.0` is considered **less than `+0.0`** even though `==` evaluates to true.
- `+Infinity` follows all finite values.
- `NaN` comes **after +Infinity**. `NaN` values are considered equal for sorting order purposes.

Example:

~~~java
double[] values = {
        Double.NaN, 1.0, -0.0, +0.0,
        Double.NEGATIVE_INFINITY,
        Double.POSITIVE_INFINITY, Double.NaN
};

Arrays.sort(values);

System.out.println(Arrays.toString(values));
// [-Infinity, -0.0, 0.0, 1.0, Infinity, NaN, NaN]
~~~

This snippet is inside a method. **NaN is not null** and `Double.NaN == Double.NaN` is false, yet the ordering contract of `Arrays.sort(double[])` handles `NaN` consistently. Do not write a custom comparator using `a < b ? -1 : (a > b ? 1 : 0)` for `double`, because it does not properly distinguish `NaN` and signed zero.

If the business domain requires all numbers to be finite, validate the data and reject `NaN`/`Infinity` before sorting; `Arrays.sort` does not know the application's data quality rules.

## 8. Sort Is In-Place: How to Preserve Original Data?

`Arrays.sort` sorts **the array passed in**. It does not return a new array and does not require the caller to reassign:

~~~java
int[] source = {4, 1, 3};
Arrays.sort(source); // source is now [1, 3, 4].
~~~

If other code also references the same array, it sees the changed data. When you need to preserve the original:

~~~java
int[] original = {4, 1, 3};
int[] sorted = Arrays.copyOf(original, original.length);
Arrays.sort(sorted);

System.out.println(Arrays.toString(original)); // [4, 1, 3]
System.out.println(Arrays.toString(sorted));   // [1, 3, 4]
~~~

This snippet is runnable when `Arrays` is imported. You can also use `original.clone()` to create a copy of a one-dimensional array.

**Copying an object array is a shallow copy:** `Task[] copied = tasks.clone()` creates a new array holding references, **without cloning each `Task` object**. Sorting `copied` does not change positions in `tasks`, but mutating the contents of a shared `Task` still affects both arrays. A deep copy is needed if the business logic requires independent objects.

### 8.1. Getting Only the Sorted Segment as a New Array

~~~java
int[] original = {9, 7, 4, 1, 8, 2};
int[] section = Arrays.copyOfRange(original, 1, 5);
Arrays.sort(section);

// original: [9, 7, 4, 1, 8, 2]
// section:  [1, 4, 7, 8]
~~~

`Arrays.copyOfRange` uses `[from, to)`, yet **differs from `sort` in handling bounds beyond the end**: when `to` exceeds the array length, `copyOfRange` can create a longer segment and **pad default values** for the excess (depending on array type), whereas `Arrays.sort(a, from, to)` rejects `toIndex > a.length`. Do not assume these two APIs share the same bounds-checking contract.

## 9. When to Use Arrays.parallelSort?

`Arrays.parallelSort(...)` has been available since Java 8 and remains supported. It includes the corresponding whole-array, range, and object `Comparator` overloads. It uses a parallel algorithm suitable for primitive/object elements and can utilize tasks on `ForkJoinPool.commonPool()` depending on data size and environment.

Example:

~~~java
int[] data = {6, 3, 5, 1, 4, 2};
Arrays.parallelSort(data, 1, 5);

System.out.println(Arrays.toString(data));
// [6, 1, 3, 4, 5, 2]
~~~

This snippet is inside a method. It still uses a **half-open range**, still modifies **the original array**, and still sorts only the `[1,5)` region.

When choosing between `sort` and `parallelSort`:

- For small arrays, `Arrays.sort` is usually simple enough with low overhead. Do not assume parallel is always faster.
- For large arrays with suitable workloads and CPUs, `parallelSort` may be beneficial, but benchmark with a tool like JMH rather than a single manual run.
- Both produce correct results according to the ordering contract. Sort overloads for **object arrays** guarantee **stability**; do not depend on the exact same internal algorithm being used across all JDKs.
- `parallelSort` may use buffer memory and external tasks; consider memory pressure and contention with other work in the common pool.
- Do not let another thread mutate the array during sorting and expect reliable results; parallel sorting **does not provide business synchronization** for a mutable array shared across threads.

For an object array with an inconsistent comparator or side effects, running in parallel can make issues even harder to diagnose. Comparators should be pure and have a stable ordering.

## 10. Sort Then Search or Process Further

A common use case is sorting to prepare for `Arrays.binarySearch`:

~~~java
int[] sorted = {9, 1, 5, 3};
Arrays.sort(sorted);
int index = Arrays.binarySearch(sorted, 5); // 2
~~~

Only call the `binarySearch(array, key)` overload on an **entire array already sorted** in the matching order and comparator. If only a segment was sorted:

~~~java
int[] partial = {9, 7, 4, 1, 8, 2};
Arrays.sort(partial, 1, 5);            // [9, 1, 4, 7, 8, 2]
int index = Arrays.binarySearch(partial, 1, 5, 4); // 2
~~~

The `binarySearch` range also uses `[from, to)`. Do not search the whole `partial` array when only a segment was sorted and expect valid results, because elements outside the segment can break global order.

With object comparators, pass the exact same comparator to both sort and search:

~~~java
Comparator<Task> comparator =
        Comparator.comparingInt(task -> task.priority);

Arrays.sort(tasks, comparator);
// Arrays.binarySearch(tasks, desiredTask, comparator);
~~~

Illustrative snippet: `desiredTask` is an object with a compatible key, and if **multiple elements compare equal**, the result may be any index within that equal group, not necessarily the first element. If the first or last element of the group is needed, apply a boundary-search algorithm using the comparator.

### 10.1. How Do Arrays.sort and Stream.sorted Differ?

~~~java
int[] source = {3, 1, 2};

int[] copiedSorted = Arrays.stream(source)
        .sorted()
        .toArray();
// source is unchanged; copiedSorted is [1, 2, 3].
~~~

`Arrays.stream(source).sorted().toArray()` creates a result array for the Stream pipeline without sorting `source` in place. However, it has different overhead than `Arrays.sort` and may require passing extra data depending on the problem. Do not pick Stream just because you think `Arrays.sort` is outdated; both are current APIs serving different goals.

## 11. Standalone Java Program with Verified Stdout

Create the file **`ArraySortDemo.java`** below. The program demonstrates:

1. Sorting a whole primitive array.
2. Sorting a range and an empty range.
3. Sorting a `String[]` array.
4. Stability when sorting objects with equal priority.
5. Descending comparator on **an object range**.
6. Nulls in an `Integer[]` array.
7. `NaN`, signed zeros, and infinities in `double[]`.
8. Sorting a copy while preserving the source array.
9. `parallelSort` on a range.
10. `binarySearch` and two types of index errors.

The program uses syntax and APIs runnable on **JDK 17+** without libraries outside the JDK; specifically, the `Arrays.sort`, `parallelSort`, and `Comparator` methods used also apply to current Java systems.

~~~java
import java.util.Arrays;
import java.util.Comparator;

public class ArraySortDemo {
    static final class Task {
        final String id;
        final int priority;

        Task(String id, int priority) {
            this.id = id;
            this.priority = priority;
        }

        @Override
        public String toString() {
            return id + ":" + priority;
        }
    }

    static Task[] tasks() {
        return new Task[]{
                new Task("A", 2), new Task("B", 1),
                new Task("C", 2), new Task("D", 1)
        };
    }

    public static void main(String[] args) {
        int[] whole = {9, 1, 5, 3};
        Arrays.sort(whole);
        System.out.println("Whole: " + Arrays.toString(whole));

        int[] range = {9, 7, 4, 1, 8, 2};
        Arrays.sort(range, 1, 5);
        System.out.println("Range [1,5): " + Arrays.toString(range));
        Arrays.sort(range, 3, 3);
        System.out.println("Empty range: " + Arrays.toString(range));

        String[] words = {"pear", "apple", "kiwi"};
        Arrays.sort(words);
        System.out.println("Words: " + Arrays.toString(words));

        Task[] stable = tasks();
        Arrays.sort(stable,
                Comparator.comparingInt(t -> t.priority));
        System.out.println("Stable: " + Arrays.toString(stable));

        Task[] partialObjects = tasks();
        Arrays.sort(partialObjects, 1, 4,
                Comparator.comparingInt(
                        (Task t) -> t.priority).reversed());
        System.out.println("Objects range: "
                + Arrays.toString(partialObjects));

        Integer[] nullable = {null, 3, 1, null, 2};
        Arrays.sort(nullable,
                Comparator.nullsLast(Comparator.naturalOrder()));
        System.out.println("Nulls last: "
                + Arrays.toString(nullable));

        double[] floats = {
                Double.NaN, 1.0, -0.0, +0.0,
                Double.NEGATIVE_INFINITY,
                Double.POSITIVE_INFINITY, Double.NaN
        };
        Arrays.sort(floats);
        System.out.println("Double: "
                + Arrays.toString(floats));

        int[] original = {4, 1, 3};
        int[] copy = Arrays.copyOf(original, original.length);
        Arrays.sort(copy);
        System.out.println("Original: "
                + Arrays.toString(original));
        System.out.println("Sorted copy: "
                + Arrays.toString(copy));

        int[] parallel = {6, 3, 5, 1, 4, 2};
        Arrays.parallelSort(parallel, 1, 5);
        System.out.println("Parallel range: "
                + Arrays.toString(parallel));

        System.out.println("Search 5 in whole: "
                + Arrays.binarySearch(whole, 5));
        try {
            Arrays.sort(whole, 3, 2);
        } catch (IllegalArgumentException expected) {
            System.out.println("Reversed range rejected");
        }
        try {
            Arrays.sort(whole, -1, 2);
        } catch (ArrayIndexOutOfBoundsException expected) {
            System.out.println("Negative index rejected");
        }
    }
}
~~~

Compile and run commands:

~~~bash
javac -encoding UTF-8 ArraySortDemo.java
java ArraySortDemo
~~~

Verified stdout:

~~~text
Whole: [1, 3, 5, 9]
Range [1,5): [9, 1, 4, 7, 8, 2]
Empty range: [9, 1, 4, 7, 8, 2]
Words: [apple, kiwi, pear]
Stable: [B:1, D:1, A:2, C:2]
Objects range: [A:2, C:2, B:1, D:1]
Nulls last: [1, 2, 3, null, null]
Double: [-Infinity, -0.0, 0.0, 1.0, Infinity, NaN, NaN]
Original: [4, 1, 3]
Sorted copy: [1, 3, 4]
Parallel range: [6, 1, 3, 4, 5, 2]
Search 5 in whole: 2
Reversed range rejected
Negative index rejected
~~~

The `Range [1,5)` result keeps `9` and `2` at the ends; the `Objects range` result keeps `A:2` at index 0 and sorts the remaining range by descending priority. The `Stable` line shows `B` before `D` in the priority-1 group and `A` before `C` in the priority-2 group. The `Nulls last` line is the result of an **explicit Comparator**, not because `Arrays.sort` automatically knows to put nulls last.

When running the code, the last two calls intentionally pass invalid indices and catch the exact exception types to illustrate the contract. Do not catch broad `RuntimeException` to hide range errors from users; usually indices should be validated before calling.

## 12. Testing Correctness and Edge Cases

A useful test suite needs to check both **contents after sorting** and **data outside the range**:

| Case | What to confirm |
|---|---|
| Empty array | Sort succeeds, remains empty |
| Single-element array | Unchanged |
| Already-ordered array | Result keeps order |
| Reversed array | Becomes ascending/descending according to comparator |
| Duplicate values | Exact occurrence counts preserved |
| Negative or min/max primitives | No subtracting comparator that could overflow |
| Range sort `[from,to)` | Outside segment unchanged, inside segment ordered |
| `from == to` | Valid empty range, array unchanged |
| `from > to` | `IllegalArgumentException` |
| `from < 0` or `to > length` | `ArrayIndexOutOfBoundsException` |
| Objects with multiple equal-key elements | Relative order preserved when using stable sort |
| Objects with `null` elements | Handled via `nullsFirst`/`nullsLast` or rejected per contract |
| `double` with `NaN`, signed zero, infinity | Total order of `Arrays.sort(double[])` is correct |
| Sorting a copy | Original array unchanged |
| Only a segment sorted then `binarySearch` | Search within **the exact sorted segment** |
| Using `parallelSort` instead of `sort` | Order result is correct; does not depend on speed or scheduling |

### 12.1. Invariants for Automated Testing

For `int[]` after ascending sort, you can check every adjacent pair:

~~~java
for (int i = 1; i < numbers.length; i++) {
    if (numbers[i - 1] > numbers[i]) {
        throw new AssertionError("Not sorted at " + i);
    }
}
~~~

This snippet assumes `numbers` of type `int[]`. For a `[from, to)` segment, start the loop at `from + 1` and stop before `to`. Additionally, check that the **multiset** of elements is unchanged: sorting is allowed to permute elements, not drop or invent elements.

For objects, check the comparator sign:

~~~java
for (int i = from + 1; i < to; i++) {
    if (comparator.compare(items[i - 1], items[i]) > 0) {
        throw new AssertionError("Object range not sorted");
    }
}
~~~

This snippet needs `items` as `T[]`, a valid `comparator`, and valid `from/to` bounds. If testing stability, besides checking order, attach an ID/initial sequence number to elements with equal keys and verify their relative order is not reversed.

### 12.2. Checks to Avoid

- Comparing arrays directly with `arrayA == arrayB` to check contents. For arrays, `==` compares **references**, not elements. Use `Arrays.equals(a,b)` for 1D arrays or `Arrays.deepEquals` for nested object arrays when appropriate.
- Testing that primitive sort always uses one specific internal algorithm. Implementation details can change; the API only needs to satisfy its contract.
- Testing that `parallelSort` is guaranteed to be faster. Performance must be measured on real data and environments.
- Testing that all objects after sorting have ascending IDs if the comparator **only compares priority**. The comparator does not know about IDs unless you specify `thenComparing`.
- Testing Vietnamese text ordering using `String.compareTo` if the actual requirement is locale-based collation.

## 13. Common Mistakes and Fixes

**Mistake 1 — Treating `toIndex` as inclusive.** `Arrays.sort(a, 2, 5)` only sorts indices 2, 3, and 4. To include index 5, use `toIndex=6` if the array is long enough.

**Mistake 2 — Using `array.length - 1` as the end bound to sort the whole array.** The last element will be left outside the range. Use `array.length`.

**Mistake 3 — Confusing `sort` as returning a new array.** `Arrays.sort(a)` returns `void` and mutates `a`. When original data is needed, copy first.

**Mistake 4 — Sorting the entire array when only a segment may be modified.** Use the overload taking `fromIndex/toIndex` and verify elements outside the range.

**Mistake 5 — Calling `Arrays.sort(intArray, comparator)`.** Comparator overloads are for object arrays, not primitive arrays.

**Mistake 6 — Assuming object sort is not stable.** `Arrays.sort(Object[])` overloads guarantee stability; elements considered equal by the comparator retain their original relative order. However, do not confuse stability with a sorted secondary key.

**Mistake 7 — Using `(a,b) -> a - b` on large integers.** This can overflow and flip the comparison sign. Use `Integer.compare`, `Long.compare`, or `Comparator.comparingInt`.

**Mistake 8 — Not handling `null` in object arrays.** Natural ordering or comparators not handling `null` can throw errors. Choose `Comparator.nullsFirst/Last` or reject the input.

**Mistake 9 — Assuming `Double.NaN` follows standard comparison operators.** Double sorting has a special total order; test `NaN`/`Infinity` and signed zeros.

**Mistake 10 — Sorting only a segment but running `binarySearch` on the whole array.** The sorted precondition of `binarySearch` is violated. Use the range overload.

**Mistake 11 — Assuming `parallelSort` is always beneficial.** Parallelism has overhead and shares resources; benchmark with suitable workloads.

**Mistake 12 — Writing code that mutates the array from another thread during sorting.** There is no result guarantee under invalid concurrent interference; actively synchronize, snapshot, or assign clear array ownership.

## 14. Self-Practice Exercises

1. Given `int[] a = {8, 5, 3, 9, 2, 1}`, predict the result of `Arrays.sort(a, 1, 5)`. Which positions are guaranteed unchanged?
2. For an array of length 6, how do `Arrays.sort(a, 0, 6)` and `Arrays.sort(a, 0, 5)` differ?
3. Given `String[] names = {"Mai", "An", "Binh"}`, write two ways to sort the whole array: natural order, and by string length (breaking ties by string order).
4. Given tasks with equal priority but different IDs, why does stable sort not automatically sort IDs ascending? When should `thenComparing` be used?
5. Write a check verifying that after `Arrays.sort(a, from, to)`, positions outside the range are unchanged and the inside portion is non-decreasing.
6. Given `Integer[] values = {null, 5, 1}`, how do you intentionally place `null` at the end?
7. Given `double[] d = {Double.NaN, -0.0, +0.0, 1.0}`, what is the order after sorting?
8. When you need to return a sorted copy to the caller without mutating `original`, which API should you use and what limitation exists if elements are mutable objects?

**Suggested answers:**

1. The segment from index 1 to 4 is `[5,3,9,2]`, becoming `[2,3,5,9]`; result `[8,2,3,5,9,1]`, indices 0 and 5 are unchanged.
2. Range `[0,6)` covers the whole array; `[0,5)` omits index 5.
3. `Arrays.sort(names)` and `Arrays.sort(names, Comparator.comparingInt(String::length).thenComparing(Comparator.naturalOrder()))`.
4. Stability only preserves the original order of elements with equal priority; ordering by ID requires an explicit secondary ordering rule.
5. Copy the array beforehand, compare each index outside the range, and iterate adjacent pairs within the range.
6. `Arrays.sort(values, Comparator.nullsLast(Comparator.naturalOrder()))`.
7. `[-0.0, 0.0, 1.0, NaN]`.
8. Use `clone()`/`Arrays.copyOf` and sort the new copy; for object arrays, the copy is shallow, so inner objects are still shared.

## Takeaways

- **Whole array:** `Arrays.sort(a)`.
- **A range:** `Arrays.sort(a, fromIndex, toIndex)` sorts **`fromIndex` inclusive to `toIndex` exclusive** and preserves elements outside the range.
- **Custom object order:** `Arrays.sort(a, comparator)` and bounded overloads; object sorts are **stable**.
- **In-place mutation:** `sort` returns `void` and permutes the original array; copy if preservation is required.
- **Proper comparator:** use `comparingInt`/`Integer.compare`, handle `null` deliberately, and avoid subtracting comparators that can overflow.
- **Check bounds and data:** `from > to`, negative indices, exceeding length, `NaN`, signed zero, and empty arrays all need testing.
- **Parallel is not always fast:** `Arrays.parallelSort` still supports whole-array/range variants, but measure performance before choosing it.

### Official References, Current APIs

- [Oracle Java SE 26 — Arrays.sort, Arrays.parallelSort, Arrays.binarySearch, and Arrays.copyOfRange](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html)
- [Oracle Java SE 26 — Comparator, nullsFirst/nullsLast, comparingInt, thenComparing](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html)
- [Oracle Java SE 26 — Comparable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Comparable.html)
- [Oracle Java SE 26 — String.compareTo](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html)
- [Oracle Java SE 26 — Collator (Locale-based text comparison)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Collator.html)
