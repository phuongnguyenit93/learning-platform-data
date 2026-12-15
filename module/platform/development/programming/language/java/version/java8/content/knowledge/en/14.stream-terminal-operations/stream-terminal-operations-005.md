# Stream.findFirst(), Stream.findAny(), and Potentially Absent Results

**Topic:** Java 8 → Stream Termination. The two methods **findFirst()** and **findAny()** were introduced in Java 8 and remain in use in modern Java. The standalone examples below use Java 17+ to take advantage of current syntax and utilities.

## 1. Learning Outcomes

After this lesson, you can:
- Distinguish the **first element in encounter order** from **an arbitrary element**.
- Accurately predict results for ordered streams, unordered streams, empty streams, and parallel streams.
- Handle **Optional<T>** when no element is found, without relying on null values or unchecked **get()** calls.
- Choose the search method that fits business requirements, determinism, and processing cost.

## 2. Finding One Element Is a Stream Terminal Operation

A typical pipeline looks like:

~~~java
Optional<String> result = names.stream()
        .filter(name -> name.startsWith("B"))
        .findFirst();
~~~

**stream()** creates a stream from the source; **filter(...)** retains matching elements; **findFirst()** is a **terminal operation**: it triggers pipeline processing and returns the result. **findAny()** is also a terminal operation. Both have the general signatures:

~~~java
Optional<T> findFirst();
Optional<T> findAny();
~~~

These are **short-circuiting** operations: they can terminate before traversing the entire source once a single qualifying element is found. However, short-circuiting does not guarantee only one element is processed, especially in parallel pipelines or pipelines containing intermediate operations that must process multiple elements (such as **sorted()**).

Once a Stream has executed a terminal operation, it is consumed: to search again, you must create a new Stream from the source. Do not call **findFirst()** and then **findAny()** on the same Stream instance.

## 3. Where Do findFirst() and findAny() Differ?

| Aspect | **findFirst()** | **findAny()** |
|---|---|---|
| Selected element | First element **in encounter order**, if the stream is ordered | Any element; no promise to be the first |
| Stream without encounter order | May select any element | May select any element |
| Parallel ordered stream | Must still preserve the first element in encounter order | Free to pick any available element from any worker branch |
| Determinism | Deterministic if source/pipeline order is deterministic | Specified as **nondeterministic**, even if the same result is often observed |
| Return type | **Optional<T>** | **Optional<T>** |
| No matching element | **Optional.empty()** | **Optional.empty()** |

**Encounter order** is the element order defined by the source and pipeline. For example, a stream from **List.of("An", "Bình", "Bảo")** preserves the list order. After filtering names starting with B, **findFirst()** returns "Bình". A stream from an unordered structure such as **HashSet** has no first order that business logic may rely on.

~~~java
List<String> names = List.of("An", "Bình", "Bảo");

String first = names.stream()
        .filter(name -> name.startsWith("B"))
        .findFirst()
        .orElse("Không thấy"); // "Bình", because List has an encounter order

Optional<String> any = names.parallelStream()
        .filter(name -> name.startsWith("B"))
        .findAny(); // may contain "Bình" or "Bảo"
~~~

**Do not conclude that findAny() always picks randomly, always picks the first element on sequential streams, or is guaranteed to be faster.** The specification merely permits it to return any matching element. When no specific element is required, this freedom *can* enable parallel execution optimizations; actual performance still depends on data, pipeline stages, and thread coordination overhead.

Calling **unordered()** can drop the encounter order constraint, though it **does not shuffle the data**. Once the constraint is dropped, even **findFirst()** no longer guarantees the original first element.

## 4. Complete Example, Runnable on Java 17+

Save the following content as **FindExamples.java**:

~~~java
import java.util.List;
import java.util.Optional;

public class FindExamples {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình", "Chi", "Bảo");

        Optional<String> firstB = names.stream()
                .filter(name -> name.startsWith("B"))
                .findFirst();
        System.out.println(firstB.orElse("Không tìm thấy"));

        Optional<String> missing = names.stream()
                .filter(name -> name.startsWith("Z"))
                .findAny();
        System.out.println(missing.isEmpty());
        System.out.println(missing.orElse("Chưa có kết quả"));

        Optional<String> anyB = names.parallelStream()
                .filter(name -> name.startsWith("B"))
                .findAny();
        System.out.println(anyB.isPresent());

        Optional<String> firstBParallel = names.parallelStream()
                .filter(name -> name.startsWith("B"))
                .findFirst();
        System.out.println(firstBParallel.orElse("Không tìm thấy"));
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac -encoding UTF-8 FindExamples.java
java FindExamples
~~~

**Exact stdout:**

~~~text
Bình
true
Chưa có kết quả
true
Bình
~~~

Explanation:
1. The source is a **List** with an encounter order; the first element matching B is "Bình".
2. No name starts with Z, so **findAny()** returns **Optional.empty()**; **isEmpty()** is **true** and **orElse(...)** uses the fallback value.
3. With parallel **findAny()**, the chosen name is not printed because it is unspecified; only **isPresent()** is printed, which is always **true** since two matching names exist and no errors occur.
4. Parallel **findFirst()** still returns "Bình" because the list is ordered.

**Version note:** **findFirst()**, **findAny()**, **Optional.isPresent()**, and **Optional.orElse()** exist since Java 8. **List.of(...)** appeared in Java 9; **Optional.isEmpty()** in Java 11. The example uses Java 17+ as stated and does not assume newer utilities exist on JDK 8.

## 5. Optional<T>: A Result That May or May Not Exist

When a non-null element is found, the result is an **Optional** holding the value. When no element remains after filtering, the result is **Optional.empty()**; the Optional object returned by the API itself **is never null**.

~~~text
Source stream → filter (if any) → findFirst/findAny
                                  ├─ Element found → Optional holding value
                                  └─ None found    → Optional.empty()
~~~

This explicitly represents the "not found" scenario through the type system, instead of assuming an element is always present.

### Common Ways to Handle Optional

| What do you need? | Usage | Behavior when Optional is empty |
|---|---|---|
| Check if a result exists | **isPresent()** | Returns **false** |
| Check if no result exists (Java 11+) | **isEmpty()** | Returns **true** |
| Execute when value exists | **ifPresent(consumer)** | Does not execute consumer |
| Handle both branches (Java 9+) | **ifPresentOrElse(consumer, runnable)** | Executes runnable |
| Get a fixed fallback value | **orElse(defaultValue)** | Returns defaultValue |
| Compute a fallback value lazily | **orElseGet(supplier)** | Calls supplier and returns its result |
| Require a value to exist | **orElseThrow(...)** | Throws exception |
| Transform value if present | **map(mapper)** | Keeps empty Optional |

The following are **illustrative snippets**, assuming a variable **result** of type **Optional<String>** has already been created:

~~~java
String displayName = result.orElse("Khách");

result.ifPresent(name -> System.out.println("Tìm thấy: " + name));

result.ifPresentOrElse(
        name -> System.out.println("Tìm thấy: " + name),
        () -> System.out.println("Không có kết quả")
);

String requiredName = result.orElseThrow(
        () -> new IllegalArgumentException("Không có tên phù hợp")
);

Optional<Integer> nameLength = result.map(String::length);
~~~

**orElse(...) vs. orElseGet(...):** The argument expression of **orElse(expensiveFallback())** is evaluated by Java before the method call, even if the Optional already contains a value. With **orElseGet(() -> expensiveFallback())**, the fallback supplier is invoked only when the Optional is empty. If the fallback requires a data query, expensive computation, or has side effects, prefer **orElseGet**.

**Do not call get() out of habit:** **Optional.get()** throws **NoSuchElementException** when empty. Use it only when presence has been proven; typically **orElse**, **orElseGet**, **ifPresent**, or **orElseThrow** with a business message makes intent clearer. The no-arg **orElseThrow()** also throws **NoSuchElementException** when empty.

**Do not convert Optional back to null by default:** Using **orElse(null)** can reintroduce null issues for the caller; prefer keeping Optional or choosing an explicit policy for missing data.

## 6. Choosing the Operation for Practical Scenarios

### Need the First Record by Priority Rules

"First" only carries business meaning when **an ordering rule is defined**. If the list is not already sorted by the right priority, define both the ordering and a tie-breaker before **findFirst()**.

Standalone Java 17+ example, save as **PriorityExample.java**:

~~~java
import java.util.Comparator;
import java.util.List;

public class PriorityExample {
    record Task(String id, int priority) {}

    public static void main(String[] args) {
        List<Task> tasks = List.of(
                new Task("T-3", 2),
                new Task("T-2", 3),
                new Task("T-1", 3)
        );

        Task chosen = tasks.stream()
                .filter(task -> task.priority() > 0)
                .sorted(Comparator.comparingInt(Task::priority)
                        .reversed()
                        .thenComparing(Task::id))
                .findFirst()
                .orElseThrow();

        System.out.println(chosen.id());
    }
}
~~~

~~~bash
javac -encoding UTF-8 PriorityExample.java
java PriorityExample
~~~

~~~text
T-1
~~~

Both tasks with priority 3 are further ordered by ascending **id**, making the outcome predictable. This pattern fits when you need to select **one specific object** by rank; note that **sorted()** may have to inspect the entire source, so it does not automatically yield early-exit savings across the whole pipeline. **record** used here is modern Java syntax (Java 16+), not a requirement of **findFirst()**.

### Just Need Any Matching Element, Order Doesn't Matter

Choose **findAny()** when any element meeting the condition is equally usable. For example:

~~~java
Optional<String> sample = names.parallelStream()
        .filter(name -> name.startsWith("B"))
        .findAny();
~~~

If you only need to answer **"does at least one element match?"**, using **anyMatch(...)** expresses the intent more directly:

~~~java
boolean hasNameStartingWithB =
        names.stream().anyMatch(name -> name.startsWith("B"));
~~~

**anyMatch(...)** returns a boolean and does not provide the matched element. **findAny()** returns an Optional of the element, allowing you to process its content if found.

### Is "Not Found" Normal or an Error?

- **Normal:** Searching for a user by filter may find none; keep the Optional or display "Not found" with **orElse(...)**.
- **Must not be missing:** Business rules require a record to exist; use **orElseThrow(() -> new ...) ** with a meaningful exception rather than proceeding with a dummy value.
- **Must try a fallback source:** Use **orElseGet(...)** to compute a fallback on demand, or **Optional.or(...)** (Java 9+) to keep it as an Optional.

Do not apply one blanket fallback rule to every API; the choice depends on what "not found" means in the problem domain.

## 7. Edge Cases and Common Mistakes

**1. Empty source or filter eliminates all data.** Both methods return **Optional.empty()**; they do not throw an error merely because nothing matched. If another error occurs in the pipeline, an exception can still be thrown.

**2. Selected element is null.** **findFirst()** and **findAny()** throw **NullPointerException** if the selected element is **null**, because **Optional** cannot hold a null value. Do not confuse this case with an empty stream. For input data that may contain nulls, filter with **Objects::nonNull** before searching, or use **Stream.ofNullable(...)** (Java 9+) when starting from a single nullable element.

~~~java
Optional<String> safe = java.util.stream.Stream
        .ofNullable((String) null)
        .findFirst();
// safe.isEmpty() == true
~~~

**3. Confusing encounter order with arbitrary order.** **HashSet** promises no iteration order for business logic. If you want a stable result by some criterion, sort with a Comparator that has a sensible tie-breaker, then call **findFirst()**.

**4. Using findAny() when logic requires the first record.** One run may happen to return the expected value, yet switching to **parallelStream()** or changing execution details can alter the result. Never write tests asserting a specific element from **findAny()** when multiple valid candidates exist.

**5. Treating parallelStream() as a mandatory speedup.** Splitting work, synchronization, and recombining have overhead; for small sets or simple tasks, sequential execution can perform better. Optimize only after measuring the actual workload. **findFirst()** on a parallel ordered stream can sometimes cost more because it must respect order.

**6. Putting side effects in filter/map/peek to count elements.** Because of short-circuiting and pipeline optimizations, never assume those callbacks execute for every element, exactly once, or in observed order. Prefer functions free of mutable state, especially under parallel execution.

**7. Forgetting that a Stream is single-use.** For example, the following code misuses the Stream lifecycle:

~~~java
// Buggy example: do not run two terminal operations on the same Stream
java.util.stream.Stream<String> s = names.stream();
s.findFirst();
s.findAny(); // IllegalStateException because the Stream has been consumed
~~~

To compute multiple results, create a new stream from **names** or restructure the algorithm.

## 8. Practice Exercises with Answers

Given the list:

~~~java
List<Integer> values = List.of(3, 6, 9, 12);
~~~

1. For **values.stream().filter(x -> x > 6).findFirst().orElse(-1)**, what is the result?
2. For **values.stream().filter(x -> x > 20).findAny().isEmpty()**, what is the result?
3. For **values.parallelStream().filter(x -> x % 3 == 0).findAny()**, can we assert it always returns 3?
4. If the requirement is "get the largest number", should you use **findAny()** directly or an operation expressing the maximum value?

**Answers and reasons:**
1. **9**, because 9 is the first value in List order satisfying **x > 6**.
2. **true**, because no number is greater than 20.
3. **No**; every element is divisible by 3, so the operation may return any one of them.
4. Use **max(Integer::compareTo)** (returning an Optional) or an equivalent max operation; **findAny()** does not express the largest-value requirement.

## 9. Takeaways When Writing Code

- Use **findFirst()** when you need the first element under a **meaningful and guaranteed order**.
- Use **findAny()** when any matching result is acceptable; do not rely on a specific order or guaranteed speedup.
- Both **can return Optional.empty()**. Handle the missing-data branch explicitly with the appropriate Optional API.
- Check source nulls, the meaning of encounter order, and Stream lifecycle before using them in business logic.
- If you only need a **boolean**, prefer **anyMatch(...)**; if you need the **largest/smallest value**, choose **max/min** with an appropriate Comparator.

### Official API Documentation

- [Stream — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): contracts for **findFirst()**, **findAny()**, **anyMatch()**, short-circuiting, and null behavior.
- [Optional — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): **isPresent**, **isEmpty**, **orElse**, **orElseGet**, **orElseThrow**, **map**, and methods for handling potentially absent results.