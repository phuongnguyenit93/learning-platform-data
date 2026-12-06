# Type Parameters in Fields, Constructors, and Methods

In Java, **generics** allow a class or a method to express relationships between multiple type usage positions without fixing concrete types upfront. This feature was introduced in **Java 5** and remains the foundation of `List<E>`, `Map<K, V>`, `Optional<T>`, `Future<T>`, and many modern APIs.

In a generic class, type parameters can appear in three especially important positions:

1. **Field:** specifies the type of data that an object stores.
2. **Constructor:** receives data according to the type declared for the object; in addition, a constructor can declare its own type parameter.
3. **Method:** accepts or returns data according to the class's type parameter, or declares its own type parameter to operate independently or produce a new result type.

This lesson uses only mechanisms still useful in modern Java. Syntax introduced after Java 5 will be explicitly marked with its version to avoid confusion.

## 1. Scope of type parameters

Before looking at each component, we need to distinguish **type parameter** from **type argument**:

```java
class Box<T> {                  // T: tham số kiểu của lớp
    private T value;            // Trường sử dụng T

    Box(T value) {              // Hàm tạo sử dụng T
        this.value = value;
    }

    T getValue() {              // Phương thức trả về T
        return value;
    }
}

Box<String> text = new Box<String>("Java"); // String: đối số kiểu
Box<Integer> number = new Box<Integer>(5);  // Integer: đối số kiểu
```

`T` is a placeholder name for a type not yet specified when writing the class. When a programmer uses `Box<String>`, the compiler checks operations on the object as if positions using `T` correspond to `String`. Similarly, `Box<Integer>` uses `Integer` for those positions.

| Declaration site | Example | Scope of usage |
| --- | --- | --- |
| Class or interface | `class Box<T>` | Instance fields and methods, constructors, appropriate nested types, and other valid positions in the class. |
| Generic method | `static <U> U identity(U value)` | Only within that method's declaration. |
| Generic constructor | `<U> Box(U source, Mapper<U, T> mapper)` | Only within that constructor's declaration. |

In a generic class, the class's type parameter `T` **cannot be used directly in `static` members**. Conversely, each `static` method can declare its own type parameter such as `<U>`.

**Note:** `String` and `Integer` above are reference types. You cannot write `Box<int>` because generic type arguments cannot be primitive types; use `Box<Integer>`. When passing an `int` value, autoboxing can convert it to `Integer`.

## 2. Type parameters in fields

A field can use the class's type parameter directly or use it inside a compound type:

```java
import java.util.ArrayList;
import java.util.List;

final class Shelf<T> {
    private T featuredItem;
    private final List<T> items = new ArrayList<T>();

    Shelf(T featuredItem) {
        this.featuredItem = featuredItem;
    }

    void add(T item) {
        items.add(item);
    }

    T getFeaturedItem() {
        return featuredItem;
    }

    List<T> getItemsCopy() {
        return new ArrayList<T>(items);
    }
}
```

Here, `featuredItem` has type `T`, while `items` has type `List<T>`. Because both refer to **the class's type parameter**, a `Shelf<String>` stores strings, whereas a `Shelf<Integer>` stores integer objects. Returning a copy of the list in `getItemsCopy()` prevents external code from directly mutating the internal list.

Usage declaration:

```java
Shelf<String> books = new Shelf<String>("Effective Java");
books.add("Java Concurrency in Practice");
String featured = books.getFeaturedItem();
// books.add(123); // Lỗi biên dịch: 123 không phải String
```

Generics provide **compile-time type checking**, rather than automatically making an object immutable. For example, `private final List<T> items` forbids reassigning the reference variable `items`, but still allows calling `items.add(...)`.

### 2.1. Fields with concrete types, parameterized types, and wildcards

A generic class can still declare fields that do not depend on `T`:

```java
class Catalog<T> {
    private String title;            // Kiểu cố định
    private List<T> products;        // Phụ thuộc T của lớp
    private List<String> tags;       // Kiểu phần tử cố định
    private List<? extends Number> ratings; // Một kiểu con nào đó của Number
}
```

In the `ratings` field, `? extends Number` describes an unspecified element type that is `Number` or a subtype of `Number`. Elements can be read as `Number`, but you cannot arbitrarily add an `Integer` or `Double` to that collection because the collection's actual type might not match.

**Java has no syntax for declaring a type parameter specific to a single field** like `<U> U value;`. If a field needs a type `U` that can vary per instance, place `U` in the class declaration, such as `class Pair<T, U>`. If only one method needs `U`, declare `U` on the method.

### 2.2. Why can't `static` fields use the class's `T`?

```java
class Counter<T> {
    private T current;                 // Hợp lệ: thuộc từng đối tượng
    // private static T shared;         // Không hợp lệ
    private static int createdCount;    // Hợp lệ: không phụ thuộc T

    Counter(T value) {
        current = value;
        createdCount++;
    }
}
```

A `static` field exists at **the class level**, shared across all instances `Counter<String>`, `Counter<Integer>`, etc. Meanwhile, `T` makes sense in the context of a specific parameterized type, so the class's `T` cannot be used to declare a `static` field. If global data independent of `T` is needed, use a fixed type and consider synchronization issues when multiple threads are involved.

## 3. Class type parameters in constructors

A regular constructor of a generic class **uses** the type parameters declared on the class; it does not redeclare them:

```java
final class Pair<K, V> {
    private final K key;
    private final V value;

    public Pair(K key, V value) {
        this.key = key;
        this.value = value;
    }

    public K getKey() {
        return key;
    }

    public V getValue() {
        return value;
    }
}

Pair<String, Integer> entry = new Pair<String, Integer>("apples", 12);
String key = entry.getKey();
Integer quantity = entry.getValue();
```

`K` and `V` in the parameters of `Pair(K key, V value)` are the type parameters of `class Pair<K, V>`. When creating `Pair<String, Integer>`, the constructor call must pass arguments compatible with `String` and `Integer` in order.

Points to distinguish:

- `public Pair(K key, V value)` **does not declare** new type parameters; it only uses the class's `K` and `V`.
- The constructor name always matches the class name `Pair`; do not write `Pair<K, V>(...)` to declare a constructor.
- `new Pair<String, Integer>(...)` works in Java 5. The shorthand syntax `new Pair<>(...)` (*diamond*) appeared in **Java 7**.
- In modern Java, type inference makes writing shorter, but the type contract of fields and constructors remains the same.

Constructors are also a good place to establish **object invariants**. For example, if `value` is not allowed to be `null`, you can check before assigning:

```java
public Pair(K key, V value) {
    if (key == null || value == null) {
        throw new IllegalArgumentException("key and value must be non-null");
    }
    this.key = key;
    this.value = value;
}
```

Generics **do not automatically forbid `null`**. Value validation checks remain the class's responsibility.

## 4. Constructors with their own type parameters (generic constructors)

A constructor can declare its own **constructor type parameter**, even when the class already has its own type parameters. The syntax places the `<S>` list **before the constructor name**:

```java
interface Mapper<I, O> {
    O map(I input);
}

final class Envelope<T> {
    private final T content;

    // Hàm tạo dùng T của lớp
    Envelope(T content) {
        this.content = content;
    }

    // Hàm tạo generic: S là tham số kiểu riêng
    public <S> Envelope(S input, Mapper<? super S, ? extends T> mapper) {
        this.content = mapper.map(input);
    }

    T getContent() {
        return content;
    }
}
```

The second constructor takes input data of type `S`, then uses `Mapper` to convert it into a value compatible with the object's type `T`. `S` does not have to be the same as `T`; this is the practical reason to declare a type parameter on a constructor.

```java
Mapper<String, Integer> parser = new Mapper<String, Integer>() {
    public Integer map(String input) {
        return Integer.valueOf(input);
    }
};

Envelope<Integer> parsed = new Envelope<Integer>("123", parser);
Integer result = parsed.getContent(); // 123
```

In this call, the object's `T` is `Integer`, while the constructor's `S` is inferred as `String`. The wildcard `? super S` allows the converter to accept `S` or a supertype of it; `? extends T` allows the converter to return `T` or a subtype of `T`.

**Not every constructor needs its own type parameter.** If it simply receives and stores `T`, use `Envelope(T content)`. Only declare `<S>` when you need to express a real type relationship between data source, converter, or input parameters.

## 5. Methods using the class's type parameter

Regular methods of a generic class can use `T` in parameter types, return types, or both:

```java
final class Cell<T> {
    private T value;

    public Cell(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public void set(T value) {
        this.value = value;
    }

    public boolean hasValue() {
        return value != null;
    }
}

Cell<String> cell = new Cell<String>("ready");
cell.set("done");
String text = cell.get();
// cell.set(42); // Lỗi biên dịch
```

`get()` and `set(T value)` **are not generic methods in the sense of declaring their own method type parameters**; they use the type parameter `T` declared on `Cell<T>`. For `Cell<String>`, the type checker knows `set` takes `String` and `get` returns `String`.

Distinguishing this scope is the most important point of the topic: **a class's type parameter links members of the same object**, whereas a method's own type parameter can be determined anew on each call.

## 6. Methods declaring their own type parameter (generic methods)

A generic method introduces its own type parameter by placing `<U>` **before the return type**:

```java
final class GenericMethods {
    public static <U> U identity(U value) {
        return value;
    }

    public static <E> java.util.List<E> singleton(E item) {
        java.util.List<E> result = new java.util.ArrayList<E>();
        result.add(item);
        return result;
    }
}

String word = GenericMethods.identity("Java");
Integer count = GenericMethods.identity(10);
java.util.List<String> words = GenericMethods.singleton("generics");
```

In the two calls to `identity`, `U` can be `String` or `Integer`. It **does not depend on any object's type parameter**, because these are `static` methods in a non-generic class.

| Declaration | Declares a method type parameter? | Meaning |
| --- | --- | --- |
| `class Box<T>` | Not applicable | Declares `T` for the class. |
| `T get()` inside `Box<T>` | No | Uses the class's existing `T`. |
| `void set(T value)` inside `Box<T>` | No | Uses the class's existing `T`. |
| `<U> U convert(T item, Mapper<T, U> mapper)` | Yes, `U` | Uses the class's `T` and the method's own `U`. |
| `static <U> U identity(U value)` | Yes, `U` | `static` method with an independent type parameter. |

A `static` method cannot directly use the class's `T`:

```java
class Box<T> {
    // static T broken(T value) { return value; } // Không hợp lệ

    static <U> U valid(U value) {         // Hợp lệ
        return value;
    }
}
```

### 6.1. A method simultaneously using the class's `T` and its own `R`

This is especially useful when wanting to **transform a value from an input type to a different output type**:

```java
interface Converter<I, O> {
    O convert(I input);
}

final class Container<T> {
    private final T value;

    Container(T value) {
        this.value = value;
    }

    public <R> Container<R> map(Converter<? super T, ? extends R> converter) {
        R mapped = converter.convert(value);
        return new Container<R>(mapped);
    }

    public T get() {
        return value;
    }
}

Container<String> source = new Container<String>("Java");
Container<Integer> length = source.map(new Converter<String, Integer>() {
    public Integer convert(String input) {
        return input.length(); // int được autobox thành Integer
    }
});

System.out.println(length.get()); // 4
```

Let's trace the types:

1. `source` has type `Container<String>`, so `T = String`.
2. `Converter<String, Integer>` takes a string and returns an `Integer`.
3. The compiler infers `R = Integer` at the `map(...)` call.
4. The result is `Container<Integer>`, **without changing the type** of `source`.

This family of methods is a design pattern still seen in modern APIs, such as `Optional.map` and `CompletableFuture.thenApply`. Those APIs were added in **Java 8**, while the generic method foundation of the example has existed since Java 5.

### 6.2. Type inference and specifying explicit type arguments

The compiler usually infers a method's type parameter from arguments and context:

```java
String s = GenericMethods.identity("abc"); // Suy luận U là String
Integer n = GenericMethods.<Integer>identity(42); // Viết U tường minh
```

`GenericMethods.<Integer>identity(42)` uses **type witness** syntax, which is useful when inference does not yield the desired type. Type inference capabilities evolved across Java versions; **Java 8** expanded inference based on target context (*target typing*). Do not assume every expression inferred in modern Java will also compile in Java 5.

A method's type argument does not alter the class's type parameter. A `Container<String>` can call `map(...)` to create a `Container<Integer>` while the original object still holds `String`.

## 7. Bounding type parameters with `extends`

If a method or class needs an operation guaranteed to exist on type `T`, declare an **upper bound**:

```java
final class NumericCell<T extends Number> {
    private final T value;

    NumericCell(T value) {
        this.value = value;
    }

    double asDouble() {
        return value.doubleValue();
    }
}

NumericCell<Integer> a = new NumericCell<Integer>(10);
NumericCell<Double> b = new NumericCell<Double>(2.5);
// NumericCell<String> invalid = ...; // Lỗi biên dịch
```

`T extends Number` guarantees that methods published by `Number`, such as `doubleValue()`, can be called. In Java generics, the `extends` keyword in an upper bound applies to both **classes** and **interfaces**.

A generic method can also set an upper bound:

```java
public static <N extends Number> double sumTwo(N left, N right) {
    return left.doubleValue() + right.doubleValue();
}
```

If only receiving two numbers and computing, sometimes declaring parameters of type `Number` is sufficient and simpler. A type bound `<N extends Number>` is useful when needing to **preserve relationships across positions** sharing type `N`. Use generics when there is a type relationship to express, not merely to replace a concrete type name with a single letter.

A type parameter can have multiple bounds:

```java
public static <T extends CharSequence & Comparable<T>>
T earlier(T first, T second) {
    return first.compareTo(second) <= 0 ? first : second;
}
```

If there is a **class** bound, it must come before interface bounds; remaining bounds are joined with `&`. In the example above, both bounds are interfaces, and type `T` must simultaneously satisfy both requirements. For APIs needing more flexible comparison order, the `Comparable<? super T>` form is often worth considering.

## 8. Notes on naming scope and type parameter shadowing

Giving the same name `T` to both a class's type parameter and a method's type parameter **can create a brand new type `T` on the method**, causing confusion:

```java
class Confusing<T> {
    private T stored;

    // <T> dưới đây khai báo một T MỚI của phương thức,
    // không phải T của lớp!
    public <T> void printAny(T input) {
        System.out.println(input);
    }
}
```

For example, a `Confusing<String>` can still call `printAny(123)` because the method's `T` is independently inferred as `Integer`.

To avoid confusion, use a different name such as `<U>`, `<R>`, or a name expressing the type's meaning:

```java
class Clear<T> {
    private T stored;

    public void replace(T input) { // Bắt buộc tương thích với T của lớp
        stored = input;
    }

    public <U> void printAny(U input) { // U là kiểu riêng của lời gọi
        System.out.println(input);
    }
}
```

Naming conventions `T` (Type), `E` (Element), `K` (Key), `V` (Value), `R` (Result) make APIs easier to read, but are only **conventions**, not special keywords of the language.

## 9. Type erasure: practical implications for fields, constructors, and methods

Java implements generics primarily via **type erasure**: type parameters are checked at compile time and most concrete type information is erased in the executable code representation. When there is no upper bound, `T` is typically erased to `Object`; if there is a class upper bound, it is erased to the appropriate first bound.

Example:

```java
class Holder<T> {
    private T value;
    Holder(T value) { this.value = value; }
    T get() { return value; }
}
```

Conceptually, after erasure, the unbounded `T` positions of this class have a representation close to `Object`. The compiler inserts appropriate type checks/casts at call sites; this is **not** advice to manually write classes using `Object`, as doing so loses type safety in source code.

Consequences to remember:

- You cannot write `new T()`, `new T[10]`, or `T.class` because the concrete type of `T` is not stored as a runtime type that can be instantiated directly.
- You cannot check `value instanceof T` or `value instanceof List<String>`. You can check `value instanceof List<?>` because `List<?>` is a valid form allowing runtime type checking.
- You cannot overload two methods that differ only in type arguments, such as `process(List<String>)` and `process(List<Integer>)`, because they have the same erasure. Use different method names or design a suitable generic method.
- `List<String>` and `List<Integer>` are usually instances of the same runtime class; generics do not create two separate runtime `ArrayList` classes.
- Do not use **raw types** like `List list` in new code: when mixing raw types with generic types, type checking can be weakened and can lead to `ClassCastException` when reading data.

If an object **genuinely needs to know type `T` at runtime**, you can pass type information explicitly using `Class<T>`:

```java
final class TypedFactory<T> {
    private final Class<T> type;

    TypedFactory(Class<T> type) {
        this.type = type;
    }

    boolean accepts(Object value) {
        return type.isInstance(value);
    }

    T cast(Object value) {
        return type.cast(value);
    }
}

TypedFactory<String> strings = new TypedFactory<String>(String.class);
System.out.println(strings.accepts("Java")); // true
System.out.println(strings.accepts(10));     // false
```

`Class<T>` represents a concrete runtime class such as `String.class`. It **does not fully represent** parameterized types such as `List<String>`; modeling complex nested types at runtime requires additional approaches.

## 10. Full example: field, constructor, and method sharing a type contract

The example below uses basic Java 5 syntax and can be saved as `GenericLesson.java` to compile and run. It includes:

- Field `T current` storing a value matching the object's type.
- Constructor `Snapshot(T initial)` receiving a value of the same type `T`.
- Method `get()` returning `T`.
- Generic method `<R> Snapshot<R> convert(...)` producing a result of another type.
- Method `static <E> Snapshot<E> of(E value)` introducing its own type parameter.

```java
public class GenericLesson {
    interface Converter<I, O> {
        O convert(I input);
    }

    static final class Snapshot<T> {
        private final T current;

        Snapshot(T initial) {
            this.current = initial;
        }

        T get() {
            return current;
        }

        <R> Snapshot<R> convert(Converter<? super T, ? extends R> mapper) {
            R converted = mapper.convert(current);
            return new Snapshot<R>(converted);
        }

        static <E> Snapshot<E> of(E value) {
            return new Snapshot<E>(value);
        }
    }

    public static void main(String[] args) {
        Snapshot<String> name = new Snapshot<String>("Java 5");

        Snapshot<Integer> length =
                name.convert(new Converter<String, Integer>() {
                    public Integer convert(String input) {
                        return input.length();
                    }
                });

        Snapshot<Double> price = Snapshot.of(19.5);

        System.out.println(name.get());   // Java 5
        System.out.println(length.get()); // 6
        System.out.println(price.get());  // 19.5
    }
}
```

**Explanation:**

1. When creating `Snapshot<String>`, both the `current` field and the constructor parameter are constrained to `String`.
2. `convert` uses `T = String` of the source object while additionally declaring `R` for the result type. With `Converter<String, Integer>`, `R` is inferred as `Integer`.
3. `Snapshot.of(19.5)` is a **generic static method** call. Parameter `E` is inferred as `Double` via boxing of the `double` literal, so `price` has type `Snapshot<Double>`.
4. The original `Snapshot<String>` still holds `"Java 5"`; calling `convert` creates a new object rather than changing the type of the old object.

In modern Java, verbose code can be replaced with the diamond syntax (Java 7+) and lambdas (Java 8+), but the type relationships among fields, constructors, and methods **do not change**.

## 11. Common mistakes and how to avoid them

| Case | Problem | Correct approach |
| --- | --- | --- |
| `class Box<T> { static T last; }` | `static` cannot use the class's type parameter. | Use a fixed type or make it an instance field; `static` methods can have their own `<U>`. |
| `class Box<T> { <T> T echo(T item) { return item; } }` | The method's `<T>` shadows the class's `T`, breaking the intended type relationship. | Write `T get()` if returning a value of the class's type. |
| `class Box<T> { <U> U value; }` | Java does not support a separate type parameter for a field. | Declare `U` on the class or move the type relationship to a method. |
| `new Box<int>(5)` | Generics do not accept primitive type arguments. | `new Box<Integer>(5)`. |
| `static U identity(U x)` without `<U>` | `U` is not declared in scope. | `static <U> U identity(U x)`. |
| `<R> Container<R> map(...)` returning `this` of type `Container<T>` | Result type may differ from `T`, so `this` cannot be treated as `Container<R>`. | Create a new `Container<R>` object or redesign the API. |
| `new T()` or `T.class` | There is no explicit `Class` object for an erased type parameter. | Pass `Class<T>`, a factory, or the created object into the constructor. |
| Two methods `accept(List<String>)` and `accept(List<Integer>)` | Signatures collide after erasure. | Use different method names or one generic method. |
| `Holder<String>` passing data through a raw type | Can cause unchecked warnings and type errors at runtime when reading back. | Preserve full parameterized types throughout the data flow. |
| Using generics just to replace `Number` with `<N extends Number>` without needing a type relationship | Verbose and hard-to-read API without adding useful guarantees. | Use a concrete type or suitable supertype when no type relationship needs to be preserved. |

## 12. Self-check

**Exercise 1 — Identify scope:** In the following snippet, distinguish `T` and `U`:

```java
class Sample<T> {
    private T value;

    Sample(T value) { this.value = value; }

    T read() { return value; }

    <U> U echo(U other) { return other; }
}
```

**Explanation:** `T` is declared by `Sample<T>`; the field, constructor, and `read()` use that same type parameter. `U` is declared separately by `echo`, so each call to `echo` can use a different type without changing the type of `Sample<T>`.

**Exercise 2 — Spot the error:** Which of the following methods are valid inside `class Storage<T>`?

```java
class Storage<T> {
    // static T first(T value) { return value; }

    static <U> U second(U value) {
        return value;
    }

    T third(T value) {
        return value;
    }
}
```

**Explanation:** `second` is valid because the type parameter `U` is declared by the `static` method itself. `third` is valid because it is an instance method using the class's `T`. `first` (commented out) will not compile because a `static` member is not allowed to reference the class's `T`.

**Exercise 3 — API design:** You need to write a function accepting `List<String>` or `List<Integer>` and returning the first element with the exact same type as the input. Which method is suitable?

```java
public static <E> E first(java.util.List<E> items) {
    if (items.isEmpty()) {
        throw new java.util.NoSuchElementException();
    }
    return items.get(0);
}
```

**Explanation:** `E` in parameter `List<E>` and return type `E` are directly linked. Receiving `List<String>` returns `String`, and receiving `List<Integer>` returns `Integer` without needing casts at the call site.

## 13. Takeaways for application

When designing a generic API, start by asking **which type must stay consistent throughout the object's lifetime**. Declare that type on **the class** and use it in **fields, constructors, and instance methods**. Next, ask **which type arises only within one operation or can differ on each call**. Declare that type with `<U>` or `<R>` on a **generic method** or **generic constructor**.

These principles originated in Java 5 and still hold in modern Java, even though syntax has become shorter and many new APIs have been added. Combined with type erasure, wildcards, and proper `null` checks, they help build classes and methods with clear type contracts, good reusability, and higher safety right at compile time.
