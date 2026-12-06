# Designing Generic Collection Copy Methods

## 1. Objectives and Context

When building a Java library, a requirement to "copy data from collection A to collection B" can refer to several different behaviors: **appending** elements into B, **overwriting** existing elements in B, or **creating a new collection** from A. Choosing the right generic types and operation contract makes the API both flexible and safe.

This lesson belongs to the **Designing Generic APIs** chapter of module `JAVA_VERSION_JAVA5`. The generic and wildcard foundations from Java 5 are still used in `Collection`, `List`, `Collections`, and modern Java APIs. The focus here is how to **design a complete copy contract**, including type signatures, data mutation behavior, exceptions, and practical limitations.

After this lesson, you will be able to:

- Distinguish the three operations—appending, overwriting, and creating a copy—when designing an API.
- Write the signature `<T> void appendAll(Iterable<? extends T>, Collection<? super T>)` and explain why it is type-safe.
- Know when to use `Collection.addAll`, `Collections.copy`, `new ArrayList<>(source)`, or `List.copyOf` directly.
- Define policies for unmodifiable collections, `null`, duplicate elements, source and destination sharing underlying data, and mid-operation failures.
- Explain why "copying a collection" normally means **copying element references**, not automatically deep-copying objects.
- Use `Function` to transform elements when source and result must have different types.

## 2. Defining What "Copy" Means Before Writing Code

The three contracts below differ even though all are called "copy" in casual conversation:

| Need | Behavior | Suitable Tool |
| --- | --- | --- |
| **Append** | Keep existing elements in destination, add elements from source | `Collection.addAll` or `appendAll` method |
| **Overwrite by position (replace)** | Replace values at existing indices of destination list | `Collections.copy` |
| **Create new collection (snapshot)** | Create a container independent from source and populate source elements | `new ArrayList<>(source)` or method returning `List<T>` |

Example with `source = [1, 2]` and `destination = [9, 9, 9]`:

~~~text
append:  destination = [9, 9, 9, 1, 2]
replace: destination = [1, 2, 9]
new copy: result = [1, 2]; destination vẫn [9, 9, 9]
~~~

**Public API decisions:** Does the method mutate the passed-in collection? What is the return value? After running, how are size, order, and duplicate elements handled? The method name should make that behavior clear.

## 3. Designing the Generic Signature by Data Flow

Consider the requirement: "Read elements from a source and add each element to a destination."

~~~java
public static <T> void appendAll(
        Iterable<? extends T> source,
        Collection<? super T> destination)
~~~

This applies the **PECS** (*Producer Extends, Consumer Super*) principle to a copy method interface:

- `source` **produces** elements read as `T`. Type `Iterable<? extends T>` accepts a source with elements of `T` or a subtype of `T`.
- `destination` **consumes** `T` elements via `add`. Type `Collection<? super T>` accepts a destination with elements of type `T` or a supertype of `T`.
- `<T>` is the **method type parameter**, linking both ends through compile-time checking.

Valid type relationship examples:

~~~java
List<Integer> integers = List.of(1, 2, 3);
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

appendAll(integers, numbers); // Hợp lệ.
appendAll(integers, objects); // Hợp lệ.
~~~

`Integer` is a subtype of `Number` and `Object`, so both destinations can receive values from the source. Conversely:

~~~java
List<Object> arbitrary = List.of("Java", 10);
List<Integer> target = new ArrayList<>();

// appendAll(arbitrary, target); // Lỗi biên dịch.
~~~

An `Object` source may contain strings or any object; there is no guarantee every element is an `Integer` suitable for `List<Integer>`.

### Why Not Declare Both Parameters as `Collection<T>`?

~~~java
static <T> void tooNarrow(
        Collection<T> source,
        Collection<T> destination) {
    destination.addAll(source);
}
~~~

In terms of type inference, that signature forces users to pick a common `T` that two concrete collection types cannot satisfy. For instance, `Collection<Integer>` and `Collection<Number>` cannot both be `Collection<T>` for a single `T` because generic types in Java are **invariant**.

With `<? extends T>` and `<? super T>`, the contract expresses exactly what the method needs: **reading `T` from source and writing `T` to destination**, without requiring both collections to have the same type argument.

### Why `Iterable` on Source, `Collection` on Destination?

`Iterable` only requires iteration capability, so the method can read from many kinds of sources besides `List`. `Collection` provides the `add` method for appending. If the algorithm needs index-based access and overwriting via `set`, use `List` for both relevant roles.

## 4. Building an `appendAll` Method with a Clear Contract

A simple version can be written as:

~~~java
import java.util.Collection;
import java.util.Objects;

public static <T> void appendAll(
        Iterable<? extends T> source,
        Collection<? super T> destination) {
    Objects.requireNonNull(source, "source");
    Objects.requireNonNull(destination, "destination");
    for (T item : source) {
        destination.add(item);
    }
}
~~~

This structure is suitable if **the caller ensures the source can be safely iterated while adding to the destination**. The method uses a `for-each` loop because the source has the `Iterable` interface, with no manual casts.

### Decisions That Must Be Stated in the Contract

1. **Mutates destination:** adds elements sequentially; destination must support `add`. An unmodifiable collection may throw `UnsupportedOperationException`.
2. **Ordering:** the method adds in the source iterator's order. The observable result also depends on destination type; for example, `HashSet` does not guarantee iteration order.
3. **Duplicate elements:** `List` can hold duplicate elements; `Set` may reject already-present elements. `Collection.add` returns `false` when the collection does not change as a result of adding an element, depending on the implementation contract.
4. **`null` values:** the method passes values straight from source. Destination may allow or reject `null`. A specific policy must be defined if the API requires no `null`s.
5. **Partial failure:** if `add` throws an exception after several elements have been added, earlier changes may persist.
6. **Related source and destination:** if the destination is also the source, or two collections are views over the same backing data, iterating and adding can cause `ConcurrentModificationException`, infinite looping, or unintended behavior depending on the implementation. A separate contract is needed for this case.

If the system only needs to append from a `Collection`, prefer the built-in API:

~~~java
List<Integer> source = List.of(1, 2, 3);
List<Number> destination = new ArrayList<>();
destination.addAll(source);
~~~

`Collection<E>.addAll`'s signature already accepts `Collection<? extends E>` and fulfills the append requirement directly. There is no need to create a new method just to wrap a standard call unless it adds meaningful behavior.

## 5. Overwriting Existing Positions: `Collections.copy`

When the destination is a **list with existing positions to replace**, the standard API is:

~~~java
public static <T> void copy(
        List<? super T> destination,
        List<? extends T> source);
~~~

Example:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Integer> ids = List.of(7, 8, 9);
List<Number> target = new ArrayList<>(Arrays.asList(-1, -1, -1, 99));

Collections.copy(target, ids);
System.out.println(target); // [7, 8, 9, 99]
~~~

`Collections.copy` **does not append** and does not change the destination's size. It overwrites the first `source.size()` elements using an operation equivalent to `List.set`. Trailing elements, if any, remain unchanged.

**Condition:** `destination.size() >= source.size()`; if smaller, the method throws `IndexOutOfBoundsException`. A destination list must also support the `set` operation. Read-only lists may throw `UnsupportedOperationException`.

### Distinguishing Size from Capacity

~~~java
List<Number> wrongSize = new ArrayList<>(3);
List<Integer> ids = List.of(7, 8, 9);

// Collections.copy(wrongSize, ids);
// Ném IndexOutOfBoundsException: wrongSize.size() == 0.
~~~

`new ArrayList<>(3)` creates an **initial capacity** to hold up to several elements before needing expansion, yet the initial **size** is `0`. To overwrite three positions, there must already be three elements; to append to an empty list, use `addAll`.

### When Should You Write Your Own `replace` Variant?

Only add another method if business logic requires distinct behavior, for example:

- Allowing overwrites only when destination contains enough positions and satisfies custom constraints.
- Copying into an index range other than starting from the first position.
- Handling element conversion or error reporting per the system's contract.

Writing a manual `for` + `set` loop does not automatically make the algorithm safer than `Collections.copy`. In particular, handle cases where lists or views share backing data; a general API must clearly state whether overlapping cases are supported.

## 6. Returning a New Copy: Choosing Mutability and Null Policy

If the goal is to produce a new collection, you can write:

~~~java
public static <T> List<T> toMutableList(Iterable<? extends T> source) {
    Objects.requireNonNull(source, "source");
    List<T> result = new ArrayList<>();
    for (T item : source) {
        result.add(item);
    }
    return result;
}
~~~

The method accepts any `Iterable` source and creates a **new mutable `ArrayList`**, with element types checked at compile time.

~~~java
List<Integer> ids = List.of(1, 2, 3);
List<Number> numbers = toMutableList(ids);
numbers.add(4.5); // Hợp lệ: kết quả là List<Number> có thể sửa.
~~~

`T` can be inferred as `Number` from the target type, while the `Integer` source satisfies `? extends Number`. The copied elements remain the same original `Integer` objects.

If the source is guaranteed to be a `Collection<? extends T>`, you can use the standard constructor:

~~~java
List<Integer> source = List.of(1, 2);
List<Number> copy = new ArrayList<>(source);
~~~

`new ArrayList<>(source)` already accepts a source with compatible subtype elements, creates a new mutable list, and needs no helper method.

### If You Want the Resulting Collection to Be Unmodifiable

~~~java
List<Integer> source = new ArrayList<>(List.of(1, 2));
List<Integer> snapshot = List.copyOf(source);
source.add(3);

System.out.println(snapshot); // [1, 2]
// snapshot.add(4); // UnsupportedOperationException nếu gọi.
~~~

`List.copyOf` (Java 10+) returns an **unmodifiable** list preserving element order at creation time. It **does not allow `null` elements** in the source. For suitable sources, the implementation may reuse an already-unmodifiable list rather than creating a brand-new list object; the core contract is an unmodifiable result unaffected by subsequent structural changes to a mutable source.

Choosing between `new ArrayList<>(source)` and `List.copyOf(source)` should be based on **the mutability contract, null acceptance, and data ownership**. Both are generally *shallow copies*: element contents may be references to the same objects.

## 7. Complete Java Example: Three Copy Styles and One Transformation

The following snippet compiles and runs with a modern JDK, requiring no external libraries.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public final class CollectionCopyDesignDemo {
    private CollectionCopyDesignDemo() {}

    // Nối thêm: lấy T từ nguồn, đưa T vào đích.
    public static <T> void appendAll(
            Iterable<? extends T> source,
            Collection<? super T> destination) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(destination, "destination");
        if (source == destination) {
            throw new IllegalArgumentException(
                    "Nguồn và đích không được là cùng đối tượng");
        }
        for (T item : source) {
            destination.add(item);
        }
    }

    // Tạo một ArrayList mới có thể sửa.
    public static <T> List<T> toMutableList(
            Iterable<? extends T> source) {
        Objects.requireNonNull(source, "source");
        List<T> result = new ArrayList<>();
        for (T item : source) {
            result.add(item);
        }
        return result;
    }

    // Thay đổi kiểu phần tử theo hàm chuyển đổi.
    public static <S, R> List<R> mapToList(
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

    public static void main(String[] args) {
        List<Integer> ids = List.of(7, 8, 9);

        // 1. Nối thêm vào Collection<Number>.
        List<Number> appended = new ArrayList<>(List.of(100));
        appendAll(ids, appended);
        System.out.println(appended); // [100, 7, 8, 9]

        // 2. Tạo một danh sách mới, không thay đổi nguồn.
        List<Number> copied = toMutableList(ids);
        copied.add(2.5);
        System.out.println(copied);   // [7, 8, 9, 2.5]
        System.out.println(ids);      // [7, 8, 9]

        // 3. Ghi đè các vị trí đầu tiên, đích phải đủ size.
        List<Number> replaced =
                new ArrayList<>(Arrays.asList(-1, -1, -1, 99));
        Collections.copy(replaced, ids);
        System.out.println(replaced); // [7, 8, 9, 99]

        // 4. Chuyển kiểu thành chuỗi trong quá trình sao chép.
        List<String> labels = mapToList(ids, id -> "ID-" + id);
        System.out.println(labels);   // [ID-7, ID-8, ID-9]
    }
}
~~~

Save the code to `CollectionCopyDesignDemo.java` and run:

~~~bash
javac CollectionCopyDesignDemo.java
java CollectionCopyDesignDemo
~~~

The example uses `List.of` (Java 9+) and `Function`, lambdas (Java 8+) because they remain widely used. The generic and wildcard rules underlying the signatures have existed since Java 5.

**Note on the `appendAll` example:** Checking `source == destination` only blocks the case where the exact same instance is passed for both parameters. If two different views or wrappers mutate the same backing structure, that check will not detect it. The method's contract still requires the source to remain stable while data is added to the destination.

## 8. If Elements Need Transformation, It Is Mapping Rather Than Pure Copying

A typical copy API preserves **elements** by reference or value. If you want to convert `Integer` to `String`, describe the transformation explicitly:

~~~java
static <S, R> List<R> mapToList(
        Iterable<? extends S> source,
        java.util.function.Function<? super S, ? extends R> mapper)
~~~

Type parameters and wildcards have clear roles:

1. `S` is the source type; `R` is the result type.
2. `Iterable<? extends S>` is a **source supplying** objects usable as `S`.
3. `Function<? super S, ? extends R>` **consumes** `S` and **produces** `R`.
4. `List<R>` retains result type information: the caller receives a list of strings if `mapper` returns `String`, with no cast needed.

Distinguish this from **deep copy**: a mapper can create independent objects if written to do so, yet generics do not automatically perform deep copies. For instance, `Function.identity()` returns the same reference; a mapper constructing object copies can create new data depending on its logic.

## 9. Shallow Copy, Defensive Copy, and Element Ownership

Suppose objects stored in a list have mutable state:

~~~java
final class Counter {
    int value;

    Counter(int value) {
        this.value = value;
    }
}

List<Counter> source = new ArrayList<>();
source.add(new Counter(1));

List<Counter> copy = new ArrayList<>(source);
copy.get(0).value = 99;

System.out.println(source.get(0).value); // 99
~~~

`source` and `copy` are two **different list objects**, yet both hold references to **the same `Counter` object**. `List.copyOf(source)` does not automatically deep-copy `Counter` either.

If the API must completely isolate element state, cloning logic must be defined for the specific data type, for example:

~~~java
List<Counter> independent = mapToList(
        source, original -> new Counter(original.value));
~~~

In this example, the mapper creates a new `Counter` for each element. For complex object graphs, a "deep copy" may need to handle cyclic references, shared objects, identity, and system resources. No simple generic method can automatically guarantee deep copy for arbitrary `T`.

**Defensive copy** is a measure to isolate the exposed **collection structure**:

~~~java
final class Registry<T> {
    private final List<T> items;

    Registry(Collection<? extends T> input) {
        this.items = List.copyOf(input);
    }

    List<T> items() {
        return items;
    }
}
~~~

Here, `Registry` stores an unmodifiable list while preventing structural changes from the source collection after creation. If `T` is a mutable object, anyone holding a reference to an element can still mutate that element's state. Therefore, `Registry<T>` above should not be described as "deeply immutable".

## 10. Edge Cases: Decisions and Risk Control

### 10.1. Source and Destination Are the Same Collection

~~~java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));
// appendAll(values, values); // Bị hàm ví dụ chặn chủ động.
~~~

Adding elements into the very list being iterated typically causes the iterator to detect structural modification and throw `ConcurrentModificationException`. However, do not rely on that exception as a control mechanism for all concurrent modifications: iterators have differing contracts. With `Set`, duplicate elements might not trigger a structural change; that still does not turn self-copying into a clear API contract.

If you want to **allow copying a collection into itself**, take a snapshot of the source first and then append:

~~~java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));
List<Integer> snapshot = new ArrayList<>(values);
values.addAll(snapshot);

System.out.println(values); // [1, 2, 3, 1, 2, 3]
~~~

The snapshot protects iteration from changes **caused by writing to the destination itself**. It does not on its own solve another thread concurrently modifying the source.

### 10.2. Destination Rejects the Operation or Element

~~~java
List<Integer> source = List.of(1, 2);
List<Number> destination = List.of(0, 0);

// destination.addAll(source); // UnsupportedOperationException.
~~~

A `Collection<? super T>` is guaranteed to be **type-valid for `T`**; it is not guaranteed to be modifiable. A `Set` may deduplicate; some collections reject `null`; some collections enforce element restriction rules. The API contract must document the constraints calling code must satisfy.

### 10.3. Mid-Operation Failure and Atomicity

~~~java
for (T item : source) {
    destination.add(item); // Có thể thành công nhiều lần rồi mới thất bại.
}
~~~

Having a proper generic signature does not make an operation **atomic**. If adding the fourth element fails, the first three elements may already have been written. Similarly, `Collection.addAll` does not by default provide transactional behavior across all implementations.

If all-or-nothing is required, design a dedicated mechanism—such as working on a temporary copy, checking preconditions first, and then publishing the new result instead of mutating the passed-in collection. However, **temporary copying does not make a series of `add` calls onto a destination atomic**; atomic updates to shared data require synchronization, reference replacement, or transactions appropriate to the architecture.

### 10.4. Multi-Threaded Concurrent Access

`List<T>`, wildcards, and generics provide no thread-safety guarantees. If another thread modifies an `ArrayList` while it is being iterated, the program may fail or produce inconsistent results. Choose appropriate data structures, snapshots, and synchronization when operations occur concurrently.

### 10.5. `null` Values and Special Collections

`ArrayList` permits `null` elements; `List.of` and `List.copyOf` reject `null`. A copy method may choose to:

- **Preserve `null`** and let the destination collection decide whether to accept it.
- **Reject `null`** immediately upon reading elements using `Objects.requireNonNull`.
- **Skip `null`** if business logic requires, though this must be documented because it is a filtering operation.

Do not silently change the `null` policy merely because of switching from one API to another.

## 11. Performance and Choosing Standard APIs

The time complexity of reading and adding `n` elements is typically **O(n)** if `add` on the destination has amortized O(1) cost, such as appending sequentially to an `ArrayList` (with memory expansion amortized). Using a structure with a different `add` cost changes total cost; generics do not determine collection performance.

When the goal is creating a new list from an existing `Collection`, `new ArrayList<>(source)` is clear and often advantageous because the implementation can leverage the collection's size and copying capabilities. Do not rewrite loops just to "optimize" without a specific requirement.

| Problem | Standard API to Check First |
| --- | --- |
| Appending from a `Collection<? extends E>` | `destination.addAll(source)` |
| Overwriting initial positions in two `List`s | `Collections.copy(destination, source)` |
| Creating a new mutable list from a `Collection` | `new ArrayList<>(source)` |
| Creating an unmodifiable result list without `null` | `List.copyOf(source)` |
| Reading only from `Iterable` then appending to `Collection` | Helper method with PECS if standard API does not cover it |
| Transforming elements before collecting into a list | `Function`/`map` or an appropriate Stream pipeline |

Beyond the generic APIs from Java 5, modern Java has `Stream.map` and `Stream.toList` (Java 16+) to produce an unmodifiable result list from a pipeline. Choosing Stream or a loop should be based on readability, maintainability, and data-processing requirements; there is no rule that Streams are always faster.

## 12. Checklist for Reviewing a Generic Copy Method

Before publishing a method in a library, answer clearly:

1. **What is the copy contract?** Appending, overwriting positions, or returning a new collection?
2. **Is the type flow accurate?** Is source `<? extends T>`, destination `<? super T>` when needed; is the type relationship between parameters preserved?
3. **What is the mutation contract?** Must destination support `add` or `set`? Are order and duplicate elements preserved?
4. **Can source and destination share data?** Does the API allow or detect same-instance, view, and aliasing cases?
5. **What are the null and error policies?** Document possible exceptions and partial updates.
6. **Deep or shallow copy?** If elements are mutable, do the new objects and source objects still share references?
7. **Is there a standard API alternative?** Only introduce a custom abstraction when it expresses a useful extra contract.
8. **Are there concurrent access requirements?** Generics do not automatically provide concurrency or atomicity.

## 13. Practice Exercises

### Exercise 1 — Predicting Output

~~~java
List<Integer> source = List.of(1, 2);
List<Number> target = new ArrayList<>(List.of(9, 9, 9));

target.addAll(source);
System.out.println(target); // (A)

Collections.copy(target, source);
System.out.println(target); // (B)
~~~

**Answer:** (A) is `[9, 9, 9, 1, 2]` because `addAll` appends. (B) is `[1, 2, 9, 1, 2]` because `Collections.copy` only overwrites the first two positions.

### Exercise 2 — Checking Type Signatures

Given:

~~~java
List<Integer> ids = List.of(1, 2);
List<Number> numbers = new ArrayList<>();
List<String> words = new ArrayList<>();

appendAll(ids, numbers); // (1)
// appendAll(ids, words); // (2)
~~~

(1) is valid. (2) does not compile because `Integer` cannot be safely added into `List<String>`. Explain using `? extends T` / `? super T` and identify a suitable type `T` for call (1).

### Exercise 3 — Unmodifiable Collection

Create a `List<Integer>` from `List.of(1, 2, 3)` and try using `Collections.copy` to write into that list. Why is the generic signature valid yet the operation still fails at runtime? **Hint:** `List.of` returns an unmodifiable list; `Collections.copy` requires a destination supporting `set`.

### Exercise 4 — Designing a Copy Method with Transformation

Write:

~~~java
static <S, R> void transformInto(
        Iterable<? extends S> source,
        Collection<? super R> destination,
        java.util.function.Function<? super S, ? extends R> mapper) {
    // Viết phần kiểm tra đầu vào và vòng lặp.
}
~~~

Test with `List<Integer>`, function `id -> "ID-" + id`, and destination `Collection<CharSequence>`. Analyze what happens if `mapper` throws an exception on the third element: could the first two elements already have been added?

### Exercise 5 — Proposing a Design for Mutable Objects

An API returns `List<Customer>` from an internal list without allowing callers to modify internal data. Explain why `List.copyOf` alone may not suffice if `Customer` is mutable. Propose returning immutable output data or creating an independent copy for each `Customer` before returning.

## 14. Takeaways

- **Designing a copy method starts with the behavioral contract:** appending, overwriting, or creating a new collection.
- **`<T>` combined with `? extends T` for source and `? super T` for destination** enables safe copying from a subtype-element collection to a compatible supertype-element collection.
- **`addAll`, `Collections.copy`, `new ArrayList<>(source)`, and `List.copyOf` behave differently**; choose properly based on mutation needs, destination size, and modifiability.
- **Generics guarantee compile-time type relationships**; they do not determine concurrency, atomicity, `null` handling, or deep-copy level.
- **Copying a collection is usually a shallow copy**: collection structure can be independent while elements remain shared references.

When possible, use Java's standard APIs; when building a custom general-purpose method, express the data flow accurately with generics and clearly document operational limits so callers can use it safely.
