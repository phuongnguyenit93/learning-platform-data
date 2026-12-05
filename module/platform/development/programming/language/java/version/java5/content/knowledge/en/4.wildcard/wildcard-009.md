# Wildcard Capture Conversion and Compiler-Inferred Type Variables

> **Chapter:** Wildcard · **Module:** `JAVA_VERSION_JAVA5`  
> **Scope:** Explains how the Java compiler handles wildcard type arguments such as `?`, `? extends T`, and `? super T` using **capture conversion**, as well as why generic methods with named type parameters can handle operations that direct wildcard code cannot express. This mechanism is a foundation from Java 5 and still applies in modern Java.

## 1. Learning Outcomes

After this lesson, you will:

1. Understand that a wildcard represents **a concrete yet unnamed type**, not an arbitrary type that can change within the same collection.
2. Explain **capture conversion**: the compiler assigns a temporary internal notation for the unknown type, such as `CAP#1`.
3. Read error messages like `CAP#1`, `CAP#2` without mistaking them for classes or type parameters that must be declared in source code.
4. Write a **generic helper method** yourself to safely operate on a `List<?>`.
5. Understand the differences among `? extends T`, `? super T`, `?`, and their effects on reading/writing operations.
6. Recognize why two wildcards in two independent positions cannot automatically be treated as the same type.
7. Use capture conversion in the right places, avoiding unchecked casts and raw types when designing APIs.

**Core idea:** `List<?>` is a parameterized type whose **type argument is hidden from the user of that reference**. The compiler can temporarily name this unknown type while checking an operation. That is *capture*. This does not mean the elements must belong to the same runtime class: for instance, a `List<Object>` can contain both strings and numbers.

## 2. The Problem: Knowing Elements Exist Without Knowing the Exact Type

Consider two lists:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
List<Integer> scores = new ArrayList<>(List.of(8, 9));

List<?> unknownNames = names;
List<?> unknownScores = scores;
```

For the `unknownNames` variable, the compiler does not retain the information "must be `String`" directly in **the variable's declared type**. The `List<?>` type allows referring to `List<String>`, `List<Integer>`, and many other `List<X>` types.

The following operations are valid:

```java
Object name = unknownNames.get(0);
int count = unknownNames.size();

for (Object element : unknownNames) {
    System.out.println(element);
}
```

Operations writing concrete elements are generally rejected:

```java
// unknownNames.add("Mai");  // LỖI BIÊN DỊCH
// unknownNames.add(42);     // LỖI BIÊN DỊCH
unknownNames.add(null);      // Hợp lệ về kiểu; runtime còn phụ thuộc list có hỗ trợ thêm
```

Why is `add("Mai")` blocked even though the actual object is a `List<String>`? Because the code only sees `List<?>`. The list could be `List<Integer>` when received from another call; the compiler cannot allow adding a `String` to every `List<?>`.

Note: `List.of(...)` (Java 9+) creates a list that cannot be modified through its API; the example uses `new ArrayList<>(...)` to have a modifiable list. The `add(null)` operation above is possible at the **type** level, yet will increase the list's size; it should not be used to "test" capture in real systems.

## 3. What Is Capture Conversion?

**Capture conversion** is a type conversion step specified in the *Java Language Specification* (JLS `5.1.10). When processing a parameterized type containing a wildcard, the compiler can replace the wildcard with **a fresh type variable, unique to that capture**, with appropriate upper/lower bounds.

Visualization:

```text
Kiểu được viết trong source       Kiểu compiler có thể suy xét nội bộ
----------------------------      ------------------------------------
List<?>                             List<CAP#1>
List<? extends Number>              List<CAP#2 extends Number>
List<? super Integer>               List<CAP#3 super Integer, extends Object>
```

This is an **explanatory model**, not Java syntax for declaring `CAP#1`. Some compilers (especially `javac`) print type notations like `CAP#1` in error diagnostics to help readers see that distinct unknown types are involved. The numbering and presentation may vary depending on the call, capture site, or tool version.

### 3.1. What capture *does*

- Preserves the information that **a wildcard at a checking step** represents an unknown type with bounds.
- Allows a generic algorithm to handle input and output values under **the same inferred type parameter** when appropriate.
- Preserves type-safety checks without needing to know `String`, `Integer`, or another concrete type.

### 3.2. What capture *does not do*

- Does not create extra Java classes, objects, threads, or a separate runtime type.
- Does not turn `List<?>` into `List<Object>` or into a `List<T>` that source code can refer to by `CAP#1`.
- Does not turn two wildcards in two independent variables into the same type.
- Does not bypass the invariance (*invariance*) principle of `List<T>`.
- Cannot be used to bypass null checks, data immutability, or thread safety.

**Terminology distinction:** `T` in `<T> void helper(List<T> list)` is a **type parameter declared by the programmer**. `CAP#1` is a display name **assigned by the compiler to the captured wildcard type** during analysis. When calling the helper, type inference can use capture to bind `T` to that unknown type; these are two related concepts, not identical ones.

## 4. Why Can `get` and `set` on the Same `List<?>` Produce an Error?

Suppose we want to replace the first element with its own current value. Conceptually, this is a safe operation:

```java
static void replaceWithItself(List<?> values) {
    // values.set(0, values.get(0)); // LỖI BIÊN DỊCH
}
```

Why does the compiler reject it, when both calls appear to use the same `values`?

- `values.get(0)` is evaluated through a capture at the read site.
- `values.set(0, ...)` requires a value of the exact captured type at the receiving site.
- The compiler **cannot necessarily prove** that the two temporary captured types at the two expression positions are the same type, even when originating from the same `values` variable.
- In a code region that only has the type `List<?>`, there is no named type parameter `T` available across the expression to bind the two operations together.

The `javac` error message can look like the following illustration (the order and `CAP` numbering may differ):

```text
incompatible types: Object cannot be converted to CAP#1
  where CAP#1 is a fresh type-variable
    CAP#1 extends Object from capture of ?
```

The message states that the method requires a value of the exact **captured** type, whereas the type the compiler can prove from the other expression is not narrow enough.

Subtle point: the fact that an operation *looks safe to a human* does not mean the compiler can express and prove that relationship from the visible wildcard signature. The cleanest solution is to **name the type relationship in a generic helper method**.

## 5. Generic Helper Method: Capturing a Wildcard into a Consistently Used `T`

Refactor the design into two methods:

```java
import java.util.List;

public final class CaptureHelpers {
    private CaptureHelpers() {}

    public static void replaceWithItself(List<?> values) {
        replaceWithItselfCaptured(values);
    }

    private static <T> void replaceWithItselfCaptured(List<T> values) {
        values.set(0, values.get(0)); // Biên dịch được
    }
}
```

### 5.1. What happens when called?

```text
Bên ngoài:
    List<?> values
          |
          | gọi generic method
          v
Compiler capture ? thành một kiểu tạm CAP#1
          |
          | suy luận T = CAP#1 cho lời gọi helper
          v
Trong helper:
    List<T> values
    T original = values.get(0);
    values.set(0, original);    // Giá trị đọc và kiểu được chấp nhận cùng là T
```

Inside the body of `replaceWithItselfCaptured`, every use of `values` shares the same method **type parameter `T`**, so `get(0)` returns `T` and `set(0, ...)` accepts `T`. The compiler checks the entire method body under that relationship.

A usage program:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
List<?> exposed = names;

CaptureHelpers.replaceWithItself(exposed);
System.out.println(names); // [An, Bình]
```

The code uses `ArrayList` so `set` is allowed. If the list is empty, `get(0)` causes `IndexOutOfBoundsException`; if the list does not support modification, `set` may throw `UnsupportedOperationException`. Capture solves **type safety**, not guaranteeing the collection satisfies runtime preconditions.

### 5.2. A more useful example: swapping two elements

```java
static void swapFirstTwo(List<?> values) {
    if (values.size() < 2) {
        return;
    }
    swapFirstTwoCaptured(values);
}

private static <T> void swapFirstTwoCaptured(List<T> values) {
    T first = values.get(0);
    values.set(0, values.get(1));
    values.set(1, first);
}
```

The key point of `<T>`: the type `T` can be inferred from **any** concrete `List<?>` at the call site, yet within a single helper invocation, all positions using `T` share the same type meaning.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
List<Integer> scores = new ArrayList<>(List.of(8, 9));

swapFirstTwo(names);  // [Bình, An]
swapFirstTwo(scores); // [9, 8]
```

You do not need to create a helper if the task has nowhere that needs to bind an unknown type. For example, simply reading `List<?>` and printing `Object` is enough. A helper fits when there is an **operation across multiple positions depending on the same hidden type**.

## 6. Capture of `? extends Bound`: Knowing the Upper Bound

Consider:

```java
List<? extends Number> numbers = List.of(10, 20, 30);
```

The compiler knows the element type is **an unknown subtype of `Number`**. Capture can be visualized as:

```text
List<? extends Number>
      |
      v
List<CAP#1>  với CAP#1 là subtype của Number
```

Therefore:

```java
Number first = numbers.get(0);       // Hợp lệ
double value = numbers.get(0).doubleValue(); // Hợp lệ

// numbers.add(42);                 // LỖI BIÊN DỊCH
// numbers.set(0, 42);              // LỖI BIÊN DỊCH
```

Because `CAP#1` could be `Integer`, `Double`, or another subtype of `Number`, the compiler does not allow inserting `Integer` based solely on knowing "subtype of `Number`".

**Read and write permission model:**

| With `List<? extends Number>` | Allowed | Why |
| --- | --- | --- |
| Read element into `Number` | Yes | Every element is a subtype of `Number` |
| Call `doubleValue()` on the read element | Yes | Method declared by `Number` |
| Add a concrete `Integer` | No | The hidden type could be `Double` |
| Add a concrete `Number` | No | The hidden type could be narrower than `Number` |
| Add `null` (if the collection supports it) | Valid at compile time | `null` can convert to any reference type |

### 6.1. Capture when calling a bounded generic method

Method:

```java
static <T extends Number> T firstOf(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }
    return values.get(0);
}
```

Can be called with a `List<? extends Number>`:

```java
List<? extends Number> unknown = List.of(1, 2, 3);
Number first = firstOf(unknown);
```

At the call site, the compiler can capture the wildcard to infer a valid `T` within the method scope. The result can still only be used by the caller with the `Number` guarantee visible from the `unknown` variable.

No list creation or element copying is needed to "create" a capture. This is a **static type-checking** mechanism.

## 7. Capture of `? super Bound`: Knowing the Lower Bound

Consider a list receiving `Integer`:

```java
List<? super Integer> sink = new ArrayList<Number>();
sink.add(10);
sink.add(Integer.valueOf(20));
```

The compiler knows the element type is **`Integer` or a supertype of `Integer`**. This can be visualized as:

```text
List<? super Integer>
      |
      v
List<CAP#2> với:
  giới hạn dưới: Integer
  giới hạn trên: Object (với List<E> không có bound khác)
```

Result:

```java
sink.add(30);           // Đúng: Integer
Object result = sink.get(0); // Đúng: đọc ít nhất được Object

// Integer wrong = sink.get(0); // LỖI BIÊN DỊCH
// sink.add(3.5);               // LỖI: Double không được bảo đảm hợp lệ
```

One cannot automatically read an `Integer` because `sink` could actually be `List<Object>` or `List<Number>`, containing values other than `Integer`.

| Wildcard | What Is Known About Elements | Safe Read | Safe Write (excluding `null`) |
| --- | --- | --- | --- |
| `?` | Concrete type unknown | `Object` | None |
| `? extends Number` | A subtype of `Number` | `Number` | None |
| `? super Integer` | `Integer` or a supertype of it | `Object` | `Integer` and subtypes of `Integer` (if any) |
| `? extends CharSequence` | A subtype of `CharSequence` | `CharSequence` | None |

Since `Integer` is a `final` class, practical examples only use `Integer` itself. With another bound that has subclasses, values of subtypes of the lower bound can also be written if assignable to that bound.

## 8. Capture Also Respects Bounds Declared by the Generic Type

Capture bounds do not depend solely on `? extends`/`? super`; they also must respect **the type parameter bounds in the generic class/interface definition**.

Example:

```java
final class NumberHolder<N extends Number> {
    private final N value;

    NumberHolder(N value) {
        this.value = value;
    }

    N get() {
        return value;
    }
}
```

When used:

```java
NumberHolder<?> anyNumber = new NumberHolder<>(Integer.valueOf(7));
Number n = anyNumber.get();  // Đúng: upper bound mặc định của N là Number
```

Unlike `List<?>` (`List`'s parameter `E` has an implicit bound of `Object`), `NumberHolder<?>` still knows the internal element is at least a `Number` because the original class declared `N extends Number`.

Similarly:

```java
NumberHolder<? extends Integer> exactOrSub =
        new NumberHolder<>(Integer.valueOf(8));

Number a = exactOrSub.get();
Integer b = exactOrSub.get(); // Đúng: bound trên là Integer

NumberHolder<? super Integer> intOrSuper =
        new NumberHolder<Number>(42);

Number c = intOrSuper.get();  // Đúng: giới hạn trên vẫn là Number
```

In the final example, the capture has lower bound `Integer` and upper bound `Number` from the type parameter declaration. This is why you should not memorize mechanically that every `? super X` reads out as `Object`: that holds for common containers with no tighter bound, such as `List<E>`.

> **Essence:** A capture is a fresh type variable with **bounds**; bounds are derived from the wildcard **and** from where the original type parameter was declared.

## 9. Two Distinct Wildcards Are Not Automatically the Same Type

This is the most common mistake causing errors when starting to learn capture.

```java
static void copyFirstWrong(List<?> source, List<?> destination) {
    // destination.set(0, source.get(0)); // LỖI BIÊN DỊCH
}
```

Both `source` and `destination` are written `List<?>`, yet they could easily be:

```java
List<String> source = List.of("An");
List<Integer> destination = new ArrayList<>(List.of(0));
```

If the compiler allowed arbitrary copying, a `String` would be placed into a `List<Integer>`. Thus, two captures must be treated as **independent** unless the method signature expresses a proper relationship.

### 9.1. Fix: link types using a named generic method

When wanting to copy between two lists with **the same element type `T`**:

```java
static <T> void copyFirstSameType(List<T> source, List<T> destination) {
    if (source.isEmpty() || destination.isEmpty()) {
        return;
    }
    destination.set(0, source.get(0));
}
```

Call:

```java
List<String> from = List.of("Mai");
List<String> to = new ArrayList<>(List.of("An"));

copyFirstSameType(from, to); // to = [Mai]
```

**Be careful:** This generic method expresses a relationship through **an inferable type parameter `T`**. In certain calls with different types, the compiler may infer a common supertype (e.g., `Object`) if the signature permits; `<T>` is not an assertion that the two arguments must have identical literal type declarations. What matters is that inside the method body, every operation is valid for the `T` the compiler finds. If the API needs to **guarantee the exact same type at a business level**, you must design an appropriate contract.

### 9.2. More flexible API: use producer/consumer

If you want to copy from a source containing a subtype into a destination accepting a supertype, it can be expressed as:

```java
static <T> void copyFirst(
        List<? extends T> source,
        List<? super T> destination) {

    if (source.isEmpty() || destination.isEmpty()) {
        return;
    }

    T value = source.get(0);  // Source sản xuất T
    destination.set(0, value); // Destination tiêu thụ T
}
```

Usage:

```java
List<Integer> counts = List.of(12);
List<Number> metrics = new ArrayList<>(List.of(0.0));

copyFirst(counts, metrics);
System.out.println(metrics); // [12]
```

This pattern is **PECS: Producer Extends, Consumer Super**. The compiler uses the constraints of both parameters to infer a valid `T`; it does not "guess" that two arbitrary captures have the same type.

If two parameters are both independent `List<?>`s with no further relationship information, this call cannot be considered safe in all cases. **Do not cast to paper over a design gap.**

## 10. When Is a Helper Method Actually Needed?

Some operations with wildcards are already easy enough to write without a helper:

```java
static void printAll(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

However, if the operation must **preserve the same element type across multiple positions**, a helper is the appropriate choice:

```java
public static void rotateFirstToEnd(List<?> items) {
    if (items.size() < 2) {
        return;
    }
    rotateCaptured(items);
}

private static <T> void rotateCaptured(List<T> items) {
    T first = items.remove(0);
    items.add(first);
}
```

The body needs the same `T` for the `remove(0)` value and `add(T)`; the compiler guarantees this when the helper declares `List<T>`.

Note **algorithmic cost:** `ArrayList.remove(0)` shifts the remaining elements, taking linear time relative to list size. Capture only handles **type checking**; it does not determine performance or data structures.

If you control the API from the start and need this operation, you can declare it directly:

```java
public static <T> void rotateFirstToEndGeneric(List<T> items) {
    if (items.size() < 2) {
        return;
    }
    T first = items.remove(0);
    items.add(first);
}
```

Both designs are valid. A public method using `List<?>` is convenient if callers only need to observe that **the element type does not matter**; a public `<T>` method is convenient when wanting to expose or reuse the type relationship in the API.

## 11. Deepening Understanding of Captured Type Variable Signatures and Scope

### 11.1. A capture is not a type parameter you can write yourself

The following source syntax does not exist:

```java
// SAI: CAP#1 không phải tên kiểu có thể khai báo hoặc tham chiếu.
// List<CAP#1> values;
```

The compiler assigns the name purely for type analysis and sometimes displays it in errors. In your code, declare a normal type parameter:

```java
static <E> E head(List<E> items) {
    return items.get(0);
}
```

A call:

```java
List<?> values = List.of("a", "b");
Object first = head(values);
```

Is allowed because at the call site, the compiler captures `?` into an unknown type and infers parameter `E` as that type. You **do not** have to change `List<?>` into a raw `List` and **do not** need a cast.

### 11.2. Capture is local to an expression/call

Do not imagine a single `CAP#1` variable persisting throughout the entire program or staying stably attached to every read of a `List<?>` variable. A type-checking operation or method call can produce a new capture according to compiler rules.

When you need to state explicitly that a sequence of operations uses **one** element type together, place that sequence inside a generic method body with `<T>`:

```java
static <T> void ensureFirstTwoSame(List<T> values) {
    // Trong phương thức này, cả hai giá trị đều có kiểu T.
    T first = values.get(0);
    T second = values.get(1);
    values.set(0, second);
    values.set(1, first);
}
```

The method name is illustrative only: a generic method does not check whether the two **values** are equal; it only uses the same **type `T`** for both positions.

### 11.3. Capture variables and inference variables are different

During type inference, the compiler may also use temporary **inference variables** (for example, a variable representing an as-yet undetermined `T`). Inference variables serve to find suitable type arguments from call constraints. **Capture variables** represent unknown wildcards with upper/lower bounds. They can interact when calling a generic method with `List<?>`, yet are not the same conceptual entity.

Example:

```java
static <T> T first(List<T> list) {
    return list.get(0);
}

List<? extends Number> values = List.of(1, 2, 3);
Number result = first(values);
```

The compiler must handle the wildcard in `values` and then infer `T` for the `first` call. The result can be assigned to `Number` because the element type's upper bound is known.

No "generic runtime reification" occurs here: the mechanism operates at compile time.

## 12. Capture and Type Erasure: Two Different Stages

**Capture conversion** helps the compiler properly check type relationships **before running**. **Type erasure** is the implementation mechanism of Java generics, causing most generic type arguments not to exist as separate runtime classes.

```java
static <T> void swap(List<T> items, int i, int j) {
    T old = items.get(i);
    items.set(i, items.get(j));
    items.set(j, old);
}
```

A call can pass `List<?>`:

```java
List<?> items = new ArrayList<>(List.of("A", "B"));
swap(items, 0, 1);
```

At compile time, `T` for the call can be inferred from the capture of `?`; in bytecode there is no special `CAP#1` class storing all the elements.

This **does not** mean type safety disappears. Constraints have already been checked before compiling. When code **breaks the contract via raw types, unchecked casts, or reflection**, errors may surface late at runtime; capture conversion is not a tool to fix those violations.

With reflection, a field or method declaration having a generic type may retain wildcard metadata in its type signature, yet that **does not** create a separate type argument for each `List<?>` instance.

## 13. Common Design Mistakes

| Mistake or Misconception | Consequence | Resolution |
| --- | --- | --- |
| Assuming `?` means `Object` | Thinking `List<?>` allows `add(Object)` | Remember `?` is a **hidden type**, while `Object` is a **concrete type** |
| Using `List<Object>` instead of `List<?>` | Cannot directly accept `List<String>`, `List<Integer>` due to invariance | Use `List<?>` when concrete elements do not need to be written |
| Directly using `list.set(0, list.get(0))` on `List<?>` | Capture conversion error | Move read and write into a `<T>` generic helper |
| Thinking every `CAP#1` is the same type | Leads to unsafe copy ideas between two lists | Constrain positions with an explicit generic signature |
| Writing `List<? extends Number>` and adding `Integer` | Actual element subtype is unknown | Only read, or use the exact type/appropriate consumer |
| Reading `List<? super Integer>` as `Integer` | Value could belong to a supertype | Read as the corresponding upper bound, usually `Object` |
| Casting to `List<Object>` to call `set` | Hides type-safety errors, can cause errors elsewhere | Use a helper or design the API with `<? super T>` |
| Using raw type `List` to bypass compiler | Loses compile-time checks, increases heap pollution risk | Use generics properly |
| Thinking capture makes a list mutable | Can encounter `UnsupportedOperationException` | Use a modifiable collection when the algorithm needs writes |
| Writing a helper when only reading data | Adds unnecessary complexity | Accept `List<?>` or `List<? extends Base>` and read safely |

### What is heap pollution?

*Heap pollution* occurs when a variable of a parameterized type points to data that does not match the declared type argument. The following example intentionally uses a raw type, which can produce warnings and errors on read:

```java
List<String> names = new ArrayList<>();
List raw = names;        // Raw type: tránh trong code hiện đại
raw.add(42);            // Cảnh báo unchecked
// String name = names.get(0); // Có thể ném ClassCastException
```

This example only illustrates the consequence, **not a technique for handling wildcards**. Capture conversion and helper methods let you perform valid operations without going around through raw types.

## 14. Comprehensive Example Runnable on Modern Java

Create the file `WildcardCaptureDemo.java` below. Generics/capture features are foundations from Java 5; the example uses `List.of` (Java 9+) and the diamond operator `<>` (Java 7) for conciseness. Requires JDK 9+ to run verbatim.

```java
import java.util.ArrayList;
import java.util.List;

public final class WildcardCaptureDemo {
    private WildcardCaptureDemo() {}

    // API công khai: chấp nhận danh sách với kiểu phần tử chưa biết.
    public static void swapFirstTwo(List<?> items) {
        if (items.size() < 2) {
            return;
        }
        swapCaptured(items);
    }

    // Compiler suy luận T từ capture của wildcard ở lời gọi.
    private static <T> void swapCaptured(List<T> items) {
        T first = items.get(0);
        items.set(0, items.get(1));
        items.set(1, first);
    }

    // Đọc an toàn thông qua upper bound.
    public static double sum(List<? extends Number> numbers) {
        double total = 0.0;
        for (Number number : numbers) {
            total += number.doubleValue();
        }
        return total;
    }

    // Sao chép 1 phần tử, giữ quan hệ subtype với T.
    public static <T> void copyFirst(
            List<? extends T> source,
            List<? super T> destination) {
        if (source.isEmpty() || destination.isEmpty()) {
            return;
        }

        T value = source.get(0);
        destination.set(0, value);
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<>(List.of("An", "Bình"));
        List<?> unknownNames = names;
        swapFirstTwo(unknownNames);
        System.out.println(names); // [Bình, An]

        List<Integer> counts = new ArrayList<>(List.of(2, 5));
        swapFirstTwo(counts);
        System.out.println(counts); // [5, 2]

        List<? extends Number> numericView = counts;
        System.out.println(sum(numericView)); // 7.0

        List<Number> destination = new ArrayList<>(List.of(0.0));
        copyFirst(counts, destination);
        System.out.println(destination); // [5]

        List<? super Integer> intSink = destination;
        intSink.add(9);
        Object last = intSink.get(intSink.size() - 1);
        System.out.println(last); // 9
    }
}
```

Compile/run:

```bash
javac WildcardCaptureDemo.java
java WildcardCaptureDemo
```

Expected output:

```text
[Bình, An]
[5, 2]
7.0
[5]
9
```

**Note an important detail:** When calling `swapFirstTwo(unknownNames)`, the public method only sees `List<?>`. The call `swapCaptured(items)` allows the compiler to capture the wildcard to infer `T`. Inside `swapCaptured`, the compiler checks retrieving, swapping, and storing elements under the same `T`. No cast is needed; the original list remains `List<String>`.

## 15. Reading `CAP#n` Error Messages in Practice

When you see a compiler error containing `CAP#1`, `CAP#2`, follow this workflow:

1. **Locate the wildcard expression:** `List<?>`, `List<? extends X>`, `Map<?, ?>`, ...
2. **Identify which operation needs an exact type:** usually `add`, `set`, `put`, or passing a read element to a method requiring the same `T`.
3. **Check whether the positions belong to the same logical type:** one container and related operations; or two containers genuinely having no type relationship?
4. **If the same logical type:** use a generic helper `<T>` so the compiler binds the operations with the same type parameter.
5. **If two types have a subtyping relationship:** use a producer/consumer signature `<? extends T>` / `<? super T>`.
6. **If no relationship can be proven:** change the API or require additional type information; do not use reckless casts.

**Diagnostic example:**

```java
static void broken(List<?> items) {
    // items.set(0, items.get(0));
}
```

The first question is not "how do I cast `Object` to `CAP#1`?", but rather "do the read point and write point need to preserve the same element type?". If yes, a generic helper is the mechanism to express that relationship to the compiler.

## 16. Self-Check Exercises

### Exercise 1 — Are two sources with the same `?` automatically linked?

```java
static void replace(List<?> left, List<?> right) {
    // left.set(0, right.get(0));
}
```

**Question:** Why can't the compiler allow that line? If you want to copy an `Integer` into a list accepting `Number`, how should the signature be written?

**Answer:** Two wildcards can represent two different element types. You can use:

```java
static <T> void copyFirst(
        List<? extends T> source,
        List<? super T> destination) {
    destination.set(0, source.get(0));
}
```

The example assumes both lists have an element at index `0` and the destination allows `set`.

### Exercise 2 — Where do the upper bounds differ?

Consider two types:

```java
List<?> a = List.of("text");
NumberHolder<?> b = new NumberHolder<>(Integer.valueOf(1));
```

**Question:** Why can `a.get(0)` only be safely used as `Object`, whereas `b.get()` can be used as `Number`?

**Answer:** `List<E>` has an implicit upper bound `Object`; `NumberHolder<N extends Number>` declares upper bound `Number`, so the capture of `NumberHolder<?>` still guarantees `Number`.

### Exercise 3 — Explain why a generic helper is valid

```java
static void moveFirst(List<?> items) {
    moveFirstHelper(items);
}

static <T> void moveFirstHelper(List<T> items) {
    T first = items.remove(0);
    items.add(first);
}
```

**Question:** Must `T` in `moveFirstHelper` be `Object` when called with `List<?>`?

**Answer:** No. The compiler can infer `T` from the capture of the wildcard. Within **one helper call**, `T` consistently represents the unknown element type, not necessarily `Object`. The operation assumes the list is non-empty and supports modification.

### Exercise 4 — Distinguish read/write rules

Given:

```java
List<? extends Number> a = List.of(1, 2);
List<? super Integer> b = new ArrayList<Number>();
```

**Question:** Can `a.add(3)` be called? Can `b.add(3)` be called? What safe type does `b.get(0)` return?

**Answer:** `a.add(3)` is not type-safe. `b.add(3)` is valid. `b.get(0)` is only guaranteed to be `Object` according to the `List<? super Integer>` signature (here an element was added before reading).

### Exercise 5 — Identify when a capture helper is **not** needed

Does the following function need a generic helper?

```java
static int countElements(List<?> values) {
    return values.size();
}
```

**Answer:** No. The function only uses `size()` and does not need to link element types across multiple positions.

## 17. Remembering Through Three Rules

1. **Wildcards hide the identity of the type argument, not correctness:** `List<?>` represents an unknown type argument at the use site. Type argument information is not stored as a separate type per instance at runtime because Java uses type erasure.
2. **Capture conversion creates an internal type variable with bounds:** notations like `CAP#1` only help the compiler express an unknown type. Java authors use `<T>` in generic helpers to declare type relationships that must be preserved.
3. **Do not equate two independent captures:** if data needs to be exchanged between two structures, describe the relationship with `<T>` and wildcards `? extends T`/`? super T`, or adjust the API for a clearer contract.

## Standard Reference Sources

- [Java Language Specification — `5.1.10 Capture Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10): specifies the capture mechanism and upper/lower bounds of fresh type variables.
- [Java Language Specification — `4.5.1 Type Arguments of Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1): meaning of wildcards and bounds of type arguments.
- [Oracle Java Tutorials — Wildcard Capture and Helper Methods](https://docs.oracle.com/javase/tutorial/java/generics/capture.html): `CAP#1` error examples, helper methods, and two unrelated captures.
- [Oracle Java Tutorials — Guidelines for Wildcard Use](https://docs.oracle.com/javase/tutorial/java/generics/wildcardGuidelines.html): choosing `? extends`, `? super`, and unbounded wildcards.
- [Java SE API — `List<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): `get`, `set`, `add`, `remove` methods and runtime conditions.

**Academic conclusion:** Capture conversion is the mechanism enabling the compiler **to record an unknown type under a specific set of bounds** when analyzing wildcards. A generic helper method supplies a **named type parameter** to consistently use the captured type inside the method body. Consequently, operations on collections remain statically checked and safe to use in modern Java without relying on raw types or unchecked casts.
