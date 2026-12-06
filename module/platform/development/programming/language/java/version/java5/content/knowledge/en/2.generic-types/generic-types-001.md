# Generics and Type Safety in Code Reuse

## 1. Why are generics important?

**Generics** were introduced in Java 5 so that a class, interface, or method can work with many data types while preserving type information at compile time. This is a foundation still used frequently in modern Java: `List<String>`, `Map<String, Integer>`, `Optional<User>`, `Comparable<T>`, or asynchronous APIs such as `Future<Result>` are all based on generics.

The problem generics solve consists of two closely related parts:

1. **Code reuse:** write a data structure or algorithm once, and use it with many different types.
2. **Type safety:** the compiler checks the types passed in and taken out, helping detect errors early instead of waiting until runtime to encounter `ClassCastException`.

For example, a list of usernames should only contain `String`. If an `Integer` is accidentally added, we want to know immediately at compile time, before the error reaches the runtime environment.

### Lesson Objectives

- Explain why using `Object` or a *raw type* loses type-safety guarantees.
- Declare and use generic classes, interfaces, and methods.
- Distinguish type parameters (`T`) from type arguments (`String`, `User`), and understand the *invariance* of generics.
- Choose the right `? extends T`, `? super T`, and `?` for reusable APIs.
- Understand limitations caused by *type erasure* and avoid common mistakes when interoperating with legacy code.

## 2. Before and after generics: where are errors detected?

Before generics, code working with collections often used the `Object` type or `List` without declaring an element type:

```java
import java.util.ArrayList;
import java.util.List;

List names = new ArrayList(); // Raw type: ví dụ minh họa cách viết không an toàn
names.add("An");
names.add(42);               // Biên dịch được, dù không phải tên

String first = (String) names.get(0);  // Phải ép kiểu
String second = (String) names.get(1); // ClassCastException khi chạy
```

`List` could contain many types without the compiler knowing the writer's intention. An error only appeared when an element was cast to the wrong type.

With generics, **the element type is part of the API contract**:

```java
List<String> names = new ArrayList<>();
names.add("An");
names.add("Bình");
// names.add(42); // Lỗi biên dịch: Integer không thể thêm vào List<String>

String first = names.get(0); // Không cần ép kiểu thủ công
```

`List<String>` indicates that `add` operations accept `String` and `get` returns `String` from the compiler's perspective. The `<>` syntax during instantiation is the *diamond operator*, added in Java 7; it is common syntax in modern Java. If writing strict Java 5 syntax, we use `new ArrayList<String>()`.

**Key point:** generics provide type-safety checking primarily **at compile time**. It does not automatically validate data from JSON, databases, the network, or an unchecked source at runtime.

## 3. Declaring a generic class for reuse

Instead of writing `StringBox`, `IntegerBox`, and `UserBox` with the same structure, we use a **type parameter** `T`:

```java
public final class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = value;
    }

    public T getValue() {
        return value;
    }
}
```

The `Box<T>` class is written once. When used, `T` is replaced with a concrete **type argument**:

```java
Box<String> greeting = new Box<>("Xin chào");
String text = greeting.getValue();

Box<Integer> count = new Box<>(12);
int number = count.getValue(); // Integer tự unbox thành int

// Box<String> invalid = new Box<>(12); // Lỗi biên dịch
```

Differences to remember:

| Concept | Example | Meaning |
| --- | --- | --- |
| Type parameter | `T` in `class Box<T>` | Variable representing a type in the declaration. |
| Type argument | `String` in `Box<String>` | Concrete type supplied when using the class. |
| Parameterized type | `Box<Integer>` | Generic type with type arguments specified. |
| Raw type | `Box` | Omits type arguments; compatible with legacy code but loses necessary type checking. |

Names such as `T` (*type*), `E` (*element*), `K` (*key*), `V` (*value*), and `R` (*result*) are merely naming conventions. With multiple type parameters, you can declare `Pair<K, V>` or `Repository<ID, Entity>`; each parameter has an independent role.

Generics also apply to **interfaces** and implementing classes:

```java
interface Store<ID, E> {
    E findById(ID id);
    void save(ID id, E entity);
}

// Một API có thể chọn Store<Long, User> hoặc Store<String, Product>
```

Separating `ID` and `E` causes the compiler to prevent passing the wrong identifier type or entity type, while the interface design remains reusable.

## 4. Generic methods: reusing algorithms

You do not need the entire class to be generic to write a generic method. You declare the type parameter **before the return type** of the method:

```java
import java.util.List;
import java.util.NoSuchElementException;

public static <T> T first(List<T> items) {
    if (items.isEmpty()) {
        throw new NoSuchElementException("Danh sách trống");
    }
    return items.get(0);
}
```

When calling:

```java
String name = first(List.of("An", "Bình"));
Integer score = first(List.of(8, 9, 10));

// String wrong = first(List.of(8, 9)); // Lỗi biên dịch: kết quả là Integer
```

The compiler **infers `T` from the argument**: `String` for the first call, `Integer` for the second call. `List.of(...)` is an API that creates an unmodifiable list, available since Java 9; it can be replaced with `Arrays.asList(...)` when working with older versions.

Note the difference:

```java
public static <T> T first(List<T> items) { /* ... */ } // Khai báo T
public static void printAll(List<?> items) { /* ... */ } // Không khai báo T
```

Only write `<T>` when the method needs to name and **relate multiple type positions**, such as parameter type with return type, or source type with target type. If you only need to accept a list of any type and do not use that relationship, the wildcard `?` is usually clearer.

## 5. Bounded type parameters

An unbounded type parameter like `T` only guarantees the operations available on `Object`. To call methods specific to a family of types, you need to bound it with `extends`:

```java
public static <T extends Number> double sum(List<T> numbers) {
    double total = 0;
    for (T n : numbers) {
        total += n.doubleValue();
    }
    return total;
}

double a = sum(List.of(1, 2, 3));     // T là Integer
double b = sum(List.of(1.5, 2.5));   // T là Double
// sum(List.of("a", "b"));            // Lỗi biên dịch
```

Here `T extends Number` means `T` must be `Number` or a subtype of `Number`; the `extends` keyword is also used when bounding by an interface. Multiple bounds can be specified, for example `<T extends Number & Comparable<T>>`; if there is a class bound, the class must come before the interfaces.

**When to use a bound?** When the algorithm truly needs the capabilities provided by the bounding type. Avoid adding bounds if the algorithm does not need them, because unnecessary bounds reduce API reusability.

## 6. Why is `List<Integer>` not a `List<Number>`?

Even though `Integer` is a subtype of `Number`, **`List<Integer>` is not a subtype of `List<Number>`**. Java generics are **invariant** by default:

```java
List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers; // Lỗi biên dịch
```

If the assignment above were allowed, the following code would break the promise that `integers` only contains `Integer`:

```java
// Giả sử List<Integer> gán được cho List<Number> (thực tế không được):
// numbers.add(3.14); // Double hợp lệ trong List<Number>
// Integer n = integers.get(0); // Danh sách ban đầu có thể chứa Double
```

To allow an API to work with type variants while remaining safe, Java provides **wildcards**.

### `? extends T`: receiving data from multiple subtypes

```java
public static double total(List<? extends Number> numbers) {
    double result = 0;
    for (Number n : numbers) {
        result += n.doubleValue();
    }
    return result;
}

total(List.of(1, 2, 3));       // List<Integer>
total(List.of(1.5, 2.5));     // List<Double>
```

`List<? extends Number>` can reference a list of elements of type `Number` **or an unknown subtype**. We can read elements out as `Number`, but we cannot add an `Integer`, `Double`, or arbitrary `Number`: the actual element type could be a different subtype. (`null` is an exception that can be added, though not useful for this purpose.)

### `? super T`: passing data into a receiver of a wider type

```java
public static void addDefaultScores(List<? super Integer> destination) {
    destination.add(0);
    destination.add(10);
}

List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();
addDefaultScores(numbers);
addDefaultScores(objects);
```

`List<? super Integer>` accepts `List<Integer>`, `List<Number>`, and `List<Object>`. We can safely add `Integer` because each target type can receive `Integer`. Conversely, when retrieving an element, the only type always guaranteed is `Object`.

### The PECS rule

**Producer Extends, Consumer Super (PECS)** is a mnemonic for the direction of data flow:

| Method's need | Type to consider | Safe operations |
| --- | --- | --- |
| Primarily **reads** elements of type `T` from a source | `? extends T` | Read as `T`; do not add arbitrary `T` values. |
| Primarily **writes** elements of type `T` to a destination | `? super T` | Add `T`; reading only guarantees `Object`. |
| Only needs to iterate/inspect, regardless of element type | `?` | Read as `Object`; do not add non-`null` elements. |
| Needs both reading and writing **the exact same `T`** | `List<T>` with `<T>` declared | Concretely links input/output types. |

Example of reusing an element-copying algorithm between compatible list types:

```java
public static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T element : source) {
        destination.add(element);
    }
}

List<Integer> integers = List.of(1, 2, 3);
List<Number> numbers = new ArrayList<>();
appendAll(integers, numbers); // Hợp lệ, vì Number nhận được Integer
```

This method preserves a safe relationship between source and destination, without needing casts and without forcing both lists to have the same type argument.

### `List<?>` differs from `List<Object>`

```java
public static void describe(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}

describe(List.of("A", "B")); // Hợp lệ
describe(List.of(1, 2));     // Hợp lệ

// void acceptObjects(List<Object> items) { ... }
// acceptObjects(List.of("A")); // Không hợp lệ: List<String> không phải List<Object>
```

`List<?>` means a list with an unknown element type; `List<Object>` means a list declared to hold `Object`. These two contracts are different. Do not automatically use wildcards everywhere: a return type like `List<? extends User>` can make it difficult for callers when they need to modify the list; prefer clear APIs and only use wildcards when flexibility is genuinely needed.

## 7. Type erasure: compile-time type safety does not mean retaining all types at runtime

Java implements generics primarily through **type erasure**. During compilation, the compiler checks type constraints, and then most type parameters are erased or replaced by their upper bounds in bytecode. The compiler may insert necessary casts and generate *bridge methods* to preserve polymorphism.

Therefore, at runtime, an `ArrayList<String>` object does not carry enough information by itself for us to check `String` elements using `instanceof List<String>`:

```java
Object value = List.of("An", "Bình");

if (value instanceof List<?>) { // Hợp lệ: chỉ kiểm tra có là List không
    List<?> items = (List<?>) value;
    System.out.println(items.size());
}

// if (value instanceof List<String>) { ... } // Không hợp lệ
```

Several limitations stem from this mechanism:

| Syntax | Result and reason |
| --- | --- |
| `List<int>` | Invalid; type arguments must be reference types. Use `List<Integer>` and boxing/unboxing when needed. |
| `new T()` | Invalid; the concrete type of `T` is insufficient for direct instantiation. You can pass a `Supplier<T>` or factory into the API. |
| `new T[10]` | Invalid; cannot directly create an array of a type parameter. Usually prefer `List<T>`. |
| `new List<String>[10]` | Invalid; cannot directly create an array of a non-*reifiable* parameterized type. |
| `instanceof List<String>` | Invalid; element type cannot be checked that way at runtime. `instanceof List<?>` can be used. |
| Two overloads `f(List<String>)`, `f(List<Integer>)` | Invalid in the same class; the two signatures collide after type erasure. |
| `static T value` field in `class Box<T>` | Invalid; `T` is tied to an object's type parameter, whereas a `static` field is shared. |

This does **not** mean all generic information disappears from all program metadata: some type declarations can still be inspected via Reflection. However, that information cannot be used to assume any `List<String>` automatically checks and protects each element at runtime.

If you must create an object of type `T` at runtime, you should **pass in a way to create or check the type**, instead of expecting `new T()`:

```java
import java.util.function.Supplier;

public static <T> T create(Supplier<T> factory) {
    return factory.get();
}

StringBuilder buffer = create(StringBuilder::new);
```

`Supplier<T>` and method references are Java 8 API/syntax; the example shows how to use generics in line with modern Java.

## 8. Risks when mixing generics with raw types and unverified data

Raw types still exist for legacy code compatibility, but they lose part of type checking and can lead to **heap pollution**: a variable of a parameterized type pointing to a structure containing values that do not match the declared type argument.

```java
List<String> words = new ArrayList<>();
List raw = words;        // Raw type; nên tránh
raw.add(100);           // Cảnh báo gọi API thiếu kiểm tra kiểu

String word = words.get(0); // ClassCastException lúc chạy
```

In modern programs, prefer `List<String>` and appropriate generic signatures. Do not use `@SuppressWarnings("unchecked")` just to hide warnings when type-safe conversion has not been proven.

Even without using raw types directly, external data still needs to be validated. For example, a JSON array might include both strings and numbers. Declaring a `List<String>` variable **does not automatically turn** incoming data into a string-only collection; the data-reading library or input validation layer is responsible for verifying the contents.

When you genuinely need to check the elements of a collection of unknown type, iterate over `List<?>` and check each element:

```java
public static List<String> requireStrings(List<?> source) {
    List<String> result = new ArrayList<>();
    for (Object item : source) {
        if (!(item instanceof String)) {
            throw new IllegalArgumentException("Phần tử không phải String");
        }
        result.add((String) item);
    }
    return result;
}
```

This is an important boundary: **generics protect well-typed compiled call sites; validating untrusted data remains a separate concern.**

## 9. Combined example runnable on modern Java

The following example combines these ideas: `List<Integer>` cannot be assigned directly to `List<Number>`, but can be passed to a generic algorithm that safely reads from a source and writes to a destination. The code uses `List.of` (Java 9+) and the diamond operator (Java 7+), both of which are still common syntax today.

```java
import java.util.ArrayList;
import java.util.List;

public class GenericsExample {
    static <T> void appendAll(
            List<? extends T> source,
            List<? super T> destination) {
        for (T item : source) {
            destination.add(item);
        }
    }

    static double total(List<? extends Number> values) {
        double sum = 0;
        for (Number value : values) {
            sum += value.doubleValue();
        }
        return sum;
    }

    public static void main(String[] args) {
        List<Integer> newScores = List.of(8, 9, 10);
        List<Number> history = new ArrayList<>();

        appendAll(newScores, history);
        history.add(9.5); // Number cho phép cả Integer và Double

        System.out.println(history);       // [8, 9, 10, 9.5]
        System.out.println(total(history)); // 36.5
    }
}
```

In the example above, `appendAll` does not need to be written separately for `Integer`, `Double`, `Number`, or custom types. Safety comes from the method's generic signature: the source provides `T`, and the destination accepts `T`.

## 10. Principles to apply when designing APIs

1. **Declare concrete types on collections and return results**, for example `Map<String, List<Order>>`, instead of raw `Map` or `List`.
2. **Declare `<T>` when multiple positions need the same type relationship**, for example `T first(List<T>)` or `appendAll(List<? extends T>, List<? super T>)`.
3. **Choose wildcards according to data direction:** `? extends T` when reading, `? super T` when writing, `?` when the element type does not need to be known.
4. **Keep the type contract as simple as needed:** do not add unnecessary type bounds or wildcards.
5. **Handle `unchecked` warnings deliberately:** find the source of the unsafe conversion, validate data boundaries, and minimize the scope that actually needs casting.
6. **Do not confuse type safety with validation:** generics do not replace runtime input validation.

### Self-Check Questions

**Question 1.** Why can't `List<Integer>` be assigned to `List<Number>`?

Because Java generics are invariant. If allowed, we could add a `Double` through the `List<Number>` variable into a list promised to contain only `Integer`.

**Question 2.** What type should a function accept if it only needs to sum numbers in `List<Integer>` and `List<Double>`?

`List<? extends Number>` is a suitable choice because the function only reads elements as `Number`. If you need to return a specific numeric type related to the input parameter, consider declaring a separate type parameter.

**Question 3.** Does `List<?>` allow adding a `String`?

No, because the actual element type is unknown. You can iterate and read each element as `Object`; `null` is the exception for the add operation.

**Question 4.** Does using `List<String>` eliminate all possibility of `ClassCastException`?

No. Raw types, unchecked casts, or data received from external sources can violate type assumptions; these places need careful handling.

**Takeaway:** the most enduring value of generics from Java 5 until today is **reusing code while expressing and checking type contracts at compile time**. Wildcards and type bounds help extend that reusability without sacrificing type safety at valid call sites.
