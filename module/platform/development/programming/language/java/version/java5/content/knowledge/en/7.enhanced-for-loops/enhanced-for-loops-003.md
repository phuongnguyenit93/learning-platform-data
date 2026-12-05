# Roles of Iterable<T> and Iterator<T>

## 1. Objectives and Context

The **for-each** loop (*enhanced for*) was introduced in Java 5 to iterate over elements sequentially without having to manually manage indices or call `hasNext()` and `next()` in every loop. To achieve this with programmer-defined data structures, Java uses two interfaces with distinct roles:

- **`Iterable<T>`**: represents an object that **can provide a way to iterate** over elements of type `T`.
- **`Iterator<T>`**: represents **a specific traversal pass**, holding the current position state and returning the next element.

This knowledge belongs to the **The for-each Loop** chapter of module `JAVA_VERSION_JAVA5`. `Iterable<T>` and the generic version of `Iterator<T>` remain the foundation for the Collections Framework as well as many modern Java APIs.

After this lesson, you can:

1. Explain why `for (T item : source)` works with `Iterable<T>`.
2. Distinguish a **traversable data source** from the **cursor of a single traversal**.
3. Build a custom class that `implements Iterable<T>` with a contract-compliant `Iterator<T>`.
4. Choose for-each or operate directly with an iterator when elements need to be removed validly.
5. Recognize limitations related to arrays, `Map`, unmodifiable collections, structural modification, single-pass iteration, and concurrent access.
6. Use the `forEach`, `forEachRemaining`, and `spliterator` methods added in later Java versions in appropriate cases.

## 2. Two Interfaces, Two Responsibilities

### 2.1. `Iterable<T>`: Provides an Iterator

The core of the interface is described by its signature:

~~~java
public interface Iterable<T> {
    Iterator<T> iterator();
    // Java 8+ còn có các phương thức default forEach(...) và spliterator().
}
~~~

An `Iterable<T>` object can be iterated with for-each because the compiler knows how to obtain an `Iterator<T>` via `iterator()`.

~~~java
List<String> languages = List.of("Java", "Kotlin", "Scala");

for (String language : languages) {
    System.out.println(language);
}
~~~

`List<E>` extends `Collection<E>`, and `Collection<E>` extends `Iterable<E>`. Therefore `List<String>` satisfies the `Iterable<String>` contract and can appear after the `:` of for-each.

An object having an `iterator()` method **does not automatically** work with for-each just because it happens to have a method of the same name; the expression's type must be an array or compatible with `Iterable` according to Java language rules.

### 2.2. `Iterator<T>`: Manages a Single Traversal

The key methods:

~~~java
interface Iterator<T> {
    boolean hasNext(); // Còn phần tử tiếp theo không?
    T next();          // Trả phần tử tiếp theo và tiến vị trí.
    // remove(), forEachRemaining(...) cũng có trong API thực tế.
}
~~~

`Iterator<T>` is a **stateful** object. After each call to `next()`, it advances to the next position. Once elements are exhausted, `hasNext()` returns `false` and calling `next()` will throw `NoSuchElementException` per its contract.

~~~java
import java.util.Iterator;
import java.util.List;

List<String> languages = List.of("Java", "Kotlin");
Iterator<String> cursor = languages.iterator();

System.out.println(cursor.hasNext()); // true
System.out.println(cursor.next());    // Java
System.out.println(cursor.next());    // Kotlin
System.out.println(cursor.hasNext()); // false
// cursor.next(); // NoSuchElementException.
~~~

**Quick comparison:**

| Criterion | `Iterable<T>` | `Iterator<T>` |
| --- | --- | --- |
| Role definition | An object providing iteration capability | An object representing traversal progress |
| Key method(s) | `iterator()` | `hasNext()`, `next()` |
| Current position | Not required to store position itself | Holds progress state of the traversal |
| Direct use with `for (T x : ...)` | Yes | No, unless wrapped in an `Iterable` |
| Re-iterability | Depends on the `iterator()` implementation | An exhausted iterator does not automatically reset |
| Removing current element | No separate `remove` method on the interface | `remove()` may be supported depending on the iterator |

## 3. How for-each Operates

For an expression of type `Iterable<String>`, the code:

~~~java
for (String item : languages) {
    System.out.println(item);
}
~~~

is semantically equivalent to:

~~~java
for (Iterator<String> it = languages.iterator(); it.hasNext(); ) {
    String item = it.next();
    System.out.println(item);
}
~~~

From this, we can deduce:

1. Each time a for-each loop starts executing on an `Iterable`, the code calls `iterator()` to obtain an iterator.
2. `hasNext()` determines whether to continue the loop.
3. `next()` provides an element and advances the iterator's state.
4. The observed order is **the iterator's traversal order**, not necessarily a sorted order.
5. A `break` stops further calls to `hasNext()`/`next()`; there is no automatic “close iterator” operation merely because the loop exited.

With **arrays**, enhanced for is handled using a corresponding index traversal; arrays do not need an `Iterator`, and the array type itself **does not implement `Iterable`**:

~~~java
int[] numbers = {10, 20, 30};

for (int number : numbers) {
    System.out.println(number);
}

// Iterable<Integer> iterable = numbers; // Không hợp lệ.
~~~

This distinction is very useful when defining methods that take `Iterable<T>`: you cannot pass an `int[]` array directly into an `Iterable<Integer>` parameter.

## 4. Complete Java Example: Implementing `Iterable<Integer>` Yourself

We build a type representing a **sequence of integers from `startInclusive` up to before `endExclusive`**. Instead of pre-allocating a list of numbers, the iterator generates each element on demand. This is a clear example of **lazy iteration**.

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class IterableIteratorDemo {
    private IterableIteratorDemo() {}

    static final class IntRange implements Iterable<Integer> {
        private final int startInclusive;
        private final int endExclusive;

        IntRange(int startInclusive, int endExclusive) {
            if (startInclusive > endExclusive) {
                throw new IllegalArgumentException("start > end");
            }
            this.startInclusive = startInclusive;
            this.endExclusive = endExclusive;
        }

        @Override
        public Iterator<Integer> iterator() {
            // Mỗi lần gọi tạo một trạng thái duyệt độc lập.
            return new Iterator<>() {
                private int current = startInclusive;

                @Override
                public boolean hasNext() {
                    return current < endExclusive;
                }

                @Override
                public Integer next() {
                    if (!hasNext()) {
                        throw new NoSuchElementException();
                    }
                    return current++;
                }
                // remove() dùng hành vi mặc định: UnsupportedOperationException.
            };
        }
    }

    // Iterable<? extends Number> là nguồn cung cấp các giá trị số.
    static int sumAsInt(Iterable<? extends Number> source) {
        Objects.requireNonNull(source, "source");
        int total = 0;
        for (Number number : source) {
            total = Math.addExact(
                    total,
                    Objects.requireNonNull(number, "number").intValue());
        }
        return total;
    }

    // Minh họa thao tác remove đúng qua Iterator của ArrayList.
    static void removeShortWords(List<String> words) {
        Iterator<String> it = words.iterator();
        while (it.hasNext()) {
            String word = it.next();
            if (word.length() < 4) {
                it.remove();
            }
        }
    }

    public static void main(String[] args) {
        IntRange range = new IntRange(2, 6); // 2, 3, 4, 5.

        StringBuilder output = new StringBuilder();
        for (int number : range) {
            if (output.length() > 0) {
                output.append(' ');
            }
            output.append(number);
        }
        System.out.println(output);       // 2 3 4 5
        System.out.println(sumAsInt(range)); // 14

        // Hai iterator độc lập bắt đầu cùng một giá trị.
        Iterator<Integer> first = range.iterator();
        Iterator<Integer> second = range.iterator();
        System.out.println(first.next());  // 2
        System.out.println(first.next());  // 3
        System.out.println(second.next()); // 2

        List<String> words =
                new ArrayList<>(List.of("An", "Java", "C#", "Kotlin"));
        removeShortWords(words);
        System.out.println(words); // [Java, Kotlin]
    }
}
~~~

Save the code to `IterableIteratorDemo.java` and run it with a modern JDK:

~~~bash
javac IterableIteratorDemo.java
java IterableIteratorDemo
~~~

**Reading the design:**

- `IntRange implements Iterable<Integer>` allows using `IntRange` directly with enhanced for, even though it is neither a `List` nor a `Collection`.
- `iterator()` returns a new `Iterator<Integer>` object each time. The `current` state lives **inside the iterator**, so two traversals do not affect each other's positions.
- `hasNext()` only checks whether elements remain. `next()` checks the condition, returns the current element, and then increments `current`.
- `new IntRange(5, 5)` is an empty sequence; calling `next()` immediately throws `NoSuchElementException`.
- The sequence is generated lazily without allocating an array holding all values; each `int` is **boxed into `Integer`** when returned through `Iterator<Integer>`.
- `sumAsInt` accepts any numeric source matching `Iterable<? extends Number>`. The method uses `Math.addExact` to detect sums overflowing the `int` range; `Number.intValue()` can still lose fractional parts if the source is `Double`, so the method contract should be clear when applied beyond the example.

`List.of` appeared in Java 9, `new Iterator<>()` with diamond on an anonymous class is supported from Java 9, and `Objects.requireNonNull` has existed since Java 7. These modern utilities keep the example concise; the essence of `Iterable<T>`/`Iterator<T>` and for-each has been supported since Java 5.

## 5. Must Every Call to `iterator()` Start Over from the Beginning?

With standard collections like `ArrayList`, `iterator()` provides a fresh traversal. A custom `Iterable` class should also do so if it intends to expose itself as a **re-iterable source**:

~~~java
IntRange range = new IntRange(1, 4);

for (int value : range) {
    System.out.println(value); // 1, 2, 3.
}

for (int value : range) {
    System.out.println(value); // Lại là 1, 2, 3.
}
~~~

However, **the `Iterable` contract itself does not guarantee every implementation is re-iterable**; for example, an adapter wrapping a single-read source might share an iterator:

~~~java
Iterator<String> singleCursor = List.of("A", "B").iterator();
Iterable<String> oneShot = () -> singleCursor;

for (String value : oneShot) {
    System.out.println(value); // A rồi B.
}

for (String value : oneShot) {
    System.out.println(value); // Không còn phần tử.
}
~~~

This snippet is type-valid but does not support **repeated iteration**. Therefore, an API accepting `Iterable<T>` must not assume it can iterate twice and still see the same data. If re-iteration is genuinely required, document the requirement explicitly, or copy the data into a collection when appropriate for size and the source's contract.

Similarly, calling two independent iterators from the same **mutable collection** does not mean they are isolated from data changes: iterators typically read the underlying data state unless the implementation chooses a snapshot mechanism.

## 6. When to Use for-each, and When to Use `Iterator` Directly?

| Need | Choice | Reason |
| --- | --- | --- |
| Sequential traversal, reading data, calling a function per element | `for (T item : iterable)` | Less code, clearly expresses intent |
| Actively deciding when to fetch the next element | `Iterator<T>` directly | Controls `hasNext()` and `next()` |
| Removing the current element while iterating over a collection that supports removal | `Iterator.remove()` | Updates via the traversal's own iterator |
| Needing the index or replacing an element at a specific index | Indexed loop or `ListIterator` | Matches `List`'s access and modification capabilities |
| Needing to iterate backwards over a `List` | `ListIterator` or indexed loop | `Iterator` typically moves only forward |
| Needing to act on every element of `Iterable` with a lambda | `Iterable.forEach(...)` | Expresses behavior applied to each element |
| Iterating over a source with resources that must be closed | API with explicit resource management | For-each does not automatically close the iterator/source |

Example of checking a condition and stopping early:

~~~java
for (String name : List.of("An", "Bình", "Lan")) {
    if (name.equals("Bình")) {
        break;
    }
    System.out.println(name);
}
~~~

For-each still supports `break` and `continue`. You do not need to switch to Iterator just to stop the loop.

## 7. Safely Removing Elements During Iteration

A common mistake is modifying the structure of an `ArrayList` via the list itself while iterating with for-each:

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "Bình", "Lan"));

// Không dùng cách này:
// for (String name : names) {
//     if (name.equals("An")) {
//         names.remove(name); // Có thể gây ConcurrentModificationException.
//     }
// }
~~~

For-each iterates via an iterator. Modifying the list structure from outside the iterator can cause the iterator to fail. The exact failure-checking sequence depends on the implementation; **you must not rely on it definitely throwing an exception in every case**.

### Using `Iterator.remove()`

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "Bình", "Lan"));

Iterator<String> it = names.iterator();
while (it.hasNext()) {
    if (it.next().length() <= 2) {
        it.remove(); // ArrayList hỗ trợ remove trên iterator.
    }
}

System.out.println(names); // [Bình, Lan]
~~~

`Iterator.remove()` is an **optional** operation. According to the iterator contract:

- It removes the last element returned by `next()` when supported by the implementation.
- It must not be called before `next()` or called twice in a row for the same `next()`; when the implementation supports `remove()`, these cases cause `IllegalStateException`.
- For iterators that do not support removal, `remove()` throws `UnsupportedOperationException` by default.
- For unmodifiable structures such as `List.of(...)`, removal via iterator is not possible.

### When Appropriate, Use `removeIf`

With a mutable collection needing filtering by a condition:

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "Bình", "Lan"));

names.removeIf(name -> name.length() <= 2);
System.out.println(names); // [Bình, Lan]
~~~

`Collection.removeIf` has existed since Java 8 and often expresses simple filtering more clearly than a manual iterator loop. It still requires the collection to support removal; it should not be assumed safe when other threads are concurrently modifying the collection.

## 8. Special Cases: Arrays and `Map`

### Arrays Participate in for-each but Do Not Implement `Iterable`

~~~java
String[] names = {"An", "Bình"};
for (String name : names) {
    System.out.println(name);
}

// Nhận một mảng tham chiếu dưới dạng List:
List<String> asList = java.util.Arrays.asList(names);
for (String name : asList) {
    System.out.println(name);
}
~~~

`Arrays.asList(names)` returns a **fixed-size list backed by the array**. It is not an independent snapshot: changing an element via `set` or directly in the array is reflected on the other side. If you want a new list that can be structurally modified:

~~~java
List<String> independent = new ArrayList<>(java.util.Arrays.asList(names));
independent.add("Lan");
~~~

With a primitive `int[]` array, `Arrays.asList(intArray)` does not create a `List<Integer>`, but rather a list containing **one element which is the entire `int[]` array**. You can use a for-each loop on the array, or `IntStream.of(intArray).boxed()` when `Integer` objects/a collection are genuinely needed.

### `Map<K, V>` Is Not Directly an `Iterable`

~~~java
java.util.Map<String, Integer> scores =
        java.util.Map.of("An", 8, "Bình", 9);

for (java.util.Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}

for (String name : scores.keySet()) {
    System.out.println(name);
}
~~~

`entrySet()`, `keySet()`, and `values()` return **collection views** and therefore have iterators for use with for-each. Iteration order depends on the `Map` implementation and must not be inferred from the literal order in `Map.of`. If you need to process keys and values without an explicit iterator, modern Java also has `Map.forEach((key, value) -> ...)`.

## 9. Modern Methods on `Iterable` and `Iterator`

### `Iterable.forEach(Consumer<? super T>)` — Java 8+

~~~java
Iterable<String> names = List.of("An", "Bình", "Lan");
names.forEach(System.out::println);
~~~

`forEach` invokes the action for each element. This is a **default method** on `Iterable`; the default implementation iterates over elements to apply the action. When you want to stop early with `break` or need explicit control over execution flow, statement-form for-each is usually easier to understand.

`Iterable.forEach` and `Stream.forEach` should not be treated as completely equivalent: Stream adds pipeline semantics, parallel execution capability, and its own ordering rules.

### `Iterator.forEachRemaining(Consumer<? super T>)` — Java 8+

~~~java
Iterator<String> it = List.of("An", "Bình", "Lan").iterator();
System.out.println(it.next()); // An.

it.forEachRemaining(System.out::println);
// In Bình rồi Lan; iterator hiện đã ở cuối.
~~~

`forEachRemaining` applies the action to **the remaining elements of the current iterator itself**. It does not create a new iterator. With a single-use iterator, subsequent calls will have no remaining elements once exhausted.

### `Iterable.spliterator()` — Java 8+

`spliterator()` returns a `Spliterator<T>` used to traverse elements, and may support work splitting depending on the implementation. You can create a sequential stream for an object that only exposes `Iterable`:

~~~java
Iterable<Integer> source = new IntRange(1, 5);

long count = java.util.stream.StreamSupport
        .stream(source.spliterator(), false)
        .count();

System.out.println(count); // 4.
~~~

`Iterable` does not have a direct `stream()` method; `Collection` provides `stream()` and `parallelStream()`. If an `Iterable` class has special ordering/sizing/splitting characteristics and performance matters, consider implementing an appropriate `spliterator()`. Not every `Iterable` splits work efficiently for parallel processing.

## 10. Behavior When the Data Structure Changes

### *Fail-fast* Iterators Do Not Replace Synchronization

Many iterators from collections such as `ArrayList` and `HashMap` exhibit **fail-fast** behavior: they may throw `ConcurrentModificationException` when noticing the collection was structurally modified outside permitted ways during iteration. This can happen **even within a single thread**, not only with multiple threads.

However, the detection mechanism is **best effort**, not guaranteed to detect every change; it only assists in catching programming bugs. This exception must not be used as a synchronization protocol or a correctness check for concurrency.

### Each Collection Type Has Its Own Iterator Contract

- `ArrayList`: iterator normally detects external structural modifications in a fail-fast manner; supports `Iterator.remove()`.
- `CopyOnWriteArrayList`: iterator traverses a **snapshot** taken when the iterator was created; does not reflect subsequent changes; modification operations via the iterator such as `remove()` are unsupported.
- `ConcurrentHashMap`: iterator is typically **weakly consistent**, able to observe some concurrent updates without requiring a fixed snapshot; order is not guaranteed.
- `List.of(...)`: unmodifiable list, so modification operations (including via iterator) are unsupported.

All of these specialized collections have uses today. Rely on **the contract documentation of the actual implementation**, rather than inferring concurrency policies or mutability solely from the `Iterable<T>` type.

## 11. Resources, Laziness, and Contracts When Designing APIs

### Lazy Iteration Saves Memory but Has Constraints

`IntRange` does not store the entire sequence in a list. Each `next()` computes a new value, useful when data is large or generated on demand.

If designing a custom `Iterable<T>` reading from a file, connection, or paginated data, decide clearly:

1. Does calling `iterator()` multiple times create independent read passes?
2. Does incomplete iteration leak open resources?
3. Who is responsible for closing resources and when?
4. Is iteration safe when the underlying source data changes?
5. Might calling `hasNext()` and `next()` incur I/O costs, remote queries, or throw what exceptions?

`Iterator` and `Iterable` **do not automatically extend `AutoCloseable`**. The for-each statement does not automatically call `close()` upon exiting or throwing an exception. For data sources requiring closure, design an explicit lifecycle-management API, such as wrapping the source in an `AutoCloseable` resource and using `try-with-resources` in the owning scope. Do not assume `break` will release a connection.

### Data Types and Wildcards for Read-Only APIs

A method that only needs to iterate over numeric values can be declared as:

~~~java
static double sum(Iterable<? extends Number> values) {
    double total = 0.0;
    for (Number value : values) {
        total += value.doubleValue();
    }
    return total;
}
~~~

`Iterable<? extends Number>` allows passing `List<Integer>`, `List<Double>`, and other numeric sources. This is an application of the **Producer Extends** principle: the source produces elements compatible with `Number`. Requiring `Iterable<Number>` is unnecessary because Java generics are invariant.

If the algorithm only observes elements without needing to know a specific type:

~~~java
static void printAll(Iterable<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
~~~

`Iterable<?>` expresses intent more clearly than introducing a type parameter `<T>` used in only a single position, when no type relationship needs to be preserved.

## 12. Mistakes and Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| “`Iterable` itself is the iterator” | `Iterable` provides `iterator()`; `Iterator` manages one traversal pass |
| “Every `Iterator` can be used on the right side of `:`” | For-each requires an array or `Iterable`; it does not accept `Iterator` directly |
| “Having `iterator()` is enough to use for-each” | The expression's type must be compatible with `Iterable` |
| “Calling for-each a second time always starts over from the beginning” | Only true if `iterator()` provides a fresh/appropriate traversal; a source may be single-use |
| “`hasNext()` automatically moves to the next element” | `hasNext()` asks whether elements remain; `next()` returns the element and advances the iterator |
| “`for (T x : list) { x = value; }` modifies the list's element” | Changing the loop variable does not alter the structure or element slots in the list |
| “`Iterator.remove()` is always supported” | It is an optional operation that may throw `UnsupportedOperationException` |
| “`ConcurrentModificationException` always appears when modifying a list improperly” | Fail-fast detection is best effort; it cannot be relied upon as a guarantee |
| “For-each automatically closes resource sources” | There is no auto-close rule for `Iterable`/`Iterator` |
| “`Map` can be directly iterated with for-each like `List`” | Iterate through `entrySet()`, `keySet()`, or `values()` |

A subtle detail easy to confuse with the loop variable:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Lan"));

for (String name : names) {
    name = "Khác"; // Chỉ gán lại biến cục bộ của vòng lặp.
}

System.out.println(names); // [An, Lan].
~~~

If you want to replace elements in a `List` conditionally, use `ListIterator.set(...)`, `List.replaceAll(...)`, or an index-based operation appropriate to the collection contract. For arrays, use assignment via index if the goal is to update array slots.

## 13. Practice Exercises

### Exercise 1 — Predict the Output

~~~java
List<String> items = List.of("A", "B", "C");
Iterator<String> it = items.iterator();

System.out.println(it.next());
System.out.println(it.hasNext());
it.forEachRemaining(System.out::println);
System.out.println(it.hasNext());
~~~

**Answer:** prints `A`, `true`, `B`, `C`, `false` in order. `forEachRemaining` continues from the current position, not starting over from the beginning.

### Exercise 2 — Write Your Own `Iterable<T>`

Build `Countdown implements Iterable<Integer>` taking a non-negative `start` and returning values `start, start-1, ..., 0`. Each call to `iterator()` must return an independent iterator.

Hint:

~~~java
@Override
public Iterator<Integer> iterator() {
    return new Iterator<>() {
        private int current = start;

        @Override
        public boolean hasNext() {
            return current >= 0;
        }

        @Override
        public Integer next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            return current--;
        }
    };
}
~~~

Try two consecutive for-each loops and check whether both produce the same sequence of numbers. With `start = 0`, the iterator returns a single value `0` and then finishes.

### Exercise 3 — Choose the Right Tool When Filtering Elements

Given an `ArrayList<Integer>` containing `[1, 2, 3, 4, 5, 6]`. Remove the even numbers using (a) `Iterator.remove()` and (b) `removeIf(x -> x % 2 == 0)`. Explain why calling `numbers.remove(x)` inside for-each can cause an error or unexpected behavior.

### Exercise 4 — Understand the Single-Pass Contract

Given `Iterable<String> oneShot = () -> iteratorDuocTaoTruoc`, the first for-each loop has exhausted the iterator. What happens on the second loop? Fix the design so each `iterator()` creates a new iterator from the original data if the data can be re-read.

### Exercise 5 — Design an API Accepting Multiple Source Types

Write a method `static double sumPositive(Iterable<? extends Number> source)` that sums only elements with `doubleValue() > 0`, skipping zero and negative numbers. Define the `null` policy for input elements. Test with `List<Integer>` and `List<Double>`. Explain why no cast is needed between the two list types.

## 14. Takeaways

- **`Iterable<T>` is the contract for providing an iteration mechanism** via `iterator()`; **`Iterator<T>` is a specific traversal process** via `hasNext()` and `next()`.
- For-each on `Iterable` uses one iterator per loop execution; with arrays, Java iterates by index and does not require arrays to implement `Iterable`.
- A custom class only needs to properly implement `Iterable<T>` to support for-each; create iterators with independent state if you want the data to be re-iterable.
- When needing to remove elements while iterating over a mutable collection, consider `Iterator.remove()` or `Collection.removeIf(...)`; avoid structural modification directly outside the active iterator.
- **Iteration order, mutability, concurrent modification detection, laziness, and resource lifecycle** all depend on the specific data type and contract.

Clearly understanding the division of responsibilities between `Iterable<T>` and `Iterator<T>` helps you write for-each properly, build custom iterable data sources on demand, and select modern Java APIs with appropriate guarantees.
