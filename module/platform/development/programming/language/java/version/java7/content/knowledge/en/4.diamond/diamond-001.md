# Type Parameters at Declaration vs. Object Creation: Diamond `<>` in Java

**Context:** Java 7 — Diamond (`<>`)  
**Focus:** Distinguish type parameters **declared** in a generic class/interface/method, type arguments **specified** at the use site, and types **inferred** when creating an object. These concepts remain foundational when using Java 17, 21, or newer JDKs.

When you write `List<String> names = new ArrayList<>();`, the `<>` on the right-hand side is called the **diamond operator**. It avoids repeating `String` while preserving compile-time type checking. The `<>` operator does **not** make the list "typeless"; the compiler infers the appropriate type from context.

## 1. The Big Picture: Three Places to Distinguish

Consider the declaration:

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

And its usage:

```java
Box<String> title = new Box<>("Java");
```

| Location | Syntax | Meaning |
| --- | --- | --- |
| **At class definition** | `class Box<T>` | `T` is a **type parameter** (formal type parameter): a placeholder symbol representing a data type that the caller of the class will choose. |
| **At variable declaration** | `Box<String> title` | `String` is a **type argument** (actual type argument), specifying that `T` for the variable `title` is `String` during type checking. |
| **At constructor call** | `new Box<>("Java")` | `<>` asks the compiler to **infer** the appropriate type argument instead of repeating `new Box<String>("Java")`. |
| **At value retrieval** | `String text = title.get()` | `get()` has return type `String` according to the generic contract, requiring no cast. |

Visualizing the flow of type information:

```text
Type definition:    Box<T>            T is a placeholder for a type
                          |
Type usage:         Box<String>       T is bound to String
                          |
Object creation:    new Box<>("Java") The compiler infers String
                          |
Reading result:     title.get()       Checked as String
```

**Core idea:** `<T>` at the definition **declares a type parameter name**; `<String>` at the use site **provides a concrete type argument**; `<>` at instantiation **lets the compiler find the type argument** from context. The three forms look similar, but they cannot be swapped arbitrarily.

## 2. Declaring Type Parameters: `<T>`, `<E>`, `<K, V>`

### 2.1. Defining a generic class

`class Box<T>` defines a class with a type parameter `T`. Inside the class, `T` can be used as a field type, method parameter type, and return type. When you write `Box<String>`, the compiler checks that `String` is passed in and `String` is returned according to the contract.

The name `T` is just a **symbolic name**, not a mandatory keyword. Readable conventions include `T` (Type), `E` (Element), `K` (Key), `V` (Value), and `R` (Result). For complex business domains, you can use more meaningful names, such as `<Request, Response>`.

A class can have multiple type parameters:

```java
final class Pair<K, V> {
    private final K key;
    private final V value;

    Pair(K key, V value) {
        this.key = key;
        this.value = value;
    }

    K key() { return key; }
    V value() { return value; }
}
```

When using `Pair<String, Integer> pair = new Pair<>("retry", 3);`, the compiler infers **both** type arguments: `K = String`, `V = Integer`.

### 2.2. Generic interfaces and generic methods

An **interface** can also declare type parameters, such as `interface Repository<ID, Entity>`. An implementing class can stay generic (`class MemoryRepo<ID, Entity> implements Repository<ID, Entity>`) or fix certain type arguments (`class UserRepo implements Repository<Long, User>`). This decision affects the contract of the entire API, independently of using the diamond operator at the constructor.

A generic method has its own type parameter list:

```java
static <T> T first(java.util.List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("List must not be empty");
    }
    return values.get(0);
}
```

This is an **illustrative snippet** placed inside a class, not a standalone `main` program. The `<T>` **before the return type** declares the method's type parameter. When calling `String firstName = first(List.of("Lan", "Minh"));`, the compiler infers `T` for the method call. This is **generic method type inference**, which is different from the diamond operator of a `new` expression, even though both rely on type inference.

### 2.3. Type bounds with `extends`

If an API only processes numbers, you can declare `class Measure<T extends Number>`. Then `T` must be `Number` or an appropriate subtype. The diamond operator does **not** bypass this bound:

```java
Measure<Integer> ok = new Measure<>(6);
// Measure<String> wrong = new Measure<>("six"); // Invalid.
```

The two lines above are **illustrative**, assuming class `Measure<T extends Number>` exists; a complete runnable example is in Section 4. Bounds can also use interfaces, such as `<T extends Comparable<T>>`. The `extends` keyword in a generic type bound expresses the constraint satisfaction relationship, including interfaces.

## 3. Diamond `<>` at Object Creation

### 3.1. Comparing full declaration and shorthand syntax

Both initializations below have the same type-checking semantics:

```java
java.util.List<String> a = new java.util.ArrayList<String>();
java.util.List<String> b = new java.util.ArrayList<>();
```

In the second form, the compiler already knows the left-hand side is `List<String>`, so it infers the type argument of `ArrayList` as `String`. The diamond operator was introduced in **Java 7** and remains the standard, idiomatic style when the type argument on the right-hand side is clear from context.

Other examples:

```java
java.util.Map<String, Integer> counts = new java.util.HashMap<>();
java.util.Set<Long> ids = new java.util.HashSet<>();
Pair<String, Integer> item = new Pair<>("retry", 3);
```

These are **illustrative declarations** within the scope of a class where `Pair` is defined as above. With `HashMap<K, V>`, the compiler infers `K = String` and `V = Integer` simultaneously. With `Pair<>`, the same reasoning applies to custom generic classes.

**The diamond operator is only shorthand at a constructor call** of a generic type. It does not replace designing type parameters on the class/interface, does not declare new type parameters on its own, and does not mean disabling type checking.

### 3.2. Why is the diamond operator different from a raw type?

Comparison:

| Syntax | Generic type checking? | Assessment |
| --- | --- | --- |
| `List<String> a = new ArrayList<String>();` | Yes | Valid, though the type argument is repeated. |
| `List<String> a = new ArrayList<>();` | Yes | **Preferred** when the target type is clear. |
| `List<String> a = new ArrayList();` | Calls the constructor as a **raw type**; may produce an unchecked conversion warning | Avoid writing new code this way. |
| `List a = new ArrayList();` | Both variable and constructor are raw | Loses much type safety; usually found only in legacy code that needs fixing. |

**`new ArrayList<>()` and `new ArrayList()` are not equivalent.** With diamond, compilation preserves the generic contract. With a raw type, the compiler cannot perform full checks and may allow operations that insert wrongly typed data into the collection, only to fail later when reading.

The fact that a program using raw types still compiles does **not** prove it is safe. When encountering an `unchecked` warning, you should trace the data source and replace the raw type with the exact generic type rather than hiding the warning with a cast or `@SuppressWarnings` unless the safety condition has been proven.

### 3.3. Context-based inference

Modern JDKs can use a **target type** from multiple positions to check and infer types in an expression:

```java
// A. From the variable type:
java.util.List<String> words = new java.util.ArrayList<>();

// B. From the method return type:
static java.util.List<String> emptyWords() {
    return new java.util.ArrayList<>();
}

// C. From the method parameter type:
static void acceptWords(java.util.List<String> values) {
    System.out.println(values.size());
}
static void call() {
    acceptWords(new java.util.ArrayList<>());
}
```

These snippets **illustrate method members inside a class**, not standalone runnable code. In case A, the target type on the left-hand side is `List<String>`. In B, the method return type is `List<String>`. In C, the argument position requires `List<String>`. Specific inference capabilities also depend on the rules of the Java version in use; when writing new code on **JDK 17+**, all of these are normal use cases.

The compiler combines constraints from the target type, constructor arguments, and generic declarations. If no type can satisfy all constraints, **compilation fails**; the diamond operator does not force an invalid type to become valid.

## 4. Complete Example: Generic Class, Diamond, and Multiple Type Arguments

Save as `DiamondBasicsDemo.java`:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class DiamondBasicsDemo {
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
        List<String> names = new ArrayList<>();
        names.add("Lan");
        names.add("Minh");

        Box<Integer> score = new Box<>(42);

        Map<String, Integer> lengths = new LinkedHashMap<>();
        for (String name : names) {
            lengths.put(name, name.length());
        }

        System.out.println(names);
        System.out.println(score.get());
        System.out.println(lengths);
    }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 DiamondBasicsDemo.java
java DiamondBasicsDemo
```

Exact output:

```text
[Lan, Minh]
42
{Lan=3, Minh=4}
```

Key line explanations:

- `List<String> names`: the type argument at the **variable declaration** is `String`. `new ArrayList<>()` infers the same type without repeating `String`.
- `Box<Integer> score = new Box<>(42)`: the class defines `<T>`, and this variable binds `T = Integer`. The integer `42` is boxed into an `Integer` object according to the generic contract.
- `Map<String, Integer> lengths = new LinkedHashMap<>()`: infers two type arguments. `LinkedHashMap` is chosen so that iteration order matches insertion order and is predictable; using diamond has nothing to do with collection ordering.

If you try to write `names.add(123);`, the compiler reports a type error. The system catches this error **before the program runs**. Similarly, `String text = score.get();` is invalid because `get()` here returns `Integer`.

## 5. Complete Example: Type Inference in Generic Methods and Nested Generics

Save as `InferenceDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class InferenceDemo {
    static <T> List<T> one(T item) {
        List<T> result = new ArrayList<>();
        result.add(item);
        return result;
    }

    static List<String> emptyWords() {
        return new ArrayList<>();
    }

    static void appendWord(List<String> target) {
        target.add("done");
    }

    public static void main(String[] args) {
        List<String> words = one("hello");
        List<String> empty = emptyWords();

        List<String> target = new ArrayList<>();
        appendWord(target);

        List<List<String>> groups = new ArrayList<>();
        groups.add(new ArrayList<>());
        groups.get(0).add("nested");

        System.out.println(words);
        System.out.println(empty.size());
        System.out.println(target);
        System.out.println(groups);
    }
}
```

```bash
javac -encoding UTF-8 InferenceDemo.java
java InferenceDemo
```

```text
[hello]
0
[done]
[[nested]]
```

In `one`, `<T>` **declares a generic method**, while `List<T> result = new ArrayList<>()` is **constructor diamond inference**. In `List<List<String>> groups`, the outer list's type argument is `List<String>`. When calling `groups.add(new ArrayList<>())`, Java uses context to create an element of the right type `List<String>`.

This combination is useful when building nested collections. Be careful to distinguish the levels: `List<List<String>>` is a list of **lists of strings**, not a single `List<String>`. You can pass `new ArrayList<>()` to a method expecting `List<String>` when the syntax and inference rules of your Java version permit it.

## 6. `var` and Diamond: Do Not Lose Type Information

Since **Java 10**, the `var` keyword lets the compiler infer the type of a **local variable** from its initializer expression. This is **variable type** inference, whereas diamond is **constructor type argument** inference. Combining them without additional type information can produce an unintended result.

Compare:

```java
List<String> a = new ArrayList<>();  // String from left-hand side
var b = new ArrayList<String>();     // ArrayList<String> from right-hand side
var c = new ArrayList<>();           // ArrayList<Object> when specific constraints are missing
```

This is a **syntax example**, assuming `List` and `ArrayList` are imported. In case `c`, the compiler has no `List<String>` on the left to rely on, so it infers `Object` for the type argument in this context. Calling `c.add("text")` and then `c.add(42)` are both valid, even though the author might have thought the collection only held strings.

Save `VarDiamondDemo.java`:

```java
import java.util.ArrayList;

public class VarDiamondDemo {
    public static void main(String[] args) {
        var typed = new ArrayList<String>();
        typed.add("safe");

        var broad = new ArrayList<>();
        broad.add("text");
        broad.add(42);

        System.out.println(typed);
        System.out.println(broad);
    }
}
```

```bash
javac -encoding UTF-8 VarDiamondDemo.java
java VarDiamondDemo
```

```text
[safe]
[text, 42]
```

**Recommendations for new code:**

- When you want to express the contract via an interface and element type: `List<String> names = new ArrayList<>();`.
- When using `var` appropriately and wanting to preserve the exact element type: `var names = new ArrayList<String>();`.
- Avoid `var names = new ArrayList<>();` when you actually need `String`; the inferred type does not retroactively change when elements are added later.
- `var` is not a dynamic type and does not disable generic type checking: the variable's type is determined **at compile time**.

Clarity is usually more important than saving a few characters. Choose the style that immediately tells the reader what the collection actually contains at the creation site.

## 7. Type Bounds and Why Diamond Does Not "Widen" Contracts

### 7.1. Bounded generic types

Save `BoundedDiamondDemo.java`:

```java
public class BoundedDiamondDemo {
    static final class Measure<T extends Number> {
        private final T amount;

        Measure(T amount) {
            this.amount = amount;
        }

        double twice() {
            return amount.doubleValue() * 2;
        }
    }

    static final class Pair<K, V> {
        private final K key;
        private final V value;

        Pair(K key, V value) {
            this.key = key;
            this.value = value;
        }

        K key() {
            return key;
        }

        V value() {
            return value;
        }
    }

    public static void main(String[] args) {
        Measure<Integer> measure = new Measure<>(6);
        Pair<String, Integer> pair = new Pair<>("tasks", 3);

        System.out.println(measure.twice());
        System.out.println(pair.key() + ":" + pair.value());
    }
}
```

```bash
javac -encoding UTF-8 BoundedDiamondDemo.java
java BoundedDiamondDemo
```

```text
12.0
tasks:3
```

`Measure<T extends Number>` only accepts type arguments that satisfy the `Number` bound; `new Measure<>(6)` infers a type compatible with `Measure<Integer>`. `Pair<K,V>` has two type parameters, so diamond can infer both simultaneously. Mistyped statements remain compile errors, even though the object creation omits explicit type arguments.

### 7.2. Generic invariance

`Integer` is a subtype of `Number`, but **`List<Integer>` is not a subtype of `List<Number>`**:

```java
java.util.List<Integer> ints = new java.util.ArrayList<>();
// java.util.List<Number> nums = ints; // Invalid.
```

Diamond does not change this invariance rule. The following declarations are valid because the same `Number` type argument is used consistently in the contract:

```java
java.util.List<Number> nums = new java.util.ArrayList<>();
nums.add(10);
nums.add(2.5);
```

If a method only reads numbers without adding elements, it can use `List<? extends Number>`; if the method needs to insert `Integer` values into a caller-provided list, consider `List<? super Integer>`. Those are **wildcard** design rules, independent of diamond; do not use `<>` as a way to bypass these constraints.

### 7.3. `int` is not a type argument

Generic type arguments must be **reference types**. Therefore `List<int>` is invalid; use `List<Integer>`, `List<Long>`, etc., as needed. Auto-boxing/unboxing converts with primitive numbers in many expressions, but collections store wrapper objects and incur the corresponding memory/boxing cost.

## 8. Limitations to Understand in Modern Java

Java generics are primarily based on **type erasure**. Type arguments are checked during compilation, but they do not automatically generate a separate runtime class per type. For example, `new ArrayList<String>()` and `new ArrayList<Integer>()` use the same runtime class `ArrayList`.

Practical consequences:

- You cannot check `value instanceof List<String>` as a runtime check on the type argument; you can check `value instanceof List<?>` and validate elements according to your data contract.
- You cannot write `new T()` directly from just a type parameter `T`; when you need to instantiate objects, pass a factory/constructor or an appropriate type representation.
- You cannot directly create arrays like `new List<String>[10]`; for a dynamic collection of collections, you typically use `List<List<String>>` or another properly checked structure.
- Diamond does not automatically validate JSON, reflection data, or raw values crossing system boundaries. If input is untrusted, you must validate structure and types when decoding.
- The type on the left-hand side should convey enough information for readers to see what the API intends; usually prefer interface declarations, such as `Map<String, Integer> map = new HashMap<>();`, when no implementation-specific features are needed.

There are several syntax limitations to keep in mind:

| Incorrect or easily confused syntax | Reason |
| --- | --- |
| `class Box<> { ... }` | `<>` does not declare a class type parameter. You must name it, e.g., `class Box<T>`. |
| `List<> names = new ArrayList<>();` | The type declaration side must specify the type argument or use another valid syntax; do not put diamond there. |
| `new ArrayList<String><>()` | You cannot write both an explicit type argument and diamond for the same constructor. |
| `List<String> words = new ArrayList<Integer>();` | Conflicting type arguments on both sides; compile error. |
| `Box<String> title = new Box<>(123);` | The constructor argument does not satisfy the required type when `Box(T value)`. |
| `new T()` | A type parameter is not a class constructor that can be invoked directly. |

**Using diamond with anonymous classes:** support was expanded in Java versions after Java 7 (starting in Java 9, subject to type inference conditions). For new code on JDK 17+, there is no need to create an anonymous class just to use diamond; prefer simpler syntax, lambdas when appropriate for functional interfaces, or explicit classes/records when needed. Mentioning this capability does not change the common `new ArrayList<>()` contract.

## 9. Choosing Syntax When Writing APIs and Calling Constructors

| Goal | Recommended syntax | Reason |
| --- | --- | --- |
| A standard collection of strings | `List<String> names = new ArrayList<>();` | Clear contract on the left, concise constructor. |
| Map with `String` keys and `Integer` values | `Map<String, Integer> counts = new HashMap<>();` | Infers both `K` and `V`. |
| A generic wrapper class | `Box<Integer> score = new Box<>(42);` | Clear type argument, non-repetitive constructor. |
| Local variable inferred with `var` | `var names = new ArrayList<String>();` | Avoids accidentally inferring `Object` when `String` is needed. |
| Immutable empty list | `List<String> empty = List.of();` | Modern factory API when no additions are needed; this is **method** generic inference, not diamond. |
| An immutable set of values | `Set<String> modes = Set.of("read", "write");` | No need for `new HashSet<>()` if mutating the set is truly unnecessary. |

**Do not use diamond just because you can:** if you need immutable data, `List.of(...)`/`Set.of(...)` often express intent better and avoid mutable state. If you need a mutable collection, `new ArrayList<>()`, `new HashMap<>()`, and their counterparts remain the appropriate syntax.

## 10. Common Errors and How to Handle Them

### "I wrote `<>` but the compiler doesn't know the type"

Check whether there is a sufficiently clear **target type** or **constructor arguments** at the constructor call site. For example, `var items = new ArrayList<>();` provides no concrete element type, so `Object` is inferred; change it to `List<String> items = new ArrayList<>();` or `var items = new ArrayList<String>();`.

### "I want `List<Number>` but I have `List<Integer>`"

The issue is **invariance**, not a missing diamond. Choose the right contract: if you need to store mixed `Number` instances, instantiate `List<Number>`; if you only read numeric values, accept `List<? extends Number>`; if you need to copy values, transfer elements into a new collection with the target type.

### "I already used diamond, so why did I still get `ClassCastException`?"

Check whether the data entry path uses **raw types**, unchecked casts, reflection, or unsafe external data conversion. Generics cannot replace runtime validation at boundaries. Diamond helps infer types at **compile time** rather than monitoring every element at runtime.

### "How should I write generics in a class that has a static method?"

The type parameter on `class Box<T>` belongs to the **instance/class API** and cannot be used directly from a static context as an unspecified `T`. A static generic method declares its own `<T>`, such as `static <T> Box<T> of(T value)`. When you write `Box.of("hello")`, the compiler infers the **method's** type argument, while `new Box<>(value)` inside uses diamond for the constructor.

### "Should I use raw types because they are shorter than diamond?"

No. `new ArrayList()` can trigger unchecked warnings and weakens type checking. Diamond `new ArrayList<>()` is already concise while retaining generic type inference; use explicit types when the target type needs clarity or when inference does not yield the right result.

## 11. Hands-On Exercises

**Exercise 1 — Reading syntax by the three positions.** Given `class Result<T>` and `Result<String> r = new Result<>("OK");`. Identify `T` as the type parameter, `String` as the type argument, and `<>` as the constructor inference request. Rewrite the constructor call with explicit type arguments and verify equivalence.

**Exercise 2 — Creating a two-type-parameter class.** Write `Pair<K, V>` with fields, constructor, and getters, then create `Pair<String, Long>` using diamond. Demonstrate that the compiler prevents passing a `String` value where a `Long` is expected.

**Exercise 3 — Using interfaces at declaration.** Create `List<String>`, `Set<Integer>`, and `Map<String, Integer>` using diamond. Try adding rightly/wrongly typed elements and note which operations the compiler accepts.

**Exercise 4 — Comparing with `var`.** Run `VarDiamondDemo`, then change it to `var broad = new ArrayList<String>();`. Try adding the number `42` and explain why a compile error now occurs.

**Exercise 5 — Generic method and constructor.** Write `static <T> List<T> singleton(T value)` using `List<T> list = new ArrayList<>();` in the method body. Call it with `String` and `Integer`; identify the inference at the method call and the inference at the constructor.

**Exercise 6 — Type boundaries.** Design a method accepting `List<? extends Number>` to compute the sum of `doubleValue()`. Explain why you can pass `List<Integer>` and `List<Double>`, yet cannot assign a `List<Integer>` directly to `List<Number>`.

## 12. Key Takeaways Checklist

- **At the definition:** `class Box<T>`, `interface Repo<K, V>`, and `static <T> ...` declare **type parameters**.
- **At the use site:** `Box<String>` and `Map<String, Integer>` supply **type arguments**; this is the type contract that must be clear.
- **At object creation:** `new Box<>()` and `new HashMap<>()` use **diamond** so the compiler infers type arguments from context.
- **Diamond is not a raw type:** `new ArrayList<>()` preserves generic checks; `new ArrayList()` invokes a raw constructor and risks unchecked warnings.
- **Do not combine `var` + diamond blindly:** `var xs = new ArrayList<>()` often infers `ArrayList<Object>`; specify the element type when needed.
- **Constraints still apply:** `extends`, invariance, bounded type parameters, and type erasure do not disappear because of diamond.
- **Prefer current APIs:** for mutable collections, use generics + diamond; for immutable data, consider factory methods like `List.of`/`Set.of`.
