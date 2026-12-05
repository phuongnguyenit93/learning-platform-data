# Subtyping and Compatibility Between Wildcard Types

## 1. The Problem: Element Types Have Inheritance Relationships, What About Generics?

In Java, `Integer` is a subclass of `Number`, and `Number` is a subclass of `Object`. However, that **does not mean** `List<Integer>` is a subtype of `List<Number>`. Java generics, introduced in **Java 5**, are **invariant with respect to type parameters** (*invariance*): two specializations of a generic type with different type arguments do not automatically have an inheritance relationship with each other.

Wildcards (`?`) help describe a **set of acceptable type arguments**. From there, the compiler can permit certain safe assignments and method calls without giving up type checking.

This lesson focuses on the relationships still essential in modern Java:

- From concrete types to `? extends T`, `? super T`, and `?`.
- From one wildcard to another, including the compatibility directions of `extends` and `super`.
- Limits of assignments between generic types with wildcards.
- Effects of type relationships on reading/writing operations, API signature selection, and generic methods.

**Goal:** Be able to determine on your own whether an assignment like `List<? extends Integer>` → `List<? extends Number>` or `List<? super Number>` → `List<? super Integer>` compiles, and explain *why*.

## 2. Foundation: Do Not Confuse Inheritance with Generic Compatibility

Consider three types:

```java
Integer value = Integer.valueOf(10);
Number number = value;    // Hợp lệ: Integer là subtype của Number.
Object object = number;   // Hợp lệ: Number là subtype của Object.
```

For generic lists:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> integers = new ArrayList<Integer>();

// Không hợp lệ: List<Integer> KHÔNG là subtype của List<Number>.
// List<Number> numbers = integers;

// Hợp lệ: ArrayList<Integer> triển khai List<Integer>.
List<Integer> sameElementType = new ArrayList<Integer>();

// Hợp lệ nhờ wildcard có giới hạn trên.
List<? extends Number> numberSource = integers;
```

**Why can't `List<Integer>` be assigned to `List<Number>`?** If that assignment were valid, code using `List<Number>` would be allowed to add a `Double` into a list actually declared as `List<Integer>`. This breaks the type guarantee of `List<Integer>`.

Distinguish two kinds of relationships:

| Relationship | Result | Explanation |
| --- | --- | --- |
| `Integer` → `Number` | Valid | Ordinary subtype relationship. |
| `ArrayList<Integer>` → `List<Integer>` | Valid | `ArrayList<E>` implements `List<E>` with the **same** element type `E`. |
| `List<Integer>` → `List<Number>` | Invalid | Generics are invariant with respect to type arguments. |
| `List<Integer>` → `List<? extends Number>` | Valid | `Integer` satisfies the upper bound `Number`. |
| `List<Number>` → `List<? super Integer>` | Valid | `Number` is a supertype of `Integer`. |

Throughout this lesson, the notation `A → B` means **a value/variable of static type `A` can be assigned to a variable of type `B` without casting**. This notation describes an assignment checked by the compiler, not an operation that converts an object into a different list.

## 3. Three Wildcard Forms and Type Acceptance Directions

| Declaration Form | Possible Actual Element Types | What Is Guaranteed |
| --- | --- | --- |
| `List<? extends Number>` | `List<Integer>`, `List<Double>`, `List<Number>`, and other subtypes of `Number` | Every element read out is assignable to `Number`. |
| `List<? super Integer>` | `List<Integer>`, `List<Number>`, `List<Object>` | An `Integer` value can be added; when reading, only `Object` is guaranteed. |
| `List<?>` | `List<String>`, `List<Integer>`, `List<Object>`, ... | Element type is unknown; elements can be read as `Object`. |

Here, `? extends Number` means *a concrete unknown type at or below `Number`*; `? super Integer` means *a concrete unknown type at or above `Integer`*. You cannot interpret `?` as an independent type that arbitrarily changes on each read/write: within a single usage, the compiler must protect the consistency of that hidden type.

### Visualizing along the inheritance axis

```text
                  Object
                    |
                  Number
                 /      \
             Integer   Double

List<? extends Number>  chấp nhận các list có kiểu phần tử
                         là Number hoặc subtype của Number.

List<? super Integer>   chấp nhận các list có kiểu phần tử
                         là Integer, Number hoặc Object.

List<?>                 chấp nhận list với mọi kiểu phần tử
                         tham chiếu.
```

A single list object can simultaneously match multiple wildcards: `List<Number>` is compatible with both `List<? extends Number>` and `List<? super Integer>`. This overlap **does not** make the two wildcard types equivalent.

## 4. Compatibility Relationships of Upper-Bounded Wildcards: `extends`

If `S` is a subtype of `T`, then for the same generic type `G`, we have the common relationship:

```text
S <: T
    => G<? extends S> <: G<? extends T>
```

The **wider** the upper bound, the more concrete type arguments the wildcard type accepts. For example, `Integer <: Number <: Object`:

```java
import java.util.ArrayList;
import java.util.List;

List<? extends Integer> integers = new ArrayList<Integer>();

List<? extends Number> numbers = integers;  // Hợp lệ.
List<? extends Object> objects = numbers;   // Hợp lệ.
List<?> anything = objects;                 // Hợp lệ.
```

Illustrating assignment compatibility:

```text
List<? extends Integer>
          |
          v
List<? extends Number>
          |
          v
List<? extends Object>
          |
          v
  (có thể dùng như List<?>)
```

`List<?>` in terms of accepting ordinary lists is close to `List<? extends Object>`; in both cases you can only read elements under the guaranteed type `Object`. They do not carry information to infer a more specific bound like `Number`.

The following assignments are **invalid**:

```java
List<? extends Number> numbers = new ArrayList<Integer>();

// Không hợp lệ: Number có thể là Double, không chắc là Integer.
// List<? extends Integer> onlyIntegers = numbers;

List<?> unknown = new ArrayList<String>();

// Không hợp lệ: List<?> có thể chứa String.
// List<? extends Number> numeric = unknown;
```

**Rule of thumb:** With two types both using `? extends`, moving from a **narrow** bound (subtype) to a **wide** bound (supertype) is safe. The reverse direction is not guaranteed.

## 5. Compatibility Relationships of Lower-Bounded Wildcards: `super`

For `? super T`, the compatibility direction is **reversed** compared to `? extends T`.

If `S <: T`, then:

```text
S <: T
    => G<? super T> <: G<? super S>
```

For instance, `Integer <: Number`. A list capable of holding any `Number` can certainly hold `Integer`; however, a list only guaranteed to hold `Integer` is not necessarily able to hold any `Number`.

```java
import java.util.ArrayList;
import java.util.List;

List<? super Number> numberSink = new ArrayList<Object>();

// Hợp lệ: đích chấp nhận Integer vì đã chấp nhận Number.
List<? super Integer> integerSink = numberSink;
integerSink.add(Integer.valueOf(7));

// Hợp lệ: mọi tham số kiểu vẫn là một kiểu tham chiếu.
List<?> unknown = integerSink;
Object first = unknown.get(0);
```

This relationship can be depicted as:

```text
List<? super Object>
         |
         v
List<? super Number>
         |
         v
List<? super Integer>
         |
         v
       List<?>
```

At each arrow, **the type above is assignable to the type below**. Do not read the diagram as the list changing its element type upon assignment: the exact same `ArrayList<Object>` instance can be referenced through multiple variables with different operational capabilities.

The reverse direction is invalid:

```java
List<? super Integer> integerSink = new ArrayList<Integer>();

// Không hợp lệ: integerSink có thể là List<Integer>,
// nên không chắc nhận được một Number bất kỳ.
// List<? super Number> numberSink = integerSink;
```

**Rule of thumb:** With two types both using `? super`, moving from a **supertype bound** to a **subtype bound** makes the assignment safe. This is a form of *use-site contravariance* (use-site variance).

## 6. Assignment Check Table: Valid and Invalid Cases

Assume the types `Integer <: Number <: Object`; examples do not use raw types or casts:

| Source Type | Target Type | Assignable? | Reason |
| --- | --- | --- | --- |
| `List<Integer>` | `List<Number>` | **No** | Generics are invariant. |
| `List<Integer>` | `List<? extends Number>` | **Yes** | `Integer` falls within upper bound `Number`. |
| `List<Double>` | `List<? extends Number>` | **Yes** | `Double` is also a subtype of `Number`. |
| `List<Object>` | `List<? extends Number>` | **No** | `Object` is broader than `Number`. |
| `List<Number>` | `List<? super Integer>` | **Yes** | `Number` is a supertype of `Integer`. |
| `List<Object>` | `List<? super Integer>` | **Yes** | `Object` is a supertype of `Integer`. |
| `List<Integer>` | `List<? super Number>` | **No** | Cannot add `Double` as a `Number` into `List<Integer>`. |
| `List<? extends Integer>` | `List<? extends Number>` | **Yes** | Upper bound is widened. |
| `List<? extends Number>` | `List<? extends Integer>` | **No** | Cannot narrow the upper bound. |
| `List<? super Number>` | `List<? super Integer>` | **Yes** | Lower bound is narrowed. |
| `List<? super Integer>` | `List<? super Number>` | **No** | Cannot widen the lower bound like this. |
| `List<? extends Number>` | `List<?>` | **Yes** | Target type requires no numeric bound. |
| `List<? super Integer>` | `List<?>` | **Yes** | `List<?>` accepts any element type. |
| `List<?>` | `List<? extends Number>` | **No** | Elements of `List<?>` may not be `Number`. |

### Example you can place in a Java 5 program

```java
import java.util.ArrayList;
import java.util.List;

public class WildcardAssignments {
    public static void main(String[] args) {
        List<Integer> integers = new ArrayList<Integer>();
        integers.add(12);

        List<Number> numbers = new ArrayList<Number>();
        numbers.add(Integer.valueOf(15));

        List<Object> objects = new ArrayList<Object>();
        objects.add("khác kiểu số");

        List<? extends Number> readIntegers = integers;
        List<? extends Number> readNumbers = numbers;
        List<? super Integer> writeIntoNumbers = numbers;
        List<? super Integer> writeIntoObjects = objects;

        List<? extends Object> anyRead = readIntegers;
        List<?> anyList = writeIntoObjects;

        Number first = readIntegers.get(0);
        writeIntoNumbers.add(Integer.valueOf(20));
        writeIntoObjects.add(Integer.valueOf(21));

        System.out.println(first);                 // 12
        System.out.println(readNumbers.get(0));    // 15
        System.out.println(anyRead.size());        // 1
        System.out.println(anyList.size());        // 2
    }
}
```

Each assignment changes the **static reference type** the compiler uses to check operations. They do not copy the list. Changes made through one reference are visible through other references pointing to the same object.

## 7. No General Relationship Can Be Inferred Between `? extends T` and `? super T`

The two wildcards have different meanings:

- `List<? extends Number>`: elements read out are always `Number` or a subtype; suitable for a **source supplying numbers**.
- `List<? super Integer>`: `Integer` can be added; suitable for a **destination receiving `Integer`**.

There is no general assignment rule from one form to the other:

```java
List<? extends Number> source = new ArrayList<Double>();

// Không hợp lệ: nếu đích là List<Double>, không thể thêm Integer.
// List<? super Integer> target = source;

List<? super Integer> sink = new ArrayList<Object>();

// Không hợp lệ: nếu sink thực sự là List<Object>,
// thì phần tử đọc ra không đảm bảo thuộc Number.
// List<? extends Number> numericSource = sink;
```

**A concrete object can fit both forms** without making assignments between **the two wildcard variables** valid:

```java
List<Number> data = new ArrayList<Number>();

List<? extends Number> reader = data; // Hợp lệ.
List<? super Integer> writer = data;  // Hợp lệ.

// Không suy ra được rằng hai kiểu wildcard nói chung tương thích.
// List<? super Integer> otherWriter = reader; // Lỗi.
// List<? extends Number> otherReader = writer; // Lỗi.
```

The reason lies in the **static type information** each variable retains. `reader` does not say the real list is `List<Number>`; it could also be `List<Double>`. `writer` does not say the real list is `List<Number>`; it could be `List<Object>`.

## 8. Type Relationships Determine Reading/Writing Operations

Whether an assignment is valid is one thing; **operational capability** on the variable after assignment is another.

| Variable | Under which type is `get(0)` safely read? | Which non-`null` elements are type-safe to `add`? |
| --- | --- | --- |
| `List<Number> values` | `Number` | `Number` and its subtypes. |
| `List<? extends Number> values` | `Number` | No ordinary value is guaranteed. |
| `List<? super Integer> values` | `Object` | `Integer` and its subtypes. |
| `List<?> values` | `Object` | No ordinary value is guaranteed. |

Example:

```java
List<Integer> original = new ArrayList<Integer>();
original.add(3);

List<? extends Number> producer = original;
Number n = producer.get(0); // Được đọc dưới kiểu Number.
// producer.add(Integer.valueOf(4)); // Lỗi biên dịch.

List<? super Integer> consumer = original;
consumer.add(Integer.valueOf(4));  // Được thêm Integer.
Object readBack = consumer.get(0); // Chỉ chắc chắn kiểu Object.
// Integer exact = consumer.get(0); // Lỗi biên dịch.
```

**Common point of misunderstanding:** `? extends Number` does not create an immutable collection. `producer.clear()` or `producer.remove(0)` can still compile because they do not require supplying an element of the hidden type. `add(null)` can also pass type checking, yet a specific list may forbid `null`. An unmodifiable list may throw `UnsupportedOperationException` on `clear`/`add` even when the static type allows the call.

The common design rule **PECS** (*Producer Extends, Consumer Super*) accurately describes both directions:

> If a parameter primarily **supplies `T`** to a method, consider `? extends T`. If it primarily **receives `T`**, consider `? super T`.

PECS is a tool for designing API signatures; it does not replace checking elements, mutability, or other business conditions.

## 9. Applying to Generic Methods and Collections

### 9.1. Methods accepting a read-only source

```java
import java.util.List;

public static double sum(List<? extends Number> values) {
    double result = 0.0;
    for (Number value : values) {
        if (value == null) {
            throw new IllegalArgumentException("Không chấp nhận null");
        }
        result += value.doubleValue();
    }
    return result;
}
```

`sum(List<Integer>)`, `sum(List<Double>)`, and `sum(List<Number>)` can all compile. A signature `sum(List<Number>)` would miss the first two cases. When exact decimal or monetary calculations are needed, summing with `double` has precision limitations; this example is only used to illustrate type relationships.

### 9.2. Methods both reading from a source and adding to a destination

General signature connecting type `T` between source and destination:

```java
import java.util.List;

public static <T> void append(
        List<? super T> destination,
        List<? extends T> source) {
    for (T item : source) {
        destination.add(item);
    }
}
```

Calling with different types:

```java
List<Integer> integers = new ArrayList<Integer>();
integers.add(1);
integers.add(2);

List<Number> numbers = new ArrayList<Number>();
List<Object> objects = new ArrayList<Object>();

append(numbers, integers); // Hợp lệ: Number nhận Integer.
append(objects, integers); // Hợp lệ: Object nhận Integer.
// append(integers, numbers); // Không hợp lệ: đích không nhận Number bất kỳ.
```

**Note:** The snippet above assumes `java.util.List` and `java.util.ArrayList` are imported, and `append` is declared in a callable scope. `append` requires the destination to support `add`; an unmodifiable list can still cause a runtime error.

In the standard library, the signature of `Collections.copy` also expresses this relationship:

```java
public static <T> void copy(
        List<? super T> dest,
        List<? extends T> src)
```

Despite the same **source `extends`, destination `super`** idea, `Collections.copy` **overwrites existing slots** in `dest` and requires the destination list to have at least as many elements as the source list; it does not append elements to the end like `append`.

Valid example:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Integer> src = Arrays.asList(2, 4, 6);
List<Number> dest = new ArrayList<Number>();
dest.add(0);
dest.add(0);
dest.add(0);

Collections.copy(dest, src);
System.out.println(dest); // [2, 4, 6]
```

### 9.3. When is `<T>` needed instead of only wildcards?

The following two signatures have different goals:

```java
// Đọc chung như Number: không cần giữ subtype khi trả về.
public static Number firstAsNumber(List<? extends Number> xs) {
    return xs.get(0);
}

// Trả về đúng kiểu phần tử T được suy luận từ đầu vào.
public static <T extends Number> T firstExact(List<T> xs) {
    return xs.get(0);
}
```

`firstExact(List<Integer>)` has return type `Integer`; `firstAsNumber(List<Integer>)` has static return type `Number`. Both examples assume the list is non-empty. `<T extends Number>` **declares the method's type parameter**, whereas `? extends Number` **places a wildcard as `List`'s type argument**.

## 10. Be Careful with Nested Generics

A valid type relationship on the inside **does not automatically** make the entire outer type compatible:

```java
import java.util.ArrayList;
import java.util.List;

List<List<Integer>> groups = new ArrayList<List<Integer>>();

// Không biên dịch: List<List<Integer>> không phải
// List<List<? extends Number>> do List<...> bên ngoài invariant.
// List<List<? extends Number>> wrong = groups;

// Hợp lệ: wildcard nằm ở cấp ngoài và cấp trong.
List<? extends List<? extends Number>> readableGroups = groups;
```

Step-by-step explanation:

1. `List<Integer>` is compatible with `List<? extends Number>`.
2. However, `List<List<Integer>>` is **not** compatible with `List<List<? extends Number>>` because the type parameter of the **outer `List`** is invariant.
3. `List<? extends List<? extends Number>>` properly solves the read-only need: it accepts an outer list whose elements are a suitable subtype of `List<? extends Number>`.

When reading `readableGroups.get(0)`, you can use the value as `List<? extends Number>`; elements read from the inner list can be used as `Number`. You must not, however, add an arbitrary inner list into `readableGroups`.

Similarly, with `Map<K, V>`, **the two type arguments are checked independently**:

```java
import java.util.HashMap;
import java.util.Map;

Map<Integer, String> original = new HashMap<Integer, String>();

Map<? extends Number, ? extends CharSequence> readable = original;
// Number key = readable.keySet().iterator().next();
// CharSequence value = readable.get(Integer.valueOf(1));
```

In the `Map` example, both key and value are viewed through upper-bounded wildcards. You cannot arbitrarily `put` a `Number` key and `CharSequence` value because the actual types might indeed be `Integer` and `String`. `Map.get(Object)` is a method accepting `Object`; a successful read call does not prove that the same key can be `put` into the map.

## 11. Compilation Errors, Wildcard Capture, and Fixes

### Error 1: Assigning `extends` in the reverse direction

```java
List<? extends Number> values = new ArrayList<Integer>();
// List<? extends Integer> narrower = values; // Sai.
```

Because `values` could also represent `List<Double>`, it cannot be guaranteed to contain only `Integer`. If the API genuinely only accepts integers, require an appropriate type directly in the signature or handle data under a clear contract.

### Error 2: Assigning `super` in the reverse direction

```java
List<? super Integer> values = new ArrayList<Integer>();
// List<? super Number> widerInput = values; // Sai.
```

You cannot promise callers that a list accepts any `Number` when the actual value may only be `List<Integer>`.

### Error 3: Confusing the actual object's type with the variable's static type

```java
List<Integer> original = new ArrayList<Integer>();
List<? extends Number> reader = original;

// Trình biên dịch không dùng kiến thức rằng lúc đầu reader
// nhận original để cho phép thêm Integer qua wildcard.
// reader.add(Integer.valueOf(1)); // Sai.
```

The `reader` reference could be assigned a list of another subtype elsewhere in the code, so the compiler must respect **the `List<? extends Number>` signature**.

### Error 4: Two wildcards are not necessarily the same hidden type

```java
public static void appendWrong(
        List<? extends Number> a,
        List<? extends Number> b) {
    // b.add(a.get(0)); // Sai: kiểu phần tử ẩn của a và b có thể khác nhau.
}
```

For instance, `a` could be `List<Integer>`, while `b` is `List<Double>`. To express a source/destination relationship, use a type parameter `<T>` along with `? extends T` and `? super T` as in `append`.

### Error 5: Needing to preserve one exact hidden type in an internal operation

`List<?>` allows reading elements as `Object`, yet calling `set(index, Object)` is unsafe. When you only want to swap **two elements of the very same list**, a generic helper can *capture* the hidden type:

```java
import java.util.List;

public static void swapFirstTwo(List<?> values) {
    if (values.size() < 2) {
        return;
    }
    swapCaptured(values);
}

private static <T> void swapCaptured(List<T> values) {
    T first = values.get(0);
    values.set(0, values.get(1));
    values.set(1, first);
}
```

`swapCaptured` uses **the same `T`** for both operations in the list, so it does not introduce elements of another type. This is the **wildcard capture** technique from Java 5 generics and is still used by the compiler. If the actual list forbids modification, the `set` operation may still throw `UnsupportedOperationException` at runtime.

Avoid using raw types or unchecked casts to "fix" type errors: those approaches defeat compile-time mistake detection.

## 12. Exercises with Solutions

### Exercise 1 — Determine which assignments are valid

Given the variables:

```java
List<Integer> a = new ArrayList<Integer>();
List<Number> b = new ArrayList<Number>();
List<Object> c = new ArrayList<Object>();
```

Predict the outcome:

| Statement | Result | Explanation |
| --- | --- | --- |
| `List<? extends Number> x = a;` | **Valid** | `Integer <: Number`. |
| `List<? super Integer> x = b;` | **Valid** | `Number :> Integer`. |
| `List<? super Number> x = a;` | **Invalid** | `Integer` cannot accept every `Number`. |
| `List<? extends Number> x = c;` | **Invalid** | `Object` is not guaranteed to be `Number`. |
| `List<?> x = c;` | **Valid** | Unbounded wildcard accepts every element type. |

### Exercise 2 — Determine the right direction between two wildcards

```java
List<? extends Integer> exInt = new ArrayList<Integer>();
List<? extends Number> exNumber = exInt; // Đúng.

List<? super Number> superNumber = new ArrayList<Object>();
List<? super Integer> superInt = superNumber; // Đúng.

// List<? extends Integer> back1 = exNumber; // Sai.
// List<? super Number> back2 = superInt;     // Sai.
```

Answer: `extends` allows converting from a **narrower upper bound → wider**; `super` allows converting from a **wider lower bound → narrower**.

### Exercise 3 — Choose the right signature for an API

Requirement: a method takes `Integer` values from a source list and adds them to a destination list that can be `List<Integer>`, `List<Number>`, or `List<Object>`. Which type should be used for the destination?

**Answer:** `List<? super Integer>` because all three list types can hold `Integer`.

```java
public static void appendIntegers(
        List<? super Integer> target,
        List<? extends Integer> source) {
    for (Integer value : source) {
        target.add(value);
    }
}
```

Because `Integer` is `final`, the `? extends Integer` bound here generally creates no more capability than `List<Integer>`. In general APIs, writing `<T> append(List<? super T>, List<? extends T>)` is more flexible and expresses type relationships more clearly.

### Exercise 4 — Nested generics

Why does the following snippet not compile?

```java
List<List<Integer>> groups = new ArrayList<List<Integer>>();
// List<List<? extends Number>> view = groups;
```

**Answer:** The outer `List`'s element type is required to be exactly `List<? extends Number>`, whereas `groups` has the exact element type `List<Integer>`. Wildcard relationships at the inner layer do not break invariance at the outer layer. If the goal is read-only, you can use:

```java
List<? extends List<? extends Number>> view = groups;
```

### Self-Check Questions

1. **Is `List<Integer>` a subtype of `List<Number>`?** No; generics are invariant.
2. **Is `List<? extends Integer>` assignable to `List<? extends Number>`?** Yes.
3. **Is `List<? super Number>` assignable to `List<? super Integer>`?** Yes.
4. **Is `List<? extends Number>` directly assignable to `List<? super Integer>`?** There is no rule permitting that assignment in the general case.
5. **Under which type is reading `List<? super Integer>` always safe?** `Object`.
6. **Under which type is reading `List<? extends Number>` always safe?** `Number` (`Object` can also be used).
7. **Does `List<?>` make an object immutable?** No; it only restricts operations according to static type information.
8. **Is `<T>` needed when a method only reads `Number` without returning a specific subtype?** Usually not; `List<? extends Number>` is sufficient.

## 13. Principles for Applying in Modern Java

When reading a generic signature with wildcards, identify the **outer generic type**, the **bounds of inner type arguments**, and the **data usage direction**. With `S <: T`, the two core relationships to remember are:

```text
G<? extends S>  ->  G<? extends T>   // extends: subtype -> supertype
G<? super T>    ->  G<? super S>     // super: supertype -> subtype

G<S>            -X-> G<T>           // Không tự động hợp lệ
                                        // chỉ vì S <: T
```

In addition, `G<? extends T>` and `G<? super T>` can always be used via `G<?>` for the same generic type `G`, whereas reverse assignment from `G<?>` requires bound information that the variable does not typically retain.

In modern Java, lambdas, Streams, the diamond operator, and newer methods can make collection-handling code more concise, yet **do not change these generic compatibility rules**. When you need a flexible yet safe API, use PECS, consider `<T>` to link types across multiple parameters, and avoid casting to bypass compiler errors.

## References

1. [Oracle Java Tutorials — Wildcards and Subtyping](https://docs.oracle.com/javase/tutorial/java/generics/subtyping.html): type relationships among `List<Integer>`, `List<? extends Number>`, and `List<?>`.
2. [Oracle Java Tutorials — Upper Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/upperBounded.html): rules for reading from `? extends T`.
3. [Oracle Java Tutorials — Lower Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/lowerBounded.html): rules for writing to `? super T`.
4. [Oracle Java Tutorials — Guidelines for Wildcard Use](https://docs.oracle.com/javase/tutorial/java/generics/wildcardGuidelines.html): the PECS principle and choosing wildcards by role.
5. [Oracle Java Tutorials — Wildcard Capture and Helper Methods](https://docs.oracle.com/javase/tutorial/java/generics/capture.html): using generic methods to capture hidden types.
6. [Java Language Specification, Section 4.5.1 — Type Arguments of Parameterized Types](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.5.1), [Section 4.10.2 — Subtyping among Class and Interface Types](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.10.2), and [Section 5.1.10 — Capture Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.10): standard rules on type containment, subtyping, and wildcard capture.
