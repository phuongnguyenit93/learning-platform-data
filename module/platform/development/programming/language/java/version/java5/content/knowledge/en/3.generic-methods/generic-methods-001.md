# Syntax for Declaring Method Type Parameters

## 1. What is a generic method?

A **generic method** declares one or more of its own **type parameters** to express data type relationships among input parameters, the return value, and other elements within the method. This syntax was introduced in **Java 5** and remains foundational when designing modern Java APIs, especially with Collections, shared algorithms, and compile-time type-checking utilities.

For example, the following method takes a value of any type and returns **that same type**:

```java
public static <T> T identity(T value) {
    return value;
}
```

When calling `identity("Java")`, the compiler infers `T` as `String`. When calling `identity(42)`, the `int` argument is boxed into `Integer`, so `T` is inferred as `Integer`. A single method serves multiple types while preserving type information through the return value.

Unlike the declaration `Object identity(Object value)`, a generic method allows writing `String text = identity("Java");` **without a manual cast**. A generic method does not mean every argument must have the same type; the relationship between types depends directly on the signature the author declares.

## 2. Declaration structure: where does `<T>` go?

General pattern of a generic method:

```java
[modifiers] <TypeParameter1, TypeParameter2, ...> ReturnType methodName(
        ParameterType parameter1, ParameterType parameter2
) [throws ExceptionType] {
    // thân phương thức
}
```

The square brackets `[ ]` above only describe **optional syntax parts** and must not be typed literally into Java code. The most important point: **the type parameter declaration list `<...>` is placed after the modifiers (if any) and immediately before the return type**.

Complete example:

```java
public final class GenericMethods {
    private GenericMethods() {
        // Lớp tiện ích: không cần tạo đối tượng.
    }

    // Một tham số kiểu T; T xuất hiện ở tham số và kiểu trả về.
    public static <T> T identity(T value) {
        return value;
    }

    // Hai tham số kiểu độc lập K và V.
    public static <K, V> java.util.Map<K, V> oneEntry(K key, V value) {
        return java.util.Collections.singletonMap(key, value);
    }

    // Phương thức trả về void vẫn có thể khai báo tham số kiểu.
    public static <T> void show(T value) {
        System.out.println(value);
    }
}
```

| Element | In the example | Role |
| --- | --- | --- |
| Modifier | `public static` | Specifies access level and whether the method belongs to the class or an object. |
| **Type parameter declaration** | `<T>` or `<K, V>` | Introduces type names that the method is allowed to use. |
| Return type | `T`, `Map<K, V>`, `void` | May or may not use the newly declared type parameter. |
| Method name | `identity`, `oneEntry`, `show` | Name used to invoke the method. |
| Parameter list | `(T value)`, `(K key, V value)` | Can place type parameters in the types of arguments. |

A method can declare `<T>` yet return `void`; on the other hand, **using a type parameter in at least two related positions** usually makes a generic API more useful. If a method only prints an object and requires no type constraints, `void show(Object value)` is sometimes already sufficient.

### Distinguishing “type declaration” and “passing a type argument”

- In `<T> T identity(T value)`, `<T>` **declares a type parameter**; `T` is a type name, not an existing concrete type.
- In `GenericMethods.<String>identity("Java")`, `<String>` **passes a type argument** for the method call. `String` is a concrete type.
- In `GenericMethods.identity("Java")`, `<String>` is omitted because **the compiler infers the type**.
- In `List<String> names`, `String` is a type argument of the **`List` type**, not a method type parameter declaration.

## 3. Calling a generic method: type inference and explicit specification

```java
import java.util.List;
import java.util.Map;

public class Demo {
    public static <T> T identity(T value) {
        return value;
    }

    public static <K, V> Map<K, V> oneEntry(K key, V value) {
        return java.util.Collections.singletonMap(key, value);
    }

    public static void main(String[] args) {
        String language = identity("Java");       // T = String
        Integer number = identity(5);             // boxing: int -> Integer
        Map<String, Integer> ages = oneEntry("An", 20);

        // Truyền đối số kiểu tường minh khi cần.
        String label = Demo.<String>identity("generic");

        System.out.println(language + ": " + number);
        System.out.println(ages.get("An"));
        System.out.println(label);
    }
}
```

This is syntax and API compatible with Java 5. `identity("Java")` shows that **method type inference** appeared right from Java 5. The type inference system continued to be improved in later versions, especially Java 8; therefore, **one should not take every complex inference example on a newer JDK and claim it will compile unchanged on Java 5**.

A familiar example in the standard library:

```java
import java.util.Collections;
import java.util.List;

List<String> empty = Collections.<String>emptyList();
List<Integer> zeros = Collections.nCopies(3, Integer.valueOf(0));
```

The corresponding signatures in meaning are `static <T> List<T> emptyList()` and `static <T> List<T> nCopies(int n, T o)`. Both declare `T` **at the method level**, even though `Collections` is not a generic class. The explicit call syntax `Collections.<String>emptyList()` remains valid; in many calls on modern Java, `<String>` can be omitted because the compiler can infer it.

> **Version note:** Generic methods and basic type inference belong to Java 5. The diamond `<>` in `new ArrayList<>()` belongs to **Java 7**, lambdas belong to **Java 8**, and `var` for local variables belongs to **Java 10**. They can appear alongside generic methods in modern code, but they are not Java 5 syntax.

## 4. Generic methods independent of generic classes

A **generic class** declares type parameters right after the class name, for example `class Box<T>`. A **generic method** has its own `<...>` brackets **before the return type**. These two scopes are different:

```java
public final class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = value;
    }

    // Đây là phương thức thông thường của lớp generic.
    // T thuộc Box<T>, không được khai báo lại bởi get().
    public T get() {
        return value;
    }

    // Đây mới là generic method: U chỉ thuộc phương thức echo().
    public <U> U echo(U other) {
        return other;
    }

    // Static method không thể dùng trực tiếp T của Box<T>.
    // Nó phải tự khai báo tham số kiểu của chính mình.
    public static <V> V identity(V input) {
        return input;
    }
}
```

Call examples:

```java
Box<String> box = new Box<String>("nội dung");
String content = box.get();         // T của lớp là String
Integer id = box.echo(100);         // U của phương thức là Integer
Long code = Box.identity(200L);     // V của static method là Long
```

Key points to remember:

1. **`get()` is not a generic method just because it uses `T`**: the type parameter is declared by the class `Box<T>`.
2. **`echo()` is a generic method inside a generic class**: `<U>` belongs to `echo`; each call can infer a different `U`.
3. **A generic method can reside in a non-generic class**: for example `GenericMethods.identity` in the previous section.
4. **A static method cannot directly reference the class's type parameter**: `static T getSomething()` inside `Box<T>` is a compile error; another mechanism is needed, typically its own type parameter `static <U> U ...`.

Avoid declaring `class Box<T> { public <T> T echo(T input) { ... } }`: this syntax is valid in some contexts, but **the method's `T` shadows the class's `T`**, making code hard to understand. Use a different name such as `U` or a meaningful name.

## 5. Declaring multiple type parameters and `extends` bounds

### 5.1. Multiple type parameters

Each name in `<K, V>` represents a type that can be independent of the other. Names like `T`, `E`, `K`, `V`, `R` are only common conventions, **not keywords**:

```java
public static <K, V> java.util.Map<K, V> pair(K key, V value) {
    return java.util.Collections.singletonMap(key, value);
}
```

The call `pair("status", 200)` has `K = String` and `V = Integer`. If two parameters must share a type, declare a single type parameter and reuse it in both positions, for example `<T> void swap(T left, T right)`. However, the compiler can infer **a broader common type** when arguments differ in type; `<T>` by itself does not guarantee that two arguments have the same runtime class.

### 5.2. Upper-bounded type parameters

Syntax:

```java
<T extends UpperBound>
```

In a type parameter declaration, `extends` means **`T` must be a subtype of or the bound type itself**. The bound can be a class or an interface; **do not use `implements`** in this position.

Example:

```java
public static <T extends Number> double twice(T number) {
    return 2.0 * number.doubleValue();
}

double x = twice(Integer.valueOf(7)); // 14.0
double y = twice(Double.valueOf(1.5)); // 3.0
// twice("7"); // Lỗi biên dịch: String không extends Number.
```

If `extends` is not specified, the type parameter has an implicit upper bound of `Object`. This is the difference between `<T>` and `<T extends Number>`: the second case allows calling `Number` methods on a variable of type `T` directly inside the method body.

### 5.3. Multiple bounds

You can require a type parameter to satisfy multiple constraints, separated by `&`:

```java
public static <T extends Number & Comparable<T>> T greater(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}

Integer maximum = greater(Integer.valueOf(8), Integer.valueOf(12));
// maximum == 12
```

The condition for `T` here is both extending `Number` and implementing `Comparable<T>`. If a **class bound** is present, that class must come **first**; the remaining bounds must be interfaces. `Number & Comparable<T>` is valid, whereas `Comparable<T> & Number` is invalid.

When the goal is to compare types that may implement `Comparable` on a supertype, a commonly used flexible signature is:

```java
public static <T extends Comparable<? super T>> T max(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}

String later = max("alpha", "beta"); // "beta"
```

`Comparable<? super T>` means type `T` can be compared via `Comparable` of `T` itself **or a suitable supertype**. This is an important pattern in generic algorithms; there is no need to simultaneously declare both `T` and a separate variant of `Comparable`.

## 6. Type parameter `T` and wildcard `?`: when to choose which?

`<T>` **declares a named type variable**, allowing positions in the signature to be linked. `?` is a **wildcard**, representing an unknown type within a parameterized type; a wildcard does not declare a new type name.

```java
import java.util.List;

public class CollectionMethods {
    // T liên kết kiểu phần tử đầu vào với kiểu trả về.
    public static <T> T first(List<T> items) {
        if (items.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }
        return items.get(0);
    }

    // Không cần khai báo T: chỉ đọc các giá trị như Object.
    public static void printAll(List<?> items) {
        for (Object item : items) {
            System.out.println(item);
        }
    }

    // T liên kết nguồn và đích; nguồn sản xuất T, đích nhận T.
    public static <T> void append(
            List<? super T> destination,
            List<? extends T> source) {
        for (T item : source) {
            destination.add(item);
        }
    }
}
```

`CollectionMethods.first(List<String>)` returns `String` without casting. `printAll` does not depend on the element type, so `List<?>` is sufficient. `append` uses **PECS** (*Producer Extends, Consumer Super*): the source list producing `T` is `? extends T`, and the destination list receiving `T` elements is `? super T`.

Valid call example:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<Integer> source = Arrays.asList(1, 2, 3);
List<Number> destination = new ArrayList<Number>();
CollectionMethods.append(destination, source);
// destination chứa 1, 2, 3 (kiểu phần tử khai báo là Number).
```

`List<Integer>` is **not** a subtype of `List<Number>`. It is the wildcard and the type parameter `T` that make the `append` signature accept these two lists. The example assumes the source and destination are two independent lists; avoid directly modifying the same list being iterated over by an enhanced for loop.

**Practical rule:** If you only need to work with a single list without expressing a type relationship with another component, wildcards are usually preferred. If the return type, multiple arguments, or constraints need to be connected to each other, declaring `<T>` lets the compiler check that relationship.

## 7. Generic methods with varargs and practical limitations

Java 5 also introduced **varargs** (`...`), so syntax combining generic methods with varargs can be encountered frequently:

```java
import java.util.Arrays;
import java.util.List;

public static <T> List<T> listOf(T... items) {
    return Arrays.asList(items);
}
```

However, `T...` compiles to a **`T[]` array** while generic types are subject to **type erasure**. Parameterized varargs cases can trigger *possible heap pollution* warnings; on modern JDKs, inspect warnings and consider an API taking `List<T>` if varargs are not needed. The `@SafeVarargs` annotation was only added in **Java 7** and should only be used when the method is genuinely safe according to the annotation's contract. Do not blindly suppress warnings just to get a clean compile.

Some other limitations:

| Attempted code | Result | Reason / workaround |
| --- | --- | --- |
| `static T identity(T x)` in a class without `T` | Compile error | Must declare `static <T> T identity(T x)`. |
| `static <T> T newValue() { return new T(); }` | Compile error | Cannot `new T()`; pass a factory or `Class<T>` and an appropriate creation mechanism. |
| `<T> void check(Object x) { if (x instanceof T) ... }` | Compile error | Cannot use `instanceof T` due to type erasure; check via a concrete runtime type or type token when appropriate. |
| `<T> void add(List<T> items)` and `void add(List<String> items)` in the same class | Signature conflict after type erasure | Both have the same parameter list erasure `List`; change the API instead of overloading on type arguments. |
| `List<int>` | Compile error | Type arguments require a **reference type**; use `List<Integer>`. |
| `<T super Number> ...` | Syntax error | Type parameter declarations only use `extends` as an upper bound; `super` is only used in **lower-bounded wildcards** such as `<? super Number>`. |

**About performance:** Generic methods primarily provide **compile-time type safety**; they do not automatically generate a separate method copy for each `T` like generic mechanisms in some other languages. Avoid unnecessary boxing in frequently executed computation code by using primitive types when appropriate.

## 8. Practice exercises and solutions

### Exercise 1 — Write a method to get the last element

Requirement: accept `List<T>`, return `T`, reject an empty list. Which signature preserves the element type?

```java
public static <T> T last(java.util.List<T> items) {
    if (items.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    return items.get(items.size() - 1);
}
```

When calling `String s = last(Arrays.asList("A", "B"));`, the compiler infers `T = String`. If the return type were changed to `Object`, the method would lose type information for the caller.

### Exercise 2 — Declare a method to find the larger value

Requirement: accept only types comparable by their natural order and return that same type.

```java
public static <T extends Comparable<? super T>> T larger(T first, T second) {
    return first.compareTo(second) >= 0 ? first : second;
}
```

`Comparable<? super T>` provides the comparison operation; repeating `T` in both parameters and the return type preserves the type relationship in the signature. The example assumes `first` and `second` are not `null`.

### Exercise 3 — Choose the appropriate signature

Suppose a method only **prints** all elements from any list, returns no element, and has no type constraint with another parameter. Both of the following ways compile:

```java
public static <T> void print(List<T> values) { /* ... */ }
public static void printAny(List<?> values) { /* ... */ }
```

**Answer:** `printAny(List<?> values)` expresses the intent more directly because there is no need to name and link type `T`. Do not declare both overloads simultaneously with the same name `print`: they have the same parameter erasure `List`.

### Quick self-check

1. Must `<T>` go before or after the return type? — **Before the return type**, after modifiers.
2. Does a method in `class Box<T>` using the class's `T` automatically become a generic method? — **No**; it must declare its own `<...>` to be a generic method.
3. Can you write `public static <T extends Runnable> void run(T task)`? — **Yes**; `extends` works with interfaces too.
4. To make a method return the exact element type of `List<T>`, should you use `Object`, `?`, or `<T> T`? — **`<T> T`** with a signature like `<T> T first(List<T> items)`.
5. Which Java version introduced the `<T>` generic method syntax? — **Java 5**; it does not depend on diamond/lambda from later versions.

## 9. Summary of key takeaways to apply

When declaring a generic method, start from the type relationship to express, then place **`<T>` right before the return type**, for example `public static <T> T identity(T input)`. Add additional type parameters (`<K, V>`) when there are multiple independent types, and add `extends` when the method body needs to call operations provided by a bound type. Use wildcards when you only need to accept a group of types without naming that type.

For modern Java, this remains a foundational skill: APIs such as `Collections.emptyList()`, `Collections.nCopies(...)`, and many generic standard-library methods are built on this exact declaration style. Always distinguish **generic methods from Java 5** from later additions such as diamond (Java 7), lambdas (Java 8), or `var` (Java 10).

## References

1. [Oracle Java Tutorials — Generic Methods](https://docs.oracle.com/javase/tutorial/java/generics/methods.html): placement of type parameter declarations, explicit invocation, and generic method examples.
2. [Oracle Java Tutorials — Bounded Type Parameters](https://docs.oracle.com/javase/tutorial/java/generics/bounded.html): `extends` bounds and multiple bounds combined with `&`.
3. [Oracle Java Tutorials — Type Inference](https://docs.oracle.com/javase/tutorial/java/generics/genTypeInference.html): type inference in generic method calls.
4. [Oracle Java Tutorials — Wildcards and Subtyping](https://docs.oracle.com/javase/tutorial/java/generics/subtyping.html) and [Wildcard Guidelines](https://docs.oracle.com/javase/tutorial/java/generics/wildcardGuidelines.html): differences among generic invariance, `extends`, and `super`.
5. [Java Language Specification — Section 8.4.4: Generic Methods](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.4.4) and [Section 4.4: Type Variables](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.4): official language rules that still apply.
6. [Oracle Java Tutorials — Restrictions on Generics](https://docs.oracle.com/javase/tutorial/java/generics/restrictions.html): type erasure, instantiation restrictions, and overloading.
