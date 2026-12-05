# Passing Class<T> Type Tokens for Runtime Type Checks

> **Chapter:** Designing Generic APIs  
> **Scope:** Using `Class<T>` objects as *type tokens* to check an object's type at runtime and return a type-safe result. This is a technique originating from Java 5's generics system that remains highly practical in modern Java.

A generic method like `<T> T get(String key)` looks as though it knows the type `T` desired by the caller. However, **type erasure** prevents a method from checking an arbitrary `T` on its own at runtime. When reading data from a `Map<String, Object>`, an object store, or a reflection API, we often need to **pass an additional `Class<T>`** to supply type information that can be checked at runtime.

Example of the target API:

```java
String name = readRequired(properties, "name", String.class);
Integer retries = readRequired(properties, "retries", Integer.class);
```

Here, `String.class` and `Integer.class` both help the compiler infer `T` and tell the method which class must be checked at runtime. This lesson focuses on API design usable on modern JDKs; it does not require running an old JDK and does not encourage deprecated reflection APIs.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `T` (a type parameter used at compile time) from `Class<T>` (an object describing a class/type checkable at runtime).
2. Correctly use `Class.isInstance(Object)`, `Class.cast(Object)`, and `Class.isAssignableFrom(Class<?>)`.
3. Write a generic method `<T> T readRequired(..., Class<T> type)` with explicit type checking.
4. Design a value store keyed by type `Map<Class<?>, Object>` while preserving type safety at the API boundary.
5. Use `Class<? extends T>` and `asSubclass(...)` when handling classes that implement an interface or extend a superclass.
6. Recognize the limitation: `Class<T>` only describes **reifiable runtime types**; it cannot fully verify `List<String>`, `Map<String, Integer>`, or other parameterized types.

## 2. Why Is a `<T> T` Method Insufficient for Type Checking?

Consider a method that merely performs a generic cast:

```java
@SuppressWarnings("unchecked")
static <T> T uncheckedRead(Object value) {
    return (T) value;
}
```

If `T` is unbounded, the erasure of `T` is `Object`. The `(T) value` expression above does not generate an independent runtime check verifying that the value is `String`, `Integer`, or whatever class the caller inferred:

```java
Object raw = Integer.valueOf(42);

// Kiểu T có thể được suy luận là String.
// Phép cast String cần thiết thường được chèn ở nơi nhận kết quả.
// String text = uncheckedRead(raw); // ClassCastException khi chạy
```

The issue is that the method lacks runtime information specifying what `T` must be. **Passing `Class<T>`** supplies that information:

```java
static <T> T checkedRead(Object value, Class<T> expectedType) {
    return expectedType.cast(value);
}

String text = checkedRead("Java", String.class);
Integer number = checkedRead(42, Integer.class);
// String wrong = checkedRead(42, String.class); // ClassCastException trong checkedRead
```

In source code, `Class<T>` has a type relationship with the result `T`. At runtime, `expectedType` remains an actual `Class` object representing a concrete class, such as `java.lang.String`. Therefore `Class.cast` can perform a meaningful check before returning the result.

**Note:** `Class.cast(null)` returns `null`. If the API requires a genuinely present value, an explicit `null`-handling policy must be added; calling `cast` alone is not enough.

## 3. What Is `Class<T>`?

`java.lang.Class<T>` is the standard class representing a class, interface, enum, annotation, array type, or primitive/void type at runtime. A *class literal* such as `String.class` gives you the corresponding `Class<String>` object.

```java
Class<String> textType = String.class;
Class<Integer> integerType = Integer.class;
Class<Number> numberType = Number.class;
Class<String[]> stringArrayType = String[].class;

System.out.println(textType.getName()); // java.lang.String
System.out.println(integerType == Integer.class); // true
```

Here, the type argument `String` in `Class<String>` informs the compiler that this token represents `String`. The token itself holds a concrete value at runtime; that is what is missing when having only a type variable `T`.

### Comparing Three Common Declarations

| Declaration | Meaning | When to Use |
| --- | --- | --- |
| `Class<T>` | Token for the exact type parameter `T` | Generic method returning one result type: `<T> T read(Class<T>)` |
| `Class<?>` | Token of some unknown type | Inspecting classes, receiving dynamically loaded types, no bound yet |
| `Class<? extends Number>` | Token for `Number` or a subclass of `Number` | Handling classes belonging to a hierarchy |
| `Class<? super Integer>` | Token for `Integer` or its superclass | APIs needing a valid supertype reference, less common |

Example:

```java
Class<? extends Number> numericType = Integer.class; // Hợp lệ
// Class<Number> exactType = Integer.class;           // Không biên dịch
Class<?> unknownType = String.class;
```

The type argument of `Class<T>` is **invariant**: although `Integer` extends `Number`, `Class<Integer>` is not a subtype of `Class<Number>`. Wildcard `? extends Number` expresses the intent to allow subclass tokens.

### Primitive Types and Wrapper Classes

`int.class` is the `Class` representing primitive type `int`, whereas `Integer.class` represents wrapper class `Integer`. They are not the same token:

```java
System.out.println(int.class == Integer.TYPE); // true
System.out.println(Integer.class.isInstance(7)); // true: 7 được boxing thành Integer
System.out.println(int.class.isInstance(7));     // false
```

`isInstance` checks objects; there cannot be an object whose runtime class is primitive `int`. When writing a generic `Class<T>` API, use `Integer.class`, `Long.class`, etc., to represent boxed values rather than using a primitive token to check a wrapper object.

## 4. Three Type-Checking Operations to Distinguish

### 4.1. `isInstance(Object)`: Does the Value Belong to This Type?

```java
System.out.println(String.class.isInstance("hello"));       // true
System.out.println(Number.class.isInstance(Integer.valueOf(3))); // true
System.out.println(String.class.isInstance(3));            // false
System.out.println(String.class.isInstance(null));         // false
```

`Class.isInstance` corresponds in meaning to an `instanceof` check using a known class. The difference is that the class to check is passed as **data**:

```java
static boolean accepts(Class<?> token, Object value) {
    return token.isInstance(value);
}
```

You can pass `String.class`, `Number.class`, or a token received from elsewhere. This is useful in generic utilities, plugin systems, and data mapping APIs.

### 4.2. `cast(Object)`: Check and Return as Exact Type `T`

```java
String name = String.class.cast("An");
Number amount = Number.class.cast(Integer.valueOf(9));

// String.class.cast(9); // ClassCastException
System.out.println(String.class.cast(null) == null); // true
```

With `Class<T>`, the signature `T cast(Object obj)` lets the result keep static type `T` in source code. If the value is not a compatible instance, the method throws `ClassCastException`. If the value is `null`, the method returns `null` without throwing an error.

Generally use:

- `isInstance` before casting if a type mismatch is **a normal business possibility**.
- `cast` directly if the value **must** be the right type by contract, and a mismatch is an error to report.

### 4.3. `isAssignableFrom(Class<?>)`: Comparing Two Types

```java
System.out.println(Number.class.isAssignableFrom(Integer.class)); // true
System.out.println(Integer.class.isAssignableFrom(Number.class)); // false
System.out.println(CharSequence.class.isAssignableFrom(String.class)); // true
```

The expression `A.class.isAssignableFrom(B.class)` asks: *can a value of type B be assigned to a variable of type A via an appropriate reference conversion?* Look at the comparison direction from **target type A** to **source type B**.

| Question | API | Input |
| --- | --- | --- |
| Does object `value` belong to the passed type? | `type.isInstance(value)` | An object |
| Check and return the object as type `T`? | `type.cast(value)` | An object |
| Is class `candidate` a subtype/compatible with `base`? | `base.isAssignableFrom(candidate)` | Two `Class` tokens |

`isAssignableFrom` does not inspect the data of a specific instance and does not replace `Class.cast`.

## 5. Writing a Generic API Accepting `Class<T>` to Read Data Safely

Here is a self-contained example that can be saved as `TypedPropertiesDemo.java`. Suppose an application receives properties whose values are `Object` because input data has many types:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class TypedPropertiesDemo {
    static <T> T readRequired(
            Map<String, ?> source, String key, Class<T> expectedType) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(expectedType, "expectedType");

        Object value = source.get(key);
        if (value == null) {
            throw new IllegalArgumentException(
                    "Missing or null property: " + key);
        }

        if (!expectedType.isInstance(value)) {
            throw new IllegalArgumentException(
                    "Property " + key + " must be " + expectedType.getTypeName()
                    + ", actual: " + value.getClass().getTypeName());
        }
        return expectedType.cast(value);
    }

    public static void main(String[] args) {
        Map<String, Object> properties = new HashMap<>();
        properties.put("username", "Lan");
        properties.put("maxRetries", 3);

        String username =
                readRequired(properties, "username", String.class);
        Integer maxRetries =
                readRequired(properties, "maxRetries", Integer.class);

        System.out.println(username);   // Lan
        System.out.println(maxRetries); // 3

        // readRequired(properties, "maxRetries", String.class);
        // Nếu mở chú thích: IllegalArgumentException mô tả kiểu không khớp.
    }
}
```

**Design points worth noting:**

1. `<T>` before the return type is the **method's** type parameter, not the `Map`'s.
2. `Class<T> expectedType` binds the return type to the token. The call `readRequired(..., String.class)` has a `String` result type already at compile time.
3. `Map<String, ?>` allows the method to read any `String`-keyed map without needing permission to insert values into the map.
4. `isInstance` performs the runtime check, then `cast` returns the value with type `T`; code needs no unchecked cast.
5. The example's contract specifies that **a missing key or null value is an error**. With `HashMap`, to distinguish these two cases you can additionally use `containsKey`.

### What Happens If the Value Is `Long` While the API Requests `Integer`?

```java
Map<String, Object> properties = new HashMap<>();
properties.put("attempts", Long.valueOf(5));

// readRequired(properties, "attempts", Integer.class);
// Lỗi kiểu lúc chạy: Long không phải instance của Integer.
```

`Class.cast` **does not** automatically convert `Long` to `Integer` or parse strings into numbers. This is **type checking**, not a data converter. To convert types, separately define business rules and range validation.

## 6. Creating a List-Filtering API by Runtime Class

Passing `Class<T>` also helps build a method returning `List<T>` from objects of various types:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.Objects;

public class FilterByClassDemo {
    static <T> List<T> filterByClass(
            Collection<?> source, Class<T> expectedType) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(expectedType, "expectedType");

        List<T> result = new ArrayList<>();
        for (Object value : source) {
            if (expectedType.isInstance(value)) {
                result.add(expectedType.cast(value));
            }
        }
        return result;
    }

    public static void main(String[] args) {
        List<Object> mixed = Arrays.asList(
                "Java", 10, 2.5, "Generics", null);

        List<String> texts = filterByClass(mixed, String.class);
        List<Number> numbers = filterByClass(mixed, Number.class);

        System.out.println(texts);   // [Java, Generics]
        System.out.println(numbers); // [10, 2.5]
    }
}
```

Here, `Number.class` accepts both `Integer` and `Double` because both are subclasses of `Number`. The `null` value is skipped because `isInstance(null)` returns `false`. This is an intentional choice for a filter method; a method requiring every element to be valid must throw an error upon encountering a mismatched element.

You cannot simply use an unchecked cast from `List<?>` to `List<String>` to achieve the same guarantee. Creating a new list and checking **each element** ensures the output data complies with the type contract at creation time.

## 7. Typed Registry: `Map<Class<?>, Object>`

An application sometimes needs to store multiple objects of different classes and retrieve them by their corresponding class, such as a context holding configuration or service components. `Class<T>` can act as a **typed key** (*typesafe heterogeneous container*).

Self-contained example in `TypedRegistryDemo.java`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class TypedRegistryDemo {
    static final class TypedRegistry {
        private final Map<Class<?>, Object> values = new HashMap<>();

        public <T> void put(Class<T> type, T value) {
            Objects.requireNonNull(type, "type");
            Objects.requireNonNull(value, "value");
            values.put(type, type.cast(value));
        }

        public <T> Optional<T> find(Class<T> type) {
            Objects.requireNonNull(type, "type");
            Object value = values.get(type);
            return Optional.ofNullable(type.cast(value));
        }
    }

    public static void main(String[] args) {
        TypedRegistry registry = new TypedRegistry();
        registry.put(String.class, "learning-platform");
        registry.put(Integer.class, 5);

        String service = registry.find(String.class).orElse("unknown");
        Integer version = registry.find(Integer.class).orElse(0);

        System.out.println(service); // learning-platform
        System.out.println(version); // 5
    }
}
```

**Why is this structure still type-safe?**

- The internal map must be `Map<Class<?>, Object>` because keys can represent different types, and values also belong to different classes.
- Every write goes through `put(Class<T>, T)`. For example, `put(String.class, 123)` fails the required type constraint and is rejected by the compiler in properly generic code.
- `type.cast(value)` at the write and read boundaries adds protection when data arrives from code that lost type safety; the map is kept `private` so users cannot modify it directly.
- `find(String.class)` has type `Optional<String>`; no cast is needed in calling code.

`Optional` appeared in Java 8 and works well as a return type when a key may be absent. If the API must distinguish "no value" from "null value", the design needs its own convention; this example **disallows writing null** so `Optional.empty()` means that class has not been registered.

**Limitation of the example:** each class has only **one** value because the map key is `Class<?>`. If multiple services of the same class are needed, create a key type with an explicit identifier. Storing objects together in a registry does not automatically make stateful objects thread-safe; if multiple threads access concurrently with writes, design appropriate synchronization or concurrent collections.

## 8. `Class<? extends T>` and `asSubclass` in Plugin Systems

When an API accepts a class implementing an interface, we often want to allow subclasses of the base type:

```java
interface Formatter {
    String format(String input);
}

static void register(Class<? extends Formatter> implementation) {
    // Chỉ chấp nhận Formatter hoặc một lớp triển khai Formatter.
}
```

`Class<? extends Formatter>` allows `UppercaseFormatter.class`, yet **does not prove** the class has a suitable constructor for instantiation or satisfies every business constraint. When receiving a dynamically loaded class name, we typically start with `Class<?>`:

```java
Class<?> loaded = Class.forName(className);
Class<? extends Formatter> formatterType =
        loaded.asSubclass(Formatter.class);
```

`asSubclass(Formatter.class)` **checks at runtime** that `loaded` is compatible with `Formatter` and returns a token typed `Class<? extends Formatter>`. If incompatible, it throws `ClassCastException`.

### Complete Example: Creating an Implementation from a Class Name

File `PluginClassDemo.java`:

```java
import java.util.Locale;

public class PluginClassDemo {
    interface Formatter {
        String format(String input);
    }

    public static final class UppercaseFormatter implements Formatter {
        public UppercaseFormatter() {
        }

        @Override
        public String format(String input) {
            return input.toUpperCase(Locale.ROOT);
        }
    }

    static Formatter createFormatter(String className)
            throws ReflectiveOperationException {
        Class<?> loaded = Class.forName(className);
        Class<? extends Formatter> compatible =
                loaded.asSubclass(Formatter.class);

        return compatible.getDeclaredConstructor().newInstance();
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        String className = UppercaseFormatter.class.getName();
        Formatter formatter = createFormatter(className);
        System.out.println(formatter.format("java")); // JAVA
    }
}
```

The example uses `getDeclaredConstructor().newInstance()`, a more explicitly controlled way of instantiating than `Class.newInstance()`, which has been marked deprecated. Reflection can raise `ReflectiveOperationException`, such as class/constructor not found, inaccessible constructor, or constructor invocation failure. `asSubclass` may throw `ClassCastException`, an unchecked exception not covered by `throws ReflectiveOperationException`.

In real applications, never automatically load and instantiate **arbitrary** class names received from untrusted input. `asSubclass` verifies *type relationship*, not the origin or trustworthiness of the code being instantiated; an allowlist of implementations and an explicit plugin management mechanism are usually preferable.

### When to Use `isAssignableFrom` Instead of `asSubclass`?

If you only need to know whether a class is compatible with an interface:

```java
boolean supported = Formatter.class.isAssignableFrom(loaded);
```

If you need a **narrowed type token** to continue calling generic APIs accepting `Class<? extends Formatter>`, `loaded.asSubclass(Formatter.class)` is cleaner and more convenient. The two serve different purposes: one returns a boolean result, while the other returns a type-checked token or throws an error.

## 9. Important Limitation: `Class<T>` Does Not Fully Verify `List<String>`

Type erasure still applies even when passing `Class<T>`. `Class` describes classes or types **with a suitable runtime representation**, not arbitrary generic type arguments:

```java
Class<String> textType = String.class;       // Hợp lệ
Class<String[]> arrayType = String[].class; // Hợp lệ
Class<?> listType = java.util.List.class;    // Chỉ biết đây là List

// Không có cú pháp Java tương ứng:
// Class<List<String>> typedList = List<String>.class;
```

`List<String>.class` does not exist because `String` type arguments do not form a separate class at runtime. `List.class` represents only the `List` interface itself:

```java
Object unknown = java.util.List.of(1, 2, 3);

System.out.println(java.util.List.class.isInstance(unknown)); // true
// Kết quả true không có nghĩa unknown là List<String>.
```

That means:

- You can confirm an object belongs to `List`, `Set`, `Map`, or a specific array type like `String[]`.
- You **cannot** merely pass `List.class` and safely claim elements are `String` or map values are `Integer`.
- A cast such as `(List<String>) unknown` may emit an *unchecked* warning. At runtime, the object being a `List` does not verify all its elements.

### 9.1. Checking Each Element When `List<T>` Is Needed

An API can accept `Class<T>` for the **element** and check each item in turn:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class TypedListCopyDemo {
    static <T> List<T> checkedCopy(Object source, Class<T> elementType) {
        Objects.requireNonNull(elementType, "elementType");

        if (!(source instanceof List<?>)) {
            throw new IllegalArgumentException("Expected List");
        }

        List<?> raw = (List<?>) source;
        List<T> result = new ArrayList<>(raw.size());
        for (Object element : raw) {
            if (!elementType.isInstance(element)) {
                throw new IllegalArgumentException(
                        "Invalid element: " + element);
            }
            result.add(elementType.cast(element));
        }
        return result;
    }

    public static void main(String[] args) {
        Object input = List.of("A", "B");
        List<String> names = checkedCopy(input, String.class);
        System.out.println(names); // [A, B]

        // checkedCopy(List.of("A", 10), String.class);
        // Lỗi khi gặp phần tử Integer.
    }
}
```

The example establishes a **no-null** contract because `isInstance(null)` returns `false`. When the method returns a new element-checked list, it cannot be indirectly altered by someone later mutating the source collection. However, the **element objects** themselves remain the original references; if they have mutable state, this is not yet a deep copy of each object.

### 9.2. What About Nested Parameterized Types?

For `Map<String, List<Integer>>`, multi-layer checking is needed: the outer object must be a `Map<?, ?>`, each key must be a `String`, each value must be a `List<?>`, and each list element must be an `Integer`. Tokens `String.class` and `Integer.class` can help check components, yet `Map.class` alone is insufficient.

If a system must represent complex generic structures like `List<Map<String, Integer>>` as a type-describing object, models based on `java.lang.reflect.Type`, `ParameterizedType`, or library-provided type references/tokens can be used. **Merely holding a `Type` does not automatically make the JVM verify data**; a conversion or validation mechanism following that structure is still required.

### 9.3. Reflection Can Read Generic Declarations

```java
import java.lang.reflect.Type;
import java.util.List;

public class GenericMetadataDemo {
    static final class Holder {
        List<String> names;
    }

    public static void main(String[] args) throws NoSuchFieldException {
        Type declaredType =
                Holder.class.getDeclaredField("names").getGenericType();
        System.out.println(declaredType.getTypeName());
        // java.util.List<java.lang.String>
    }
}
```

The type information here comes from the **field declaration**, which can be stored in class file metadata. It does not mean an instance `new ArrayList<String>()` carries a `String` type argument directly checkable with `List.class` at runtime.

## 10. Handling `null`, Subtypes, and Untrusted Data

A good generic API clearly documents what happens when input is `null` or belongs to a subclass.

| Scenario | Observable Behavior | Design Decision |
| --- | --- | --- |
| `String.class.isInstance(null)` | `false` | For *filter* methods, usually skip null |
| `String.class.cast(null)` | Returns `null` | For *required* methods, check and throw if null is invalid |
| `Number.class.isInstance(Integer.valueOf(5))` | `true` | Allow subtypes if the contract accepts any `Number` |
| `Integer.class.isInstance(Long.valueOf(5))` | `false` | Does not automatically convert numeric types |
| `List.class.isInstance(List.of(1))` | `true` | Confirms only that the structure itself is a `List` |
| `String[].class.isInstance(new String[0])` | `true` | Arrays have a concrete runtime element type |

**Do not confuse type checking with validation:** `String.class.cast(value)` only checks that it is a `String`; it does not prove the string is a valid email, non-empty, or within allowed length. `Integer.class.cast(value)` likewise does not prove the number falls in a valid range. Type checking is one step of data validation, not a substitute for business contracts.

If inputs pass through raw types, unchecked casts, or APIs with incomplete contracts, **heap pollution** can occur: a value gets used under a generic type inconsistent with the actual data. `Class<T>` is a good tool for checking individual objects at API boundaries, yet it does not make every parameterized collection automatically checked by the JVM.

## 11. When Should and Shouldn't `Class<T>` Be Passed?

| Need | Use `Class<T>`? | Reason |
| --- | --- | --- |
| Reading an `Object` and requiring it to be `String`, `Integer`, etc. | **Yes** | `Class.cast` can be used safely at runtime |
| Filtering `Collection<?>` by element class | **Yes** | `Class.isInstance` checks each element |
| Retrieving a value registered by class | **Yes** | `Map<Class<?>, Object>` paired with generic API works well |
| Checking if a dynamically loaded class implements an interface | **Yes** | `asSubclass` or `isAssignableFrom` |
| Verifying all elements in `List<String>` using only `List.class` | **Insufficient** | Type erasure does not keep type arguments in the token |
| Validating an entire `Map<String, List<Integer>>` tree | **Insufficient with one token** | Needs layer-by-layer validation or type structure + validator |
| Converting strings to dates, numbers, or domain objects | **Not done automatically** | `Class.cast` is not a parser/converter |
| Checking domain conditions like positive age or ID format | **Not done automatically** | Needs dedicated validation |

**Avoid these misleading patterns:**

- `static <T> T get(Object value)` then casting to `T` without type information or a guaranteeing contract.
- Taking `Class<?>` yet doing an unchecked cast to `T` at the end of the method; when possible, pass `Class<T>` to preserve the link to the result type.
- Writing `Class<List<String>>` as if Java provided `List<String>.class`.
- Ignoring `null` or assuming `cast` always rejects `null`.
- Using `Class.newInstance()` in new code; choose proper instantiation via constructors or factories, using reflection only when truly needed.
- Scattering `@SuppressWarnings("unchecked")` in many places instead of validating data at a clear boundary.

## 12. Practice Exercises

### Exercise 1 — Writing `requireType`

Write the method:

```java
static <T> T requireType(Object input, Class<T> expectedType)
```

Requirements: check `expectedType` is non-null; disallow `input == null`; if the type is wrong, throw `IllegalArgumentException` including the required type name; if valid, return `T`. Test with `"Java"` / `String.class` and `42` / `String.class`.

**Suggested hint:**

```java
static <T> T requireType(Object input, Class<T> expectedType) {
    java.util.Objects.requireNonNull(expectedType, "expectedType");
    if (!expectedType.isInstance(input)) {
        throw new IllegalArgumentException(
                "Expected " + expectedType.getTypeName());
    }
    return expectedType.cast(input);
}
```

### Exercise 2 — Reading from a Map by Type

Given `Map<String, Object>` containing `"count" -> Integer.valueOf(3)` and `"enabled" -> Boolean.TRUE`. Write `<T> T readRequired(Map<String, ?> map, String key, Class<T> type)`. Explain why `readRequired(map, "count", String.class)` must fail at runtime instead of converting 3 to string `"3"`.

**Hint:** `Class.cast` only checks class compatibility; it does not convert values between classes.

### Exercise 3 — Using `asSubclass`

Write a method accepting `Class<?> candidate` and returning `Class<? extends Runnable>` when that class is a `Runnable`. If incompatible, allow `ClassCastException` to occur. Why cannot `Class<Runnable>` be returned directly for all implementing classes?

**Suggested solution:**

```java
static Class<? extends Runnable> requireRunnable(Class<?> candidate) {
    return candidate.asSubclass(Runnable.class);
}
```

`Class<SpecificRunnable>` is not a `Class<Runnable>` because `Class<T>` is invariant; wildcard `? extends Runnable` represents different subclasses.

### Exercise 4 — Limitation of `List.class`

Given `Object input = List.of(1, 2, 3);`. Why does `List.class.isInstance(input)` return `true` yet fail to prove the data is `List<String>`? Write a method checking each element before copying to `List<String>`.

**Hint:** Use `instanceof List<?>` to check the outer structure, then iterate elements using `String.class.isInstance(element)` and `String.class.cast(element)`.

### Exercise 5 — Registry with Multiple Values of the Same Class

The registry in Section 7 stores only one value per `Class<?>`. Propose a key type carrying both a name and a token, such as a `Key<T>` class containing `String name` and `Class<T> type`. Describe what checks are needed in `put` and `get` to preserve type safety if the backing map stores `Object`.

**Hint:** Check and store the relationship among identifier, type token, and value on write; on read, use `key.type().cast(value)`. Whether two keys with the same name but different tokens count as distinct keys or a conflict must be clearly defined.

### Exercise 6 — When Type Checking Is Not Enough

Suppose a property is `Integer.class` while order quantity must be greater than 0. Separate the two steps: checking that the value is `Integer` using `Class<T>`, then checking positivity via business validation. Explain why these two concepts should not be conflated into a single `Class.cast` call.

## 13. Generic API Design Checklist with Type Tokens

- [ ] I distinguish compile-time `T` from runtime `Class<T>`.
- [ ] I choose `isInstance` to test a value, `cast` to return type `T`, and `isAssignableFrom` to compare two classes.
- [ ] I understand `Class.cast(null)` returns null, while `Class.isInstance(null)` returns false.
- [ ] I explicitly specify how the API handles missing keys, null, mismatched types, and subtypes.
- [ ] I use `Class<? extends T>` when accepting implementations/subclasses of a base type, and `asSubclass` to check dynamically loaded classes.
- [ ] I do not use a `List.class` token to claim elements are `String`.
- [ ] I separate type checking from parsing, conversion, and business validation.
- [ ] I avoid raw types and unchecked casts at API boundaries; when handling nested data, I validate layer by layer.
- [ ] I know when `Type` / `ParameterizedType` or a type reference mechanism is needed for complex generic structures.

## References

- [Java SE API — `Class<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): `isInstance`, `cast`, `asSubclass`, `isAssignableFrom`, and other reflection APIs.
- [Java Language Specification — §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): type erasure mechanism in Java.
- [Java Language Specification — §4.7 Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7): types with sufficient runtime information for checking.
- [Java SE API — `java.lang.reflect.Type`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html): representing types in reflection.
- [Java SE API — `ParameterizedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html): representing parameterized types in declaration metadata.
- [Dev.java — Generics](https://dev.java/learn/generics/): generic fundamentals and practical limits in modern Java.

> **Takeaway:** `Class<T>` enables a generic method to **carry class information needed for runtime checks**. It is especially helpful for `Object` data, typed lookup APIs, registries, and plugin systems. However, type erasure still applies: confirming `List<String>` or nested generic structures requires checking their respective elements and data layers.
