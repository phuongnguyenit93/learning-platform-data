# Upper-Bounded Wildcards with ? extends T

## 1. Objectives and Context

In Java, an **upper-bounded wildcard** (`? extends T`) represents an unknown type that is guaranteed to be **`T` or a subtype of `T`**. This is a feature of **generics since Java 5**, continuing to be widely used in the Collections API, standard library, and modern Java code.

For example, `List<? extends Number>` can refer to `List<Integer>`, `List<Double>`, or `List<Number>`. As a result, a method that only needs to read numbers can handle multiple list types while retaining compile-time type checking.

By the end of this lesson, you will be able to:

1. Read and declare the `? extends T` syntax correctly.
2. Explain **why elements can be read as type `T` while `T` objects cannot be added arbitrarily**.
3. Distinguish `List<T>`, `List<? extends T>`, `List<?>`, and `<T extends Number>`.
4. Choose upper-bounded wildcards when designing read-oriented APIs and combine them with `? super T` when copying elements.
5. Avoid confusing wildcards with immutability, inheritance of `List` itself, or the runtime type of objects.

## 2. Syntax and Meaning of an Upper Bound

General form:

```java
GenericType<? extends UpperBound>
```

Where:

| Component | Meaning |
| --- | --- |
| `?` | Represents **a specific yet unknown type**, managed by the compiler. |
| `extends` | Restricts the unknown type to be `UpperBound` or a matching subtype/implementing type of `UpperBound`. |
| `UpperBound` | Can be a **class**, **interface**, or **an already declared type parameter**. |
| `GenericType<...>` | A generic type, such as `List`, `Collection`, `Iterable`, or `Class`. |

Declaration examples:

```java
List<? extends Number> numbers;
Collection<? extends CharSequence> texts;
Iterable<? extends Runnable> tasks;
Class<? extends Number> numericClass;
```

With `List<? extends Number>`, the compiler understands that the elements have type **CAP#1**, meaning an unknown type satisfying `CAP#1 extends Number`. One cannot arbitrarily pick `CAP#1 = Number`, because the actual list may be `List<Integer>`.

**`extends` in a wildcard position applies to interfaces as well**. For example, `List<? extends CharSequence>` accepts `List<String>`, even though `String` **implements** `CharSequence`. Java does not allow writing `? implements CharSequence`.

If the bound is a type parameter, declare it on the class or method first:

```java
public static <T> void inspect(List<? extends T> source) {
    // T do phương thức khai báo; ? extends T là wildcard trong List.
}
```

`? extends T` is not a standalone type that can replace a type name in a normal variable declaration. It is a **wildcard type argument** placed inside a parameterized type like `List<? extends T>`.

## 3. Why Do We Need `? extends T`? Generic Invariance

Suppose `Integer extends Number`. Many assume `List<Integer>` must also be a `List<Number>`. However, Java generics are **invariant** (invariant with respect to type parameters):

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> integers = new ArrayList<Integer>();
integers.add(10);

// Không biên dịch:
// List<Number> numbers = integers;

// Hợp lệ:
List<? extends Number> readableNumbers = integers;
```

If `List<Integer>` were treated as `List<Number>`, other code could add a `Double` to a list meant to contain only `Integer`:

```java
// Mã GIẢ ĐỊNH để thấy nguy cơ nếu Java cho phép gán sai:
// List<Number> invalidView = integers;
// invalidView.add(Double.valueOf(2.5)); // Phá cam kết List<Integer>.
```

Java prevents that assignment; instead, `List<? extends Number>` provides **a restricted view**: allowing reading as `Number` while disallowing adding an arbitrary `Number`. This is sometimes called **use-site covariance** (*use-site variance*) of generic types.

Visualizing the permitted relationships:

```text
                    List<? extends Number>
                       /      |       \
                      /       |        \
         List<Integer>  List<Double>  List<Number>

      List<Integer>  -X->  List<Number>    (không hợp lệ)
```

The arrows above depict **assignment compatibility with the wildcard type**, not that the `List` interface itself becomes covariant.

## 4. What Can Be Read, What Can Be Written?

Given a variable `List<? extends Number> values`, every element read out can be handled **as type `Number`**, because the actual element type is `Number` or one of its subtypes.

```java
import java.util.Arrays;
import java.util.List;

List<Integer> integers = Arrays.asList(1, 2, 3);
List<? extends Number> values = integers;

Number first = values.get(0);   // Hợp lệ.
double amount = first.doubleValue();

for (Number value : values) {  // Hợp lệ.
    System.out.println(value.doubleValue());
}
```

Conversely, normal additions are invalid:

```java
// Các dòng sau không biên dịch:
// values.add(Integer.valueOf(4));
// values.add(Double.valueOf(2.5));
// values.add((Number) Integer.valueOf(4));
// values.set(0, Integer.valueOf(4));
```

**Reason:** Suppose `values` actually refers to `List<Double>`, then adding an `Integer` would be wrong. If `values` actually refers to `List<Integer>`, then adding a `Double` would also be wrong. While we know for sure each element *is a `Number` for reading*, we still **do not know the exact subtype for writing**.

| Operation on `List<? extends Number> values` | Allowed? | Explanation |
| --- | --- | --- |
| `Number n = values.get(0);` | Yes | The result is guaranteed to be assignable to `Number`, though it may be `null`. |
| `Object o = values.get(0);` | Yes | Every `Number` is an `Object`. |
| `Integer n = values.get(0);` | Not directly | The element could be a `Double`; requires runtime guarantees and casting if genuinely justified. |
| `values.add(Integer.valueOf(1));` | No | The concrete element type represented by the wildcard is unknown. |
| `values.add((Number) 1);` | No | An upper bound does not mean the actual element type is `Number`. |
| `values.add(null);` | **Yes for type checking** | `null` matches every reference type; the list instance itself may still forbid `null`. |
| `values.clear();` or `values.remove(0);` | Yes for type checking | Removal does not require supplying an element of type `CAP#1`; the actual list may still disallow modification. |

### Does `? extends T` mean a read-only list?

**Not entirely.** An upper-bounded wildcard restricts operations that **insert new elements into the list** due to missing element-type information, but **does not create an immutable list**:

- `clear()`, `remove(int)`, and operations that do not require supplying an element of the hidden type can still be type-valid.
- `add(null)` can also pass type checking, though it is usually unhelpful and may be rejected at runtime.
- `List<? extends T>` can point to a mutable `ArrayList` or an unmodifiable list.

Therefore, the rule of thumb "`extends` for reading" is a guideline **for type safety and API design**, not a guarantee that the object is immutable. If a non-modifiable contract is needed, choose an appropriate API (such as an unmodifiable list) and document it clearly.

## 5. Practical Example: Summing Across Multiple Numeric Types

A method accepting `List<Number>` will **not** directly accept `List<Integer>` or `List<Double>`. If the method only needs to read each number, use `List<? extends Number>`:

```java
import java.util.Arrays;
import java.util.List;

public final class UpperBoundedDemo {
    private UpperBoundedDemo() {
    }

    // Chỉ đọc: có thể nhận List<Integer>, List<Double>, List<Number>...
    public static double sum(List<? extends Number> values) {
        double total = 0.0;
        for (Number value : values) {
            if (value == null) {
                throw new IllegalArgumentException("Không chấp nhận null");
            }
            total += value.doubleValue();
        }
        return total;
    }

    public static void main(String[] args) {
        List<Integer> ints = Arrays.asList(1, 2, 3);
        List<Double> doubles = Arrays.asList(1.5, 2.5);
        List<Number> mixed = Arrays.<Number>asList(
                Integer.valueOf(10), Double.valueOf(0.5));

        System.out.println(sum(ints));    // 6.0
        System.out.println(sum(doubles)); // 4.0
        System.out.println(sum(mixed));   // 10.5
    }
}
```

The example uses syntax and APIs available since **Java 5**: generics, wildcards, enhanced for, autoboxing, `Arrays.asList`. `Number.doubleValue()` is a method on `Number` used to read a value; for problems requiring exact decimal precision such as currency, choose an appropriate numeric model (such as `BigDecimal`) and do not rely on summing with `double`.

**Choosing a sufficiently general parameter type:** If you only want sequential iteration, you can use `Iterable<? extends Number>`; if you need element count or collection operations, use `Collection<? extends Number>`; only require `List<? extends Number>` when the problem needs `List`-specific operations like `get(index)`.

## 6. From the PECS Principle to Real API Signatures

A common rule in generic API design is **PECS — Producer Extends, Consumer Super**.

- **Producer (source supplying/reading `T`):** use `? extends T`.
- **Consumer (destination receiving/writing `T`):** use `? super T`.

Example of copying elements from a source list to a destination list:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class CopyExample {
    private CopyExample() {
    }

    public static <T> void appendAll(
            List<? super T> destination,
            List<? extends T> source) {
        for (T element : source) {
            destination.add(element);
        }
    }

    public static void main(String[] args) {
        List<Integer> source = Arrays.asList(3, 5, 8);
        List<Number> destination = new ArrayList<Number>();

        appendAll(destination, source);
        System.out.println(destination); // [3, 5, 8]
    }
}
```

In `appendAll`:

1. `<T>` is a **method type parameter**, linking the type relationship between source and destination.
2. `List<? extends T> source` is a source capable of supplying elements **assignable to `T`**.
3. `List<? super T> destination` is a destination capable of accepting elements of type `T`.
4. The compiler can infer a suitable `T` to call `appendAll(List<Number>, List<Integer>)`; the method body preserves type safety.

In the standard library, `Collections.copy` reflects this exact principle:

```java
public static <T> void copy(
        List<? super T> dest,
        List<? extends T> src)
```

This standard method **replaces existing elements at corresponding positions** in `dest` and requires `dest` to have at least as many elements as `src`. It differs from the `appendAll` method we just wrote, which **appends elements to the end of the list**. If `Collections.copy` is used with an empty destination list and a non-empty source, the call will fail at runtime because the destination does not have enough capacity/size.

Example of using `Collections.copy` properly:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Integer> source = Arrays.asList(1, 2, 3);
List<Number> destination = new ArrayList<Number>();
destination.add(0);
destination.add(0);
destination.add(0);

Collections.copy(destination, source);
System.out.println(destination); // [1, 2, 3]
```

For a method parameter that **both reads and writes elements**, do not mechanically apply PECS to replace it with `? extends T`. If a method needs to set a new element of type `T`, design constraints that permit safe writes, such as using `List<T>` when appropriate.

## 7. Distinguishing Upper-Bounded Wildcards from Similar Declarations

| Syntax | Interpretation | When to Use? |
| --- | --- | --- |
| `List<Number>` | A list **whose type argument is exactly `Number`**. | Need to add `Integer`, `Double`, etc. as `Number`; does not directly accept `List<Integer>`. |
| `List<? extends Number>` | A list with an unknown element type that is `Number` or a subtype. | Reading numbers from multiple kinds of lists without knowing the exact subtype. |
| `List<? super Integer>` | A list with an unknown element type that is `Integer` or a supertype. | Adding `Integer` to a suitable destination; reading safely is at minimum `Object`. |
| `List<?>` | A list with an unknown element type, without a specific bound requirement. | Only need operations independent of the element type or reading as `Object`. |
| `<T extends Number>` | **Declares a named type variable `T` with an upper bound** at class/method level. | Need to use or link the name `T` in multiple positions, e.g., return type matching input type. |

Comparing two valid methods:

```java
// Không cần đặt tên kiểu ẩn: nhận nhiều kiểu list và chỉ đọc số.
public static double sum(List<? extends Number> values) {
    double result = 0;
    for (Number value : values) {
        result += value.doubleValue();
    }
    return result;
}

// Cần giữ nguyên kiểu phần tử khi trả về:
public static <T extends Number> T first(List<T> values) {
    return values.get(0);
}
```

When calling `Integer n = first(List<Integer>)`, `T` is inferred as `Integer`, so the return value preserves that type. If only `Number first(List<? extends Number>)` is used, the subtype information is lost in the return type. For an empty list, both approaches to accessing the first element must check beforehand (otherwise `IndexOutOfBoundsException` is thrown).

**Watch the syntactic boundary:**

```java
public static <T extends Number> T first(List<T> xs) { ... }
//             ^^^^^^^^^^^^^^^
//             Khai báo biến kiểu T ở mức phương thức.

public static void printAll(List<? extends Number> xs) { ... }
//                                 ^^^^^^^^^^^^^^^^
//                                 Đối số kiểu wildcard của List.
```

Both lines above have the `extends` keyword, but they play different roles. In a type parameter declaration, multiple bounds can be listed using `<T extends Number & Comparable<T>>`. An upper-bounded wildcard only has the syntax `? extends Bound` with **a single bound**; do not write `? extends Number & Comparable<?>`.

## 8. Wildcard Capture: When You Need to Work with the Exact Hidden Type

Wildcards are often **captured** into an internal type variable created by the compiler. This explains why `List<? extends Number>` allows reading `Number` yet refuses adding `Integer` solely because `Integer extends Number`.

Sometimes an operation like "putting back the very element just read" is needed while preserving **the actual captured type**. A generic helper can express that relationship:

```java
import java.util.List;

public final class CaptureExample {
    private CaptureExample() {
    }

    public static void replaceFirstWithItself(
            List<? extends Number> values) {
        if (!values.isEmpty()) {
            replaceCaptured(values);
        }
    }

    private static <N extends Number> void replaceCaptured(List<N> values) {
        N first = values.get(0);
        values.set(0, first); // Ghi lại đúng kiểu N vừa đọc.
    }
}
```

This is a **type-safe** case, though the list object itself may still disallow `set` (e.g., an unmodifiable list), leading to `UnsupportedOperationException` at runtime. The example illustrates **capture conversion**, not a recommendation to replace an element with itself in application code.

When code reports an error like `capture of ? extends Number`, ask yourself: does the operation require passing a **concrete** value into a slot expecting the hidden type? If you need to maintain a relationship between values of the same hidden type, a helper with `<N>` may be the solution. Do not fix the error by casting to a raw `List` or suppressing warnings, as those lose type checking.

## 9. Common Mistakes

### Mistake 1 — Adding elements to a producer

```java
List<? extends Number> values = new ArrayList<Integer>();
// values.add(Integer.valueOf(7)); // compile-time error
```

**How to handle:** If you need to read lists of subtypes, keep `? extends Number`. If the logic truly requires adding arbitrary `Number`s, use a list declared as `List<Number>` and control how that parameter is created/received.

### Mistake 2 — Receiving the wrong type from a wildcard

```java
Number number = values.get(0); // Đúng về kiểu, nếu danh sách có phần tử.
// Integer integer = values.get(0); // Không được suy ra Integer.
```

`? extends Number` includes `List<Double>`, so elements read out cannot be assumed to be `Integer`. Only cast when there is a clear contract or runtime check; in most cases, simply operate through the `Number` API.

### Mistake 3 — Thinking `List<Integer>` can be assigned to `List<Number>`

```java
List<Integer> ints = new ArrayList<Integer>();
// List<Number> nums = ints;  // Sai: invariance.
List<? extends Number> nums = ints; // Hợp lệ cho chiều đọc.
```

**How to handle:** Use `? extends Number` on parameters receiving a read-only source, or use `? super Integer` on a destination receiving `Integer` values. Do not cast to bypass checking.

### Mistake 4 — Equating wildcards with immutable lists

```java
List<Integer> original = new ArrayList<Integer>();
original.add(1);
List<? extends Number> view = original;
view.clear();                     // Biên dịch được, danh sách mutable sẽ bị xóa.
System.out.println(original.size()); // 0
```

**How to handle:** If an API must not modify input data, specify the contract clearly and use only read operations; consider unmodifiable list forms or defensive copying when needed.

### Mistake 5 — Using `? extends T` when the primary goal is adding data

```java
// Không thể thêm Integer bất kỳ vào đích sau:
// static void addValue(List<? extends Integer> target, Integer value) {
//     target.add(value);
// }

// Nếu chỉ cần đích nhận Integer:
static void addValue(List<? super Integer> target, Integer value) {
    target.add(value);
}
```

`? super Integer` accepts `List<Integer>`, `List<Number>`, and `List<Object>`. Reading back from a `List<? super Integer>` variable only guarantees type `Object`, because the actual element type of the list may be `Object`.

## 10. Practice and Self-Check

### Exercise 1 — Fixing the signature of a statistics method

The following code only reads numbers yet does not accept `List<Integer>`:

```java
static double average(List<Number> values) {
    double total = 0;
    for (Number value : values) {
        total += value.doubleValue();
    }
    return total / values.size();
}
```

**Requirement:** Fix the signature to accept `List<Integer>`, `List<Double>`, `List<Number>`. Also decide how to handle an empty list.

**Suggested Answer:**

```java
static double average(List<? extends Number> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    double total = 0;
    for (Number value : values) {
        if (value == null) {
            throw new IllegalArgumentException("Không chấp nhận null");
        }
        total += value.doubleValue();
    }
    return total / values.size();
}
```

### Exercise 2 — Predict compile outcomes

Given the declarations:

```java
List<Integer> ints = new ArrayList<Integer>();
ints.add(10);
List<? extends Number> nums = ints;
```

Evaluate each statement:

| Statement | Result |
| --- | --- |
| `Number n = nums.get(0);` | Compiles. |
| `Object o = nums.get(0);` | Compiles. |
| `Integer n = nums.get(0);` | Does not compile: unknown subtype. |
| `nums.add(20);` | Does not compile: cannot arbitrarily add `Integer`. |
| `nums.add(null);` | Compiles at the type level; whether `null` is accepted at runtime depends on the list. |
| `nums.clear();` | Compiles; the underlying `ArrayList` will have all elements removed. |

### Exercise 3 — Designing an element-copying API

**Requirement:** A method reads elements from `List<Integer>` and adds them to `List<Number>`. Which pair of declarations should be used?

```java
public static <T> void append(
        List<? super T> destination,
        List<? extends T> source) {
    for (T item : source) {
        destination.add(item);
    }
}
```

The source uses `extends` because it **produces data of type `T`**; the destination uses `super` because it **consumes data of type `T`**. This is flexible, type-safe, and requires no casts.

### Review Questions

1. **Does `? extends Number` include `Number` itself?** Yes: an upper bound allows `Number` or a subtype.
2. **Why can't `add(Integer)` be called on `List<? extends Number>`?** Because the actual element type may be `Double` or another subtype.
3. **Can we write `? extends Runnable` even though `Runnable` is an interface?** Yes. `extends` applies to interface type bounds in generics as well.
4. **Does `List<? extends Number>` automatically become an immutable list?** No. It is a type constraint, not a modification-locking mechanism.
5. **When you need to preserve the exact input element type in the return value, what is preferred?** Declare a method `<T extends Number> T first(List<T> values)` to link the types.
6. **When the source is read and the destination is written, which principle is useful?** PECS: producer uses `extends`, consumer uses `super`.

## 11. Applying in Modern Java

**`? extends T` is not an outdated technique that has been replaced.** Whether a project uses Java 8, 17, 21, or newer JDKs, upper-bounded wildcards remain necessary to express type-safe relationships between collections. Streams, lambdas, the diamond operator, and factories like `List.of` arrived in later versions, but they did not change the principles of **generic invariance** and **PECS**.

When reviewing an API signature, ask three questions:

1. Does this collection parameter primarily **supply** elements of type `T`? If so, consider `? extends T`.
2. Does this parameter need to **receive** elements of type `T`? If so, consider `? super T` or `T` depending on the contract.
3. Is it necessary to keep an **exact link** between the input and output types? If so, consider a `<T>` method declaration instead of using only wildcards.

To accurately read a method's types, inspect both the **type parameter** declared at the start of the method (`<T>`) and the **wildcard** inside the parameter (`? extends T`). Both components complement each other, helping you write flexible APIs that remain compiler-checked.

## References

1. [Oracle Java Tutorials — Upper Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/upperBounded.html): syntax and `List<? extends Number>` examples.
2. [Oracle Java Tutorials — Wildcards and Subtyping](https://docs.oracle.com/javase/tutorial/java/generics/subtyping.html): illustration of invariance and relationships among generic types with wildcards.
3. [Oracle Java Tutorials — Guidelines for Wildcard Use](https://docs.oracle.com/javase/tutorial/java/generics/wildcardGuidelines.html): choosing `extends` and `super` by source/destination roles.
4. [Oracle Java Tutorials — Wildcard Capture and Helper Methods](https://docs.oracle.com/javase/tutorial/java/generics/capture.html): how generic helpers handle hidden types from wildcard capture.
5. [Java Language Specification, Section 4.5.1 — Type Arguments of Parameterized Types](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.5.1) and [Section 5.1.10 — Capture Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.10): formal rules for wildcards.
6. [Javadoc — Collections.copy](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html#copy(java.util.List,java.util.List)): `<T> copy(List<? super T>, List<? extends T>)` signature and destination size requirements.
