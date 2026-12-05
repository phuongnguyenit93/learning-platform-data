# Designing Typesafe Heterogeneous Containers with Class<T>

When an application needs to store multiple objects of **different types**, we sometimes want to retrieve them by the data type itself rather than by a string key. For instance, a container holds a configuration object, a counter, and a display name: callers only need to request `Configuration.class`, `Integer.class`, or `String.class` to get back a value with the matching type.

In Java, such an API can be built using **`Class<T>` as a type key** (*type token*) and generic methods. The technique is commonly called a **typesafe heterogeneous container** — a multi-type container where the relationship between key type and value type is checked upon use. This is a practical application of generics and reflection introduced in Java 5, still useful in modern Java for registries, contexts, simple dependency lookup, and data stores keyed by object type.

This lesson belongs to the **Designing Generic APIs** section: the goal is to understand the type contract, how to implement a runtime-checkable container, the limits of `Class<T>`, and how to choose an appropriate design. Main examples use Java 5 syntax; newer syntax is noted separately where needed.

## 1. The Problem: A Container Holding Multiple Types

Suppose an application has three values:

```java
String displayName = "Cua hang A";
Integer retryCount = Integer.valueOf(3);
Configuration configuration = new Configuration("production");
```

`Configuration` here is simply a hypothetical application class representing a configuration object. To gather these values into one shared store, we might start with `Map<String, Object>`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> data = new HashMap<String, Object>();
data.put("displayName", "Cua hang A");
data.put("retryCount", Integer.valueOf(3));

String name = (String) data.get("displayName");
```

This design is flexible yet has a drawback: **string keys carry no type relationship**. The compiler cannot catch a mismatched read:

```java
// Biên dịch được, nhưng ném ClassCastException khi chạy:
// Integer count = (Integer) data.get("displayName");
```

If the use case is truly **one registered value per type**, we can use `Class<T>` objects as keys:

```java
registry.put(String.class, "Cua hang A");
registry.put(Integer.class, Integer.valueOf(3));

String name = registry.get(String.class);
Integer count = registry.get(Integer.class);
```

The two `get` calls have **different return types** because the `Class<T>` parameter determines `T`. The code assumes a `TypeRegistry` class that will be implemented in full in a later section.

## 2. `Class<T>` Is a Key Carrying Type Information

Each `Class` object represents a class, interface, array, or primitive type at runtime. For ordinary reference classes, `String.class` has static type `Class<String>`, while `Integer.class` has static type `Class<Integer>`.

```java
Class<String> stringType = String.class;
Class<Integer> integerType = Integer.class;
Class<?> someType = Number.class;
```

In `Class<T>`, `T` connects **the type described by the key** with **the value type accepted or returned by the API**. `Class<?>` fits when you only need to hold an arbitrary `Class` object without knowing its specific type immediately.

`Class<T>` also provides useful runtime checks:

| API | Meaning | Example |
| --- | --- | --- |
| `type.isInstance(value)` | Tests whether the object is an instance of the described type | `String.class.isInstance("A")` is `true` |
| `type.cast(value)` | Checks and returns the value as type `T`; throws `ClassCastException` on mismatch | `String.class.cast("A")` returns `String` |
| `type.isAssignableFrom(other)` | Checks assignability according to runtime class/interface relationships | `Number.class.isAssignableFrom(Integer.class)` is `true` |

`Class.cast(null)` returns `null`. `Class.isInstance(null)` returns `false`. Therefore, **the container API itself must decide whether `null` is accepted**.

## 3. Why Is the Internal Map Typed `Map<Class<?>, Object>`?

An ordinary `Map<K, V>` fixes **one shared value type `V`** for all keys. However, in a type-keyed container, each key corresponds to a different value type:

| Key | Corresponding Value Type |
| --- | --- |
| `String.class` | `String` |
| `Integer.class` | `Integer` |
| `Configuration.class` | `Configuration` |

Java cannot directly express the rule "for each key `Class<T>`, that key's value is always `T`" within the `V` type parameter of `Map<K, V>`. Thus, **the internal implementation** can use:

```java
private final Map<Class<?>, Object> values =
        new HashMap<Class<?>, Object>();
```

This container does not enforce the key–value relationship at the `Map` level on its own. Type safety comes from **the enclosing class**: keep the map `private`, expose only generic methods with consistent checking, and prevent callers from mutating the map directly.

The key signatures are:

```java
public <T> void put(Class<T> type, T value);
public <T> T get(Class<T> type);
```

In `put`, the same parameter `T` appears in `Class<T>` and `T value`: the value type must be compatible with the type passed as key. In `get`, `T` appears in `Class<T>` and the return type `T`: the key's type governs the static type of the result.

A signature like `Object get(Class<?> type)` would forfeit this benefit because callers would have to cast. Conversely, writing `<T> T get(Class<T> type)` lets the compiler tightly bind input and output in every call.

## 4. Implementing a Type-Safe `TypeRegistry`

Here is a complete implementation for **one value per `Class` key**:

```java
import java.util.HashMap;
import java.util.Map;

public final class TypeRegistry {
    private final Map<Class<?>, Object> values =
            new HashMap<Class<?>, Object>();

    public <T> void put(Class<T> type, T value) {
        checkType(type);
        if (value == null) {
            throw new NullPointerException("value");
        }

        // Kiểm tra runtime trước khi ghi vào vùng lưu trữ.
        values.put(type, type.cast(value));
    }

    public <T> T get(Class<T> type) {
        checkType(type);
        return type.cast(values.get(type));
    }

    public boolean contains(Class<?> type) {
        checkType(type);
        return values.containsKey(type);
    }

    public <T> T remove(Class<T> type) {
        checkType(type);
        return type.cast(values.remove(type));
    }

    private static void checkType(Class<?> type) {
        if (type == null) {
            throw new NullPointerException("type");
        }
    }
}
```

The design has clear conventions:

1. **Keys must not be `null`**: `put`, `get`, `contains`, and `remove` all validate before use.
2. **Registered values must not be `null`**: `put` rejects `null`; consequently `get(type) == null` means no value is present for that key barring tampering outside the API.
3. **At most one value per `Class`**: calling `put` again with the same key replaces the previous value.
4. **The map is not exposed**: users cannot directly associate an arbitrary `Object` with `String.class` through a `Map` reference.
5. **Checks at API boundaries**: `Class.cast` is used on both store and retrieval to improve detection of type mismatches if a caller deliberately bypasses generic checks.

There is no need for `@SuppressWarnings("unchecked")` or writing `(T)` casts in these methods.

### 4.1. Using Multiple Data Types in One Registry

```java
TypeRegistry registry = new TypeRegistry();

registry.put(String.class, "Cua hang A");
registry.put(Integer.class, Integer.valueOf(3));
registry.put(Boolean.class, Boolean.TRUE);

String name = registry.get(String.class);
Integer retries = registry.get(Integer.class);
Boolean enabled = registry.get(Boolean.class);

System.out.println(name);    // Cua hang A
System.out.println(retries); // 3
System.out.println(enabled); // true
```

Each `get` call has its return type inferred from the `Class<T>` key. When needing a single concrete value, callers do not have to check or cast manually.

### 4.2. The Compiler Prevents Storing the Wrong Type

```java
TypeRegistry registry = new TypeRegistry();

registry.put(Integer.class, Integer.valueOf(8)); // Hợp lệ

// Không biên dịch: String không phải Integer.
// registry.put(Integer.class, "eight");

// Không biên dịch: không thể nhận Integer từ khóa String.class.
// Integer invalid = registry.get(String.class);
```

Checking happens at compile time because type `T` in both positions of the signature must be consistent.

## 5. Why Still Call `type.cast(value)` When Storing?

With properly used generic code, `put(Class<T>, T)` already provides compile-time type safety. However, Java still permits **raw types**, unchecked casts, and separately compiled code. Those can break generic assumptions.

The following example only illustrates the bug to guard against:

```java
TypeRegistry registry = new TypeRegistry();
Class rawType = Integer.class; // Raw type: nên tránh.

// Có cảnh báo unchecked tại lời gọi; type.cast sẽ ném
// ClassCastException thay vì đưa String vào khóa Integer.class.
// registry.put(rawType, "sai kieu");
```

If the implementation simply wrote `values.put(type, value)`, a wrongly typed argument arriving via a raw type could be stored into the `Map`; valid readers later would fail. Checking `type.cast(value)` **before inserting into the map** rejects incompatible values right at the write boundary.

`Class.cast` uses actual runtime class information and cannot recover erased generic arguments. It only guarantees the value is an instance of the class or interface used as the key (or a corresponding subclass/implementing type).

## 6. Retrieving Data by **Exact Type Key**, Not Automatic Supertype Lookup

A registry backed by `Map<Class<?>, Object>` performs **lookup by exact `Class` object key**:

```java
TypeRegistry registry = new TypeRegistry();
registry.put(Integer.class, Integer.valueOf(12));

Integer i = registry.get(Integer.class); // 12
Number n = registry.get(Number.class);   // null: chưa đăng ký Number.class
```

`Integer` is a subclass of `Number`, yet `Integer.class` and `Number.class` are **two distinct keys**. `Map.get(Number.class)` does not automatically look up values registered under `Integer.class`.

If a caller wants to register a value as a `Number`, they can explicitly choose the `Number.class` key:

```java
registry.put(Number.class, Integer.valueOf(24));
Number asNumber = registry.get(Number.class); // 24

Integer original = registry.get(Integer.class); // Vẫn là 12
```

This does not conflict with `Class.cast`: `Number.class.cast(Integer.valueOf(24))` is valid, because an `Integer` is a `Number`.

If a product requires **superclass/interface lookup** (*assignable lookup*), design a dedicated algorithm using `isAssignableFrom`, defining precedence when multiple candidates exist and handling ambiguity. Do not silently mix exact-key lookup with inheritance-based lookup: the two contracts produce different outcomes.

## 7. Important Limitation: `Class<T>` Does Not Fully Represent Nested Generic Types

In Java 5, type arguments of most generic types undergo **type erasure** at runtime. For instance, `List<String>` and `List<Integer>` share the exact same runtime class `ArrayList` when instantiated via `new ArrayList<...>()`.

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List<Integer> scores = new ArrayList<Integer>();

System.out.println(names.getClass() == scores.getClass()); // true
```

`List.class` is the key for the raw type `List`; there is no `List<String>.class` syntax:

```java
Class<?> listType = List.class; // Hợp lệ

// Không biên dịch:
// Class<List<String>> typedList = List<String>.class;
```

Therefore, `Class.cast` can confirm an object is a `List`, yet **cannot verify whether every element inside has type `String` or `Integer`**. In a registry keyed by `Class<T>`, `List.class` is also just **a single key**: it cannot independently distinguish a "list of strings" from a "list of integers" by type argument.

If you need to store multiple values sharing the same runtime class yet differing in generic type, consider a **key with separate identity and type parameter** (`Key<T>`), or use a richer type representation paired with an appropriate data validation mechanism. Do not force `Class<T>` to do work beyond what it can express.

### 7.1. Distinguishing `Class<?>` and `Class<T>`

`Class<?>` fits **storage holding multiple keys of different classes**, such as `Map<Class<?>, Object>`. `Class<T>` fits **method signatures** when binding input and output types:

```java
public <T> T get(Class<T> type) {
    return type.cast(values.get(type));
}
```

Replacing it with `Object get(Class<?> type)` loses static type information for callers and forces casting:

```java
// Chữ ký kém hữu ích cho use case này:
// public Object get(Class<?> type);
```

These two roles complement each other: **wildcard in internal storage**, **named type parameter at the API boundary**.

## 8. Design Choices That Need Explicit Decisions

### 8.1. One or Multiple Values per Type?

The `TypeRegistry` example holds **one value per `Class`**. That suits registering a single configuration instance, service, or context object per type. However, a system with multiple distinct `String`s (username, session ID, address, etc.) should not try to distinguish them using the same `String.class` key.

When multiple values of the same type are needed, use an identity-distinguishing key (such as a `Key<T>` with a name/ID), or a clearer structure like a context object with specifically defined fields. If multiple elements **of the same kind** are needed, an ordinary `List<T>` may fit better.

### 8.2. Absence and `null`

The implementation in this lesson rejects `null` on `put`. Therefore `get(type) == null` means there is no registration; `contains(type)` indicates existence more explicitly when needed.

If business rules allow storing `null`, clearly design how to distinguish "key absent" from "key present with `null` value", such as using `containsKey` or a dedicated result type. You cannot rely on `Class.cast` to resolve absence: `type.cast(null)` also returns `null`.

### 8.3. Mutability and Data Lifecycle

Currently `put` overwrites values on key collision; `remove` deletes values; `get` returns **the same reference** stored internally. If a stored object can mutate its state, callers receiving it can still alter its contents. Type safety is **not synonymous** with immutability or data isolation.

Applications should define rules for overwriting, modification rights on stored objects, and when data is released. In long-lived registries, objects remain referenced until replaced/removed or until the registry itself is no longer retained.

### 8.4. Safety Under Multi-Threaded Access

`HashMap` is **not safe** for concurrent reading and writing across threads without coordination. If a registry is shared mutable state across threads, proper synchronization is needed; one option in Java since Java 5 is `ConcurrentHashMap<Class<?>, Object>`.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

private final ConcurrentMap<Class<?>, Object> values =
        new ConcurrentHashMap<Class<?>, Object>();
```

This illustrates **replacing the internal field type** when concurrent access is required. Individual `get`, `put`, and `remove` calls inherit the concurrency guarantees of `ConcurrentHashMap`; compound sequences like "create and store if absent" require additional design for atomicity. Do not assume switching from `HashMap` is sufficient for every business invariant.

### 8.5. Primitive Types and Class Loaders

When storing integers, use `Integer.class` and `Integer` objects—do not use `int.class` as the key for an `Integer` object. `int.class` is a `Class` object representing the **primitive type**; there is no object instance of type `int` for `Class.cast` to check as with wrapper classes.

A `Class` object is also tied to **the class loaded by a specific class loader**. Two classes with the same fully qualified name loaded by different class loaders produce **two distinct `Class` keys**. In applications with plugins or dynamic class loading, this difference can directly affect lookup results.

## 9. Complete Java 5 Program

Place the following code into `TypeRegistryDemo.java` to run a self-contained example. The `TypeRegistry` class is nested inside so the entire program lives in one file. All APIs and syntax used are available in Java 5.

```java
import java.util.HashMap;
import java.util.Map;

public class TypeRegistryDemo {
    public static final class TypeRegistry {
        private final Map<Class<?>, Object> values =
                new HashMap<Class<?>, Object>();

        public <T> void put(Class<T> type, T value) {
            if (type == null || value == null) {
                throw new NullPointerException("type/value");
            }
            values.put(type, type.cast(value));
        }

        public <T> T get(Class<T> type) {
            requireType(type);
            return type.cast(values.get(type));
        }

        public boolean contains(Class<?> type) {
            requireType(type);
            return values.containsKey(type);
        }

        public <T> T remove(Class<T> type) {
            requireType(type);
            return type.cast(values.remove(type));
        }

        private static void requireType(Class<?> type) {
            if (type == null) {
                throw new NullPointerException("type");
            }
        }
    }

    public static final class Configuration {
        private final String environment;

        public Configuration(String environment) {
            this.environment = environment;
        }

        public String getEnvironment() {
            return environment;
        }
    }

    public static void main(String[] args) {
        TypeRegistry registry = new TypeRegistry();

        registry.put(String.class, "Ung dung A");
        registry.put(Integer.class, Integer.valueOf(3));
        registry.put(Configuration.class,
                new Configuration("production"));

        String title = registry.get(String.class);
        Integer retries = registry.get(Integer.class);
        Configuration config = registry.get(Configuration.class);

        System.out.println(title);                   // Ung dung A
        System.out.println(retries);                 // 3
        System.out.println(config.getEnvironment()); // production
        System.out.println(registry.contains(Long.class)); // false

        // Khóa Number.class độc lập với khóa Integer.class.
        registry.put(Number.class, Integer.valueOf(8));
        Number number = registry.get(Number.class);
        System.out.println(number);                  // 8
        System.out.println(registry.get(Integer.class));   // 3

        registry.remove(String.class);
        System.out.println(registry.get(String.class) == null); // true

        // Không biên dịch nếu bỏ dấu //:
        // registry.put(Integer.class, "khong phai so");
        // Integer invalid = registry.get(String.class);
    }
}
```

The output illustrates two points: callers use the exact return type without casting, and classes in an inheritance hierarchy still have **independent keys** unless the programmer explicitly registers them under a supertype as well.

## 10. Comparison with Other API Options

| Need | Suitable Design | Reason |
| --- | --- | --- |
| Register at most one value per class/interface | `TypeRegistry` with `Class<T>` | Type key determines value type on retrieval |
| Multiple values of the same type needing distinct names/IDs | `Key<T>` with identity or domain structure | `Class<T>` alone cannot distinguish roles of the same type |
| All elements belong to one type | `List<T>` or `Map<K, T>` | No heterogeneous container needed |
| Validate `List<String>` data from an external source | Check each element and create a clearly typed copy | `Class<List<String>>` has no corresponding class literal |
| Registry shared across multiple threads | Generic API with synchronization/concurrent map | Type safety and thread safety are independent requirements |

A good API should use a type-keyed registry only when **the object's type is genuinely the lookup identity**. If the domain naturally has explicit fields such as `orderId`, `customerName`, and `amount`, a data class with concrete properties usually helps readers understand the contract better and makes domain validation easier.

## 11. Common Design Mistakes

**Using `Object get(Class<?> type)` and casting everywhere:** This fails to express the link between input `Class<T>` and output `T`. Let a generic method preserve that relationship directly in the signature.

**Exposing `Map<Class<?>, Object>` for external modification:** Callers can store a `String` under `Integer.class` without the compiler catching it. Keep the map `private` and go through a checked API.

**Only casting `(T) value` in a generic method:** Because of *type erasure*, casting to `T` may fail to verify the concrete class at write time. `type.cast(value)` checks using the supplied `Class` object.

**Assuming `get(Number.class)` retrieves the entry for `Integer.class`:** These are two different keys. Supertype lookup requires an explicit policy, especially when multiple subclasses match.

**Using `List.class` to distinguish `List<String>` and `List<Integer>`:** Generic arguments are not retained by `Class` for checking; both share the `List.class` key.

**Equating type safety with thread safety or immutability:** A registry can return the right class while still suffering unsafe concurrent updates or having internal objects mutated from elsewhere.

## 12. Practice Exercises

1. Rewrite `TypeRegistry` with a method `<T> T getOrDefault(Class<T> type, T fallback)`. Retain runtime type checking on `fallback` against the passed key, and return the fallback only when no entry is registered.
2. Add `<T> boolean has(Class<T> type)` and analyze why this method does not necessarily need type parameter `T` in its signature if it only checks key existence.
3. Register `Integer.class` and `Number.class` with two different values; predict the result of each `get` call. Then replace the value for `Integer.class` and verify that `Number.class` remains unchanged.
4. Explain why `registry.put(List.class, ...)` cannot verify that elements are `String`. Propose a way to store two lists with distinct roles without unchecked casts.
5. If multiple threads call `put`/`get` concurrently, replace the internal map with `ConcurrentHashMap` and identify which scenarios still require atomic operations at the business level.

**Takeaway:** `Class<T>` helps express **the relationship between a type key and its value** in method signatures. The internal storage is typically `Map<Class<?>, Object>`, while type safety is guaranteed by **encapsulation, generic methods, and `Class.cast` checks at API boundaries**. This design suits one value per class/interface; if distinguishing multiple roles of the same class, nested generic types, or inheritance-based lookup is required, extend the contract and key model explicitly.
