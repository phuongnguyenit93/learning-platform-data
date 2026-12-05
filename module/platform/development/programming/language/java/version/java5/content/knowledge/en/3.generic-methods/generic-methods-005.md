# Explicit Type Witnesses in Method Calls

When calling a **generic method** in Java, the compiler can usually infer type parameters automatically from the passed arguments and expected type. However, programmers can also **specify explicit type arguments** (often called a *type witness*) at the call site. This is a part of generics introduced in **Java 5** and remains useful in modern Java libraries.

For example, both of the following calls use the generic method `Collections.emptyList()`:

```java
import java.util.Collections;
import java.util.List;

List<String> a = Collections.emptyList();          // Trình biên dịch suy luận String
List<String> b = Collections.<String>emptyList();  // Chỉ định String tường minh
```

In the second call, `<String>` appears **after the dot and before the method name**. It tells the compiler that the type argument for type parameter `T` of the `emptyList` method is `String`. No new runtime object or class is created simply because `<String>` was added.

This lesson focuses on syntax, the type-checking mechanism, when to use it, and limitations that still apply in modern Java. Examples using APIs added in Java 8 or later will have their versions explicitly noted.

## 1. Type parameters in declaration vs. type arguments at call site

Suppose we define our own generic method:

```java
public final class GenericTools {
    private GenericTools() {}

    public static <T> T identity(T input) {
        return input;
    }
}
```

On the declaration line `public static <T> T identity(T input)`:

- `<T>` **declares the type parameter** of the method.
- The return type `T` and parameter type `T input` are linked by the same type parameter.
- Each call can determine a different `T`.

At the call site:

```java
String text = GenericTools.identity("Java");             // Suy luận T = String
String explicit = GenericTools.<String>identity("Java"); // Chỉ định T = String
Integer amount = GenericTools.<Integer>identity(42);    // T = Integer
```

In the three lines above, `String` and `Integer` are **type arguments**, whereas `T` is the **type parameter** name in the declaration. `42` has primitive type `int` and can be autoboxed into `Integer` to fit the call.

Type flow diagram:

```text
Khai báo:       static <T> T identity(T input)
                        │         │
                        └────┬────┘
                             │ cùng một T
Lời gọi:  GenericTools.<String>identity("Java")
                             │
                             ▼
Kiểm tra:      String identity(String input)
               (cách nhìn khái niệm tại biên dịch)
```

This is a **source-level type-checking model**; it does not mean Java generates a separate runtime version of `identity(String)`.

## 2. Syntax for specifying explicit type arguments

For a method with `n` type parameters, the standard invocation syntax is:

```java
ClassName.<ActualType>staticGenericMethod(arguments);
objectReference.<ActualType>instanceGenericMethod(arguments);
```

The type arguments go **immediately before the method name, after the dot**. The class name or object expression serves to specify the call target.

### 2.1. `static` methods

```java
import java.util.Collections;
import java.util.List;

List<String> names = Collections.<String>emptyList();
List<Integer> one = Collections.<Integer>singletonList(10);
```

In the Java library, `Collections.emptyList()` has a declaration close to:

```java
public static <T> List<T> emptyList()
```

The call `Collections.<String>emptyList()` selects `T = String`, so the expression's type is `List<String>`. The empty list returned by `Collections.emptyList()` does not support adding elements; specifying `<String>` does not change that behavior.

### 2.2. Instance methods

```java
final class Picker {
    public <T> T choose(T first, T second) {
        return first;
    }
}

Picker picker = new Picker();
String selected = picker.<String>choose("đỏ", "xanh");
Integer count = picker.<Integer>choose(3, 5);
```

Here `Picker` does not need to be a generic class: the `choose` method itself declared `<T>`. Calling `picker.<String>choose(...)` is valid syntax for an *instance method*.

Inside a class, calls via `this` can be used for instance methods:

```java
class Caller {
    <T> T echo(T value) {
        return value;
    }

    String example() {
        return this.<String>echo("xin chào");
    }
}
```

### 2.3. Methods with multiple type parameters

When a method declares `<K, V>`, if specifying explicitly, you must supply the **exact count and exact order** of type arguments:

```java
import java.util.LinkedHashMap;
import java.util.Map;

final class Maps {
    static <K, V> Map<K, V> oneEntry(K key, V value) {
        Map<K, V> result = new LinkedHashMap<K, V>();
        result.put(key, value);
        return result;
    }
}

Map<String, Integer> stock =
        Maps.<String, Integer>oneEntry("notebook", 12);
```

`K = String` and `V = Integer`. Writing `Maps.<Integer, String>oneEntry("notebook", 12)` results in a compile error because the passed values are incompatible with the two chosen types.

| Code style | Meaning | Valid? |
| --- | --- | --- |
| `GenericTools.identity("A")` | Let the compiler infer `T`. | Yes |
| `GenericTools.<String>identity("A")` | Explicitly choose `T = String`. | Yes |
| `picker.<Integer>choose(1, 2)` | Choose `T = Integer` for the instance method. | Yes |
| `Maps.<String, Integer>oneEntry("A", 1)` | Choose `K = String`, `V = Integer`. | Yes |
| `Maps.<String>oneEntry("A", 1)` | Missing type argument `V` when using explicit syntax. | No |
| `GenericTools.<int>identity(1)` | `int` is a primitive type and cannot be a generic type argument. | No |
| `GenericTools.<?>identity("A")` | A wildcard is invalid as an explicit type argument in a method call. | No |

**Distinguish three angle-bracket positions:** `<T>` in a **method declaration** creates a type parameter; `.<String>method(...)` in a **method call** chooses a type argument; `new ArrayList<String>()` in an **object creation expression** specifies the class's type argument. The three operations are related, yet differ in syntax and purpose.

## 3. When can the compiler infer automatically?

In most modern Java code, explicit type arguments can be omitted because **type inference** has sufficient information from:

1. **Actual arguments** passed to the generic method.
2. **Target type** of the expression in contexts where Java supports inference from the result, such as assignment.
3. **Type constraints** from parameters, return type, upper bounds of type parameters, and call context.

Example:

```java
String name = GenericTools.identity("Linh");
Integer count = GenericTools.identity(100);

List<String> emptyNames = Collections.emptyList();
List<Integer> emptyCounts = Collections.emptyList();
```

The call `identity("Linh")` has an argument of type `String`, so `T` is normally inferred directly. With `Collections.emptyList()` having no input parameters, the compiler can use the assignment's target type `List<String>` to determine `T`.

These inference capabilities existed in Java 5 but were improved across versions, especially **target typing** changes in **Java 8**. The same complex expression may require explicit writing in an older version while compiling with concise syntax in a newer version.

**Do not write `<T>` on every call.** With `String name = GenericTools.identity("Linh")`, adding `<String>` usually just makes the code longer. Use explicit specification when needed to give the compiler the exact type or help readers clearly understand the type contract.

## 4. When chained calls lack type context

A practical situation is when **the result of a generic method is used immediately to call another method**. The type of the *receiver* expression usually must be determined before checking the next method.

The following example uses a custom generic class with only syntax available since Java 5:

```java
final class Slot<T> {
    private final T value;

    private Slot(T value) {
        this.value = value;
    }

    static <T> Slot<T> empty() {
        return new Slot<T>(null);
    }

    T orElse(T fallback) {
        return value != null ? value : fallback;
    }
}

String guest = Slot.<String>empty().orElse("Khách");
System.out.println(guest); // Khách
```

The call `Slot.<String>empty()` produces an expression of type `Slot<String>`. Thus `orElse(...)` returns `String`, and the result can be assigned directly to variable `guest`.

Conversely, if written as:

```java
// String guest = Slot.empty().orElse("Khách"); // Lỗi kiểu: Object không thành String
Object guestObject = Slot.empty().orElse("Khách"); // Hợp lệ
```

In this call chain, `Slot.empty()` is the receiver expression of `orElse`, so it is not determined to be `Slot<String>` solely from the outermost assignment; without enough constraints, `T` is inferred as `Object`. Consequently, `orElse(...)` returns `Object`. The fix is to write `Slot.<String>empty()` explicitly or assign the result into a typed variable:

```java
Slot<String> slot = Slot.empty();
String guest2 = slot.orElse("Khách");
```

This is a case where a **type witness solves a real typing problem**, especially useful when working with factory APIs and call chains.

### Example in Java 8+: `Optional.empty()`

`Optional<T>` appeared in **Java 8**. A similar use of a type witness is:

```java
import java.util.Optional;

String displayName = Optional.<String>empty().orElse("Chưa có tên");
```

`Optional.<String>empty()` returns `Optional<String>` so that `orElse(...)` has type `String`. Specifying the type at the factory call can make intent clearer when chaining multiple methods.

When there is already a target variable for the factory call, you can let Java infer:

```java
Optional<String> optionalName = Optional.empty();
String displayName2 = optionalName.orElse("Chưa có tên");
```

**Version milestone:** type witnesses are a Java 5 feature; `Optional` is a Java 8 API. Do not confuse a long-existing syntax with the release version of the library class using that syntax.

## 5. Specifying types to preserve desired type relationships

A type witness can be helpful when a call combines **multiple argument types with an inheritance relationship**. You can choose a suitable supertype so the method views the values under the same type contract:

```java
final class Choices {
    static <T> T first(T left, T right) {
        return left;
    }
}

Number selected = Choices.<Number>first(10, 2.5);
System.out.println(selected); // 10
```

Here `T` is specified as `Number`. `10` is boxed into `Integer` and `2.5` is boxed into `Double`; both are objects of subtypes of `Number`, so they can be passed for the chosen `T` parameter.

If `T = Integer` is fixed, then the `Double` argument is no longer valid:

```java
// Integer invalid = Choices.<Integer>first(10, 2.5);
// Lỗi biên dịch: không thể dùng đối số double/Double làm Integer.
```

A similar example with a Java Collections generic method:

```java
import java.util.Arrays;
import java.util.List;

List<Number> numericValues = Arrays.<Number>asList(1, 2.5, 3L);
```

Here `asList` has type parameter `<T>` and variable-length array parameter `T...`. Specifying `<Number>` clearly expresses that the list will be treated as `List<Number>`; the values are boxed into `Integer`, `Double`, and `Long`, respectively. `Arrays.asList` creates a fixed-size list backed by the internal array; `add` or `remove` cannot be called to change the element count.

**Note:** In simple cases, modern compilers can often infer an appropriate type without `<Number>`. Explicit specification is a tool to express and control constraints, not mandatory whenever arguments have different types.

## 6. Type bounds are still fully checked

Explicit specification **does not disable** bounds in the generic declaration. Look at a method with an upper bound:

```java
final class NumberTools {
    static <N extends Number> double twice(N value) {
        return value.doubleValue() * 2;
    }
}

double a = NumberTools.<Integer>twice(7); // 14.0
double b = NumberTools.<Double>twice(1.5); // 3.0
```

`N extends Number` guarantees that `N` is `Number` or a subtype of `Number`; thanks to that, the method can call `doubleValue()`. The following call is still rejected:

```java
// NumberTools.<String>twice("7"); // Lỗi biên dịch: String không extends Number
```

Even when using type witness `<Integer>`, the compiler still checks **every passed argument** for compatibility with `Integer`:

```java
// NumberTools.<Integer>twice("7"); // Lỗi biên dịch: String không tương thích Integer
```

With multiple bounds, the chosen type must satisfy all of them:

```java
final class Ordered {
    static <T extends Number & Comparable<T>> T smaller(T a, T b) {
        return a.compareTo(b) <= 0 ? a : b;
    }
}

Integer smallest = Ordered.<Integer>smaller(7, 3);
// Ordered.<String>smaller("a", "b"); // Lỗi: String không extends Number
```

If a method requires multiple type parameters, both count and order must also match. The compiler will not accept a type witness list that only partially satisfies the declaration.

## 7. What type witnesses cannot do

### 7.1. Cannot substitute for arbitrary type conversions

```java
String text = GenericTools.<String>identity("hello");

// String bad = GenericTools.<String>identity(42); // Không biên dịch
```

Writing `<String>` does not turn `Integer` into `String`. It only tells the compiler to enforce the `T = String` contract, thereby catching mismatched arguments.

### 7.2. Primitive types and wildcards are not allowed

```java
// GenericTools.<int>identity(1);       // Sai: int là primitive
Integer x = GenericTools.<Integer>identity(1);

// GenericTools.<?>identity("hello");   // Sai: không dùng ? làm type witness
```

Generics require a type argument to be a **concrete reference type** (which may be a parameterized type like `List<String>`), not `int`, `double`, or `? extends Number`.

When you need to accept a group of types via a wildcard, declare the wildcard in the **API's** parameter position, such as `List<? extends Number>`, instead of trying to write a wildcard in the explicit type argument list at the call site.

### 7.3. Cannot retain concrete type arguments at runtime

Java generics operate primarily through **type erasure**. Two calls:

```java
String s = GenericTools.<String>identity("text");
Integer n = GenericTools.<Integer>identity(5);
```

do not result in two runtime copies of the `identity` method. A type witness is information for **the compiler to check types and pick a valid signature**, not a mechanism to store type `T` for `instanceof T` or `new T()`.

If the true runtime type is needed, the API can take an additional `Class<T>` object:

```java
final class Casting {
    static <T> T checkedCast(Class<T> type, Object value) {
        return type.cast(value);
    }
}

String name = Casting.<String>checkedCast(String.class, "Java");
// Casting.<String>checkedCast(String.class, 42) sẽ ném ClassCastException khi chạy.
```

`Class.cast` performs a runtime check. It does not turn an integer object into a string just because `T` was set to `String`.

### 7.4. Cannot fix overload or inference issues from poor API design

Method selection within an **overload** set must still follow Java's applicability checks and overload resolution rules. A type witness can influence the type constraints of generic methods, yet **does not guarantee selecting a desired overload** and cannot overcome signature conflicts after erasure. If an API has hard-to-distinguish overloads, use clearer parameter types, different method names, or adjust the API design.

In particular, you cannot declare simultaneously:

```java
// void process(List<String> values) { }
// void process(List<Integer> values) { }
```

in the same class solely to distinguish by type argument: the two signatures collide after type erasure. No use of type witnesses can make those two declarations valid.

## 8. Type witnesses in modern Java APIs

Several common factory methods continue to support this syntax:

| API and introduction time | Example | Purpose |
| --- | --- | --- |
| `Collections.emptyList()` — since Java 5 | `Collections.<String>emptyList()` | Choose the element type of an empty list. |
| `Collections.singletonList(...)` — pre-Java 5, generic support since Java 5 | `Collections.<Integer>singletonList(3)` | Single-element list with an explicit type. |
| `Arrays.asList(...)` — pre-Java 5 method, using generics since Java 5 | `Arrays.<Number>asList(1, 2.0)` | Choose the common type of the elements. |
| `Optional.empty()` — Java 8 | `Optional.<String>empty()` | Create an empty `Optional<String>`. |
| `Stream.empty()` — Java 8 | `Stream.<String>empty()` | Create an empty stream with element type `String`. |
| `CompletableFuture.completedFuture(...)` — Java 8 | `CompletableFuture.<String>completedFuture("ok")` | Create a completed future with the specified result type. |

Factory forms in Java 9 and later such as `List.of(...)` also use type inference; specifying types explicitly when needed remains a general technique of generic methods. When working on a project, prefer syntax and APIs compatible with the **Java version supported by the project**.

### When to let inference run automatically, and when to write explicitly?

| Situation | Usually preferred approach | Reason |
| --- | --- | --- |
| Arguments have clear types, result matches context | `GenericTools.identity("A")` | Inference is sufficient; code stays concise. |
| Empty factory in an assignment with a target type | `List<String> xs = Collections.emptyList()` | The target type fully expresses intent. |
| Factory called in a chain and inferred type becomes `Object` | `Slot.<String>empty().orElse("A")` | Supplies the type for the next step. |
| Wanting to enforce a supertype in a call mixing numeric types | `Choices.<Number>first(1, 2.5)` | Expresses a shared type contract. |
| Needing to specify both key and value in a two-type-parameter method | `Maps.<String, Integer>oneEntry("A", 1)` | Clarifies the order of the two type parameters. |
| Explicit type makes call verbose without changing type-checking outcome | Omit type witness | Easier to read and maintain. |

## 9. Complete runnable example with Java 5 syntax

The snippet below bundles three important usages into one file `ExplicitTypeArgumentsDemo.java`. The example uses only syntax and classes compatible with Java 5.

```java
import java.util.LinkedHashMap;
import java.util.Map;

public class ExplicitTypeArgumentsDemo {
    private ExplicitTypeArgumentsDemo() {
    }

    static <T> T first(T left, T right) {
        return left;
    }

    static <K, V> Map<K, V> oneEntry(K key, V value) {
        Map<K, V> result = new LinkedHashMap<K, V>();
        result.put(key, value);
        return result;
    }

    static final class Slot<T> {
        private final T value;

        private Slot(T value) {
            this.value = value;
        }

        static <T> Slot<T> empty() {
            return new Slot<T>(null);
        }

        T orElse(T fallback) {
            return value == null ? fallback : value;
        }
    }

    public static void main(String[] args) {
        // 1. Chỉ định một đối số kiểu.
        String chosen = ExplicitTypeArgumentsDemo.<String>first("An", "Bình");

        // 2. Chỉ định kiểu chung cho các đối số số học khác kiểu.
        Number mixed = ExplicitTypeArgumentsDemo.<Number>first(10, 2.5);

        // 3. Chỉ định hai đối số kiểu theo thứ tự K, V.
        Map<String, Integer> quantities =
                ExplicitTypeArgumentsDemo.<String, Integer>oneEntry("bút", 4);

        // 4. Chọn kiểu trước khi gọi tiếp phương thức thể hiện.
        String fallback = Slot.<String>empty().orElse("Không có dữ liệu");

        System.out.println(chosen);                    // An
        System.out.println(mixed);                     // 10
        System.out.println(quantities.get("bút"));      // 4
        System.out.println(fallback);                  // Không có dữ liệu
    }
}
```

Let us analyze the type flow:

1. `<String>first(...)` fixes `T = String`, so the return value has type `String`.
2. `<Number>first(10, 2.5)` requires both numbers after boxing to be compatible with `Number`; the result has static type `Number`, even though the actual returned value is an `Integer`.
3. `<String, Integer>oneEntry(...)` binds key `K` to `String` and value `V` to `Integer`, respectively.
4. `Slot.<String>empty()` sets the element type of `Slot` to `String` **before** calling `orElse`, so the value received from the call chain has type `String`.

There are no *unchecked casts* in the application code. This is a key benefit when designing clear generic APIs.

## 10. Common mistakes

| Code or situation | Issue | How to fix |
| --- | --- | --- |
| `GenericTools.<String>identity(12)` | The `int`/`Integer` value is incompatible with `T = String`. | Pass a string or select a suitable type parameter. |
| `GenericTools.<int>identity(1)` | Primitive types cannot be used as generic type arguments. | Use `<Integer>`. |
| `Maps.<String>oneEntry("a", 1)` | The method has two type parameters, but only one was passed. | Use `<String, Integer>` or let both be inferred. |
| `Collections.<String, Integer>emptyList()` | The method declares only one type parameter. | Use `<String>`. |
| `GenericTools.<?>identity("a")` | Wildcards are invalid in a method call's type witness. | Use a concrete type or let the compiler infer. |
| `NumberTools.<String>twice("1")` | `String` does not satisfy `<N extends Number>`. | Use a suitable numeric type and validate input data separately. |
| `String x = Slot.empty().orElse("a")` | The factory call in receiver position is inferred as `Slot<Object>`. | Write `Slot.<String>empty().orElse("a")` or assign the factory result to `Slot<String>` first. |
| Using `<String>` expecting the method to convert numbers to strings | Type witnesses only check type constraints, not perform arbitrary data conversions. | Use an explicit conversion such as `String.valueOf(...)`. |
| Writing type witnesses in too many places where inference is clear | Verbose code without increasing actual type safety. | Prefer automatic inference; write explicitly only when needed. |
| Confusing `new ArrayList<String>()` with a generic method call | That is the class's type argument in an object creation expression. | Distinguish `ClassName.<T>method(...)` from `new ClassName<T>(...)`. |

## 11. Self-check

### Exercise 1: Identify types

Given the method:

```java
static <T> T second(T a, T b) {
    return b;
}
```

Which calls are valid and what is the static type of the result?

```java
String a = Demo.<String>second("x", "y");
Number b = Demo.<Number>second(3, 4.5);
// Integer c = Demo.<Integer>second(3, 4.5);
```

**Answer:** The first two lines are valid, with return types `String` and `Number`, respectively. The last line is invalid because `4.5` cannot serve as an `Integer` argument for the fixed `T` parameter. Assume `Demo` is the class containing the `static second` method.

### Exercise 2: Explain chained call

Why does this snippet work?

```java
String result = Slot.<String>empty().orElse("mặc định");
```

**Answer:** `<String>` specifies that `Slot.empty()` returns `Slot<String>`, causing `orElse` to accept and return `String`. This is a case where the outermost context does not necessarily propagate the target type back into a factory call in receiver position.

### Exercise 3: Point out syntax error

```java
// GenericTools<String>.identity("A");
// GenericTools.<String>identity("A");
```

**Answer:** The second line has valid syntax. The syntax for selecting a method's type argument is `ClassName.<Type>methodName(...)`. Writing `GenericTools<String>` in the example puts a type argument on a non-generic class name, which is both semantically wrong and invalid.

### Exercise 4: When to omit the type witness?

```java
List<String> titles = Collections.<String>emptyList();
```

**Answer:** It can be shortened to `List<String> titles = Collections.emptyList();` because the assignment already provides a clear target type. Both ways create an empty list that does not support adding elements; `<String>` here does not change runtime behavior.

## 12. Takeaways to apply

When encountering `TypeName.<ActualType>method(...)`, read in order: **which type parameters the method declares**, **what type arguments are specified**, **which parameters/return types depend on that parameter**, and **whether the type satisfies upper bounds as well as actual argument types**. This reading helps properly distinguish choosing a type witness from casting or data conversion.

In modern Java, most generic method calls should be left for the compiler to infer automatically. Writing explicit type arguments is especially helpful with factory methods taking no arguments, call chains that lose type context, or cases where you want to state the common type of arguments explicitly. This technique has existed since Java 5 and continues to work with later APIs such as `Optional`, `Stream`, and `CompletableFuture`.
