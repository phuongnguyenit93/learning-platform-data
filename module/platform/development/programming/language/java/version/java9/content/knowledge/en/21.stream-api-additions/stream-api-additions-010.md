# Verifying Results for Empty, Infinite, or Unordered Sources

## Objective

After this lesson, you will be able to:

- Predict the results of terminal operations when a Stream has no elements.
- Identify which operations can terminate early on an infinite source and the conditions under which they actually finish.
- Explain why a pipeline on an infinite source may run forever even when the operation looks simple.
- Distinguish encounter order from actual execution order when processing in parallel or calling `unordered()`.
- Write tests based on Stream API guarantees rather than assuming an unspecified outcome.

## 1. Three Kinds of Sources to Verify

The result of a Stream depends on its source data, encounter order, and how the pipeline is executed. When testing, distinguish three cases:

1. **Empty source:** no elements are emitted. For example, `Stream.empty()` or an empty collection.
2. **Infinite source:** can keep emitting elements without a natural end point. For example, `Stream.iterate(...)` or `Stream.generate(...)`.
3. **Unordered source:** the Stream does not guarantee an encounter order. This can come from an inherently unordered source such as certain collections, or from calling `unordered()` on the pipeline.

These three properties are independent. An infinite source can have an encounter order, such as `Stream.iterate`; another infinite source can lack an encounter order, such as `Stream.generate`. An empty Stream can originate from either an ordered or an unordered pipeline.

## 2. Results When the Stream Is Empty

An empty Stream does not invoke the `forEach` action and has no elements to find, compare, or combine. Terminal operations still return valid results according to the API contract.

| Operation | Result on empty Stream | Reason |
|---|---|---|
| `count()` | `0` | No elements |
| `findFirst()` | `Optional.empty()` | No first element |
| `findAny()` | `Optional.empty()` | No element to choose |
| `min(...)`, `max(...)` | `Optional.empty()` | No extreme value |
| `reduce(BinaryOperator)` | `Optional.empty()` | No input elements to combine |
| `reduce(identity, accumulator)` | Returns `identity` | No accumulation steps |
| `anyMatch(predicate)` | `false` | No element satisfies the condition |
| `allMatch(predicate)` | `true` | No element violates the condition |
| `noneMatch(predicate)` | `true` | No element satisfies the condition |
| `forEach(action)` | Does not invoke action | No elements |
| `collect(toList())` | Empty List | Collector receives no elements |

### 2.1. Why Do allMatch and noneMatch Return true?

This is a logical rule commonly called *vacuous truth* (trivially true when there is no counterexample):

- `allMatch(p)` is false only if at least one element is found that makes `p` false. An empty Stream has no counterexample, so the result is `true`.
- `noneMatch(p)` is false only if an element is found that makes `p` true. An empty Stream has no such element, so the result is `true`.
- `anyMatch(p)` requires at least one element making `p` true. An empty Stream cannot supply such an element, so the result is `false`.

Do not replace these results with the intuition that "with no data, everything is false". Apply the exact logical meaning of each operation.

### 2.2. reduce With and Without Identity

The two overloads have different semantics:

~~~java
Optional<Integer> noIdentity =
        Stream.<Integer>empty().reduce(Integer::sum);

int withIdentity =
        Stream.<Integer>empty().reduce(42, Integer::sum);
~~~

The results are `Optional.empty()` and `42`. The overload with an identity always has an initial value to return; the overload without an identity must represent the absence of elements using `Optional`.

The identity must genuinely be the neutral element of the accumulator. For example, `0` is the identity for integer addition, while `1` is the identity for multiplication. Choosing a wrong identity produces incorrect results even on non-empty Streams.

## 3. Infinite Sources and Short-Circuiting

An infinite Stream has no natural end point. A pipeline can only return a result if there is an operation capable of stopping without reading the entire source, or an intermediate operation limiting the number of requested elements.

Common sources:

~~~java
Stream<Integer> increasing =
        Stream.iterate(1, n -> n + 1);

Stream<Integer> repeated =
        Stream.generate(() -> 7);
~~~

`iterate(seed, next)` emits a sequence with encounter order: 1, 2, 3, ... In the example above, `generate` emits values of 7 and is specified as unordered.

### 3.1. Operations That Can Terminate Early

Several terminal operations are short-circuiting:

- `anyMatch` can stop as soon as an element matching the predicate is found.
- `allMatch` can stop as soon as an element failing the predicate is found.
- `noneMatch` can stop as soon as an element matching the predicate is found.
- `findFirst` and `findAny` can stop once a single element is found.
- `limit(n)` limits the number of elements passing to the rest of the pipeline.

For example, an infinitely increasing source can still locate element 100:

~~~java
int value = Stream.iterate(1, n -> n + 1)
        .filter(n -> n == 100)
        .findFirst()
        .orElseThrow();
~~~

Once 100 is found, `findFirst` can finish without reading the rest of the source.

Similarly, `anyMatch(n -> n == 1000)` on this source can return `true`; `allMatch(n -> n < 1000)` can return `false` when 1000 is encountered.

### 3.2. Short-Circuiting Does Not Always Mean Termination

A short-circuiting operation can only stop when the stopping condition actually occurs. If no element triggers that condition, the pipeline may run forever:

~~~java
// Infinite source has no negative numbers.
// findFirst can never find a result.
Stream.iterate(1, n -> n + 1)
        .filter(n -> n < 0)
        .findFirst();

// No element equals -1.
// anyMatch can never return false.
Stream.iterate(1, n -> n + 1)
        .anyMatch(n -> n == -1);

// Every element is positive, but allMatch must wait
// for a counterexample or the end of the source.
Stream.iterate(1, n -> n + 1)
        .allMatch(n -> n > 0);
~~~

The three snippets above are illustrative examples that should not be run directly in a test suite because they have no termination guarantee. `noneMatch(n -> n < 0)` on the same source also cannot confirm a `true` result by reading finitely many elements.

### 3.3. Bounding the Source Before Using a Terminal Operation

With infinite sources, build a clearly bounded pipeline if the goal is to obtain a finite sample:

~~~java
List<Integer> firstFive = Stream.iterate(1, n -> n + 1)
        .limit(5)
        .collect(Collectors.toList());

List<Integer> repeatedValues = Stream.generate(() -> 7)
        .limit(3)
        .collect(Collectors.toList());
~~~

The two results are `[1, 2, 3, 4, 5]` and `[7, 7, 7]`, respectively.

The placement of `limit` changes the meaning:

~~~java
// Take the first 5 elements, then sort those 5 elements.
Stream.iterate(1, n -> n + 1)
        .limit(5)
        .sorted();

// Sort the entire infinite source before taking 5 elements:
// cannot complete.
Stream.iterate(1, n -> n + 1)
        .sorted()
        .limit(5);
~~~

`sorted` must observe the entire input to establish a global ordering. Therefore, `sorted().limit(5)` cannot produce the first five elements from a general infinite source. Placing `limit` before `sorted` yields a finite pipeline, though the result is only the first five elements sorted, not the five smallest elements of the whole source.

Terminal operations that need to consume the entire source—such as `count`, `forEach`, `toArray`, `collect`, `reduce`, `min`, and `max`—generally cannot finish on an infinite source. Do not use them with an infinite source without a finite bound upstream.

## 4. Encounter Order and Unordered Streams

**Encounter order** is the order in which a Stream defines elements as appearing from the source. Some sources have a clear order, such as List; some sources like HashSet do not guarantee a stable traversal order.

Calling `unordered()` asks the pipeline to drop the encounter-order constraint if present. This method:

- Does not shuffle elements with a random algorithm.
- Does not sort elements.
- Does not change element values.
- Allows the implementation to choose processing strategies that do not need to preserve order, which is especially helpful in some parallel pipelines.

After dropping encounter order, code must not rely on specific element positions in the result.

### 4.1. findFirst and findAny

- `findFirst()` returns the first element in encounter order if the Stream is ordered.
- If the Stream has no encounter order, `findFirst()` may return any element.
- `findAny()` is designed to return an arbitrary element; even on an ordered Stream, do not assume it always returns the first element.

In parallel processing, `findFirst` may need to coordinate multiple branches to guarantee the first element in encounter order. If business logic only requires any matching element, `findAny` gives the implementation more freedom.

### 4.2. forEach and forEachOrdered

~~~java
List<Integer> values = List.of(1, 2, 3, 4, 5);

values.parallelStream().forEach(System.out::println);
~~~

`forEach` does not guarantee the order in which the action is invoked on a parallel Stream. If the action must run in encounter order, use:

~~~java
values.parallelStream().forEachOrdered(System.out::println);
~~~

`forEachOrdered` guarantees encounter order when the source is ordered. If `unordered()` was called earlier, there is no longer an encounter order to restore.

### 4.3. limit, skip, and distinct on Unordered Streams

On an ordered Stream, `limit(3)` selects the first three elements in encounter order. On an unordered Stream, `limit(3)` only needs to select some subset of three eligible elements; there is no guarantee which specific three elements are chosen.

Similarly, `skip(n)` on an unordered stream does not mean "skip the exact first n elements" in any stable order. `distinct()` still eliminates duplicates by `equals`, but the order of remaining elements is not guaranteed if the pipeline is unordered.

In a parallel pipeline, if order does not matter, dropping the constraint with `unordered()` before `limit`, `skip`, or `distinct` can help the implementation reduce coordination work. Do this only when any eligible result satisfies business requirements.

## 5. Testing According to API Guarantees

A reliable test checks what the API guarantees, not incidental implementation details observed by chance.

### For Empty Sources

- Check `count == 0`.
- Check `findFirst` and `findAny` are empty.
- Check `anyMatch == false`, `allMatch == true`, `noneMatch == true`.
- Check reduce without identity returns empty and reduce with identity returns identity.
- Check that the `forEach` action is not invoked.

### For Infinite Sources

- Bound the source in tests using `limit` when checking a prefix.
- Pick predicates guaranteed to reach a short-circuit condition in a finite number of steps.
- Do not run full-consumption terminal operations on an infinite source.
- Do not assume a short-circuit operation will terminate if the stopping condition never happens.
- Set timeouts on tests checking hang risks; better yet, design tests to be finite from the outset.

### For Unordered or Parallel Sources

- Do not compare a result list against a fixed order if the API does not guarantee order.
- Assert size, value sets, or invariant relationships rather than specific positions.
- For `findAny`, assert that the Optional has a value and that the value falls within the valid domain.
- Only use `forEachOrdered` when encounter order is meaningful.
- Do not rely on `forEach` log print order in a parallel stream.

## 6. Complete Runnable Example

Create file **StreamEdgeCasesDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamEdgeCasesDemo {

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        // 1. Empty source.
        Stream<Integer> empty = Stream.empty();

        require(empty.count() == 0, "empty count");
        require(Stream.<Integer>empty().findFirst().isEmpty(),
                "empty findFirst");
        require(Stream.<Integer>empty().findAny().isEmpty(),
                "empty findAny");
        require(!Stream.<Integer>empty().anyMatch(n -> n > 0),
                "empty anyMatch");
        require(Stream.<Integer>empty().allMatch(n -> n > 0),
                "empty allMatch");
        require(Stream.<Integer>empty().noneMatch(n -> n > 0),
                "empty noneMatch");
        require(Stream.<Integer>empty().reduce(Integer::sum).isEmpty(),
                "empty reduce without identity");
        require(Stream.<Integer>empty().reduce(42, Integer::sum) == 42,
                "empty reduce with identity");

        List<Integer> emptyList = Stream.<Integer>empty()
                .collect(Collectors.toList());
        require(emptyList.isEmpty(), "empty collector");

        // 2. Infinitely increasing source, but predicate hits a finite condition.
        int firstHundred = Stream.iterate(1, n -> n + 1)
                .filter(n -> n == 100)
                .findFirst()
                .orElseThrow();
        require(firstHundred == 100, "infinite findFirst");

        boolean foundThousand = Stream.iterate(1, n -> n + 1)
                .anyMatch(n -> n == 1000);
        require(foundThousand, "infinite anyMatch");

        boolean allBelowThousand = Stream.iterate(1, n -> n + 1)
                .allMatch(n -> n < 1000);
        require(!allBelowThousand, "infinite allMatch stops at counterexample");

        List<Integer> prefix = Stream.iterate(1, n -> n + 1)
                .limit(5)
                .collect(Collectors.toList());
        require(prefix.equals(List.of(1, 2, 3, 4, 5)),
                "bounded infinite prefix");

        List<Integer> generated = Stream.generate(() -> 7)
                .limit(3)
                .collect(Collectors.toList());
        require(generated.equals(List.of(7, 7, 7)),
                "bounded generated stream");

        // 3. Stream with encounter order processed in parallel.
        List<Integer> values = List.of(1, 2, 3, 4, 5);

        Optional<Integer> first = values.parallelStream().findFirst();
        require(first.orElseThrow() == 1, "ordered findFirst");

        List<Integer> orderedTraversal = new ArrayList<>();
        values.parallelStream().forEachOrdered(orderedTraversal::add);
        require(orderedTraversal.equals(values), "forEachOrdered");

        // 4. Drop encounter order: check only remaining guarantees.
        Optional<Integer> arbitrary =
                values.parallelStream().unordered().findAny();
        require(arbitrary.isPresent() && values.contains(arbitrary.get()),
                "unordered findAny must belong to source");

        List<Integer> arbitraryThree = values.parallelStream()
                .unordered()
                .limit(3)
                .collect(Collectors.toList());
        require(arbitraryThree.size() == 3,
                "unordered limit size");
        require(values.containsAll(arbitraryThree),
                "unordered limit members");

        System.out.println(
                "empty: count=0, any=false, all=true, none=true");
        System.out.println(
                "empty: reduce=empty, identityReduce=42, collected=[]");
        System.out.println(
                "infinite: firstMatch=100, anyMatch(1000)=true, prefix="
                        + prefix);
        System.out.println(
                "unordered: findAnyPresent=true, limitSize="
                        + arbitraryThree.size()
                        + ", orderedTraversal=" + orderedTraversal);
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 -Xlint:all -d out StreamEdgeCasesDemo.java
java -cp out StreamEdgeCasesDemo
~~~

Exact output:

~~~text
empty: count=0, any=false, all=true, none=true
empty: reduce=empty, identityReduce=42, collected=[]
infinite: firstMatch=100, anyMatch(1000)=true, prefix=[1, 2, 3, 4, 5]
unordered: findAnyPresent=true, limitSize=3, orderedTraversal=[1, 2, 3, 4, 5]
~~~

The specific value chosen by `findAny` is not printed; the test only verifies that it holds a value belonging to the source. The three elements chosen by unordered `limit(3)` can also vary between runs. The test checks exact size and membership instead of fixing an order.

## 7. Common Mistakes

### Assuming allMatch on an infinite source always returns true if seen elements match

You cannot infer the behavior of an entire infinite source from a finite prefix. If there is no counterexample and the source does not terminate, the operation cannot confirm a result.

### Calling sorted before limit on an infinite source

`sorted` requires global data. Clearly decide whether you mean sorting the entire source or only sorting a finite prefix.

### Assuming findAny is always the same as findFirst

`findAny` does not guarantee the first element. Under parallel processing, the result can depend on which branch finds an element first.

### Asserting the order of an unordered stream

After `unordered()`, a specific order is no longer part of the contract. Tests should assert element sets, sizes, or predicates of the result.

### Thinking unordered() shuffles data

This method only removes the encounter-order constraint. It is not a shuffle operation and does not guarantee randomized results.

### Running full-consumption terminal operations on an infinite source

`count`, `collect`, `reduce`, `forEach`, `min`, `max`, or `sorted` may never finish. Bound the source or use a reachable short-circuit condition.

### Using a Stream multiple times

A Stream can be consumed only once. To test multiple operations, create a new Stream from the source or use a supplier providing fresh Streams; never reuse a closed instance.

## 8. Checklist

- [ ] Identified whether the source is empty, finite, or infinite.
- [ ] Checked empty rules accurately for match, find, reduce, and collect.
- [ ] Identified whether the operation short-circuits or consumes the entire source.
- [ ] Predicate on an infinite source has a stopping condition reachable in finitely many steps.
- [ ] Placed `limit` in the right position and understood the pipeline semantics.
- [ ] Identified whether the Stream has an encounter order.
- [ ] Did not assume ordering for `findAny`, `forEach`, or unordered `limit`.
- [ ] Unordered/parallel tests verify membership and invariants instead of an incidental order.
- [ ] Each Stream instance is consumed only once.
