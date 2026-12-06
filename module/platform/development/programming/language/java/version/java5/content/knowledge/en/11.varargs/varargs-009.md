# Generic Varargs, Non-Reifiable Types, and Type Safety Warnings

## 1. The problem: why does `List<String>...` require caution?

Java 5 simultaneously introduced **generics** and **varargs** (variable-arity arguments). Both features remain widely used in modern Java: generics provide compile-time type checking, while varargs lets APIs accept a flexible number of arguments.

However, combining them has a subtlety that is easy to overlook:

```java
static void printGroups(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group);
    }
}
```

The method above **is permitted to be declared**, yet the compiler usually emits a warning about the varargs element type not being *reifiable*. The reason does not lie in the `println` statement, but in the fact that **varargs is represented as an array** while generic type parameter information is not fully retained at runtime. Improper manipulation of the array can cause **heap pollution** and lead to a `ClassCastException` at a seemingly safe location.

This lesson focuses on rules that remain valid in modern Java: understanding how varargs converts to an array, identifying non-reifiable types, reading warnings, and only using `@SafeVarargs` when the method body is genuinely safe.

After this lesson, you will be able to:

- Explain the difference among `String...`, `T...`, `List<String>...`, and `List<?>...`.
- Recognize warnings at the **method declaration** and at the **method call site**.
- Trace the path from an `Object[]` alias to heap pollution.
- Evaluate the conditions for using `@SafeVarargs` and write safe generic varargs methods.
- Choose alternatives using `Collection` or `List` when varargs syntax is not needed.

## 2. Varargs is an array under the hood

A declaration of the form `T...` lets callers supply zero arguments, one argument, or multiple arguments of the same type. Inside the method body, the parameter has type **`T[]` array**.

```java
public final class Numbers {
    static int sum(int... values) {
        int total = 0;
        for (int value : values) {
            total = Math.addExact(total, value);
        }
        return total;
    }

    public static void main(String[] args) {
        System.out.println(sum());         // 0
        System.out.println(sum(10));       // 10
        System.out.println(sum(10, 20));   // 30

        int[] existing = {3, 4};
        System.out.println(sum(existing)); // 7
    }
}
```

At runtime, the `values` parameter is an `int[]`. When calling `sum(10, 20)`, the compiler uses an array to pass the arguments; when calling `sum(existing)`, an existing array can be passed directly. This matters if the method body modifies the array's contents: callers passing their own array can observe side effects.

Syntax rules:

- Each method or constructor declaration has at most **one** varargs parameter, and that parameter must be **last**.
- A compatible array can be passed directly as the last argument.
- `T... values` in the method body is treated as `T[] values`.
- `null` can mean a **`null` array** rather than a single `null` element; when disambiguation is needed, you must cast explicitly.

```java
static void show(String... names) {
    System.out.println(names == null ? "null array" : names.length);
}

show((String[]) null); // in "null array"
show((String) null);   // in 1: mảng gồm một phần tử null
show();                // in 0
```

Varargs alone adds no extra safety guarantees when the input value is `null`; the API must explicitly specify whether `null` is allowed.

## 3. Reifiable and non-reifiable types

A **reifiable type** is a type whose required type information can still be checked at runtime. Conversely, a **non-reifiable type** is a type whose full type information cannot be checked at runtime, usually due to **type erasure** (removing generic type information during compilation).

Consider:

```java
List<String> words = new ArrayList<>();
List<Integer> numbers = new ArrayList<>();
```

In bytecode and at runtime, both list objects belong to the `List` family; the JVM does not keep a full distinction between `List<String>` and `List<Integer>`. The generics system checks most of this correctness **at compile time**.

| Type example | Reifiable? | Reason |
| --- | --- | --- |
| `int`, `long`, `boolean` | Yes | Primitive types are known at runtime |
| `String`, `Integer` | Yes | Non-parameterized classes |
| `String[]` | Yes | Component `String` is reifiable |
| `List` (raw type) | Yes | Runtime recognizes the raw class/interface, though raw types carry their own risks |
| `List<?>` | Yes | All type arguments are unbounded wildcards |
| `List<?>[]` | Yes | Component `List<?>` is reifiable |
| `List<String>` | No | Type argument `String` is erased |
| `List<Integer>[]` | No | Component `List<Integer>` is non-reifiable |
| `T` in a generic method | Usually no | Type parameter is erased and its concrete type is unknown at runtime |

Therefore:

```java
String[] names = new String[2];   // hợp lệ
List<?>[] groups = new List<?>[2]; // hợp lệ

// List<String>[] invalid = new List<String>[2];
// Lỗi biên dịch: generic array creation
```

Java arrays check element types at runtime (*array store check*), whereas `List<String>` cannot be fully checked that way. Java restricts creating arrays of non-reifiable generic types to avoid creating a false sense of type safety.

A common point of confusion: `List<?>` does not mean the array lets you freely add arbitrary element types to each list. Knowing only `List<?>`, you can read elements as `Object`, yet you cannot add arbitrary objects (other than `null`) without further type information.

## 4. Why can generic varargs be declared even though the corresponding array cannot be created?

Java allows varargs parameters with generic components, such as `List<String>...` or `T...`, to support flexible APIs. However, the varargs part must become an array when called with multiple arguments.

```java
static void inspect(List<String>... groups) {
    System.out.println(groups.length);
}

inspect(List.of("a"), List.of("b"));
```

In the call above, the compiler must prepare an array holding references to `List<String>`. Because `List<String>` is non-reifiable, array type checks cannot be relied upon to verify that elements genuinely contain lists of strings. The compiler issues an **unchecked** warning rather than treating the operation as completely safe.

Important distinction:

| Declaration | Status |
| --- | --- |
| `void print(String... values)` | Component `String` is reifiable; no generic-varargs-specific warning |
| `<T> void print(T... values)` | `T` is non-reifiable; warnings may appear at declaration or call site |
| `void print(List<String>... values)` | `List<String>` is non-reifiable; warnings may appear |
| `void print(List<?>... values)` | `List<?>` is reifiable; no non-reifiable varargs warning just for this type |

**A warning does not mean the method is definitely wrong.** It indicates that the compiler cannot fully verify the safety of the generic varargs array. Some methods only read the array and use types properly, while others cause runtime errors.

### Warnings arise in two places

With a method having a non-reifiable varargs parameter, you may encounter:

1. **At the declaration**: for example a message about `Possible heap pollution from parameterized vararg type ...`.
2. **At the call site** in multi-argument form: for example a message about `unchecked generic array creation for varargs parameter ...`.

Location, wording, and visibility can differ across compiler versions and warning flags. When checking a project, you can enable `javac -Xlint:unchecked -Xlint:varargs` to get more information. These option names remain supported in modern Java.

## 5. Heap pollution: when a generic reference no longer holds the true data type

**Heap pollution** occurs when a variable of a parameterized generic type refers to a value that does not match the parameterized type assumed by the source code. In the case of generic varargs, an **array alias** can put an unsuitable object into a slot expected to hold `List<String>`.

The following example is intentionally unsafe to explain the mechanism:

```java
import java.util.List;

public final class UnsafeVarargsDemo {
    static void corrupt(List<String>... groups) {
        Object[] aliases = groups; // Hợp lệ: mảng tham chiếu là Object[]

        // Hợp lệ tại runtime vì đối tượng thực là một List.
        // Nhưng đó là List<Integer>, không phải List<String>.
        aliases[0] = List.of(42);

        // Trình biên dịch tin groups[0] chứa String.
        String text = groups[0].get(0); // ClassCastException tại runtime
        System.out.println(text);
    }

    public static void main(String[] args) {
        corrupt(List.of("hello"), List.of("world"));
    }
}
```

Step-by-step analysis:

1. The source type of `groups` is `List<String>[]`, yet the runtime array form only checks `List[]`.
2. The reference array can be assigned to `Object[]` due to Java array **covariance**.
3. `aliases[0] = List.of(42)` passes the array store check, because `List<Integer>` is still a `List` at runtime.
4. `groups[0].get(0)` has declared type `String`. When the JVM casts the actual `Integer` value to `String`, `ClassCastException` occurs.

The danger is that the error can happen **after the wrong operation and at a data-reading line**, not necessarily at the site that corrupted the array. Therefore, do not ignore warnings just because all current calls happen to pass lists of the same type.

Note: the snippet above uses `List.of` from Java 9 for readability; the heap pollution mechanism and generic varargs issue have existed since Java 5.

## 6. `@SafeVarargs`: the API author's pledge

Java provides the `@SafeVarargs` annotation (since Java 7) for programmers to **assert that they have verified the safety** of a method/constructor body with a non-reifiable varargs parameter.

`@SafeVarargs` tells the compiler to suppress unchecked warnings related to the non-reifiable varargs type **at the declaration** and **at call sites** of that method. The annotation **does not create any runtime check** and does not fix an implementation that actually causes heap pollution.

### 6.1. Safe example: reading groups only and copying elements

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class GroupUtils {
    private GroupUtils() {
    }

    @SafeVarargs
    public static <T> List<T> flatten(List<? extends T>... groups) {
        Objects.requireNonNull(groups, "groups");

        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            Objects.requireNonNull(group, "group");
            result.addAll(group);
        }
        return result;
    }

    public static void main(String[] args) {
        List<Number> values = flatten(
            List.of(1, 2),
            List.of(3.5, 4.5)
        );
        System.out.println(values); // [1, 2, 3.5, 4.5]
    }
}
```

This method is appropriate for `@SafeVarargs` because:

- It does not write values into the `groups` array, including via an `Object[]` alias.
- It does not return the `groups` array, store it in a data field, or leak the array reference to external code.
- It does not pass the array to another method that might mutate or retain the array.
- It only reads each `List<? extends T>` and **copies the elements** into a new result list.

Adding elements to `result` does not modify the varargs array. This is a safe operation under the generic `List<? extends T>` contract.

**Limitation of the example:** elements of type `T` may be mutable objects; copying references into a new list does not mean creating a deep copy of each object.

### 6.2. Where can `@SafeVarargs` be placed?

In modern Java, this annotation is only valid on:

| Location | Allowed? | Notes |
| --- | --- | --- |
| `static` method with varargs | Yes | E.g. `GroupUtils.flatten` |
| `final` instance method with varargs | Yes | Cannot be overridden |
| `private` instance method with varargs | Yes | Permitted since Java 9 |
| Constructor with varargs | Yes | Constructors cannot be overridden |
| Overridable instance method | No | Rejected at compile time |
| Method without a varargs parameter | No | Rejected at compile time |

Example:

```java
class MessageCollector {
    @SafeVarargs
    public final <T> void printAll(T... values) {
        for (T value : values) {
            System.out.println(value);
        }
    }

    // Không hợp lệ nếu bỏ final và vẫn giữ @SafeVarargs:
    // @SafeVarargs
    // public <T> void extensible(T... values) { }
}
```

Note: **being permitted to attach the annotation** does not mean **the contents are genuinely safe**. The compiler may emit additional warnings for some dangerous operations, yet it cannot detect every way of leaking or mutating the array.

### 6.3. Example where `@SafeVarargs` must not be attached

```java
import java.util.List;

// Cố ý không an toàn: KHÔNG thêm @SafeVarargs.
static void unsafe(List<String>... groups) {
    Object[] alias = groups;
    alias[0] = List.of(123);
}
```

If `@SafeVarargs` is attached to `unsafe`, warnings related to generic varargs at call sites can be hidden even though data is still corrupted. The annotation is an **API promise to callers**, so only use it after understanding and inspecting the path of the varargs array.

## 7. Distinguishing `@SafeVarargs` and `@SuppressWarnings("unchecked")`

The two annotations serve different roles:

| Criterion | `@SafeVarargs` | `@SuppressWarnings("unchecked")` |
| --- | --- | --- |
| Meaning | Promises the varargs method body is safe with a non-reifiable array | Suppresses a group of unchecked warnings within the declaration's scope |
| Effect on call sites | Yes, warnings caused by creating a generic varargs array at call sites can be hidden | Makes no safety promise for callers and does not suppress warnings outside the scope |
| Usage conditions | Only constructors or non-overridable varargs methods | Applicable to supported declarations/elements per the annotation's targets |
| Runtime check | None | None |
| When to use | Verified that the method body does not cause heap pollution via varargs | A specific cast/code block is genuinely necessary and proven safe |

Do not use `@SuppressWarnings("unchecked")` to mask an entire class just because of one warning-producing call. Trace the root cause and narrow the scope.

In particular, warnings about **unchecked cast** in other code still need to be addressed separately. `@SafeVarargs` is not a switch that disables all generic warnings.

## 8. When varargs is unnecessary: using Collection is clearer

If an API naturally accepts **a set of existing groups**, a `Collection` parameter is often easier to validate than accepting `List<T>...`. This avoids needing to create a generic varargs array:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

static <T> List<T> flattenCollection(
        Collection<? extends List<? extends T>> groups) {
    List<T> result = new ArrayList<>();
    for (List<? extends T> group : groups) {
        result.addAll(group);
    }
    return result;
}

List<List<String>> source = List.of(
    List.of("alpha", "beta"),
    List.of("gamma")
);

List<String> flattened = flattenCollection(source);
System.out.println(flattened); // [alpha, beta, gamma]
```

In the example above, the caller supplies exactly one collection instead of a sequence of arguments. There is no implicit `List<String>[]` array creation step at the call site.

For APIs operating on **individual elements** instead of groups, you can use `Collection<? extends T>` directly. If calling `flatten(list1, list2, list3)` happens very frequently and makes code easier to read, a carefully verified varargs method annotated with `@SafeVarargs` is a reasonable choice.

Another case: when you only want to inspect groups without assuming a specific element type, declaring `List<?>...` has a **reifiable component type**, so there is no generic varargs warning solely due to the array's component type.

```java
static int countAll(List<?>... groups) {
    int count = 0;
    for (List<?> group : groups) {
        count = Math.addExact(count, group.size());
    }
    return count;
}

int total = countAll(List.of("a", "b"), List.of(1, 2, 3)); // 5
```

However, `List<?>` does not satisfy APIs that need to know or return a specific element type `T`. Choose wildcards based on the type contract, not merely to eliminate warnings.

## 9. Safety evaluation checklist for a generic varargs method

When reading code or writing libraries, check in order:

1. **Identify the component type:** `T`, `List<String>`, `List<? extends T>` are non-reifiable; `String` and `List<?>` are reifiable.
2. **Find array mutation points:** check `args[index] = ...`, array casts, or `Object[]` aliases.
3. **Find places where the array escapes:** returning the array, storing it in a field, wrapping it in a collection/view that retains the array reference, or passing it to another method that might mutate/retain it.
4. **Check element types on read:** could an earlier operation have put an object of the wrong type into the array?
5. **Check call sites:** arguments might be existing arrays mutated through an alias; `null` might be a null array; does generic inference fit the API?
6. **Choose the declaration style:** use `Collection` when appropriate; only attach `@SafeVarargs` when the method body has been verified safe.
7. **Keep warnings meaningful:** use `-Xlint:unchecked` and `-Xlint:varargs` to see places needing review; avoid broad suppression of warnings.

Short example distinguishing *safe reading* from *risky array retention*:

```java
// Có thể an toàn nếu không sửa/để lộ mảng.
@SafeVarargs
static <T> int countNonNull(T... elements) {
    int result = 0;
    for (T element : elements) {
        if (element != null) {
            result++;
        }
    }
    return result;
}

// Không nên khẳng định @SafeVarargs nếu trả mảng đầu vào ra ngoài:
static <T> T[] expose(T... elements) {
    return elements; // Mảng varargs thoát khỏi phương thức.
}
```

Not every method that returns an array immediately causes heap pollution, yet letting a generic varargs array escape makes controlling where the array is used/modified difficult. This is a point to review when evaluating an API's safety.

## 10. Self-check

### Question 1: Which types are reifiable?

Among `String`, `List<?>`, `List<String>`, `T`, and `List<?>[]`, which types are reifiable?

**Answer:** `String`, `List<?>`, and `List<?>[]` are reifiable. `List<String>` and a normal type parameter `T` are non-reifiable.

### Question 2: What happens at runtime?

```java
static void broken(List<String>... values) {
    Object[] alias = values;
    alias[0] = List.of(10);
    System.out.println(values[0].get(0).length());
}

broken(List.of("hello"));
```

**Answer:** The declaration may emit a warning about non-reifiable varargs; the call site may also emit an unchecked warning. At runtime, assigning through `alias` makes the first slot hold `List<Integer>`, yet the expression `values[0].get(0)` is typed as `String`. The JVM performs a cast to invoke `length()` and throws `ClassCastException`. The error is not prevented by generic type checking at runtime.

### Question 3: Should `@SafeVarargs` be added?

```java
static <T> List<T> copy(T... values) {
    List<T> result = new ArrayList<>();
    for (T value : values) {
        result.add(value);
    }
    return result;
}
```

**Answer:** `@SafeVarargs` can be used on this `static` method after verifying that the body only reads elements from the array and puts them into a new list, without modifying or exposing the array reference. Imports for `java.util.ArrayList` and `java.util.List` are required.

### Question 4: Why not use `@SafeVarargs` on every varargs method?

**Answer:** The annotation has applicability restrictions regarding overridability and must reflect the true safety of the method body. If attached to code containing operations that cause heap pollution, warnings at call sites can be hidden while runtime bugs remain.

## 11. Official references for verification

- [Java Language Specification, section 4.7 — Reifiable Types](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.7): scope of types still checkable at runtime.
- [Java Language Specification, section 8.4.1 — Formal Parameters](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.4.1): declarations and warnings related to varargs.
- [Java Language Specification, section 9.6.4.7 — @SafeVarargs](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.6.4.7): effects, restrictions, and meaning of the annotation.
- [Java SE 26 API — SafeVarargs](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/SafeVarargs.html): permitted method/constructor kinds and warnings for unsafe code.
- [Oracle — Non-Reifiable Types](https://docs.oracle.com/javase/tutorial/java/generics/nonReifiableVarargsType.html): heap pollution examples and why generic varargs emits warnings.

**Key takeaway:** generic varargs is syntactically valid, yet representing it with arrays can weaken runtime type checking. The solution is to design APIs that do not corrupt or leak the array, consider using collections where appropriate, and only use `@SafeVarargs` as a verified commitment.
