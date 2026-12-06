# Parameterized Types and Concrete Type Arguments

## 1. Why are parameterized types needed?

**Generics**, introduced in Java 5, allow expressing the relationship between a class or interface and the data type it handles. Instead of storing all values under the `Object` type and casting when reading, we can declare `List<String>`, `Map<String, Integer>`, or a custom `Box<T>` class. The compiler checks type constraints right at compile time; this remains a foundation of modern Java, especially in Collections, data-returning APIs, and library design.

Consider two declarations:

```java
List<String> names = new ArrayList<>();
List<Integer> scores = new ArrayList<>();
```

Both use the generic interface `List<E>`, but each variable only accepts elements matching the specified type. The statement `names.add(123)` will not compile. When reading `names.get(0)`, the result has type `String` without needing a manual cast.

> **Lesson scope:** Distinguish *type parameter*, *type argument*, and *parameterized type*; know how to choose concrete type arguments, use them in real code, and recognize the limitations that still apply in modern Java.

## 2. Three frequently confused concepts

Suppose we have the declaration:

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
```

| Term | Where does it appear? | Meaning |
| --- | --- | --- |
| **Generic type** | Declaration `class Box<T>`, `interface List<E>` | Class/interface declaring one or more type parameters. |
| **Type parameter** | `T` in `Box<T>` when declaring the class | Placeholder name for a type to be determined at the point of use. `T` is not the name of an existing class. |
| **Type argument** | `String` in `Box<String>` | Type supplied for the corresponding parameter. |
| **Parameterized type** | `Box<String>`, `List<Integer>` | A usage of a generic type with a specified list of type arguments. |

In `Box<String>`, the argument `String` is a **concrete type**. In `Map<String, Integer>`, the two arguments correspond respectively to `K` (key type) and `V` (value type) of `Map<K, V>`. A type argument can also be another parameterized type, such as `List<String>` in `Map<String, List<String>>`.

Type parameter names are usually short and conventional: `T` (type), `E` (element), `K` (key), `V` (value). This name does not determine the actual type; what matters is its position and bounds in the declaration.

### Type parameters differ from type arguments

```java
class Pair<K, V> {                 // K và V là tham số kiểu
    K key;
    V value;

    Pair(K key, V value) {
        this.key = key;
        this.value = value;
    }
}

Pair<String, Integer> item = new Pair<String, Integer>("page", 12);
// String và Integer là đối số kiểu cụ thể.
```

On the last line, the compiler understands that `item.key` has type `String` and `item.value` has type `Integer`. The number and order of arguments must match the declaration: `Pair<String>` and `Pair<String, Integer, Boolean>` are both invalid.

## 3. Complete example: the same class, multiple parameterizations

The example below uses explicit syntax available since Java 5; it can be compiled and run as a `GenericBoxDemo.java` file:

```java
public class GenericBoxDemo {
    static final class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    public static void main(String[] args) {
        Box<String> title = new Box<String>("Generics");
        Box<Integer> release = new Box<Integer>(5);

        String courseTitle = title.get();
        Integer version = release.get();

        System.out.println(courseTitle + " - Java " + version);

        // title = new Box<Integer>(10);  // Lỗi biên dịch: sai đối số kiểu.
        // Integer wrong = title.get();    // Lỗi biên dịch: get() trả String.
    }
}
```

Output:

```text
Generics - Java 5
```

`Box<String>` and `Box<Integer>` apply **the same class declaration** but produce two different parameterized types during type checking. In `Box<String>`, every place using `T` in fields, method parameters, and method return values is checked against `String`. Java does not generate a separate machine code version for each type argument; most generic information is handled through *type erasure*, which will be presented in section 8.

## 4. Using type arguments in Collections

Collections are the most common place to encounter parameterized types:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class CollectionTypesDemo {
    public static void main(String[] args) {
        List<String> tags = new ArrayList<>();
        tags.add("java");
        tags.add("generics");

        Map<String, List<Integer>> scoresByStudent = new HashMap<>();
        scoresByStudent.put("An", Arrays.asList(8, 9, 10));
        scoresByStudent.put("Binh", Arrays.asList(7, 9));

        String firstTag = tags.get(0);
        List<Integer> anScores = scoresByStudent.get("An");
        Integer firstScore = anScores.get(0);

        System.out.println(firstTag + ": " + firstScore);
    }
}
```

Here:

- `List<String>`: elements of the list are `String`.
- `Map<String, List<Integer>>`: keys are `String`; each value is a `List<Integer>`.
- `new ArrayList<>()` and `new HashMap<>()`: the **diamond** operator (`<>`, since Java 7) helps the compiler infer type arguments from the left-hand context. In Java 5, you must write out `new ArrayList<String>()` and `new HashMap<String, List<Integer>>()` in full.
- `Arrays.asList(8, 9, 10)`: the `int` values are boxed into `Integer`. The elements of the list are still checked as `Integer`.

You should declare variables using the appropriate interface (such as `List<String>`) and use the implementation when instantiating (such as `new ArrayList<>()`). This keeps the type contract clear while not forcing calling code to depend on a concrete implementation.

## 5. Valid type arguments and bounds

### 5.1. Must be a reference type, not a primitive type

```java
Box<Integer> count = new Box<>(10);     // Hợp lệ
Box<String> text = new Box<>("Hello");  // Hợp lệ
Box<int[]> values = new Box<>(new int[] {1, 2, 3}); // Hợp lệ

// Box<int> invalid = new Box<>(10);    // Lỗi: int không phải kiểu tham chiếu.
```

`int`, `long`, `double`, `boolean`, and other primitives cannot be used directly as type arguments. Use the corresponding wrapper classes such as `Integer`, `Long`, `Double`, `Boolean`. Autoboxing/unboxing helps convert between primitives and wrappers when needed, but does not make `List<int>` valid.

A type argument can be a class, interface, array, type variable, or another parameterized type, provided it satisfies the bounds of the type parameter. For example, `List<int[]>` is valid because `int[]` itself is a reference type.

### 5.2. Must satisfy the `extends` bound of the type parameter

```java
final class NumericBox<T extends Number> {
    private final T value;

    NumericBox(T value) {
        this.value = value;
    }

    double asDouble() {
        return value.doubleValue();
    }
}

NumericBox<Integer> quantity = new NumericBox<>(42);
NumericBox<Double> ratio = new NumericBox<>(3.5);

// NumericBox<String> label = new NumericBox<>("42");
// Lỗi: String không kế thừa Number.
```

With `T extends Number`, Java requires the type argument to be `Number` or a subtype of `Number`. This bound allows safely calling `Number` methods on a `T` value. When the bound is an interface, the keyword is still written as `extends`, for example `T extends Comparable<T>`.

### 5.3. Must match the number of arguments and positional relationship

With `Pair<K, V>`, `Pair<String, Integer>` means `K = String` and `V = Integer`; swapping the positions to `Pair<Integer, String>` creates a different type. There is no mechanism to automatically swap arguments or fill in a missing argument.

## 6. How do concrete arguments, type variables, and wildcards differ?

Not every type argument is a pre-written concrete class. According to Java syntax, a type argument in a parameterized type can be a **reference type** (including type variables) or a **wildcard**.

| Example | Meaning |
| --- | --- |
| `List<String>` | Concrete type argument: elements are `String`. |
| `List<List<String>>` | Argument is the parameterized type `List<String>`. |
| `List<T>` inside `class Store<T>` | `T` is a type variable declared in the enclosing scope; not yet resolved to a concrete class. |
| `List<?>` | List with an unknown element type. |
| `List<? extends Number>` | List with an unknown element type that is `Number` or a subtype. |
| `List<? super Integer>` | List with an unknown element type that is `Integer` or a supertype of it. |

Example of a **type variable** in a parameterized type:

```java
class Store<T> {
    private final List<T> entries = new ArrayList<>();

    void add(T value) {
        entries.add(value);
    }

    List<T> entries() {
        return entries;
    }
}

Store<String> names = new Store<>();
names.add("An");
String first = names.entries().get(0);
```

`List<T>` inside `Store<T>` is still a parameterized type; in that place, the argument `T` is a type variable. When using `Store<String>`, the compiler associates `T` with `String`.

Wildcards are suitable when an API needs to accept **multiple parameterizations**. For example:

```java
static double sum(List<? extends Number> numbers) {
    double total = 0;
    for (Number number : numbers) {
        total += number.doubleValue();
    }
    return total;
}

List<Integer> integers = Arrays.asList(1, 2, 3);
List<Double> doubles = Arrays.asList(1.5, 2.5);

double a = sum(integers); // 6.0
double b = sum(doubles);  // 4.0
```

*Note:* The code snippet above consists of members placed inside an appropriate class/method and needs imports for `java.util.List` and `java.util.Arrays`. With `List<? extends Number>`, reading elements as `Number` is safe, but you cannot add an arbitrary `Number` value (except `null`) because the actual element type may be `Integer` or `Double`. With `List<? super Integer>`, we can add `Integer`, but when reading we are only guaranteed to get `Object`. This is an important distinction between concrete type arguments and wildcards.

## 7. Invariance of parameterized types

Even though `Integer` is a subtype of `Number`, **`List<Integer>` is not a subtype of `List<Number>`**:

```java
List<Integer> integers = new ArrayList<>();
integers.add(1);

// List<Number> numbers = integers; // Lỗi biên dịch.

List<? extends Number> numbers = integers; // Hợp lệ để đọc Number.
Number first = numbers.get(0);
```

If the prohibited assignment above were allowed, code could add a `Double` to a list that only accepts `Integer`, breaking the type guarantee of `List<Integer>`. This incompatibility is called **invariance** of ordinary parameterizations.

Distinguish two situations:

```java
Number number = Integer.valueOf(10); // Hợp lệ: Integer là Number.

List<Number> values = new ArrayList<>();
values.add(Integer.valueOf(10));    // Hợp lệ: phần tử Integer là Number.

// List<Number> other = new ArrayList<Integer>(); // Không hợp lệ.
```

The second case adds **an element** of a subtype into a list of `Number`, whereas the rejected case tries to treat **an entire list of `Integer`** as a list of `Number`. These two relationships are different.

When writing an API that only reads subtype data, consider `? extends T`; when an API needs to accept values of type `T` into a collection, consider `? super T`. Only use wildcards when the need for flexibility truly exists; `List<String>` remains the clear choice when the contract requires `String` specifically.

## 8. Parameterized types and type erasure

Generics primarily provide **compile-time type checking**. Java implements generics via *type erasure*: type parameters are erased in the actual runtime representation (replaced by the appropriate bound, or `Object` if unbounded), while the compiler adds casts or bridge methods when needed to preserve semantics.

Consequence:

```java
Box<String> left = new Box<>("A");
Box<Integer> right = new Box<>(1);

boolean sameClass = left.getClass() == right.getClass(); // true
```

`Box<String>` and `Box<Integer>` do not generate two distinct runtime classes. Therefore:

```java
Object value = new ArrayList<String>();

boolean isList = value instanceof List<?>; // Hợp lệ.
// boolean invalid = value instanceof List<String>; // Lỗi biên dịch.
// List<String>[] invalidArray = new List<String>[2]; // Lỗi biên dịch.
```

You cannot directly check the concrete type argument part using `instanceof List<String>`, nor can you directly create an array using `new List<String>[...]`. If you need to validate the element type of data coming from an external source, you must inspect the elements themselves or use an appropriate data validation mechanism; a `List<String>` declaration alone does not automatically validate untrusted data at runtime.

Another consequence is that two methods cannot be overloaded if their signatures differ only in their erased type arguments:

```java
// void handle(List<String> values) { }
// void handle(List<Integer> values) { }
// Không thể khai báo đồng thời hai phương thức này trong cùng một lớp.
```

## 9. Common mistakes and how to fix them

| Incorrect or misleading usage | Why? | Appropriate way to write |
| --- | --- | --- |
| `List<int>` | Primitives are not valid type arguments. | `List<Integer>` |
| `Map<String>` | `Map<K, V>` requires two type arguments. | `Map<String, Integer>` |
| `List<Object> all = new ArrayList<String>()` | Ordinary parameterizations are invariant. | `List<String> all = new ArrayList<>()` or use wildcards as needed |
| `List items = new ArrayList()` | *Raw type* bypasses most generic type checks and easily leads to runtime errors. | `List<String> items = new ArrayList<>()` |
| `new T()` inside `class Box<T>` | Cannot directly instantiate a type variable after type erasure. | Pass an object into the constructor or accept a factory |
| `obj instanceof List<String>` | The `String` argument is not retained as type information directly checkable at runtime. | `obj instanceof List<?>` then validate elements if needed |

Raw types (`List` instead of `List<String>` or `List<?>`) still exist for legacy code compatibility, but should not be used in new code. Nor should unchecked casts be used to hide design flaws; describe the types properly in the API signature.

## 10. Applying to modern API design

An API result can wrap many kinds of data without having to duplicate the class for each type:

```java
import java.util.Arrays;
import java.util.List;

public class ApiResultDemo {
    static final class Result<T> {
        private final T data;

        Result(T data) {
            this.data = data;
        }

        T data() {
            return data;
        }
    }

    public static void main(String[] args) {
        Result<String> message = new Result<>("OK");
        Result<List<String>> users =
                new Result<>(Arrays.asList("An", "Binh"));

        String status = message.data();
        List<String> names = users.data();

        System.out.println(status + ": " + names.get(0));
    }
}
```

`Result<T>` is a generic class. `Result<String>` and `Result<List<String>>` are two parameterized types, with concrete arguments `String` and `List<String>` respectively. When the `data()` method returns `T`, the caller gets the exact data type they declared, without needing to cast from `Object`. This pattern remains useful in processing result classes, data access, and library interfaces.

To choose type arguments in practice, check:

1. **What are the elements or values actually?** Choose `List<String>` if the list only contains strings; choose `Map<String, List<Integer>>` if the structure is truly a mapping from names to score lists.
2. **Are all arguments complete and in the right order?** Cross-check `<E>`, `<K, V>`, or the parameters of the class you defined.
3. **Do the arguments satisfy the type bounds?** For example, `T extends Number` accepts `Integer` and `Double`, but does not accept `String`.
4. **Does the API need an exact type or accept multiple related types?** Use concrete arguments when an exact type is required; consider wildcards for input parameters that need flexibility.
5. **Are you relying on generic types at runtime?** Remember that type erasure restricts `instanceof` and certain array-related operations.

## Key Takeaways

- `T` in the declaration `class Box<T>` is a **type parameter**; `String` in `Box<String>` is a **concrete type argument**; the whole `Box<String>` is a **parameterized type**.
- Type arguments must match the declared count, positions, and bounds. Primitive types like `int` cannot be used directly.
- `List<Integer>` is not automatically a `List<Number>`. Use wildcards when an API needs to work with multiple compatible parameterizations.
- Generics protect type contracts at compile time; information about concrete type arguments usually cannot be checked directly at runtime due to type erasure.
- The diamond syntax `<>` makes modern code more concise, but the meaning of parameterized types and the type-safety principles from Java 5 remain unchanged.

### References

- [Java Language Specification — Section 4.5: Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5)
- [Oracle Java Tutorials — Generic Types](https://docs.oracle.com/javase/tutorial/java/generics/types.html)
- [Oracle Java Tutorials — Erasure of Generic Types](https://docs.oracle.com/javase/tutorial/java/generics/genTypes.html)
