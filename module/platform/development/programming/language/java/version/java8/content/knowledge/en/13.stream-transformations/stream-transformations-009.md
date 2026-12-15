# Ordering `filter`, `map`, and `sorted` by Meaning and Cost in Java Streams

In Java Streams, **the order of transformation operations is a correctness decision before it is a performance optimization decision**. There is no rule that says always put `filter → map → sorted` for every problem. Determine whether the filter condition applies to the original data or the transformed data, which value the sorting criterion is based on, and what order the output requires; only then reduce the number of elements or amount of work to process.

The principles below apply to the Stream API from Java 8 through modern Java; the examples use Java 8-compatible APIs and do not rely on deprecated behavior.

## 1. Roles and Costs of the Three Operations

| Operation | Meaning | Execution Characteristics | Typical Cost |
| --- | --- | --- | --- |
| `filter(Predicate<T>)` | Keeps elements satisfying the condition; does not change element type. | Intermediate, lazy, stateless. | Traverses up to `n` elements; roughly `O(n × predicate cost)`. |
| `map(Function<T,R>)` | Transforms each element from `T` to `R`, keeping the same element count if the pipeline runs to completion. | Intermediate, lazy, stateless. | Roughly `O(n × mapper cost)`; may allocate new objects. |
| `sorted()` / `sorted(comparator)` | Sorts by natural order or `Comparator`. | Intermediate, lazy, but **stateful**: needs to see input elements before emitting sorted results. | For `k` elements reaching the sort step: typically `O(k log k)` time, `O(k)` buffer memory; also depends on comparator and implementation. |

`n` is the number of elements entering the pipeline, and `k` is the number of elements remaining before `sorted`. The complexities above are design estimates, **not guarantees about a specific algorithm in the Java API**. The final step, such as `collect`, also has a cost for storing results.

A pipeline has the form:

~~~text
data source → filter/map/sorted (0 or more steps) → terminal operation
~~~

Intermediate steps **do not run** when merely declared. When a terminal operation such as `collect`, `count`, or `forEach` is invoked, the Stream is consumed. For a chain of stateless steps, Java typically processes each element through all steps rather than creating an intermediate list at every step. `sorted` introduces a barrier that must buffer data to sort it. Once consumed, a Stream cannot be reused; to run another pipeline, create a new stream from the source.

## 2. Choosing Order Based on Meaning

### Case A — Filter Condition Belongs to Original Data: `filter` Before `map`

Example requirement: "Take only even numbers, convert them to their absolute values, then sort in ascending order."

~~~java
List<Integer> result = numbers.stream()
    .filter(n -> n % 2 == 0)  // condition on original numbers
    .map(Math::abs)           // only transform remaining numbers
    .sorted()
    .collect(Collectors.toList());
~~~

Placing `filter` early avoids running `map` on discarded elements. This also reads accurately according to the requirement: **filter even numbers from the input data**, then transform them. If the mapper is expensive or allocates objects, the savings are even more significant.

### Case B — Filter Condition Belongs to Transformed Values: `map` Before `filter`

Example requirement: "Normalize strings with `trim()`, then drop empty names and sort."

~~~java
List<String> names = rawNames.stream()
    .map(String::trim)
    .filter(name -> !name.isEmpty())
    .sorted()
    .collect(Collectors.toList());
~~~

If empty strings were filtered **before** normalization, a whitespace-only string (`"   "`) would pass the `isEmpty()` check and become an empty string after `trim()`. Thus, the two orderings produce different results. In Java 11+, you can choose `String::strip` when Unicode whitespace handling is needed; `trim()` remains a valid and meaningful API in Java 8-compatible examples.

### Case C — Sort by Original Data or Transformed Data?

~~~java
// Sort original numbers then take absolute value:
numbers.stream().sorted().map(Math::abs)

// Take absolute value then sort by absolute value:
numbers.stream().map(Math::abs).sorted()
~~~

The two pipelines can produce **different result orders**. Do not move `map` past `sorted` just to optimize. For transformations that do not preserve order (such as `abs`, unit conversions with rounding, or taking string lengths), the position of `sorted` determines "what criterion we are sorting by."

For business objects, `sorted(Comparator.comparingInt(...))` expresses the criterion more clearly. If you want to sort by a property of the original object, you can filter and sort the objects before extracting a field; if you want to sort by the value produced by `map`, you must place the sort after that transformation. Always check the element type at the point where `sorted` is called.

### Case D — `filter` and `sorted`

When the predicate depends only on each individual element, neither the comparator nor the predicate has side effects, and the final requirement is to sort **the retained elements by the same comparator**, you should generally prefer:

~~~java
stream.filter(predicate).sorted(comparator)
~~~

instead of:

~~~java
stream.sorted(comparator).filter(predicate)
~~~

Filtering early makes `k` smaller before the sort step. For example, out of 100,000 elements, if only 2,000 are valid, sorting 2,000 elements is typically cheaper than sorting 100,000 elements. However, when `limit`/`skip` is involved, when order dependencies exist, when the comparator treats values differently, or when functions have side effects, **do not swap them arbitrarily** without proving the results are equivalent.

## 3. Complete Example: Same Data, Different Order, Different Results

Save the following code to `StreamOrderExample.java`:

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

public class StreamOrderExample {
    public static void main(String[] args) {
        List<String> rawNames =
                Arrays.asList("  Nga  ", " ", "Lan", "Nam", "  An ");

        List<String> cleaned = rawNames.stream()
                .map(String::trim)
                .filter(name -> !name.isEmpty())
                .sorted()
                .collect(Collectors.toList());
        System.out.println("cleaned = " + cleaned);

        List<Integer> numbers = Arrays.asList(-10, 2, -3, 4, 7, -2);

        List<Integer> evenAbs = numbers.stream()
                .filter(n -> n % 2 == 0)
                .map(Math::abs)
                .sorted()
                .collect(Collectors.toList());
        System.out.println("evenAbs = " + evenAbs);

        List<Integer> sortThenAbs = numbers.stream()
                .sorted()
                .map(Math::abs)
                .collect(Collectors.toList());
        List<Integer> absThenSort = numbers.stream()
                .map(Math::abs)
                .sorted()
                .collect(Collectors.toList());
        System.out.println("sortThenAbs = " + sortThenAbs);
        System.out.println("absThenSort = " + absThenSort);

        List<Integer> greatest3 = numbers.stream()
                .sorted(Comparator.reverseOrder())
                .limit(3)
                .collect(Collectors.toList());
        List<Integer> first3Sorted = numbers.stream()
                .limit(3)
                .sorted(Comparator.reverseOrder())
                .collect(Collectors.toList());
        System.out.println("greatest3 = " + greatest3);
        System.out.println("first3Sorted = " + first3Sorted);
    }
}
~~~

Compile and run with JDK 17+ (the code also works with Java 8):

~~~bash
javac -encoding UTF-8 StreamOrderExample.java
java StreamOrderExample
~~~

Exact output:

~~~text
cleaned = [An, Lan, Nam, Nga]
evenAbs = [2, 2, 4, 10]
sortThenAbs = [10, 3, 2, 2, 4, 7]
absThenSort = [2, 2, 3, 4, 7, 10]
greatest3 = [7, 4, 2]
first3Sorted = [2, -3, -10]
~~~

Explanation:

- `cleaned` needs normalization before checking whether a name is "empty."
- `evenAbs` transforms only the even numbers from the original data and sorts the results afterward.
- `sortThenAbs` keeps the order based on the **original numbers**, whereas `absThenSort` sorts by **absolute value**.
- `greatest3` takes the three largest values across the entire input (for this dataset). `first3Sorted` only takes the **first three elements in encounter order**, and then sorts those three elements. Swapping `sorted` and `limit` changes the problem entirely.

## 4. Cost Considerations When Building a Pipeline

**Prefer reducing the element count before expensive work when semantically valid.** A cheap predicate that can eliminate many elements should generally come before a heavy mapper or a sort. If there are multiple independent filters, you can consider the selectivity and cost of each predicate; however, do not reorder them if a condition depends on the previous step's result, could throw different exceptions, or if business requirements mandate a specific order.

**Only sort when order is needed.** `filter` and `map` normally do not need to buffer all elements; `sorted` does. If you only need a sum, count, or existence check, you usually do not need `sorted` before `sum`, `count`, or `anyMatch`. Do not add a sort just to make intermediate results "look nice" when no ordering is required.

**Do not confuse "top K" with a cheap sort.** `sorted(comparator).limit(k)` accurately expresses taking the top K elements **after sorting**; typical implementations still need to process the data to sort it. For very large datasets and small K, a priority-queue algorithm of size K can reduce cost to roughly `O(n log K)` time and `O(K)` memory, though that is a different algorithmic design that requires proving equivalence and benchmarking. `limit(k).sorted()` is not equivalent because it only sorts the prefix of the first K input elements.

**Watch Comparator cost.** With `sorted(Comparator.comparingInt(Item::getScore))`, the comparator may be invoked many times. Avoid complex computations, I/O queries, or state mutations inside the comparator. If the sort key is expensive to compute, you can compute it once into a structure holding the element and key, then sort that structure. Write comparators conforming to the comparison contract; do not use subtraction `a - b` to compare integers because of overflow risk: use `Integer.compare(a, b)` or `Comparator.comparingInt(...)`.

**Control memory and finiteness.** Sorting huge element sets puts pressure on memory; on infinite streams, requesting a full sort before emitting results cannot complete. Ensure the source is bounded or limit the data **with the right semantics** before sorting.

**Do not switch to a parallel stream automatically.** `sorted` is a stateful step that introduces significant synchronization/buffering in parallel pipelines; small sources, lightweight mappers, or expensive comparators can make `parallelStream()` slower. Only apply it after measuring on representative data; optimize by numbers, not by lines of code.

## 5. Common Mistakes and How to Avoid Them

1. **Placing `filter` before creating the field needed for filtering.** Ask whether the predicate speaks about the original element or the post-`map` element; for normalization, type conversion, or computed scores, the answer may be "`map` first."
2. **Arbitrarily moving `sorted` past `map`.** Only valid when you can prove the criterion and result order do not change. The `Math::abs` example demonstrates the opposite.
3. **Assuming `sorted` has the same memory profile as `filter`/`map`.** `sorted` is stateful and may buffer all data; the most significant cost often lies here.
4. **Swapping `sorted` with `limit`/`skip` without reviewing requirements.** "Take the K largest" differs from "take the first K and then sort them." A `List` source has encounter order; many sources like `HashSet` have no guaranteed traversal order.
5. **Assuming `sorted` output makes `forEach` always print in order.** Especially with parallel streams, `forEach` does not guarantee order; if observable order is needed, use `forEachOrdered` or collect results into an ordered list.
6. **Using `sorted()` on a type without natural ordering, or a comparator that does not handle null.** Elements must be comparable via `Comparable` or require an appropriate `Comparator`; for nulls, consider `Comparator.nullsFirst`/`nullsLast` according to business rules.
7. **Relying on side effects inside `filter`, `map`, comparator, or `peek`.** Streams may optimize away some calls or run across different threads; processing functions should be non-interfering and stateless, never modifying the traversed source.
8. **Confusing the two list-collecting APIs.** `collect(Collectors.toList())` is Java 8-compatible but does not guarantee the returned list is modifiable; `Stream.toList()` (Java 16+) returns an unmodifiable list. Choose according to environment and output contract rather than substituting mechanically.

## 6. Practical Checklist for Choosing Order

1. Clearly write down the **selection condition** (on original data or after transformation), **value to produce**, **sort key**, and whether encounter order must be preserved.
2. Trace the data flow by element type: `Stream<T>` → (filter `T`) → `Stream<T>` → (map to `R`) → `Stream<R>` → (sort by `R`).
3. Only move `filter` before mapper/sort if the predicate remains valid on the type and values at the new position.
4. Only move `sorted` before/after `map` if the sorting criterion remains valid; inspect cases involving `limit`, `skip`, and equal values separately.
5. Estimate the number of elements entering each step, the cost of predicate/mapper/comparator, and memory needs; omit `sorted` if the terminal does not need order.
6. Test with boundary data: empty lists, duplicate keys, negative numbers, nulls (if permitted), sources without encounter order, and very large counts. When performance matters, benchmark on real data.

**Key rule to remember:** Place operations according to **the semantics of the data and output**; when multiple orderings are equivalent, prefer filtering early before expensive transformations or sorting. `sorted` is the step requiring the most attention for cost and memory.

## Official Reference Documentation

- [Java Stream API — `filter`, `map`, `sorted`, `limit`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Java `java.util.stream` — pipeline, laziness, stateless/stateful, ordering, side effects](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html)
