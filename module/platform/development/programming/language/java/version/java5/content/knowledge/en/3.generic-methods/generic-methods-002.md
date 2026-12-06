# Static Generic Methods vs. Instance Methods of Generic Classes

## Learning Objectives

After this lesson, learners can:

- Distinguish a **class-level type parameter** from a **method-level type parameter**.
- Declare and call **`static` generic methods**, even when the method resides in a generic class.
- Write **instance methods of a generic class** using the object's type `T`, and declare an additional separate type `R` when needed.
- Understand how type inference works when calling methods, how to place `extends` bounds, and how to use wildcards for input/output data.
- Recognize practical mistakes: using the class's `T` in a `static` context, shadowing type parameter names, using raw types, and confusing compile-time generics with type erasure.

**Context:** generic classes and generic methods were introduced in **Java 5** and remain the foundation of modern Java. Examples using `Function`, lambdas, or method references use syntax/APIs from **Java 8 and later**; they are used to illustrate current applications and do not imply those features existed in Java 5. The lesson focuses on mechanisms that are still supported and used in modern Java code.

## 1. Two scope levels of type parameters

Consider the generic class:

```java
public class Box<T> {
    private T value;

    public Box(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public void set(T value) {
        this.value = value;
    }
}
```

When writing `Box<String> label = new Box<>("Java");`, the **class-level** type parameter `T` is bound to the usage `Box<String>`. The two methods `get()` and `set(T)` **are not generic methods in the sense of declaring their own type parameter**: they reuse `T` already declared on `class Box<T>`.

Contrast this with a method that declares its own type parameter:

```java
public static <E> E identity(E value) {
    return value;
}
```

The angle brackets `<E>` **placed before the return type `E`** are the method-level type parameter declaration. The value of `E` is inferred or specified **for each call**; it does not depend on any `Box<T>` object.

| Construct | Where the type is declared | Example | When is the type determined? |
| --- | --- | --- | --- |
| Generic class | `class Box<T>` | `Box<String>` | When using the class type / instantiating or passing an object |
| Instance method using class type | `public T get()` | `box.get()` | According to `T` of the receiving object |
| Separate generic instance method | `public <R> R map(...)` | `box.map(...)` | `T` by the object; `R` by the method call |
| Static generic method | `public static <E> Box<E> of(E e)` | `Box.of(123)` | `E` per call, independent of the class's `T` |
| Non-generic static method | `public static int size()` | `SomeClass.size()` | No separate type parameter |

**Core point:** the `<T>` in a class declaration does not automatically turn all methods of the class into generic methods. Conversely, a normal (non-generic) class can still contain generic methods.

## 2. Syntax of static generic methods

General form:

```java
[access] static <T> ReturnType methodName(T parameter) {
    // ...
}
```

Where:

- `<T>` declares **the method's own type parameter**.
- `ReturnType` can be `T`, `List<T>`, `boolean`, `void`, or another type.
- Additional type parameters are separated by commas: `<K, V>`, `<T, R>`.
- The `<T>` declaration is placed **after** modifiers such as `public static` and **before** the return type. Bounds may be included: `<T extends Comparable<? super T>>`.

A simple example in a non-generic class:

```java
public final class GenericUtils {
    private GenericUtils() {} // Utility class, không cần khởi tạo

    public static <T> T identity(T value) {
        return value;
    }

    public static <K, V> java.util.Map<K, V> oneEntry(K key, V value) {
        java.util.Map<K, V> result = new java.util.HashMap<>();
        result.put(key, value);
        return result;
    }
}
```

How to call them:

```java
String name = GenericUtils.identity("Java");
Integer number = GenericUtils.identity(42);

java.util.Map<String, Integer> scores =
        GenericUtils.oneEntry("An", 10);

// Chỉ rõ type argument nếu muốn:
String explicit = GenericUtils.<String>identity("Java");
```

The compiler usually infers `T`, `K`, `V` adequately from arguments and context. The syntax `GenericUtils.<String>identity(...)` is called an **explicit type witness**, useful when the type needs to be specified explicitly; in normal code, let the compiler infer when the result is readable and properly typed.

The name `T` is not always mandatory: `<E>`, `<K, V>`, `<R>` are all valid. These names are just **type variables**, not existing classes. Using consistent notation makes code easier to understand: `T` (type), `E` (element), `K` (key), `V` (value), `R` (result).

### When should you use a static generic method?

A `static` method belongs to the **class**, suited for operations that do not depend on the state of a specific object, for example:

- Creating a generic object via a **factory method**: `Box.of(value)`.
- Processing received arguments independently: `identity(value)`, `oneEntry(key, value)`.
- General algorithms with type relationships between parameters and the return type: selecting the largest element, copying from source to destination.

Choose `static` based on the meaning of the operation; do not make a method `static` just because you see it has `<T>`.

## 3. Why can't static directly use the class's type parameter?

Look at the following declaration:

```java
class Container<T> {
    // SAI: T ở mức lớp chỉ thuộc ngữ cảnh instance
    // private static T defaultValue;

    // SAI: phương thức static không thể trả về T của lớp
    // public static T emptyValue() { return null; }

    // ĐÚNG: E được khai báo ở mức phương thức static
    public static <E> Container<E> of(E value) {
        return new Container<>(value);
    }

    private final T value;

    private Container(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}
```

`Container<String>` and `Container<Integer>` both use **the same runtime class `Container`**; Java does not create separate copies of static members for each type argument. Therefore, `static T defaultValue` has no valid meaning: no `T` can be chosen when accessing a `static` member.

Instead, the factory method declares its own type parameter `<E>`:

```java
Container<String> text = Container.of("hello");
Container<Integer> count = Container.of(10);

System.out.println(text.get());   // hello
System.out.println(count.get());  // 10
```

At the two calls, `E` is inferred as `String` and `Integer`, respectively. The two inferences do not affect each other.

**Note:** Writing `public static <T> Container<T> of(T value)` is also **valid**, even inside `class Container<T>`. However, the `T` after `static` is a **new method type parameter** that shadows the class's `T` inside the method. You should use a name like `E` to avoid misunderstanding the scope:

```java
class Container<T> {
    // ...
    public static <E> Container<E> from(E value) {
        return new Container<>(value);
    }
}
```

In summary, **a static method in a generic class can still be a generic method**; it must declare the type variables it needs to use itself.

## 4. Instance methods of a generic class

A generic class can contain **two different kinds of instance methods**.

### 4.1. Using the class-level type parameter directly

```java
class Repository<T> {
    private T item;

    public void save(T item) {
        this.item = item;
    }

    public T find() {
        return item;
    }
}
```

`save(T)` and `find()` use `T` from `Repository<T>`. With `Repository<String>`, the compiler allows `save("abc")` and rejects `save(123)`.

```java
Repository<String> repo = new Repository<>();
repo.save("Java");
String result = repo.find();

// repo.save(123); // Lỗi biên dịch: Integer không phải String
```

This is the primary type-safety mechanism of a generic class. There is no need to write `public <T> T find()`, because that syntax declares **a new `T`**, no longer the class's type.

### 4.2. Declaring an additional method-level type parameter

An instance method can also introduce a new type, often used for the result type after a transformation:

```java
import java.util.function.Function;

class ValueBox<T> {
    private final T value;

    ValueBox(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public <R> ValueBox<R> map(Function<? super T, ? extends R> converter) {
        return new ValueBox<>(converter.apply(value));
    }
}
```

How to call it on Java 8+:

```java
ValueBox<String> word = new ValueBox<>("generics");
ValueBox<Integer> length = word.map(String::length);

System.out.println(word.get());    // generics
System.out.println(length.get());  // 8
```

- `T` of the `word` object is `String`.
- `<R>` is declared **separately on `map`**; with `String::length`, `R` is inferred as `Integer` (the primitive `int` result is boxed when needed).
- `Function<? super T, ? extends R>` allows the function to accept `T` or a supertype of `T` and return `R` or a subtype of `R`. This is a flexible style that remains useful in modern APIs.

**Scope distinction:** `T` is not redeclared in `map`; `R` does not exist outside the `map` method. When converting from `ValueBox<String>` to `ValueBox<Integer>`, the original box's type `T` does not change.

## 5. Complete example: the same class with static generic and instance generic methods

The example below compiles on **Java 17+**. The generic/enum/boxing parts are foundational from Java 5; the `Function` and method reference parts are utilities from Java 8.

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;

public class GenericMethodDemo {

    public static final class Box<T> {
        private T value;

        private Box(T value) {
            this.value = value;
        }

        // Static generic: E thuộc về mỗi lần gọi Box.of(...)
        public static <E> Box<E> of(E value) {
            return new Box<>(value);
        }

        // Instance method: dùng T thuộc về Box<T>
        public T get() {
            return value;
        }

        public void set(T value) {
            this.value = value;
        }

        // Instance generic: R được suy luận cho mỗi lời gọi map(...)
        public <R> Box<R> map(Function<? super T, ? extends R> fn) {
            return Box.of(fn.apply(value));
        }

        // Static generic có ràng buộc: chỉ nhận kiểu so sánh được
        public static <E extends Comparable<? super E>>
        E max(List<? extends E> items) {
            if (items.isEmpty()) {
                throw new IllegalArgumentException("items must not be empty");
            }
            E best = items.get(0);
            for (E current : items) {
                if (current.compareTo(best) > 0) {
                    best = current;
                }
            }
            return best;
        }
    }

    public static void main(String[] args) {
        Box<String> title = Box.of("Java");
        Box<Integer> titleLength = title.map(String::length);
        title.set("Generics");

        System.out.println(title.get());        // Generics
        System.out.println(titleLength.get());  // 4

        Integer biggest = Box.max(Arrays.asList(3, 9, 5));
        System.out.println(biggest);             // 9

        Box<String> nullable = Box.<String>of(null);
        System.out.println(nullable.get() == null); // true
    }
}
```

Save the file as `GenericMethodDemo.java`, then run:

```sh
javac --release 17 -Xlint:unchecked,rawtypes GenericMethodDemo.java
java GenericMethodDemo
```

Expected output:

```text
Generics
4
9
true
```

Explanation of each case:

1. `Box.of("Java")` is a **static generic method**: `E = String`, returning `Box<String>`.
2. `title.get()` and `title.set(...)` use the **class-level type parameter** `T = String`, with no `<...>` declared at the method level.
3. `title.map(String::length)` uses **both type levels**: `T = String` from `title`; `R = Integer` from type inference of the `map` call.
4. `Box.max(Arrays.asList(3, 9, 5))` is a **bounded static generic method**: `E = Integer` and `Integer` implements `Comparable<Integer>`.
5. `Box.<String>of(null)` **explicitly specifies the type argument**. Without sufficiently clear type context, passing `null` can cause the compiler to infer a broader type than desired; a type witness helps express intent.

In real applications, you must decide on the `null`-handling contract: for example, `max` above only checks for an empty list and **does not support `null` elements**, because calling `current.compareTo(...)` can throw a `NullPointerException`.

## 6. Method type bounds: `extends`

A generic method often needs a specific capability from a type parameter. You cannot arbitrarily call `compareTo` on `T` without declaring a bound.

Example:

```java
public static <T extends Comparable<? super T>> T larger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

- `T extends ...` is an **upper bound**: `T` must be a type satisfying the required interface.
- `Comparable<? super T>` accepts cases where `T` compares through a supertype, which is more flexible than `Comparable<T>` in APIs using inheritance.
- The compiler only allows calling `compareTo` because the bound proves that the method exists.

Example:

```java
Integer n = larger(10, 20); // 20
String word = larger("A", "B"); // B

// larger(new Object(), new Object());
// Không hợp lệ: Object không thỏa Comparable<? super Object>.
```

Multiple bounds can be declared:

```java
interface Named {
    String name();
}

public static <T extends Number & Comparable<T>>
T chooseGreater(T first, T second) {
    return first.compareTo(second) >= 0 ? first : second;
}
```

In this example, only `Number` and `Comparable<T>` are used; when using `&` with multiple bounds, the **class bound** (if any) must come first, and the remaining bounds are interfaces. `Named` above illustrates a business interface that can be added to a generic bound in a project, such as `<T extends Number & Comparable<T> & Named>` when a type actually needs to satisfy all three. Do not attach unnecessary bounds if the method does not use that capability.

A method's bound is **independent** of the class's bound. For example, `class Catalog<T extends Entity>` can still declare `public static <N extends Number> N normalize(N n)` without using the class's `T` parameter.

## 7. Type inference and explicit type arguments

In modern Java, the compiler infers types based on **arguments, the receiving object, bounds, and sometimes the target type context**. Inference capabilities have improved across Java versions after Java 5, but the scoping principles of generic methods remain the same.

```java
static <T> T firstOrFallback(T first, T fallback) {
    return first != null ? first : fallback;
}

String label = firstOrFallback("ready", "pending");
Number metric = firstOrFallback(10, 2.5);
```

In the second example, `Integer` and `Double` are both subtypes of `Number`; the target type `Number` is valid. **Do not claim that the compiler always chooses one specific single type from just two arguments**: the inference result also depends on context and bounds.

When you need to fix the type:

```java
Number metric = GenericMethodDemo.Box.<Number>of(10).get();
```

The syntax for calling a static generic method is `ClassName.<Type>methodName(...)`. Note that the code above is valid because `Box.of` accepts `Number` as `E` even though the argument `10` has primitive type `int`, which is boxed to `Integer`.

### A common type inference pitfall

```java
import java.util.Collections;
import java.util.List;

List<String> words = Collections.emptyList();       // Suy luận String
List<String> words2 = Collections.<String>emptyList(); // Chỉ rõ String
```

`Collections.emptyList()` is a **static generic method** in the standard library (available since Java 5 and still working well). The returned value is immutable and empty; the type argument can be inferred from the left-hand side.

The `Collections.emptyList()` method is safely shared without creating a new list for each type argument: generics primarily provide **compile-time type checking**, rather than turning `List<String>` and `List<Integer>` into different runtime classes.

## 8. When to use `<T>`, and when to use a wildcard?

A method that only needs to **read** elements without requiring a type link between multiple positions usually does not need to declare `<T>`.

Example:

```java
public static void printAll(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

`List<?>` is enough to express “a list containing elements of some type”. Adding `<T>` such as `static <T> void printAll(List<T> values)` provides no needed type relationship in this case.

Conversely, when you need to ensure **the source element type is compatible with the destination type**, a generic method is useful:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class ListCopies {
    public static <T> void appendAll(
            List<? super T> destination,
            List<? extends T> source) {
        destination.addAll(source);
    }

    public static void main(String[] args) {
        List<Integer> source = Arrays.asList(1, 2, 3);
        List<Number> destination = new ArrayList<>();

        appendAll(destination, source);
        System.out.println(destination); // [1, 2, 3]
    }
}
```

Read according to the rule commonly called **PECS (Producer Extends, Consumer Super)**:

- `List<? extends T> source`: **producer** supplying elements readable as `T`.
- `List<? super T> destination`: **consumer** destination that can add values of type `T`.
- `<T>` links the two positions: the source and destination must be compatible in element type.

Thanks to this, we can copy from `List<Integer>` to `List<Number>`. A `List<Integer>` cannot be treated as a `List<Number>` because generics in Java are **invariant**; wildcards help describe data usage relationships safely.

Quick comparison:

| Need | Typically suitable choice |
| --- | --- |
| Method reads elements and handles them as `Object` | `List<?>` |
| Method reads elements needing the supertype `Number` API | `List<? extends Number>` |
| Method adds `Integer` values into an externally managed list | `List<? super Integer>` |
| Maintain relationship among source type, destination type, or return type | `<T>` and appropriate wildcards |
| Convert from `T` to `R` in an instance generic class | `<R>` with `Function<? super T, ? extends R>` |

**Avoid generics just for decoration.** A type parameter is meaningful when it describes a type relationship or constraint that the compiler needs to verify.

## 9. Generic methods with varargs

Varargs (variable-arity parameters) were introduced in Java 5 and are often combined with generic methods:

```java
public static <T> java.util.List<T> listOf(T... elements) {
    java.util.List<T> result = new java.util.ArrayList<>();
    for (T element : elements) {
        result.add(element);
    }
    return result;
}
```

However, `T...` is equivalent to receiving a `T[]` array during processing. Because generic types are usually subject to **type erasure**, certain combinations of generics with arrays/varargs can lead to **heap pollution** and compiler warnings.

For a genuinely safe method, `@SafeVarargs` can be used to confirm that no unsafe operations are performed on the varargs array:

```java
import java.util.ArrayList;
import java.util.List;

public class Combine {
    @SafeVarargs
    public static <T> List<T> combine(List<? extends T>... parts) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> part : parts) {
            result.addAll(part);
        }
        return result;
    }
}
```

This declaration only reads each list and adds elements to a new `ArrayList<T>`; it does not write an element of the wrong type into the varargs array and does not expose that array.

**Remember:**

- `@SafeVarargs` has existed since **Java 7** and remains useful; it applies to constructors, `static` methods, `final` methods, and since **Java 9** also applies to `private` instance methods.
- Only place the annotation after verifying safety; the annotation is **the API author's promise**, and does not make arbitrary operations with generic arrays safe.
- Avoid creating generic arrays like `new T[10]`; this statement is invalid because `T` usually lacks full type information at runtime.

If the API does not require varargs, accepting `Collection<? extends T>` or `List<? extends T>` usually reduces array-related risks.

## 10. Common mistakes and how to fix them

### Mistake 1 — Forgetting to declare the method-level type parameter

```java
class Util {
    // SAI: T chưa được khai báo
    // public static T echo(T value) { return value; }

    // ĐÚNG:
    public static <T> T echo(T value) {
        return value;
    }
}
```

When the compiler reports `cannot find symbol: T` or “non-static type variable T cannot be referenced from a static context”, check whether **`T` belongs to the class or the method**.

### Mistake 2 — Accidentally redeclaring `<T>` in an instance method

```java
class Bag<T> {
    private T value;

    // ĐÚNG: dùng kiểu T của Bag<T>
    public void put(T value) {
        this.value = value;
    }

    // Dễ hiểu nhầm: <T> bên dưới là kiểu MỚI của phương thức
    public <T> T repeat(T input) {
        return input;
    }
}
```

`repeat(...)` is an independent generic method; it does not force the argument to be compatible with the type of `Bag<T>`. This syntax is valid, but the name `T` causes confusion. If an independent type is desired, rename it to `<U> U repeat(U input)`. If you want to enforce using the bag's type, just write `T repeat(T input)` and **remove** `<T>` at the front.

### Mistake 3 — Assuming generics allow overloads differing only in type arguments

```java
class OverloadMistake {
    // Không thể cùng khai báo hai phương thức bên dưới:
    // static void print(List<String> a) {}
    // static void print(List<Integer> a) {}
}
```

The two signatures above have the **same erasure** to `print(List)`. The compiler cannot distinguish them as two valid overloads. The solution is to use one generic method, different method names, or parameters that truly differ according to business semantics.

### Mistake 4 — Using raw types and losing type checking

```java
Box raw = Box.of("text"); // Raw type: nên tránh trong code mới
```

In code using generic types, declare `Box<String>` or `Box<?>` as needed. Using raw types can produce `rawtypes`, `unchecked` warnings and runtime errors that are hard to catch early. Check with:

```sh
javac --release 17 -Xlint:rawtypes,unchecked GenericMethodDemo.java
```

### Mistake 5 — Confusing compile-time generics with preserving full runtime type

```java
Box<String> words = Box.of("a");
Box<Integer> counts = Box.of(1);

System.out.println(words.getClass() == counts.getClass()); // true
```

Java typically implements generics via **type erasure**. Therefore, `Box<String>` and `Box<Integer>` share the same runtime class. Do not expect to distinguish them with `instanceof Box<String>` (this syntax is invalid for checking specific parameterized types at runtime). When the type must be known during runtime processing, design the API to carry type information explicitly, such as `Class<T>` when appropriate.

> Note: this `Box` example refers to the same **runtime class** of two instances. It does not mean the compiler ignores generic checking; type checking is still performed wherever the language can guarantee it.

### Mistake 6 — Over-constraining a generic method

```java
// Không cần generic nếu chỉ tính tổng các Number:
public static double total(List<? extends Number> values) {
    double sum = 0.0;
    for (Number value : values) {
        sum += value.doubleValue();
    }
    return sum;
}
```

Writing `<T extends Number>` can also be valid, but provides no extra benefit if the method **does not need to preserve type `T` in another position**. A simpler API is usually easier to read and use.

## 11. Checklist when designing generic APIs

Before publishing or changing a method, check yourself:

1. Does the method depend on **object state**? If yes, it is usually an instance method; if not, consider `static`.
2. Has the needed type already been declared on the **generic class**? If it is an instance method, prefer reusing that exact type.
3. Does the method need an **independent type per call**? If so, declare `<T>`, `<R>`, or `<K, V>` before the return type.
4. If `<T>` is declared, does it establish a useful link between **input, output, or multiple parameters**? If not, consider a wildcard.
5. If specific APIs need to be called on `T`, has an appropriate **bound** been declared?
6. If there is `T...` or `List<T>...`, have heap pollution and the conditions for using `@SafeVarargs` been evaluated?
7. Has it been compiled with `--release` for the minimum target Java version and with generic warnings enabled?

## 12. Practice exercises

### Exercise 1 — Identify type scope

Given the declaration:

```java
class Pair<A, B> {
    A first;
    B second;

    public A left() { return first; }

    public <R> R convert(java.util.function.Function<? super B, ? extends R> f) {
        return f.apply(second);
    }

    public static <X, Y> Pair<X, Y> of(X left, Y right) {
        Pair<X, Y> result = new Pair<>();
        result.first = left;
        result.second = right;
        return result;
    }
}
```

Answer: Where are `A` and `B` declared? Where is `R`? Why does `of(...)` declare `<X, Y>`? With `Pair<String, Integer> pair = Pair.of("total", 42);`, what is the inferred type of `pair.convert(Object::toString)`?

**Suggested answer:** `A` and `B` are class-level types; `R` is an instance method-level type; `X` and `Y` are static method-level types; `Object::toString` returns `String`, so `R = String`.

### Exercise 2 — Write a reusable generic method

Write `public static <T> T requireNonNull(T value, String message)`, returning the same object if not `null`, or throwing `NullPointerException` with `message` if `null`.

**Reference answer:**

```java
public static <T> T requireNonNull(T value, String message) {
    if (value == null) {
        throw new NullPointerException(message);
    }
    return value;
}
```

In practice, Java already provides `java.util.Objects.requireNonNull(...)`, so you can **use the standard API** instead of writing your own. The purpose of the exercise is to practice declaring a generic method and linking input/output types.

### Exercise 3 — Choose a flexible signature

Given the requirement “add elements from `List<Integer>` into `List<Number>`”. Explain why `void append(List<Number> dst, List<Number> src)` does not accept `List<Integer>`. Then rewrite it following the pattern `<T> void append(List<? super T> dst, List<? extends T> src)`.

**Self-assessment criteria:** the signature must compile for `append(numberList, integerList)`; no casts and no raw types needed.

## 13. Official reference documentation

- [Java Language Specification — Java SE 25, §8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): method-level type parameter declarations, scope, and bounds.
- [Java Language Specification — Java SE 25, §8.1.2 Generic Classes and Type Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.2): class type parameters, constraints on members in static contexts.
- [Java Language Specification — Java SE 25, §18 Type Inference](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html): foundation of type inference in method invocations.
- [Java Language Specification — Java SE 25, §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): explains why generics do not create separate runtime classes for each type argument.
- [Java SE 25 API Documentation — `Collections.emptyList()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#emptyList()): example of a static generic method in the standard library.
- [Java SE 25 API Documentation — `@SafeVarargs`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/SafeVarargs.html): annotation usage scope and API author's safety commitment.
- [Java SE 25 API Documentation — `Function<T,R>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html): functional type used to design transforming instance generic methods.

When applying to a real project, replace the Java SE 25 documentation with your application's **target JDK version** and verify each API/member against that version. Core rules on generic methods, static methods, type parameter scope, and type erasure remain valid in modern Java.
