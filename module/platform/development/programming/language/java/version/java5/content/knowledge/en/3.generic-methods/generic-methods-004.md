# Type Argument Inference from Method Calls

## 1. What is type argument inference?

In Java, a **generic method** declares one or more of its own type parameters, for example `<T>`, `<K, V>`, `<T, R>`. When calling the method, programmers usually do not need to supply type arguments manually: **the compiler infers** the appropriate types from argument expressions, the result type required by the context, and the declared bounds.

```java
public class FirstInference {
    static <T> T identity(T value) {
        return value;
    }

    public static void main(String[] args) {
        String label = identity("Java");
        Integer count = identity(5);

        System.out.println(label); // Java
        System.out.println(count); // 5
    }
}
```

With `identity("Java")`, the compiler knows the argument `"Java"` has type `String` and checks the call with an appropriate type `T`. With `identity(5)`, the `int` value is boxed to `Integer` before participating in generics. Thus, the method returns a value of the appropriate type without casting from `Object`.

**Generic type inference happens at compile time**, not as a runtime type-discovery operation. The mechanism has existed since Java 5 and continues to underpin Collections, utility APIs, Stream, `Optional`, and many Java libraries today. This lesson focuses only on behavior that remains useful in modern Java.

## 2. Distinguishing type parameter, type argument, and inference

Look at the declaration and two ways to call it:

```java
static <T> T identity(T value) {
    return value;
}

String a = identity("Hello");
String b = GenericMethodInference.<String>identity("Hello");
```

In the declaration, `T` is the method's **type parameter**. In the call `GenericMethodInference.<String>identity("Hello")`, `String` is the **explicit type argument**, while `"Hello"` is the **value argument** passed to parameter `value`. In `identity("Hello")`, the type argument list is omitted; the compiler determines suitable constraints for `T` itself.

| Component | Example | Role |
| --- | --- | --- |
| Type parameter declaration | `static <T> T identity(T value)` | Introduces a type variable named `T`, used in inputs and return type. |
| Value argument | `identity("Hello")` | Provides an expression with a known or inferable type. |
| Explicit type argument | `GenericMethodInference.<String>identity("Hello")` | Requests using `String` for type parameter `T`. |
| Inferred type argument | `identity("Hello")` | The compiler finds a type argument satisfying the call's constraints. |

Method type parameters must be placed **before the return type**; for example `static <T> T identity(...)`. A generic method can belong to a regular class; the enclosing class does not also need to be generic:

```java
final class TextTools {
    static <T> T first(T first, T second) {
        return first;
    }
}

String selected = TextTools.first("A", "B");
```

Here, `first` is a generic method even though `TextTools` has no type parameters.

## 3. Where does the compiler get information?

When encountering a generic call, the compiler solves a set of **type constraints**. A practical view is:

1. Find methods that can be called based on name, number, and types of arguments; also apply overload resolution rules.
2. Use the types of value arguments to place constraints on type variables (`T`, `R`, ...).
3. Use declared bounds such as `T extends Number` or `T extends Comparable<? super T>` to eliminate invalid types.
4. When the expression appears in a context with an expected type, use that additional information if Java's inference rules permit (especially with *poly expressions* since Java 8).
5. Select an appropriate type and check the entire call. If the conditions cannot be satisfied simultaneously, the code does not compile.

This is a conceptual model; the Java specification has a more detailed inference algorithm. **Do not think of type inference as replacing every `T` with the runtime type of an object**, nor is there necessarily a single unique type assignment that can be expressed simply as one class.

### 3.1. From a single input argument

```java
static <T> T echo(T value) {
    return value;
}

String name = echo("Linh");
Long id = echo(100L);
```

The relationship between the argument type and `T` helps the compiler process the call. `100L` is a primitive `long`, boxed to `Long`.

### 3.2. From multiple input arguments

```java
static <T> T chooseFirst(T left, T right) {
    return left;
}

String first = chooseFirst("An", "Bình");
Number number = chooseFirst(10, 2.5);
```

On the last line, `10` and `2.5` correspond to `Integer` and `Double` after boxing. The compiler finds a type compatible with both arguments and the `Number` result context. The call result is the left value, which has runtime type `Integer`, even though variable `number` has declared type `Number`.

**Do not conclude that when arguments have different classes, `T` is always inferred as `Object`.** An appropriate common type can be a superclass, an interface, or an *intersection type*, depending on bounds and context.

### 3.3. From multiple independent type parameters

```java
static <K, V> String describe(K key, V value) {
    return key + " = " + value;
}

String result = describe("retries", 3);
// "retries = 3"
```

`K` and `V` can take different type arguments; they do not have to be the same class. Declaring multiple type parameters is useful when a method must preserve relationships across multiple input or output positions.

## 4. Inference from expected result type (target typing)

Not every generic method has value arguments sufficient to determine the type. Many methods are designed to take advantage of the **expected type of the call site**.

```java
import java.util.Collections;
import java.util.List;

public class TargetTypingDemo {
    static void showNames(List<String> names) {
        System.out.println(names.size());
    }

    public static void main(String[] args) {
        List<String> names = Collections.emptyList();
        List<Integer> codes = Collections.emptyList();

        showNames(Collections.emptyList());

        List<Number> numbers = Collections.singletonList(42);
        System.out.println(numbers.get(0)); // 42
    }
}
```

`Collections.emptyList()` declares a generic method returning `List<T>` while taking no value arguments. The variable type `List<String>` or `List<Integer>` provides information to select the appropriate `T`. In `showNames(Collections.emptyList())`, the `List<String>` parameter of the outer method provides the **target context** for the inner call. In `List<Number> numbers = Collections.singletonList(42)`, `T` can be inferred as `Number` because `Integer` is a valid element of `List<Number>`.

Note: `Collections.emptyList()` returns an unmodifiable empty list; `Collections.singletonList(...)` returns an unmodifiable single-element list. These properties are the contract of Collections, not created by type inference.

### What improved in Java 8

Java 5 already had type argument inference for generic methods. Java 8 significantly expanded the use of **target context**, especially for nested method calls, lambdas, method references, and *poly* expressions. Therefore, when reading modern Java code, a generic call without explicit type arguments can still receive type information from a location farther away than the immediate argument expressions.

```java
static void consume(List<String> input) {
    System.out.println(input.size());
}

consume(Collections.emptyList()); // Biên dịch trong Java hiện đại.
```

Do not attribute every case of inference from the result solely to Java 8: some result contexts already participated in inference in earlier versions. The key point to remember is that **Java 8+ target typing rules are richer**.

## 5. Inference must respect type bounds

Declaring `<T extends ...>` narrows the type arguments the compiler is allowed to choose:

```java
public class BoundedInference {
    static <T extends Number> double twice(T number) {
        return number.doubleValue() * 2;
    }

    static <T extends Comparable<? super T>> T max(T a, T b) {
        return a.compareTo(b) >= 0 ? a : b;
    }

    public static void main(String[] args) {
        System.out.println(twice(7));        // 14.0
        System.out.println(twice(2.5));      // 5.0
        System.out.println(max("An", "Bình")); // Bình
        System.out.println(max(4, 9));       // 9

        // twice("7"); // Lỗi: String không thỏa T extends Number.
    }
}
```

- With `twice(7)`, boxing produces a suitable reference type argument `Integer`, a subclass of `Number`.
- With `max("An", "Bình")`, `String` satisfies `Comparable<? super String>`; the result can be assigned to `String`.
- Having a method accept `T extends Number` does not make `String` valid just because its text representation looks like a number.

`<T extends Comparable<? super T>>` is a widely used pattern to describe values with a natural ordering. `? super T` allows the `Comparable` declaration to be flexible with suitable supertypes.

## 6. When one type `T` appears in multiple positions

Consider a data-copying method:

```java
static <T> void copyStrict(List<T> destination, List<T> source) {
    destination.addAll(source);
}
```

With two lists of the same type, the call works:

```java
List<String> source = Arrays.asList("A", "B");
List<String> destination = new ArrayList<>();
copyStrict(destination, source);
```

But the following pair is **incompatible**:

```java
List<Number> numbers = new ArrayList<>();
List<Integer> integers = Arrays.asList(1, 2);

// copyStrict(numbers, integers); // Lỗi biên dịch.
```

In `List<T>`, both arguments impose strict constraints on the same type variable `T`. `List<Integer>` is **not** a subtype of `List<Number>`, even though `Integer` is a subtype of `Number`; Java generics generally exhibit **invariance**.

If the business requirement is to read data of type `T` from a source and add it to a destination capable of receiving `T`, a more flexible signature is:

```java
static <T> void copyFlexible(
        List<? super T> destination,
        List<? extends T> source) {
    destination.addAll(source);
}

List<Number> numbers = new ArrayList<>();
List<Integer> integers = Arrays.asList(1, 2);

copyFlexible(numbers, integers); // Hợp lệ.
System.out.println(numbers);     // [1, 2]
```

In `copyFlexible`, `? super T` denotes a destination that can receive `T`, while `? extends T` denotes a source supplying values readable as `T`. The compiler infers `T` so that both conditions are satisfied. This is a practical application of the **PECS** principle (*Producer Extends, Consumer Super*).

The standalone snippet in this section requires the imports: `java.util.List`, `java.util.Arrays`, and `java.util.ArrayList`.

## 7. Impact of overloading on type inference

When overloads exist, the compiler both checks method applicability and applies overload selection rules. Do not assume Java always prioritizes a generic method whenever it sees one.

```java
public class OverloadDemo {
    static String format(String value) {
        return "String: " + value;
    }

    static <T> String format(T value) {
        return "Generic: " + value;
    }

    public static void main(String[] args) {
        System.out.println(format("Java")); // String: Java
        System.out.println(format(42));     // Generic: 42
    }
}
```

With `format("Java")`, the overload taking `String` is a more specific choice than the generic method capable of taking `String`. With `format(42)`, the overload taking `String` is inapplicable, so the generic method is chosen. The compiler makes these decisions **at compile time**.

When designing an API with closely similar overloads, especially involving both generics and varargs, check whether users can tell which method will be called. Signature clarity is usually more important than declaring too many overloads.

## 8. When to write explicit type arguments?

Normally, let the compiler infer. When you need to express intent clearly or lack context, Java supports **explicit type witnesses**:

```java
import java.util.Collections;
import java.util.List;

public class ExplicitTypeArgsDemo {
    static <T> T identity(T value) {
        return value;
    }

    public static void main(String[] args) {
        List<String> names = Collections.<String>emptyList();
        String name = ExplicitTypeArgsDemo.<String>identity("Java");

        System.out.println(names.size()); // 0
        System.out.println(name);         // Java

        // ExplicitTypeArgsDemo.<Integer>identity("Java");
        // Lỗi biên dịch: "Java" không thể dùng như Integer.
    }
}
```

The general syntax for a `static` method is `ClassName.<Type1, Type2>methodName(...)`. For an instance method on an object, you can write `object.<Type>methodName(...)`. The method's type argument list goes right before the method name, **unlike** `new ArrayList<String>()`, where `String` is the class's type argument.

A practical situation is declaring local variables with `var` (Java 10+):

```java
var inferred = Collections.emptyList();
// Kiểu suy luận của inferred là List<Object> vì không có target cụ thể hơn.

var specified = Collections.<String>emptyList();
// Kiểu của specified là List<String>.
```

When using `var`, the compiler infers the variable's type from the initializer expression; the variable name provides no extra target type for `Collections.emptyList()`. If `List<String>` is desired, you can declare `List<String> specified = Collections.emptyList()` or use an explicit type argument as above.

**Do not use unchecked casts** just to silence generic errors. Instead, clarify the type relationships of the method or of the variable receiving the result.

## 9. Interaction with lambdas and method references (Java 8+)

Generic method type inference is especially useful with APIs taking transformation functions. The example below uses `Function`; both the input element type `T` and the result type `R` are determined by the call:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;

public class GenericMapDemo {
    static <T, R> List<R> map(
            List<T> input,
            Function<? super T, ? extends R> converter) {
        List<R> result = new ArrayList<>();
        for (T item : input) {
            result.add(converter.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(2, 4, 6);

        List<String> labels = map(numbers, n -> "ID-" + n);
        List<Double> halves = map(numbers, n -> n / 2.0);

        System.out.println(labels); // [ID-2, ID-4, ID-6]
        System.out.println(halves); // [1.0, 2.0, 3.0]

        List<String> labelsByReference = map(numbers, Object::toString);
        System.out.println(labelsByReference); // [2, 4, 6]
    }
}
```

In `map(numbers, n -> "ID-" + n)`:

- `numbers` is `List<Integer>`, so it supplies constraints for `T`.
- The lambda parameter `n` is checked in the context of a function receiving a value compatible with `T`.
- The lambda expression produces `String`, assisting in inferring type `R`; the `labels` variable expects `List<String>`.
- Similarly, in the second call, the result type is `Double`. `Object::toString` illustrates a method reference as a typed functional argument.

In complex cases, the compiler coordinates overload selection, generic inference, and lambda/method reference checking. Multi-level calls can be hard to read; when needed, declare intermediate variables with explicit types to help both readers and the compiler.

## 10. Inference with varargs and factory methods

`Arrays.asList` is an example of a generic method accepting varargs:

```java
import java.util.Arrays;
import java.util.List;

List<String> words = Arrays.asList("Java", "Generics");
List<Integer> numbers = Arrays.asList(1, 2, 3);
List<Number> mixed = Arrays.<Number>asList(1, 2.5);
```

In `mixed`, the explicit type witness `<Number>` clearly expresses the intent to accept both `Integer` and `Double` as `Number` elements. With arguments of different types, inferring a common type can be more complex than a single simple class type; specify the target element type explicitly if the API needs it.

Do not confuse **primitive arrays** with wrapper elements:

```java
List<Integer> many = Arrays.asList(1, 2, 3);       // 3 Integer.
List<int[]> one = Arrays.asList(new int[] {1, 2, 3}); // 1 phần tử int[].

System.out.println(many.size()); // 3
System.out.println(one.size());  // 1
```

When passing an `int[]` array, the type argument can be the array type `int[]` itself (a valid reference type); Java does not automatically turn elements of a primitive array into individual `Integer` values in a `List<Integer>`.

Another modern factory is `List.of` (Java 9+):

```java
List<String> tags = List.of("java", "types");
List<Integer> ids = List.of(10, 20);
```

`List.of` uses the element type inferred through the call and returns an unmodifiable list. This factory method is a modern API; the core generic inference mechanism originates from Java 5.

## 11. Common pitfalls when reading or writing code

| Symptom | Common cause | How to handle |
| --- | --- | --- |
| `String s = identity(123);` | Argument type and expected result type have no valid solution. | Fix the input or variable type to match the actual data. |
| `twice("3");` with `T extends Number` | `String` does not satisfy the bound. | Convert the string to a suitable `Number` before calling. |
| `copyStrict(List<Number>, List<Integer>)` | Parameterized types are invariant; `T` in two positions is tightly constrained. | Use `? super T` / `? extends T` wildcards as needed. |
| `var list = Collections.emptyList();` creates `List<Object>` | No more specific element context. | Declare `List<String> list` or `Collections.<String>emptyList()`. |
| `Arrays.asList(new int[]{1, 2})` has one element | The varargs argument is interpreted as an element of type `int[]`. | Use `Arrays.asList(1, 2)` if `List<Integer>` is needed. |
| Generic call shares name with a specialized overload | Overload selection rules consider specificity and applicability. | Inspect signatures; use clearer method names if the API is misleading. |
| Casting `(List<String>)` from a raw `List` | Bypasses type checking, which can cause `ClassCastException` when using data. | Declare generics properly from the source and validate external data at boundaries. |

### Some things type inference does not do

- **Does not automatically convert mismatched values:** `String` does not automatically turn into `Integer` just because the target type expects `Integer`.
- **Does not reverse invariance:** `List<Integer>` is still not `List<Number>`.
- **Does not validate elements at runtime:** generics undergo *type erasure*; compile-time inference does not automatically validate runtime data coming from raw types or external sources.
- **Does not create primitive type arguments:** `T` in a generic parameterization corresponds to a reference type; boxing helps convert `int` to `Integer` when appropriate.
- **Does not always require a target:** many calls like `identity("Java")` already have enough information from input arguments alone.

## 12. Complete runnable example

Here is a complete Java 8+ program combining inference from inputs, target typing, bounds, wildcards, and lambdas:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.function.Function;

public class InferenceDemo {
    static <T> T identity(T value) {
        return value;
    }

    static <T extends Comparable<? super T>> T max(T a, T b) {
        return a.compareTo(b) >= 0 ? a : b;
    }

    static <T> void copy(
            List<? super T> destination,
            List<? extends T> source) {
        destination.addAll(source);
    }

    static <T, R> List<R> map(
            List<T> source,
            Function<? super T, ? extends R> converter) {
        List<R> result = new ArrayList<>();
        for (T item : source) {
            result.add(converter.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        String name = identity("Mai");
        Integer count = identity(3);

        List<String> emptyNames = Collections.emptyList();
        String greater = max("An", "Binh");

        List<Integer> ids = Arrays.asList(10, 20);
        List<Number> storedIds = new ArrayList<>();
        copy(storedIds, ids);

        List<String> labels = map(ids, id -> "ID-" + id);

        System.out.println(name + ": " + count);
        System.out.println(emptyNames);
        System.out.println(greater);
        System.out.println(storedIds);
        System.out.println(labels);
    }
}
```

Output:

```text
Mai: 3
[]
Binh
[10, 20]
[ID-10, ID-20]
```

Save the file as `InferenceDemo.java`, compile with a JDK supporting Java 8+:

```bash
javac InferenceDemo.java
java InferenceDemo
```

In the program, the calls `identity(...)`, `max(...)`, `copy(...)`, and `map(...)` all omit explicit type arguments. The compiler still determines tight enough type relationships to check the code, while variables `name`, `storedIds`, `labels` preserve clear type contracts for the rest of the application.

## 13. Distinguishing from other inference mechanisms in modern Java

| Mechanism | Example | Introduced in | What is inferred |
| --- | --- | --- | --- |
| **Generic method type argument inference** | `identity("Java")` | Java 5 | Type argument corresponding to the method's `<T>`. |
| **Diamond operator** | `new ArrayList<String>()` → `new ArrayList<>()` | Java 7 | Type argument of the generic class in an instantiation expression. |
| **Extended target-type inference, lambdas** | `map(ids, id -> "ID-" + id)` | Java 8 | Generic constraints combined with types of lambdas, method references, and poly expressions. |
| **Local variable type inference** | `var count = 3;` | Java 10 | Declared type of a local variable from its initializer expression. |

These mechanisms are related, but not identical. `var` is not a method type parameter; `<>` in `new ArrayList<>()` is also not the type argument list of `identity(...)`.

## 14. Self-check

**Question 1.** Given method `static <T> T first(T a, T b)`, why does `first("A", "B")` not need `<String>`?  
**Hint:** The two value arguments supply constraints for the same type variable `T`.

**Question 2.** Why is `List<String> names = Collections.emptyList()` valid even though `emptyList()` takes no value arguments?  
**Hint:** The expected result type `List<String>` provides context for inference.

**Question 3.** Why is `copyStrict(numbers, integers)` rejected for `List<Number>` and `List<Integer>`, while `copyFlexible(numbers, integers)` is valid?  
**Hint:** Compare `List<T>` with `List<? super T>` and `List<? extends T>`.

**Question 4.** When should you write `Collections.<String>emptyList()`?  
**Hint:** When `String` needs to be specified explicitly, especially when there is no target context such as in certain `var` variable initializers.

## Key takeaways

1. Generic methods declare `<T>`, `<T, R>`, ...; calls can **omit type arguments** so the compiler infers them from value arguments and context.
2. Inference is a **compile-time type constraint** satisfaction problem that considers bounds, overloads, and generic relationships; it does not mean runtime type checking.
3. The expected result type helps infer types for many factory methods such as `Collections.emptyList()`. Java 8 expanded target typing, especially with lambdas and nested calls.
4. If an API needs to accept multiple related parameterized types, design signatures with `? extends T` and `? super T` according to read/write direction so the compiler has appropriate constraints.
5. Only provide explicit type arguments when needed to clarify intent, for example `Collections.<String>emptyList()`. Prefer clear method signatures and variable types for maintainable code.

### References

- [Java Language Specification — Type Inference, Chapter 18](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html)
- [Java Language Specification — Method Invocation Expressions, Section 15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12)
- [Oracle Java Tutorials — Generic Methods](https://docs.oracle.com/javase/tutorial/java/generics/methods.html)
- [Oracle Java Tutorials — Type Inference](https://docs.oracle.com/javase/tutorial/java/generics/genTypeInference.html)
