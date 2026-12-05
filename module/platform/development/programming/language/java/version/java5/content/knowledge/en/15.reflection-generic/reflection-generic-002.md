# Type Checking and Casting with Class.cast and Class.asSubclass

In Java, many APIs know **data types upfront through generic parameters**, such as `List<String>` or `Optional<Integer>`. However, at boundaries with reflection, dynamic configuration, registries, or service lookup mechanisms, a program may only receive an `Object` or a `Class<?>`. In those cases, it is necessary to check the type at runtime and return a properly typed result to the caller.

Two methods introduced in Java 5 that **are still used in modern Java** are:

- `Class<T>.cast(Object)`: checks and casts **an object value** to the type represented by `Class<T>`.
- `Class<T>.asSubclass(Class<U>)`: checks and casts **a type-describing object (`Class`)** to the type `Class<? extends U>`, when the described class/interface is actually a subtype of `U`.

This lesson belongs to the **Reflection generic** chapter of the `JAVA_VERSION_JAVA5` module. The focus is on applying these two APIs accurately with generics, reflection, and registries without assuming they can overcome all limitations of *type erasure*.

## 1. Understanding `Class<T>` as a Type Token

`Class<T>` is the object representing a Java type at runtime; `T` allows the compiler to associate the `Class` object with the expected result type.

```java
Class<String> stringType = String.class;
Class<Integer> integerType = Integer.class;
Class<?> unknownType = String.class;
```

`String.class` has type `Class<String>`. Meanwhile, `Class<?>` expresses that the program holds a type but **does not yet know** which specific type it is. This is a common situation when receiving a type from `Class.forName(...)` or from a dynamic registry.

| Expression | Compile-Time Type | Meaning |
| --- | --- | --- |
| `String.class` | `Class<String>` | Type token of `String` |
| `Number.class` | `Class<Number>` | Type token of `Number` |
| `someObject.getClass()` | `Class<? extends ...>` depending on context | Runtime class of the object |
| `Class.forName("java.lang.String")` | `Class<?>` | Looks up a class by name, without a specific generic constraint |

Generics here help preserve type information in **source code**. They do not turn every parameterized type into a separate `Class` object at runtime: there is no `List<String>.class` and `List<Integer>.class`. For both of those lists, the regular token is just `List.class`.

## 2. `Class.cast(Object)`: Checking a Value at Runtime

Conceptual signature:

```java
public T cast(Object obj)
```

When calling `type.cast(value)`, the JVM checks whether `value` is an instance of the type represented by `type`. If so, the method returns that same reference with return type `T`; if not, it throws `ClassCastException`.

**Standalone runnable example:**

```java
public class ClassCastDemo {
    public static void main(String[] args) {
        Object input = Integer.valueOf(42);

        Number number = Number.class.cast(input);
        Integer integer = Integer.class.cast(input);

        System.out.println(number);   // 42
        System.out.println(integer);  // 42
        System.out.println(number == integer); // true

        try {
            String invalid = String.class.cast(input);
            System.out.println(invalid);
        } catch (ClassCastException e) {
            System.out.println("Không thể chuyển Integer thành String");
        }
    }
}
```

The call `Number.class.cast(input)` succeeds because the `Integer` object is a `Number`; the call `String.class.cast(input)` fails because that object is not a `String`.

`cast` **does not convert values** like `Integer.parseInt("42")` or `String.valueOf(42)`. It only checks the type relationship of the **existing object** and returns the same object if valid.

### Some Edge Cases

| Call | Result |
| --- | --- |
| `Number.class.cast(Integer.valueOf(5))` | Succeeds, return type `Number` |
| `Integer.class.cast(Integer.valueOf(5))` | Succeeds, return type `Integer` |
| `String.class.cast(Integer.valueOf(5))` | Throws `ClassCastException` |
| `String.class.cast(null)` | Returns `null` |
| `Object.class.cast("abc")` | Succeeds, return type `Object` |
| `int.class.cast(Integer.valueOf(5))` | Throws `ClassCastException` |

The last point can be surprising: `Class.cast` is a **runtime reference** check and does not automatically perform boxing/unboxing to convert between `int` and `Integer` as in some other language contexts. Use reference type tokens such as `Integer.class` when handling object values.

## 3. How Do `isInstance` and `cast` Complement Each Other?

`Class.isInstance(Object)` returns a `boolean`, similar in meaning to `instanceof`, except the checked type is determined by a `Class<?>` object at runtime.

```java
Object value = Integer.valueOf(12);

System.out.println(Number.class.isInstance(value)); // true
System.out.println(String.class.isInstance(value)); // false
System.out.println(Number.class.isInstance(null));  // false
```

Meanwhile, `Class.cast` directly returns the checked value or throws an error. Use:

- `isInstance` when you need to **filter or branch** on a dynamic type without throwing an exception for non-matching cases.
- `cast` when you **have already chosen the target type** and want a result of type `T`, while treating a type mismatch as an error.
- `instanceof` when the checked type is hardcoded and no dynamic type token is needed. In modern Java, pattern matching for `instanceof` can also make code shorter and clearer.

**Generic example: finding the first value of a desired type**

```java
import java.util.List;
import java.util.Optional;

public final class ValueFinder {
    private ValueFinder() {
    }

    public static <T> Optional<T> firstOfType(
            List<?> values, Class<T> type) {
        return values.stream()
            .filter(type::isInstance)
            .map(type::cast)
            .findFirst();
    }

    public static void main(String[] args) {
        List<Object> values = List.of("start", 17, 2.5, "end");

        Optional<Integer> number =
            firstOfType(values, Integer.class);
        Optional<String> word =
            firstOfType(values, String.class);

        System.out.println(number.orElse(-1)); // 17
        System.out.println(word.orElse(""));    // start
    }
}
```

`<T>` is inferred from the `Class<T>` parameter. Consequently, the method returns `Optional<Integer>` or `Optional<String>` matching the passed-in type token without requiring a manual cast at the call site. `isInstance(null)` returns `false`; in this example `List.of(...)` also contains no null elements.

**Do not check twice if branching is unnecessary:** if the input is guaranteed by contract to have the right type, calling `type.cast(input)` directly is sufficient; do not add `isInstance` followed by `cast` just out of habit.

## 4. `Class.asSubclass`: Checking the Class Type Itself at Runtime

`cast` accepts an **object to cast**. `asSubclass` accepts a `Class<U>` as a bound and checks whether **the type described by the current `Class` object** is `U` or a subtype of `U`.

Conceptual signature:

```java
public <U> Class<? extends U> asSubclass(Class<U> clazz)
```

Example:

```java
Class<?> unknown = Integer.class;

Class<? extends Number> numericType =
    unknown.asSubclass(Number.class);

System.out.println(numericType == Integer.class); // true

try {
    Class<? extends CharSequence> textType =
        unknown.asSubclass(CharSequence.class);
    System.out.println(textType);
} catch (ClassCastException e) {
    System.out.println("Integer không phải CharSequence");
}
```

In the example, the `Class` object still represents `Integer`, but **its generic type as seen by Java** is narrowed from `Class<?>` to `Class<? extends Number>` after the check. `asSubclass` **does not create a new subclass**, does not cast an instance, and does not change the class being described.

`Number.class.asSubclass(Number.class)` is also valid because the bound allows the `Number` type itself. Conversely, `Object.class.asSubclass(Number.class)` throws `ClassCastException`: the fact that **some `Object` instances may be `Number`** does not make the `Object` type itself a subtype of `Number`.

## 5. Do Not Confuse `asSubclass` with `isAssignableFrom`

`Class.isAssignableFrom(Class<?>)` checks the assignability relationship between **two types**, not a specific instance.

```java
System.out.println(
    Number.class.isAssignableFrom(Integer.class)
); // true

System.out.println(
    Integer.class.isAssignableFrom(Number.class)
); // false

System.out.println(
    Runnable.class.isAssignableFrom(Thread.class)
); // true
```

How to read `Target.class.isAssignableFrom(Candidate.class)`: can a variable of type `Target` **receive a reference to an instance** of `Candidate`?

From there, the two checks are related:

```java
Class<?> candidate = Thread.class;

boolean compatible =
    Runnable.class.isAssignableFrom(candidate);

Class<? extends Runnable> runnableType =
    candidate.asSubclass(Runnable.class);
```

Both check the `Thread implements Runnable` relationship. The differences are:

| API | Input to Check | Returned When Valid | When Invalid |
| --- | --- | --- | --- |
| `type.isInstance(value)` | An instance | `boolean` | `false` |
| `type.cast(value)` | An instance | `T` | `ClassCastException` |
| `base.isAssignableFrom(candidate)` | Two types | `boolean` | `false` |
| `candidate.asSubclass(base)` | One type against a base type | `Class<? extends U>` | `ClassCastException` |

**Call order matters:** `Number.class.isAssignableFrom(Integer.class)` is `true`, whereas `Integer.class.isAssignableFrom(Number.class)` is `false`. With `asSubclass`, the left-hand side is the **candidate type** and the argument is the **desired base type**.

## 6. Application Example: Validating Dynamically Loaded Plugin Classes

A common use case for `asSubclass` is when an application receives a class name from a **trusted** configuration, loads the class, verifies whether it implements an interface, and then brings it into the system with a bounded type.

Standalone runnable example:

```java
public class TaskPluginDemo {
    public interface Task {
        void execute();
    }

    public static class CleanupTask implements Task {
        public CleanupTask() {
        }

        @Override
        public void execute() {
            System.out.println("Dọn dữ liệu tạm");
        }
    }

    public static Class<? extends Task> findTaskType(
            String className) throws ClassNotFoundException {
        Class<?> discovered = Class.forName(className);
        return discovered.asSubclass(Task.class);
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        String configuredClass = CleanupTask.class.getName();

        Class<? extends Task> taskType =
            findTaskType(configuredClass);

        Task task = taskType.getDeclaredConstructor().newInstance();
        task.execute(); // Dọn dữ liệu tạm
    }
}
```

Explanation:

1. `Class.forName(className)` returns `Class<?>`; there is no constraint yet that it must implement `Task`.
2. `discovered.asSubclass(Task.class)` checks the inheritance/interface relationship. If the class is incompatible, this step throws `ClassCastException`.
3. The variable `taskType` has type `Class<? extends Task>`, so the result of instantiating via the constructor reflects the `Task` bound in the type system.
4. `getDeclaredConstructor().newInstance()` looks up the no-argument constructor and creates an instance; the example uses a `public` class and constructor so it does not need to bypass access checks.
5. If the class does not exist, a `ClassNotFoundException` may occur; if the constructor is missing, inaccessible, or instantiation fails, the appropriate reflection exceptions may be thrown. `asSubclass` only checks the **type relationship**; it does not guarantee that the class has a usable constructor.

**Operational note:** loading and initializing classes from dynamic names is a powerful behavior. `Class.forName(String)` can initialize a class and trigger side effects upon loading. Only allow class names from trusted configuration sources, restrict the classes permitted for use, and consider an explicit registration mechanism or `ServiceLoader` for plugins following a public contract. `asSubclass` **is not a security boundary** for running arbitrary classes.

This feature from Java 5 remains useful when combined with modern Java's tooling and class-loading mechanisms; for constructor reflection, use `getDeclaredConstructor().newInstance()` instead of the deprecated `Class.newInstance()` API.

## 7. Using `Class.cast` in a Typed Registry

An application can store values keyed by class type to avoid many separate getters. The following example holds `Object` internally while exposing a generic API externally.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class TypedRegistry {
    private final Map<Class<?>, Object> values = new HashMap<>();

    public <T> void put(Class<T> type, T value) {
        Objects.requireNonNull(type, "type");
        values.put(type, type.cast(value));
    }

    public <T> T get(Class<T> type) {
        Objects.requireNonNull(type, "type");
        return type.cast(values.get(type));
    }

    public static void main(String[] args) {
        TypedRegistry registry = new TypedRegistry();
        registry.put(String.class, "ready");
        registry.put(Integer.class, 2026);

        String state = registry.get(String.class);
        Integer year = registry.get(Integer.class);

        System.out.println(state); // ready
        System.out.println(year);  // 2026
    }
}
```

Key points:

- `Map<Class<?>, Object>` stores values of different types in one place.
- `Class<T>` acts as the **type-identifying key** and helps the compiler infer the return type of `get`.
- `type.cast(...)` performs a runtime check in case a value crosses a boundary lacking type information, such as a code path feeding data from raw-type code.
- With this class, `get` returns `null` if the key has not been registered, because `Class.cast(null)` also returns `null`. If you need to distinguish an absent key from a null value, design the API with an added `contains` method or a policy disallowing null registration.

This example is not designed for concurrent access: `HashMap` here is intended for a registry used sequentially or requiring additional coordination. If the registry is built once and shared across multiple threads, create a read-only snapshot and publish it safely; if concurrent updates are needed, choose an appropriate collection or synchronization mechanism.

## 8. Important Limitation: `Class.cast` Does Not Restore Erased Generics

Due to **type erasure**, most generic type argument information is not present in a `Class` type token at runtime. Therefore:

```java
import java.util.List;

List<Integer> numbers = List.of(10, 20);
Object unknown = numbers;

List<?> checked = List.class.cast(unknown);
System.out.println(checked); // [10, 20]

// Class.cast xác minh đây là List, KHÔNG xác minh các phần tử là String.
// String text = (String) checked.get(0); // ClassCastException
```

`List.class.cast(unknown)` succeeds because the object is a `List`. It cannot determine whether the list contains `Integer` or `String`. There is no valid expression `List<String>.class` and you cannot obtain `Class<List<String>>` via such a literal.

### If You Need to Guarantee Element Types, Check Each Element

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class CheckedLists {
    private CheckedLists() {
    }

    public static <T> List<T> checkedCopy(
            List<?> source, Class<T> elementType) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(elementType, "elementType");

        List<T> result = new ArrayList<>();
        for (Object item : source) {
            result.add(elementType.cast(
                Objects.requireNonNull(item, "item")
            ));
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<?> unknown = List.of("a", "b");
        List<String> names = checkedCopy(unknown, String.class);

        System.out.println(names); // [a, b]
    }
}
```

The function above checks each element against `Class<T>` and then creates an unmodifiable copy with `List.copyOf`. It **intentionally disallows null elements**, because `Objects.requireNonNull` rejects null before adding. For an element of the wrong type, `Class.cast` throws `ClassCastException`. Depending on the API contract, this error can be replaced with an exception describing the input data.

When needing to describe nested types such as `Map<String, List<Integer>>`, a single `Class<?>` is not enough. An API may need additional type information in the form of `java.lang.reflect.Type` and forms like `ParameterizedType`, though **generic descriptors** do not automatically verify every element at runtime either. An appropriate validation or conversion mechanism matching the contract is still required.

## 9. Error Handling and Cases to Watch Out For

### 9.1. Type Mismatch Checks

Both `cast` and `asSubclass` can throw `ClassCastException`, but the error arises from two different contexts:

```java
Object value = 10;

// Lỗi vì instance Integer không phải String:
// String text = String.class.cast(value);

Class<?> candidate = String.class;

// Lỗi vì kiểu String không triển khai Runnable:
// Class<? extends Runnable> type =
//     candidate.asSubclass(Runnable.class);
```

If the class comes from configuration, you can catch `ClassCastException` at the configuration boundary and turn it into an appropriate message, such as "the specified class must implement the Task interface". Do not catch the exception and silently ignore a configuration error that needs to be addressed.

### 9.2. Null Values and Null Class Tokens

`String.class.cast(null)` returns `null`. This is a valid result allowing reference casting, but it does not prove that a required input contains data. If business logic does not accept null, check separately:

```java
import java.util.Objects;

Object candidate = "ready";
String validated = String.class.cast(
    Objects.requireNonNull(candidate, "candidate")
);
```

For APIs that take `Class<?>` as a parameter, validate that the token is non-null using `Objects.requireNonNull(type, "type")` when a clear error needs to be returned. Avoid treating `null` as a valid type.

### 9.3. `cast` Does Not Convert Numeric Types and Does Not Cast Primitives

`Number.class.cast(Integer.valueOf(5))` succeeds due to inheritance. However, `Long.class.cast(Integer.valueOf(5))` throws `ClassCastException`: `Integer` and `Long` are not the same instance type, even though both are `Number`. To convert an `Integer` value to `long`, use appropriate numeric operations such as `Number.longValue()` and check range/precision requirements yourself.

### 9.4. `asSubclass` Does Not Verify Instantiation Conditions

`SomeType.class.asSubclass(Service.class)` only verifies the relationship `SomeType extends/implements Service`. It does **not** verify that the class is concrete, has a public constructor, supports dependency injection, or check its initialization cost. These conditions must be verified separately if reflection will be used to create objects.

### 9.5. Do Not Turn Reflection into a Shortcut for Unchecked Casts

`Class<T>` still has runtime generic limitations. Using raw `Class`, suppressing `unchecked` warnings, or forcing `Class<?>` into `Class<T>` without checking the relationship can shift errors to later processing steps. Prefer `cast` when checking **values**, `asSubclass` when checking **class types**, and a sufficiently clear API contract.

## 10. Self-Practice: Predict the Output

Given the following code, predict each expression **independently**:

```java
Object value = Integer.valueOf(8);
Class<?> unknownClass = Integer.class;

// A
Number a = Number.class.cast(value);

// B
// Long b = Long.class.cast(value);

// C
Class<? extends Number> c =
    unknownClass.asSubclass(Number.class);

// D
// Class<? extends Number> d =
//     Object.class.asSubclass(Number.class);

// E
boolean e = Number.class.isAssignableFrom(Integer.class);

// F
String f = String.class.cast(null);
```

**Answers:**

| Expression | Result | Reason |
| --- | --- | --- |
| A | Succeeds, `a` references `Integer(8)` via type `Number` | `Integer extends Number` |
| B | `ClassCastException` if uncommented | The object is an `Integer`, not a `Long` |
| C | Succeeds, `c` represents `Integer.class` | `Integer` is a subtype of `Number` |
| D | `ClassCastException` if uncommented | Type `Object` is not a subtype of `Number` |
| E | `true` | `Number` can receive an instance of type `Integer` |
| F | `null` | `Class.cast(null)` is valid |

**Extension 1:** replace `unknownClass = Integer.class` with `unknownClass = String.class` and call `asSubclass(CharSequence.class)`. The result is valid because `String implements CharSequence`.

**Extension 2:** modify `firstOfType` in section 3 to return a `List<T>` containing all elements matching the type. Use `filter(type::isInstance)` and `map(type::cast)`, then choose a collection method suitable for the Java version you are using.

**Extension 3:** add a class that does not implement `Task` in the plugin example, pass that class name into `findTaskType`, and clearly distinguish `ClassNotFoundException` from `ClassCastException`.

## 11. Guidelines for Modern Java

1. For an `Object` **value** that needs to be checked against a type token, use `Class<T>.cast(value)`. It returns `T` if the type matches, throws `ClassCastException` if it does not, and returns `null` if the input is null.
2. For a **`Class<?>`** that needs to be verified to extend or implement base type `U`, use `asSubclass(U.class)` to obtain a verified `Class<? extends U>`.
3. When you only need a `true/false` condition, use `isInstance` for **objects** and `isAssignableFrom` for **type relationships**. Always pay attention to the argument order of `isAssignableFrom`.
4. Use generic methods accepting `Class<T>` to bridge runtime types with compile-time return types; prefer APIs taking type tokens over unchecked casts at the call site.
5. Remember the *type erasure* limitation: `Class<List>` only verifies that a list is a `List`; it does not prove that every element belongs to a specific generic type.
6. When using dynamic class names, verify the trustworthiness of the configuration, restrict permitted classes, and verify constructors and accessibility if instantiation is needed. `asSubclass` only checks the type relationship; it does not prove a class is safe to execute.
7. Do not use reflection merely to replace a simple cast when the type is already known at compile time. Choose it when there is a genuine need for dynamic types, registries, or frameworks.

Understanding `Class.cast` and `Class.asSubclass` properly helps keep code **type-safe at runtime boundaries** and clearly expresses the checking intent. One API checks **objects**, while the other checks **relationships between types**; combined with generics and reflection, they remain essential tools when building Java applications today.
