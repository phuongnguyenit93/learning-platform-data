# Invariance of Generic Types

> **Chapter:** Wildcard  
> **Scope:** Module `JAVA_VERSION_JAVA5` — Java 5 foundations still used in modern Java. This lesson focuses on the **invariance** (*invariance*) of generic types and how to use wildcards to design flexible yet type-safe APIs. The examples clearly distinguish mechanisms present since Java 5 from syntax or APIs added in later versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why the inheritance relationship between `Integer` and `Number` does not automatically translate into an inheritance relationship between `List<Integer>` and `List<Number>`.
2. Distinguish generic **invariance** from array **covariance** in Java.
3. Choose appropriately among `List<T>`, `List<? extends T>`, `List<? super T>`, or `List<?>` depending on reading, writing, and passing data.
4. Explain common compilation errors and fix them with appropriate generic signatures without relying on raw types or unchecked casts.
5. Apply this principle to `Collection`, `Map`, `Comparator`, `Future`, `AtomicReference`, and APIs that remain practical in modern Java.
6. Understand the limitations: wildcards do not automatically create immutable collections, do not replace synchronization, and do not guarantee all business rules.

## 2. What Is Generic Invariance?

In Java, `Integer` is a subtype of `Number`, and `String` is a subtype of `Object`:

~~~java
Integer count = 10;
Number numericValue = count;  // Hợp lệ: Integer là subtype của Number.

String label = "ready";
Object anyValue = label;      // Hợp lệ: String là subtype của Object.
~~~

However, if `S` is a subtype of `T`, that **does not** mean `List<S>` is a subtype of `List<T>`:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> integers = new ArrayList<>();
integers.add(10);

// List<Number> numbers = integers;
// LỖI BIÊN DỊCH: List<Integer> không phải List<Number>.

List<Number> numbers = new ArrayList<>();
numbers.add(10);      // Integer là Number.
numbers.add(2.5);     // Double cũng là Number.
~~~

This rule is called **generic invariance**: when a generic type `G<T>` is parameterized with two different concrete types, a subtyping relationship between the two type arguments does not automatically imply a subtyping relationship between the two `G<...>` types.

Written in notation:

~~~text
Integer <: Number

NHƯNG:

List<Integer> </: List<Number>
List<Number>  </: List<Integer>
~~~

The notation `<:` means "is a subtype of", while `</:` means "is not a subtype of". This rule also applies to `Set<E>`, `Collection<E>`, `Map<K,V>`, and custom generic classes/interfaces written by an application.

**Main point:** Java still allows passing a list of integers where **a source that only reads `Number`** is expected. To express that requirement, Java uses wildcards; there is no need to remove generic invariance.

## 3. Why Does Java Need Invariance?

Suppose Java allowed assigning `List<Integer>` to a `List<Number>` variable. Then code using the `List<Number>` variable would be allowed to add a `Double` into the original list:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> integers = new ArrayList<>();
integers.add(1);

// Giả sử phép gán sau được cho phép (thực tế KHÔNG biên dịch):
// List<Number> numbers = integers;
// numbers.add(3.14);          // Hợp lệ với List<Number>, sai với List<Integer>.
// Integer first = integers.get(1); // Hợp đồng kiểu bị phá vỡ.
~~~

If that happened, the promise "every element of `List<Integer>` has type `Integer`" would no longer hold. The compiler could not protect element retrievals according to the declared type.

Similarly, the reverse direction is also invalid: `List<Number>` may contain `Integer`, `Double`, `Long`, etc., so it cannot be treated as `List<Integer>`.

This reasoning does not depend on what elements the list *currently* contains. **The compiler checks the type contract**, not merely observing data in a single run:

~~~java
List<Number> values = new ArrayList<>();
values.add(1);
values.add(2);

// List<Integer> ints = values;
// Vẫn lỗi dù hiện tại values chỉ chứa Integer.
~~~

If you truly need a new `Integer` list, inspect/convert each element and create a destination list with the appropriate type. Do not use unchecked casts to trick the compiler.

## 4. A Type Relationship Diagram to Remember

~~~text
                Object
                   ^
                   |
                 Number
                 ^    ^
                 |    |
             Integer Double

      Các kiểu generic KHÔNG đi theo những mũi tên này:

       List<Integer>       List<Number>
             X-------------------X
                 Không gán được

      Nhưng cả hai có thể được nhìn qua:

              List<? extends Number>
                  ^          ^
                  |          |
       List<Integer>      List<Number>
~~~

Be sure to read the diagram's meaning accurately:

- `List<Integer>` and `List<Number>` are not two types with a direct subtyping relationship.
- **Both are assignable** to a `List<? extends Number>` reference.
- `List<? extends Number>` is a **wildcard type**, representing a list with some concrete element type that is a subtype of `Number`. The exact element type is unknown at the point where this reference is used.
- A wildcard reference variable does not copy the list and does not alter the type of the original object; it only restricts the operations the compiler permits through that reference.

That is the foundation for understanding why wildcards are necessary as soon as you want to read or write data through a general API.

## 5. `? extends T`: Expanding the Ability to **Read** from Subtypes

Consider a function that sums numeric values:

~~~java
import java.util.ArrayList;
import java.util.List;

public class NumberReader {
    static double sum(List<? extends Number> source) {
        double total = 0;
        for (Number number : source) {
            total += number.doubleValue();
        }
        return total;
    }

    public static void main(String[] args) {
        List<Integer> integers = new ArrayList<>();
        integers.add(1);
        integers.add(2);

        List<Double> decimals = new ArrayList<>();
        decimals.add(1.5);
        decimals.add(2.5);

        List<Number> numbers = new ArrayList<>();
        numbers.add(4);
        numbers.add(0.5);

        System.out.println(sum(integers)); // 3.0
        System.out.println(sum(decimals)); // 4.0
        System.out.println(sum(numbers));  // 4.5
    }
}
~~~

With the parameter `List<? extends Number>`, the compiler guarantees every element read out can be treated as `Number`. Therefore we can call `doubleValue()` without casting.

### 5.1. Why can't `Number` be added to the source?

~~~java
static void inspect(List<? extends Number> values) {
    Number first = values.get(0); // Hợp lệ nếu danh sách không rỗng.

    // values.add(10);           // Lỗi biên dịch.
    // values.add(3.14);         // Lỗi biên dịch.
    // values.add((Number) 10);  // Vẫn lỗi biên dịch.

    // values.add(null);         // Hợp lệ về kiểu, nhưng thường không cần.
}
~~~

Because the reference could be pointing to `List<Integer>`, `List<Double>`, or another subtype of `Number`, the compiler cannot tell whether adding `Integer`/`Double` matches the actual element type.

**Remember:** "`extends` is read-only" is a quick mnemonic about **the ability to add typed elements**; it does not mean the entire list cannot be mutated. One can still call operations like `clear()` or `remove(...)` if the implementation permits. `List<? extends Number>` is **not** an "immutable list".

### 5.2. Type of the element read out

~~~java
List<? extends Number> values = new ArrayList<Integer>();

Number value = values.get(0); // Biên dịch được; chạy sẽ lỗi nếu list rỗng.
// Integer exact = values.get(0); // Không biên dịch.
~~~

The example above illustrates **return type**; because the list is empty, `get(0)` must not be executed without adding an element first. A runnable example can be written as follows:

~~~java
List<Integer> source = new ArrayList<>();
source.add(42);

List<? extends Number> values = source;
Number value = values.get(0); // 42
// Integer exact = values.get(0); // Không thể biết đây chắc chắn là Integer.
~~~

Through the wildcard reference, the compiler only knows the element is a `Number`. Perform a runtime type check if you truly need to handle a specific subtype, and only do so when the application contract requires it.

## 6. `? super T`: Expanding the Ability to **Write** to Supertypes

If a source can be a list of a subtype, then a destination receiving values can be a list carrying type `T` or **a supertype of `T`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class IntegerWriter {
    static void addDefaults(List<? super Integer> destination) {
        destination.add(10);
        destination.add(20);
        destination.add(Integer.valueOf(30));
    }

    public static void main(String[] args) {
        List<Integer> ints = new ArrayList<>();
        List<Number> numbers = new ArrayList<>();
        List<Object> objects = new ArrayList<>();

        addDefaults(ints);
        addDefaults(numbers);
        addDefaults(objects);

        // List<Double> decimals = new ArrayList<>();
        // addDefaults(decimals); // Không hợp lệ.
    }
}
~~~

Why do `List<Integer>`, `List<Number>`, and `List<Object>` all accept `Integer`? Because every element type listed above can hold an `Integer` object.

### 6.1. Why are reads only guaranteed to be `Object`?

~~~java
static void writeAndRead(List<? super Integer> destination) {
    destination.add(7);

    Object value = destination.get(0); // Hợp lệ nếu có ít nhất một phần tử.
    // Integer exact = destination.get(0); // Lỗi biên dịch.
}
~~~

A `List<? super Integer>` reference can be `List<Object>`, which can hold `String`, `Integer`, and many other types. Therefore, **you must not assume every element already in the list is an `Integer`**.

Another note: `List<? super Integer>` allows adding `Integer`, not an arbitrary `Number`:

~~~java
static void insert(List<? super Integer> target) {
    target.add(5);  // Hợp lệ.
    // Number n = 5;
    // target.add(n); // Không biên dịch: n có kiểu Number.
    // target.add(2.5); // Không biên dịch: Double không phải Integer.
}
~~~

This rule also protects the case where the actual destination is `List<Integer>`.

## 7. Quick Comparison of the Four Signature Forms

| Parameter Type | Can Be Passed | Safely Read Elements As | Safely Add Typed Elements | When Appropriate |
|---|---|---|---|---|
| `List<Number>` | `List<Number>` | `Number` | `Number` and its subtypes | Both reading and writing, exact type parameter known |
| `List<? extends Number>` | `List<Integer>`, `List<Double>`, `List<Number>`... | `Number` | Cannot add an arbitrary `Number` | Source supplying numbers |
| `List<? super Integer>` | `List<Integer>`, `List<Number>`, `List<Object>` | `Object` | `Integer` | Destination receiving integers |
| `List<?>` | `List<String>`, `List<Integer>`, etc. | `Object` | Cannot add non-`null` elements | Only structural processing, no need to know element type |

**Note:** `List<?>` may allow `add(null)` at the compiler level, but a specific implementation may reject `null` or forbid mutation. The table only describes **type safety**, not asserting that a collection is always mutable or accepts `null`.

Distinguish two questions:

1. **Does the type allow the operation?** Decided at compile time by `List<T>` or the wildcard.
2. **Can the concrete object perform the operation?** Depends on the implementation and data; for example, `List.of(...)` (Java 9+) does not allow mutation and will throw `UnsupportedOperationException` when calling modifying methods.

## 8. PECS: Producer Extends, Consumer Super

PECS is the rule for choosing a wildcard based on a parameter's role in a **method**:

- **Producer Extends:** if a parameter primarily supplies data to the method, use `? extends T`.
- **Consumer Super:** if a parameter primarily receives data of type `T` from the method, use `? super T`.

Example transferring elements from source to destination:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

public class TransferExample {
    static <T> void appendAll(
            Collection<? super T> destination,
            Iterable<? extends T> source) {
        for (T item : source) {
            destination.add(item);
        }
    }

    public static void main(String[] args) {
        List<Integer> ids = new ArrayList<>();
        ids.add(11);
        ids.add(12);

        List<Number> numbers = new ArrayList<>();
        appendAll(numbers, ids);

        List<Object> objects = new ArrayList<>();
        appendAll(objects, ids);

        System.out.println(numbers); // [11, 12]
        System.out.println(objects); // [11, 12]
    }
}
~~~

Here, a type parameter `T` connects **data from the source** with **data the destination can accept**. When called with `List<Integer>` and `List<Number>`, the compiler finds a compatible relationship, such as choosing `T = Integer`.

Using Java's built-in mechanism is even simpler if the needed task already has a standard API:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Integer> source = Arrays.asList(1, 2, 3);
List<Number> destination = new java.util.ArrayList<>(
        Arrays.asList(0, 0, 0)
);

Collections.copy(destination, source);
System.out.println(destination); // [1, 2, 3]
~~~

The core signature of `Collections.copy` is:

~~~java
public static <T> void copy(
        List<? super T> dest,
        List<? extends T> src)
~~~

This method requires **the destination list to already have at least as many slots as the source list**; it replaces elements at corresponding positions rather than automatically growing the destination list. If the destination is too short, the method throws `IndexOutOfBoundsException`. This is why the example pre-populated three elements in the destination.

`Collections.copy`, generics, and wildcards have existed since Java 5; the diamond operator `<>` in the example appeared in Java 7.

## 9. `List<T>` Still Has Its Place: When Both Reading and Writing the Same Type

PECS does not require every parameter to have a wildcard. If an algorithm needs to **read and write values of the same known type**, `List<T>` is often clearer:

~~~java
import java.util.List;

class Replacements {
    static <T> void replaceFirst(List<T> values, T replacement) {
        if (!values.isEmpty()) {
            values.set(0, replacement);
        }
    }
}
~~~

Here `T` maintains the same relationship between the list's element type and the replacement value. Using `List<? extends T>` for the `values` parameter would lose the ability to arbitrarily replace with a `T`, because the list's actual element type could be narrower than `T`.

Understand precisely: `<T>` constrains **type compatibility**; it does not guarantee two values always belong to the exact same runtime class. The compiler can infer a common supertype when doing so satisfies the contract.

Sometimes an API requires **the same element type across multiple parameters**:

~~~java
static <T> void replaceAllWith(List<T> destination, T value) {
    for (int i = 0; i < destination.size(); i++) {
        destination.set(i, value);
    }
}
~~~

When you want to share a specific type across an operation, keep the name `T` in the relevant positions. When only concerned with source/destination subtyping relationships, use wildcards to avoid unnecessary restrictions.

## 10. Invariance Does Not Mean "Every Generic API Only Accepts One Exact Type"

Consider three examples:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> ints = new ArrayList<>();

// 1. Không hợp lệ — bất biến:
 // List<Number> a = ints;

// 2. Hợp lệ — tham chiếu wildcard đọc Number:
List<? extends Number> b = ints;

// 3. Hợp lệ — tham chiếu không cần biết phần tử:
List<?> c = ints;

// 4. Hợp lệ — mọi danh sách cũng là Object:
Object d = ints;
~~~

Although line 1 is invalid, the compiler still permits the **safe** assignment paths on the subsequent lines. The term "invariance" describes **subtyping between specific instantiations of a generic**, not claiming that generic types cannot be used polymorphically.

### 10.1. Class and interface inheritance still works

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

ArrayList<Integer> arrayList = new ArrayList<>();
List<Integer> list = arrayList;                // Hợp lệ.
Collection<Integer> collection = arrayList;    // Hợp lệ.
Iterable<Integer> iterable = arrayList;        // Hợp lệ.
~~~

`ArrayList<E>` implements `List<E>`; `List<E>` extends `Collection<E>`; `Collection<E>` extends `Iterable<E>`. The assignments above preserve **the same type argument `Integer`** and follow the inheritance hierarchy of the classes/interfaces themselves.

Do not confuse this rule with wanting to turn `List<Integer>` into `List<Number>`. Those are **two different kinds of relationships**.

### 10.2. Generic types designed as read-only are still invariant by default

~~~java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

Box<Integer> integerBox = new Box<>(42);
// Box<Number> numberBox = integerBox; // Lỗi biên dịch.
Box<? extends Number> readableBox = integerBox;
Number value = readableBox.get();
~~~

Even though `Box<T>` only has a getter, Java does not automatically mark this generic class as "covariant" based on its existing methods. Wildcards at **the type use site** are what provide a safe covariant view.

## 11. Comparison with Arrays: Java Arrays Have Covariance and Runtime Checks

Java arrays follow a different rule: if `Integer` is a subtype of `Number`, then `Integer[]` is also a subtype of `Number[]`. The assignment is valid, but the JVM must check the element type on writes:

~~~java
public class ArrayCovarianceExample {
    public static void main(String[] args) {
        Integer[] integers = {1, 2};
        Number[] numbers = integers; // Hợp lệ: array covariance.

        numbers[0] = 3;   // Hợp lệ: 3 được boxing thành Integer.

        try {
            numbers[1] = 2.5; // Biên dịch được, ném ArrayStoreException.
        } catch (ArrayStoreException ex) {
            System.out.println("Không thể thêm Double vào Integer[]");
        }
    }
}
~~~

Comparison table:

| Characteristic | Array `Integer[]` | Generic `List<Integer>` |
|---|---|---|
| Relationship with `Number[]` / `List<Number>` | `Integer[]` is assignable to `Number[]` | `List<Integer>` is not assignable to `List<Number>` |
| Element checking | Arrays know their component type at runtime; wrong writes cause `ArrayStoreException` | Compiler checks generic types; errors usually caught before running |
| Runtime mechanism | Arrays retain component type (*reified*) | Generics primarily use *type erasure* |
| Extending input for reading | `Number[]` can hold an `Integer[]` array reference | Use `List<? extends Number>` |
| Mistake to avoid | Thinking covariant array assignment means anything can be written | Trying to force `List<Integer>` into `List<Number>` |

Generic invariance helps prevent many errors that arrays only detect once the program is running. However, generic types do not eliminate all runtime errors: unchecked casts, raw types, null, and library operations can still throw exceptions.

**Do not conclude that arrays in general are obsolete.** Arrays remain practical when fixed-size structures, array APIs, primitive data, or performance control are needed. This lesson compares **type rules**, not recommending abandoning arrays.

## 12. `Map<K, V>`: Invariance in Both Keys and Values

`Map` has two type parameters. Even though `String <: Object` and `Integer <: Number`, the following assignment is still invalid:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<>();
counts.put("ok", 3);

// Map<Object, Number> wider = counts; // Lỗi biên dịch.
~~~

If the assignment were allowed, users of `wider` could insert a `Long` key or `Double` value, breaking the original `Map<String, Integer>` contract.

When an API only needs to **read** keys/values, wildcards can be used in both positions:

~~~java
Map<String, Integer> counts = new HashMap<>();
counts.put("ok", 3);

Map<? extends CharSequence, ? extends Number> source = counts;

for (Map.Entry<? extends CharSequence, ? extends Number> entry
        : source.entrySet()) {
    CharSequence key = entry.getKey();
    Number value = entry.getValue();
    System.out.println(key + ": " + value);
}

// source.put("new", 5); // Không biên dịch qua wildcard extends.
~~~

If an API only needs to **write** `String`/`Integer` pairs into a map that may use supertypes:

~~~java
static void record(
        Map<? super String, ? super Integer> destination) {
    destination.put("created", 1);
    destination.put("updated", 2);

    Object result = destination.get("created");
    // Integer exact = destination.get("created"); // Không bảo đảm.
}
~~~

The example can be called with `Map<String, Integer>`, `Map<Object, Number>`, etc. Note that `Map.get(Object)` naturally accepts `Object`; that is a standard API signature choice and does not remove the invariance rule of `Map<K, V>`.

### 12.1. When copying entries between two map types

~~~java
import java.util.HashMap;
import java.util.Map;

public class MapTransfer {
    static <K, V> void copyInto(
            Map<? extends K, ? extends V> from,
            Map<? super K, ? super V> to) {
        for (Map.Entry<? extends K, ? extends V> entry
                : from.entrySet()) {
            to.put(entry.getKey(), entry.getValue());
        }
    }

    public static void main(String[] args) {
        Map<String, Integer> counters = new HashMap<>();
        counters.put("A", 1);
        counters.put("B", 2);

        Map<Object, Number> storage = new HashMap<>();
        copyInto(counters, storage);
        System.out.println(storage);
    }
}
~~~

Here `K` and `V` link both sides of the copy. When built-in functionality suffices, prefer `Map.putAll`: its signature also supports copying from maps with compatible keys and values via wildcards.

## 13. `Comparator<? super T>`: Consumers Are Not Necessarily Collections

The `? super T` rule is not only for lists that receive elements. It also fits **objects that process values of type `T`**.

`Comparator<T>` takes two values of type `T` to compare. A comparator that can compare any `Number` can also sort a list of `Integer`:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

public class ComparatorExample {
    public static void main(String[] args) {
        Comparator<Number> byNumericValue = (a, b) ->
                Double.compare(a.doubleValue(), b.doubleValue());

        List<Integer> values = new ArrayList<>(Arrays.asList(12, 3, 8));
        Collections.sort(values, byNumericValue);

        System.out.println(values); // [3, 8, 12]
    }
}
~~~

`Collections.sort(List<T>, Comparator<? super T>)` has a broad enough contract to accept `Comparator<Number>` for `List<Integer>`. It does not mean `Comparator<Number>` is a `Comparator<Integer>`; the wildcard simply says the algorithm needs an object **capable of receiving** `Integer`s to compare.

The lambda in the example appeared in Java 8. Generic `Comparator<T>` and `Collections.sort` with a comparator parameter are standard APIs still in use.

**Design point:** choose the `? super T` direction based on **the role of consuming values**, not on whether that object has an `add` method.

## 14. Generic Invariance in Modern Concurrency APIs

The `java.util.concurrent` foundation introduced in Java 5 also uses generics. The invariance rules apply just like with collections.

### 14.1. `Future<V>` represents the result type

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

class FutureReader {
    static Number readNumber(Future<? extends Number> future)
            throws InterruptedException, ExecutionException {
        return future.get();
    }
}
~~~

The method can accept `Future<Integer>` or `Future<Double>`, because they are **sources supplying results readable as `Number`**:

~~~java
// Future<Integer> countFuture = executor.submit(() -> 42);
// Number value = FutureReader.readNumber(countFuture);
~~~

The lambda in the `submit` call is Java 8 syntax; `ExecutorService`, `Future`, and `Callable<V>` date from Java 5. `Future.get()` can block the thread, throwing `InterruptedException` or `ExecutionException`; wildcards only help handle **the result type**, not execution errors or task interruption/cancellation.

### 14.2. `AtomicReference<T>` can be read and written, so it is invariant

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Integer> counter = new AtomicReference<>(1);

// AtomicReference<Number> wrong = counter; // Lỗi biên dịch.

AtomicReference<? extends Number> readable = counter;
Number current = readable.get();

// readable.set(3.5); // Không biên dịch.

AtomicReference<? super Integer> writable = counter;
writable.set(2);      // Hợp lệ.
Object updated = writable.get();
~~~

`AtomicReference<T>` allows `set(T)`, so treating `AtomicReference<Integer>` as `AtomicReference<Number>` would break the type contract just like `List<Integer>`. Atomic operations themselves have their own concurrency rules; wildcard types do not create thread safety for mutable objects held inside the reference.

Similarly, `BlockingQueue<Integer>` is not `BlockingQueue<Number>`, even though both are used in producer–consumer models. If you want an API to accept any queue capable of supplying `Number`, you can consider `BlockingQueue<? extends Number>` and its corresponding operational restrictions.

## 15. Wildcard Capture: The Compiler Can Still "Know" the Unnamed Type

A wildcard such as `?` represents a **concrete yet unknown type** in the usage context, not a type that is sometimes `Integer` and sometimes `String` within the same list.

The following example wants to take the first element and append a copy of it to the end of the list:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class CaptureExample {
    static void duplicateFirst(List<?> values) {
        duplicateFirstTyped(values);
    }

    private static <T> void duplicateFirstTyped(List<T> values) {
        if (!values.isEmpty()) {
            values.add(values.get(0));
        }
    }

    public static void main(String[] args) {
        List<String> names =
                new ArrayList<>(Arrays.asList("Lan", "Minh"));
        duplicateFirst(names);
        System.out.println(names); // [Lan, Minh, Lan]
    }
}
~~~

The `<T>` helper method lets the compiler assign a temporary type name to the **captured** wildcard, enabling a value read from `List<T>` to be safely written back into **that very same list**.

This **does not** allow writing an arbitrary `Object` value into `List<?>` or copying unchecked between two independent `List<?>` instances. Each wildcard may represent a different element type.

You must also choose a mutable collection when the operation needs to change size. Passing `List.of(...)` (Java 9+) or a fixed-size list from `Arrays.asList(...)` can cause `add` to throw `UnsupportedOperationException`. Wildcard capture solves a **type** issue, not changing the mutability of an implementation.

## 16. Type Erasure and Dangerous "Workarounds"

Java generics are primarily implemented with *type erasure*: the compiler checks parameterized types, but Java usually does not create separate runtime classes for each combination of `List<Integer>`, `List<Number>`, or `List<String>`.

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> ints = new ArrayList<>();
List<Number> numbers = new ArrayList<>();

System.out.println(ints.getClass() == numbers.getClass()); // true
~~~

**Erasure is not a reason to ignore invariance.** Invariance is a compile-time rule to preserve type safety; erasure is an implementation mechanism. Some generic signature metadata can still be stored and read via reflection, but `getClass()` does not distinguish two type arguments of `ArrayList`.

### 16.1. Do not use raw types to force assignments

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> ints = new ArrayList<>();
ints.add(1);

// Ví dụ cố tình nguy hiểm — KHÔNG dùng trong mã ứng dụng:
// List raw = ints;
// List<Number> forged = raw; // Cảnh báo unchecked.
// forged.add(2.5);
// Integer x = ints.get(1); // Có thể ném ClassCastException.
~~~

Raw types lose compiler generic checks, allowing wrong-typed values into data structures. If the compiler reports an incompatibility between `List<Integer>` and `List<Number>`, review the **API meaning** and use suitable wildcards/generic methods. Do not solve it by casting through a raw `List`.

### 16.2. Do not use runtime type checks with concrete generic types

~~~java
Object value = new ArrayList<String>();

if (value instanceof List<?>) {
    System.out.println("Đây là một List");
}

// if (value instanceof List<String>) { } // Không hợp lệ.
~~~

`List<String>` is not a type that can be fully determined by `instanceof` at runtime. If you need to ensure elements are all strings when reading untrusted data, check each element before moving them into a `String`-typed list.

## 17. Common Errors and Fixes

| Symptom | Cause | How to Fix |
|---|---|---|
| `List<Number> n = integers;` does not compile | `List` is invariant | If read-only: `List<? extends Number>`; if writing arbitrary numbers: create a separate `List<Number>` |
| Method `sum(List<Number>)` rejects `List<Integer>` | Signature requires exact `List<Number>` | Use `List<? extends Number>` or `Iterable<? extends Number>` |
| Cannot `add(10)` to `List<? extends Number>` | Actual subtype is unknown | Write through an exact-typed reference, or design a `? super Integer` destination |
| Reading `Integer` from `List<? super Integer>` errors | Elements may belong to a broader supertype | Read as `Object`; use `List<Integer>` if exact type is required |
| `Map<String,Integer>` cannot be assigned to `Map<Object,Number>` | Both parameters `K` and `V` are invariant | Use `? extends` for reading or `? super` for writing per role |
| `List<?>` disallows inserting concrete elements | Element type is unknown | Use a `<T>` generic method to capture if the written value comes from the same list |
| Casting via raw type compiles then fails with `ClassCastException` | Lost compile-time generic checking | Do not use raw types in new code; transform data with explicit checks |
| Thinking `List<? extends T>` is immutable | Wildcards only restrict type safety | Choose an explicit immutable API if data immutability is required |
| Thinking `Collection<T>` is always thread-safe | Type safety and thread safety are two separate issues | Use concurrent APIs, locks, or proper data-sharing models |

A suitable debugging workflow:

1. **Identify the role:** is the parameter supplying data, receiving data, or doing both?
2. **Read the signature:** is the list using `List<T>`, `List<? extends T>`, `List<? super T>`, or `List<?>`?
3. **Check subtyping relationships:** is the actual element type a subtype/supertype matching the constraint?
4. **Choose the signature:** use `extends` for producers, `super` for consumers, and `T` when reading and writing the same type.
5. **Check runtime conditions:** does the list have elements, is it mutable, does it contain `null`, is there concurrent access?

## 18. Practical Case Study: Summing, Appending, and Sorting API

Suppose an application processes groups of numbers from multiple sources:

- Measurement data may be `List<Integer>` or `List<Double>`.
- An aggregate store holds numbers as `List<Number>`.
- A comparator is defined at the `Number` level yet needs to be used for a list of `Integer`.

We can design three small methods, each using an appropriate type relationship:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

public class VarianceCaseStudy {
    // Producer: chấp nhận mọi nguồn cung cấp Number.
    static double total(Iterable<? extends Number> source) {
        double result = 0;
        for (Number value : source) {
            result += value.doubleValue();
        }
        return result;
    }

    // Producer + Consumer: chuyển các phần tử với kiểu tương thích.
    static <T> void append(
            Collection<? super T> destination,
            Iterable<? extends T> source) {
        for (T value : source) {
            destination.add(value);
        }
    }

    // Consumer: comparator có thể xử lý Integer qua Number.
    static void sortIntegers(
            List<Integer> source,
            Comparator<? super Integer> comparator) {
        Collections.sort(source, comparator);
    }

    public static void main(String[] args) {
        List<Integer> counts =
                new ArrayList<>(Arrays.asList(4, 1, 3));
        List<Double> weights =
                new ArrayList<>(Arrays.asList(1.5, 2.5));

        System.out.println(total(counts));  // 8.0
        System.out.println(total(weights)); // 4.0

        List<Number> archive = new ArrayList<>();
        append(archive, counts);
        append(archive, weights);
        System.out.println(archive); // [4, 1, 3, 1.5, 2.5]

        Comparator<Number> numericOrder =
                (a, b) -> Double.compare(a.doubleValue(), b.doubleValue());
        sortIntegers(counts, numericOrder);
        System.out.println(counts); // [1, 3, 4]
    }
}
~~~

All three ideas rest on Java 5 generics/wildcards. The lambda in `numericOrder` is a Java 8 feature; in Java 5, a `Comparator<Number>` could be created using an anonymous class. This lesson prefers syntax used in modern Java.

**Design limitation:** `total` assumes elements are non-`null`; the algorithm will throw `NullPointerException` if it receives `null`. To handle external data, establish a clear policy: reject, skip, or substitute missing values. Additionally, `doubleValue()` can lose precision for very large integers or decimal data requiring exact precision; for monetary domains, an appropriate numeric model like `BigDecimal` is needed rather than mechanically summing with `double`.

## 19. Practice Exercises

### Exercise 1 — Reading compilation errors

Given the snippet:

~~~java
List<Integer> ids = new java.util.ArrayList<>();
List<Number> values = ids;
values.add(3.5);
~~~

Answer:

1. Which line causes a compilation error, and why?
2. If the compiler allowed that line, how could the data type of `ids` be broken?
3. Fix the signature if the requirement is only to **read** the values as `Number`.

**Hint:** a `List<? extends Number>` reference allows reading; it does not allow adding `Double`.

### Exercise 2 — Producer and consumer

Write a `copyFirst` method accepting a `List<? extends T>` and a `List<? super T>`; if the source is non-empty, add the first element to the destination. Test with a `List<Integer>` source and `List<Number>` destination, then with `List<String>` and `List<Object>`.

### Exercise 3 — Map with two type parameters

Given `Map<String, Integer>`. Write a read-only method that prints each key as `CharSequence` and each value as `Number`. Design the signature so it accepts both `Map<String, Integer>` and `Map<String, Double>`.

### Exercise 4 — Arrays and generics

Explain why Java accepts:

~~~java
Number[] a = new Integer[2];
~~~

but does not accept:

~~~java
// List<Number> b = new ArrayList<Integer>();
~~~

If `a[0] = 2.5` is assigned, what happens? Why does the compiler block a similar action for `List<Integer>`?

### Exercise 5 — Wildcard capture

Write `duplicateFirst(List<?> values)` using a generic helper `<T>`. Ensure calls with `ArrayList<String>` and `ArrayList<Integer>` both compile; explain why the helper only re-adds an element already present in **the same** list.

### Exercise 6 — Generics in concurrency

Write a function taking `Future<? extends Number>` and returning `double` after calling `get()`. Handle exceptions properly according to the `Future.get()` contract. Test with `Future<Integer>` and `Future<Double>`; identify which part relates to invariance and which part relates to waiting for the task.

## 20. Self-Check Questions

1. Why does `Integer <: Number` not imply `List<Integer> <: List<Number>`?
2. Between `List<Number>` and `List<? extends Number>`, which accepts `List<Integer>`? Which allows adding `Double`?
3. When accepting `List<? super Integer>`, why can elements only be read safely as `Object`?
4. How does `List<?>` differ from `List<Object>` regarding accepted arguments and adding elements?
5. Why does `Collections.copy` need `<? super T>` on the destination and `<? extends T>` on the source?
6. Does using `List<? extends Number>` make a list immutable or thread-safe?
7. Why is `Number[] numbers = new Integer[2]` valid yet capable of causing `ArrayStoreException`?
8. Why can `Future<Integer>` not be assigned to `Future<Number>`, yet can be passed where `Future<? extends Number>` is expected?
9. If you need to both replace and read elements of the same list as type `T`, would you choose `List<T>` or `List<? extends T>`?
10. Why are raw types and unchecked casts not the proper fix when encountering generic invariance errors?

## 21. Summary

**Generic invariance is a crucial type-safety rule introduced alongside generics in Java 5 that retains its full value in modern Java.** Even if `Integer` is a subtype of `Number`, `List<Integer>` is still not a subtype of `List<Number>`, because a list writable via `List<Number>` could hold values incompatible with `List<Integer>`.

When you need to allow flexible yet valid type relationships, express the **usage role** of the parameter:

- `List<T>`: need to keep a clear type relationship `T`, especially when both reading and writing elements of the same type.
- `List<? extends T>`: reading data from a source whose element type is `T` or a subtype of `T`.
- `List<? super T>`: writing values of type `T` into a destination whose element type is `T` or a supertype of `T`.
- `List<?>`: only inspecting or performing structural operations without needing to know the concrete element type.

These rules recur across `Collection`, `Map`, `Comparator`, `Future`, and atomic classes. Understanding **invariance + wildcards + PECS** helps explain compile-time errors, design more general APIs, and maintain type checking without raw types or unsafe casts.
