# Arrays.parallelSort for Objects and Primitives in Java 8+

## 1. Overview: Sorting Arrays While Leveraging Parallelism

**Arrays.parallelSort(...)** is a group of methods in **java.util.Arrays** introduced in **Java 8** and still present in modern Java releases. They sort an array in place, can split the data into multiple segments for parallel processing, and then merge the results into a unified order.

Common use cases include sorting exam scores as **int[]**, timestamps as **long[]**, measurements as **double[]**, names as **String[]**, or business objects by one or more fields. You need to understand the API properly before choosing because these arrays differ in **element types** and **ability to provide a Comparator**.

Three core rules:

1. **Arrays.parallelSort modifies the passed-in array in place and returns void**, without creating or returning a separate result array.
2. **Primitive arrays** are sorted according to the order defined by their type, whereas **object arrays** can use natural ordering or a Comparator. **Object parallelSort is guaranteed to be stable**.
3. The word **parallel** does not guarantee faster execution than **Arrays.sort** in every situation. For small arrays, the library may use sequential sorting; when parallel tasks are needed, it uses the **ForkJoin common pool**.

After this lesson, you will be able to choose the exact overload; verify results with special numbers, null values, and elements with equal keys; use **[fromIndex, toIndex)** properly; avoid mutating the source when a new result is desired; and evaluate performance without relying on assumptions not guaranteed by the API.

## 2. Important Overloads

Supported primitive arrays:

| Primitive type | Whole-array call | Order |
| --- | --- | --- |
| byte[] | Arrays.parallelSort(byte[]) | Signed byte values, ascending |
| short[] | Arrays.parallelSort(short[]) | Signed short values, ascending |
| char[] | Arrays.parallelSort(char[]) | char values (UTF-16 code units), ascending |
| int[] | Arrays.parallelSort(int[]) | int values, ascending |
| long[] | Arrays.parallelSort(long[]) | long values, ascending |
| float[] | Arrays.parallelSort(float[]) | Ascending numeric order with NaN and signed zero rules |
| double[] | Arrays.parallelSort(double[]) | Same as float |

**There is no Arrays.parallelSort(boolean[]) overload**. Java does not impose a natural ordering on boolean in this API. There are also no overloads that accept a **Comparator** directly for **int[]**, **long[]**, or other primitive arrays.

For object arrays, the general forms are:

~~~java
// Elements have a compatible natural ordering (Comparable):
Arrays.parallelSort(objects);

// With an application-defined comparator:
Arrays.parallelSort(objects, comparator);

// Sort only the range [fromIndex, toIndex):
Arrays.parallelSort(objects, fromIndex, toIndex);

// Sort a range with a comparator:
Arrays.parallelSort(objects, fromIndex, toIndex, comparator);
~~~

This snippet **illustrates the overloads**; the variables `objects`, `comparator`, `fromIndex`, and `toIndex` must be declared at the call site. Each primitive type also has a corresponding **parallelSort(array, fromIndex, toIndex)** overload.

**Key distinction:** **int[]** holds primitive `int` values, whereas **Integer[]** is an array of `Integer` objects. Because `Integer` implements `Comparable`, **Integer[]** can be sorted naturally and can also use a `Comparator`, such as reversing the order.

## 3. Sorting Primitive int[], long[], and Integer Types

Short code:

~~~java
int[] scores = {30, 10, 20, 10};
Arrays.parallelSort(scores);
// scores: [10, 10, 20, 30]

long[] ids = {10L, -3L, 5L};
Arrays.parallelSort(ids);
// ids: [-3, 5, 10]
~~~

**There is no boxing step** to `Integer`/`Long`: the method operates directly on the primitive elements of the array.

For smaller types:

~~~java
byte[] a = {4, -2, 0};
Arrays.parallelSort(a);
// [-2, 0, 4]

short[] b = {100, -10, 20};
Arrays.parallelSort(b);
// [-10, 20, 100]

char[] c = {'z', 'A', 'b'};
Arrays.parallelSort(c);
// [A, b, z] by char value.
~~~

A **char[]** array is sorted by **UTF-16 code unit** value. This is **not** an alphabetical sort for Vietnamese, English, or a specific locale; nor does it handle surrogate pairs as complete meaningful Unicode characters. When sorting **people's names, cities, or text**, it is usually better to work with `String` and a comparator designed for the language requirements.

### What if you want primitives in descending order?

This does not compile:

~~~java
int[] values = {3, 1, 2};
// Arrays.parallelSort(values, Comparator.reverseOrder()); // No such overload.
~~~

If you just need **int[] in descending order**, sort ascending and then reverse the array in place:

~~~java
int[] values = {3, 1, 2};
Arrays.parallelSort(values);

for (int l = 0, r = values.length - 1; l < r; l++, r--) {
    int tmp = values[l];
    values[l] = values[r];
    values[r] = tmp;
}
// values = [3, 2, 1]
~~~

Another option is to use **Integer[]**:

~~~java
Integer[] values = {3, 1, 2};
Arrays.parallelSort(values, Comparator.reverseOrder());
// [3, 2, 1]
~~~

The `Integer[]` option adds wrapper/memory overhead; it is not necessarily worthwhile if you only need to reverse an already-sorted primitive array.

## 4. float[] and double[]: NaN, Infinity, and Signed Zero

For floating-point primitives, the ascending order of **Arrays.parallelSort** has rules for special cases:

- **-Infinity** is smaller than all finite numbers.
- Finite numbers are sorted in ascending order.
- **-0.0** comes before **+0.0**, even though when comparing primitives with **==**, the two are considered equal.
- **+Infinity** comes after all finite numbers.
- **NaN** is placed after all numeric values, including +Infinity.

Verified example:

~~~java
double[] measurements = {
        Double.NaN, 0.0, -0.0, 3.5, -2.0
};

Arrays.parallelSort(measurements);

System.out.println(Arrays.toString(measurements));
// [-2.0, -0.0, 0.0, 3.5, NaN]
~~~

The sorted array does not automatically remove `NaN` or change the meaning of negative zero. When working with measurement data, `NaN`/`Infinity` values must be handled according to the business rules of subsequent statistical calculations.

If sorting **Double[]** objects with a custom comparator, use **Double.compare** or **Comparator.comparingDouble(...)** instead of subtracting two values; subtraction can violate the rules for `NaN` and signed zero.

## 5. Object Arrays with Natural Ordering

Object arrays passed without a `Comparator` use the **natural ordering** of the elements. The element type must implement an appropriate **Comparable**, and the elements must be mutually comparable.

~~~java
String[] words = {"pear", "apple", "banana"};

Arrays.parallelSort(words);

System.out.println(Arrays.toString(words));
// [apple, banana, pear]
~~~

With Integer[]:

~~~java
Integer[] numbers = {4, 1, 3};
Arrays.parallelSort(numbers);
// [1, 3, 4]
~~~

**String.compareTo** sorts according to the natural order of strings, not according to the collation rules of a user's language. If a UI needs to sort accented characters, build an appropriate `Comparator`/`Collator` and verify locale requirements.

**Objects without Comparable:** if `Student` is a class/record that does not implement `Comparable`, writing **Arrays.parallelSort(students)** is not a valid choice. Provide a `Comparator`, for example by `score`, `id`, or `timestamp`.

## 6. Object Arrays with an Application-Defined Comparator

With `Student` data having **id()** and **score()**, we can sort by descending score:

~~~java
Arrays.parallelSort(
        students,
        Comparator.comparingInt(Student::score).reversed());
~~~

**Comparator.comparingInt** reads an `int` field, avoiding boxing when comparing each key. **reversed()** reverses the comparison result; there is no need to write subtraction.

To sort by descending score, and ascending `id` for equal scores:

~~~java
Comparator<Student> byScoreThenId =
        Comparator.comparingInt(Student::score)
                  .reversed()
                  .thenComparing(Student::id);

Arrays.parallelSort(students, byScoreThenId);
~~~

This is how to define **multiple comparison keys**, without relying on the initial order to break ties.

With strings that may be null:

~~~java
String[] names = {"Bob", null, "Alice"};

Arrays.parallelSort(
        names,
        Comparator.nullsLast(Comparator.naturalOrder()));

// [Alice, Bob, null]
~~~

**Comparator.nullsFirst/nullsLast** have been available since Java 8. They are only suitable when business rules allow `null` as a sortable element. If `null` indicates invalid data, validate or filter it out beforehand.

## 7. Stable Sorting on Objects: Official Guarantee

The Java API guarantees that the **parallelSort overloads for objects** are **stable**: elements considered equal by the comparison retain their **relative order** after sorting.

Initial example:

| Initial order | Student | Score |
| ---: | --- | ---: |
| 1 | S1 | 90 |
| 2 | S2 | 80 |
| 3 | S3 | 90 |
| 4 | S4 | 80 |

When sorting only by descending score, the result is:

~~~text
S1, S3, S2, S4
~~~

**S1 and S3** both have score 90, so they keep the order S1 before S3. **S2 and S4** both have score 80, so they keep S2 before S4. The overall order satisfies descending score.

**Stable does not mean Java implicitly knows about id.** If the comparator only uses `score`, stability is evaluated where `compare == 0`. If you want to order by `id` within a tied score group, add a secondary rule using **thenComparing**.

For **primitives**, two elements with the same value have no `id` or secondary field to distinguish whether their relative order changed. Therefore, the stability guarantee has its most prominent practical significance when sorting multi-attribute objects.

## 8. Sorting Only a Subrange: [fromIndex, toIndex)

The indexed overloads follow a **half-open** interval:

- **fromIndex**: inclusive, includes this position.
- **toIndex**: exclusive, does not include this position.
- Elements outside the range remain in their original positions.

~~~java
int[] a = {50, 9, 2, 8, 1, 60};

Arrays.parallelSort(a, 1, 5);

// Only indices 1, 2, 3, 4 are sorted.
// a = [50, 1, 2, 8, 9, 60]
~~~

The initial range has values `[9, 2, 8, 1]`, sorted ascending to `[1, 2, 8, 9]`, so elements at index 0 and index 5 are not moved.

Object arrays also have a range overload:

~~~java
String[] words = {"Z", "pear", "apple", "banana", "Y"};
Arrays.parallelSort(words, 1, 4);
// [Z, apple, banana, pear, Y]
~~~

If a Comparator is needed:

~~~java
Arrays.parallelSort(
        students, 1, students.length,
        Comparator.comparingInt(Student::score));
~~~

The snippet above is **illustrative code** requiring the `students` variable and `Student` type to already be defined. Index 0 is preserved, and indices 1 to the end are sorted by ascending score.

### Checking valid bounds

~~~text
0 <= fromIndex <= toIndex <= array.length
~~~

- **fromIndex == toIndex**: valid empty range.
- **fromIndex > toIndex**: **IllegalArgumentException**.
- **fromIndex < 0** or **toIndex > array.length**: **ArrayIndexOutOfBoundsException**.
- **array == null**: **NullPointerException** when operating on the array.

Use **[0, array.length)** if you want the whole array. Do not confuse the upper bound with the last element's index (`array.length - 1`).

## 9. Arrays.parallelSort Mutates the Source, Does Not Return a New Array

All **parallelSort overloads return void**. Therefore:

~~~java
int[] original = {9, 3, 7, 1};

// Type error: cannot assign a void result to int[].
// int[] sorted = Arrays.parallelSort(original);

Arrays.parallelSort(original);
// original has been modified to [1, 3, 7, 9].
~~~

If you want to keep the input intact, create a **clone** first:

~~~java
int[] original = {9, 3, 7, 1};
int[] sorted = original.clone();

Arrays.parallelSort(sorted);

// original: [9, 3, 7, 1]
// sorted:   [1, 3, 7, 9]
~~~

Other variables referencing the same array will observe the sorted result. **sorted = original** is only an alias, not a copy.

For object arrays, **clone()** is a shallow copy: it creates a new array while keeping references to the **same element objects**. Sorting the copy does not permute positions in the source array, yet mutating the state of a mutable object can be observed through both arrays.

If you only want a copy of a range:

~~~java
int[] original = {50, 9, 2, 8, 1, 60};
int[] part = Arrays.copyOfRange(original, 1, 5);
Arrays.parallelSort(part);

// part = [1, 2, 8, 9]
// original is not modified.
~~~

**In-place does not mean zero auxiliary memory.** A parallel sort-merge implementation may allocate temporary workspace to merge segments; sorting the output array in place is not an algorithmic promise of always using O(1) memory.

## 10. Standalone Java 17 Program to Run and Verify Results

Create the file **ParallelSortArraysDemo.java**:

~~~java
import java.util.*;
import java.util.stream.*;

public class ParallelSortArraysDemo {
    record Student(String id, int score) {}

    public static void main(String[] args) {
        int[] numbers = {9, 3, 7, 1, 5};
        int[] untouched = numbers.clone();
        Arrays.parallelSort(numbers);
        System.out.println("primitive int: " + Arrays.toString(numbers));
        System.out.println("original copy: " + Arrays.toString(untouched));

        long[] ids = {10L, -3L, 5L};
        Arrays.parallelSort(ids);
        System.out.println("primitive long: " + Arrays.toString(ids));

        double[] measures = {
                Double.NaN, 0.0, -0.0, 3.5, -2.0
        };
        Arrays.parallelSort(measures);
        System.out.println("primitive double: " + Arrays.toString(measures));

        char[] letters = {'z', 'A', 'b'};
        Arrays.parallelSort(letters);
        System.out.println("primitive char: " + Arrays.toString(letters));

        String[] words = {"pear", "apple", "banana"};
        Arrays.parallelSort(words);
        System.out.println("natural objects: " + Arrays.toString(words));

        Student[] students = {
                new Student("S1", 90),
                new Student("S2", 80),
                new Student("S3", 90),
                new Student("S4", 80)
        };
        Arrays.parallelSort(
                students,
                Comparator.comparingInt(Student::score).reversed());

        String[] sortedIds = Arrays.stream(students)
                .map(Student::id)
                .toArray(String[]::new);
        System.out.println(
                "stable student ids: " + Arrays.toString(sortedIds));

        int[] partial = {50, 9, 2, 8, 1, 60};
        Arrays.parallelSort(partial, 1, 5);
        System.out.println("range [1,5): " + Arrays.toString(partial));

        String[] withNull = {"Z", null, "a"};
        Arrays.parallelSort(
                withNull,
                Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER));
        System.out.println("nulls last: " + Arrays.toString(withNull));

        Integer[] wrappers = {4, 1, 3};
        Arrays.parallelSort(wrappers);
        System.out.println("boxed integers: " + Arrays.toString(wrappers));

        try {
            Arrays.parallelSort(new int[3], 2, 1);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "bad range: " + ex.getClass().getSimpleName());
        }
    }
}
~~~

Compile and run commands:

~~~bash
javac ParallelSortArraysDemo.java
java ParallelSortArraysDemo
~~~

**Exact output verified with a Java 17-compatible compiler:**

~~~text
primitive int: [1, 3, 5, 7, 9]
original copy: [9, 3, 7, 1, 5]
primitive long: [-3, 5, 10]
primitive double: [-2.0, -0.0, 0.0, 3.5, NaN]
primitive char: [A, b, z]
natural objects: [apple, banana, pear]
stable student ids: [S1, S3, S2, S4]
range [1,5): [50, 1, 2, 8, 9, 60]
nulls last: [a, Z, null]
boxed integers: [1, 3, 4]
bad range: IllegalArgumentException
~~~

**Version note:** `record Student` is official syntax since Java 16; the full program requires Java 17+. **Arrays.parallelSort**, **Comparator.comparingInt**, and **Comparator.nullsLast** themselves have all been available since Java 8. If the project is restricted to JDK 8, replace the record with a class having a constructor and corresponding `id()`/`score()` methods.

The program uses small arrays to check correctness and stability. It is **not** a benchmark to prove speed.

## 11. Analyzing Program Results

| Printed line | What is confirmed |
| --- | --- |
| primitive int | `int[]` sorted ascending and source array mutated |
| original copy | copy created beforehand still holds the old order |
| primitive long | signed `long` values sorted |
| primitive double | `NaN` at the end, `-0.0` before `0.0` |
| primitive char | sorted by `char` value |
| natural objects | `String` uses `Comparable`/natural order |
| stable student ids | equal scores retain relative order |
| range [1,5) | only indices 1 through 4 are sorted |
| nulls last | Comparator explicitly handles `null` elements |
| boxed integers | `Integer[]` supports the object overload |
| bad range | `fromIndex > toIndex` throws `IllegalArgumentException` |

Do not infer when mappers/comparators ran from the order of printed lines: the program only prints **after** each `parallelSort` finishes. Internal comparisons may execute in parallel depending on size and runtime.

## 12. A Valid Comparator Matters More Than Parallelism

A **Comparator** must establish a consistent ordering, specifically satisfying transitivity and sign-symmetry comparison rules. For integer types, avoid manual subtraction:

~~~java
Comparator<Integer> bad = (a, b) -> a - b;
// Can overflow when a and b are at opposite ends of the int range.

Comparator<Integer> good = Integer::compare;
~~~

For `Student` with an `int` score:

~~~java
Comparator<Student> byScore =
        Comparator.comparingInt(Student::score);
~~~

**Do not use a random comparator or one that depends on mutable variables modified during the sort.** When `parallelSort` splits work, the comparator may be invoked concurrently from multiple workers, so unsynchronized shared mutable state can cause races and produce inconsistent ordering.

Counter-productive example:

~~~java
int[] counter = {0};

Comparator<Student> unsafe = (a, b) -> {
    counter[0]++; // Side effect on shared counter.
    return Integer.compare(a.score(), b.score());
};
~~~

This is a **counter-example**, not code to put into production. Use a pure comparator and dedicated profiling tools if you want to measure comparison cost.

**If a comparator violates its contract**, the implementation **may** detect it and throw `IllegalArgumentException`, but there is no guarantee every violation will be caught. Unit-test comparators with boundary values, equal values, min/max values, and null strings if applicable.

## 13. Errors with Null, Comparable, and Exceptions

### Null when sorting object arrays

With natural ordering, a `null` element has no `compareTo` and can cause a **NullPointerException**. If `null` is valid data, choose **Comparator.nullsFirst** or **Comparator.nullsLast**. If `null` is invalid, validate before sorting to report a contextual error.

### Objects without natural ordering

A class that does not implement `Comparable` cannot be sorted naturally with just `Arrays.parallelSort(objectArray)` under proper generic typing. Use the overload taking a `Comparator`. If objects in the range are not mutually comparable, a **ClassCastException** may occur.

### Invalid index ranges

- **IllegalArgumentException** when `fromIndex > toIndex`.
- **ArrayIndexOutOfBoundsException** when `fromIndex` is negative or `toIndex` is greater than `array.length`.
- **NullPointerException** when the input array is null.

### If the sort fails midway

**Arrays.parallelSort has no transaction/rollback contract.** If a comparator throws an exception or data is modified concurrently, do not rely on the array remaining intact. When original data must be preserved safely, clone/copy, sort the copy, and only publish the result if it completes successfully.

## 14. Arrays.sort vs. Arrays.parallelSort: Similarities and Differences

| Criterion | Arrays.sort | Arrays.parallelSort |
| --- | --- | --- |
| Modifies input array | Yes | Yes |
| Returns new array | No, returns void | No, returns void |
| Primitive arrays | Yes | Yes |
| Object natural order and Comparator | Yes | Yes |
| Object sort is stable | Yes | Yes |
| Parallelizes sorting | Not the API's goal | Can split work across multiple workers |
| Small array case | Usually low overhead | May use sequential sort instead of splitting |
| Temporary memory | Depends on algorithm/array type | Parallel merge may need extra working space |

**Arrays.parallelSort does not promise to be faster than Arrays.sort.** Splitting/merging, allocating workspace, common pool contention, and CPU scheduling can produce the opposite result on small arrays or heavily loaded systems.

The `Arrays` documentation describes **parallel sort-merge**: splitting the array into subarrays, sorting each subarray with an appropriate method when small enough, and then merging. Parallel tasks use the **ForkJoin common pool**. Do not rely on a fixed internal threshold for correctness design, as implementation details can change across JDK versions.

## 15. Source Array vs. Stream.sorted Are Different Models

When you want to directly mutate an existing array:

~~~java
int[] a = {3, 1, 2};
Arrays.parallelSort(a);
// a = [1, 2, 3]
~~~

When you want a new result from a pipeline:

~~~java
int[] a = {3, 1, 2};

int[] sorted = Arrays.stream(a)
        .sorted()
        .toArray();

// a = [3, 1, 2]
// sorted = [1, 2, 3]
~~~

In the Stream example, **Arrays.stream(int[])** returns an `IntStream`, **sorted()** is an intermediate operation, and **toArray()** materializes a new array. Do not confuse **Arrays.parallelSort(a)** with **Arrays.stream(a).parallel().sorted().toArray()**: the second returns a new result, while the first mutates the array.

With objects:

~~~java
String[] words = {"pear", "apple", "banana"};

String[] sorted = Arrays.stream(words)
        .sorted()
        .toArray(String[]::new);
~~~

Object `Stream` has a **sorted(Comparator)** overload. **List.sort** is a `List` mutator, not an array method.

If you only need to sort a range while preserving the source, **Arrays.copyOfRange** followed by **parallelSort** is clearer than constructing a complex pipeline.

## 16. Performance and the ForkJoin Common Pool

Parallelization is not free. `ParallelSort` may partition into multiple segments, run work on ForkJoin workers, and merge results. The API documentation describes using the **ForkJoin common pool** for parallel tasks and falling back to sequential sorting for small data.

Governing factors:

1. **Array size** — too small does not provide enough work to overcome coordination overhead.
2. **Available cores/CPU** — low-core machines, CPU-throttled environments, or heavily loaded systems may not benefit.
3. **Data distribution** — nearly sorted, reversed, many duplicates, or random data behave differently in performance.
4. **Comparator cost** — multiple fields or complex processing make comparisons more expensive.
5. **Temporary memory/GC** — parallel algorithms may need merge buffers; object arrays with many references have their own costs.
6. **Common pool contention** — other default async Parallel Stream or `CompletableFuture` tasks may share the same workers.

**Do not make HTTP calls, JDBC queries, sleep, or hold long locks inside a Comparator.** That is not scalable sorting: the comparator can be called very many times and risks tying up common pool workers. If external data is required as sort keys, fetch and prepare the keys **beforehand** and sort with a pure comparator.

**Arrays.parallelSort is a synchronous call from the caller's perspective**: the method returns when sorting finishes (or throws an exception), even though parallel tasks run internally. It does not return a `Future` and does not automatically become a non-blocking API.

### Measure to decide

Use representative data and create equivalent copies for both tests:

- Run `Arrays.sort` on one copy and `Arrays.parallelSort` on the other copy.
- Do not benchmark by running the second sort on an array already sorted by the first.
- Warm up the JVM and repeat across multiple iterations; observe GC, CPU, memory, and latency.
- Use JMH or a reliable benchmark tool when performance is a critical requirement.
- Ensure the result has the correct order and is a permutation of the source data.

**Do not declare a fixed number N** at which `parallelSort` always wins: the actual threshold varies by machine, JDK, comparator, and data.

## 17. Concurrency Safety and Array Ownership

`Arrays.parallelSort` mutates **an array object that may be shared across multiple references**. Do not let another thread concurrently modify the array while sorting is in progress; do not let readers consume data currently being permuted without proper coordination.

For object arrays, also ensure **the state used for comparison is not mutated** during the sort. If a `Student`'s score is mutable and another thread modifies `score` continuously, even a properly written comparator can observe inconsistent data.

Practical options:

- **Exclusive ownership:** the processing module owns the array and has exclusive rights to mutate it throughout the sort.
- **Snapshot:** clone/copy the array, sort it, and publish the completed copy.
- **Immutable element data:** records/immutable DTOs prevent the comparator from seeing unexpected value changes.
- **Appropriate synchronization:** if a structure is shared across threads and needs updates, design explicit handoff points instead of letting reads and sorts happen concurrently unchecked.

Sorting a cloned array is still only a **shallow copy** of the element objects; it does not replace the need for immutable data if values inside the objects can also be modified.

## 18. Correctness Testing Checklist

A useful test suite should include:

| Test data | Expectation |
| --- | --- |
| Empty array | Handled cleanly, result remains empty |
| Single-element array | Unchanged |
| Already-sorted array | Remains in correct order |
| Reversed array | Becomes ascending or matches comparator |
| Many duplicate values | No elements lost; for objects, stable when `compare == 0` |
| `int`/`long` extreme values | Comparator does not overflow, result correct |
| `double` `NaN`, `-0.0`, `+0.0` | Special ordering rules respected |
| `null` in `object[]` | Validation policy or comparator handles `null` |
| Range `[1,5)` | Elements outside the segment remain unchanged |
| Invalid indices | Correct exception type thrown |
| Cloned object array | Positions in the source array are not permuted |
| Multi-key comparator | Tie-breakers work as required |

For large datasets, you can verify **sortedness** according to the comparator and the **permutation** property alongside a small test suite with a trusted oracle; do not just inspect a few elements at the start or end. For stable object sorting, record the initial order of elements with equal keys.

## 19. Practice Exercises with Solutions

### Exercise 1 — Sort primitives ascending while preserving the original

~~~java
int[] source = {7, 2, 9};
int[] result = source.clone();

Arrays.parallelSort(result);

// source = [7, 2, 9]
// result = [2, 7, 9]
~~~

Explanation: sorting only modifies `result`. **Clone** creates a new array before calling.

### Exercise 2 — Sort objects by descending score

~~~java
Arrays.parallelSort(
        students,
        Comparator.comparingInt(Student::score).reversed());
~~~

Explanation: choose the object overload with a comparator. Students with equal scores keep their initial relative order thanks to stable sort. If tied scores should be ordered by ascending `id`, add `.thenComparing(Student::id)`.

### Exercise 3 — Exclusive index range

~~~java
int[] a = {5, 9, 1, 3, 8};
Arrays.parallelSort(a, 1, 4);
// [5, 1, 3, 9, 8]
~~~

Indices 1, 2, and 3 are sorted; indices 0 and 4 remain unchanged.

### Exercise 4 — Sort int[] descending using a Comparator?

There is no **parallelSort(int[], Comparator)** overload. You can sort ascending and reverse the array, or use **Integer[]** if a comparator is genuinely needed and the wrapper overhead is acceptable.

### Exercise 5 — Handling a null element in String[]

~~~java
String[] names = {"B", null, "A"};

Arrays.parallelSort(
        names, Comparator.nullsLast(Comparator.naturalOrder()));

// [A, B, null]
~~~

Choose a comparator so `null` has an explicit position; if `null` is invalid data, validate instead of masking the error.

### Exercise 6 — What does stable mean when two objects have the same score?

The comparator by score returns 0 when scores are equal. With stable object sorting, those objects preserve their relative order from the original array; stability does not automatically prioritize `id` if `id` is not part of the comparator.

### Exercise 7 — Does parallelSort always use multiple threads?

No. Small arrays may use a sequential sorting method. When parallel tasks must be created, the implementation uses the common pool; performance is affected by size, data, and load.

### Exercise 8 — If the comparator throws an exception, is the array guaranteed to remain intact?

No. This is a mutator, not a transaction with rollback. When the source must be preserved, clone/copy and sort the copy before publishing it.

## 20. Summary and Applicable Documentation

1. **Arrays.parallelSort (Java 8+)** remains a current API; it sorts primitive or object arrays in place and returns **void**.
2. Supported primitives are **byte, short, char, int, long, float, double**; `boolean[]` is not supported and there are no comparator overloads for primitives.
3. Objects support natural ordering via `Comparable` or a `Comparator`; **object parallelSort is guaranteed to be stable**.
4. Index ranges are **[fromIndex, toIndex)**; the upper bound is exclusive.
5. `float`/`double` have special ordering: **-0.0 comes before +0.0**, and **NaN comes last**.
6. To preserve the source array, clone/copy beforehand; cloning an object array is only a shallow copy.
7. **Arrays.parallelSort is not always faster than Arrays.sort**; parallel tasks use the common pool and may need temporary memory.
8. Comparators must be consistent, pure, thread-safe, and avoid subtraction that risks overflow.
9. Choose **Stream.sorted + toArray** when you need to produce a new result instead of mutating the existing array.
10. Verify correctness, sorted range, object stability, timing, and resource usage before optimizing.

### Official Documentation

- **Java SE 26 — java.util.Arrays**, `parallelSort` overloads, stable object sort, algorithm, common pool: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html
- **Java SE 26 — Comparator**, `comparingInt`, `reversed`, `thenComparing`, `nullsFirst`/`nullsLast`, and comparison contract: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html
- **Java SE 26 — ForkJoinPool**, common pool and parallel resources: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html
- **Java SE 26 — Stream/IntStream**, `sorted` and `toArray` when a new result array is needed: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html and https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html

**Version compatibility:** the standalone runnable code uses **record Student**, so it requires JDK 17+; **Arrays.parallelSort**, **Comparator.comparingInt**, and **Comparator.nullsLast** themselves have existed since Java 8 and still apply in current Java.
