# Producer Extends, Consumer Super (PECS) Principle

## 1. Objectives and Context

**PECS** is a generic API design principle in Java: **Producer Extends, Consumer Super** — *sources supplying values use `? extends T`, destinations receiving values use `? super T`*. This rule allows methods to work with collections or components whose types are related by inheritance, while the compiler still enforces type safety.

Wildcards and generics are foundations introduced in Java 5 that remain widely used in APIs like `Collection`, `Comparator`, `Function`, and `Collections` in modern Java. This lesson belongs to the **Wildcard** chapter of the `JAVA_VERSION_JAVA5` module and focuses on knowledge that remains practical.

After completing this lesson, you will be able to:

- Explain why `List<Integer>` is not automatically a `List<Number>`.
- Distinguish the **producer** (source from which values are read) and **consumer** (destination into which values are written) roles in an API.
- Choose `? extends T`, `? super T`, `?`, or `T` appropriately for reading, writing, and type relationships.
- Design a method that copies data from a subtype collection to a supertype collection with type safety.
- Recognize cases where PECS applies to `Comparator`, `Function`, `Consumer`, `Supplier`, and standard APIs.
- Avoid the misconception that wildcards create an immutable list or allow adding any kind of data.

## 2. The Root Problem: Generics in Java Are Invariant

Suppose `Integer` is a subtype of `Number`:

~~~java
Integer integer = 5;
Number number = integer; // Hợp lệ: gán đối tượng Integer cho biến Number.
~~~

However, the same **does not apply directly** to generic types:

~~~java
import java.util.List;

List<Integer> integers = List.of(1, 2, 3);

// List<Number> numbers = integers; // Lỗi biên dịch.
~~~

The reason is that `List<T>` is **invariant** (*invariant*) with respect to its type parameter `T`. If the assignment above were allowed, code could insert a `Double` into a list meant to contain only `Integer`:

~~~java
// Giả sử List<Integer> được xem như List<Number>:
// List<Number> numbers = integers;
// numbers.add(3.14); // Sai về hợp đồng List<Integer>.
~~~

To accept lists with different element types without sacrificing type safety, Java provides **bounded wildcards**:

- `List<? extends Number>`: a list whose element type is *some* type that is `Number` or a subtype of `Number`.
- `List<? super Integer>`: a list whose element type is *some* type that is `Integer` or a supertype of `Integer`.

These two types are not synonymous with `List<Number>`. They express **what we know and do not know** about the element type of the object being passed in.

## 3. Producer: Data Source — Use `? extends T`

A **producer** is a source from which a method needs to **retrieve** values to use. When the source's concrete type can be `T` or a subtype of `T`, declaring `? extends T` is usually sensible.

For example, summing numeric values:

~~~java
import java.util.List;
import java.util.Objects;

static double sum(Iterable<? extends Number> source) {
    Objects.requireNonNull(source, "source");
    double total = 0.0;
    for (Number value : source) {
        total += Objects.requireNonNull(value, "element").doubleValue();
    }
    return total;
}

double a = sum(List.of(1, 2, 3));        // List<Integer> -> 6.0
double b = sum(List.of(1.5, 2.5));      // List<Double>  -> 4.0
double c = sum(List.<Number>of(1, 2.5)); // List<Number> -> 3.5
~~~

In the signature `Iterable<? extends Number>`, the compiler knows **every element read out can be used as `Number`**, so `doubleValue()` can be called. The method does not require every source to have the exact element type `Number`.

### Why can't elements be added freely?

~~~java
List<Integer> ints = new java.util.ArrayList<>(List.of(1, 2));
List<? extends Number> source = ints;

Number first = source.get(0); // Đọc được dưới dạng Number.

// source.add(3);    // Lỗi biên dịch.
// source.add(3.14); // Lỗi biên dịch.
// source.add((Number) 3); // Vẫn lỗi.
~~~

The actual element type behind `source` could be `Integer`, `Double`, or another subclass of `Number`. The compiler does not know which one; therefore, inserting an arbitrary `Number` object would be unsafe.

With `Collection<? extends T>`, `add(null)` can be called because `null` is compatible with every reference type; at the same time, operations like `clear()` or `remove(...)` can still mutate the collection if the implementation supports them. Therefore, **`? extends T` does not mean an immutable collection**; it only restricts which non-null values can be added through this reference type. To provide an immutable list, choose an API/implementation with its own immutability contract.

## 4. Consumer: Receiving Destination — Use `? super T`

A **consumer** is a destination into which a method needs to **put** values of type `T`. If the destination can store `T` or objects of subtypes of `T`, the destination's element type can be `T` or a **supertype** of `T`. We use `? super T`.

For example, adding default integers:

~~~java
import java.util.Collection;

static void appendDefaults(Collection<? super Integer> destination) {
    destination.add(10);
    destination.add(20);
}

List<Integer> integers = new java.util.ArrayList<>();
List<Number> numbers = new java.util.ArrayList<>();
List<Object> objects = new java.util.ArrayList<>();

appendDefaults(integers); // Hợp lệ: đích nhận Integer.
appendDefaults(numbers);  // Hợp lệ: đích nhận Number.
appendDefaults(objects);  // Hợp lệ: đích nhận Object.

// appendDefaults(new ArrayList<Double>()); // Lỗi: Double không là kiểu cha của Integer.
~~~

A `Collection<Number>` can receive `Integer` because `Integer extends Number`. A `Collection<Object>` can as well because every `Integer` is an `Object`. **The destination does not have to be `Collection<Integer>`**.

### Which type does reading from `? super T` produce?

~~~java
List<? super Integer> destination = new java.util.ArrayList<Number>();
destination.add(7); // Có thể ghi Integer.

Object value = destination.get(0); // Đọc an toàn dưới dạng Object.
// Integer number = destination.get(0); // Lỗi biên dịch.
~~~

The variable `destination` could point to `List<Integer>`, `List<Number>`, or `List<Object>`. Therefore, values read from it are only guaranteed as `Object` (unless additional type information exists); one cannot automatically infer that elements are always `Integer`.

Besides `Integer`, **subtypes of `Integer`** could be added if any existed; however, `Integer` is a `final` class and has no subclasses. For non-`final` types, such as `Animal` and `Dog extends Animal`, `Collection<? super Animal>` can receive both `Animal` and `Dog` objects. What cannot be done is adding an arbitrary supertype, such as `Number`, into `Collection<? super Integer>`: the actual destination might be `Collection<Integer>`.

## 5. Comparing Both Directions in a Table

| Declaration | Matching Collections (Examples) | Safe Read | Add Non-Null Values |
| --- | --- | --- | --- |
| `List<Number>` | `List<Number>` | `Number` | `Number` or subtypes |
| `List<? extends Number>` | `List<Integer>`, `List<Double>`, `List<Number>` | `Number` | Cannot add arbitrarily |
| `List<? super Integer>` | `List<Integer>`, `List<Number>`, `List<Object>` | `Object` | `Integer` |
| `List<?>` | `List<String>`, `List<Integer>`, … | `Object` | Cannot add arbitrarily |

Easy-to-remember rule:

~~~text
Nguồn cung cấp phần tử T   ──đọc──▶  phương thức
Iterable<? extends T>

Phương thức              ──ghi T──▶  nơi tiếp nhận
Collection<? super T>
~~~

The terms **producer** and **consumer** describe **the role of the component with respect to values of type `T`**, not whether the parameter itself is an input or output parameter of the method. For example, a `Comparator` is passed **into** a sorting method yet is a **consumer** because it *receives* `T` objects to compare.

## 6. Complete Example: Safely Copying from Source to Destination

Copying from `List<Integer>` into `List<Number>` is a classic scenario requiring both halves of PECS.

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public final class PecsDemo {
    private PecsDemo() {}

    // Đọc từ nguồn, ghi T vào đích.
    public static <T> void copyAll(
            Iterable<? extends T> source,
            Collection<? super T> destination) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(destination, "destination");
        for (T element : source) {
            destination.add(element);
        }
    }

    // Producer chỉ cung cấp Number hoặc các kiểu con.
    public static double sum(Iterable<? extends Number> source) {
        Objects.requireNonNull(source, "source");
        double total = 0.0;
        for (Number number : source) {
            total += Objects.requireNonNull(number, "number").doubleValue();
        }
        return total;
    }

    // Consumer nhận Integer (hoặc kiểu con tương thích).
    public static void appendDefaults(Collection<? super Integer> destination) {
        Objects.requireNonNull(destination, "destination");
        destination.add(10);
        destination.add(20);
    }

    // values sản xuất T; comparator tiêu thụ T.
    public static <T> T greatest(
            List<? extends T> values,
            Comparator<? super T> comparator) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(comparator, "comparator");
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }
        T best = values.get(0);
        for (int i = 1; i < values.size(); i++) {
            T candidate = values.get(i);
            if (comparator.compare(candidate, best) > 0) {
                best = candidate;
            }
        }
        return best;
    }

    public static void main(String[] args) {
        List<Integer> ids = List.of(1, 2, 3);
        List<Double> rates = List.of(1.5, 2.5);
        List<Number> numbers = new ArrayList<>();

        copyAll(ids, numbers);      // Nguồn Integer, đích Number.
        appendDefaults(numbers);   // Đích Number nhận Integer.
        copyAll(rates, numbers);    // Nguồn Double, đích Number.

        System.out.println(numbers); // [1, 2, 3, 10, 20, 1.5, 2.5]
        System.out.println(sum(ids)); // 6.0

        Comparator<Number> byNumericValue =
                Comparator.comparingDouble(Number::doubleValue);
        Integer greatestId = greatest(ids, byNumericValue);
        System.out.println(greatestId); // 3
    }
}
~~~

Save as `PecsDemo.java` and run with a modern JDK:

~~~bash
javac PecsDemo.java
java PecsDemo
~~~

### Reading the `copyAll` signature closely

~~~java
public static <T> void copyAll(
        Iterable<? extends T> source,
        Collection<? super T> destination)
~~~

1. `<T>` declares a **method** type parameter; `T` is a common type inferred from the arguments and valid context.
2. `Iterable<? extends T> source` guarantees reading elements as `T`. The source may hold `T` or a subtype of `T`.
3. `Collection<? super T> destination` guarantees a `T` value can be added to the destination. The destination may be a collection of `T` or a supertype of `T`.
4. Inside the loop, each `element` is used as `T`; the call `destination.add(element)` is verified safe by the compiler.
5. The method works with `List<Integer> -> List<Number>`, `List<Integer> -> List<Object>`, `List<Double> -> List<Number>`, and other compatible source/destination pairs without casts.

`List` is an `Iterable` and a `Collection`, so it can be used for both source and destination. Using `Iterable` for the source parameter allows accepting structures that only support iteration; using `Collection` for the destination requires the `add` operation.

**Important limitation:** `copyAll` only describes **type safety**. It does not guarantee the destination is modifiable, does not automatically handle concurrency or transactions, and does not automatically guard against source and destination being the same collection while iterating and adding. For instance, `List.of(...)` does not support adding elements, so it cannot be used as a write destination. If source and destination overlap, specify the behavior clearly or copy the source first.

## 7. PECS in the Java Standard API

### 7.1. `Collection.addAll(Collection<? extends E>)`

A collection with element type `E` can receive elements from a source typed with `E` or a subtype:

~~~java
List<Integer> ints = List.of(1, 2, 3);
List<Number> numbers = new ArrayList<>();

numbers.addAll(ints); // Hợp lệ nhờ tham số Collection<? extends Number>.
~~~

Here, `addAll` views the argument collection as a **producer** of elements to add; the type `E` belongs to the destination collection.

### 7.2. `Collections.copy` has both source and destination

The standard API has the signature (abbreviated):

~~~java
public static <T> void copy(
        List<? super T> destination,
        List<? extends T> source);
~~~

Usage:

~~~java
List<Number> destination =
        new ArrayList<>(List.of(0, 0, 0));
List<Integer> source = List.of(5, 6, 7);

java.util.Collections.copy(destination, source);
System.out.println(destination); // [5, 6, 7]
~~~

**Note the difference from `copyAll`:** `Collections.copy` uses `set` to **overwrite existing positions**, so the destination list must have at least as many elements as the source list; simply creating `new ArrayList<>(3)` is not enough because that only sets *capacity*, not *size*. If you need to **append**, use `addAll` or a method like `copyAll`.

### 7.3. `Comparator<? super T>` is a consumer

`Comparator<T>` takes two values of type `T` to compare. Hence sorting APIs typically accept `Comparator<? super T>`:

~~~java
List<Integer> scores = new ArrayList<>(List.of(12, 3, 20));
Comparator<Number> byNumericValue =
        Comparator.comparingDouble(Number::doubleValue);

scores.sort(byNumericValue); // Hợp lệ: Comparator<Number> xử lý được Integer.
System.out.println(scores); // [3, 12, 20]
~~~

Although the comparator is an argument passed into `sort`, with respect to **values of type `T`**, it is a *consumer*. The PECS rule is based on value flow, not on the direction an argument is passed at the call site.

### 7.4. `Function<? super S, ? extends R>` combines both roles

A transformation function **accepts** a value of type `S` and **returns** a value of type `R`:

~~~java
import java.util.function.Function;

static <S, R> List<R> transform(
        Iterable<? extends S> source,
        Function<? super S, ? extends R> mapper) {
    Objects.requireNonNull(source, "source");
    Objects.requireNonNull(mapper, "mapper");
    List<R> result = new ArrayList<>();
    for (S item : source) {
        result.add(mapper.apply(item));
    }
    return result;
}

List<Integer> numbers = List.of(2, 4, 6);
Function<Number, String> format = Object::toString;
List<String> formatted = transform(numbers, format);
System.out.println(formatted); // [2, 4, 6]
~~~

`Function<? super S, ? extends R>` states that the mapper can **consume `S`** and **supply `R`**. This is PECS on a functional interface, not restricted to collections. Similar declarations are very common in `Stream.map`, `Optional.map`, and APIs accepting lambdas.

## 8. Choosing Among `T`, `?`, `? extends T`, and `? super T`

Wildcards are not always better than concrete type parameters. Choose according to the contract the method needs to express.

| API Need | Parameter Type to Consider | Why |
| --- | --- | --- |
| Only iterate any list and print elements | `List<?>` | No need to know or preserve element type |
| Only read numbers for calculations | `Iterable<? extends Number>` | Accepts `Integer`, `Double`, `Number` |
| Add `Integer` values to a destination | `Collection<? super Integer>` | Allows destinations of `Integer`, `Number`, `Object` |
| Transfer data from source to destination | `<T> copy(Iterable<? extends T>, Collection<? super T>)` | Type-safe link between two parameters |
| Read and write values of the same concrete type in one collection | `List<T>` | Retains ability to read/write exact type `T` |
| Accept comparison of `T` values | `Comparator<? super T>` | Comparators of a supertype can also compare `T` |
| Accept a function turning `S` into `R` | `Function<? super S, ? extends R>` | Input is a consumer, output is a producer |

Example of a method that needs to read and write back **the same type**:

~~~java
static <T> void replaceFirst(List<T> values, T replacement) {
    if (!values.isEmpty()) {
        values.set(0, replacement);
    }
}

List<String> names = new ArrayList<>(List.of("An", "Bình"));
replaceFirst(names, "Lan");
~~~

`List<T>` fits here because the method must write a value of type `T` into the collection. Using `List<? extends T>` would not allow `set(0, replacement)`: the wildcard's actual element type is unknown.

In some cases, a method only reads and retrieves elements without needing to keep a type relationship elsewhere:

~~~java
static void printAll(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
~~~

`List<?>` is concise and on-target. Declaring `<T> void printAll(List<T>)` is also valid, yet adds no valuable type relationship for the caller.

## 9. Common Misconceptions

### 9.1. "`? extends T` is a strictly read-only collection"

Inaccurate. It **prevents arbitrarily adding non-null elements via calls like `add(T)`**. Depending on the implementation, one can still call `clear`, `remove`, or `add(null)`. For immutability, use an immutable list or appropriate data-protection mechanisms.

### 9.2. "`? super T` reads out as type `T`"

No. Reading from `List<? super Integer>` is only guaranteed as `Object` because the real collection might be `List<Object>`. Retrieving `Integer` requires other type information or an appropriate API design.

### 9.3. "`? extends Number` accepts `List<Object>` as well"

False. `Object` is a **supertype** of `Number`, not a subtype of `Number`. `List<Object>` matches `List<? super Number>`, whereas `List<? extends Number>` matches `List<Number>` and lists of subtypes of `Number`.

### 9.4. "PECS is only used when copying collections"

PECS also applies to callbacks/functions:

~~~java
java.util.function.Consumer<? super Integer> sink;
java.util.function.Supplier<? extends Number> source;
java.util.function.Function<? super Integer, ? extends Number> mapper;
~~~

`Consumer` receives values; `Supplier` returns values; `Function` both receives and returns. Examine the role of type `T` in the **interface's methods**, rather than only looking at the interface name.

### 9.5. "Just casting can replace wildcards"

Raw casts or using raw types can defer type-safety checks until runtime, leading to `ClassCastException` or wrong-typed data inside a collection. Whenever you can describe a type relationship using `? extends T` / `? super T`, let the compiler check it instead of adding unverified casts.

## 10. Wildcard Capture: When You Need to Keep the Exact Unknown Type

With `List<?>`, we do not know the concrete element type, yet sometimes we still want to **read an element and write that very element back into the same list**. A helper method's type parameter can *capture* the wildcard:

~~~java
static void swapFirstTwo(List<?> values) {
    swapCaptured(values);
}

private static <T> void swapCaptured(List<T> values) {
    if (values.size() < 2) {
        return;
    }
    T first = values.get(0);
    values.set(0, values.get(1));
    values.set(1, first);
}

List<String> letters = new ArrayList<>(List.of("A", "B"));
swapFirstTwo(letters);
System.out.println(letters); // [B, A]
~~~

`swapCaptured` does not need to know whether the concrete type is `String` or `Integer`, yet it knows both elements belong to the same type `T` of the list in this call. This example shows that **PECS is a guide for choosing wildcards by role**; when you need to read and write the exact same unknown type, a helper generic method can express the contract better.

Java's `Collections.swap(List<?>, int, int)` already provides swapping for modifiable lists; the snippet above only illustrates the capture principle and is not intended to replace the standard API.

## 11. Practice Exercises

### Exercise 1 — Determine data direction

Given the calls:

~~~java
List<Integer> integers = List.of(1, 2, 3);
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

copyAll(integers, numbers); // (1)
copyAll(integers, objects); // (2)
copyAll(numbers, objects);  // (3)
// copyAll(objects, integers); // (4): có biên dịch không?
~~~

**Hint:** (1)–(3) are valid because source data can be added to the destination. (4) is invalid: arbitrary `Object` data cannot be safely written into `List<Integer>`.

### Exercise 2 — Reading and writing with wildcards

Predict the compilation outcomes:

~~~java
List<? extends Number> source = List.of(1, 2, 3);
Number a = source.get(0);       // (1)
// source.add(4);               // (2)

List<? super Integer> sink = new ArrayList<Number>();
sink.add(5);                    // (3)
Object b = sink.get(0);         // (4)
// Integer c = sink.get(0);     // (5)
~~~

**Answer:** (1), (3), (4) are valid; (2), (5) are invalid because the wildcard's real element type is not specific enough for those operations.

### Exercise 3 — Designing a flexible API

Write `static <T> void transfer(Iterable<? extends T> source, Collection<? super T> destination)` to transfer elements from source to destination using `add`. Test with `List<String> -> List<CharSequence>` and `List<Integer> -> List<Number>`. If the goal were **moving** (removing from the source after adding), you would need to design contracts for mutability, mid-way failures, and iterators; the signature above only expresses **copy/read–write** capability.

### Exercise 4 — Choosing wildcards for callbacks

Complete the signature:

~~~java
static <T, R> List<R> convertAll(
        Iterable<? extends T> input,
        java.util.function.Function<? super T, ? extends R> converter) {
    List<R> result = new ArrayList<>();
    for (T item : input) {
        result.add(converter.apply(item));
    }
    return result;
}
~~~

Explain why `input` and the converter's result use `extends`, while the converter's input parameter uses `super`. Test a `Function<Number, String>` converter with a `List<Integer>` input and a `List<String>` result.

### Exercise 5 — Understanding `Collections.copy` properly

Why does the snippet below throw an error at runtime, even though the generic types are all valid?

~~~java
List<Number> destination = new ArrayList<>();
List<Integer> source = List.of(1, 2, 3);
// Collections.copy(destination, source); // IndexOutOfBoundsException.
~~~

**Answer:** `Collections.copy` replaces existing positions in the destination; `destination.size() == 0`, lacking enough room to write three values. You must prepare a destination list with at least three elements or use `destination.addAll(source)` to append.

## 12. Takeaways and Application

**PECS = Producer Extends, Consumer Super.**

- If an API **reads elements of type `T` from a source**, consider `? extends T`.
- If an API **puts elements of type `T` into a destination**, consider `? super T`.
- If an API needs to **read and write with an exact concrete element type**, consider `T` or a generic helper to preserve the type relationship.
- If the element type is completely irrelevant for an observation-only task, `?` is usually the clear choice.
- Wildcards only check types; collection modifiability, ordering, concurrency, and error policies depend on the API/implementation contract.

In modern Java, applying PECS to collections and functional interfaces makes methods more reusable across multiple types, while avoiding manual casts and keeping error checks at compile time.
