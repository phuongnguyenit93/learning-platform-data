# Restrictions on instanceof Checks with Type Arguments

> **Chapter:** Type Erasure · **Module:** `JAVA_VERSION_JAVA5`  
> **Focus:** Grasp what `instanceof` actually checks when working with generic types, why it cannot be used to directly validate type arguments like `String` in `List<String>`, and the safe checking practices applied in modern Java. Generics and type erasure were introduced in Java 5; the lesson also notes useful improvements in newer versions.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish the **type of an object at runtime** from **generic type arguments checked at compile time**.
2. Explain why `obj instanceof List<?>` is valid while `obj instanceof List<String>` is usually invalid when `obj` only has type `Object`.
3. Distinguish **reifiable type** (a type that can be fully represented by runtime to the extent needed for checking) and **non-reifiable type**.
4. Understand the limitation of `instanceof T` with type parameter `T`, even when `T extends Bound` is present.
5. Use `Class<T>.isInstance` and `Class<T>.cast` to check a **concrete class type**.
6. Validate each element of a collection and create a type-safe copy when receiving data from an untyped source.
7. Know the change regarding certain statically verifiable `instanceof` checks since **Java 16**, without mistaking it for runtime checking of generic arguments.
8. Recognize risks of raw types, unchecked casts, and *heap pollution*.

**Guiding principle:** `instanceof` relies on information about the **kind of object at runtime**. Generic arguments like `String` in `List<String>` are normally **not stored as a separate runtime characteristic of each collection object**. The compiler checks generic relationships from source code; the JVM cannot infer them when holding only an `Object` reference.

## 2. What does regular `instanceof` check?

For ordinary types, `instanceof` returns `true` if the object on the left is compatible with the checked type on the right. A `null` value always yields `false`.

```java
Object item = "Java";

System.out.println(item instanceof String);       // true
System.out.println(item instanceof CharSequence); // true
System.out.println(item instanceof Number);       // false

Object nothing = null;
System.out.println(nothing instanceof String);    // false
```

There is no string comparison of class names in the snippet above. Runtime checks the subtype/interface-implementation relationship of the **object**.

Since Java 16, *pattern matching for instanceof* lets you bind a type-checked local variable:

```java
Object input = "Generics";

if (input instanceof String text) {
    // Biến text đã được compiler xác định là String.
    System.out.println(text.length());
}
```

This mechanism is still a runtime check for `String`. It does not add the capability to validate `List<String>` simply by inspecting a `List` object.

## 3. Why does type erasure give rise to this restriction?

Suppose the same class `Box<T>` is used with multiple type arguments:

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

Box<String> textBox = new Box<>("hello");
Box<Integer> numberBox = new Box<>(123);
```

At compile time, `Box<String>` allows retrieving `String` without writing an explicit cast; `Box<Integer>` allows retrieving `Integer`.

Yet these two objects have the **same runtime class**:

```java
boolean sameClass = textBox.getClass() == numberBox.getClass();
System.out.println(sameClass); // true
```

There are no two independent runtime classes named `Box<String>` and `Box<Integer>`. Through **type erasure**, the compiler removes most type arguments from the types used for execution. With `T` having no explicit bound, the erasure of `T` is `Object`; the compiler inserts appropriate type checks/casts when needed.

Conceptual model:

```text
Mã nguồn có generic                   Mã sau type erasure (minh họa)
--------------------                 --------------------------------
Box<String> textBox                  Box textBox
Box<Integer> numberBox               Box numberBox

T Box<T>.get()                        Object Box.get()

textBox.get() -> String               Lấy Object rồi kiểm tra/ép sang String
```

The table above is **not** an exact bytecode translation for every case; it explains why the JVM can share a single class definition across many type arguments.

**Consequence:** If you only receive an `Object` containing a `List<String>`, runtime can check that it is a `List`, yet has no reliable general information to assert "every element is a `String`" from a single `instanceof`.

## 4. Reifiable and non-reifiable types

The Java Language Specification uses the term **reifiable type** for a type whose necessary type information is fully present at runtime. For generics, the most important point is: a **parameterized type whose every argument is an unbounded wildcard** like `List<?>` is still reifiable, whereas `List<String>` is not.

| Java Type | Reifiable? | Usage related to `instanceof` |
| --- | --- | --- |
| `String`, `Number`, `CharSequence` | Yes | `value instanceof String`, etc. |
| `String[]` | Yes | `value instanceof String[]` |
| `List` (raw type) | Yes | Can be checked at runtime, but avoid raw types in new APIs |
| `List<?>` | Yes | `value instanceof List<?>` |
| `Map<?, ?>` | Yes | `value instanceof Map<?, ?>` |
| `List<String>` | No | Cannot be used to verify the type parameter on an `Object` |
| `List<? extends Number>` | No | Bounded wildcard does not make this type reifiable |
| `T` in `<T>` | No | Cannot write `value instanceof T` |
| `T` in `<T extends Number>` | No | Bound does not turn `T` into a type with full runtime info |

**Version note:** Since Java 16, certain `instanceof` expressions targeting **non-reifiable parameterized types** are accepted by the compiler **when the check can be statically proven safe from the source expression's type**. This does not make `List<String>` reifiable nor give the JVM the ability to read the type argument of an arbitrary collection. Section 8 presents concrete examples.

## 5. Checking collection types: `List<?>` is valid, `List<String>` usually is not

When receiving a value of unknown prior type:

```java
Object candidate = java.util.List.of("An", "Bình");

if (candidate instanceof java.util.List<?>) {
    System.out.println("Đây là một List");
}
```

Here, what is checked is whether the object actually implements `List`. The `?` does not ask runtime to inspect element kinds.

Modern syntax (Java 16+) is cleaner thanks to pattern matching:

```java
Object candidate = java.util.List.of("An", "Bình");

if (candidate instanceof java.util.List<?> values) {
    System.out.println("Số phần tử: " + values.size());
    Object first = values.get(0);
    System.out.println(first);
}
```

Inside the `if` branch:

- `values` has static type `List<?>`.
- `values.get(0)` is safe when the list has elements, yet the read type is only guaranteed to be `Object`.
- `values.add("Mai")` is rejected because the concrete element type is unknown.

Conversely:

```java
Object candidate = java.util.List.of("An", "Bình");

// if (candidate instanceof java.util.List<String>) { }
// LỖI BIÊN DỊCH: không thể xác minh đối số kiểu String qua Object.

// if (candidate instanceof java.util.List<? extends CharSequence>) { }
// LỖI BIÊN DỊCH trong ngữ cảnh này: kiểu đích không reifiable
// và không thể chứng minh phép kiểm tra generic an toàn.
```

It would be **wrong** to substitute `candidate instanceof List<?>` and conclude every element is `String`. The list might hold `Integer`, `String`, or mixed kinds if declared as `List<Object>`.

### 5.1. Table distinguishing three questions

| Practical question | Appropriate check/mechanism | What is actually confirmed |
| --- | --- | --- |
| Is the value a `List`? | `candidate instanceof List<?>` | Container type |
| Is the value a `String`? | `candidate instanceof String` | Type of the object itself |
| Is every element of `List` a `String`? | Check each element, or a data contract verified from the source | Type of each element at the time of check |

In APIs statically checked end-to-end, runtime element checks are not always necessary. Runtime checks are primarily needed at **untrusted data boundaries**: deserialization data, reflection, legacy code using raw types, or input from APIs returning `Object`.

## 6. Limitation of `instanceof T` with type parameters

Consider a generic method:

```java
static <T> boolean matches(Object value) {
    // return value instanceof T; // LỖI BIÊN DỊCH
    return value != null;
}
```

`T` is a type parameter and does not correspond to a separate runtime class at the check site. The compiler cannot generate a runtime check for an unknown `T`. Adding an upper bound does not change that rule:

```java
static <T extends Number> boolean isActualT(Object value) {
    // return value instanceof T; // VẪN LỖI
    return value instanceof Number; // Kiểm tra Number, không kiểm tra T
}
```

The second line does not prove the value has type `T`. If `T` at a call site is inferred as `Integer`, `value instanceof Number` still returns `true` for a `Double`.

However, you can directly check **a concrete type** when operating on generic values:

```java
static <T> boolean isStringValue(T value) {
    return value instanceof String;
}
```

This snippet is valid because the target type `String` exists explicitly at runtime. It asks "is the current object a String?", not "is the method's type parameter `T` equal to String?".

### 6.1. Why isn't `T extends SomeClass` enough?

A bound provides a **compile-time constraint**: `T` must be a subtype of `SomeClass`. It does not supply a `Class<T>` object representing `T` itself at runtime.

For example, `<T extends Number>` allows calling `doubleValue()` on a variable of type `T`, yet does not permit checking `instanceof T`. These are two different problems:

- **Using behavior guaranteed by the bound:** can be checked statically.
- **Determining whether an arbitrary object has the exact type `T`:** requires additional runtime information or a specific data contract.

## 7. `Class<T>`: passing runtime class info explicitly

When checking `T` is genuinely needed, you can accept a **class token** from the caller:

```java
import java.util.Objects;

public final class TypeChecks {
    private TypeChecks() {}

    public static <T> boolean isInstanceOf(Object value, Class<T> type) {
        Objects.requireNonNull(type, "type");
        return type.isInstance(value);
    }

    public static <T> T requireInstance(Object value, Class<T> type) {
        Objects.requireNonNull(type, "type");
        Objects.requireNonNull(value, "value");
        return type.cast(value);
    }
}
```

Usage:

```java
boolean ok = TypeChecks.isInstanceOf("Java", String.class); // true
boolean no = TypeChecks.isInstanceOf(42, String.class);     // false

String text = TypeChecks.requireInstance("Java", String.class);

// String wrong = TypeChecks.requireInstance(42, String.class);
// Biên dịch có thể chấp nhận lời gọi, nhưng runtime ném ClassCastException.
```

**Meaning of the APIs:**

- `Class<T>.isInstance(value)` returns `true` if `value` is non-`null` and is an instance of the class/interface represented by the token.
- `Class<T>.cast(value)` returns the value checked/cast according to the token or throws `ClassCastException` if incompatible; `cast(null)` itself returns `null`, which is why the `requireInstance` example checks `null` separately.
- There are no calls to `new T()` or `value instanceof T` in the implementation.

### 7.1. Limitation of class tokens

`Class<T>` describes a runtime class/interface, **not automatically storing nested generic arguments**. You can pass `String.class`, `Integer.class`, `List.class`, yet **there is no** class literal `List<String>.class`.

```java
Class<String> stringType = String.class;
Class<?> listType = java.util.List.class;

// Class<java.util.List<String>> nested = java.util.List<String>.class;
// LỖI: không tồn tại class literal cho đối số kiểu tham số hóa.
```

`List.class.isInstance(value)` can check "whether it is a List or not", but **does not** check whether every element is a `String`. To validate collection types, additional logic is needed.

If the problem truly requires passing nested type information (for instance `List<Map<String, Integer>>`), a library can define a *type token* holding a `Type`, `ParameterizedType`, or schema structure. However, **retaining a type description** and **validating the inner data** are still two separate steps; do not assume a type token makes the JVM itself perform `instanceof List<String>`.

## 8. The change since Java 16: some checks can be statically proven

There is one point to understand accurately when reading modern Java code:

Before Java 16, the type operand on the right-hand side of `instanceof` had to be a *reifiable* type. Since Java 16, the rule was relaxed to allow **certain non-reifiable parameterized types** when the type relationship of the source expression allows the compiler to verify the cast safely.

Valid example from **Java 16+**:

```java
import java.util.ArrayList;
import java.util.List;

List<String> words = new ArrayList<>();
boolean isArrayList = words instanceof ArrayList<String>;
System.out.println(isArrayList); // true
```

Because `words` **already has static type `List<String>`**, the compiler knows the `String` argument in the variable's contract. The `instanceof ArrayList<String>` check here only remains to confirm the runtime shape matches `ArrayList`; it **does not read `String` from the object's runtime metadata**.

Conversely, when the source is just `Object`, checking a concrete generic kind is not justified by a known type relationship:

```java
Object unknown = new ArrayList<String>();

// boolean valid = unknown instanceof ArrayList<String>;
// LỖI BIÊN DỊCH: không có bảo đảm kiểu tĩnh phù hợp.

boolean isArrayList = unknown instanceof ArrayList<?>;
```

**Accurate takeaway:** Java 16+ relaxed the reifiability rule of `instanceof` in cases where **the cast is checkable at compile time**. It **does not** change the fact that an `ArrayList<String>` and an `ArrayList<Integer>` lack separate type argument info to distinguish with `instanceof` from an arbitrary `Object`.

For dynamic input, receiving external data, or reflection, continue using `instanceof List<?>` and then check elements per the data contract.

## 9. Using pattern matching with `List<?>` to validate input

This is a useful practical pattern when receiving an `Object` parameter that the program expects to be a list:

```java
static void printListSize(Object input) {
    if (!(input instanceof java.util.List<?> elements)) {
        throw new IllegalArgumentException("Cần một List");
    }

    System.out.println("Số phần tử: " + elements.size());
}
```

The snippet above uses **pattern matching `instanceof` (Java 16+)** and has *flow scoping*: after the `if` branch ending in `throw`, the variable `elements` remains safely in scope for the subsequent code.

Yet the type of `elements` is still `List<?>`:

```java
static void printStringsOnly(Object input) {
    if (!(input instanceof java.util.List<?> elements)) {
        throw new IllegalArgumentException("Cần một List");
    }

    for (Object element : elements) {
        if (!(element instanceof String text)) {
            throw new IllegalArgumentException("Phần tử không phải String");
        }
        System.out.println(text);
    }
}
```

Each element is checked independently. There is no cast of the whole `List<?>` to `List<String>`.

**Consideration:** If the list is mutated by another component during validation, the state afterward may differ. When needing to use validated data long-term, create an **independent copy** during validation and have an appropriate synchronization policy with the data source.

## 10. Designing a helper taking `Object` and returning a checked `List<T>`

A useful technique at data boundaries is: check the **outer container**, check **each element**, and then create a new list with an established type.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class CheckedLists {
    private CheckedLists() {}

    public static <T> List<T> copyOfType(Object candidate, Class<T> elementType) {
        Objects.requireNonNull(elementType, "elementType");

        if (!(candidate instanceof List<?> input)) {
            throw new IllegalArgumentException("Giá trị đầu vào phải là List");
        }

        List<T> result = new ArrayList<>(input.size());
        for (int i = 0; i < input.size(); i++) {
            Object element = input.get(i);

            if (!elementType.isInstance(element)) {
                throw new IllegalArgumentException(
                    "Phần tử tại index " + i + " không thuộc kiểu "
                        + elementType.getName()
                );
            }

            result.add(elementType.cast(element));
        }

        return List.copyOf(result);
    }
}
```

Usage:

```java
Object input = List.of("An", "Bình");
List<String> names = CheckedLists.copyOfType(input, String.class);

System.out.println(names);        // [An, Bình]
System.out.println(names.get(0).length()); // 2
```

If `input` is `List.of("An", 42)`, the check on the second element throws `IllegalArgumentException`. With `elementType = String.class`, `null` is also rejected because `String.class.isInstance(null)` is `false`.

**Why is this approach safer than an unchecked cast?**

- `instanceof List<?>` only verifies the **container shape**.
- `Class<T>.isInstance` verifies **each element** with a valid runtime mechanism.
- `Class<T>.cast` converts the checked element to `T`, avoiding casting the entire collection with an unchecked cast.
- `List.copyOf` (Java 10+) produces a list that **forbids modification via that list API** and has data decoupled from `input`. The code does not verify generic structure **inside a `T` that is itself a parameterized type**, because `Class<T>` only knows the runtime class.

This pattern is useful for small or medium input data. If input is very large, consider the O(n) traversal and copy cost, size limits, error reporting policy, and synchronization if the source list can be modified concurrently.

## 11. Why shouldn't you cast `List<?>` to `List<String>`?

The following snippet is **not** a way to validate data:

```java
static List<String> unsafe(Object candidate) {
    if (!(candidate instanceof List<?>)) {
        throw new IllegalArgumentException("Cần List");
    }

    @SuppressWarnings("unchecked")
    List<String> result = (List<String>) candidate;
    return result;
}
```

This cast is **unchecked**: the JVM cannot verify `String` inside `List<String>`. Placing `@SuppressWarnings("unchecked")` only hides the warning; it does not make the data safe by itself.

For example:

```java
List<Integer> numbers = List.of(1, 2, 3);
List<String> wrong = unsafe(numbers);

// Đến lúc đọc phần tử qua kiểu String, có thể ném ClassCastException:
String first = wrong.get(0);
```

Due to erasure, the error may appear **later** than the cast site. Similarly, raw types and unchecked writes can create *heap pollution*: a variable declared `List<String>` yet actually accessing non-`String` elements.

**Rule:** Only use unchecked casts when an infrastructure layer has its own verified contract and tightly manages type invariants. For untrusted input data, check each element and construct typed data.

## 12. Distinguishing three often-confused kinds of "type checking"

| Mechanism | Time | What can it check? | What can it not solve? |
| --- | --- | --- | --- |
| `List<String>` and generic methods | Compile time | Type relationships declared in the program | Whether an external object passed as `Object` has the right data structure |
| `value instanceof List<?>` | Runtime | The current object is a `List` | Whether the `List` has `String` elements or not |
| `String.class.isInstance(element)` | Runtime | One element is a `String` | The type of the entire collection or nested generic structure |
| Iterating elements and creating a new `List<T>` | Runtime + compile time | Iterated elements obey a checked type | Automatically handling arbitrary nested schemas, concurrently mutated data, or business invariants |
| `getClass().getGenericSuperclass()` | Runtime reflection | Can read the **generic declaration of a superclass** | Cannot infer the specific type arguments of an arbitrary `ArrayList<?>` instance |

### Reflection example to understand accurately

```java
class StringList extends java.util.ArrayList<String> {}

System.out.println(StringList.class.getGenericSuperclass());
// Có thể nhận Type mô tả ArrayList<java.lang.String>
```

Here the generic type `String` is recorded **in the declaration of class `StringList`**. This is information about the **class structure**, completely different from the type argument of an instance created by `new ArrayList<String>()`.

The existence of generic metadata in reflection **does not** turn `instanceof List<String>` into a collection-content verifier.

## 13. Common pitfalls in modern Java

### 13.1. Confusing `List<?>` and `List<Object>`

```java
List<String> names = new java.util.ArrayList<>();
List<?> any = names;               // Hợp lệ

// List<Object> objects = names;  // LỖI: generics bất biến
```

`List<?>` can **read** elements as type `Object`, yet does not automatically allow **writing** an arbitrary `Object`. `List<Object>` allows adding any `Object` the collection supports, so it cannot be substituted with `List<String>`.

### 13.2. Confusing `List<? extends Number>` as "checkable for numbers"

```java
Object input = List.of(1, 2, 3);

if (input instanceof List<?> numbers) {
    // Có thể có Number, String hoặc loại khác.
    // Cần kiểm tra từng phần tử trước khi dùng như Number.
}
```

The type `List<? extends Number>` has meaning **at compile time** when code already has a generic reference obeying the contract. It does not create runtime metadata allowing `Object instanceof List<? extends Number>` to confirm every element.

### 13.3. Confusing `instanceof Bound` with `instanceof T`

In `<T extends Number>`:

```java
static <T extends Number> void example(Object value) {
    boolean number = value instanceof Number; // Hợp lệ
    // boolean actualT = value instanceof T;  // Không hợp lệ
}
```

`number` only reflects a runtime relationship with `Number`, not with the specific type `T`.

### 13.4. Confusing pattern variables with automatic inference of element types

```java
Object input = List.of("a", "b");

if (input instanceof List<?> values) {
    Object first = values.get(0); // Đúng
    // String text = values.get(0); // Không đủ thông tin kiểu
}
```

Pattern matching binds variable `values` with the type `List<?>` that the compiler proved; it does not "analyze" the list to infer `List<String>`.

### 13.5. Confusing an inferred type in a generic method with a runtime check

```java
static <T> T head(List<T> values) {
    return values.get(0);
}

List<String> names = List.of("An");
String text = head(names);
```

The compiler infers `T = String` from the **declared signature** of `names`. That `head` returns `String` does not mean the JVM checked every element at runtime. If another component used a raw type to corrupt the list, a `ClassCastException` can still occur.

## 14. Complete example that compiles and runs

The example below uses **Java 17+** to combine pattern matching (Java 16+) with `List.of` (Java 9+) and `List.copyOf` (Java 10+). These are all techniques still used in modern Java.

Create file `InstanceofErasureDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class InstanceofErasureDemo {
    private InstanceofErasureDemo() {}

    static final class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    static <T> List<T> checkedCopy(Object candidate, Class<T> elementType) {
        Objects.requireNonNull(elementType, "elementType");

        if (!(candidate instanceof List<?> input)) {
            throw new IllegalArgumentException("Giá trị đầu vào phải là List");
        }

        List<T> output = new ArrayList<>(input.size());

        for (int i = 0; i < input.size(); i++) {
            Object element = input.get(i);

            if (!elementType.isInstance(element)) {
                throw new IllegalArgumentException(
                    "Sai kiểu ở index " + i + ": cần " + elementType.getSimpleName()
                );
            }

            output.add(elementType.cast(element));
        }

        return List.copyOf(output);
    }

    static <T> boolean isRuntimeType(Object value, Class<T> type) {
        return Objects.requireNonNull(type, "type").isInstance(value);
    }

    public static void main(String[] args) {
        // Hai lần chuyên biệt hóa generic chia sẻ cùng một class runtime.
        Box<String> box1 = new Box<>("Java");
        Box<Integer> box2 = new Box<>(5);
        System.out.println(box1.getClass() == box2.getClass()); // true

        Object input = List.of("An", "Bình");

        // Kiểm tra outer type mà không cố truy xuất type argument runtime.
        if (input instanceof List<?> values) {
            System.out.println("size=" + values.size()); // size=2
        }

        // Kiểm tra từng element trước khi tạo một List<String> độc lập.
        List<String> names = checkedCopy(input, String.class);
        System.out.println(names.get(0)); // An
        System.out.println(names.get(1).length()); // 4

        System.out.println(isRuntimeType("ok", String.class)); // true
        System.out.println(isRuntimeType(7, String.class));    // false

        // Runtime cho biết class ArrayList, không cho biết type argument.
        List<String> strings = new ArrayList<>();
        List<Integer> integers = new ArrayList<>();
        System.out.println(strings.getClass() == integers.getClass()); // true

        // Java 16+: phép thử hợp lệ vì List<String> đã biết ở compile-time.
        System.out.println(strings instanceof ArrayList<String>); // true

        try {
            checkedCopy(List.of("An", 42), String.class);
        } catch (IllegalArgumentException e) {
            System.out.println("invalid element detected");
        }
    }
}
```

Compile and run from the directory containing the file:

```bash
javac InstanceofErasureDemo.java
java InstanceofErasureDemo
```

Expected output:

```text
true
size=2
An
4
true
false
true
true
invalid element detected
```

**Explanation of the eighth output:** `strings instanceof ArrayList<String>` is valid on Java 16+ in this specifically declared context, because the compiler already knows `strings` is `List<String>`. Runtime still only checks whether the object is an `ArrayList`; it does not distinguish instances by `String` or `Integer`.

## 15. Checklist when needing to check generic data at runtime

When an API returns `Object` yet you need data of type `List<T>`, proceed sequentially:

1. **Check the container:** is `value instanceof List<?>` true?
2. **Check null and size:** is an empty list valid? are `null` elements accepted?
3. **Identify the element type to check:** is there a matching `Class<T>`? is the type generically nested?
4. **Check each element:** `elementType.isInstance(element)`; are additional value-range or schema checks needed?
5. **Create a typed copy** if the result must be safe for long-term use; do not return a reference that could be unexpectedly modified.
6. **Control concurrent access:** can the source list be modified during iteration?
7. **Maintain the type contract in code:** once safely converted to `List<T>`, leverage compile-time generics instead of checking `instanceof` everywhere.
8. **Do not rely on suppression for validation:** `@SuppressWarnings("unchecked")` only hides warnings, without verifying elements.

If the input is JSON or a nested structure, you also need an appropriate **schema/decoder**. A `Class<List>` cannot verify `List<Map<String, Integer>>` by only checking the outer object.

## 16. Self-check exercises

### Exercise 1 — Distinguish two checks

Given:

```java
Object a = List.of(1, 2, 3);
boolean x = a instanceof List<?>;
```

**Question:** What is `x` equal to? After the check, can you be certain all elements are `Integer`?

**Answer:** `x` is `true`. You only know `a` is a `List`; there is no guarantee of `Integer` element type from this check alone.

### Exercise 2 — Why can't type `T` be used?

```java
static <T extends CharSequence> boolean check(Object value) {
    // return value instanceof T;
    return value instanceof CharSequence;
}
```

**Question:** Why doesn't the commented line compile? Does the remaining line accurately replace the meaning of `T`?

**Answer:** `T` is a non-reifiable type variable. `value instanceof CharSequence` only checks whether the value implements `CharSequence`, not identifying the specific type `T`.

### Exercise 3 — Can a class token handle `List<String>`?

**Question:** Is `List.class.isInstance(value)` enough to validate an entire list of strings? Why can't `List<String>.class` be passed?

**Answer:** No. `List.class` is runtime class/interface info, containing no `String` type argument. `List<String>.class` does not exist because there is no separate runtime class corresponding to this generic specialization.

### Exercise 4 — Find the bug in the code

```java
static List<String> convert(Object input) {
    if (input instanceof List<?>) {
        return (List<String>) input;
    }
    throw new IllegalArgumentException("not a list");
}
```

**Question:** Which part is unverified? How do you fix it to return a genuinely safe `List<String>`?

**Answer:** The list's elements are unchecked, and the cast has an unchecked warning. Fix by iterating `List<?>`, checking `String.class.isInstance(element)`, adding each `String.class.cast(element)` into a new list, and returning a copy.

### Exercise 5 — Understand Java 16+ accurately

```java
List<String> words = new ArrayList<>();
boolean x = words instanceof ArrayList<String>;
```

**Question:** On Java 17, why can this expression compile, and does it check that every element is `String`?

**Answer:** The static type `List<String>` of variable `words` already guarantees the necessary generic relationship, allowing the compiler to verify the appropriate cast. Runtime only checks `ArrayList`, without checking contents or runtime type arguments of the collection.

### Exercise 6 — Practical scenario

A plugin returns `Object response`. Business logic requires a list of **non-null strings, at most 1000 elements**, for downstream use in the application. What will you do?

**Answer hint:** Check `response instanceof List<?>`, enforce size limit, iterate and reject non-`String` elements (including `null`), apply string value rules if needed, create an unmodifiable `List<String>` copy, and ensure the source is not concurrently modified during validation.

## 17. Principles to remember

- `instanceof` determines the **type of an object**, not discovering generic arguments of an arbitrary collection.
- `List<?>` is a **reifiable** target type for checking containers; `List<String>` is non-reifiable.
- `instanceof T` is invalid when `T` is a type parameter, even with an upper bound.
- `Class<T>` can check at runtime for **a concrete class/interface**; checking lists requires validating each element.
- Java 16+ allows **certain** `instanceof` checks targeting concrete parameterized types when the type relationship **is already statically proven**; type erasure properties still hold.
- When receiving untyped data, stay safe with `List<?>`, validate contents, and construct a typed copy; avoid raw types and unchecked casts.

## Standard reference documentation

- [Java Language Specification — §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): type erasure rules in generics.
- [Java Language Specification — §4.7 Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7): definition of types that can be fully represented by runtime.
- [Java Language Specification — §15.20.2 Type Comparison Operator `instanceof`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.20.2): checking rules and type conditions.
- [Java Language Specification — §14.30 Patterns](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.30): patterns used with `instanceof`.
- [Java SE API — `Class.isInstance` and `Class.cast`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): type checking via runtime class tokens.
- [Oracle Java Tutorials — Non-Reifiable Types](https://docs.oracle.com/javase/tutorial/java/generics/nonReifiableVarargsType.html): distinguishing non-reifiable types and their consequences in Java generics.

**Remember:** Generic arguments are a strong type contract at compile time. In modern Java, use `instanceof List<?>` to identify containers, `Class<T>` and element validation when data verification is needed, and keep the result under a safe generic type. Do not use `instanceof` as a way to guess element types that type erasure does not provide at runtime.
