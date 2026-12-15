# boxed() and mapToObj() in Primitive Streams (Java 8+)

## 1. Objective: Converting from a Stream of Primitive Values to a Stream of Objects

Java provides three main **primitive streams**: **IntStream**, **LongStream**, and **DoubleStream**. They process **int**, **long**, and **double** values directly and provide operations like **sum()**, **average()**, **min()**, and **max()** without converting each value into a wrapper object.

However, when you need to build a **List<Integer>**, group with **Collectors.groupingBy(...)**, format display **String** values, or construct domain objects from integers, you must convert to a **Stream<T>** of objects. The two central methods are:

- **boxed()**: converts each primitive value to its exact wrapper type, e.g., **int -> Integer**. The purpose is to preserve the numeric value while switching to **Stream<Integer>**.
- **mapToObj(mapper)**: applies a user-defined transformation function to each primitive value and returns a **Stream<U>**; U can be **String**, **Integer**, **Long**, a domain record/class, or another reference type.

After this lesson, you will accurately distinguish these two APIs; track the type at every pipeline stage; convert to Lists/Maps/arrays; and understand boxing/unboxing, null, ordering, performance, and common mistakes.

Both **boxed()** and **mapToObj()** have existed since Java 8 and remain valid, maintained APIs in modern Java. The main examples are written to be Java 8-compatible and run on JDK 17+.

## 2. How Do Primitive Streams Differ from Object Streams?

| Stream kind | Element type handled by API | Creation example | Useful operations |
| --- | --- | --- | --- |
| IntStream | int | IntStream.rangeClosed(1, 3) | sum(), average(), map(IntUnaryOperator) |
| LongStream | long | LongStream.of(2L, 4L) | sum(), average(), map(LongUnaryOperator) |
| DoubleStream | double | DoubleStream.of(1.5, 2.5) | sum(), average(), map(DoubleUnaryOperator) |
| Stream<T> | reference object T | Stream.of("A", "B") | collect(Collector), map(Function), groupingBy via collect |

With **IntStream.of(1, 2, 3)**, elements passed to lambdas have type **int**. With **Stream<Integer>**, elements are **Integer** objects, which work with generic APIs requiring reference types.

**Java has no Stream<int> or List<int>.** Java generics use reference types, so when **Stream<Integer>** is needed we use **boxed()** or **mapToObj(...)**. Java also has no dedicated standard Stream specializations for boolean, byte, short, char, or float; the three primitive streams in this package are int, long, and double.

Transformation diagram:

~~~text
IntStream        -- boxed() ------------------> Stream<Integer>
        \ 
         \------ mapToObj(int -> U) ----------> Stream<U>

LongStream       -- boxed() ------------------> Stream<Long>
                 -- mapToObj(long -> U) ------> Stream<U>

DoubleStream     -- boxed() ------------------> Stream<Double>
                 -- mapToObj(double -> U) ----> Stream<U>
~~~

Both transformations are **intermediate operations**: they build a new pipeline without collecting results or immediately processing all elements. Terminal operations such as **collect**, **toArray**, **forEach**, or **count** trigger processing when needed.

## 3. API Signatures and Return Types

In the current Java Stream API, the methods have the following core signatures:

| Source | Method | Return type |
| --- | --- | --- |
| IntStream | boxed() | Stream<Integer> |
| LongStream | boxed() | Stream<Long> |
| DoubleStream | boxed() | Stream<Double> |
| IntStream | <U> mapToObj(IntFunction<? extends U>) | Stream<U> |
| LongStream | <U> mapToObj(LongFunction<? extends U>) | Stream<U> |
| DoubleStream | <U> mapToObj(DoubleFunction<? extends U>) | Stream<U> |

The mapper functional interfaces accept the corresponding primitive: **IntFunction** accepts int, **LongFunction** accepts long, and **DoubleFunction** accepts double; they return an object of type U. Inputs do not need to be boxed into Integer/Long/Double just to invoke the mapper.

Standalone expression-level examples:

~~~java
Stream<Integer> a = IntStream.of(1, 2, 3).boxed();
Stream<Long> b = LongStream.of(4L, 5L).boxed();
Stream<Double> c = DoubleStream.of(1.5, 2.5).boxed();

Stream<String> labels = IntStream.of(1, 2, 3)
        .mapToObj(n -> "ID-" + n);

Stream<Integer> alsoBoxed = IntStream.of(1, 2, 3)
        .mapToObj(Integer::valueOf);
~~~

In this illustration, **Stream**, **IntStream**, **LongStream**, and **DoubleStream** must be imported from **java.util.stream**.

**boxed()** directly expresses the intent "convert to wrapper". **mapToObj(Integer::valueOf)** produces the corresponding Integer values with the same return type, but expresses it via a user-supplied mapping. When only the corresponding wrapper is needed, **boxed()** is usually chosen because it is clearer.

**mapToObj(n -> n)** can also produce **Stream<Integer>** thanks to Java autoboxing during return-type inference. However, it is still a mapping operation; if the sole goal is boxing, **boxed()** conveys the intent better.

## 4. Understanding boxed() Correctly: It Does Not Produce a List or Array

**IntStream.boxed()** creates a **Stream<Integer>**, not a **List<Integer>**, **Integer[]**, or materialized collection.

~~~java
// This line only constructs an object Stream pipeline.
Stream<Integer> stream = IntStream.rangeClosed(1, 4).boxed();

// collect actually builds the list.
List<Integer> numbers = stream.collect(Collectors.toList());
// [1, 2, 3, 4]
~~~

**Do not reuse a stream** after a terminal operation has executed. If you need multiple results from the same source, create a new pipeline from the source.

Ways to terminate a pipeline after boxing:

~~~java
List<Integer> numbers = IntStream.rangeClosed(1, 4)
        .boxed()
        .collect(Collectors.toList());

Set<Integer> unique = IntStream.of(2, 2, 3)
        .boxed()
        .collect(Collectors.toSet());

Integer[] array = IntStream.rangeClosed(1, 4)
        .boxed()
        .toArray(Integer[]::new);
~~~

Explanation:

- **toList** via **Collectors.toList()** collects Integers into a List, though this Collector API **makes no guarantees about the concrete List type or mutability** of the result. If a mutable List is strictly required, use **Collectors.toCollection(ArrayList::new)**.
- **toSet()** removes duplicate Integer values per equals/hashCode; Set iteration order is not guaranteed.
- **toArray(Integer[]::new)** creates a runtime array of type Integer[].

On Java 16+, you can also write:

~~~java
List<Integer> numbers = IntStream.rangeClosed(1, 4)
        .boxed()
        .toList(); // Java 16+; resulting List does not support element modification
~~~

**Stream.toList()** is not a Java 8 API, though it is widely used today. If the project needs Java 8 compatibility, keep **collect(Collectors.toList())** or **toCollection(...)**.

## 5. mapToObj(): Transforming Each Primitive into an Object by Custom Rules

The strength of **mapToObj** is creating an object type **other** than the default wrapper.

### 5.1. Creating Strings for Display

~~~java
List<String> labels = IntStream.rangeClosed(1, 3)
        .mapToObj(n -> "Order-" + n)
        .collect(Collectors.toList());
// [Order-1, Order-2, Order-3]
~~~

Here **n** is a primitive int; the lambda creates a String, and the stream type after mapping is **Stream<String>**. There is no separate **boxed()** step beforehand.

### 5.2. Creating Domain Objects

Suppose the system has a **Ticket** class with constructor **Ticket(int id, String status)**:

~~~java
List<Ticket> tickets = IntStream.rangeClosed(1, 3)
        .mapToObj(id -> new Ticket(id, "open"))
        .collect(Collectors.toList());
~~~

Each integer is mapped into a Ticket. A complete example with a real Ticket class is in section 8, so the full program compiles without dummy classes.

### 5.3. LongStream and DoubleStream Also Support mapToObj

~~~java
List<String> longIds = LongStream.of(1000L, 2000L)
        .mapToObj(value -> "L-" + value)
        .collect(Collectors.toList());
// [L-1000, L-2000]

List<String> formatted = DoubleStream.of(1.25, 2.5)
        .mapToObj(value ->
                String.format(Locale.ROOT, "%.2f", value))
        .collect(Collectors.toList());
// [1.25, 2.50]
~~~

**Locale.ROOT** makes decimal formatting predictable across the example without changing separators based on the system locale. This is a number-formatting example; if the problem involves currency or finance, a dedicated rounding and precision model is needed rather than relying solely on double.

### 5.4. mapToObj Can Still Return Wrappers

~~~java
Stream<Integer> viaMapper = IntStream.rangeClosed(1, 3)
        .mapToObj(Integer::valueOf);

Stream<Integer> viaBoxed = IntStream.rangeClosed(1, 3)
        .boxed();
~~~

Both pipelines are equivalent in **per-element values** (1, 2, 3) and type **Stream<Integer>**. Do not rely on wrapper object identity to compare them; wrapper caching rules may cause certain references to be reused.

## 6. boxed(), mapToObj(), map(), and mapToInt(): Choosing the Right Direction

Four methods are often confused due to similar names:

| Call | Before -> after | Purpose |
| --- | --- | --- |
| IntStream.map(IntUnaryOperator) | int -> int | Transforms numbers while staying in a primitive stream |
| IntStream.boxed() | int -> Integer | Converts to the corresponding wrapper |
| IntStream.mapToObj(IntFunction<U>) | int -> U | Transforms primitives into any object type |
| Stream<T>.map(Function<T,R>) | T -> R | Transforms objects into objects |
| Stream<T>.mapToInt(ToIntFunction<T>) | T -> int | Converts an object stream into an IntStream |

Example computing squares:

~~~java
int sum = IntStream.rangeClosed(1, 4)
        .map(n -> n * n)
        .sum(); // 1 + 4 + 9 + 16 = 30
~~~

The pipeline above **requires no boxing** because all work remains `int` arithmetic.

If a list of squared strings is required:

~~~java
List<String> squares = IntStream.rangeClosed(1, 4)
        .map(n -> n * n)
        .mapToObj(String::valueOf)
        .collect(Collectors.toList());
// [1, 4, 9, 16] as List<String>
~~~

Here placing **map** before **mapToObj** performs numeric transformation on primitives before converting to String.

If you write **boxed().map(n -> n * n)**, the expression still works, but elements inside **Stream<Integer>** undergo unboxing and boxing during computation. If you only need sums or numeric operations, stay on IntStream until objects are genuinely required.

To convert back from **Stream<Integer>** to **IntStream**:

~~~java
int sum = IntStream.rangeClosed(1, 4)
        .boxed()
        .mapToInt(Integer::intValue)
        .sum(); // 10
~~~

The round-trip here is strictly illustrative; real applications should compute directly with **IntStream.rangeClosed(1, 4).sum()** if intermediate wrapper data is not needed.

## 7. Decision Diagram for Result Types and Terminal Operations

~~~text
Start: IntStream / LongStream / DoubleStream
   |
   | Need only primitive numeric processing?
   +-- Yes -> filter / map / sum / average / min / max / toArray()
   |
   | Need Stream<Integer>/Stream<Long>/Stream<Double>?
   +-- Yes -> boxed()
   |           +-- collect(toList/toSet/groupingBy...)
   |           +-- toArray(Wrapper[]::new)
   |
   | Need String, DTO, label, or another object?
   +-- Yes -> mapToObj(primitive -> object)
               +-- map/filter/groupingBy/collect...
               +-- toArray(Target[]::new)
~~~

**At the moment you call boxed/mapToObj, you only have a Stream of objects, not yet a List, Set, or array.** The collection is produced after an appropriate terminal operation.

If you need **int[]**, do not detour through boxing:

~~~java
int[] primitive = IntStream.rangeClosed(1, 3).toArray();
~~~

If you need **Integer[]**, build a wrapper array from the object stream:

~~~java
Integer[] wrappers = IntStream.rangeClosed(1, 3)
        .boxed()
        .toArray(Integer[]::new);
~~~

If you need **String[]**, map directly:

~~~java
String[] labels = IntStream.rangeClosed(1, 3)
        .mapToObj(n -> "ID-" + n)
        .toArray(String[]::new);
~~~

## 8. Runnable Program: Boxing, Mapping, Grouping, and Array Types

Create the file **PrimitiveObjectBridgeDemo.java**:

~~~java
import java.util.*;
import java.util.stream.*;

public class PrimitiveObjectBridgeDemo {
    static final class Ticket {
        final int id;
        final String status;

        Ticket(int id, String status) {
            this.id = id;
            this.status = status;
        }

        @Override
        public String toString() {
            return id + ":" + status;
        }
    }

    public static void main(String[] args) {
        List<Integer> boxedIds = IntStream.rangeClosed(1, 4)
                .boxed().collect(Collectors.toList());

        List<String> labels = IntStream.rangeClosed(1, 4)
                .mapToObj(n -> "T-" + n).collect(Collectors.toList());

        List<Ticket> tickets = IntStream.rangeClosed(1, 3)
                .mapToObj(n -> new Ticket(n, "open"))
                .collect(Collectors.toList());

        List<Long> longs = LongStream.of(5L, 8L)
                .boxed().collect(Collectors.toList());

        List<String> prices = DoubleStream.of(1.25, 2.5)
                .mapToObj(n ->
                        String.format(Locale.ROOT, "%.2f", n))
                .collect(Collectors.toList());

        Map<String, List<Integer>> byParity = IntStream.rangeClosed(1, 6)
                .boxed().collect(Collectors.groupingBy(
                        n -> n % 2 == 0 ? "even" : "odd",
                        TreeMap::new, Collectors.toList()));

        int primitiveSum = IntStream.rangeClosed(1, 4).sum();

        int unboxedSum = boxedIds.stream()
                .mapToInt(Integer::intValue).sum();

        int[] raw = IntStream.rangeClosed(1, 4).toArray();

        Integer[] typed = IntStream.rangeClosed(1, 4)
                .boxed().toArray(Integer[]::new);

        String[] typedLabels = IntStream.rangeClosed(1, 3)
                .mapToObj(n -> "T-" + n).toArray(String[]::new);

        List<String> nonNull = IntStream.of(-1, 0, 1)
                .mapToObj(n -> n < 0 ? null : "N" + n)
                .filter(Objects::nonNull)
                .collect(Collectors.toList());

        System.out.println("boxed: " + boxedIds);
        System.out.println("labels: " + labels);
        System.out.println("tickets: " + tickets);
        System.out.println("longs: " + longs);
        System.out.println("prices: " + prices);
        System.out.println("groups: " + byParity);
        System.out.println("sum: " + primitiveSum + " / " + unboxedSum);
        System.out.println("raw array: " + Arrays.toString(raw));
        System.out.println("boxed array: " + Arrays.toString(typed));
        System.out.println("label array: " + Arrays.toString(typedLabels));
        System.out.println("non-null: " + nonNull);
    }
}
~~~

Compile and run:

~~~bash
javac PrimitiveObjectBridgeDemo.java
java PrimitiveObjectBridgeDemo
~~~

Output:

~~~text
boxed: [1, 2, 3, 4]
labels: [T-1, T-2, T-3, T-4]
tickets: [1:open, 2:open, 3:open]
longs: [5, 8]
prices: [1.25, 2.50]
groups: {even=[2, 4, 6], odd=[1, 3, 5]}
sum: 10 / 10
raw array: [1, 2, 3, 4]
boxed array: [1, 2, 3, 4]
label array: [T-1, T-2, T-3]
non-null: [N0, N1]
~~~

The program uses features available in Java 8 and runs on Java 17+. Passing **TreeMap::new** in **groupingBy** fixes the key traversal order to **even** then **odd**, making stdout deterministic. **Collectors.toList()** preserves element order within groups for the ordered source used in this example.

Output breakdown:

1. **boxedIds**: `int` values are converted to `Integer`. Printed List output looks like integers, but the element type is the wrapper.
2. **labels**: `mapToObj` turns numbers into **T-n** strings without an intermediate boxing step.
3. **tickets**: each number serves as an id to construct a **Ticket**. **Ticket.toString()** is defined solely to show stable output.
4. **longs**: `LongStream.boxed` creates `Stream<Long>`, collected into `List<Long>`.
5. **prices**: `DoubleStream.mapToObj` produces formatted Strings instead of returning `Stream<Double>`.
6. **byParity**: `groupingBy` is a Collector operating on **Stream<Integer>** after boxing. Each key maps to its corresponding `List<Integer>`.
7. **primitiveSum** and **unboxedSum** are both 10; boxing and unboxing back is unnecessary when only summing.
8. **raw** is `int[]`, **typed** is `Integer[]`, **typedLabels** is `String[]`. `Arrays.toString` formats the numeric arrays identically, though their runtime array types differ.
9. **nonNull** shows that a mapper can return null and the object stream can filter nulls out before collecting.

## 9. When Is boxed() the Appropriate Choice?

### 9.1. Needing a Collector That Only Applies Directly to Stream<T>

**Collectors** such as **groupingBy**, **partitioningBy**, **toMap**, and **toSet** are tools for object streams. If the source is an IntStream and you need a Map grouping the numbers, `boxed` provides the direct bridge:

~~~java
Map<String, List<Integer>> groups =
        IntStream.rangeClosed(1, 6)
                .boxed()
                .collect(Collectors.groupingBy(
                        n -> n % 2 == 0 ? "even" : "odd"));
~~~

The Integer elements in each group reflect the source values. If a deterministic Map order is needed, use the **groupingBy(classifier, mapFactory, downstream)** overload, as in the program in section 8.

Note that **IntStream** also has its own **collect(supplier, accumulator, combiner)** overload operating on primitive `int`. However, it is **not** the **collect(Collector)** method of `Stream<T>`. If you directly need **Collectors.groupingBy**, the straightforward way is converting to `Stream<Integer>` via `boxed`.

### 9.2. Needing List<Integer> for Generic APIs

~~~java
List<Integer> indices = IntStream.range(0, 4)
        .boxed()
        .collect(Collectors.toCollection(ArrayList::new));
// [0, 1, 2, 3]
~~~

The result is a mutable `ArrayList<Integer>` thanks to the **toCollection(ArrayList::new)** collector. This is suitable when an API requires a list of indices and the caller must be able to add or remove elements.

### 9.3. Calling a Method That Requires Stream<Integer>

If a method accepts **Stream<Integer>**, you cannot pass an **IntStream** merely because both represent integers. They are **two distinct API types**. Boxing makes the conversion explicit:

~~~java
Stream<Integer> values = IntStream.of(3, 5, 8).boxed();
~~~

Once this Stream is consumed in a terminal operation, a new stream must be created if further computation from the source is needed.

## 10. When Is mapToObj() the Appropriate Choice?

### 10.1. Creating UI Labels and Identifiers

~~~java
List<String> rowIds = IntStream.rangeClosed(1, 3)
        .mapToObj(index -> "row-" + index)
        .collect(Collectors.toList());
// [row-1, row-2, row-3]
~~~

Ordering from `IntStream.rangeClosed` is preserved in the List after collecting from an ordered source. However, if using a parallel stream, do not assume the mapper is invoked in increasing chronological order; rely only on the encounter order contract of the result.

### 10.2. Creating Data Rows Paired with Their Indices

Suppose you have a list of names and need results containing both **position** and **value**. With Java 17+, a **record** defines the data concisely:

~~~java
record IndexedName(int index, String name) {}

List<String> names = Arrays.asList("An", "Binh", "Chi");
List<IndexedName> rows = IntStream.range(0, names.size())
        .mapToObj(i -> new IndexedName(i, names.get(i)))
        .collect(Collectors.toList());
~~~

This is an **additional illustrative snippet requiring Java 17+** due to using `record`. The `mapToObj` method itself is a Java 8 API; if a project targets Java 8, replace the record with a class and matching constructor. The source List in the example is not modified while the pipeline runs.

### 10.3. Generating Dates by Offset

~~~java
java.time.LocalDate start = java.time.LocalDate.of(2026, 1, 1);

List<java.time.LocalDate> days = IntStream.range(0, 3)
        .mapToObj(start::plusDays)
        .collect(Collectors.toList());
// [2026-01-01, 2026-01-02, 2026-01-03]
~~~

This is a common calendar pattern: the mapper takes a day offset and returns **LocalDate**. **LocalDate.plusDays(long)** accepts `int` via widening to `long`, so the method reference fits `IntFunction<LocalDate>`. The source remains simple `int` values, while the new Stream holds immutable date objects.

### 10.4. Performing Numeric Math First, Then Creating Final Objects

~~~java
List<String> labels = IntStream.rangeClosed(1, 3)
        .map(n -> n * 10)
        .mapToObj(n -> "Score " + n)
        .collect(Collectors.toList());
// [Score 10, Score 20, Score 30]
~~~

**map** handles the primitive portion, and **mapToObj** creates the String at the last step before `collect`. This is usually clearer and cleaner than **boxed().map(...)** for the same goal, while avoiding an unnecessary intermediate wrapper step.

## 11. Result Types: List, Array, Optional, and Terminal Operators

### 11.1. Differences Among int[], Integer[], and Object[]

~~~java
int[] primitive = IntStream.of(1, 2).toArray();

Integer[] integerArray = IntStream.of(1, 2)
        .boxed()
        .toArray(Integer[]::new);

Object[] objectArray = IntStream.of(1, 2)
        .boxed()
        .toArray();
~~~

- `PrimitiveStream.toArray()` produces the corresponding primitive array (**int[]**, **long[]**, **double[]**).
- For **Stream<Integer>**, the no-arg **toArray()** method returns **Object[]**; to get **Integer[]**, pass **Integer[]::new**.
- **Integer[] cannot be cast directly to int[]**. To obtain `int[]` from `List<Integer>`, use **list.stream().mapToInt(Integer::intValue).toArray()**.

### 11.2. Boxing Changes Available Terminal Operations

~~~java
OptionalInt primitiveMax = IntStream.of(3, 8, 5).max();

Optional<Integer> boxedMax = IntStream.of(3, 8, 5)
        .boxed()
        .max(Integer::compareTo);
~~~

On primitive streams, **max()** returns **OptionalInt** (likewise `OptionalLong`/`OptionalDouble`). On `Stream<Integer>`, **max** requires a comparator and returns **Optional<Integer>**. When objects are not needed, the primitive version is shorter and avoids the wrapper step.

If the source is **Stream<Integer>**, write `sum` as:

~~~java
int sum = IntStream.of(1, 2, 3)
        .boxed()
        .mapToInt(Integer::intValue)
        .sum();
~~~

**Stream<Integer> has no sum() method**; that is a specialized operation of primitive streams.

### 11.3. Do Not Confuse a Stream with a Materialized Collection

An expression like **IntStream.range(1, 5).boxed()** has not created a List yet. Nor is a Stream a storage container supporting random index access. If you need to reuse all values, collect them into a materialized structure (List/array) and open new streams from that data as needed.

## 12. Null, Autoboxing, and Wrapper Identity

**boxed()** on `IntStream/LongStream/DoubleStream` converts primitive values to their corresponding wrappers. Because primitives have no `null`, a stream boxed from valid primitives **never produces null**.

**mapToObj()** can return null if the mapper is written to do so:

~~~java
List<String> kept = IntStream.of(-1, 0, 1)
        .mapToObj(n -> n < 0 ? null : "N" + n)
        .filter(Objects::nonNull)
        .collect(Collectors.toList());
// [N0, N1]
~~~

This example is intentional. In application design, it is generally better to avoid returning null when it can be expressed directly via **filter** or a meaningful value; if a mapper can return null, every downstream step must handle that possibility.

**Unboxing null throws NullPointerException**:

~~~java
List<Integer> input = Arrays.asList(1, null, 3);

// Will throw NullPointerException upon encountering null:
int sum = input.stream()
        .mapToInt(Integer::intValue)
        .sum();
~~~

If the data permits null, choose an explicit rule before unboxing:

~~~java
int sum = input.stream()
        .filter(Objects::nonNull)
        .mapToInt(Integer::intValue)
        .sum(); // 4
~~~

**Integer/Long/Double are objects, not primitives.** With wrappers, the **==** operator on two references may compare object identity rather than value. To compare numeric meaning, use an appropriate value comparison or **equals(...)** when both objects are non-null. Do not rely on **Integer.valueOf** caching a subset of values to infer `==` behavior for all numbers.

Performance-wise, a single boxing operation **does not necessarily always allocate a new object**: wrappers may be cached, and JIT may optimize certain cases. Nevertheless, when code must store a large quantity of wrappers in a List, Map, or object array, memory and access costs must still be considered.

## 13. Encounter Order, parallelStream, and Mapper Purity

For sources with an encounter order such as **IntStream.range**, **IntStream.of**, **LongStream.of**, and **DoubleStream.of**, **boxed()** and **mapToObj()** are per-element transformations; they do not reorder elements on their own.

~~~java
List<String> labels = IntStream.rangeClosed(1, 4)
        .parallel()
        .mapToObj(n -> "ID-" + n)
        .collect(Collectors.toList());
// [ID-1, ID-2, ID-3, ID-4]
~~~

With an ordered stream and a suitable collector, element order in the resulting List is preserved. However, the **execution order of the lambda** across threads can vary. Do not use shared counters, log printing, or external List appends to infer "which element ran first" in parallel mode.

A mapper function should be:

- **Non-interfering**: does not modify the data source being traversed by the stream.
- **Stateless**: output does not depend on mutable state changing during execution.
- **Simple and deterministic**: the same input should yield the same semantic output; handle exceptions/nulls intentionally.

Broken example using shared state:

~~~java
List<String> shared = new ArrayList<>();

IntStream.rangeClosed(1, 100)
        .parallel()
        .mapToObj(n -> {
            String text = "ID-" + n;
            shared.add(text); // Wrong: mutating a shared ArrayList
            return text;
        })
        .collect(Collectors.toList());
~~~

This snippet is an **intentional anti-pattern**, risking data races and corrupted results; the mapper should return the String and let the collector build the List instead of mutating shared mutable state.

Additionally, **do not rely on how many times a mapper is called** just to trigger side effects. Streams use lazy evaluation, and some terminal operations may short-circuit or be optimized based on source characteristics. If side-effecting work is needed, design it separately rather than misusing `mapToObj` for side effects.

## 14. Boxing, Allocation Cost, and Meaningful Optimization

Primitive streams generally excel when operations are primarily numeric because they do not require **Integer/Long/Double** wrappers for every intermediate value. Switching to `Stream<T>` via **boxed()** enables generic collectors and object APIs, but can introduce:

- Extra boxing/unboxing when passing through wrapper-based functions and returning to primitives.
- Object/metadata storage overhead if materialized into a large `List<Integer>` or `Integer[]`.
- Different memory footprint, cache locality, and garbage collection characteristics compared to `int[]/long[]/double[]`.
- Allocation cost if `mapToObj` constructs a String, DTO, or other object for each element.

**Do not conclude that mapToObj is always faster than boxed().map(...) in all scenarios.** Choosing `mapToObj` directly avoids requiring *an explicit intermediate wrapper step* in the API design, though the JVM may optimize away many temporary objects; real performance depends on the mapper, data, JIT, collector, and element count.

Two pipelines with the same goal of creating Strings:

~~~java
List<String> direct = IntStream.rangeClosed(1, 3)
        .mapToObj(n -> "N" + n)
        .collect(Collectors.toList());

List<String> indirect = IntStream.rangeClosed(1, 3)
        .boxed()
        .map(n -> "N" + n)
        .collect(Collectors.toList());
~~~

Both produce **[N1, N2, N3]**; **direct** directly expresses converting `int` to `String`. When performance matters, measure with a reliable benchmarking tool (such as JMH) on realistic data rather than guessing from a short snippet.

If the goal is merely sum, min/max, or average over numbers, keep the primitive stream until the end. If the goal requires a wrapper list, grouping keys, or DTOs, `boxed` or `mapToObj` is necessary and justified.

## 15. Common Mistakes

### 15.1. Calling mapToObj and Still Trying to Call Primitive sum()

~~~java
// Type error: after mapToObj it is already Stream<String>.
// IntStream.of(1, 2, 3).mapToObj(String::valueOf).sum();
~~~

If you want `sum`, perform it on `IntStream` beforehand. If you want to count Strings, object `Stream` provides **count()**.

### 15.2. Expecting Integer[] from No-Arg toArray()

~~~java
// Compile-time type error:
// Integer[] numbers = IntStream.of(1, 2).boxed().toArray();
~~~

The correct form is **toArray(Integer[]::new)**. The no-arg overload of `Stream<T>.toArray()` has return type **Object[]**.

### 15.3. Confusing Stream.of(int[]) with Arrays.stream(int[])

~~~java
int[] values = {10, 20, 30};

long groups = Stream.of(values).count();       // 1
long numbers = Arrays.stream(values).count();  // 3
~~~

Here **Stream.of(values)** creates **Stream<int[]>** with one element being the entire array. **Arrays.stream(values)** creates an **IntStream** containing the three values 10, 20, and 30. To get `List<Integer>` from `int[]`, use **Arrays.stream(values).boxed().collect(Collectors.toList())**.

### 15.4. Expecting boxed() to Produce Custom DTO Types

**boxed()** only converts to **Integer/Long/Double**. For Strings, dates, DTOs, or records, use **mapToObj** with an appropriate mapper.

### 15.5. Creating Wrappers Only to Do Numeric Math

~~~java
// Valid, but performs unnecessary boxing:
int sum = IntStream.rangeClosed(1, 100)
        .boxed()
        .mapToInt(Integer::intValue)
        .sum();

// Better when only the sum is needed:
int directSum = IntStream.rangeClosed(1, 100).sum();
~~~

### 15.6. Mutating Source Data or Using Mutable Variables in a Mapper

Do not modify the source collection inside `mapToObj`; do not append elements to a shared List across threads. Leave collection building to **collect** and keep the mapper pure.

### 15.7. Failing to Manage Element Counts When Materializing

**rangeClosed(1, 3)** yields three values: 1, 2, 3; **range(1, 3)** yields only 1, 2 because the upper bound is exclusive. Boxing does not alter this, and `mapToObj` by default creates one result per source element. If the source is infinite, never call `collect(toList())` without an effective limit.

## 16. Practice Exercises with Answers

### Exercise 1 — Choose boxed or mapToObj?

Requirement: from **IntStream.of(2, 4, 6)**, create **List<Integer>** to pass to an API accepting a List.

~~~java
List<Integer> values = IntStream.of(2, 4, 6)
        .boxed()
        .collect(Collectors.toList());
// [2, 4, 6]
~~~

**Reason:** only wrappers of the same numeric values are needed; **boxed()** expresses that intent accurately.

### Exercise 2 — Convert Indices to Labels

Requirement: from numbers 0, 1, 2, create **List<String>** containing **item-0**, **item-1**, **item-2**.

~~~java
List<String> items = IntStream.range(0, 3)
        .mapToObj(i -> "item-" + i)
        .collect(Collectors.toList());
// [item-0, item-1, item-2]
~~~

**Reason:** each `int` is mapped directly to a new String without an intermediate `Integer`.

### Exercise 3 — Create a Deduplicated Set<Integer>

~~~java
Set<Integer> unique = IntStream.of(3, 1, 3, 2)
        .boxed()
        .collect(Collectors.toSet());
~~~

**Answer:** the set contains exactly values 1, 2, 3; **do not assume a Set iteration order**.

### Exercise 4 — Why Not Use boxed to Create String[]?

Requirement: the result must be a `String[]` containing **N1, N2, N3**.

~~~java
String[] labels = IntStream.rangeClosed(1, 3)
        .mapToObj(n -> "N" + n)
        .toArray(String[]::new);
~~~

**Explanation:** `boxed()` only produces `Stream<Integer>`. `mapToObj` produces the corresponding `Stream<String>`; the `toArray` overload taking a generator creates an array of type `String[]`.

### Exercise 5 — After Which Step Can the Stream Contain Null?

- **IntStream.of(1, 2).boxed()**: never produces null from primitive values.
- **IntStream.of(1, 2).mapToObj(n -> n == 1 ? null : "N2")**: can contain null.
- Calling an instance method on a null result risks `NullPointerException`. To discard nulls, use **filter(Objects::nonNull)** before downstream steps that do not accept null.

### Exercise 6 — Keep Numeric Operations in the Primitive Stream

Requirement: square the numbers from 1 to 4 and sum them.

~~~java
int sumSquares = IntStream.rangeClosed(1, 4)
        .map(n -> n * n)
        .sum(); // 30
~~~

**Answer:** neither `boxed` nor `mapToObj` is needed because there is no conversion to objects.

## 17. Key Takeaways

1. **IntStream/LongStream/DoubleStream.boxed()** returns **Stream<Integer>/Stream<Long>/Stream<Double>** respectively; `boxed()` itself does not create a collection.
2. **mapToObj(mapper)** returns a **Stream<U>** determined by the mapper: it can be String, DTO, LocalDate, or wrapper; the mapper receives the corresponding primitive directly.
3. **map** on a primitive stream keeps primitives; **mapToObj** converts to objects; **mapToInt/mapToLong/mapToDouble** go the opposite way from an object stream back to a primitive stream.
4. If doing only numeric math, keep primitives until the end. If Collectors, generic Lists, or specific object types are needed, use `boxed` or `mapToObj` according to intent.
5. **toArray() on a primitive stream** returns a primitive array; **toArray() on Stream<T>** returns `Object[]` unless a generator is passed. Use **Integer[]::new** or **String[]::new** when a typed array is needed.
6. **boxed** never introduces null from primitives, whereas **mapToObj** can produce null. Unboxing a null wrapper throws `NullPointerException`.
7. Mappers should be pure and not modify the source; parallel streams do not guarantee lambda execution order. Do not rely on wrapper caching or reference comparisons to infer numeric values.
8. When comparing performance, account for boxing cost, the result structure being stored, and actual measurements.

### Official Java Documentation Still Applicable

- **IntStream**: boxed, mapToObj, map, toArray, sum, and primitive terminal operations — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html
- **LongStream**: boxed, mapToObj with LongFunction — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/LongStream.html
- **DoubleStream**: boxed, mapToObj with DoubleFunction — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/DoubleStream.html
- **Stream**: map, mapToInt, collect, typed toArray, and toList — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- **Package java.util.stream**: intermediate operations, laziness, stateless/non-interfering behavior, and parallelism — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
