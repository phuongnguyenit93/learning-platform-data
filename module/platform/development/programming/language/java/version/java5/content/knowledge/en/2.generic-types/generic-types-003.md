# Declaring Generic Interfaces and Implementing Classes

## 1. Objectives and Context

**Generics (parameterized types)** are one of the important foundations introduced in Java 5 and are still widely used in modern Java. When designing libraries, data access layers, or reusable components, we often want to declare **an interface with a common processing contract**, while the concrete data types are decided when using it or when writing the implementing class.

For example, one repository may store `User` with a `Long` key, and another repository may store `Product` with a `String` key. Both can follow the same contract while the compiler still catches type-mismatch errors.

After this lesson, you will be able to:

- Declare interfaces with one or more type parameters, such as `interface Repository<ID, E>`.
- Write implementing classes that **remain generic** or **fix the type** when `implements`-ing an interface.
- Place `extends` bounds on type parameters and understand the relationships between parameters.
- Distinguish class/interface type parameters, method type parameters, and wildcards in APIs.
- Avoid raw types, understand limitations due to type erasure, and design type-safe APIs in modern Java.

## 2. Declaring a generic interface

Type parameters are declared inside `<...>` immediately after the interface name:

~~~java
interface KeyValueStore<K, V> {
    void put(K key, V value);
    V getRequired(K key);
}
~~~

Here, `K` represents the key type and `V` represents the value type. These two parameters are in scope inside the interface body: they can appear in parameter types, return types, and method signatures.

The `KeyValueStore<K, V>` interface has not chosen concrete types yet. When declaring:

~~~java
KeyValueStore<Long, String> names = /* một lớp triển khai tương ứng */;
~~~

the compiler understands that `put` takes a `Long` and a `String`, and `getRequired` returns a `String`. Calling `names.put("1", 123)` is rejected immediately at compile time.

Some familiar naming conventions: `T` (type), `E` (element), `K` (key), `V` (value), `R` (result). For domain APIs, names like `ID` or `ENTITY` are also reasonable if they make the relationship between types easier to read. These are **type parameter names**, not an actual type or variable.

## 3. Two ways to implement a generic interface

Suppose there is a contract for receiving data:

~~~java
interface Sink<T> {
    void accept(T value);
}
~~~

### Approach A: The implementing class remains generic

~~~java
final class PrintingSink<T> implements Sink<T> {
    @Override
    public void accept(T value) {
        System.out.println(value);
    }
}

Sink<String> textSink = new PrintingSink<String>();
textSink.accept("Xin chào");

Sink<Integer> numberSink = new PrintingSink<Integer>();
numberSink.accept(42);
~~~

`PrintingSink<T>` declares `T` itself. In the `implements Sink<T>` clause, it passes that type parameter to the interface. Therefore, the same implementing class can be used with many types while remaining type-safe.

### Approach B: The implementing class fixes a concrete type

~~~java
final class StringLengthSink implements Sink<String> {
    @Override
    public void accept(String value) {
        System.out.println(value.length());
    }
}

Sink<String> sink = new StringLengthSink();
sink.accept("Java"); // 4
// sink.accept(123); // Lỗi biên dịch: yêu cầu String
~~~

`StringLengthSink` does not need to declare `<T>` because it has chosen `String`. The implementing method **must have a matching signature after substituting** `T` with `String`: in this example, `accept(String)`. `@Override` helps the compiler check that the method is actually implementing the contract.

| Class declaration | Meaning | Suitable situation |
| --- | --- | --- |
| `class A<T> implements Sink<T>` | Keeps `T` as a type parameter of the class | Processing class reused across multiple types |
| `class B implements Sink<String>` | Fixes `T = String` | Class specialized for processing one data type |
| `class C<E> implements Sink<E>` | Renames the type parameter when passing to the interface | The name `E` expresses the element role better |

Note: `implements Sink` (without type parameters) is a **raw type**. This syntax is still accepted by the compiler for legacy code compatibility, but it loses compile-time type checking; do not use it to write new APIs.

## 4. Complete example: Generic Repository with type bounds

A common problem in the data layer is that **the identifier key type must match the object's ID type**. That requirement can be expressed directly in the type system:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;

// Đối tượng có ID với kiểu do bên sử dụng quyết định.
interface Identifiable<ID> {
    ID id();
}

// E phải là đối tượng có ID đúng kiểu ID.
interface Repository<ID, E extends Identifiable<ID>> {
    void save(E entity);
    E getRequired(ID id);
    List<E> findAll();
}

// Giữ nguyên hai tham số kiểu khi triển khai hợp đồng.
final class InMemoryRepository<ID, E extends Identifiable<ID>>
        implements Repository<ID, E> {

    private final Map<ID, E> byId = new HashMap<>();

    @Override
    public void save(E entity) {
        Objects.requireNonNull(entity, "entity");
        ID id = Objects.requireNonNull(entity.id(), "id");
        byId.put(id, entity);
    }

    @Override
    public E getRequired(ID id) {
        E entity = byId.get(Objects.requireNonNull(id, "id"));
        if (entity == null) {
            throw new NoSuchElementException("Không có ID: " + id);
        }
        return entity;
    }

    @Override
    public List<E> findAll() {
        // Trả về snapshot không thể sửa; không lộ Map nội bộ.
        return Collections.unmodifiableList(new ArrayList<>(byId.values()));
    }
}

final class User implements Identifiable<Long> {
    private final Long id;
    private final String name;

    User(Long id, String name) {
        this.id = Objects.requireNonNull(id, "id");
        this.name = Objects.requireNonNull(name, "name");
    }

    @Override
    public Long id() {
        return id;
    }

    public String name() {
        return name;
    }
}

public class GenericRepositoryDemo {
    public static void main(String[] args) {
        Repository<Long, User> users = new InMemoryRepository<>();
        users.save(new User(7L, "Lan"));

        User found = users.getRequired(7L);
        System.out.println(found.name());       // Lan
        System.out.println(users.findAll().size()); // 1

        // users.getRequired("7"); // Lỗi biên dịch: ID phải là Long.
        // users.save("Lan");       // Lỗi biên dịch: cần User.
    }
}
~~~

Save the code in `GenericRepositoryDemo.java` and compile with a modern JDK:

~~~bash
javac GenericRepositoryDemo.java
java GenericRepositoryDemo
~~~

### Reading the generic signature from the outside in

1. `Identifiable<ID>` specifies an object providing `id()` of type `ID`.
2. `Repository<ID, E extends Identifiable<ID>>` only accepts a type `E` whose ID corresponds to `ID`. Therefore, inside the implementing class, calling `entity.id()` is valid and returns `ID`.
3. `InMemoryRepository<ID, E extends Identifiable<ID>> implements Repository<ID, E>` **must repeat the bound on `E`** in the class declaration. Type parameters of an interface do not automatically become type parameters of the class.
4. `User implements Identifiable<Long>` makes the pair `Repository<Long, User>` valid. The pair `Repository<String, User>` does not satisfy the bound because `User` has an ID of type `Long`.
5. `Map<ID, E>` stores well-typed pairs of keys and objects; the class returns `E` from `getRequired` without manual casting.

In the example, `HashMap` does not guarantee ordering and is not safe when multiple threads modify concurrently. `save` with an existing ID will replace the old value. `findAll` creates a read-only snapshot at the time of calling, not a list that updates along with the repository. Those are specific behavioral choices of the implementing class, **not default properties of generics**.

The core generic syntax appeared in Java 5. The example above additionally uses `@Override` for interface-implementing methods, `Objects.requireNonNull`, and the diamond operator `<>`, which are utilities supported in later Java versions and remain common today.

## 5. Extending generic interfaces and substituting type parameters

An interface can extend another generic interface. When doing so, it can **forward** type parameters or **fix** type parameters:

~~~java
// Tiếp tục generic, giữ mối quan hệ ID - E.
interface SearchableRepository<ID, E extends Identifiable<ID>>
        extends Repository<ID, E> {
    List<E> searchByKeyword(String keyword);
}

// Cố định kiểu cho một miền cụ thể.
interface UserRepository extends Repository<Long, User> {
    // Có thể khai báo thêm phương thức riêng cho User.
}
~~~

A class that `implements UserRepository` must implement all methods inherited from `Repository<Long, User>` (unless it is an abstract class). In the implementing signatures, `ID` corresponds to `Long` and `E` corresponds to `User`.

For subclasses, the rule is similar: `class Sub<T> extends Base<T>` forwards the type parameter, whereas `class Sub extends Base<String>` fixes the type parameter. Only use class inheritance if there is a genuine behavioral extension relationship; **composition (delegation)** can be preferred when combining functionality.

## 6. Interface/class generics and method generics

Type parameters placed on an interface or class name can be used in instance methods of that type. A **generic method**, on the other hand, declares its own type parameter right before the return type:

~~~java
final class CollectionTools {
    private CollectionTools() {}

    static <T> void copyAll(
            Iterable<? extends T> source,
            java.util.Collection<? super T> target) {
        for (T item : source) {
            target.add(item);
        }
    }
}

java.util.List<Integer> integers = java.util.Arrays.asList(1, 2, 3);
java.util.List<Number> numbers = new java.util.ArrayList<>();
CollectionTools.copyAll(integers, numbers);
~~~

In `static <T> void copyAll(...)`, `<T>` belongs to **the method itself**, independent of any generic class. The compiler infers `T` from the arguments (here it can choose `Integer`). A `static` method cannot directly use the type parameter `T` of a `class Box<T>`; to be generic, it must declare its own type parameter.

The two wildcards above follow the **PECS** (*Producer Extends, Consumer Super*) principle:

- `Iterable<? extends T>` is the **source**: we read each element as `T`. For example, a source `Iterable<Integer>` can be read as `Number`.
- `Collection<? super T>` is the **destination**: we can add elements of type `T` into a collection accepting `T` or a supertype of `T`.

This is useful when designing methods that consume/produce data through collection interfaces. Do not default to using wildcards everywhere: when both reading and writing the exact same type are needed, a concrete type parameter like `List<T>` is usually clearer.

## 7. Important limitations when using generics

### 7.1. Generics in Java are *invariant*

Even though `Integer extends Number`, `List<Integer>` **is not** a `List<Number>`. Similarly, `Sink<Integer>` is not a `Sink<Number>`:

~~~java
java.util.List<Integer> ints = java.util.Arrays.asList(1, 2);
// java.util.List<Number> nums = ints; // Không biên dịch.

java.util.List<? extends Number> readable = ints; // Hợp lệ.
Number first = readable.get(0);
// readable.add(3); // Không được thêm Integer vì kiểu phần tử cụ thể chưa biết.
~~~

Wildcards help express valid usage relationships, but do not turn two generic types into arbitrary inheritance relationships.

### 7.2. Type erasure: type parameters are primarily checked at compile time

The Java compiler applies **type erasure**: most type parameter information does not exist as a distinct object type at runtime. Therefore:

~~~java
// Không hợp lệ:
// if (object instanceof Repository<Long, User>) { ... }
// E entity = new E();
// E[] array = new E[10];

// Hợp lệ khi chỉ cần kiểm tra loại giao diện, không kiểm tra tham số cụ thể:
if (object instanceof Repository<?, ?>) {
    // Vẫn chưa biết chính xác ID và E.
}
~~~

You cannot declare two overloads that differ only by type arguments, such as `process(List<String>)` and `process(List<Integer>)`, because after erasure they have the same signature at the JVM level. When you need to know the actual type at runtime (for example, for reflection or data conversion), you can pass a `Class<T>` or an appropriate type descriptor as an explicit argument.

Java may generate *bridge methods* to maintain overriding and polymorphism when generics are type-erased. You still write methods according to the static types declared in the contract; you do not need to create bridge methods yourself.

### 7.3. Do not use primitive types directly as type parameters

`Repository<long, User>` is invalid. Type arguments must be **reference types**, such as `Long` instead of `long`. Java has boxing/unboxing for wrapper types, but that does not completely eliminate object allocation overhead and `null` values; consider this when processing data with high performance requirements.

### 7.4. Avoid raw types and unchecked casts

~~~java
Sink<String> safe = new StringLengthSink();
safe.accept("abc"); // An toàn kiểu.

// Tránh viết:
// Sink raw = new StringLengthSink();
// raw.accept(123); // Cảnh báo unchecked, có thể lỗi ClassCastException khi chạy.
~~~

Address generic warnings at the source. Only use `@SuppressWarnings("unchecked")` in a small scope if genuinely needed when working at boundaries with APIs lacking type information and after verifying correctness.

## 8. Useful API design principles today

| Principle | Why |
| --- | --- |
| Parameterize the **interface** first, letting the implementing class choose the implementation details | Caller-side API depends less on internal storage structures |
| Maintain type relationships with `E extends Identifiable<ID>` when a real constraint exists | Catch incompatible `ID` and entity combinations early |
| Use `implements Contract<X>` instead of raw `implements Contract` | Preserve type checking and override signatures |
| Use `? extends T` for readable sources, `? super T` for writable destinations when needed | Allow diverse arguments while remaining type-safe |
| Prefer parameterized collections such as `List<E>`, `Map<ID, E>` | Avoid returning `Object` or requiring casts from callers |
| Verify contract errors via `@Override` and the compiler | Quickly detect mismatched implementation signatures |
| Separate the generic contract from concurrency and storage details | Generics do not automatically guarantee thread safety, immutability, or ordering |

In modern Java code, `new InMemoryRepository<>()` is often easier to read than repeating all types on the right-hand side; the diamond operator only shortens initialization syntax and **does not change** type-checking rules. Additionally, use `Optional<E>` (since Java 8) when an API needs to explicitly represent a not-found case, or clearly specify that a method will throw an exception like `getRequired` in the example.

## 9. Self-practice

**Exercise 1.** Given:

~~~java
interface Formatter<T> {
    String format(T input);
}
~~~

Write `JsonLikeFormatter<T> implements Formatter<T>` (simple formatting into a string) and `IntegerFormatter implements Formatter<Integer>`. Check for yourself whether the two classes properly implement `format(T)` and `format(Integer)`.

**Exercise 2.** Predict the compilation result:

~~~java
Repository<Long, User> a = new InMemoryRepository<>();
// Repository<String, User> b = new InMemoryRepository<>();
~~~

`a` is valid; `b` is invalid because `User implements Identifiable<Long>`, not `Identifiable<String>`.

**Exercise 3.** Design `interface Cache<K, V>` with `void put(K key, V value)` and `V getRequired(K key)`, then write `InMemoryCache<K, V> implements Cache<K, V>` using `Map<K, V>`. Decide in advance the conventions for missing keys, `null` values, updating the same key, and concurrent access from multiple threads. These are API decisions that need to be specified separately; generics only guarantee type consistency.

**Takeaway:** A generic interface describes a contract in terms of type parameters; an implementing class can keep or fix those parameters. Type bounds, wildcards, and type erasure determine how the contract is used safely in modern Java applications.
