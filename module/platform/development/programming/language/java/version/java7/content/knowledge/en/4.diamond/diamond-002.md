# Inferring Type Arguments at Instantiation with `<>` (Diamond Operator)

> **Topic: Java 7 / Diamond.** The `<>` syntax in `new GenericType<>()` allows the compiler to infer **generic type arguments** when creating an object, using the expression's context and constructor constraints. Introduced in Java 7, this feature is still used every day in Java 17, 21, and modern JDKs. This article focuses solely on the mechanisms and idioms that remain valuable today, while noting Java 8/9/10 enhancements when combined with diamond.

## 1. What Problem Does Diamond `<>` Solve?

Before this syntax existed, developers had to repeat type arguments on both sides of an assignment. Since Java 7, object creation expressions can let the compiler infer the right-hand side:

```java
// Still valid syntax, but often unnecessarily verbose:
List<String> names = new ArrayList<String>();

// Diamond operator: type arguments on the right-hand side are inferred by the compiler.
List<String> names = new ArrayList<>();
```

This is an **illustrative syntax snippet**; the two same-named declarations are shown only for comparison and should not be placed together in the same scope. In practice, a single declaration with diamond is both concise and retains full type checking. The variable `names` has compile-time type **`List<String>`**, and the created object is an **`ArrayList<String>`**.

Other common examples:

```java
Map<String, Integer> scores = new HashMap<>();
Set<Long> ids = new HashSet<>();
Deque<String> queue = new ArrayDeque<>();
Map<String, List<Integer>> index = new LinkedHashMap<>();
```

All of these are *snippets* to be placed inside an appropriate method/class with imports from `java.util`. Diamond is especially helpful with nested generics: `new LinkedHashMap<>()` avoids copying `String, List<Integer>` again.

**Reading `<>` accurately:**

- The left-hand side `List<String>` is a **parameterized type**, where `String` is explicitly stated.
- The right-hand side `new ArrayList<>()` is a **constructor invocation expression** using diamond; the compiler infers the concrete type argument.
- `<>` is **not type `Object`**, does not mean "ignore generics", and does not create "dynamic generics" at runtime.
- Diamond does not replace the class or constructor name: you still have to write `new ArrayList<>()` or `new HashMap<>()` and choose the appropriate collection implementation.

## 2. How Does the Compiler Infer Types?

When encountering `new ArrayList<>()`, the compiler uses available information to determine type parameters, such as:

1. **Target type** from the declaration/assignment expression or compatible context, e.g., `List<String>`.
2. **Arguments passed to the constructor**, e.g., a collection of `String`s.
3. **Class/constructor constraints** (generic bounds) and valid type conversions.

In the typical case:

```java
List<String> result = new ArrayList<>();
```

You can think of the compiler as determining `E = String` for `ArrayList<E>`, because the initialization expression must be compatible with `List<String>`. Inference happens **at compile time**; the program does not re-infer on every execution. If the compiler cannot find a solution satisfying all constraints, the source code fails to compile.

### 2.1. Inference from the target type

```java
List<String> words = new ArrayList<>();
List<Integer> numbers = new ArrayList<>();
Map<String, List<Long>> lookup = new HashMap<>();
```

The same `new ArrayList<>()` syntax produces different type arguments depending on the **declaration context**. The diamond operator does not default every collection to `List<Object>` when a clear target type is present.

### 2.2. Inference from constructor arguments

```java
List<String> original = List.of("A", "B");
List<String> copied = new ArrayList<>(original);
```

The constructor `ArrayList(Collection<? extends E>)` supplies additional information about `E`. The new object is a mutable list containing elements copied from `original`. `List.of(...)` was added in **Java 9**; diamond remains the mechanism introduced in Java 7. Do not confuse **copying data** with **inferring type parameters**: those are two distinct roles within the same expression.

### 2.3. Inference has limits

Diamond does not "guess" business types from variable intent. For example:

```java
var values = new ArrayList<>();
```

Since **Java 10**, `var` asks the compiler to infer the *local variable type* from the initializer expression. Because there are no constructor arguments and no `List<String>` on the left-hand side to constrain `E`, the resulting type is **`ArrayList<Object>`**. These are two separate inference mechanisms: **diamond for constructor type arguments** and **`var` for local variable types**. Section 6 verifies this consequence with a runnable program.

## 3. Complete Example: Generic Collections with Diamond

Save as `DiamondBasicsDemo.java`:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class DiamondBasicsDemo {
    public static void main(String[] args) {
        List<String> languages = new ArrayList<>();
        languages.add("Java");
        languages.add("Kotlin");

        Map<String, List<Integer>> versions = new LinkedHashMap<>();
        versions.put("Java", new ArrayList<>());
        versions.get("Java").add(7);
        versions.get("Java").add(17);

        System.out.println("languages=" + languages);
        System.out.println("versions=" + versions);
    }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 --release 17 DiamondBasicsDemo.java
java DiamondBasicsDemo
```

Stdout:

```text
languages=[Java, Kotlin]
versions={Java=[7, 17]}
```

**Why does it work?**

- `languages` requires `List<String>`, so `new ArrayList<>()` receives type argument `String`.
- `versions` has type `Map<String, List<Integer>>`, so `new LinkedHashMap<>()` infers the two type arguments `String` and `List<Integer>`.
- `versions.put("Java", new ArrayList<>())` places the diamond expression in the `List<Integer>` parameter context of the `put` call, allowing `Integer` to be inferred.
- `languages.add(123)` will **not compile** because `123` is not a `String`. Diamond does not remove type checking.
- `LinkedHashMap` is used so that the printed order in the example is predictable by insertion order; choosing a data structure is a separate decision unrelated to diamond.

## 4. Diamond with Custom Generic Classes

Diamond works with **your own custom generic classes**, provided the instantiation expression and type constraints match. It is not limited to JDK collections.

Save as `DiamondPairDemo.java`:

```java
public class DiamondPairDemo {
    static final class Pair<K, V> {
        private final K first;
        private final V second;

        Pair(K first, V second) {
            this.first = first;
            this.second = second;
        }

        K first() {
            return first;
        }

        V second() {
            return second;
        }
    }

    static final class NumericBox<T extends Number> {
        private final T value;

        NumericBox(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    public static void main(String[] args) {
        Pair<String, Integer> setting = new Pair<>("port", 8080);
        NumericBox<Long> counter = new NumericBox<>(42L);

        System.out.println(setting.first() + "=" + setting.second());
        System.out.println("counter=" + counter.get());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 DiamondPairDemo.java
java DiamondPairDemo
```

```text
port=8080
counter=42
```

**Key distinctions:**

- `Pair<K, V>` declares **two type parameters**. `Pair<String, Integer>` on the left specifies type arguments `String` and `Integer`; the constructor receives matching values.
- `NumericBox<T extends Number>` only accepts type arguments satisfying the `extends Number` bound. `NumericBox<Long>` is valid; `NumericBox<String>` is rejected by the compiler.
- The literal `42L` has primitive type `long`, which is boxed into `Long` when passed to the constructor with `T = Long`.
- The diamond syntax does not remove the generic nature of `first()` / `second()`; the compiler still knows they return `String` / `Integer` when using `setting`.
- Having constructor parameters `K` and `V` checks compatibility between **input values** and the **target type**. If those two sources conflict, the compiler reports an error rather than coercing types arbitrarily.

## 5. Diamond in Modern Expression Contexts

Diamond keeps the exact form `new Type<>()` when used in declarations, method arguments, return values, or lambdas.

Save as `DiamondContextsDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class DiamondContextsDemo {
    static void printCount(List<String> values) {
        System.out.println("count=" + values.size());
    }

    static List<String> emptyNames() {
        return new ArrayList<>();
    }

    public static void main(String[] args) {
        List<String> copied = new ArrayList<>(List.of("An", "Bình"));
        printCount(new ArrayList<>());
        System.out.println("copy=" + copied);
        System.out.println("empty=" + emptyNames());

        Supplier<List<String>> factory = () -> new ArrayList<>();
        List<String> created = factory.get();
        created.add("Java");
        System.out.println("factory=" + created);
    }
}
```

```bash
javac -encoding UTF-8 --release 17 DiamondContextsDemo.java
java DiamondContextsDemo
```

```text
count=0
copy=[An, Bình]
empty=[]
factory=[Java]
```

Here, the compiler checks the target type when using `new ArrayList<>()` in the `printCount` call, in `return`, and inside a lambda. **Lambdas/functional interfaces are a Java 8 feature**; `List.of` belongs to Java 9. In systems running modern JDKs, these mechanisms compose naturally with Java 7's diamond operator.

**Design tip:** declare via interfaces when appropriate, e.g., `List<String>` instead of `ArrayList<String>` in APIs/local variables, because that lets you swap implementations without changing consuming code. Choosing `ArrayList`, `LinkedHashMap`, or another implementation depends on requirements such as ordering, performance, keys, and mutability; generic type inference **does not choose the implementation for you**.

## 6. Combining Diamond with `var`: When Does Inference Produce `Object`?

This is an easy mistake to make when upgrading code to Java 10+:

```java
var items = new ArrayList<>();
items.add("Java");
items.add(7);   // Valid: items is ArrayList<Object>
```

Here, `var` takes its type from the right-hand side, but `new ArrayList<>()` lacks enough constraints to infer a specific element type. The resulting type is `ArrayList<Object>`; adding both `String` and `Integer` is valid. If the goal is a list containing only `String`, use one of the explicit forms:

```java
List<String> items = new ArrayList<>(); // Clear target type, still uses diamond
var items2 = new ArrayList<String>();   // Explicit initialization type, var infers accurately
var items3 = new ArrayList<>(List.of("Java")); // Constructor argument guides String
```

The snippets above are **separate illustrative declarations** (do not put duplicate variable names in the same method). `var` does not disable type checking, but if it infers an overly broad type like `Object`, the compiler will allow values that business logic does not intend.

Save as `DiamondVarDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class DiamondVarDemo {
    public static void main(String[] args) {
        var mixed = new ArrayList<>();
        mixed.add("Java");
        mixed.add(7);

        var typed = new ArrayList<String>();
        typed.add("Java");

        var inferredFromValues = new ArrayList<>(List.of("A", "B"));
        inferredFromValues.add("C");

        System.out.println("mixed=" + mixed);
        System.out.println("typed=" + typed);
        System.out.println("copied=" + inferredFromValues);
    }
}
```

```bash
javac -encoding UTF-8 --release 17 DiamondVarDemo.java
java DiamondVarDemo
```

```text
mixed=[Java, 7]
typed=[Java]
copied=[A, B, C]
```

Remember: `var` can only be used where the language supports local variable type inference (plus certain later syntax additions), and it **does not turn Java into a dynamically typed language**. For empty collections, declaring `List<DomainType> list = new ArrayList<>()` usually communicates intent better than `var list = new ArrayList<>()`.

## 7. Diamond Still Obeys Invariance and Wildcards

Generic inference does not alter Java's type compatibility rules. `ArrayList<Integer>` is **not** a subtype of `List<Number>`, even though `Integer` is a subtype of `Number`. This is **invariance** in generics, which matters when the compiler decides whether to accept an inferred type.

Invalid code:

```java
List<Number> numbers = new ArrayList<Integer>();
// Compile error: ArrayList<Integer> is not compatible with List<Number>
```

If you need a collection capable of storing different subtypes of `Number`:

```java
List<Number> numbers = new ArrayList<>();
numbers.add(10);
numbers.add(2.5);
```

Here the compiler infers `ArrayList<Number>` from the left-hand side. If you only need to **read** from a list of some subtype of `Number`, you can use `List<? extends Number>`. If you need to **write** `Integer` values into an appropriate collection, you can use `List<? super Integer>`. These two wildcard forms carry their own restrictions:

```java
List<? extends Number> source = new ArrayList<Integer>();
List<? super Integer> sink = new ArrayList<Number>();
sink.add(10);          // Valid: Integer
Number n = source.isEmpty() ? 0 : source.get(0);
```

This is an illustrative generic snippet, not a standalone program. With `source`, you cannot arbitrarily call `source.add(10)` because the compiler does not know which exact subtype is held. With `sink`, the safest minimal type of `sink.get(0)` is `Object`. Diamond can be used at instantiation when constraints supply enough information, but it **cannot bypass** wildcard restrictions.

**Principle:** use diamond to cut repetition; when encountering compile errors involving `List<X>` / `List<Y>`, revisit generic types, variance, and API contracts instead of working around them with raw types or ungrounded casts.

## 8. Diamond vs. Raw Types and Unchecked Casts

Compare:

| Syntax | Compile-time generic checking | Recommendation |
| --- | --- | --- |
| `List<String> a = new ArrayList<>();` | Yes; compiler infers `String` | Idiomatic, clear |
| `List<String> a = new ArrayList<String>();` | Yes; `String` written explicitly | Valid when it helps express intent |
| `List a = new ArrayList();` | Raw type, drops many generic checks | Avoid in new code |
| `List<String> a = new ArrayList();` | Unchecked conversion from raw type, usually triggers warning | Fix the type source or API, do not hide warnings |
| `var a = new ArrayList<>();` | Generic, but `E` is `Object` here | Check whether the resulting type matches intent |

Using diamond does **not** create a raw type. A raw type is syntax that uses a generic class name while **omitting all type parameters**, such as `new ArrayList()`; this discards information needed to check elements at compile time.

Example of **problematic** code solely to understand warnings:

```java
List raw = new ArrayList();
raw.add(42);
List<String> names = raw;     // unchecked conversion warning
String first = names.get(0);  // ClassCastException at runtime
```

When compiled with `javac -Xlint:rawtypes -Xlint:unchecked`, the compiler helps locate raw/unchecked usages. Some projects integrating legacy libraries must deal with non-generic API boundaries; the solution is to isolate conversions and validate data at the boundary rather than letting raw types spread inside the application.

**Type erasure still exists:** a standard JVM does not keep the type arguments of `new ArrayList<String>()` as a distinct runtime object class. Two objects `new ArrayList<String>()` and `new ArrayList<Integer>()` have the same runtime class `ArrayList`. Generic checks are primarily a **compile-time** benefit; diamond does not change this rule.

## 9. Can Diamond Be Used with Anonymous Classes?

**Yes, on Java 9 and later**, when inference satisfies language rules. The Java 7/8 restriction on `new GenericType<>() { ... }` was relaxed in Java 9. In JDK 17+ projects, the following case is valid:

Save as `DiamondAnonymousDemo.java`:

```java
import java.util.concurrent.Callable;

public class DiamondAnonymousDemo {
    public static void main(String[] args) throws Exception {
        Callable<String> task = new Callable<>() {
            @Override
            public String call() {
                return "Hoàn tất";
            }
        };

        System.out.println(task.call());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 DiamondAnonymousDemo.java
java DiamondAnonymousDemo
```

```text
Hoàn tất
```

The example uses Java 17 so there is no version conflict. If maintaining code that must compile with `--release 8`, do not use diamond with anonymous classes because **Java 8 does not support** that case. For simple tasks using a functional interface, Java 8 lambdas are usually more concise; anonymous classes remain useful when you need to express a concrete class/interface implementation.

**Distinction:** `new Runnable<>()` is invalid because `Runnable` is **not a generic interface**. Diamond only applies when the type being instantiated has generic parameters.

## 10. Where `<>` Cannot Be Written

Diamond has a specific syntactic scope: it belongs in an **instance creation expression of a generic class**. It is not a wildcard symbol replacing every type declaration.

| Incorrect syntax | Reason | Correct syntax |
| --- | --- | --- |
| `List<> items = new ArrayList<>();` | Generic type declarations cannot omit type arguments like this | `List<String> items = new ArrayList<>();` |
| `new String<>()` | `String` is not a generic class | `new String(...)` with an appropriate constructor |
| `new ArrayList<?>();` | Wildcards cannot be used directly as explicit type arguments when instantiating like this | `new ArrayList<>()` with an appropriate target type |
| `new HashMap<>()` then assuming all keys/values are `String` | No such type constraint exists in isolation | Declare `Map<String, String> map = new HashMap<>();` |
| `List<Number> n = new ArrayList<Integer>();` | Generics are invariant; not a missing-diamond error | `List<Number> n = new ArrayList<>();` if multiple `Number` subtypes are needed |
| `var words = new ArrayList<>();` expecting `words` to be `ArrayList<String>` | No target type `String` to infer from | `var words = new ArrayList<String>();` or declare on the left-hand side |

Also do not confuse diamond `<>` with comparison operators `<` and `>` in expressions, or with `<T>` when **declaring a generic method**. For example, `static <T> T identity(T value)` defines a **method type parameter**; that is a different mechanism, though both rely on the generics system.

## 11. When to Write Explicit Types Instead of Diamond?

Diamond is a great default when the type context is already clear. However, there are situations where writing an explicit type at the constructor improves readability or prevents overly broad inference:

- `var result = new ArrayList<String>();`: the type argument must appear on the right-hand side because `var` does not supply `String`.
- `new ArrayList<String>()` inside a complex expression: it can clarify intent if the context is obscured, though there is no need to repeat it mechanically when the left-hand side is clear.
- When the compiler reports a type constraint error, an intermediate declaration with explicit types helps reveal type inference limits; inspect the actual API instead of forcing `Object` to make it compile.
- In public APIs, prefer concrete parameter/return types like `List<Order>`; shortening constructors with diamond should not hide external type contracts.

**Do not write raw types as a "quick fix" for inference errors.** If the desired type is incompatible with the constructor or arguments, that is usually a useful signal to fix the data model.

### 11.1. Diamond does not determine mutability

`new ArrayList<>()` creates a mutable list because **`ArrayList`** behaves that way, not because of `<>`. `List.of("a", "b")` (Java 9) returns a list that does not support element/structural modification, whereas `new ArrayList<>(List.of("a", "b"))` is a mutable `ArrayList` copy. The compiler infers **type parameters**; it does not choose immutability or synchronization for you.

### 11.2. Diamond does not perform deep runtime element checks

`List<String> names = new ArrayList<>();` prevents `names.add(123)` at compile time, but data from deserialization, reflection, or raw APIs still needs validation when crossing unsafe boundaries. The `String` type argument does not make external input validation unnecessary.

## 12. Practice: Choosing Appropriate Syntax

**Scenario A — code processing a list of users**

```java
List<String> usernames = new ArrayList<>();
```

The element type is clear on the left-hand side, so diamond is readable and preserves type checking.

**Scenario B — mutable copy from a source list**

```java
List<String> editable = new ArrayList<>(List.of("An", "Bình"));
editable.add("Chi");
```

Uses diamond and the copy constructor. If the source data has an unmodifiable contract, do not confuse the `ArrayList` copy with an immutable list.

**Scenario C — declaring with `var` in a modern JDK**

```java
var users = new ArrayList<User>();
```

This snippet assumes a `User` class already exists. Thanks to `new ArrayList<User>()`, the compiler infers `users` as `ArrayList<User>`, avoiding element type `Object`. If you want to expose the interface on the left-hand side, write `List<User> users = new ArrayList<>();`.

**Scenario D — nested generics**

```java
Map<String, List<Integer>> results = new HashMap<>();
results.put("passed", new ArrayList<>());
```

No need to repeat `String, List<Integer>` on the constructor. As data or logic grows more complex, continue choosing clear variable names, APIs, and structures.

## 13. Self-Check Questions

1. **Is `<>` in `new ArrayList<>()` a raw generic type or an inferred generic type?**  
   **Answer:** Inferred generic type. The compiler determines the type argument from context and constraints.

2. **Why does `List<String> a = new ArrayList<>();` allow adding `"Java"` while `a.add(1)` is rejected?**  
   **Answer:** The compiler infers element type `String`; calling `add(Integer)` violates the `List<String>` contract.

3. **Do `var a = new ArrayList<>();` and `List<String> a = new ArrayList<>();` have the same element type?**  
   **Answer:** No. The first infers `Object` in this context; the second infers `String`.

4. **Does `Map<String, List<Integer>> m = new HashMap<>();` infer only one type argument?**  
   **Answer:** No, `HashMap<K,V>` has two type arguments: `K=String` and `V=List<Integer>`.

5. **Can you replace `List<Number> x = new ArrayList<Integer>();` with `List<Number> x = new ArrayList<>();`?**  
   **Answer:** Yes, if your actual goal is a new `List<Number>`. Diamond infers `Number`; it does not make `ArrayList<Integer>` a subtype of `List<Number>`.

6. **Once you use diamond, do you still need to care about type erasure?**  
   **Answer:** Yes. Diamond is compile-time shorthand; Java generics still undergo erasure as usual.

7. **Is diamond with an anonymous class valid when compiling for Java 8?**  
   **Answer:** No. Support for this syntax was added in Java 9; on Java 17+ it can be used when inference constraints are met.

8. **Practice exercise:** Create a `Map<String, List<String>>` and a method that appends a new line for a key, using `computeIfAbsent` (Java 8+) with `new ArrayList<>()`, then print the result. Explain the inferred type of the new collection.

9. **Practice exercise:** Try `var values = new ArrayList<>();` and add a string and a number; change it to `var values = new ArrayList<String>();` and observe the compile-time error for the numeric element.

10. **Practice exercise:** Write `Pair<A, B>` with a constructor and two getters; create `Pair<String, Long>` using diamond; try passing `"42"` as the second argument and explain why the compiler rejects it.

## 14. Official References

- [Java Language Specification — Class Instance Creation Expressions (`15.9)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.9): `new` syntax, diamond, and inference rules during object creation.
- [Java Language Specification — Type Inference (`18)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-18.html): constraint and type inference mechanisms.
- [Java Language Specification — Type Erasure (`4.6)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.6): why generic arguments do not create distinct runtime types.
- [Java Language Specification — Local Variable Type Inference (`14.4)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.4): rules for `var`.
- [Java SE 17 API — ArrayList](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ArrayList.html): constructors and `Collection<? extends E>`.

**Takeaway:** Use `new GenericType<>()` when the context is clear enough for the compiler to infer type arguments. This inference **occurs only at compile time**, preserving generic checks and type erasure. When combining with `var`, note that a standalone `new ArrayList<>()` typically infers `Object`. The best syntax is one that is concise while accurately expressing element types, constructors, and API contracts.
