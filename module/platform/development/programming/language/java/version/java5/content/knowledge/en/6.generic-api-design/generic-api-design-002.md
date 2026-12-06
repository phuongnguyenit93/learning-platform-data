# Designing Generic Container Classes

## Learning Objectives

A **generic data container** is a class that represents common structure and behavior while allowing users to choose the type of stored values. This mechanism has existed since **Java 5** and remains the foundation of modern Java APIs, from `List<E>` and `Map<K,V>` to application-defined value-holding classes.

After this lesson, you will be able to:

1. Choose type parameters `<T>`, `<K,V>` for a data container class; explain why a generic design is safer than `Object` and raw types.
2. Design the API for a **single-value** container: constructor, getter, factory method, immutable or mutable.
3. Design a **multi-element** container using `Collection<? extends T>`, `Collection<? super T>`, and **defensive copying** to manage data ownership.
4. Distinguish **class-level** type parameters from **method-level** type parameters; apply type inference, wildcards, and PECS for usable signatures.
5. Decide clear contracts for `null`, mutability, value equality, and identify limitations caused by **type erasure**.
6. Build and run a complete Java example, understanding the version compatibility of each syntax/API.

**Scope:** This lesson belongs to the **Designing Generic APIs** chapter of module `JAVA_VERSION_JAVA5`. Generic principles starting from Java 5 continue to apply; examples will explicitly note where utilities from Java 7/8 are used. The lesson covers only mechanisms, APIs, and design approaches that remain useful in modern Java.

---

## 1. Why Create a Generic Data Container Class?

A non-generic approach may store any value using `Object`:

```java
class ObjectBox {
    private final Object value;

    ObjectBox(Object value) {
        this.value = value;
    }

    Object get() {
        return value;
    }
}
```

Callers need to cast manually:

```java
ObjectBox box = new ObjectBox("Java");

String text = (String) box.get(); // Ép kiểu thủ công
// Integer count = (Integer) box.get(); // Biên dịch được, lỗi ClassCastException khi chạy
```

The issue here is not that `Object` is the wrong type: `Object` represents every reference type. The issue is that the API **cannot express the relationship** between the passed-in value type and the returned value type. The compiler cannot prevent users from performing an inappropriate cast.

The generic solution:

```java
class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

Usage:

```java
Box<String> word = new Box<>("Java");
String text = word.get();

Box<Integer> quantity = new Box<>(42);
Integer number = quantity.get();

// Integer invalid = word.get(); // Lỗi ngay khi biên dịch
```

Here, `T` is a **class type parameter**. Each usage `Box<String>`, `Box<Integer>` specifies the valid value type for that object's API. The compiler enforces this constraint without requiring users to cast manually.

### Three Decisions Needed Before Writing Code

Naming a class `Box<T>` only solves the **data type** part. A useful data-holding API must also answer:

- **Quantity and data roles:** one `T`, a pair `K,V`, or a collection of `T`?
- **Modification permissions:** may callers replace the value, add elements, or mutate the returned collection?
- **Validity:** is `null` accepted; is empty data valid; do business conditions need checking?

These decisions must be reflected through constructors, method names, return types, and the class contract description.

## 2. Starting with a Simple Value Container Class

Consider a class holding exactly **one value** and disallowing replacement after creation:

```java
public final class ValueBox<T> {
    private final T value;

    public ValueBox(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}
```

Meaning of components:

| Component | Role in API |
| --- | --- |
| `ValueBox<T>` | A class template with type parameter `T` |
| `private final T value` | Reference assigned only at construction; prevents external code from directly modifying the field |
| `ValueBox(T value)` | Constructor requiring a value compatible with `T` |
| `public T get()` | Getter preserving the type relationship with the class |
| `final class` | Prevents subclasses from altering guarantees made by the class through inheritance |

Using `final` on fields and the class helps build a stable API, yet **is not enough to guarantee all internal data is immutable**. If `T` is a mutable object, the state of that object itself can still change through another reference.

Example:

```java
java.util.List<String> names = new java.util.ArrayList<>();
names.add("An");

ValueBox<java.util.List<String>> box = new ValueBox<>(names);
names.add("Binh");

System.out.println(box.get()); // [An, Binh]
```

The `value` field reference did not change, but the `List<String>` object it points to was modified. To protect **collection contents**, a *defensive copy* policy is needed, which will be covered in Section 6.

### The Null Contract Must Be Clear

With the `ValueBox(T value)` constructor above, `null` is a valid value at the static type level:

```java
ValueBox<String> emptyValue = new ValueBox<>(null);
System.out.println(emptyValue.get() == null); // true
```

If business logic requires a **non-null** value, check it in the constructor or factory. For example with `java.util.Objects.requireNonNull` (available since **Java 7**):

```java
public ValueBox(T value) {
    this.value = java.util.Objects.requireNonNull(value, "value");
}
```

Choosing whether to allow or forbid `null` depends on the actual contract. Do not make callers guess: document or apply explicit, consistent validation across every initialization path.

## 3. Designing a Static Generic Factory Method

A generic class often provides a factory method so users do not need to repeat type arguments on the constructor.

```java
public final class ValueBox<T> {
    private final T value;

    private ValueBox(T value) {
        this.value = value;
    }

    public static <E> ValueBox<E> of(E value) {
        return new ValueBox<>(value);
    }

    public T get() {
        return value;
    }
}
```

How to call it:

```java
ValueBox<String> title = ValueBox.of("Generics");
ValueBox<Integer> count = ValueBox.of(15);

System.out.println(title.get()); // Generics
System.out.println(count.get()); // 15
```

The key point is that **`<E>` is declared specifically for the `of` method**. A `static` method cannot directly use `T` from the generic class, because it is invoked without needing any `ValueBox<T>` instance.

The following way of writing is **invalid**:

```java
class InvalidBox<T> {
    // Không hợp lệ: static context không có T cấp lớp
    // static T makeDefault() { return null; }
}
```

The right way:

```java
public static <E> ValueBox<E> of(E value) {
    return new ValueBox<>(value);
}
```

It is also possible to name the factory's type parameter `T`:

```java
public static <T> ValueBox<T> of(T value) {
    return new ValueBox<>(value);
}
```

This form is valid because `T` in `<T>` is a **new method type parameter**, shadowing the class-level name `T`. In a lesson on type scope, choosing `E` helps avoid confusion. In real libraries, naming a generic factory's parameter `T` is also very common when the API is already clear.

### Type Inference and the Diamond Operator

Java 7 added the diamond syntax `<>`, so in Java 7+ you can write:

```java
ValueBox<String> a = new ValueBox<>("Java"); // nếu constructor public
```

Java 8 improved contextual type inference. With the factory above, the compiler usually infers `E` from the argument and target type:

```java
ValueBox<Number> score = ValueBox.of(10);
ValueBox<String> text = ValueBox.of("hello");
```

This is a **compile-time mechanism**; it does not create separate runtime classes for `ValueBox<Number>` and `ValueBox<String>`.

**Design should pick one clear initialization approach:** a public constructor fits simple object creation without validation/control requirements; a static factory fits when you want domain naming, input validation, or to hide instantiation details. There is no need to expose both in an API if they serve the same role and add no benefit.

## 4. Container Methods: When Do You Need Additional Type Parameters?

In a `ValueBox<T>` class, a value-reading method uses **the same `T` declared on the class**:

```java
public T get() {
    return value;
}
```

Do not write `public <T> T get()`. Writing a new `<T>` declares **a completely different type parameter**, breaking the intended link with the `value` field.

When a method needs to produce a **new result type**, use a method-level type parameter, commonly named `<R>`:

```java
import java.util.function.Function;

public <R> ValueBox<R> map(Function<? super T, ? extends R> mapper) {
    R result = mapper.apply(value);
    return ValueBox.of(result);
}
```

Example:

```java
ValueBox<String> input = ValueBox.of("Java");
ValueBox<Integer> length = input.map(String::length);

System.out.println(length.get()); // 4
```

In this call:

- `T = String` comes from `ValueBox<String>`.
- `R = Integer` is inferred **specifically for the `map` call**; `String.length()` returns `int`, boxed to be compatible with `Function`.
- `Function<? super T, ? extends R>` accepts a function processing `T` or a supertype of `T` and returning `R` or a subtype of `R`.
- The original box's type remains `ValueBox<String>`; the new box has type `ValueBox<Integer>`.

**Versioning:** `Function`, lambdas, and method references appeared in **Java 8**. Generic methods and wildcards in the signature above are Java 5 foundations that continue to be used.

### Should `set(T)` Be Added?

If the container needs to replace its value over its lifetime:

```java
public final class MutableBox<T> {
    private T value;

    public MutableBox(T initial) {
        this.value = initial;
    }

    public T get() {
        return value;
    }

    public void set(T next) {
        this.value = next;
    }
}
```

`MutableBox<String>` accepts only `String` values (or `null` if allowed). This design fits when the object genuinely needs **state mutation**. However, ordinary `get()/set()` **is not safe when multiple threads access concurrently without synchronization**.

If business logic only needs to hold a consistent value, an immutable design typically makes the API easier to understand and safer to share data. Do not add `set(T)` just because a container can have one written.

## 5. Generic Classes with Multiple Type Roles

A class holding a single kind of value uses `<T>`. When data has **two distinct type roles**, use multiple parameters, for example `Pair<L,R>`:

```java
public final class Pair<L, R> {
    private final L left;
    private final R right;

    private Pair(L left, R right) {
        this.left = left;
        this.right = right;
    }

    public static <A, B> Pair<A, B> of(A left, B right) {
        return new Pair<>(left, right);
    }

    public L left() {
        return left;
    }

    public R right() {
        return right;
    }
}
```

Usage:

```java
Pair<String, Integer> entry = Pair.of("attempts", 3);

String key = entry.left();
Integer value = entry.right();
```

`L` and `R` are **two independent type parameters**. Each getter returns the exact kind of value it represents. Factory `of` has its own `<A,B>` because the method is `static`.

A domain model with clear meaning (e.g., `UserId` and `VisitCount`) may deserve **a dedicated domain-named class** rather than passing `Pair<String,Integer>` everywhere. A generic container is useful when it expresses a genuinely reusable mechanism.

## 6. Designing Multi-Element Containers

For a set of values of the same kind, Java already provides `Collection<E>`, `List<E>`, `Set<E>`, and standard implementations. Only create a wrapper class if it carries **additional contracts or behavior**: such as an unmodifiable snapshot, validation information, transformation behavior, or domain-oriented APIs.

A practical goal: preserve a **snapshot of the element list at initialization time**, preventing callers from modifying it via either the input list or the getter.

### 6.1. Problematic Approach: Retaining the Same Reference

```java
import java.util.List;

class UnsafeSnapshot<T> {
    private final List<T> items;

    UnsafeSnapshot(List<T> items) {
        this.items = items;
    }

    List<T> items() {
        return items;
    }
}
```

Users can mutate it through **two paths**:

```java
List<String> original = new java.util.ArrayList<>();
original.add("A");

UnsafeSnapshot<String> snapshot = new UnsafeSnapshot<>(original);
original.add("B");            // Sửa qua tham chiếu đầu vào
snapshot.items().add("C");    // Sửa qua getter
```

Even though field `items` is `final`, the list's contents are unprotected. If the requirement is "snapshot", the code above **violates the contract**.

### 6.2. Defensive Copy and Unmodifiable View

A design approach using long-standing Java Collections APIs:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.List;

public final class Snapshot<T> {
    private final List<T> items;

    private Snapshot(Collection<? extends T> source) {
        List<T> copy = new ArrayList<>(source);
        this.items = Collections.unmodifiableList(copy);
    }

    public static <E> Snapshot<E> of(Collection<? extends E> source) {
        return new Snapshot<>(source);
    }

    public List<T> items() {
        return items;
    }
}
```

In the constructor:

1. `new ArrayList<>(source)` **copies elements** into a list owned by the container.
2. `Collections.unmodifiableList(copy)` creates a **view that disallows mutating operations through that view**.
3. Because `copy` exists only inside the constructor and is not shared outside under a mutable reference, callers cannot modify the snapshot list via input or getter.
4. The getter returns `List<T>` so callers **read with the exact type**. The "unmodifiable" contract must be documented, and mutating operations will throw `UnsupportedOperationException`.

Usage:

```java
List<Integer> original = new ArrayList<>();
original.add(10);

Snapshot<Integer> saved = Snapshot.of(original);
original.add(20);

System.out.println(saved.items()); // [10]

// saved.items().add(30); // Biên dịch được nhưng ném UnsupportedOperationException
```

**Distinguishing collection immutability from deep immutability:**

- Snapshot keeps **list structure** independent: adding/removing/sorting the source list does not alter the copied list.
- Snapshot **does not deep-copy individual elements**. If an element is a mutable object and another reference mutates that element's state, the change remains observable through the snapshot.
- Disallowing list modification does not automatically make the elements inside immutable.

Example:

```java
List<StringBuilder> data = new ArrayList<>();
StringBuilder builder = new StringBuilder("A");
data.add(builder);

Snapshot<StringBuilder> saved = Snapshot.of(data);
builder.append("B");

System.out.println(saved.items().get(0)); // AB
```

To achieve deep immutability, one must design immutable element data or perform defensive copying **according to the characteristics of each element type**. A generic container `Snapshot<T>` cannot automatically know how to deep-copy every type `T`.

### 6.3. Should `List.copyOf` Be Used?

On **Java 10 and above**, `List.copyOf(Collection<? extends E>)` returns an unmodifiable list that rejects `null` elements. This is a concise choice when the contract requires **non-null**:

```java
// Chỉ áp dụng Java 10+:
this.items = List.copyOf(source);
```

However, the two approaches are **not completely identical**:

- `Collections.unmodifiableList(new ArrayList<>(source))` creates a structural copy and **can retain `null`** if the source contains `null`.
- `List.copyOf(source)` **rejects `null`**; the API may reuse an already-unmodifiable list instead of always allocating a new physical copy.
- Neither **automatically deep-copies** element objects.

Choose based on **the minimum JDK supported by the product** and the null contract; do not switch between the two without considering behavior.

## 7. Why Should Constructors/Factories Accept `Collection<? extends T>`?

Java generics are **invariant**: `List<Integer>` is not a subtype of `List<Number>`. Even though `Integer extends Number`, the following assignment still fails:

```java
List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers; // Lỗi biên dịch
```

If the snapshot factory accepts strictly `Collection<T>`:

```java
// Chữ ký hẹp hơn:
static <T> Snapshot<T> of(Collection<T> source) { /* ... */ }
```

It causes difficulty when users want to create `Snapshot<Number>` from `List<Integer>`, even though the container only **reads** data to copy it.

A more flexible signature:

```java
public static <E> Snapshot<E> of(Collection<? extends E> source) {
    return new Snapshot<>(source);
}
```

Allows:

```java
List<Integer> ids = new ArrayList<>();
ids.add(1);
ids.add(2);

Snapshot<Integer> sameType = Snapshot.of(ids);
Snapshot<Number> widened = Snapshot.of(ids);
```

The second case is valid because the `Integer` list is a **source supplying** elements usable as `Number`; Java can infer `E = Number` from the target type context.

This is the first half of the **PECS — Producer Extends, Consumer Super** principle:

- **Source reading** elements of type `T`: `? extends T`.
- **Target receiving** elements of type `T`: `? super T`.

Do not place `? extends T` on **every** member. For example, a getter internally already has `List<T>` and provides an unmodifiable list: returning `List<T>` helps callers read with a clear type; a wildcard in the return type can make the API harder to use without providing benefit.

## 8. Designing APIs That Write Data to a Destination: `? super T`

A snapshot class holds an unmodifiable list, yet can provide a method to **copy elements into a caller-supplied collection**:

```java
public void copyInto(Collection<? super T> destination) {
    for (T item : items) {
        destination.add(item);
    }
}
```

If `T = Integer`, callers can pass `Collection<Integer>`, `Collection<Number>`, or `Collection<Object>`:

```java
Snapshot<Integer> source = Snapshot.of(
        java.util.Arrays.asList(1, 2, 3));

List<Number> numbers = new ArrayList<>();
source.copyInto(numbers);

System.out.println(numbers); // [1, 2, 3]
```

`Collection<? super T>` describes a **receiving target**: any element of type `T` can be added to a collection whose type argument is `T` or a supertype of `T`.

The signature `Collection<T>` is unnecessarily narrow: it rejects `List<Number>` even though it is capable of holding `Integer`. Conversely, `Collection<?>` does not allow adding `T` elements other than `null`, so it is unsuitable as a write target parameter.

**Runtime limitation:** the signature `Collection<? super T>` guarantees **type safety**, yet does not guarantee the collection is modifiable, non-full, or accepts `null`. If `destination` is an unmodifiable collection or has custom rules, `add` may still throw an exception. If an all-or-nothing guarantee is required, a separate transaction design is needed; the loop above may already have written some elements before an error occurred.

### Class-Independent Generic Copy Method

When an operation needs no instance state, a generic utility method is a natural choice:

```java
public static <T> void appendAll(
        Collection<? extends T> source,
        Collection<? super T> destination) {

    for (T item : source) {
        destination.add(item);
    }
}
```

The method's `<T>` links source and destination. This design reuses the idea from Java's Collections API, such as `Collections.copy(List<? super T>, List<? extends T>)`. Note that `Collections.copy` **overwrites existing positions** and requires the destination list to have enough elements; whereas `appendAll` above **appends** elements.

## 9. Designing Data Transformations with Method-Level Generic `<R>`

If a container supports mapping elements to another type, a **method-level** type parameter is very appropriate:

```java
import java.util.function.Function;

public <R> Snapshot<R> map(
        Function<? super T, ? extends R> mapper) {

    List<R> result = new ArrayList<>();
    for (T item : items) {
        result.add(mapper.apply(item));
    }
    return Snapshot.of(result);
}
```

Example:

```java
Snapshot<Integer> ids = Snapshot.of(
        java.util.Arrays.asList(10, 20));

Snapshot<String> labels = ids.map(id -> "ID-" + id);

System.out.println(labels.items()); // [ID-10, ID-20]
```

Explanation:

- `T = Integer` comes from the `Snapshot<Integer>` instance receiving the call.
- `R = String` is inferred specifically for the `map` call.
- `? super T` on the **input** of `Function`: mapper accepts `Integer` or a supertype of `Integer`.
- `? extends R` on the **output** of `Function`: mapper can return `R` or a subtype of `R`.
- The new container owns its own result list without modifying the original list.

**On versions:** `Function` and lambda expressions appeared in **Java 8**; placing `<R>` before the return type and using wildcards are generic foundations from Java 5. This example illustrates how Java 5 mechanisms continue to be used in modern Java APIs.

**On null and exceptions:** if `mapper` returns `null`, the snapshot design using `ArrayList` and `Collections.unmodifiableList` as in Section 6 can still hold `null`. If choosing `List.copyOf`, a `null` result will be rejected. Exceptions from `mapper` propagate outward while the original snapshot list remains intact.

## 10. Complete Example: Type-Safe `Snapshot<T>` Protecting Data Structure

Save the entire following example into **one file** `GenericContainerDemo.java`. The example uses JDK 17 for practice; generics, bounded wildcards, and the core Collections API appeared in Java 5 or earlier. `Function` and lambdas use Java 8+, `Objects.requireNonNull` uses Java 7+.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public class GenericContainerDemo {

    public static final class Snapshot<T> {
        private final List<T> items;

        private Snapshot(Collection<? extends T> source) {
            Objects.requireNonNull(source, "source");
            List<T> copy = new ArrayList<>(source);
            this.items = Collections.unmodifiableList(copy);
        }

        public static <E> Snapshot<E> of(Collection<? extends E> source) {
            return new Snapshot<>(source);
        }

        public int size() {
            return items.size();
        }

        public List<T> items() {
            return items;
        }

        public void copyInto(Collection<? super T> destination) {
            Objects.requireNonNull(destination, "destination");
            for (T item : items) {
                destination.add(item);
            }
        }

        public <R> Snapshot<R> map(
                Function<? super T, ? extends R> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            List<R> mapped = new ArrayList<>();
            for (T item : items) {
                mapped.add(mapper.apply(item));
            }
            return Snapshot.of(mapped);
        }
    }

    public static void main(String[] args) {
        List<Integer> original = new ArrayList<>(
                Arrays.asList(3, 1, 2));

        Snapshot<Integer> saved = Snapshot.of(original);
        original.add(99);

        List<Number> destination = new ArrayList<>();
        saved.copyInto(destination);

        Snapshot<String> labels = saved.map(id -> "ID-" + id);
        Snapshot<Number> numeric = Snapshot.of(original);

        System.out.println(saved.items());
        System.out.println(destination);
        System.out.println(labels.items());
        System.out.println(numeric.items());
        System.out.println(saved.size());

        try {
            saved.items().add(7);
        } catch (UnsupportedOperationException expected) {
            System.out.println("Snapshot khong cho sua danh sach");
        }
    }
}
```

Compile and run:

```sh
javac --release 17 -Xlint:unchecked,rawtypes GenericContainerDemo.java
java GenericContainerDemo
```

Expected output:

```text
[3, 1, 2]
[3, 1, 2]
[ID-3, ID-1, ID-2]
[3, 1, 2, 99]
3
Snapshot khong cho sua danh sach
```

Explanation by API decisions:

1. `Snapshot.of(original)` uses a **static generic factory** to infer `T = Integer`.
2. Constructor uses `Collection<? extends T>` because it only needs to **read** the source and copy.
3. `original.add(99)` does not modify `saved`, because `saved` holds an independent list copy.
4. `saved.copyInto(destination)` uses `Collection<? super T>` so target `List<Number>` receives `Integer` elements.
5. `saved.map(...)` introduces type `R = String` without altering `T = Integer` of the original snapshot.
6. `Snapshot<Number> numeric = Snapshot.of(original)` demonstrates inferring a **wider target type** from a `List<Integer>` source.
7. `saved.items()` returns a properly typed `List<T>`, while mutating operations via the view throw `UnsupportedOperationException`.
8. `size()` needs no separate generic method because it simply returns an integer.

**Guaranteed properties:** protects the snapshot's list structure against modification via source and getter, guarantees API type safety, and provides mapping to a new snapshot. **Not guaranteed:** deep immutability of individual elements, that the `copyInto` target always allows additions, or thread safety when callers themselves mutate element objects.

## 11. Is `T extends ...` Needed?

For a class that only **stores and returns** values, prefer an unbounded declaration:

```java
class Holder<T> {
    private final T value;

    Holder(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

Adding `extends Number` to the class above would make `Holder<String>` unusable, even though its methods require no capability specific to `Number`.

Only add bounds when the container's **contract or operations** require them. For example, if the class needs to call `doubleValue()`:

```java
public final class NumericBox<N extends Number> {
    private final N value;

    public NumericBox(N value) {
        this.value = value;
    }

    public double asDouble() {
        return value.doubleValue();
    }

    public N get() {
        return value;
    }
}
```

Then `NumericBox<Integer>` and `NumericBox<Double>` are valid, while `NumericBox<String>` is invalid. The bound guarantees `doubleValue()` is available inside the class body.

If a container needs to sort or compare a `T`, the constraint is usually placed on **the method that needs comparison**, for instance:

```java
public static <T extends Comparable<? super T>> T max(
        Collection<? extends T> values) {

    java.util.Iterator<? extends T> it = values.iterator();
    if (!it.hasNext()) {
        throw new IllegalArgumentException("values must not be empty");
    }
    T best = it.next();

    while (it.hasNext()) {
        T item = it.next();
        if (item.compareTo(best) > 0) {
            best = item;
        }
    }
    return best;
}
```

The `Comparable<? super T>` constraint is a pattern still common in generic Java algorithms. The example assumes elements are not `null`. A method-level bound should only be added if the method logic requires it; avoid unnecessarily restricting the entire container's type.

## 12. How Does Type Erasure Affect Container Design?

Java generics use **type erasure**: type arguments like `String` and `Integer` generally do not become separate runtime classes. With an unbounded `class ValueBox<T>`, many uses of `T` are erased to `Object` in bytecode.

```java
ValueBox<String> text = ValueBox.of("Java");
ValueBox<Integer> number = ValueBox.of(10);

System.out.println(text.getClass() == number.getClass()); // true
```

Consequently, some seemingly reasonable code is **invalid**:

```java
class Incorrect<T> {
    // static T defaultValue;       // Không thể dùng T cấp lớp ở static field
    // T create() { return new T(); } // Không thể tạo instance bằng new T()
    // T[] createArray() { return new T[10]; } // Không thể new T[]
}

// if (any instanceof ValueBox<String>) { ... } // Không hợp lệ
```

You can check `instanceof ValueBox<?>` if a runtime class check is needed, though that check does not verify the `String` type argument. If object creation requires runtime information, the API can accept a **factory** or **type token** such as `Class<T>`, rather than expecting `T.class` to exist on its own.

### Raw Types Are Not a Substitute for Wildcards

```java
ValueBox raw = ValueBox.of("text"); // Raw type: nên tránh
ValueBox<?> unknown = ValueBox.of("text"); // Biết có kiểu nào đó, nhưng không biết cụ thể
```

With `ValueBox<?>`, `get()` can be safely read as `Object`. Raw types bypass generic checks and easily introduce unsafe operations. Use wildcards when you do not need to know the exact type argument.

### Do Not Overload Based Solely on Type Arguments

These two signatures have the same erasure:

```java
// void save(List<String> strings) {}
// void save(List<Integer> integers) {}
```

Both erase to `save(List)`, so they cannot coexist as two overloads in the same class. Design a generic method, rename by domain intent, or use genuinely different parameter types rather than trying to distinguish by `<String>`/`<Integer>`.

**Public API design:** do not assume changing bounds or generic signatures is always a source-only change. The first bound affects the erasure of a type variable and can affect binary compatibility with already-compiled client code.

## 13. Value Equality, `hashCode`, and `toString`

For immutable containers, users may want to compare **values** rather than **object identity**. By default `Object.equals` compares by identity. If a class needs value equality, it must clearly decide:

- When are two containers considered equal: same container type and equal component values, or is additional metadata also required?
- Is comparing containers with different type arguments holding equal values allowed?
- `equals` and `hashCode` must be consistent: two equal objects must have the same hash code.
- Are contained elements mutable? If so, using that object as a key in a `HashMap` can be dangerous if the hash value changes after insertion.

Example of a simple `ValueBox<T>` with value equality:

```java
public final class ValueBox<T> {
    private final T value;

    private ValueBox(T value) {
        this.value = value;
    }

    public static <E> ValueBox<E> of(E value) {
        return new ValueBox<>(value);
    }

    public T get() {
        return value;
    }

    @Override
    public boolean equals(Object candidate) {
        if (this == candidate) {
            return true;
        }
        if (!(candidate instanceof ValueBox<?>)) {
            return false;
        }
        ValueBox<?> other = (ValueBox<?>) candidate;
        return java.util.Objects.equals(value, other.value);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(value);
    }

    @Override
    public String toString() {
        return "ValueBox[" + value + "]";
    }
}
```

`instanceof ValueBox<?>` is valid because `ValueBox<?>` is a *reifiable* type allowing a runtime check; `instanceof ValueBox<String>` is not. `Objects.equals/hashCode` are from Java 7; the generics/wildcard implementation technique remains useful in modern Java.

**Limitation to remember:** this is equality by `value`. If `value` is a mutable object, `equals/hashCode` results can change when it mutates. Using a container holding mutable data as a hash collection key requires careful design.

If a class is only used to temporarily wrap a reference without distinct value semantics, overriding `equals/hashCode` is not mandatory. Decide based on the domain contract.

## 14. Type Parameters Do Not Replace Runtime Rules

Generics guarantee type relationships at **compile time**. They do not automatically perform the following:

| Requirement | Automatically Guaranteed by Generics? | Additional Design Needed |
| --- | --- | --- |
| Accept only elements matching `T` in type-checked Java code | Yes | Enable warnings when integrating legacy/raw code; avoid unchecked casts |
| Reject `null` | No | Data validation, clear contract documentation |
| Disallow mutating container via getter | No | Defensive copy, unmodifiable view, or immutable API |
| Contained elements cannot be mutated | No | Use immutable element types or appropriate copy rules |
| Object can be shared across multiple threads | No | Synchronization design or safe publication/access |
| Retain specific type argument of each instance at runtime | No | Type token or metadata design when truly needed |
| Always copy/add successfully into caller-supplied collection | No | Check runtime constraints of target collection, handle errors |
| Container has genuine domain meaning | No | Domain-aligned API, invariants, and clear naming |

### Note on Concurrency

A `ValueBox<T>` with a `final` field and no setter can still hold an `ArrayList<T>` or a mutable object modified by another thread. **Wrapper immutability does not automatically imply thread safety of the entire object graph**.

With `Snapshot<T>` copying the list and returning an unmodifiable view, the list structure after initialization cannot change through the API. However, elements inside can still be mutable and concurrently updated. If true thread safety is required, specify the sharing model, ownership, safe publication, and/or synchronization mechanisms appropriate under the Java Memory Model.

Also distinguish `AtomicInteger` from an arbitrary generic container: `AtomicInteger` is a specialized API providing atomic operations on `int`, which does **not** mean `Box<Integer>` or `MutableBox<Integer>` automatically has atomicity.

## 15. Common Design Mistakes

### Mistake 1 — Returning an Internal Mutable Collection Directly

```java
class MyBag<T> {
    private final List<T> internal = new ArrayList<>();

    public List<T> items() {
        return internal; // Caller có thể thêm/xóa tùy ý
    }
}
```

If the goal is to protect internal state, return an appropriate view or snapshot per the contract. Conversely, if the intent is to allow callers to mutate the list directly, treat that as an **explicit API capability** and document it consistently.

### Mistake 2 — Assuming `List<? extends T>` Allows Adding `T`

```java
static void wrong(List<? extends Number> list) {
    // list.add(1); // Lỗi: không biết kiểu phần tử thực tế
}
```

`List<? extends Number>` might be `List<Double>`, so adding an `Integer` is unsafe. Use `List<? super Number>` when the goal is writing `Number`s; use `List<? extends Number>` when the goal is reading.

### Mistake 3 — Using the Class's `<T>` in a Static Method

```java
class DataBox<T> {
    // static DataBox<T> of(T value) { ... } // Không hợp lệ

    static <E> DataBox<E> of(E value) {
        return new DataBox<>();
    }
}
```

The example above only illustrates **type scope**; to be complete, it needs a constructor and storage for `E`. In real APIs, static factories must declare their own type parameters.

### Mistake 4 — Choosing Bounds Too Broad or Too Narrow

- `class Box<T extends Serializable>` just for holding ordinary values restricts users unnecessarily.
- `class NumericBox<T>` that casts `T` to `Number` at runtime to call `doubleValue()` indicates a bound is needed if the contract genuinely requires `Number` data.

**Criterion:** only constrain `T` when the API's behavior truly needs that capability.

### Mistake 5 — Designing a Generic Container When `List<T>` Suffices

If code only stores/reads a list with no extra invariants, validation, metadata, or behavior, using `List<T>` directly or Collections APIs is usually simpler. Creating a new generic class brings the responsibility of maintaining its API, mutability behavior, and compatibility documentation.

### Mistake 6 — Misunderstanding Primitives and Type Arguments

`T` in Java generics is a *reference type*. You cannot declare:

```java
// ValueBox<int> invalid; // Không hợp lệ
ValueBox<Integer> valid = ValueBox.of(10); // int được boxing thành Integer
```

Autoboxing has existed since Java 5 and continues to work, yet when primitive data is very large in volume or needs specialized operations, consider dedicated structures like `int[]`, `IntStream`, or corresponding API types. Do not expect a generic container to eliminate boxing overhead on its own.

### Mistake 7 — Returning an Overly Broad Wildcard That Makes the API Hard to Call

```java
// Getter ít hữu ích nếu caller cần xử lý đúng T:
public List<? super T> items() { ... }
```

Reading elements via `List<? super T>` only guarantees `Object`. If the class already owns `List<T>` and the contract allows callers to read properly typed elements, `List<T>` is usually the more natural return type. Wildcards are primarily useful on **data-receiving parameters**.

## 16. Pre-Release API Design Checklist

1. **Identify data roles:** one value `T`, multiple elements `T`, or independent roles `K,V`?
2. **Name by domain:** does the container name clearly communicate storing, snapshotting, validating, or converting?
3. **Choose mutability permissions:** immutable wrapper, structural snapshot, or mutable container? Is a setter truly needed?
4. **Specify null and empty rules:** accept `null`, reject at creation, or represent absence with another API?
5. **Consider defensive copying:** should the collection be isolated from source and getter? What solution is needed for mutable elements?
6. **Design type parameters sensibly:** class-level `<T>` for data; method-level `<R>` for different outputs; bounds only when specific capabilities are needed.
7. **Apply PECS on inputs:** `? extends T` for supplying sources, `? super T` for consuming targets.
8. **Keep return types useful:** prefer `T`, `List<T>` when matching the contract; avoid broad wildcards that lose information unnecessarily.
9. **Consider runtime aspects:** type erasure, equality/hash, destination collection constraints, thread safety, and copy cost.
10. **Check JDK version:** verify APIs like `Objects` (Java 7), `Function` (Java 8), `List.copyOf` (Java 10) match the target version.
11. **Compile with warnings:** use `javac --release <version> -Xlint:unchecked,rawtypes` when appropriate to catch generic safety issues.
12. **Write sample caller usage:** can you create, read, transform, copy into a supertype, and understand behavior when source data mutates?

## 17. Exercises with Hints

### Exercise 1 — Designing `Box<T>` with a Factory

Requirement: create a class holding one value, immutable after creation, with `static <E> Box<E> of(E value)`. Try:

```java
Box<String> first = Box.of("hello");
Box<Integer> second = Box.of(10);
```

**Hint:** `private final T value`; private constructor; `get()` returns `T`; factory declares `<E>`. Define a `null` policy and demonstrate it with a test snippet or documentation.

### Exercise 2 — Fixing a Data-Leaking Container

Given:

```java
class Report<T> {
    private final List<T> rows;

    Report(List<T> rows) {
        this.rows = rows;
    }

    List<T> rows() {
        return rows;
    }
}
```

**Requirement:** users must not be able to modify the report list structure after initialization.

**Suggested solution:**

```java
class Report<T> {
    private final List<T> rows;

    Report(java.util.Collection<? extends T> source) {
        this.rows = java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source));
    }

    List<T> rows() {
        return rows;
    }
}
```

The fix protects the **list structure**; it still does not deep-copy individual elements. To exclude `null`, add an explicit validation policy.

### Exercise 3 — Choosing the Right Signature for Source and Destination

Requirement: a method accepting `List<Integer>` as source and adding elements to `List<Number>` or `List<Object>` as destination, without casting.

**Hint:**

```java
static <T> void append(
        Collection<? extends T> source,
        Collection<? super T> destination) {

    for (T item : source) {
        destination.add(item);
    }
}
```

Explain why changing both to `Collection<T>` is restrictive and why `Collection<?>` on the destination cannot arbitrarily write `T`.

### Exercise 4 — Pointing Out the Limit of `final`

Given `ValueBox<List<String>>` holding an `ArrayList<String>`. Question: does the `final` field prevent callers from modifying the list? If not, how would you change the contract?

**Answer:** no; `final` prevents reassigning the field reference, not locking the referenced object's state. You can choose a collection-holding class with defensive copying, use immutable element types, or explicitly control mutating APIs.

### Exercise 5 — Reading and Predicting the Complete Example Output

In Section 10, why does `saved.items()` not contain `99` whereas `numeric.items()` contains `99`? Why does `Snapshot<Number> numeric = Snapshot.of(original)` compile even though `original` is `List<Integer>`?

**Answer:** `saved` copied the list before `99` was added; `numeric` copied afterward. The factory accepts `Collection<? extends E>`, so `List<Integer>` can supply elements for `Snapshot<Number>`; the compiler infers `E = Number` from the target type.

### Exercise 6 — Testing Failing API Calls

Try uncommenting the following lines and explain the errors:

```java
Snapshot<Integer> snap = Snapshot.of(
        java.util.Arrays.asList(1, 2));

// Snapshot<Number> x = snap; // Generic invariance
// snap.items().add(3);      // Biên dịch được, nhưng ném exception khi chạy
// ValueBox<int> y = null;    // Primitive không thể làm type argument
```

**Answer:** the first line fails at compile time because `Snapshot<Integer>` is not a subtype of `Snapshot<Number>`; the second fails only at runtime because `List<T>` does not carry an "unmodifiable" property in the type system; the third is a type syntax error because type arguments must be reference types.

---

## Official References

- [Java Language Specification — Java SE 25, §4.4 Type Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): type parameters and bounds.
- [Java Language Specification — Java SE 25, §4.5 Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): parameterized types, wildcards, and type relationships.
- [Java Language Specification — Java SE 25, §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): runtime limitations of generics.
- [Java Language Specification — Java SE 25, §8.1.2 Generic Classes and Type Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.2): class-level type parameter scope.
- [Java Language Specification — Java SE 25, §8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): static generic factories and method-level type parameters.
- [Java SE 25 API Documentation — `Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html) and [`List<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): collection/generic contracts.
- [Java SE 25 API Documentation — `Collections.unmodifiableList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): unmodifiable view.
- [Java SE 25 API Documentation — `List.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): unmodifiable snapshot option from Java 10 and null constraints.
- [Java SE 25 API Documentation — `Function<T,R>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html), [`Objects`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html): data transformation and null checks.
- [Java SE 25 javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): using `--release` and `-Xlint` to check code against the target JDK.

**Key takeaway:** a good generic class does not just have `<T>`. It preserves type relationships from input to output and clearly expresses **ownership, mutability permissions, value constraints, and runtime behavior**. Using Java 5 generics together with the Collections API and additions appropriate for your project's JDK makes containers safe, usable, and maintainable in modern Java.
