# Restrictions on Creating Arrays of Parameterized Types

**Generics** were introduced in Java 5 and remain the foundation of modern Java. A rule that often surprises people is that Java allows creating `String[]`, `Integer[]`, or `List<?>[]`, yet **forbids directly creating** `List<String>[]` via the expression `new List<String>[n]`. Similarly, inside a generic class or method, you cannot write `new T[n]`.

This rule stems from the difference between **arrays** and **generics**: arrays know their component type at runtime and check element assignments; whereas generic type arguments are normally erased by **type erasure**. If Java allowed arbitrarily creating arrays whose component is a concrete parameterized type, runtime array checks could not guarantee the generic contract established by the compiler.

This lesson explains the cause, valid declarations, possible errors, and designs still recommended today. APIs introduced after Java 5 are explicitly noted with when they were added.

## 1. Phenomenon: declarable, but cannot be created directly

Consider a program wanting to hold multiple lists of strings:

```java
import java.util.List;

class Example {
    List<String>[] groups; // Khai báo biến/trường: hợp lệ

    void create() {
        // groups = new List<String>[3]; // LỖI BIÊN DỊCH
    }
}
```

Java allows **declaring a variable/field type** `List<String>[]` but rejects the **array creation expression** `new List<String>[3]`. Similarly:

```java
class Bucket<T> {
    private T[] elements; // Khai báo được

    Bucket(int size) {
        // elements = new T[size]; // LỖI BIÊN DỊCH: generic array creation
    }
}
```

There is no contradiction: the syntax to declare an array-typed variable and the syntax to allocate a new array follow different rules. The issue lies in **component type checking** at the time of creating and using an array.

The examples below show the specific limits:

| Expression | Valid? | Reason |
| --- | --- | --- |
| `new String[3]` | Yes | `String` is a component type known at runtime. |
| `new int[3]` | Yes | Primitive type `int` is directly represented at runtime. |
| `new List<?>[3]` | Yes | `List<?>` is a *reifiable* type under Java's rules. |
| `new Map<?, ?>[3]` | Yes | All type arguments are unbounded wildcards. |
| `new List[3]` | Syntactically yes | This is an array of a **raw type**, easily losing type checking; do not use in new code. |
| `new List<String>[3]` | No | `List<String>` is not a reifiable component type. |
| `new ArrayList<Integer>[3]` | No | Concrete type argument `Integer` is not fully retained at runtime. |
| `new List<? extends Number>[3]` | No | This upper-bounded wildcard is not a reifiable type. |
| `new List<? super Integer>[3]` | No | This lower-bounded wildcard is not a reifiable type. |
| `new T[3]` with generic `<T>` | No | `T` is a type variable, not a reifiable component type. |

**Key point:** the statement `new List<?>[3]` being valid does not mean elements can be guaranteed to be `List<String>`. They are only guaranteed to be objects compatible with `List<?>`.

## 2. Why do arrays and generics have different rules?

### 2.1. Arrays check component types at runtime

Java arrays are **covariant**: if `String` is a subtype of `Object`, then `String[]` can be assigned to an `Object[]` variable. However, the actual array object still remembers its component type `String` and checks on write:

```java
Object[] objects = new String[2];
objects[0] = "hợp lệ";

try {
    objects[1] = Integer.valueOf(42); // Biên dịch được
} catch (ArrayStoreException ex) {
    System.out.println("Mảng thực tế chỉ nhận String");
}
```

The assignment `Object[] objects = new String[2]` is valid due to covariance. Writing an `Integer` is invalid **according to the actual component type of the array**, so Java throws `ArrayStoreException`, preventing mistyped storage.

### 2.2. Generics check types primarily at compile time

Conversely, Java generics are **invariant**:

```java
import java.util.ArrayList;
import java.util.List;

List<String> words = new ArrayList<String>();
// List<Object> objects = words; // LỖI BIÊN DỊCH
List<?> unknown = words;         // Hợp lệ: wildcard
```

At runtime, `new ArrayList<String>()` and `new ArrayList<Integer>()` are both objects of class `ArrayList`. The `String` or `Integer` info in the type argument is largely used to check source code and then erased during compilation (*type erasure*). Runtime has no separate array class carrying the full meaning "array containing strictly `List<String>`s".

### 2.3. What if `new List<String>[n]` were allowed?

Suppose this invalid expression were permitted by Java:

```java
// GIẢ ĐỊNH — đoạn mã sau không thể biên dịch nguyên trạng:
// List<String>[] array = new List<String>[1];
// Object[] aliases = array;
// aliases[0] = Arrays.asList(123);
// String item = array[0].get(0);
```

At runtime, the array would likely only be able to check that the element object is a `List`. A `List<Integer>` is still a `List`, so the assignment via `Object[]` could pass the array check. But when reading through the `List<String>[]` variable, the calling code expects a `String` and could get `ClassCastException`.

Java forbids direct allocation of non-*reifiable* array types so this contradictory situation is not created right from an apparently safe `new`. The rule helps reduce the risk of **heap pollution**: a variable with a parameterized type referencing data that does not satisfy that type contract.

## 3. What is a *reifiable* type?

A type is called *reifiable* when sufficient information is available to check that type at runtime. In the context of array creation, important groups include:

- Primitive types, such as `int`, `double`.
- **Non-generic** class or interface types, such as `String`, `Number`.
- **Raw types**, such as `List`: technically reifiable, though they typically weaken type checking in source code.
- Parameterized types where **all type arguments are unbounded wildcards**, such as `List<?>` or `Map<?, ?>`.
- Arrays with reifiable component types, such as `String[]` or `List<?>[]`.

`List<String>` is **non-reifiable** because runtime cannot fully check the `String` type argument. `List<? extends Number>` is also non-reifiable: it constrains the wildcard with `Number`, going beyond the unbounded wildcard form that runtime can fully represent under this rule.

Example:

```java
List<?>[] unknownLists = new List<?>[2];
List<String> words = new ArrayList<String>();
words.add("Java");
unknownLists[0] = words;

List<Integer> numbers = new ArrayList<Integer>();
numbers.add(42);
unknownLists[1] = numbers;

Object firstFromSecondList = unknownLists[1].get(0);
System.out.println(firstFromSecondList); // 42
```

The snippet above compiles and runs when importing the corresponding collection types. The value read through `unknownLists[1].get(0)` is guaranteed at static type `Object`; programmers must not assume all lists contain `String`. Even when knowing one element currently references a `List<String>`, you still must not change the type of `unknownLists` itself to `List<String>[]` while skipping checks.

**Distinguish from `instanceof`:** `value instanceof List<?>` is allowed; `value instanceof List<String>` is not allowed, because `List<String>` is not reifiable. This is also a consequence of the principle that runtime does not fully know concrete type arguments.

## 4. Seeing heap pollution and runtime errors in a practical example

Do not create generic arrays with unchecked casts. The snippet below **deliberately demonstrates a dangerous technique** to show why the rule exists:

```java
import java.util.ArrayList;
import java.util.List;

public class UnsafeArrayDemo {
    public static void main(String[] args) {
        @SuppressWarnings("unchecked")
        List<String>[] strings =
                (List<String>[]) new List<?>[1]; // Ép kiểu unchecked

        Object[] alias = strings;
        List<Integer> numbers = new ArrayList<Integer>();
        numbers.add(123);
        alias[0] = numbers; // Runtime chỉ kiểm tra là một List

        try {
            String value = strings[0].get(0); // ClassCastException
            System.out.println(value);
        } catch (ClassCastException ex) {
            System.out.println("Mảng chứa List<Integer>, không phải List<String>");
        }
    }
}
```

Analysis:

1. `new List<?>[1]` is valid because the component type is reifiable.
2. Casting to `List<String>[]` cannot be fully verified, so the compiler emits an `unchecked` warning. The annotation here only keeps the example focused on behavior, **not making the cast safe**.
3. Variable `alias` has type `Object[]`. Runtime accepts the `List<Integer>` object because the runtime component type of the array is `List`.
4. The expression `strings[0].get(0)` is seen by the compiler as `String`. Upon receiving an `Integer`, the type check on the read result fails and causes `ClassCastException`.

Compare two cases:

| Situation | Which check fails? | Common error |
| --- | --- | --- |
| Writing `Integer` into a `String[]` array object via an `Object[]` variable | Runtime component type `String` | `ArrayStoreException` immediately on write |
| Writing `List<Integer>` into a runtime `List[]` array yet using it via a `List<String>[]` variable | The generic type trusted by source code is violated | Possible `ClassCastException` when reading an inner element |

Therefore, **do not use unchecked casts to bypass the generic array creation rule** just to avoid writing a nested collection. Most cases have a safer and clearer representation.

## 5. The preferred choice: `List<List<T>>` instead of an array of generic lists

If you want to manage a group of lists, the usually best option is a **nested collection**:

```java
import java.util.ArrayList;
import java.util.List;

public class GroupsExample {
    public static void main(String[] args) {
        List<List<String>> groups = new ArrayList<List<String>>();

        List<String> teamA = new ArrayList<String>();
        teamA.add("An");
        teamA.add("Bình");
        groups.add(teamA);

        List<String> teamB = new ArrayList<String>();
        teamB.add("Chi");
        groups.add(teamB);

        String firstName = groups.get(0).get(0);
        System.out.println(firstName); // An

        for (List<String> group : groups) {
            System.out.println(group);
        }
    }
}
```

Advantages:

1. `List<List<String>>` describes **both type layers completely** at the usage site without allocating an array with a non-reifiable component type.
2. Groups can be added or removed when needed, depending on the implementation.
3. Each element returned from `groups.get(index)` has static type `List<String>`; values inside are also `String`.
4. No unchecked casts or suppression of `unchecked` warnings are needed.

If the number of groups is fixed, you can proactively create enough lists from the start:

```java
int groupCount = 3;
List<List<String>> groups = new ArrayList<List<String>>(groupCount);

for (int i = 0; i < groupCount; i++) {
    groups.add(new ArrayList<String>());
}

groups.get(1).add("Java");
```

**Attention:** The `groupCount` parameter passed into the `ArrayList` constructor only sets **initial capacity**, not yet making `size()` become `groupCount`. The `add` loop is what creates three elements so `get(1)` can be used.

In Java 7 and above, you can write `new ArrayList<>()` concisely thanks to the *diamond* syntax. The example above uses Java 5-compatible style.

## 6. When an array is truly needed: prefer concrete component types

The rule forbidding `new List<String>[n]` **does not forbid** creating arrays of ordinary types like `String`, `Integer`, or `BigDecimal`. When an API requires an array of ordinary elements, use the proper runtime type:

```java
String[] names = new String[2];
names[0] = "An";
names[1] = "Bình";
```

If you already have a `List<String>` and need to convert to `String[]`:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("An");
names.add("Bình");

String[] array = names.toArray(new String[0]);
System.out.println(array[1]); // Bình
```

`Collection.toArray(T[] array)` is an API existing since before Java 5 and given a generic signature in Java 5. The sample array `new String[0]` supplies the **runtime component type `String`**, allowing the library to create a properly typed array when needed.

This **does not directly solve** creating `List<String>[]`: writing `new List<String>[0]` as the argument to `toArray` is still forbidden. When a collection's elements themselves are a parameterized generic type, prefer keeping the `List<List<String>>` structure.

Java 11 added the overload `Collection.toArray(IntFunction<T[]>)`, commonly used as `names.toArray(String[]::new)`. This is the modern option when the project supports Java 11+, though fundamentally it still needs a way to create an array with a **concrete runtime component type**.

## 7. Type parameter `T` in a generic class: three ways to solve

Suppose a generic class wants to contain `T[]`:

```java
class Buffer<T> {
    private T[] elements; // Hợp lệ

    Buffer(int size) {
        // elements = new T[size]; // Không hợp lệ
    }
}
```

There are three common design directions, depending on the API contract.

### 7.1. Store `List<T>` instead of `T[]`

```java
import java.util.ArrayList;
import java.util.List;

final class SafeBuffer<T> {
    private final List<T> values = new ArrayList<T>();

    void add(T value) {
        values.add(value);
    }

    T get(int index) {
        return values.get(index);
    }
}

SafeBuffer<String> buffer = new SafeBuffer<String>();
buffer.add("hello");
String value = buffer.get(0);
```

This is the simple approach when there is no mandatory array requirement. The compiler protects the type relationship between `add` and `get`.

### 7.2. Accept a pre-created, properly typed array from the caller

```java
final class ArrayBuffer<T> {
    private final T[] values;

    ArrayBuffer(T[] values) {
        this.values = values;
    }

    T get(int index) {
        return values[index];
    }

    void set(int index, T value) {
        values[index] = value;
    }
}

ArrayBuffer<String> buffer =
        new ArrayBuffer<String>(new String[3]);
buffer.set(0, "Java");
System.out.println(buffer.get(0)); // Java
```

The class does not have to write `new T[3]` itself. The caller supplied `String[]` with a concrete runtime type. The array passed to the constructor could be modified through another reference; if immutability or data ownership needs control, the design should consider **defensive copying**.

### 7.3. Pass `Class<T>` and create the array via reflection

When needing to allocate an array in generic code and the runtime component type can be known, `java.lang.reflect.Array.newInstance` is an option:

```java
import java.lang.reflect.Array;

public final class ArrayFactory {
    private ArrayFactory() {
    }

    public static <T> T[] create(Class<T> componentType, int length) {
        @SuppressWarnings("unchecked")
        T[] result = (T[]) Array.newInstance(componentType, length);
        return result;
    }

    public static void main(String[] args) {
        String[] values = create(String.class, 3);
        values[0] = "Java";
        System.out.println(values.getClass().getComponentType()); // class java.lang.String
    }
}
```

Because `String.class` specifies the runtime component type, `Array.newInstance` creates an actual `String[]` array object. Casting to `T[]` still emits an `unchecked` warning because `T` is a type parameter; the annotation here is scoped strictly to the local variable where the warning arises.

**Important limitation:** There is no `List<String>.class` in Java. `List.class` only describes the `List` class/interface, carrying no info about the `String` type argument. Thus, passing `List.class` into the factory does not turn `List<String>[]` creation into an operation checking full generic types at runtime. Using `Class<T>` fits best when `T` corresponds to a runtime type that can be described concretely, like `String`.

## 8. Generic varargs: a case tied to non-reifiable arrays

The **varargs** syntax appeared in Java 5. When calling a method whose last parameter is `T...`, the compiler can create an array to pass the arguments. This is why generic varargs are closely linked to restrictions on creating arrays of parameterized types:

```java
import java.util.List;

class Reports {
    static void printGroups(List<String>... groups) {
        for (List<String> group : groups) {
            System.out.println(group);
        }
    }
}
```

The method above can compile yet usually receives a **warning about non-reifiable varargs type** at declaration or call sites. Even though the declared type name is `List<String>...`, the varargs parameter is represented by an array at runtime, and this array cannot fully check the `String` type argument.

This is not just a cosmetic warning. The following example intentionally creates **heap pollution**:

```java
import java.util.Arrays;
import java.util.List;

public class VarargsRisk {
    static void unsafe(List<String>... groups) {
        Object[] alias = groups;
        alias[0] = Arrays.asList(Integer.valueOf(99));

        String text = groups[0].get(0); // ClassCastException
        System.out.println(text);
    }

    public static void main(String[] args) {
        unsafe(Arrays.asList("safe"));
    }
}
```

The compiler may emit warnings when declaring/calling `unsafe`; this snippet is provided to illustrate risk, not as an implementation pattern to use. The varargs array can be assigned a `List<Integer>` object via the `Object[]` alias, while the method still treats elements as `String`.

### 8.1. When generic varargs are needed in modern Java

Since **Java 7**, Java has the `@SafeVarargs` annotation for authors to assert that a varargs method/constructor does not perform unsafe operations on the varargs array. This annotation can be used on `static` and `final` methods or constructors; since **Java 9**, eligible `private` instance methods are also supported.

Example of a method that only **reads** groups and copies elements into a new list:

```java
import java.util.ArrayList;
import java.util.List;

public final class GroupJoiner {
    private GroupJoiner() {
    }

    @SafeVarargs // Java 7+
    public static <T> List<T> join(List<? extends T>... groups) {
        List<T> result = new ArrayList<T>();
        for (List<? extends T> group : groups) {
            result.addAll(group);
        }
        return result;
    }
}
```

The body does not write an incompatible `List` into the `groups` array and does not expose the `groups` array outside method scope. The annotation helps avoid warnings for safe calls; it **does not verify or fix** an unsafe implementation. Do not use `@SafeVarargs` to silence warnings when the method actually leaks the array or causes heap pollution.

If varargs are not needed, `List<List<T>>` or `Collection<? extends Collection<? extends T>>` is usually easier to control because it creates no non-reifiable varargs array.

## 9. Complete example: choosing safe structures

The following `GenericArrayLimitsDemo.java` file runs using capabilities available since Java 5. It shows nested lists, reifiable arrays, and valid wildcard arrays:

```java
import java.util.ArrayList;
import java.util.List;

public final class GenericArrayLimitsDemo {
    private GenericArrayLimitsDemo() {
    }

    public static void main(String[] args) {
        // 1. Nhiều danh sách chuỗi: dùng List<List<String>>.
        List<List<String>> groups = new ArrayList<List<String>>();

        List<String> firstGroup = new ArrayList<String>();
        firstGroup.add("A");
        firstGroup.add("B");
        groups.add(firstGroup);

        List<String> secondGroup = new ArrayList<String>();
        secondGroup.add("C");
        groups.add(secondGroup);

        System.out.println(groups.get(0).get(1)); // B

        // 2. Muốn mảng String[] thực sự: cấp phát hoặc toArray.
        String[] texts = firstGroup.toArray(new String[0]);
        System.out.println(texts[0]); // A

        // 3. Mảng List<?>[] được phép, nhưng không bảo đảm kiểu bên trong.
        List<?>[] unknown = new List<?>[2];
        unknown[0] = firstGroup;

        List<Integer> numbers = new ArrayList<Integer>();
        numbers.add(20);
        unknown[1] = numbers;

        Object value = unknown[1].get(0);
        System.out.println(value); // 20
    }
}
```

Running the program prints:

```text
B
A
20
```

In the example, `groups` maintains the `List<List<String>>` contract across both access levels; `texts` is a `String[]` with runtime checking on `String` components; and `unknown` only guarantees each element is a `List<?>`, so when fetching an element from an inner list, the general safe type is `Object`.

## 10. Common errors and how to handle them

| Situation | Problem | Resolution |
| --- | --- | --- |
| `new List<String>[10]` | Component type `List<String>` is non-reifiable. | Use `List<List<String>>` or change the data design. |
| `new T[10]` inside `class Box<T>` | No runtime component type for type variable `T`. | Store `List<T>`, accept an existing `T[]`, or use a factory with appropriate `Class<T>`. |
| `new List<? extends Number>[10]` | Bounded wildcard is non-reifiable. | Use nested collections; `List<?>[]` only when accepting loss of concrete info. |
| Casting `(List<String>[]) new List<?>[n]` | Unchecked cast does not guarantee element values match. | Avoid casting; represent with `List<List<String>>`. |
| Using `List[]` and assigning `List<String>[]` | Leads to unchecked conversion and heap pollution risk. | Use generics at both levels. |
| Calling `toArray(new List<String>[0])` | Still requires creating a non-reifiable array, so compile error. | Keep `List<List<String>>` or adjust API to accept collections. |
| Thinking `new ArrayList<List<String>>(10)` creates 10 elements | Constructor only sets *capacity*. | Explicitly add 10 elements if actual size is needed. |
| Thinking `List<?>[]` guarantees all lists contain `String` | `?` represents an unknown type, not promising `String`. | Keep type arguments in `List<List<String>>` if that contract is needed. |
| Generic varargs writing `List<Integer>` into `List<String>...` array | Heap pollution can lead to `ClassCastException`. | Do not write/expose the varargs array; consider collection-accepting APIs. |
| Using `@SuppressWarnings("unchecked")` or `@SafeVarargs` to silence all warnings | Warnings are hidden but safety is not guaranteed. | Design to avoid dangerous operations; only use annotations with clear justification. |
| Assuming Java arrays and `List<T>` are equally invariant in type | Arrays are covariant, generics invariant. | Distinguish runtime array type checking and compile-time generic checking. |

## 11. Self-check

### Question 1. Pick the valid allocation expressions

```java
new String[4]
new List<String>[4]
new List<?>[4]
new List<? extends Number>[4]
new Map<?, ?>[4]
```

**Answer:** `new String[4]`, `new List<?>[4]`, and `new Map<?, ?>[4]` are valid. The remaining two expressions are invalid because the array's component is non-reifiable. Examples with `List`/`Map` require appropriate imports.

### Question 2. Why can it be declared yet not created?

```java
class Registry<T> {
    T[] values;

    // void init(int length) {
    //     values = new T[length];
    // }
}
```

**Answer:** Java allows expressing a field of type `T[]` in source code. Yet `T` lacks concrete component type info at runtime due to erasure, so `new T[length]` is forbidden. You can accept `T[]` from the caller or use `List<T>`.

### Question 3. Which error can occur?

```java
Object[] a = new String[1];
a[0] = Integer.valueOf(1);
```

**Answer:** `ArrayStoreException` appears upon assignment, because the actual array object has component type `String`. This is the array's runtime checking mechanism.

### Question 4. Fix a flawed design

Initial idea:

```java
// List<Integer>[] buckets = new List<Integer>[3]; // Không hợp lệ
```

**A safe fix:**

```java
List<List<Integer>> buckets = new ArrayList<List<Integer>>();
for (int i = 0; i < 3; i++) {
    buckets.add(new ArrayList<Integer>());
}
buckets.get(0).add(12);
```

**Explanation:** The new structure allows indexed access and keeps type `Integer` at the inner list level without needing generic array creation.

### Question 5. Does `@SafeVarargs` guarantee absolute safety?

**Answer:** No. The annotation is a commitment from the author that the body does not perform dangerous operations involving the varargs array. It does not make a mistyped write or array leak valid. Inspect the actual implementation before using the annotation.

## 12. Takeaways to apply

When encountering a **`generic array creation`** error, determine whether the array's component type is *reifiable*. `String` and `List<?>` satisfy that rule; `T` and `List<String>` do not. This difference reflects that **arrays check component types at runtime**, whereas **generics primarily check type relationships at compile time and then undergo erasure**.

In most problems, using `List<List<T>>` instead of an array of `List<T>` is simple and preserves type safety. If an API truly requires an array, supply a concrete runtime component type via a caller-passed array, `toArray(new String[0])` for reifiable elements, or `Class<T>` and reflection when appropriate. With generic varargs, understand the risk of heap pollution and only use `@SafeVarargs` when the body is genuinely safe.

These rules began alongside generics in Java 5 and remain directly relevant when designing APIs, using collections, varargs, and generic code in modern Java.
