# Preserving Type Safety at Reflection Boundaries

**Reflection** allows a Java program to inspect classes, fields, methods, and constructors at runtime, then read or invoke them dynamically. Meanwhile, **generics** enable the compiler to verify type relationships between parameters and return values. Both mechanisms coexist in modern Java yet operate at different times: reflection often hands us `Object`, `Class<?>`, or `Type`; application code instead wants concrete types like `String`, `List<Integer>`, or `Repository<Customer>`.

**Preserving type safety at reflection boundaries** means turning dynamic data and type information into an explicit contract, **checking before using**, and confining unverifiable casts. This is an essential skill when writing plugin loaders, data mappers, dependency injection libraries, configuration processors, serialization systems, or metadata-driven generic APIs.

This lesson focuses on foundations available since Java 5 such as generics, `Class<T>`, `Class.cast`, `Class.isInstance`, and generic metadata in reflection. Differences in modern Java environments—especially module-based access control—are also explained in context.

## 1. Where Is the Reflection Boundary?

Look at a method with a clear return type:

```java
public final class Account {
    public String getCode() {
        return "A-101";
    }
}

Account account = new Account();
String direct = account.getCode(); // Trình biên dịch biết kết quả là String.
```

If invoking the same method through reflection:

```java
import java.lang.reflect.Method;

Method getter = Account.class.getMethod("getCode");
Object reflected = getter.invoke(account);
// String code = reflected; // Lỗi biên dịch: Object không tự thành String.
```

`Method.invoke(...)` has a static return type of `Object`. Reflection does not automatically create a generic call like `Method<String>`. The compiler cannot safely deduce that a method name string `"getCode"` will always return `String`.

We can cast:

```java
String code = (String) reflected;
```

However, this cast relies on a runtime assumption. If configuration causes us to invoke a method returning `Integer`, the program can throw `ClassCastException`. For parameterized types like `List<String>`, the problem runs deeper: casting to `List<String>` **cannot verify** the type of each element due to type erasure.

The design goal is to **place checking and conversion in one well-defined spot**, then return a cleanly typed value to the rest of the application.

## 2. Three Layers of Type Information to Distinguish

| Information Layer | Example | What Does It Guarantee? |
| --- | --- | --- |
| **Static source-code type** | `List<String>` | The compiler constrains reads/writes through properly declared references. |
| **Runtime object type** | `ArrayList.class`, `String.class` | Checkable via `instanceof`, `Class.isInstance`, or `Class.cast` for reifiable types. |
| **Declared type metadata** | `Field.getGenericType()` returning descriptor `List<String>` | Reveals the declared generic signature of a field/method, yet does not validate all objects inside a collection at runtime. |

Generics in Java primarily use **type erasure**: many type arguments such as `String` and `Integer` are not retained in an `ArrayList` object's runtime type. Thus:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List<Integer> numbers = new ArrayList<Integer>();

System.out.println(names.getClass() == numbers.getClass()); // true
```

Both objects have the same runtime class `ArrayList`. Generic metadata of the **declaration** can still be stored in the class file and read via reflection, yet that metadata does not turn the `ArrayList` object into a distinct `ArrayList<String>` at runtime.

Consequences for API design:

- `Object` guarantees only that the value can be handled as an object; further checks are required before treating it as `String`.
- `Class<T>` expresses a concrete runtime type, yet does not fully describe `List<String>`.
- `Type` and `ParameterizedType` express richer generic signatures, yet **merely reading metadata does not replace checking actual values**.

## 3. Using `Class<T>` as a Type Contract at the Boundary

A fundamental way to connect runtime types with generics is the **type token** `Class<T>`: callers pass both the desired type and the data, and the method uses the token to check.

```java
public final class CheckedValues {
    private CheckedValues() {
    }

    public static <T> T requireType(Object raw, Class<T> expected) {
        if (raw == null) {
            throw new IllegalArgumentException("Giá trị không được null");
        }
        return expected.cast(raw);
    }
}

Object incoming = "Java";
String value = CheckedValues.requireType(incoming, String.class);
// Integer wrong = CheckedValues.requireType(incoming, Integer.class);
// Lệnh trên ném ClassCastException khi chạy.
```

Here `<T>` links two positions in the API: `Class<T> expected` and the return value `T`. Callers do not need to write a cast from `Object` to `String`. `expected.cast(raw)` performs the runtime type check before returning the value.

### 3.1. How Do `isInstance` and `cast` Differ?

```java
Object raw = Integer.valueOf(42);

boolean number = Number.class.isInstance(raw); // true
Number checked = Number.class.cast(raw);        // Nhận Number.

boolean text = String.class.isInstance(raw);   // false
// String invalid = String.class.cast(raw);     // ClassCastException
```

| Method | Return Value | Usage |
| --- | --- | --- |
| `Class<T>.isInstance(Object)` | `boolean` | Asks whether an object is compatible with the runtime type. |
| `Class<T>.cast(Object)` | `T` or throws `ClassCastException` | Checks and returns the result with static type `T`. |
| `Class<T>.isAssignableFrom(Class<?>)` | `boolean` | Checks assignability between **two runtime classes**. |
| `Class<T>.asSubclass(Class<U>)` | `Class<? extends U>` or throws `ClassCastException` | Confirms a dynamic class belongs to the desired type hierarchy. |

Two rules regarding `null` must be clear: `type.isInstance(null)` returns `false`, whereas `type.cast(null)` returns `null`. If an API disallows missing data, check `null` explicitly as in `requireType` above; `cast` itself **does not forbid `null`**.

In addition, `Class<T>` is best suited for runtime-checkable reference types like `String.class` and `Integer.class`. Avoid using primitive tokens like `int.class` while assuming `cast` will auto-unbox an `Integer`; define a clear wrapper/primitive contract at the reflection boundary.

## 4. Wrapping `Method.invoke` with a Checked Generic Method

When code calls reflection repeatedly, provide an API that expresses the result type:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public final class ReflectiveCalls {
    private ReflectiveCalls() {
    }

    public static <R> R invokePublicNoArg(
            Object target, String methodName, Class<R> expectedType)
            throws NoSuchMethodException,
                   IllegalAccessException,
                   InvocationTargetException {

        if (target == null || methodName == null || expectedType == null) {
            throw new IllegalArgumentException("Đối số không được null");
        }

        Method method = target.getClass().getMethod(methodName);
        Object rawResult = method.invoke(target);
        return expectedType.cast(rawResult);
    }
}
```

Usage:

```java
Account account = new Account();

String code = ReflectiveCalls.invokePublicNoArg(
        account, "getCode", String.class);

System.out.println(code); // A-101
```

At the boundary, `Method.invoke` still returns `Object`. `ReflectiveCalls` checks and narrows to type `R` based on the caller-supplied `Class<R>`. If the reflected method actually returns an incompatible type, `Class.cast` throws `ClassCastException` right at the boundary.

Limitations that must be stated in the API contract:

1. `getMethod(name)` looks up a **public**, no-argument method (because no parameter type list is supplied). A missing method causes `NoSuchMethodException`.
2. `invoke` can throw `IllegalAccessException` or `InvocationTargetException` if inaccessible or if the invoked method throws an exception; do not turn every exception into `ClassCastException`.
3. If the reflected method returns `void`, `invoke` returns `null`. Similarly, a method returning a reference value may return `null`. `expectedType.cast` does not automatically reject that result.
4. If the method returns a primitive type such as `int`, reflection returns a boxed value; then `Integer.class` can be used to verify the result.
5. Checking `Class<R>` applies only to the runtime type **of the outermost result**. For a return value of `List<String>`, using `List.class` does not verify that all elements are `String`.

This example uses `Method`, `Class.cast`, and generic syntax available since Java 5. In real applications, clearly define exception handling, `null` cases, and the set of methods callers are permitted to invoke.

## 5. When the Result Is `List<T>`: Check Element Types Too

Suppose a plugin returns an `Object` that the application expects to be a list of strings:

```java
Object incoming = java.util.Arrays.asList("A", "B");

// Không nên dùng ở ranh giới dữ liệu chưa được kiểm chứng:
// @SuppressWarnings("unchecked")
// List<String> titles = (List<String>) incoming;
```

An unchecked cast `(List<String>) incoming` verifies only at runtime that the outermost value conforms to `List`. It **does not read and check individual elements**. If the actual data is `List<Integer>`, failure may occur later when the program reads an element as `String`.

### 5.1. A Method That Validates and Copies a List

```java
import java.util.ArrayList;
import java.util.List;

public final class ListBoundary {
    private ListBoundary() {
    }

    public static <E> List<E> verifiedCopy(
            Object raw, Class<E> elementType) {

        if (elementType == null) {
            throw new IllegalArgumentException("Thiếu kiểu phần tử");
        }
        if (!(raw instanceof List<?>)) {
            throw new IllegalArgumentException("Dữ liệu phải là List");
        }

        List<?> source = (List<?>) raw;
        List<E> result = new ArrayList<E>(source.size());

        for (Object item : source) {
            if (item == null) {
                throw new IllegalArgumentException("Không nhận phần tử null");
            }
            result.add(elementType.cast(item));
        }
        return result;
    }
}
```

Usage:

```java
Object good = java.util.Arrays.asList("An", "Bình");
List<String> names = ListBoundary.verifiedCopy(good, String.class);
System.out.println(names.get(1)); // Bình

Object bad = java.util.Arrays.asList("An", Integer.valueOf(10));
// ListBoundary.verifiedCopy(bad, String.class);
// ClassCastException ở phần tử Integer ngay trong hàm kiểm tra.
```

This pattern preserves type safety through verifiable steps:

1. Check that the input object is actually a `List<?>`.
2. Read each element as `Object`, then verify it with `Class<E>.cast`.
3. Place verified values into a new `List<E>`.
4. Return the new list with explicit type `E`, without unchecked casts.

In the example, **`null` is forbidden by the API policy**. If business logic permits `null` elements, handle that explicitly; remember `elementType.cast(null)` returns `null` rather than throwing an error.

The copy returned by `verifiedCopy` prevents a reference to the **source list** from inserting mistyped elements after validation. This is a **shallow copy**: element objects themselves can still change if they have mutable state. If data needs complete immutability or faces concurrent access, a separate strategy is needed.

### 5.2. `Collections.checkedList` Checks Types on Write

Since Java 5, the standard library has provided dynamic type-checked wrappers:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<String>();
List<String> checked = Collections.checkedList(backing, String.class);

checked.add("hợp lệ");
System.out.println(checked.get(0)); // hợp lệ
```

`checkedList` guards element insertion or replacement **through the wrapper**, even when legacy code accesses the wrapper via a raw type. This is useful when interoperating with code not yet fully migrated to generics.

However:

- The wrapper **does not re-check existing elements** already in the collection when created. If the source collection already suffered *heap pollution*, the wrapper does not fix that data automatically.
- Changes made directly to the **backing collection**, bypassing the wrapper, are not checked by the wrapper.
- The wrapper does not make the collection immutable and does not replace synchronization.

Therefore, when data enters the application from reflection or untrusted sources, **validating everything and creating a typed copy** is usually the clearer choice. `checkedList` is better suited when **checking subsequent writes** through a collection interface.

## 6. `Class<T>` Does Not Fully Describe Nested Generic Types

We can write `String.class` or `Integer.class`, yet there is no syntax for:

```java
// List<String>.class          // Không hợp lệ
// Map<String, Integer>.class  // Không hợp lệ
```

`List.class` identifies the runtime class/interface of the list, **not** the type argument `String`. Hence the API:

```java
static <T> T parse(Object raw, Class<T> expectedType) {
    return expectedType.cast(raw);
}
```

works for checking a `String` or `Integer`, yet is **insufficient alone** to guarantee `List<String>` or `Map<String, List<Integer>>`.

| Expected Type | Is `Class<T>` Enough for Full Verification? | Suitable Alternative |
| --- | --- | --- |
| `String` | Yes, for non-`null` values | `String.class.cast(raw)` |
| `Integer` | Yes, for non-`null` values | `Integer.class.cast(raw)` |
| `List<String>` | No | Check `List<?>`, then check each `String` element. |
| `Map<String, Integer>` | No | Check `Map<?, ?>`, then check each key and value. |
| `List<List<String>>` | No | Recursively check each layer with an explicit `null` policy. |

For nested collections, validation code must understand the entire data structure. A `Type` or composite type token can **describe** that structure; **checking actual values** still has to be performed by the library or application.

## 7. Reading Generic Metadata with `Type` and `ParameterizedType`

Reflection does not strip all generic information from class files. Generic declarations can often be accessed via `Field.getGenericType()`, `Method.getGenericReturnType()`, or `Method.getGenericParameterTypes()`.

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.ArrayList;
import java.util.List;

public final class GenericMetadataDemo {
    public static final class Settings {
        public List<String> tags = new ArrayList<String>();
    }

    public static void main(String[] args) throws Exception {
        Field field = Settings.class.getField("tags");

        System.out.println(field.getType() == List.class); // true

        Type declared = field.getGenericType();
        if (declared instanceof ParameterizedType) {
            ParameterizedType parameterized = (ParameterizedType) declared;
            Type raw = parameterized.getRawType();
            Type element = parameterized.getActualTypeArguments()[0];

            System.out.println(raw);     // interface java.util.List
            System.out.println(element); // class java.lang.String
        }
    }
}
```

`getType()` yields the runtime type `List.class`, whereas `getGenericType()` describes the **declared** type `List<String>`. This is helpful information for building mappers or validators, yet it does not mean the value in `tags` necessarily holds only strings if another agent wrote unsafe data via reflection or raw types.

### 7.1. A `Type` Value Can Take Multiple Forms

| Form of `Type` | Declaration Example | Meaning |
| --- | --- | --- |
| `Class<?>` | `String` or reifiable array type | A concrete runtime type. |
| `ParameterizedType` | `List<String>` | Parameterized type consisting of raw type and type arguments. |
| `TypeVariable<?>` | `T` in `class Box<T>` | Type variable declared by a class/method. |
| `WildcardType` | `? extends Number` | Wildcard with upper/lower bounds. |
| `GenericArrayType` | `T[]` when `T` is a type variable | Array type with a non-reifiable component. |

Do not cast every `Type` to `Class<?>`:

```java
Type type = field.getGenericType();
// Class<?> cls = (Class<?>) type; // Có thể ném ClassCastException.

if (type instanceof ParameterizedType) {
    // Phân tích raw type và đối số kiểu có cấu trúc.
}
```

When writing metadata-parsing code, check the `Type` form before processing. A generic method's info may contain `TypeVariable`; wildcard metadata may contain different bounds. Not every metadata type reduces to a single `Class<?>`.

### 7.2. Metadata Is Not Proof of Clean Data

Suppose a field is declared as:

```java
class Configuration {
    public List<String> tags = new ArrayList<String>();
}
```

`Field.getGenericType()` can report that `tags` is declared `List<String>`. However, `Field.set(Object target, Object value)` checks the field type at runtime against its represented component class, essentially `List` in this example. A `List<Integer>` is also a runtime `List`, so assigning it via reflection can break the generic contract without being blocked at field assignment.

Therefore, when receiving a value via `Field.get(...)`, safe code must confirm the **shape and contents** of the data (such as with `verifiedCopy`), especially when data may originate from plugins, dynamic mapping, or legacy code.

## 8. Designing a Generic Registry Keyed by `Class<T>`

A practical pattern stores multiple kinds of services/values in one registry while keeping a typed read/write interface:

```java
import java.util.HashMap;
import java.util.Map;

public final class TypedRegistry {
    private final Map<Class<?>, Object> values =
            new HashMap<Class<?>, Object>();

    public <T> void put(Class<T> key, T value) {
        if (key == null) {
            throw new IllegalArgumentException("Key không được null");
        }
        values.put(key, key.cast(value));
    }

    public <T> T get(Class<T> key) {
        if (key == null) {
            throw new IllegalArgumentException("Key không được null");
        }
        return key.cast(values.get(key));
    }
}
```

Usage:

```java
TypedRegistry registry = new TypedRegistry();
registry.put(String.class, "ready");
registry.put(Integer.class, Integer.valueOf(2026));

String status = registry.get(String.class);
Integer year = registry.get(Integer.class);
```

`put` uses `Class<T>` to bind the value type to the key type right at the write point; `get` reuses the token to check the value before returning `T`. This implementation requires no unchecked casts inside the registry class.

Limitation: `Map<Class<?>, Object>` distinguishes keys only by **runtime class**. You cannot use a `List<String>.class` token and a `List<Integer>.class` token to store two values sharing raw type `List`: such class literals do not exist. If keys must carry parameterized types, the API must use a richer type descriptor than `Class<T>` and validate values against that descriptor. The example above also permits storing `null` unless a separate rule is added.

## 9. Dynamic Class Loading: Checking Inheritance Before Instantiation

When a class name comes from configuration, `Class.forName(...)` returns `Class<?>`. Instead of casting directly, use `asSubclass` to verify that a class conforms to the required plugin contract.

Suppose the application has an interface:

```java
public interface Task {
    void run();
}
```

A plugin loader can do the following:

```java
public static Task createTask(String className) throws Exception {
    Class<?> loaded = Class.forName(className);
    Class<? extends Task> taskType = loaded.asSubclass(Task.class);
    return taskType.getDeclaredConstructor().newInstance();
}
```

At the `asSubclass(Task.class)` step, the runtime confirms that the loaded class implements `Task`; otherwise it throws `ClassCastException` before instantiating an object. `Class<? extends Task>` lets subsequent code maintain the type relationship with `Task`.

In practice, the plugin class must have an accessible no-arg constructor, not be abstract, and be permitted within the program's module scope. `getDeclaredConstructor().newInstance()` can throw reflection exceptions; the snippet uses `throws Exception` to focus on type checking. Use more specific exception handling in production APIs.

**Note on modern Java:** since the module system (Java 9+), reflection is subject to stricter access rules; modern JDKs restrict deep access to unopened members. Do not assume `setAccessible(true)` always succeeds. Prefer well-designed public interfaces and appropriate `exports`/`opens` configuration when reflective access is truly needed.

`asSubclass(Task.class)` checks only the runtime relationship with `Task`. If a system has `Handler<T>` and wants to guarantee an object matches `Handler<String>`, checking the raw interface `Handler.class` still **does not prove** the `String` type argument. An additional contract or boundary data validation mechanism is required.

## 10. Complete Example: Reading Reflection Results and Validating a List

The following example uses APIs available since Java 5, combining the rules above into a standalone runnable program. Save the contents as `ReflectionBoundaryDemo.java`.

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class ReflectionBoundaryDemo {
    private ReflectionBoundaryDemo() {
    }

    public static final class Catalog {
        public String title() {
            return "Java 5";
        }

        public List<String> tags() {
            return Arrays.asList("generics", "reflection");
        }
    }

    public static <R> R invokeNoArg(
            Object target, String name, Class<R> expectedType)
            throws NoSuchMethodException,
                   IllegalAccessException,
                   InvocationTargetException {

        if (target == null || name == null || expectedType == null) {
            throw new IllegalArgumentException("Đối số không được null");
        }

        Method method = target.getClass().getMethod(name);
        Object raw = method.invoke(target);
        return expectedType.cast(raw);
    }

    public static <E> List<E> verifiedCopy(
            Object raw, Class<E> elementType) {

        if (elementType == null || !(raw instanceof List<?>)) {
            throw new IllegalArgumentException("Sai kiểu danh sách");
        }

        List<?> input = (List<?>) raw;
        List<E> output = new ArrayList<E>(input.size());
        for (Object item : input) {
            if (item == null) {
                throw new IllegalArgumentException("Phần tử null");
            }
            output.add(elementType.cast(item));
        }
        return output;
    }

    public static void main(String[] args) throws Exception {
        Catalog catalog = new Catalog();

        // Ranh giới 1: phương thức trả Object -> String.
        String title = invokeNoArg(catalog, "title", String.class);

        // Ranh giới 2: phương thức trả Object -> kiểm tra List<String>.
        Object rawTags = catalog.getClass()
                .getMethod("tags").invoke(catalog);
        List<String> tags = verifiedCopy(rawTags, String.class);

        System.out.println(title); // Java 5
        System.out.println(tags);  // [generics, reflection]

        // Kiểm tra sai kiểu ngay ở điểm phản chiếu.
        try {
            invokeNoArg(catalog, "title", Integer.class);
        } catch (ClassCastException expected) {
            System.out.println("Đã phát hiện kiểu kết quả không phù hợp");
        }
    }
}
```

Output:

```text
Java 5
[generics, reflection]
Đã phát hiện kiểu kết quả không phù hợp
```

Boundary-by-boundary analysis:

1. `getMethod("title")` finds a public no-arg method; `invoke` returns `Object`.
2. `invokeNoArg(..., String.class)` performs `Class.cast` to return a checked `String`.
3. `getMethod("tags").invoke(...)` still returns only `Object`, even though the method's declaration is `List<String>`.
4. `verifiedCopy(..., String.class)` checks the outermost class, checks each element, and creates a new list; thus the rest of the application uses a verified `List<String>`.
5. When attempting to obtain `Integer` from a method returning `String`, the error occurs right inside the reflection wrapper instead of propagating far into business code.

The example deliberately avoids `@SuppressWarnings("unchecked")`: the design uses a token for single values and element validation for collections. A larger application may abstract validator construction further, yet must maintain the same principle of **checking data before publishing a type**.

## 11. Common Mistakes at Reflection Boundaries

| Scenario | Problem | Proper Design |
| --- | --- | --- |
| `(T) method.invoke(target)` in a generic method | Casting to `T` may emit unchecked warnings due to type erasure; cannot verify `T` at runtime. | Accept `Class<T>` and use `type.cast(...)` if `T` is reifiable. |
| `(List<String>) field.get(target)` | Checks only raw `List`, not elements. | Read as `Object`, check `List<?>`, validate each element. |
| `List.class.cast(raw)` then treating result as `List<Integer>` | `List.class` carries no `Integer` type argument. | Validate `Integer` per element or use a validator for composite structures. |
| `(Class<T>) Class.forName(className)` | Unchecked cast can mask a class violating the contract. | For runtime inheritance relations, use `asSubclass(Base.class)`. |
| `(Class<?>) field.getGenericType()` | `Type` may be `ParameterizedType`, `TypeVariable`, `WildcardType`, or `GenericArrayType`. | Check the `Type` form before inspecting. |
| Assuming `getGenericReturnType()` validates result data | Metadata describes the declaration; it does not check data produced by unsafe code. | Validate return values against the expected contract. |
| Putting `@SuppressWarnings("unchecked")` on an entire class | Hides new warnings too, making risk harder to assess. | Design to avoid casts; if unavoidable, isolate and prove the invariant. |
| Assuming `Class.cast(null)` throws an error | `cast(null)` returns `null`. | Set an explicit `null`-handling rule at the boundary. |
| Assuming `Collections.checkedList` cleans old data | The wrapper checks only writes going through it. | Check all source data and copy when needed. |
| Assuming reflection can always access private fields | Modules and access rules may block reflection. | Design public APIs or open access intentionally. |
| Continuing to share the mutable source list after checking | Another party may mutate data after checking. | Create a copy, define ownership and synchronization strategy. |

### When Can an Unchecked Cast Be Acceptable?

Some libraries need to express type relationships that the runtime cannot fully verify. In such cases, an unchecked cast is occasionally an unavoidable implementation detail. However, it should exist only in **a small, controlled spot**, backed by an explainable and verifiable invariant.

For instance, an internal registry storing values only after token validation can maintain a safe invariant if no write path bypasses validation. Yet **merely writing `@SuppressWarnings("unchecked")` does not establish that invariant**. A new API should prefer `Class.cast`, collection content validation, and typed data structures rather than using casts to shift all risk onto calling code.

## 12. Self-Check and Application

### Question 1. Does `Class.cast` verify `List<String>`?

```java
Object raw = java.util.Arrays.asList(1, 2, 3);
java.util.List<?> list = java.util.List.class.cast(raw);
```

**Answer:** No. `List.class.cast(raw)` only proves `raw` conforms to `List` at runtime. The actual list may contain `Integer`. To obtain `List<String>`, each element must be validated and a `null` policy defined.

### Question 2. Can metadata say `List<String>` while the data is wrong?

A field declared `public List<String> tags;` has `List<String>` metadata. A library using raw types or reflection writes a `List<Integer>` into that field. When reading back, does `Field.getGenericType()` detect the data error?

**Answer:** No. `getGenericType()` describes the field's declaration. It does not traverse and verify values inside the list. Actual data must be validated at the read boundary.

### Question 3. Which method handles the `Object` boundary better?

```java
// Cách A
static <T> T castUnchecked(Object value) {
    return (T) value;
}

// Cách B
static <T> T checked(Object value, Class<T> type) {
    return type.cast(value);
}
```

**Answer:** Approach B supplies a runtime type-checking token directly in the method and returns `T`. Approach A relies on assumptions about an erased `T`, emits an unchecked warning, and may defer failure to a later point of use. Both still need separate contracts for allowing or forbidding `null`.

### Question 4. Where is `null` checked?

```java
String text = String.class.cast(null);
```

**Answer:** The statement is valid and `text` equals `null`. If input data is required to be non-null, check `raw == null` before calling `cast` and throw an appropriate exception.

### Question 5. Write a method accepting `Map<?, ?>` and validating it as `Map<String, Integer>`

A safe approach is creating a new `Map<String, Integer>`, iterating key/value pairs via `Map.Entry<?, ?>`, validating `String.class.cast(entry.getKey())` and `Integer.class.cast(entry.getValue())`, and only then inserting verified pairs. Policies for `null` and for a source map that may be concurrently modified must be clearly defined. This idea extends directly from `verifiedCopy` for lists.

## 13. Takeaways to Apply

When designing generic APIs involving reflection, distinguish **declared types**, **checkable runtime types**, and **actual value contents**. `Class<T>` and `Class.cast` help check an object by runtime type; `Type` and `ParameterizedType` help describe generic signatures; structural validators help verify collections have the right element types.

Place checks at boundaries, return cleanly typed data to the rest of the application, define `null` policies, and prevent unchecked casts from spreading. Those principles connect Java 5 generics and reflection to plugins, metadata, collections, and modern APIs while preserving type safety as far as Java can guarantee it.
