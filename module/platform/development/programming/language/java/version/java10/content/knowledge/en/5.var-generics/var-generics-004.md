# `var` with Generic Methods and Object Creation Expressions (Java 10+)

## 1. Core Concept: Two Type Inference Processes

Starting in **Java 10**, a `var` declaration allows the compiler to infer the **static type of a local variable** from its initializer expression. When the right-hand side expression is a **generic method call** or a **generic object creation expression**, **two consecutive type inference steps** can occur:

1. **Type argument inference for the invocation**: Java determines `T`, `K`, `V`, etc. in the generic method or the diamond operator `<>` of a `new` expression, based on the arguments and available type context.
2. **Type inference for the `var` variable**: once the right-hand side has a static type, `var` takes that expression's type as the variable's type.

Example:

```java
var languages = java.util.List.of("Java", "Kotlin");
```

The `List.of` method is a *generic factory method*, which can be understood through a signature like `static <E> List<E> of(E... elements)`. The two string arguments provide the information to infer `E = String`; the expression returns `List<String>`. Then `var` receives the type `List<String>`.

Conversely:

```java
var items = new java.util.ArrayList<>();
```

Here there are no constructor arguments to help infer the element type, and the `var` declaration provides no explicit target type on the left. In this example, Java infers `ArrayList<Object>`, **not** automatically guessing that you intend to add strings later.

Key takeaway: `var` **is not a generic**, is not the `Object` type, does not create dynamic typing, and does not make a variable change its type during use. The type is finalized at compile time.

## 2. Three Concepts to Distinguish

| Concept | Role | Example |
| --- | --- | --- |
| Generic type parameter | Represents an unspecified type in an API declaration | `<T> T first(List<T> values)` |
| Type inference for a generic invocation | Determines `T` at a method call, or type arguments for `<>` in `new` | `first(List.of("A", "B"))` returns `String` |
| Local-variable type inference with `var` | Takes the static type of **the entire initializer expression** | `var firstName = first(List.of("A", "B"));` has type `String` |

In addition, the **static type of an expression** differs from its **runtime implementation class**. For example, a method declared to return `List<String>` may return an instance of an internal class; `var` still infers `List<String>` from the declared return type rather than inspecting the actual implementation class.

### `var` does not provide a "target type" the way an explicit declaration does

Java has a *target typing* mechanism: in certain expressions, the target type required by the usage site can help infer generic types.

```java
java.util.List<String> explicit = java.util.Collections.emptyList();
var inferred = java.util.Collections.emptyList();
```

- With `explicit`, the target type `List<String>` on the left helps the `Collections.emptyList()` call choose `T = String`.
- With `inferred`, `var` on the left **does not yet have a type to serve as a target type** for the call. The method takes no arguments, so there is no information to determine `T`; the result here is `List<Object>`.

**Do not infer backward from subsequent usage lines:** adding values in a later step or assigning the variable elsewhere does not cause `T` of the initial call to be recomputed.

## 3. `var` with Generic Methods

### 3.1. Inferring from method arguments

Consider a custom generic method:

```java
static <T> T first(java.util.List<T> values) {
    return values.get(0);
}
```

Inside a class containing the method above:

```java
var name = first(java.util.List.of("An", "Binh")); // String
var number = first(java.util.List.of(10, 20));      // Integer
```

This is an **illustrative snippet placed inside the same class as the `first` method**, not a standalone program. In the first call, `List.of("An", "Binh")` has type `List<String>`, so `T` of `first` is `String`. In the second call, `T` is `Integer`, because `int` literals are boxed when used in the generic `List<Integer>`. `var` receives the corresponding return type.

Some common standard factory methods:

| Initialization | Static type of `var` variable | Why? |
| --- | --- | --- |
| `var names = List.of("An", "Binh");` | `List<String>` | Arguments are all `String` |
| `var ids = List.of(10, 20);` | `List<Integer>` | `int` numbers are boxed into `Integer` as elements |
| `var single = Optional.of("Java");` | `Optional<String>` | `T` is taken from the string argument |
| `var byName = Map.of("An", 21);` | `Map<String, Integer>` | Infers key and value types |
| `var copy = new ArrayList<>(List.of("A", "B"));` | `ArrayList<String>` | Constructor receives a collection with `String` elements |

The rows in the table are considered **independently**; to compile them, you must import the corresponding classes from `java.util`.

The factory methods `List.of` and `Map.of` create collections that **do not allow structural modification**: calling `add` or `put` will fail at runtime. `var` does not change that behavior. Conversely, `new ArrayList<>(...)` creates a list where elements can be added or removed.

### 3.2. Generic methods without arguments to determine the type

```java
var empty = java.util.Collections.emptyList();         // List<Object>
var typedEmpty = java.util.Collections.<String>emptyList(); // List<String>
```

In the second call, `<String>` is a **type witness**: it explicitly supplies the type argument to the generic method. This is useful when the developer needs `List<String>` specifically, yet the compiler lacks enough context to infer it on its own.

Another option is an **explicit type declaration on the left**:

```java
java.util.List<String> empty = java.util.Collections.emptyList();
```

In that case, `List<String>` provides the target type for the generic call. Choose whichever form expresses intent most clearly; there is no requirement to use `var` for every declaration.

Similarly, calling `List.of()` with no elements is inferred as `List<Object>` when written in `var empty = List.of();`. If `String` is needed, use `List.<String>of()` or `List<String> empty = List.of();`.

**Important note about types:** `List<Object>` and `List<String>` are **not equivalent**. Java generics are *invariant* by default: even though `String` is a subtype of `Object`, `List<String>` is not a subtype of `List<Object>` and vice versa.

### 3.3. Generic calls with arguments whose inferred type may differ from expectations

```java
var words = java.util.List.of("a", "b");  // List<String>
// words = java.util.List.of(1, 2);       // Invalid: List<Integer> cannot be assigned to List<String>
```

For mixed argument types, the inference algorithm can find a common supertype more complex than `Object`. Do not casually assume "having multiple types always becomes `List<Object>`"; when the element type matters, use a type witness or an explicit type declaration, such as `List<Number> numbers = List.of(1, 2.5);`.

## 4. `var` with `new` Expressions and the Diamond Operator `<>`

### 4.1. Specifying type parameters when creating objects

```java
var names = new java.util.ArrayList<String>();
```

The static type of the expression `new ArrayList<String>()` is `ArrayList<String>`; `var` receives that exact type. Therefore:

```java
names.add("Lan"); // Valid
// names.add(10); // Compile error: Integer is not String
```

`var` **does not erase generic information**. Element type checking is still performed at compile time just as with `ArrayList<String> names = new ArrayList<>();`.

### 4.2. Diamond `<>` with and without context

The diamond operator is written as `<>` in an object creation expression, letting the compiler infer generic type arguments:

```java
java.util.List<String> a = new java.util.ArrayList<>();
var b = new java.util.ArrayList<>();
var c = new java.util.ArrayList<String>();
```

- `a`: the explicit declaration `List<String>` supplies the **target type**; the type argument in `new ArrayList<>()` is inferred as `String`. Variable `a` has type `List<String>`.
- `b`: uses `var` and a no-arg constructor; there is no required information about the element type, so the result is `ArrayList<Object>`.
- `c`: the expression `new ArrayList<String>()` explicitly specifies `String`, so `var` infers `ArrayList<String>`.

Do not interpret `var b = new ArrayList<>();` as "Java leaves the type blank and will infer it from subsequent `add` calls". The `ArrayList<Object>` type is already fixed on the declaration line:

```java
var objects = new java.util.ArrayList<>();
objects.add("Java");
objects.add(42);           // Both valid: element type of objects is Object
```

If the list must hold only strings, write `var strings = new ArrayList<String>();` or `List<String> strings = new ArrayList<>();`.

### 4.3. Diamond can still infer from **constructor arguments**

Not every `new SomeType<>()` used with `var` leads to `Object`. A constructor can accept arguments specific enough to infer the generic type:

```java
var copied = new java.util.ArrayList<>(
        java.util.List.of("Java", "Kotlin")
); // ArrayList<String>
```

The constructor `ArrayList(Collection<? extends E>)` receives a collection with `String` elements, so `E` is inferred as `String`. `copied` is `ArrayList<String>`, and strings can be added:

```java
copied.add("Scala");
```

This example contrasts with the no-arg constructor: it is the **type information in the constructor argument** that makes the inference result different.

### 4.4. The inferred type may be an implementation class rather than an interface

```java
var a = new java.util.ArrayList<String>();                 // ArrayList<String>
java.util.List<String> b = new java.util.ArrayList<>();   // List<String>
```

Both create an `ArrayList`, but **the static type of `a` is the concrete class `ArrayList<String>`**, whereas `b` is the `List<String>` interface. When the architecture calls for depending on `List`, the explicit declaration `List<String>` expresses the design contract more clearly.

## 5. Advanced Case: Generic Class and Generic Constructor Are Not the Same

A generic class has its own type parameters, such as `Box<T>`. Its ordinary constructor can use `T` in its parameters:

```java
static final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

When declared **inside the enclosing class**:

```java
var box = new Box<>("hello"); // Box<String>
var text = box.get();         // String
```

The argument `"hello"` has type `String` and the constructor accepts `T`, so diamond infers `T = String`. This is inferring the **class type parameter** via the constructor argument.

However, a constructor can also **declare its own generic type parameter**, independent of the class's type parameter. Illustrative example:

```java
static final class Token<T> {
    <U> Token(U sample) {
        // U is the constructor's own type parameter.
    }
}

var token = new Token<>("Java"); // Token<Object>, not Token<String>
```

In the `Token<T>` situation above, the string argument lets the constructor infer `U = String`; **it does not constrain the class type parameter `T`**, so `T` has no specific information and is inferred as `Object`. If `Token<String>` is needed, use `new Token<String>("Java")` or declare `Token<String> token = new Token<>("Java");`. This is an **illustrative code snippet** placed inside a method of the enclosing class that defines `Token`, not a standalone program.

This rule helps avoid confusion: generics of a **method or constructor** and generics of a **class** can be distinct parameters; `var` only receives the type of the resulting `new` expression.

## 6. Common Errors and Fixes

### Error 1: Expecting `var` to guess the element type from subsequent `add` operations

```java
var list = new java.util.ArrayList<>(); // ArrayList<Object>
list.add("A"); // Does not convert list to ArrayList<String>
```

**Fix:** provide the type directly in the initializer expression, such as `new ArrayList<String>()`, or declare `List<String> list = new ArrayList<>();`.

### Error 2: Confusing a no-arg generic method with one that yields `String`

```java
var items = java.util.Collections.emptyList(); // List<Object>
// java.util.List<String> strings = items;      // Error: List<Object> cannot be assigned to List<String>
```

**Fix:** `var items = Collections.<String>emptyList();` or `List<String> items = Collections.emptyList();`. Both approaches let Java capture the string-element intent.

### Error 3: Forgetting that `var`'s type is the type of the **expression**, not the desired type

```java
java.util.List<String> source = new java.util.ArrayList<>();
var result = source; // List<String>, not ArrayList<String>
```

**Explanation:** the variable `source` has declared type `List<String>`, so the expression `source` also has static type `List<String>`. Even though the object was constructed as an `ArrayList`, `var` does not automatically turn the result into the implementation class type.

### Error 4: Using a primitive type where generics only accept reference types

```java
// var invalid = new java.util.ArrayList<int>(); // Invalid: generics cannot use int as a type argument
var valid = new java.util.ArrayList<Integer>();
valid.add(1); // Autoboxing int -> Integer
```

`List.of(1, 2)` has element type `Integer`, not `int`, because type arguments in generics must be reference types.

### Error 5: Confusing diamond `<>` with a raw type

```java
var safeGeneric = new java.util.ArrayList<String>();
var inferredGeneric = new java.util.ArrayList<>(); // ArrayList<Object>, still a parameterized type
// var raw = new java.util.ArrayList();             // Raw type, avoid
```

`ArrayList<Object>` is a generic type with a concrete type argument; raw `ArrayList` drops type information and can produce unchecked warnings. When generics are needed, use an appropriate parameterized type rather than a raw one.

### Error 6: Assigning a lambda or method reference directly to `var`

```java
// var mapper = s -> s.trim();   // Invalid: lambda lacks a target type
// var parse = Integer::parseInt; // Invalid: method reference lacks a target type
```

**Fix with an explicit functional interface:**

```java
java.util.function.Function<String, String> mapper = String::trim;
java.util.function.Function<String, Integer> parse = Integer::parseInt;
```

Lambdas and method references require a functional interface type context; do not confuse this mechanism with generic methods like `List.of("A")` that can infer a result type on their own.

## 7. Complete Program, Runnable on Java 17+

Save the code below into **`VarGenericsDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;

public class VarGenericsDemo {

    static class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    static <T> T first(List<T> items) {
        return items.get(0);
    }

    public static void main(String[] args) {
        // Generic factory method with arguments: infers String.
        var languages = List.of("Java", "Kotlin"); // List<String>
        var firstLanguage = first(languages);     // String
        var number = first(List.of(10, 20));      // Integer

        // Diamond infers generic parameter from constructor argument.
        var box = new Box<>("hello");             // Box<String>
        var mutable = new ArrayList<>(languages); // ArrayList<String>
        mutable.add("Scala");

        // No element type info in no-arg constructor.
        var objects = new ArrayList<>();          // ArrayList<Object>
        objects.add("Java");
        objects.add(42);

        // No-arg generic factory method: distinguished by type witness.
        var inferredEmpty = Collections.emptyList();         // List<Object>
        var typedEmpty = Collections.<String>emptyList();     // List<String>

        var entries = Map.of("one", 1);          // Map<String, Integer>

        System.out.println("firstLanguage=" + firstLanguage);
        System.out.println("firstNumber=" + number);
        System.out.println("box=" + box.get());
        System.out.println("mutable=" + mutable);
        System.out.println("objects=" + objects);
        System.out.println("empty=" + inferredEmpty.size());
        System.out.println("typedEmpty=" + typedEmpty.size());
        System.out.println("mapOne=" + entries.get("one"));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 VarGenericsDemo.java
java VarGenericsDemo
```

Exact output:

```text
firstLanguage=Java
firstNumber=10
box=hello
mutable=[Java, Kotlin, Scala]
objects=[Java, 42]
empty=0
typedEmpty=0
mapOne=1
```

**Output interpretation:**

1. `first(languages)` returns `String` because `languages` is `List<String>`; similarly `first(List.of(10,20))` returns `Integer`.
2. `new Box<>("hello")` infers `Box<String>`; `box.get()` returns a string. `new ArrayList<>(languages)` infers `ArrayList<String>` via the collection argument.
3. `new ArrayList<>()` has no element info so it infers `ArrayList<Object>`. This list can hold both strings and `Integer`; that **does not prove `var` is dynamic**.
4. Both `Collections.emptyList()` calls have no elements so both have size 0, yet their static types differ: `List<Object>` and `List<String>` due to the type witness.
5. `Map.of("one", 1)` infers `Map<String, Integer>`; looking up key `"one"` yields `1`.

The example only uses features/APIs still supported in Java 17 and later; no preview flags are required.

## 8. Choosing Between `var` and Explicit Types in Real Code

**Use `var` when the expression clearly shows the type and intent:**

```java
var names = List.of("An", "Binh"); // List<String>
var queue = new ArrayList<String>(); // ArrayList<String>
var copy = new ArrayList<>(names);  // ArrayList<String>
```

Inside a block that imports `java.util.List` and `java.util.ArrayList`, these lines are valid declarations and read quite naturally.

**Choose an explicit type when you need to communicate an interface contract or avoid unintentional `Object` inference:**

```java
List<String> names = new ArrayList<>();
List<String> empty = Collections.emptyList();
```

If you want both to keep `var` and to specify the type argument explicitly, use `new ArrayList<String>()` or a type witness such as `Collections.<String>emptyList()`.

Review with three questions:

1. **What is the static type of the entire initializer expression?** A method's declared return type can differ from the actual instantiated class.
2. **Do generic arguments already have enough information to be inferred?** Empty constructors and no-arg generic factories may yield `Object`.
3. **Does the inferred type express the right API/design contract?** If the `List<String>` interface is needed, an explicit declaration may be clearer than the concrete class type `ArrayList<String>`.

## 9. Self-Check Questions

**Question 1.** What type does `var a = List.of("A", "B");` produce? What type does `var b = List.of();` produce when standing alone?

**Answer:** `a` is `List<String>`; `b` is `List<Object>` because there are neither arguments nor a concrete target type.

**Question 2.** How do the two declarations `var a = new ArrayList<>();` and `var b = new ArrayList<>(List.of("x"));` differ?

**Answer:** `a` is `ArrayList<Object>`; `b` is `ArrayList<String>` because the constructor receives a collection with `String` elements.

**Question 3.** Can `var empty = Collections.emptyList();` be used directly where `List<String>` is required?

**Answer:** No, because `empty` is inferred as `List<Object>`; Java generics are invariant. You need to declare `List<String> empty = Collections.emptyList();` or `var empty = Collections.<String>emptyList();`.

**Question 4.** Why can `var box = new Box<>("hello");` be `Box<String>`?

**Answer:** When `Box<T>` has constructor `Box(T value)`, the argument `"hello"` provides the information to determine `T = String`.

**Question 5.** Is `var mapper = String::trim;` valid?

**Answer:** No. A method reference needs a functional interface as its target type. Declare `Function<String, String> mapper = String::trim;`.

## 10. Takeaways

- **Type inference for generic methods/constructors occurs when typing the right-hand expression**; `var` then receives that expression's type.
- `var` **does not supply an explicit target type** like `List<String> x = ...`; with no-arg factories or under-constrained diamonds, a generic parameter may be inferred as `Object`.
- Generic methods with arguments normally infer type parameters from those arguments (`List.of("A")` → `List<String>`); a type witness like `Collections.<String>emptyList()` makes intent explicit when information is missing.
- `new ArrayList<String>()` with `var` yields `ArrayList<String>`. No-arg `new ArrayList<>()` yields `ArrayList<Object>`, whereas `new ArrayList<>(List.of("A"))` can yield `ArrayList<String>`.
- Avoid raw types and write explicit types when an interface contract is needed; `var` does not disable compile-time generic checking.

## Official References

- OpenJDK JEP 286 — Local-Variable Type Inference (Java 10): https://openjdk.org/jeps/286
- OpenJDK Project Amber — Local Variable Type Inference FAQ: https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md
- Dev.java — Type Inference with Generics: https://dev.java/learn/generics/type-inference/
- Dev.java — Using the Var Type Identifier: https://dev.java/learn/language-basics/using-var/
- Java Language Specification (Java SE 25), §15.9 — Class Instance Creation Expressions; §15.12 — Method Invocation Expressions; §18 — Type Inference: https://docs.oracle.com/javase/specs/jls/se25/html/index.html
