# Implementing Custom Classes Usable in for-each Loops

## Learning Objectives

The **for-each loop** (*enhanced for*) was introduced in Java 5 and continues to be used frequently in modern Java. In addition to iterating over arrays and standard collections, you can design **your own classes** to be used with this syntax by implementing `Iterable<T>`.

After this lesson, you can:

1. Explain the relationship between `Iterable<T>`, `Iterator<T>`, and the `for (T item : source)` loop.
2. Create a custom class generating a number sequence on demand by implementing `Iterable<Integer>` and `Iterator<Integer>`.
3. Design an iterable generic container `Catalog<E>` by **delegating** to an internal collection's iterator.
4. Properly handle `hasNext()`, `next()`, `NoSuchElementException`, the rule for creating new iterators, and the optional `remove()` method.
5. Distinguish **iterating over elements** from **modifying a collection**, avoiding errors related to changing data during iteration and sharing iterators.
6. Choose between for-each, manual `Iterator`, `Iterable.forEach`, and Stream API based on practical needs, while understanding performance and thread-safety limits.

**Module scope:** This topic belongs to the **The for-each Loop** chapter of `JAVA_VERSION_JAVA5`. The lesson uses Java 5 mechanisms that remain valuable today: generics, `Iterable<T>`, enhanced for, and autoboxing. APIs added in Java 8/10 are clearly noted where they appear; obsolete techniques are not introduced.

## 1. Conditions for an Object to Work in for-each

The loop:

```java
for (String name : names) {
    System.out.println(name);
}
```

is usable when the expression `names` has a type belonging to one of two groups:

- **Arrays** such as `String[]`, `int[]`; Java iterates over elements based on the array index.
- A type **implementing `java.lang.Iterable`**, typically written `Iterable<T>`; Java obtains an `Iterator<T>` and repeatedly asks whether elements remain and retrieves the next element.

Extending `Collection` or `List` is not mandatory to use for-each. A class only needs to properly implement the `Iterable<T>` interface to be iterable:

```java
public final class Names implements Iterable<String> {
    @Override
    public java.util.Iterator<String> iterator() {
        // Trả về iterator có khả năng duyệt các String của Names.
        throw new UnsupportedOperationException("Chua cai dat");
    }
}
```

The snippet above is only a **signature skeleton**, not yet usable in practice because `iterator()` throws an exception. The following sections will implement it completely.

**Easy-to-confuse distinction:** A class that defines a method named `iterator()` but **does not implement `Iterable`** does not automatically become a valid object in the position after `:` in enhanced for. The type contract required by the language syntax is an array or `Iterable`.

### Two Interfaces Hold Two Different Responsibilities

| Component | Responsibility | Example Methods |
| --- | --- | --- |
| `Iterable<T>` | Represents an **iterable source**; provides an iterator | `Iterator<T> iterator()` |
| `Iterator<T>` | Represents a **stateful traversal pass** | `boolean hasNext()`, `T next()` |
| Enhanced for | Syntax consuming the iterator created by the source | `for (T x : source) { ... }` |

An `Iterable<T>` should allow obtaining a new iterator for each traversal needed if the underlying data is naturally multi-pass iterable. An iterator maintains the current position of **a single pass**; two independent loops normally need two independent iterators.

## 2. The Contract of `Iterator<T>`

To implement iteration yourself, you must first understand the two core methods:

```java
public interface Iterator<E> {
    boolean hasNext();
    E next();
    // Còn có remove() và các phương thức khác trong API hiện đại.
}
```

| Method | Contract to Uphold |
| --- | --- |
| `hasNext()` | Returns `true` if a subsequent call to `next()` can return an element; `false` when exhausted |
| `next()` | Returns the next element **and advances traversal state**; when exhausted, must throw `NoSuchElementException` |
| `remove()` | **Optional** operation to remove the last element returned; if the iterator does not support it, throws `UnsupportedOperationException` |
| `forEachRemaining(...)` | Utility from **Java 8** to sequentially process remaining elements |

**Important rules when writing your own:**

- `hasNext()` should be an observation-only operation, not arbitrarily skipping elements. Calling `hasNext()` twice consecutively should not lose two elements.
- `next()` should advance **exactly one step** after determining an element remains.
- Do not use `null` as an “end of sequence” marker. An `Iterator<T>` can validly return `null` as an element; when truly exhausted, `next()` must throw `NoSuchElementException`.
- An iterator that has reached the end does not automatically rewind to the beginning. To iterate again, ask `Iterable.iterator()` to create another iterator.
- `remove()` is not required to be supported. In modern JDKs, the default method on `Iterator` throws `UnsupportedOperationException`. If you do not want to allow removal, you can keep this default.
- Avoid sharing a single iterator instance across all calls to `iterator()` when the source needs to be re-iterated or nested-iterated.

Common error example:

```java
// Sai về hợp đồng: hasNext() làm tăng vị trí.
@Override
public boolean hasNext() {
    return ++position < data.size();
}
```

If a client calls `hasNext()` more than once before `next()`, some elements may be skipped. In for-each, the compiler uses `hasNext()` and `next()` in a specific sequence; the iterator contract must still be accurate for **all callers**, not just one sample loop.

## 3. Building a Custom Data Source: `IntRange implements Iterable<Integer>`

A suitable example for learning how to write a custom iterator is a sequence of integers **from `startInclusive` (inclusive) to `endExclusive` (exclusive)**.

We want caller code to look natural:

```java
for (int number : new IntRange(2, 5)) {
    System.out.println(number);
}
```

The expected output is `2`, `3`, `4` in sequence.

### 3.1. Complete Implementation

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntRange implements Iterable<Integer> {
    private final int startInclusive;
    private final int endExclusive;

    public IntRange(int startInclusive, int endExclusive) {
        if (endExclusive < startInclusive) {
            throw new IllegalArgumentException(
                    "endExclusive must be >= startInclusive");
        }
        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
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
        };
    }
}
```

Characteristics of the class:

1. `IntRange` implements `Iterable<Integer>`, so the expression `new IntRange(2, 5)` qualifies to stand after `:` in for-each.
2. `iterator()` returns **a new `Iterator<Integer>` on each call**. The `current` field resides **inside the iterator**, not inside `IntRange`.
3. `hasNext()` only compares `current < endExclusive`; calling it multiple times does not change position.
4. `next()` checks the bound first, then returns `current++`. The `int` value is **autoboxed** into `Integer` per the return type.
5. When the sequence ends, `next()` throws `NoSuchElementException`, adhering to the `Iterator` contract.
6. `new IntRange(5, 5)` is an empty sequence; the for-each loop does not execute at all.
7. If `endExclusive < startInclusive`, the constructor rejects invalid arguments upon initialization.

Using `int` for `current` is safe under the *exclusive upper bound* rule on `int`: the largest returnable value is `endExclusive - 1`, after which it increments to `endExclusive` and stops. For instance, with `endExclusive = Integer.MAX_VALUE`, the last returnable element is `Integer.MAX_VALUE - 1`, without needing to increment past `Integer.MAX_VALUE`.

**Intentional API limitation:** The class above only supports incrementing by one and excludes the upper bound. If you want to support negative steps, arbitrary steps, or sequences including `Integer.MAX_VALUE`, clearly design the termination condition and overflow handling; do not silently expand this contract.

### 3.2. Checking Results and the Empty Case

```java
IntRange range = new IntRange(2, 5);

for (Integer number : range) {
    System.out.println(number);
}

for (Integer number : new IntRange(3, 3)) {
    System.out.println("Khong bao gio in: " + number);
}
```

The three-element sequence prints `2`, `3`, `4`. The empty sequence prints nothing.

When using `for (int number : range)`, Java **unboxes** `Integer` to `int` on each iteration. Because `IntRange` does not produce `null` values, this unboxing is safe. With another `Iterable<Integer>` that might return `null`, the loop `for (int number : iterable)` will throw `NullPointerException` at the `null` element.

### 3.3. Proving Each Traversal Has Separate State

```java
IntRange range = new IntRange(1, 3);

for (int left : range) {
    for (int right : range) {
        System.out.println(left + ":" + right);
    }
}
```

Output:

```text
1:1
1:2
2:1
2:2
```

The outer loop has its own iterator. Each time the inner loop begins, `range.iterator()` creates **a new iterator**, so it always restarts from `1`.

If the class returned **the same iterator object** on every call, the inner loop would consume the outer loop's state and produce wrong results. This is a common design mistake when storing traversal position directly in `Iterable`.

## 4. How Does for-each Use Iterator?

For type `Iterable<Integer>`, the code:

```java
for (Integer number : range) {
    System.out.println(number);
}
```

is conceptually roughly equivalent to:

```java
Iterator<Integer> iterator = range.iterator();

while (iterator.hasNext()) {
    Integer number = iterator.next();
    System.out.println(number);
}
```

This is a **mental model for reading**, not a guarantee that the compiler generates those exact variables and source statements. The language rules are described in **JLS §14.14.2**.

Points to remember:

- The source expression `range` is evaluated for the loop; `iterator()` is called to obtain the iterator for that traversal.
- Before each element retrieval, the iterator is checked via `hasNext()`.
- When `hasNext()` returns `false`, the loop stops.
- When `next()` throws an exception, for-each **does not automatically swallow or turn the exception into loop termination**.
- `break` exits the current loop; `continue` proceeds to the next iteration.
- The for-each loop does not automatically manage closing external resources. If the data source has a file/socket needing closure, design a separate resource-management mechanism (such as `try-with-resources` in the appropriate scope).

### A Distinction to Make: Iterating Over Arrays

```java
int[] values = {3, 5, 7};

for (int value : values) {
    System.out.println(value);
}
```

Arrays **do not need** to implement `Iterable<int>` or `Iterable<Integer>` to use enhanced for. Java handles arrays through an index mechanism. `Iterable<int>` is also **invalid** because generic type arguments must be reference types.

Therefore, when creating `IntRange implements Iterable<Integer>`, each `int` element is boxed into `Integer` in the iterator context. If the data is a high-volume stream of primitive integers and boxing performance matters, specialized primitive APIs like `IntStream` (Java 8+) may be more suitable; however, `IntStream` itself is not an `Iterable<Integer>`.

## 5. Common Project Pattern: Delegating to an Internal Collection's Iterator

Not every class needs to manually write `hasNext()` and `next()` steps. If the data already resides in a `List<E>`, implementing `Iterable<E>` can **delegate** to `List.iterator()`.

For example, a `Catalog<E>` class holds a copy of input elements and exposes only iteration access:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class Catalog<E> implements Iterable<E> {
    private final List<E> elements;

    public Catalog(Collection<? extends E> source) {
        Objects.requireNonNull(source, "source");

        List<E> copy = new ArrayList<>(source);
        this.elements = Collections.unmodifiableList(copy);
    }

    public int size() {
        return elements.size();
    }

    @Override
    public Iterator<E> iterator() {
        return elements.iterator();
    }
}
```

Usage:

```java
import java.util.Arrays;

Catalog<String> languages =
        new Catalog<>(Arrays.asList("Java", "Kotlin"));

for (String language : languages) {
    System.out.println(language);
}
```

Output:

```text
Java
Kotlin
```

Design explanation:

- `Catalog<E>` represents a list of elements of type `E`; generics enforce **compile-time type checking**.
- The constructor accepts `Collection<? extends E>` to accept sources with elements of `E` or subtypes of `E`. This is the **producer** side of the PECS rule.
- `new ArrayList<>(source)` creates a copy of the **list structure**, preventing callers from mutating the catalog by adding/removing elements in the source collection.
- `Collections.unmodifiableList(copy)` prevents structural changes to the list through the view held by the catalog and returning the iterator. This view's iterator does not allow removing elements via `remove()`.
- `iterator()` returns `elements`'s iterator. Each call obtains a new iterator over the created list.
- `Catalog` **does not need to implement `Collection<E>`**: it only uses `Iterable<E>` because its public contract is to allow iteration, not to provide the entire collection API.

**Note on immutability:** The copy only isolates the **list structure**. If element `E` is a mutable object, that object can be modified through other references. Therefore, the catalog is not implicitly deeply immutable.

**Note on versions:** `Objects.requireNonNull` has existed since Java 7; it can be replaced with a direct check if a project is constrained to an earlier version. `Iterable<E>`, generics, and enhanced for appeared in Java 5 and remain foundational mechanisms today.

### Why Is Delegation Often the Appropriate Choice?

A standard `ArrayList`/view iterator already has a widely tested library iteration contract. Delegation keeps code smaller, simpler, and avoids off-by-one index errors or wrong `NoSuchElementException` behavior. Only write a custom `Iterator<T>` when **how elements are generated** or **the traversal order** has custom rules such as `IntRange`, data trees, or on-demand computed elements.

## 6. Choosing Between Live Iterator, Unmodifiable View, and Snapshot

A class holding mutable data must define **what happens when data is modified during iteration**. `Iterable<T>` itself **does not guarantee** immutability or thread safety.

Three common options:

| Strategy | Conceptual Code | Properties and Consequences |
| --- | --- | --- |
| Direct iterator on mutable list | `return items.iterator();` | May allow `iterator.remove()` to modify data if the implementation supports it; must manage mutation rules |
| Iterator on unmodifiable view | `return Collections.unmodifiableList(items).iterator();` | Prevents modification through this iterator; if `items` is still modified elsewhere, iterated content can still be affected |
| Iterator on a copy | `return Collections.unmodifiableList(new ArrayList<>(items)).iterator();` | Each call creates a new structural snapshot; costs O(n) time/memory for the copy, does not deep-copy elements |

In `Catalog<E>` from section 5, the copy is made **once in the constructor**; the class exposes no add/remove methods, so it can delegate to the protected list. This approach avoids O(n) copying on every `iterator()` call.

### 6.1. Modifying a Collection During Iteration

Suppose we are using a mutable `ArrayList`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> names = new ArrayList<>(
        Arrays.asList("An", "Binh", "Chi"));

for (String name : names) {
    // names.remove(name); // Không nên sửa cấu trúc danh sách theo cách này
    System.out.println(name);
}
```

Modifying the list structure directly during iteration can cause `ArrayList`'s iterator to detect the change and throw `ConcurrentModificationException`. That is the **best-effort fail-fast** mechanism of many standard collection iterators, **not** a guarantee to detect all modifications or a synchronization mechanism across threads.

If you genuinely need to remove elements during iteration, use an API designed for it:

```java
Iterator<String> it = names.iterator();

while (it.hasNext()) {
    if (it.next().startsWith("B")) {
        it.remove(); // ArrayList iterator hỗ trợ remove()
    }
}
```

Or use `removeIf` (Java 8+) when the removal condition can be expressed as a predicate:

```java
names.removeIf(name -> name.startsWith("B"));
```

Do not call `remove()` if the iterator traverses an unmodifiable view or has declared it does not support that operation. The `remove()` method in the `Iterator` interface is **optional**, while level of support depends on the implementation.

### 6.2. What Does Immutability Mean for an Iterator?

A `Catalog<E>` object as in section 5 protects the list structure, yet:

```java
StringBuilder text = new StringBuilder("A");
List<StringBuilder> source = new ArrayList<>();
source.add(text);

Catalog<StringBuilder> catalog = new Catalog<>(source);
text.append("B");

for (StringBuilder item : catalog) {
    System.out.println(item); // AB
}
```

Elements share references, so they remain mutable. For deep immutability, use immutable element types or a custom copy policy suitable for the business logic. Generic `E` does not permit automatically creating deep copies of arbitrary object types.

### 6.3. Thread-Safety Rules

A for-each loop **does not synchronize automatically**. An iterator reading a collection while another thread modifies it can encounter unexpected states; an explicit coordination strategy is needed.

Depending on requirements, you can use:

- **Structural immutability and safe publication** of the object for read-only access by multiple threads.
- **Synchronization** when sharing a mutable collection.
- An appropriate concurrent collection type from `java.util.concurrent`, with that type's own iterator contract.

Do not treat `ConcurrentModificationException` as a thread-safety mechanism. To conclude what guarantees a specific iterator provides under concurrent writes, read that implementation's Javadoc.

## 7. Designing an Iterable Generic Class: API Rules

When your object stores data of type `T` and needs to support for-each, the natural signature is:

```java
public final class DataSource<T> implements Iterable<T> {
    @Override
    public Iterator<T> iterator() {
        // ...
    }
}
```

This design has several benefits:

- Callers write `for (T value : dataSource)` and receive compile-time type checking.
- No cast from `Object` is needed for each element.
- Client code can accept the general `Iterable<T>` interface without depending on the concrete class.
- An API that only needs to iterate can expose `Iterable<? extends T>` to accept sources whose elements are subtypes of `T`.

Example of reading numeric types:

```java
static double total(Iterable<? extends Number> source) {
    double sum = 0;

    for (Number number : source) {
        sum += number.doubleValue();
    }

    return sum;
}
```

The method can accept `List<Integer>`, `List<Double>`, `Catalog<Integer>`, or any `Iterable` whose elements are `Number` or a subtype of `Number`.

Example:

```java
List<Integer> values = java.util.Arrays.asList(1, 2, 3);
System.out.println(total(values)); // 6.0
```

Because the goal is only to **read** from the source, the wildcard `? extends Number` is appropriate. `<T extends Number>` is unnecessary if there is no additional type relationship to express across multiple parameters or return values.

### 7.1. No Need to Implement `Iterable<Object>` to Hold Arbitrary Types

A parameterized class should use `Iterable<T>` instead of `Iterable<Object>`, because `Iterable<Object>` loses specific type information on the caller side.

```java
// Phù hợp:
class Letters implements Iterable<Character> {
    @Override
    public Iterator<Character> iterator() {
        return java.util.Arrays.asList('A', 'B').iterator();
    }
}
```

Clients can use `for (char c : new Letters())` and Java automatically unboxes `Character` to `char`.

If a class only produces one fixed element type, like `Letters` or `IntRange`, it does not necessarily have to be declared a generic class. Implementing `Iterable<Character>` or `Iterable<Integer>` suffices to express the data type.

### 7.2. Should a Method Taking a General Source Require `Iterable` or `Collection`?

| Method Requirement | Appropriate Parameter Type |
| --- | --- |
| Only sequential iteration and processing each element | `Iterable<? extends T>` |
| Need `size()`, `contains()`, or collection operations | `Collection<? extends T>` |
| Need indexed access `get(index)` | `List<? extends T>` |
| Need to step through, pause, and resume on **the same traversal pass** | `Iterator<? extends T>` |
| Need a lazy processing pipeline with filter/map/reduce | `Stream<T>` from Java 8+ when appropriate |

**Design for minimal requirement:** if a method only needs for-each, accepting `Iterable<T>` is usually more flexible than forcing callers to supply a `List<T>`. However, `Iterable` does not promise `size()` or re-iterability; document explicitly if the algorithm needs to iterate over the source multiple times.

## 8. For-each vs. Manual Iterator: Choosing the Right Tool

Both remain useful:

```java
// For-each: chỉ quan tâm từng giá trị.
for (String name : names) {
    System.out.println(name);
}
```

```java
// Iterator thủ công: cần quyền điều khiển một lượt duyệt.
Iterator<String> iterator = names.iterator();

if (iterator.hasNext()) {
    String first = iterator.next();
    System.out.println(first);
}

// Sau đó có thể tiếp tục chính iterator này.
while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Prefer **for-each** when the goal is processing every element sequentially and fine-grained iterator control is unnecessary. Use a **manual Iterator** when you need to pause and resume, or remove elements via `Iterator.remove()` on supporting implementations.

### 8.1. Need Element Position?

For-each does not automatically provide an index. If a problem depends on `List` indices and needs position-based modification, an indexed loop can be clearer:

```java
for (int i = 0; i < values.size(); i++) {
    System.out.println(i + ": " + values.get(i));
}
```

However, this approach is only appropriate when the data type **has an indexed-access API** and the cost of `get(i)` meets goals (for `LinkedList`, repeated indexed access can significantly increase cost). Iterator-based for-each is usually more suitable for purely sequential traversal.

### 8.2. Can You Mutate the Loop Variable to Modify the Collection?

```java
List<String> words = new ArrayList<>(
        java.util.Arrays.asList("a", "b"));

for (String word : words) {
    word = word.toUpperCase();
}

System.out.println(words); // [a, b]
```

Reassigning `word` only changes the **loop's local variable**, not the corresponding element in the list. If the element is a **mutable object**, calling a method that changes the object's state through that reference can mutate the stored object. Those are two different operations.

## 9. Modern Utilities on `Iterable`

Java 8 added useful default methods to `Iterable` and `Iterator`. With `Catalog<E>` or `IntRange` properly implementing `iterator()`, these methods can be used directly.

### 9.1. `Iterable.forEach` — Java 8+

```java
IntRange range = new IntRange(1, 4);
range.forEach(System.out::println);
```

The output is `1`, `2`, `3` on separate lines. `forEach(Consumer<? super T>)` is a default method available since Java 8, normally equivalent to obtaining an iterator and applying the action to each element, unless an implementation defines a different execution defined in its contract.

Distinction:

- `for (T x : iterable) { ... }` is **language syntax** introduced in Java 5.
- `iterable.forEach(action)` is an **API method** added in Java 8, taking a `Consumer<? super T>`.
- Both can support sequential processing; method references/lambdas used in `forEach` also date from Java 8.

### 9.2. `Iterable.spliterator` — Java 8+

```java
java.util.Spliterator<Integer> spliterator =
        new IntRange(1, 4).spliterator();
```

`Iterable` has a default `spliterator()` method. For an `Iterable` that only implements `iterator()`, the default spliterator is built from the iterator and has few known characteristics; **parallel work splitting** may not be optimal.

If you want a Stream over an arbitrary `Iterable<T>`:

```java
import java.util.stream.StreamSupport;

long count = StreamSupport
        .stream(new IntRange(1, 4).spliterator(), false)
        .count();

System.out.println(count); // 3
```

`StreamSupport.stream(..., false)` creates a sequential stream (Java 8+). An arbitrary `Iterable` is not required to have a `stream()` method; `Collection` has its own `stream()`. Do not infer that every `Iterable` source splits efficiently for parallel streams.

In the finite `IntRange` source example, creating a Stream can be useful when filter/map/reduce are needed. If only printing elements, for-each is usually more readable.

### 9.3. When an Iterator Is Truly Needed for Very Large Data

`IntRange` generates each value **without storing the entire sequence beforehand**. An iterator only holds a `current` variable, so the extra memory per iterator is **O(1)**, while total processing steps are **O(n)**.

Conversely, if a `List<Integer>` with millions of elements is pre-built before iterating, storing the data incurs memory cost proportional to the number of elements, plus boxing and object overhead.

However, for high-frequency primitive integer processing, `Iterable<Integer>` incurs boxing/unboxing. Specialized primitive APIs like `IntStream` can be considered if measurements show this cost is significant. Being iterable with enhanced for does not by itself guarantee optimal performance for every problem.

## 10. Complete Runnable Example: Two Ways to Build an Iterable

Create the file `EnhancedForCustomDemo.java`. The version below places the two test classes as nested classes so the entire code can compile and run in one file.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public class EnhancedForCustomDemo {

    // Cách 1: Tự cài đặt Iterator cho một dãy sinh theo nhu cầu.
    static final class IntRange implements Iterable<Integer> {
        private final int startInclusive;
        private final int endExclusive;

        IntRange(int startInclusive, int endExclusive) {
            if (endExclusive < startInclusive) {
                throw new IllegalArgumentException(
                        "endExclusive must be >= startInclusive");
            }
            this.startInclusive = startInclusive;
            this.endExclusive = endExclusive;
        }

        @Override
        public Iterator<Integer> iterator() {
            return new Iterator<Integer>() {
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
            };
        }
    }

    // Cách 2: Container generic ủy quyền cho Iterator của List.
    static final class Catalog<E> implements Iterable<E> {
        private final List<E> elements;

        Catalog(Collection<? extends E> source) {
            Objects.requireNonNull(source, "source");

            List<E> copy = new ArrayList<>(source);
            this.elements = Collections.unmodifiableList(copy);
        }

        int size() {
            return elements.size();
        }

        @Override
        public Iterator<E> iterator() {
            return elements.iterator();
        }
    }

    public static void main(String[] args) {
        IntRange range = new IntRange(2, 5);

        List<Integer> collected = new ArrayList<>();
        for (int value : range) {
            collected.add(value);
        }
        System.out.println("Range: " + collected);

        int pairCount = 0;
        for (int left : range) {
            for (int right : range) {
                pairCount++;
            }
        }
        System.out.println("Pairs: " + pairCount);

        Catalog<String> catalog =
                new Catalog<>(Arrays.asList("Java", "Kotlin"));

        StringBuilder joined = new StringBuilder();
        for (String name : catalog) {
            if (joined.length() > 0) {
                joined.append(", ");
            }
            joined.append(name);
        }
        System.out.println("Catalog: " + joined);

        Iterator<Integer> iterator = range.iterator();
        while (iterator.hasNext()) {
            iterator.next();
        }

        try {
            iterator.next();
        } catch (NoSuchElementException expected) {
            System.out.println("End: NoSuchElementException");
        }
    }
}
```

Compile using a JDK supporting `--release 17`:

```sh
javac --release 17 -Xlint:unchecked,rawtypes EnhancedForCustomDemo.java
java EnhancedForCustomDemo
```

Expected output:

```text
Range: [2, 3, 4]
Pairs: 9
Catalog: Java, Kotlin
End: NoSuchElementException
```

### Output Analysis

1. `Range: [2, 3, 4]` — for-each uses the iterator produced by `IntRange.iterator()`; the upper bound `5` is excluded.
2. `Pairs: 9` — there are 3 elements in the outer loop; each inner loop creates an independent iterator and traverses all 3 elements, giving `3 × 3 = 9` pairs.
3. `Catalog: Java, Kotlin` — `Catalog<E>` still uses for-each despite not extending `Collection<E>`, by implementing `Iterable<E>`.
4. `End: NoSuchElementException` — calling `next()` after the iterator has exhausted its elements throws the exact exception type specified by the contract.
5. There are no raw types or unchecked casts in the example; the compiler preserves element types through generics.

**Example limitations:** `IntRange` accepts an ascending range and allows an empty range; `Catalog` takes a structural copy of the list. Neither example promises deep immutability of element objects or safety of concurrent operations on external mutable data sources.

## 11. Common Errors and How to Fix Them

### Error 1 — Class Has `iterator()` but Does Not Implement `Iterable`

```java
class WrongNames {
    public java.util.Iterator<String> iterator() {
        return java.util.Collections.singletonList("Java").iterator();
    }
}

// for (String name : new WrongNames()) { ... }
// Không hợp lệ: WrongNames chưa triển khai Iterable<String>.
```

Fix by adding `implements Iterable<String>` and `@Override` with the exact `iterator()` signature.

### Error 2 — Returning a Shared Iterator

```java
class WrongRange implements Iterable<Integer> {
    private final Iterator<Integer> shared =
            java.util.Arrays.asList(1, 2, 3).iterator();

    @Override
    public Iterator<Integer> iterator() {
        return shared; // Một lượt duyệt sẽ tiêu thụ trạng thái chung.
    }
}
```

The second loop may have no elements left; nested loops can yield wrong results. For re-iterable sources, return **a new iterator each time**.

Some **single-use** sources are designed differently and may be `Iterable` under their own contract. However, when publishing such an API, document this clearly and do not promise re-iterability; for normal collection or range data, allow multiple independent traversals.

### Error 3 — `next()` Returns `null` When Exhausted

```java
@Override
public Integer next() {
    if (!hasNext()) {
        return null; // SAI: không phải tín hiệu kết thúc theo hợp đồng
    }
    return current++;
}
```

Fix with `throw new NoSuchElementException();`. `null` can still be a **valid element** of another iterator, so it cannot be used as a general termination sentinel.

### Error 4 — `hasNext()` Mutates Traversal Position

```java
@Override
public boolean hasNext() {
    current++; // SAI: hỏi còn phần tử nhưng đã tiến trạng thái
    return current < endExclusive;
}
```

Fix with a pure check `return current < endExclusive;`. Only `next()` advances state.

### Error 5 — Using `Iterator` Instead of `Iterable` in for-each

```java
Iterator<Integer> iterator = new IntRange(1, 3).iterator();

// for (int number : iterator) { ... }
// Không hợp lệ: Iterator<Integer> tự nó không phải Iterable<Integer>.
```

You can use `while (iterator.hasNext())`, or keep the `IntRange` source and use for-each on the source itself.

### Error 6 — Assuming for-each Allows Automatic Element Removal

```java
for (String name : names) {
    // names.remove(name);
}
```

Modifying a mutable collection during enhanced for can invalidate the iterator. For safe removal, use `Iterator.remove()` when the implementation supports it, or `Collection.removeIf(...)` from Java 8 per the collection's contract.

### Error 7 — Thinking for-each Always Iterates in “Insertion Order”

`Iterable<T>` **does not itself mandate an iteration order**. Order is determined by the implementation:

- `List` normally iterates in index order.
- `LinkedHashSet` maintains iteration order as defined in its Javadoc, normally insertion order.
- `HashSet` **does not guarantee** a stable iteration order.
- `IntRange` here defines ascending order itself.

When order matters to a custom class's API, describe the order clearly in the contract and test that behavior.

### Error 8 — Interpreting `Iterable<T>` as “Infinitely Re-iterable”

The interface does not guarantee that a source can be iterated multiple times, is finite in size, or excludes single-pass read sources. An `Iterable` can describe a lazily generated source; if the source can be infinite, for-each will not stop automatically if `hasNext()` never returns `false`. Design appropriate bounds or stopping conditions.

### Error 9 — Assuming `Iterable<T>` Is Automatically Thread-Safe

There is no such guarantee in the `Iterable` contract. Concurrent modification, visibility, and synchronization issues must be handled according to the data structure and application requirements. Do not rely on fail-fast exceptions for synchronization.

### Error 10 — Using `Iterable<int>`

```java
// class Numbers implements Iterable<int> { ... } // Không hợp lệ.
class Numbers implements Iterable<Integer> {
    @Override
    public Iterator<Integer> iterator() {
        return java.util.Arrays.asList(1, 2).iterator();
    }
}
```

Java generics require **reference types**, so use `Integer` and autoboxing/unboxing for the primitive `int` type.

## 12. When Should You Build a Custom Iterable Instead of Using a Standard Collection?

A custom iterable class makes sense if it:

- **Represents formula-generated data**, such as `IntRange`, without needing to store all elements.
- **Encapsulates invariants or business rules**, exposing only iteration access rather than all modification operations on `List`.
- **Chooses a meaningful traversal order** for a custom data structure.
- **Hides the data representation**: clients only need `Iterable<T>`, without needing to know whether it uses an array, list, or element-generation algorithm.

If you only need a standard list of values, a standard `List<E>` or `Set<E>` is usually sufficient and already implements `Iterable<E>`. Creating a new wrapper also brings the responsibility of documenting order, mutability, null policy, performance, and iterator lifecycle.

**Cost comparison:**

| Design | Extra Memory per Iterator | Full Traversal Cost | Notes |
| --- | --- | --- | --- |
| `IntRange` generating values on demand | O(1) per iterator | O(n) | Involves boxing from `int` to `Integer` when returning |
| `Catalog<E>` with list copied at initialization | O(1) per typical iterator | O(n) | O(n) structural copy once when creating Catalog |
| Every `iterator()` copies the list again | O(n) per iterator creation | O(n) for traversal, plus O(n) for copying | Reasonable when a fresh snapshot per pass is needed, with added cost |

The complexity notations above reflect **the example structures**, not performance guarantees for every implementation or runtime environment.

## 13. Practice Exercises

### Exercise 1 — Complete `StepRange`

Write a class implementing `Iterable<Integer>` with constructor `StepRange(int startInclusive, int endExclusive, int step)`, where `step > 0`.

Requirements:

- With `new StepRange(2, 10, 3)`, for-each produces `2, 5, 8`.
- `step <= 0` must be rejected with `IllegalArgumentException`.
- `iterator()` creates a new iterator for each pass.
- `next()` throws `NoSuchElementException` when exhausted.
- Avoid overflow when stepping near `Integer.MAX_VALUE`.

**Hint for a safe implementation:** keep the internal state variable inside the iterator as type `long`, initialized with `startInclusive`, incremented by `step` using `long` arithmetic; check `current < (long) endExclusive`. Type `long` is wide enough to add two `int` values without overflowing. If needing to return an `int` value, cast back to `int` only when `current < endExclusive` still holds and the range has been validly designed.

### Exercise 2 — Choose the Right API

Given a class storing a list of names and wanting users only to read each name via for-each. Choose between:

```java
class Names implements Iterable<String> { ... }

class Names implements Iterator<String> { ... }

class Names extends ArrayList<String> { ... }
```

**Suggested answer:** Prefer `implements Iterable<String>`. It expresses **iteration** permission and does not expose modification methods or inherited collection behavior that the API does not need.

### Exercise 3 — Distinguish New Iterator vs. Shared Iterator

Given:

```java
Iterable<Integer> numbers = new IntRange(1, 4);

Iterator<Integer> first = numbers.iterator();
Iterator<Integer> second = numbers.iterator();

System.out.println(first.next());
System.out.println(first.next());
System.out.println(second.next());
```

**Answer:** `1`, `2`, `1` in order. `first` and `second` have separate traversal positions.

### Exercise 4 — Find the Contract Bug

```java
class Wrong implements Iterable<String> {
    private final java.util.List<String> items =
            java.util.Arrays.asList("A", "B");

    @Override
    public Iterator<String> iterator() {
        return new Iterator<String>() {
            int index = 0;

            @Override
            public boolean hasNext() {
                return ++index < items.size();
            }

            @Override
            public String next() {
                return items.get(index);
            }
        };
    }
}
```

Why might a for-each loop skip elements? What needs to be fixed?

**Suggested answer:** `hasNext()` is wrong because it increments `index` before checking. Fix to `return index < items.size();`; `next()` must check `hasNext()`, throw `NoSuchElementException` when exhausted, and then return `items.get(index++)`. Start `index = 0`.

### Exercise 5 — Interpret From the Caller's Perspective

A method only needs to read elements and compute a sum, without caring about the collection type. Explain why it should accept:

```java
static double sum(Iterable<? extends Number> source)
```

instead of:

```java
static double sum(ArrayList<Number> source)
```

**Suggested answer:** `Iterable<? extends Number>` accepts many sources: `List<Integer>`, `List<Double>`, `Catalog<Integer>`, or a lazily generated number source. The method only requires the iteration capability it needs while safely reading elements as `Number`.

### Exercise 6 — When Is `removeIf` Needed?

Given an `ArrayList<String>` containing `"apple"`, `"banana"`, and `"apricot"`. Requirement: remove elements starting with `"a"`.

**Answer (Java 8+):**

```java
List<String> words = new ArrayList<>(
        java.util.Arrays.asList("apple", "banana", "apricot"));

words.removeIf(word -> word.startsWith("a"));
System.out.println(words); // [banana]
```

Or use `ArrayList`'s iterator with `remove()` in a `while` loop. Do not remove directly from the list using `words.remove(...)` from inside for-each.

## 14. Checklist for Completing a Class Usable in for-each

Before putting an `Iterable<T>` class into an internal library, check:

1. **Correct interface:** the class `implements Iterable<T>` with `@Override public Iterator<T> iterator()`.
2. **Correct element type:** `T` expresses the type actually returned; no raw types or unchecked casts needed.
3. **Correct state:** each iterator manages its own position; `hasNext()` does not lose elements.
4. **Correct termination:** `next()` throws `NoSuchElementException` when exhausted.
5. **Clear modification policy:** does the iterator allow `remove()`; can data be modified during iteration?
6. **Clear re-iterability:** does each `iterator()` call create a new traversal; does the source allow iterating multiple times?
7. **Clear order and size:** in what order are elements iterated, is it finite, can elements be `null`?
8. **Clear ownership:** is collection data copied or referenced; is it deeply immutable?
9. **Clear concurrency:** is sharing the source across threads supported and under what contract?
10. **Correct target JDK:** generics/enhanced for/`Iterable` belong to Java 5; `forEach`, `spliterator`, and Stream belong to Java 8+; check the minimum version when compiling.

## Official References

1. [Java Language Specification — Java SE 25, §14.14.2 The Enhanced for Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.14.2): requirement for the source to be an array or `Iterable` and execution rules.
2. [Java SE 25 API — `Iterable<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html): `iterator()`, `forEach()`, `spliterator()`, and the contract of an iterable source.
3. [Java SE 25 API — `Iterator<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html): `hasNext()`, `next()`, `remove()`, and `forEachRemaining()`.
4. [Java SE 25 API — `NoSuchElementException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NoSuchElementException.html): exception when no more elements remain.
5. [Java SE 25 API — `Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html), [`List<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html), and [`Collections`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): implementations and ways to create unmodifiable views.
6. [Java SE 25 API — `StreamSupport`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/StreamSupport.html): converting from a spliterator to a Stream when using Java 8+.
7. [Java SE 25 API — `ConcurrentModificationException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ConcurrentModificationException.html): meaning and limits of concurrent modification detection.
8. [Java Language Specification — Java SE 25, §4.5 Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): parameterized types and wildcards.
9. [Java SE 25 — `javac`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release` and compilation check options for target JDK versions.

**Remember:** To make a custom class usable in `for (T item : source)`, implement `Iterable<T>` and return a contract-compliant `Iterator<T>`. Choose writing a custom iterator when you need to control element generation rules; choose delegating to a collection when a standard storage structure already exists. Both approaches remain practical techniques in modern Java.
