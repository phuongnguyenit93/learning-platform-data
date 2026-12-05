# Declaring Generic Classes and Type Parameters T, E, K, V

Generics were added in Java 5 and remain a foundation of modern Java. When declaring a generic class, we describe the **common structure and behavior** of the class once, and then specify concrete data types when using it. The compiler checks the usage of those types, thereby reducing manual casts and catching many errors right at compile time.

This lesson focuses on how to declare generic classes, the meaning of the type parameter names `T`, `E`, `K`, `V`, how to combine multiple type parameters, and the limitations to know when applying them in real programs.

## 1. Type parameters and type arguments

Consider a class that stores a value:

```java
public class Box<T> {
    private T value;

    public Box(T value) {
        this.value = value;
    }

    public T getValue() {
        return value;
    }

    public void setValue(T value) {
        this.value = value;
    }
}
```

- `Box<T>` is a **generic class**; the `<T>` part declares a **type parameter** named `T`.
- Inside the class body, `T` is used in places where a data type is required: the `value` field, method parameter, and return type.
- `Box<String>` and `Box<Integer>` are **parameterized types**. `String` and `Integer` are **type arguments** passed to the `T` position.
- `T` is only a placeholder name for a type; it is not a class named `T`, nor is it a Java keyword.

Using the newly declared class:

```java
Box<String> title = new Box<String>("Java Generics");
String text = title.getValue();
title.setValue("Java 5");

Box<Integer> quantity = new Box<Integer>(5);
Integer count = quantity.getValue();
quantity.setValue(10);
```

When working with `title`, the compiler requires the value passed to `setValue` to be compatible with `String` and knows that `getValue()` returns `String`. Therefore, the statement `title.setValue(123)` will be rejected immediately at compile time. There is no need to manually cast `(String)` after each data read.

**Distinguish the two positions:** `<T>` in `class Box<T>` is where the type parameter is *declared*; `<String>` in `Box<String>` is where the type argument is *passed*. Each time `Box` is used, a different type can be chosen, but within the same `Box<String>` variable, all operations involving `T` follow `String`.

## 2. Why are `T`, `E`, `K`, `V` commonly used as names?

These are **naming conventions**, not four different kinds of generics:

| Name | Common meaning | Typical context |
| --- | --- | --- |
| `T` | *Type* — an arbitrary type | `Box<T>`, `Result<T>` |
| `E` | *Element* — element type | `List<E>`, `Set<E>` |
| `K` | *Key* — key type | `Map<K, V>` |
| `V` | *Value* — value type corresponding to a key | `Map<K, V>` |

For example, `List<String>` is a list with `String` elements; `Map<String, Integer>` is a mapping from `String` keys to `Integer` values. These classes use the same generic mechanism as `Box<T>`.

More descriptive names can be used when a class has multiple type roles:

```java
public abstract class Converter<SOURCE, TARGET> {
    public abstract TARGET convert(SOURCE input);
}
```

This example illustrates that Java allows multi-character type parameter names: `SOURCE` represents the input type and `TARGET` the output type. **Only declare parameters that are actually used** in the API. In Java libraries, short names such as `T`, `E`, `K`, `V` are especially common; in APIs with many easily confused types, clearer descriptive names can improve readability.

## 3. Generic classes with multiple type parameters

Type parameters are declared within the same pair of `<>`, separated by commas:

```java
public final class KeyValue<K, V> {
    private final K key;
    private final V value;

    public KeyValue(K key, V value) {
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
```

When creating an object, each type position is determined independently:

```java
KeyValue<String, Integer> stock =
        new KeyValue<String, Integer>("BOOK-001", 25);

String productCode = stock.getKey();
Integer available = stock.getValue();

KeyValue<Long, String> user =
        new KeyValue<Long, String>(1001L, "An");
```

In `stock`, `K` corresponds to `String` and `V` corresponds to `Integer`; in `user`, `K` corresponds to `Long` and `V` corresponds to `String`. Do not infer that `K` must be a string or `V` must be a number — these names only suggest usage roles.

A class can also accept a **parameterized type** as a type argument:

```java
import java.util.List;

Box<List<String>> tags;  // T là List<String>, không chỉ là String
```

## 4. Applied example: a simple store with `K` and `V`

Suppose you need to look up data by key. Instead of creating separate storage classes for product codes, user IDs, and different value types, we write one generic class:

```java
import java.util.HashMap;
import java.util.Map;

public class SimpleStore<K, V> {
    private final Map<K, V> items = new HashMap<K, V>();

    public void put(K key, V value) {
        items.put(key, value);
    }

    public V get(K key) {
        return items.get(key);
    }

    public boolean containsKey(K key) {
        return items.containsKey(key);
    }
}
```

Using the same class for different cases:

```java
SimpleStore<String, Integer> inventory =
        new SimpleStore<String, Integer>();
inventory.put("BOOK-001", 25);
Integer count = inventory.get("BOOK-001");

SimpleStore<Long, String> userNames =
        new SimpleStore<Long, String>();
userNames.put(1001L, "An");
String name = userNames.get(1001L);
```

In each `SimpleStore<K, V>` object, both parameters and return types of methods are checked consistently. For example, `inventory.put("BOOK-001", "25")` is invalid because the value must be `Integer`.

This is an example for learning generics: `get` returns `null` if the key does not exist (or if the key is mapped to `null`), so `containsKey` can be used to distinguish the two cases. `HashMap` in the example also does not automatically guarantee thread safety when multiple threads modify data concurrently.

## 5. Bounding types with `extends`

By default, the parameter `T` can represent any suitable **reference type**. If the class body needs to call a behavior belonging to a specific type, declare an **upper bound**:

```java
public class NumericBox<T extends Number> {
    private final T value;

    public NumericBox(T value) {
        this.value = value;
    }

    public double asDouble() {
        return value.doubleValue();
    }

    public T getValue() {
        return value;
    }
}
```

Example:

```java
NumericBox<Integer> a = new NumericBox<Integer>(12);
NumericBox<Double> b = new NumericBox<Double>(3.5);

double x = a.asDouble(); // 12.0
double y = b.asDouble(); // 3.5
```

`NumericBox<String>` is invalid because `String` does not extend `Number`. In generic bounds, `extends` is used **for both classes and interfaces**: `class SortedItem<T extends Comparable<T>>` is valid syntax even though `Comparable<T>` is an interface.

Bounds can be combined with `&`, such as `<T extends Number & Comparable<T>>`. If there is a class bound, the class must come first; the remaining bounds are interfaces. Only use bounds when the class genuinely needs the capability provided by that bound, avoiding unnecessary API restrictions.

## 6. Type parameter scope and `static` methods

`T` declared on `class Box<T>` belongs to **the instance's type context**. Instance fields and methods can use `T`, but `static` members cannot directly reference `T`, because a `static` member is shared across all parameterizations of the class.

If a `static` method needs to work with generics, declare **a separate type parameter for the method**. The following snippet is a standalone version of `Box<T>` illustrating how to create objects via an `of` method:

```java
public class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = value;
    }

    public T getValue() {
        return value;
    }

    public static <U> Box<U> of(U value) {
        return new Box<U>(value);
    }
}
```

Usage:

```java
Box<String> text = Box.of("Generics");
Box<Integer> number = Box.of(42);
```

Here `<U>` before the return type `Box<U>` is **the type parameter declaration of the `of` method**; the compiler infers `U` from the passed argument. This method operates independently of the `T` of a `Box<T>` instance. A declaration such as `private static T sharedValue;` in a generic class will cause a compile error.

## 7. Important limitations when using generic classes

### 7.1. Do not pass primitive types directly

Type arguments must be reference types; `Box<int>` and `Box<double>` are invalid. Use the corresponding *wrapper* types:

```java
Box<Integer> age = new Box<Integer>(20);
Box<Double> score = new Box<Double>(9.5);
```

Java 5 also introduced *autoboxing/unboxing*, so in the examples above, `int` or `double` values are converted to the corresponding wrapper classes when needed. This does not make `int` or `double` valid generic type arguments.

### 7.2. Two parameterized types do not automatically inherit from each other

Even though `Integer` is a subclass of `Number`, **`Box<Integer>` is not a subclass of `Box<Number>`**:

```java
Box<Integer> integers = new Box<Integer>(10);

// KHÔNG hợp lệ:
// Box<Number> numbers = integers;
```

This rule prevents assigning a `Double` into a `Box<Integer>` through a wider reference variable. When you only need to read numeric values from different box types, you can use a wildcard:

```java
Box<? extends Number> numbers = integers;
Number current = numbers.getValue();

// Không thể gọi numbers.setValue(3.14) ở đây.
```

`? extends Number` allows accepting boxes containing an unspecified subtype of `Number`, but does not allow arbitrarily adding values into that box. Wildcards are a separate mechanism for expressing type flexibility and do not change the *invariance* of `Box<T>`.

### 7.3. Generics use *type erasure*

Java checks generic type information primarily at compile time and uses **type erasure** to maintain compatibility at the bytecode level. Therefore, you cannot directly use a type parameter as a concrete class at runtime:

```java
public class Example<T> {
    // Không hợp lệ:
    // T item = new T();
    // T[] items = new T[10];
}
```

Similarly, you cannot check `obj instanceof Box<String>`; if you want to check whether an object is a `Box` with any type argument, you can use `obj instanceof Box<?>`. Information about some generic declarations may still be stored in metadata for reflection, but `Box<String>` and `Box<Integer>` objects do not form two separate runtime classes.

### 7.4. Avoid using *raw types*

`Box` standing alone, without `<...>`, is a *raw type*. This syntax exists for compatibility with legacy code, but loses most of the useful type checking of generics and easily triggers compiler warnings. For new code, write `Box<String>`, `Box<Integer>`, or an appropriate parameterized type; if you genuinely do not need to know the type argument, consider `Box<?>`.

## 8. Java 5 syntax and how to write it in modern Java

The main examples in the lesson use Java 5-compatible initialization syntax:

```java
Box<String> a = new Box<String>("hello");
SimpleStore<String, Integer> b =
        new SimpleStore<String, Integer>();
```

Since **Java 7**, the diamond operator (`<>`) allows the compiler to infer the type arguments on the object creation side:

```java
Box<String> a = new Box<>("hello");
SimpleStore<String, Integer> b = new SimpleStore<>();
```

The shorter syntax is very common in modern Java, but **does not exist in Java 5**. Both ways rely on the same concept of generic classes and type parameters; learning the full syntax helps you understand exactly where each parameter comes from.

## 9. Takeaways when designing generic classes yourself

1. Place `<T>` or `<K, V>` **right after the class name** when declaring; use those parameter names consistently in fields, constructors, and instance methods.
2. Choose names by role (`T`, `E`, `K`, `V`) or clear descriptive names if there are multiple easily confused parameters. Each parameter must have a specific purpose.
3. Pass **reference types** as type arguments (`String`, `Integer`, `List<String>`, ...), never pass `int` or `double` directly.
4. Add `extends` when you need to guarantee capabilities of the type argument; do not assume two generic classes have an inheritance relationship just because their type arguments do.
5. Distinguish a **class** type parameter from a **generic method's** own type parameter; `static` cannot directly use the class's type parameter.
6. Prefer fully parameterized types over *raw types*, and remember that generics are checked primarily at compile time.

**Self-practice:** Design a `Result<T>` class with two fields `boolean success` and `T data`, along with a `getData()` method. Then try using `Result<String>` and `Result<Integer>` to observe how the compiler constrains the return type. Once comfortable, extend it to `Result<T, E>` to separate the success data type and the error information type; rename the parameters if needed so the meaning of the two roles is clearer.
