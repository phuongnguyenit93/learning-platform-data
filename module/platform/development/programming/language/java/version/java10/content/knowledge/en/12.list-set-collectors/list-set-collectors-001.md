# `Collectors.toUnmodifiableList` and Unmodifiable Results in Java

## 1. Lesson Objective

**`Collectors.toUnmodifiableList()`** is a collector added in **Java 10** inside `java.util.stream.Collectors`. It collects the elements of a `Stream` into an **unmodifiable `List`**, preserving **encounter order** if the stream has an encounter order. It remains a standard, useful API in modern Java when you need to run a processing pipeline and publish a structurally read-only result list.

The important question is not only “how to use the collector”, but also “what does **unmodifiable** mean precisely?”:

- You cannot call `add`, `remove`, `set`, `clear`, or any structural modification operation on the resulting list.
- The collector **rejects `null` elements** and throws `NullPointerException` if the stream feeds `null` into the result.
- A `List` **still allows duplicate elements**, unlike a `Set`.
- If the source has an encounter order, the collector **preserves the order**; it does not sort by default.
- An unmodifiable **list** does not mean the **element objects** inside become immutable.
- You should not rely on the concrete implementation class, object identity, or performance assumptions about the result.

This lesson distinguishes this collector from `Collectors.toList()`, `Collectors.toCollection(...)`, `Stream.toList()` (Java 16+), `List.of(...)` (Java 9+), and `List.copyOf(...)` (Java 10+), helping you choose the right API still applicable today.

### Learning Outcomes

After this lesson, you can write a Stream pipeline that produces an unmodifiable list, predict ordering and exceptions, handle `null`, protect API boundaries, use a downstream collector appropriately, and explain why unmodifiable does not mean deeply immutable.

## 2. Position in the Stream API and Standard Syntax

The method is defined in the utility class `java.util.stream.Collectors`:

~~~java
public static <T> Collector<T, ?, List<T>> toUnmodifiableList()
~~~

It **returns a `Collector`**, not a list immediately at call time. The terminal operation `Stream.collect(...)` uses that collector to build the `List<T>`.

Example:

~~~java
import java.util.List;
import java.util.stream.Collectors;

// Inside a method body:
List<String> result = List.of("java", "kotlin", "go")
        .stream()
        .filter(word -> word.length() >= 4)
        .map(String::toUpperCase)
        .collect(Collectors.toUnmodifiableList());

System.out.println(result); // [JAVA, KOTLIN]
~~~

Steps:

1. `List.of(...)` creates an ordered source.
2. `stream()` creates a Stream of `String` elements.
3. `filter(...)` retains elements matching the condition.
4. `map(...)` transforms values.
5. `collect(Collectors.toUnmodifiableList())` collects the result into an **unmodifiable `List<String>`**.
6. `println` prints in the remaining input order because the Stream has an encounter order.

With `var`, Java infers the local variable type from the `collect` result:

~~~java
var words = java.util.stream.Stream.of("A", "B")
        .collect(Collectors.toUnmodifiableList());
// words has inferred type List<String>, not ArrayList<String> by source contract.
~~~

**Do not use `var` to infer the runtime implementation class.** The inferred compile-time type is `List<String>`; the concrete implementation can change across JDKs.

## 3. “Unmodifiable” Means the Result Blocks Updates

### 3.1. Rejected Operations

After collection finishes:

~~~java
var names = java.util.stream.Stream.of("An", "Binh")
        .collect(Collectors.toUnmodifiableList());

// The following lines compile, but at runtime all throw
// UnsupportedOperationException:
// names.add("Chi");
// names.remove("An");
// names.set(0, "Chi");
// names.clear();
// names.sort(String::compareTo);
~~~

Reason: the `List` interface defines update methods. The compiler allows the calls because type `List<String>` has those methods, but the result object returned by the collector **does not support updates**. This is a **runtime error**, not a call forbidden at compile time.

Example catching the specific exception:

~~~java
try {
    names.add("Chi");
} catch (UnsupportedOperationException ex) {
    System.out.println("cannot modify");
}
~~~

When run, the program prints `cannot modify`. Catching here is only to **demonstrate behavior**; in application code, you normally should not attempt to mutate a list and rely on an exception for branching. Instead, choose the API that matches your mutable/unmodifiable requirement.

### 3.2. Read Operations Work Normally

~~~java
var names = java.util.stream.Stream.of("An", "Binh", "An")
        .collect(Collectors.toUnmodifiableList());

System.out.println(names.size());       // 3
System.out.println(names.get(0));       // An
System.out.println(names.contains("An")); // true
System.out.println(names.indexOf("An"));  // 0
~~~

You can still read, iterate, compare, and create a new Stream from the result. **Unmodifiable** does not mean the data cannot be used.

### 3.3. No Guarantees About Identity or Implementation Class

Do not write:

~~~java
// Do NOT rely on:
// names instanceof ArrayList
// names.getClass().getName().contains("ImmutableCollections")
// names == anotherResult
~~~

The collector specification promises **unmodifiable list behavior** and **encounter order**; it does not promise a concrete implementation class, allocation count, instance reuse, or fixed performance characteristics. In tests, use `equals`, `size`, `get`, and verify documented behaviors.

## 4. Encounter Order: Which Order Is Preserved?

### 4.1. Ordered List Streams

With a `List` source, a normal Stream has an **encounter order** (the order in which source elements are encountered). The collector preserves that order:

~~~java
var result = java.util.List.of("C", "A", "B")
        .stream()
        .collect(Collectors.toUnmodifiableList());

System.out.println(result); // [C, A, B]
~~~

The collector **does not sort automatically**. If you want a sorted result, use `sorted()` before collecting:

~~~java
var sorted = java.util.List.of("C", "A", "B")
        .stream()
        .sorted()
        .collect(Collectors.toUnmodifiableList());

System.out.println(sorted); // [A, B, C]
~~~

Do not call `result.sort(...)` **after** collecting, because `sort` is an update operation and is rejected.

### 4.2. `filter` and `map` Preserve Order in an Ordered Pipeline

~~~java
var result = java.util.List.of("a", "bb", "ccc", "dddd")
        .stream()
        .filter(s -> s.length() >= 2)
        .map(String::toUpperCase)
        .collect(Collectors.toUnmodifiableList());

System.out.println(result); // [BB, CCC, DDDD]
~~~

These steps do not discard encounter order. The result keeps the exact order of elements remaining after filtering and transformation.

### 4.3. Unordered Sources: Do Not Guess Element Positions

A `HashSet` **does not guarantee** an encounter order. If you obtain a Stream from a `HashSet` or call `unordered()` without establishing an explicit order afterward, do not write tests expecting the `toUnmodifiableList` result to always have a specific order.

~~~java
var source = new java.util.HashSet<>(java.util.Set.of("A", "B", "C"));
var result = source.stream()
        .collect(Collectors.toUnmodifiableList());

// result contains A, B, C, but do not assert a specific position for each element.
~~~

If order matters, use a source with a well-defined order, or apply `sorted(...)` before the collector.

### 4.4. Parallel Streams Can Still Preserve Order

With an **ordered stream**, the collector still preserves encounter order even when processing in parallel:

~~~java
var numbers = java.util.stream.IntStream.rangeClosed(1, 5)
        .parallel()
        .boxed()
        .collect(Collectors.toUnmodifiableList());

System.out.println(numbers); // [1, 2, 3, 4, 5]
~~~

Tasks in `parallel()` may run in different orders, but the result of a pipeline with an encounter order still preserves the source order. Do not use a particular output from `parallelStream()` as proof that the work ran sequentially.

If a pipeline changes ordered/unordered characteristics, examine the semantics of the entire pipeline, not just the collector name.

## 5. Lists Allow Duplicates: Unlike Sets

A `List` keeps **all input elements**, including duplicate values:

~~~java
var values = java.util.stream.Stream.of("java", "java", "kotlin")
        .collect(Collectors.toUnmodifiableList());

System.out.println(values);      // [java, java, kotlin]
System.out.println(values.size()); // 3
~~~

`toUnmodifiableList` **does not remove duplicates**. If you need to deduplicate by `equals` in an ordered pipeline, you can add `distinct()`:

~~~java
var distinct = java.util.stream.Stream.of("java", "java", "kotlin")
        .distinct()
        .collect(Collectors.toUnmodifiableList());

System.out.println(distinct); // [java, kotlin]
~~~

`Collectors.toUnmodifiableSet()` has also existed since Java 10, but that is a collector for **`Set`**, with a different contract for duplicates and ordering. Do not replace `toUnmodifiableList` with `toUnmodifiableSet` if position or occurrence count carries business meaning.

**Business example:** a list of transaction events must keep every occurrence, even if two transactions share the same label. Using a Set to deduplicate could drop valid records. Choose the structure according to the meaning of the data.

## 6. `null`: An Important Distinction

According to the Javadoc, `Collectors.toUnmodifiableList()` **does not accept `null` elements**. If a Stream passes a `null` value to the collector, collecting throws `NullPointerException`.

### 6.1. Failing Example

~~~java
import java.util.Arrays;
import java.util.stream.Collectors;

// Inside a method body:
var input = Arrays.asList("A", null, "B");

// The following lines compile, but throw NullPointerException at runtime:
// var output = input.stream()
//         .collect(Collectors.toUnmodifiableList());
~~~

The Stream itself does not need to be `null`; a single **`null` element** reaching the collector is enough to cause the error.

**Distinction:** if variable `input == null`, calling `input.stream()` already throws an NPE **before** the collector is invoked. That is a different error from the collector receiving a `null` element.

### 6.2. Filtering Out `null` Before Collecting

~~~java
var input = java.util.Arrays.asList("A", null, "B");

var filtered = input.stream()
        .filter(java.util.Objects::nonNull)
        .collect(Collectors.toUnmodifiableList());

System.out.println(filtered); // [A, B]
~~~

This approach fits if business rules define “skip empty/missing records”. **Trade-off:** element count and indices change. If position is meaningful, filtering can corrupt data semantics.

### 6.3. Replacing `null` with an Intentional Value

~~~java
var input = java.util.Arrays.asList("A", null, "B");

var normalized = input.stream()
        .map(value -> value == null ? "(missing)" : value)
        .collect(Collectors.toUnmodifiableList());

System.out.println(normalized); // [A, (missing), B]
~~~

Using a placeholder string must be clearly specified. If `"(missing)"` could collide with a real value, use a data model with an explicit missing state instead of silently substituting.

### 6.4. `map` Can Also Produce `null`

Even when the source contains no `null`, a transformation step can still produce `null` elements:

~~~java
var input = java.util.List.of("A", "unknown", "B");

// Intentionally illustrating the error:
// var output = input.stream()
//         .map(value -> value.equals("unknown") ? null : value)
//         .collect(Collectors.toUnmodifiableList());
~~~

The snippet above throws NPE when collecting. When you need to filter out missing values, place `filter(Objects::nonNull)` **after** the `map` step that can produce `null`.

### 6.5. Do Not Rely on NPE Timing or Message

The API promises to throw `NullPointerException` when the collector encounters a `null` value; tests should not require matching stack trace details, JDK messages, or internal *accumulation/finisher* phase details. Those details may vary by implementation.

For business systems that must report exactly where corrupt data occurred, validate with contextual errors before collecting or preserve source indices/records in an appropriate data type.

## 7. An Unmodifiable List Is Not Deeply Immutable

A `List` that disallows **structural** updates can still hold **mutable elements**.

Example:

~~~java
class Note {
    private String title;

    Note(String title) {
        this.title = title;
    }

    void rename(String next) {
        title = next;
    }

    String title() {
        return title;
    }
}
~~~

Inside a method:

~~~java
var note = new Note("draft");
var result = java.util.stream.Stream.of(note)
        .collect(Collectors.toUnmodifiableList());

note.rename("edited");
System.out.println(result.get(0).title()); // edited
~~~

The `result` list disallows `add` or `set`, yet still references **the exact original `note` object**. When that object mutates its state, the data observed through the list also changes.

There are two layers of responsibility:

1. **List structure:** `toUnmodifiableList` protects against mutation via the mutator methods of the resulting list.
2. **Element state:** the designer of the `Note` type is responsible for mutability, copying, validation, and ownership.

`toUnmodifiableList` **does not automatically deep-copy, clone elements, or turn an `ArrayList` inside each element into an immutable one**.

### 7.1. When Can the Result Be Considered Value-Immutable?

If the list contains only immutable elements such as `String` or properly designed immutable values, the resulting list can be treated as immutable in terms of **observable state**. If it contains mutable elements, you cannot draw that conclusion.

A record containing a mutable component does not deep-freeze itself either:

~~~java
record Row(String id, java.util.List<String> tags) {}
~~~

`Row` does not automatically copy `tags`. If you want the record to hold a safe snapshot, make a defensive copy:

~~~java
record SafeRow(String id, java.util.List<String> tags) {
    public SafeRow {
        tags = java.util.List.copyOf(tags);
    }
}
~~~

These record definitions are standalone examples. `List.copyOf` only protects the list structure; if the component contains mutable elements, deep checks are still needed depending on requirements.

## 8. Collect Result Differs from a View of the Source

A `toUnmodifiableList` result **is not an unmodifiable view reading through the source collection**. Once the collect pipeline completes, the structure of the resulting list does not automatically reflect elements added to or removed from the source afterward.

~~~java
var source = new java.util.ArrayList<>(java.util.List.of("A", "B"));
var snapshot = source.stream()
        .collect(Collectors.toUnmodifiableList());

source.add("C");
System.out.println(snapshot); // [A, B]
~~~

Contrast with:

~~~java
var source = new java.util.ArrayList<>(java.util.List.of("A", "B"));
var view = java.util.Collections.unmodifiableList(source);

source.add("C");
System.out.println(view); // [A, B, C]
~~~

Both values reject updates through the returned reference itself, but:

- **Collector:** freezes the structure of elements that passed through the pipeline; it is not a live view of the source.
- **`Collections.unmodifiableList`:** wraps a *backing list* and can reflect changes that a caller makes directly on the backing list.

In both cases, if elements are shared mutable objects, element state can still change. This distinction is about **list membership/element positions**, not deep copying.

**Concurrency note:** if the source collection is modified concurrently while the Stream is traversing it, `collect` does not automatically make that operation an atomic snapshot; errors or inconsistent results may occur depending on the source and synchronization protocol. Protect the input before starting the pipeline if you need a consistent snapshot.

## 9. Accurate Comparison with Similar APIs

Here is a reference table when choosing in modern Java code:

| API | Available since | Guaranteed unmodifiable result? | `null` policy | When to use |
| --- | --- | --- | --- | --- |
| `stream.collect(Collectors.toUnmodifiableList())` | **Java 10** | **Yes** | **Rejects `null`**, throws NPE | Finalize Stream result into an unmodifiable, null-free List. |
| `stream.collect(Collectors.toList())` | Java 8 | **No guarantee** whether modifiable or unmodifiable | No null-free guarantee like `toUnmodifiableList` | Just need a List without depending on mutability. |
| `stream.collect(Collectors.toCollection(ArrayList::new))` | Java 8 | Creates a mutable `ArrayList` | Per `ArrayList` contract | Need further modification after collecting. |
| `stream.toList()` | **Java 16** | **Yes** | Does not reject `null` like the collector above; in JDK 17+ examples can retain `null` | Concise syntax, need an unmodifiable List, accept source element policy. |
| `List.of(elements...)` | Java 9 | **Yes** | Does not accept `null` | Elements are already known at creation site. |
| `List.copyOf(existingCollection)` | **Java 10** | **Yes** | Source and elements must be non-`null` | Already have a Collection and want a snapshot. |
| `Collections.unmodifiableList(backing)` | Long-standing API, still usable | **Yes**, via view | Backing list may contain `null` | Want a live read-only view backed by the source. |

**Remember:** despite both containing `toList`, **`Collectors.toList()` is different from `Stream.toList()`**.

### 9.1. `Collectors.toList()` Does Not Guarantee Mutability

~~~java
var result = java.util.stream.Stream.of("A", "B")
        .collect(Collectors.toList());
~~~

The Javadoc does not guarantee list type, mutability, serialization, or thread safety. Even though on a current JDK the result might be an `ArrayList`, **do not write business code that depends on that**. If you need a mutable `ArrayList`:

~~~java
var editable = java.util.stream.Stream.of("A", "B")
        .collect(Collectors.toCollection(java.util.ArrayList::new));

editable.add("C"); // valid
~~~

If you need an unmodifiable list with `null` rejected, use `toUnmodifiableList()`.

### 9.2. `Stream.toList()` Is Not a Collector

~~~java
var result = java.util.stream.Stream.of("A", "B").toList();
~~~

This is a **terminal method** on the `Stream` interface, available since Java 16, returning an unmodifiable List. It does not use `collect(Collectors...)` syntax.

A case highlighting the data policy difference:

~~~java
var withNull = java.util.Arrays.asList("A", null, "B");

var byStreamMethod = withNull.stream().toList();
// On modern JDK 17+: [A, null, B]

// The lines below throw NullPointerException:
// var byCollector = withNull.stream()
//         .collect(Collectors.toUnmodifiableList());
~~~

Do not mechanically swap these two approaches if the stream can produce `null`. **Choose based on the contract you must guarantee**, not just concise syntax or similar names.

### 9.3. `List.copyOf` When Input Is Already a Collection

~~~java
var source = java.util.List.of("A", "B");
var copy = java.util.List.copyOf(source);
~~~

`List.copyOf` does not need a Stream if the goal is only to freeze the contents of an existing Collection. It rejects a `null` source or `null` elements. When the source is already an eligible unmodifiable List, the runtime may reuse the instance; do not treat reference equality as part of the contract.

Do not add an unnecessary Stream just to copy a list without any filtering or transformation. Conversely, when you need `filter`, `map`, `sorted`, the collector fits the pipeline.

### 9.4. Is `Collectors.collectingAndThen(...)` Still Needed?

`collectingAndThen(downstream, finisher)` remains a valid and useful API for applying a final step to a collector result. But if the **sole** purpose is creating an unmodifiable List, `Collectors.toUnmodifiableList()` usually expresses the intent more clearly:

~~~java
var direct = java.util.stream.Stream.of("A", "B")
        .collect(Collectors.toUnmodifiableList());
~~~

Do not replace every `collectingAndThen(...)` pipeline with this collector without checking `null` handling, collection type, work done in the finisher, or live-view vs. snapshot semantics of the original code.

## 10. Downstream Collectors: Which Part Is Actually Unmodifiable?

Collectors can be nested. For example, grouping strings by length:

~~~java
var grouped = java.util.stream.Stream.of("a", "bb", "cc")
        .collect(Collectors.groupingBy(
                String::length,
                Collectors.toUnmodifiableList()
        ));

System.out.println(grouped.get(2)); // [bb, cc]
~~~

This is a `Map<Integer, List<String>>`. **Each group's List value** is created with `toUnmodifiableList`, so it cannot be modified:

~~~java
// grouped.get(2).add("dd"); // UnsupportedOperationException
~~~

However, **the Map itself returned by `groupingBy` is not promised by the inner collector to be unmodifiable**. Do not conclude that the entire nested structure is immutable just because the List values are unmodifiable.

If you truly need to freeze the outer Map (while the element Lists are already frozen), you can use:

~~~java
var frozenGroups = java.util.Map.copyOf(grouped);
~~~

This prevents adding/removing mappings on the Map, while each List value is already unmodifiable. If the elements inside the Lists are mutable, deep immutability is still not achieved.

### 10.1. Combining `mapping` and `toUnmodifiableList`

~~~java
record User(String name) {}

var users = java.util.List.of(new User("An"), new User("Binh"));

var names = users.stream()
        .collect(Collectors.mapping(
                User::name,
                Collectors.toUnmodifiableList()
        ));

System.out.println(names); // [An, Binh]
~~~

This is another downstream form, useful inside `groupingBy` or `partitioningBy`. In a simple pipeline, `map(User::name).collect(Collectors.toUnmodifiableList())` is usually easier to read. Both follow the target collector's non-`null` policy.

## 11. Order, Duplicates, and Transformation Results

A common task: read data, normalize, filter out short/empty entries, and return an unmodifiable list.

~~~java
var source = java.util.List.of(" java ", "go", " java ", "rust");

var names = source.stream()
        .map(String::trim)
        .filter(s -> s.length() >= 4)
        .map(String::toUpperCase)
        .collect(Collectors.toUnmodifiableList());

System.out.println(names); // [JAVA, JAVA, RUST]
~~~

Analysis:

- `map(String::trim)` turns `" java "` into `"java"`.
- `filter(...)` drops `"go"` because its length is insufficient.
- `map(String::toUpperCase)` normalizes the remaining words.
- `toUnmodifiableList` **keeps both** `"JAVA"` elements, because List does not remove duplicates.
- The order remains the order of elements passing through the ordered stream.

If business rules require no duplicates:

~~~java
var distinctNames = source.stream()
        .map(String::trim)
        .filter(s -> s.length() >= 4)
        .map(String::toUpperCase)
        .distinct()
        .collect(Collectors.toUnmodifiableList());

System.out.println(distinctNames); // [JAVA, RUST]
~~~

If business rules need the result in alphabetical order:

~~~java
var sortedNames = source.stream()
        .map(String::trim)
        .filter(s -> s.length() >= 4)
        .map(String::toUpperCase)
        .sorted()
        .collect(Collectors.toUnmodifiableList());

System.out.println(sortedNames); // [JAVA, JAVA, RUST]
~~~

You must decide on **sorting, deduplicating, and filtering** in the pipeline before collecting, because the list structure is closed after collection.

## 12. Complete, Runnable Java 17+ Program

Create the file **`UnmodifiableListCollectorDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class UnmodifiableListCollectorDemo {
    static final class Note {
        private String label;

        Note(String label) {
            this.label = label;
        }

        void rename(String value) {
            this.label = value;
        }

        String label() {
            return label;
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<>(List.of(" java ", "go", " java ", "rust"));
        var result = source.stream()
                .map(String::trim)
                .filter(s -> s.length() >= 4)
                .map(String::toUpperCase)
                .collect(Collectors.toUnmodifiableList());
        System.out.println("result=" + result);

        source.add("new");
        System.out.println("after source add=" + result);

        try {
            result.add("KOTLIN");
        } catch (UnsupportedOperationException ex) {
            System.out.println("add blocked");
        }
        try {
            result.set(0, "X");
        } catch (UnsupportedOperationException ex) {
            System.out.println("set blocked");
        }

        var valuesWithNull = Arrays.asList("A", (String) null, "B");
        try {
            valuesWithNull.stream().collect(Collectors.toUnmodifiableList());
        } catch (NullPointerException ex) {
            System.out.println("null rejected");
        }

        var cleaned = valuesWithNull.stream()
                .filter(Objects::nonNull)
                .collect(Collectors.toUnmodifiableList());
        System.out.println("cleaned=" + cleaned);
        System.out.println("Stream.toList=" + valuesWithNull.stream().toList());

        var note = new Note("draft");
        var notes = Stream.of(note).collect(Collectors.toUnmodifiableList());
        note.rename("edited");
        System.out.println("mutable element=" + notes.get(0).label());

        var parallel = IntStream.rangeClosed(1, 5)
                .parallel()
                .boxed()
                .collect(Collectors.toUnmodifiableList());
        System.out.println("parallel ordered=" + parallel);

        var mutable = Stream.of("one", "two")
                .collect(Collectors.toCollection(ArrayList::new));
        mutable.add("three");
        System.out.println("mutable result=" + mutable);

        var grouped = Stream.of("a", "bb", "cc")
                .collect(Collectors.groupingBy(
                        String::length, Collectors.toUnmodifiableList()));
        System.out.println("group length 2=" + grouped.get(2));
        try {
            grouped.get(2).add("dd");
        } catch (UnsupportedOperationException ex) {
            System.out.println("group value blocked");
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 UnmodifiableListCollectorDemo.java
java UnmodifiableListCollectorDemo
~~~

**Exact stdout:**

~~~text
result=[JAVA, JAVA, RUST]
after source add=[JAVA, JAVA, RUST]
add blocked
set blocked
null rejected
cleaned=[A, B]
Stream.toList=[A, null, B]
mutable element=edited
parallel ordered=[1, 2, 3, 4, 5]
mutable result=[one, two, three]
group length 2=[bb, cc]
group value blocked
~~~

### 12.1. Explanation of Each Output

1. **`result`:** the pipeline trimmed, filtered by length, and uppercased; the collector kept the order and retained both identical `JAVA` values.
2. **`after source add`:** adding `"new"` to `source` after collecting does not change `result`. `result` is not a live view of the source.
3. **`add blocked` / `set blocked`:** the resulting `List` rejects adding an element or replacing at an index.
4. **`null rejected`:** the collector rejects the `null` element and throws NPE.
5. **`cleaned`:** filtering `null` before collecting yields `[A, B]`.
6. **`Stream.toList`:** the Java 16+ method returns an unmodifiable List; the JDK 17+ example keeps `null` in the list instead of applying the collector's NPE rule.
7. **`mutable element`:** the `Note` object itself can still change; structural unmodifiability is *shallow*.
8. **`parallel ordered`:** the Stream from `IntStream.rangeClosed` has an encounter order; `parallel()` does not lose the order in the collector result.
9. **`mutable result`:** `Collectors.toCollection(ArrayList::new)` creates a concrete `ArrayList` that allows `add`.
10. **`group length 2` / `group value blocked`:** the downstream collector creates unmodifiable group lists; do not assume the outermost Map is unmodifiable.

The program is designed not to depend on `HashSet` iteration order, number/date localization, thread contention, or JDK implementation class names. Exceptions are caught by **exception type**, not by runtime message.

## 13. Common Mistakes and How to Fix Them

| Wrong Assumption or Bug | Consequence | How to Handle |
| --- | --- | --- |
| “`Collectors.toUnmodifiableList` is a method that immediately returns a List.” | Confusing a Collector with a terminal operation. | Use `stream.collect(Collectors.toUnmodifiableList())`. |
| “The result is a List, so `add` and `set` work.” | `UnsupportedOperationException` at runtime. | Update inside the pipeline or choose a mutable collector. |
| “`toUnmodifiableList` sorts automatically.” | Order is not as intended. | Apply `sorted()` before collecting. |
| “Every Stream has an encounter order.” | Tests relying on order from an unordered source fail. | Use an ordered source or sort explicitly. |
| “The list collector automatically removes duplicates.” | Unexpected record count. | Keep duplicates if business rules require; use `distinct()` when deduplication is needed. |
| “The collector automatically skips `null` elements.” | `NullPointerException` when collecting. | `filter(Objects::nonNull)` or an intentional default rule. |
| “`Stream.toList()` and `Collectors.toUnmodifiableList()` are always identical.” | Difference in `null` policy. | Check inputs and choose the right contract. |
| “`Collectors.toList()` always creates a mutable `ArrayList`.” | Code depends on implementation details. | When mutability is explicitly needed, use `toCollection(ArrayList::new)`. |
| “An unmodifiable list holds immutable objects.” | Element objects can still mutate. | Use immutable elements or defensive copies before collecting. |
| “`groupingBy(..., toUnmodifiableList())` makes the entire Map immutable.” | The outer Map can still be modified. | Freeze the Map additionally if needed; distinguish each level. |
| “`parallel()` always produces random order.” | Wrong inference about result encounter order. | Ordered stream + ordered collector still preserves encounter order. |
| “You can use `result.getClass()` to determine the API contract.” | Brittle across JDK upgrades. | Rely on the Javadoc, not internal classes. |
| “You can mutate the source concurrently while the Stream collects because the result is unmodifiable.” | Can cause races, errors, or inconsistent results. | Ensure the source is stable and safe during traversal. |

## 14. Choosing a Collector in Production Code

### 14.1. Returning Data from a Service

Suppose a service wants to return a list of valid names without letting callers modify the returned list's contents:

~~~java
static List<String> normalizedNames(List<String> raw) {
    java.util.Objects.requireNonNull(raw, "raw");

    return raw.stream()
            .filter(java.util.Objects::nonNull)
            .map(String::trim)
            .filter(name -> !name.isEmpty())
            .collect(Collectors.toUnmodifiableList());
}
~~~

The method above:

- Rejects a **`null` source reference itself** via explicit validation.
- Skips **`null` elements** as an intentionally chosen policy (not the collector's default).
- Normalizes and drops empty strings.
- Returns a List whose structure cannot be modified via the returned reference.
- Because elements are immutable `String`s, the resulting values are also more stable than a List holding mutable objects.

If every element is a mandatory business code, **filtering `null` could silently drop data**; in that case, validate to report an error instead of creating a snapshot.

### 14.2. When Further Mutable Processing Is Needed

If callers need to add or remove items:

~~~java
static ArrayList<String> editableNames(List<String> raw) {
    return raw.stream()
            .map(String::trim)
            .collect(Collectors.toCollection(ArrayList::new));
}
~~~

The returned `ArrayList` is mutable. Do not collect into an unmodifiable List and then try `add`, catch the error, and rebuild the list unless the workflow genuinely requires two distinct stages.

### 14.3. When You Only Need an Unmodifiable Result on Java 16+

If you **do not need** downstream collector capabilities, `stream.toList()` can be a concise option:

~~~java
var result = java.util.stream.Stream.of("A", "B")
        .map(String::toLowerCase)
        .toList();
~~~

Keep in mind the different `null` policy compared to `Collectors.toUnmodifiableList()`. **Do not assume** the shorter method also guarantees null-freeness.

### 14.4. Choose Based on Contract Rather Than Guessed Benchmarks

Do not claim `toUnmodifiableList()` is definitely faster or slower than `Stream.toList()` or `List.copyOf` across all JDKs and data sizes. Differences also depend on the pipeline, element count, collector, parallel mode, and implementation. First choose the method that expresses the right **data rules**; if performance matters, measure with benchmarks on realistic workloads.

## 15. Practice with Answers

**Question 1.** Predict the output:

~~~java
var names = java.util.stream.Stream.of("A", "A", "B")
        .collect(Collectors.toUnmodifiableList());
System.out.println(names.size());
System.out.println(names);
~~~

**Answer:** Prints `3` and `[A, A, B]` because List keeps duplicate elements and the source Stream is ordered.

**Question 2.** When calling `names.add("C")` after collecting, does the error occur at compile time or runtime?

**Answer:** The statement compiles validly, but at runtime throws `UnsupportedOperationException` because the resulting list is unmodifiable.

**Question 3.** With `Arrays.asList("A", null)`, does the collector silently skip `null`?

**Answer:** No. `toUnmodifiableList` throws `NullPointerException`. If you want to drop missing values, place `filter(Objects::nonNull)` before the collector after considering the business impact.

**Question 4.** Why does `Stream.of("B", "A").sorted().collect(...)` return `[A, B]` even though the collector is not a sorting method?

**Answer:** `sorted()` changes the encounter order of the pipeline. The collector simply collects according to the encounter order of the Stream passed to it.

**Question 5.** Should you replace `Collectors.toUnmodifiableList()` with `Collectors.toList()` just because on your machine `toList()` returns an `ArrayList`?

**Answer:** No. `Collectors.toList()` does not guarantee unmodifiability or mutability. Change only when requirements genuinely change; if you explicitly need a mutable list, use `toCollection(ArrayList::new)`.

**Question 6.** Are `Stream.toList()` and `Collectors.toUnmodifiableList()` identical regarding mutability of the result?

**Answer:** Both return an unmodifiable List; an important difference is that the collector **forbids `null` elements**, whereas `Stream.toList()` has no equivalent `null` prohibition and in Java 17+ examples can retain `null`.

**Question 7.** An unmodifiable `List<Note>` is created by the collector. Can a `Note` element still be renamed?

**Answer:** Yes, if `Note` itself is mutable and a caller still holds a reference. The collector does not deep-copy or freeze elements.

**Question 8.** With `groupingBy(key, toUnmodifiableList())`, is the entire Map already protected against `put`?

**Answer:** That cannot be assumed. The inner collector protects **each group's List**. If you want the outermost Map to be unmodifiable as well, apply an appropriate Map-freezing step such as `Map.copyOf(grouped)`, while also considering element types.

**Question 9.** Does a parallel Stream from `IntStream.rangeClosed(1,5)` guarantee `[1,2,3,4,5]` when collected with this method?

**Answer:** Yes, for an ordered pipeline like the example, because the collector preserves encounter order. Parallel task scheduling does not define the order of the resulting list.

**Question 10.** If you want to call `add` on the output after collecting, which API should you choose?

**Answer:** `Collectors.toCollection(ArrayList::new)` when you need a mutable `ArrayList`. Do not use `toUnmodifiableList` and then mutate the result.

## 16. Checklist Before Using `toUnmodifiableList`

- [ ] I need a **List** (preserving order and duplicates), not a Set.
- [ ] I genuinely want the result to be **structurally unmodifiable** after the terminal operation.
- [ ] I know whether the source has an encounter order; if a strict order is required, I sorted or chose an ordered source.
- [ ] I know which pipeline steps can produce `null`; I have decided to reject/filter/default per business rules.
- [ ] I distinguish `Collectors.toList` from `Stream.toList` and `Collectors.toUnmodifiableList`.
- [ ] If mutability is needed, I use `toCollection(ArrayList::new)` rather than relying on an implementation class.
- [ ] If I want to remove duplicates, I do so **before collecting** using `distinct()` or an appropriate rule.
- [ ] I do not expect the collector to **deep-copy** element objects.
- [ ] I do not return an internal mutable collection or live view when the API requires a stable snapshot.
- [ ] With downstream collectors, I have checked **each structural level** that must be unmodifiable.
- [ ] I do not use runtime class, object identity, or guessed benchmarks as design assumptions.
- [ ] If the source can be updated concurrently, I ensure the source is stable/synchronized while the Stream executes.

## 17. Official References

1. [Java SE 26 — `Collectors` Javadoc](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): describes `toUnmodifiableList`, `toList`, `toCollection`, `groupingBy`, and downstream collectors; `toUnmodifiableList` has existed since Java 10, preserves encounter order, and rejects `null`.
2. [Java SE 26 — `Stream` Javadoc](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): terminal `collect`, `toList` since Java 16, encounter order, parallel streams, and non-interference rules.
3. [Java SE 26 — `List` Javadoc](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html): unmodifiable List contract, `null` element policy of `List.of`/`copyOf`, shallow immutability, and value-based factory instances.
4. [Java SE 26 — `Collection` Javadoc](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collection.html): distinguishing unmodifiable collections, immutable elements, and unmodifiable views.
5. [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): guidance on choosing unmodifiable factories and collectors from Streams.
6. [Java SE 10 — `Collectors.toUnmodifiableList`](https://docs.oracle.com/javase/10/docs/api/java.base/java/util/stream/Collectors.html): confirms the feature was introduced in Java 10 and its original behavior continues to be supported.

**Conclusion:** `Collectors.toUnmodifiableList()` is the way to finalize a Stream output into a **List that preserves encounter order and duplicates, cannot be structurally modified, and rejects `null`**. It does not deep-copy element objects and does not guarantee a concrete implementation class. Choose among it, `Stream.toList()`, `Collectors.toCollection(...)`, and `List.copyOf(...)` based on the **data contract** rather than method names alone.