# Initializer Expressions Are Processed Without Left-Hand Target Type Context in `var`

> **Scope:** This is a core rule of local-variable type inference (`var`), introduced in Java 10 and still in effect on modern JDKs. The lesson uses knowledge applicable to current Java code and does not require installing JDK 10 or relying on removed legacy features.

## 1. Objectives and Core Rule

After this lesson, you can explain and predict the type chosen by the compiler when declaring `var`, especially with generic methods, the diamond operator `<>`, lambdas, method references, arrays, and conditional expressions.

**Rule:** In a declaration like `var x = initializer;`, the compiler determines the type of the `initializer` expression by treating it as a **standalone expression**, without receiving a **target type** from the variable declaration side. Then, the compiler uses the inferred type to establish the **static type** of `x`. This rule is defined in the Java Language Specification (JLS), §14.4.1, and the design of OpenJDK JEP 286.

Compare two declarations:

```java
List<String> names = java.util.Collections.emptyList();
var names2 = java.util.Collections.emptyList();
```

Both lines call the same generic method `Collections.emptyList()`, yet have **different type contexts**:

- On the first line, `List<String>` on the left supplies a target type for the invocation, so the type parameter `T` of `emptyList()` is inferred as `String`; the variable has type `List<String>`.
- On the second line, `var` supplies no left-hand target type. The invocation has no input arguments from which to infer `T`, so the compiler picks `Object` according to the type parameter's bound; the variable has type `List<Object>`.
- Both lists are empty. The difference shows up in **compile-time type checking**, not in what gets printed at runtime.

Do not interpret "no target type" as meaning **every sub-expression loses type context**. A method call, cast, or typed parameter can still supply a target type for a **sub-expression**; see the `stream.map(String::length)` example in Section 5.

## 2. Distinguishing Target Typing from the Variable's Inferred Type

### 2.1. Explicit Declaration: Left-Hand Side Aids Generic Inference

```java
java.util.List<String> a = new java.util.ArrayList<>();
java.util.List<Integer> b = java.util.Collections.emptyList();
```

For `a`, `List<String>` on the left guides diamond operator type-argument inference to `String`. For `b`, the left-hand side guides type-parameter inference for generic method `emptyList()` to `Integer`.

### 2.2. `var` Declaration: Left-Hand Side Supplies No Target Type

```java
var a = new java.util.ArrayList<>();         // ArrayList<Object>
var b = java.util.Collections.emptyList();    // List<Object>
```

`var` does not "look ahead" at statements using the variable later to guess the element type. For example, adding a string to `a` after declaration **does not turn** `a` into `ArrayList<String>`. It remains `ArrayList<Object>` and can accept both `String` and `Integer`.

```java
var items = new java.util.ArrayList<>();
items.add("Java");
items.add(10);   // Valid: both String and Integer are Object.
```

In real projects, intentionally specify element types instead of letting the compiler pick `Object` unexpectedly.

### 2.3. Supplying Additional Type Information in the Right Place

Three common approaches:

```java
// Approach A: explicitly specify the element type in the constructor.
var stringsA = new java.util.ArrayList<String>();

// Approach B: pass a typed argument to the constructor.
var stringsB = new java.util.ArrayList<>(java.util.List.of("A", "B"));

// Approach C: use an explicit declaration when target typing is needed.
java.util.List<String> stringsC = new java.util.ArrayList<>();
```

- `stringsA` and `stringsB` have static type `ArrayList<String>`, because the compiler knows `String` from the **right-hand side**.
- `stringsC` has declared type `List<String>`. This is also useful when you want code to depend only on the `List` interface rather than the implementation class.
- For generic methods with no information from arguments, you can specify a type witness: `var words = Collections.<String>emptyList();` infers `List<String>`.

**Note:** `var` does not mean "the left-hand type becomes the most appropriate interface". For example, `var list = new ArrayList<String>();` has static type `ArrayList<String>`, whereas `List<String> list = new ArrayList<>();` has static type `List<String>`. Choose an explicit type declaration when you want to maintain a stable abstraction.

## 3. Complete Practice on Modern JDKs

Use JDK 21 or JDK 25 **if your installed distribution is still supported with patch updates by the vendor**. The illustrated APIs and syntax run on Java 10 and later; there is no need to revert to end-of-life JDK 10.

Check the compiler and VM:

```bash
javac -version
java -version
```

Create a file `VarInitializerContext.java` with the entire content below:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

public class VarInitializerContext {
    public static void main(String[] args) {
        // var supplies no target type for the new expression.
        var mixed = new ArrayList<>(); // ArrayList<Object>
        mixed.add("Java");
        mixed.add(10);
        System.out.println("Diamond without target: " + mixed);

        // Explicit type on the left and type inferable from constructor arguments.
        List<String> fromLeft = new ArrayList<>();
        fromLeft.add("Lan");
        var fromArgument = new ArrayList<>(List.of("A", "B"));
        fromArgument.add("C");
        System.out.println("Explicit left type: " + fromLeft);
        System.out.println("Argument types: " + fromArgument);

        // Generic invocation receives no target from var.
        var unknown = Collections.emptyList();           // List<Object>
        List<String> fromTarget = Collections.emptyList();
        var fromWitness = Collections.<String>emptyList();
        List<Object> objectProof = unknown; // Static type check.
        System.out.println("Empty sizes: " + objectProof.size()
                + "/" + fromTarget.size() + "/" + fromWitness.size());

        // Lambda/method reference requires an explicit target type.
        Function<String, Integer> direct = String::length;
        var castTarget = (Function<String, Integer>) String::length;
        System.out.println("Method reference: "
                + direct.apply("Java") + "/" + castTarget.apply("Hi"));

        // Method reference inside map() gets its target type from map.
        var lengths = List.of("A", "BBB").stream()
                .map(String::length)
                .collect(Collectors.toList());
        System.out.println("Nested target: " + lengths);

        // Array must have a complete array creation expression on the right-hand side.
        var letters = new String[] {"A", "B"};
        System.out.println("Array length: " + letters.length);

        // Numeric conditional determines its own type via numeric promotion.
        var number = true ? 1 : 2L; // long
        long asLong = number;
        System.out.println("Conditional: " + asLong);

        // Standalone null lacks sufficient type; cast supplies type String.
        var nullable = (String) null;
        System.out.println("Typed null: " + (nullable == null));
    }
}
```

Compile and run from the directory containing the file:

```bash
javac VarInitializerContext.java
java VarInitializerContext
```

### Exact Output

```text
Diamond without target: [Java, 10]
Explicit left type: [Lan]
Argument types: [A, B, C]
Empty sizes: 0/0/0
Method reference: 4/2
Nested target: [1, 3]
Array length: 2
Conditional: 1
Typed null: true
```

### Explanation by Group

1. **Diamond without target:** `new ArrayList<>()` has no arguments to help infer `E`, and receives no target from `var`, so `E` is inferred as `Object`. Thus both `mixed.add("Java")` and `mixed.add(10)` compile.
2. **Explicit type declaration:** `List<String> fromLeft` supplies target `String` for the diamond operator. For `fromArgument`, `List.of("A", "B")` already carries `String` information, so the constructor infers `ArrayList<String>` even with `var`.
3. **Generic method:** `unknown` has type `List<Object>`. The line `List<Object> objectProof = unknown;` demonstrates the compile-time type-check result. `fromTarget` and `fromWitness` are `List<String>` because they have a target type or type witness. All lists having `size() == 0` does not reveal generic types at runtime.
4. **Method reference:** `String::length` has no standalone type; `Function<String,Integer>` on the left or the cast provides the corresponding functional interface. Calls with `"Java"` and `"Hi"` return `4` and `2`.
5. **Sub-expression:** `map(String::length)` is valid even though the final result is assigned to `var lengths`. The method reference's target type is established by **`map`'s parameter**; the output type `List<Integer>` is inferred from the Stream pipeline.
6. **Array and null:** `new String[]{...}` is an array creation expression of type `String[]`. `(String) null` has type `String`, so `var nullable` is valid even though its actual value is `null`.
7. **Conditional:** The `?:` operator with `int` and `long` branches uses numeric promotion to produce `long`. `var number` receives that type; there is no backward type inference from subsequent statements.

## 4. Expressions Without Their Own Target Type: Compile Errors

The following snippets are **intentionally invalid, for analysis only**. Do not add them to the `VarInitializerContext.java` program above.

### 4.1. Lambda Expressions

```java
var converter = text -> text.length(); // ERROR: lambda needs a target functional interface.
var supplier = () -> "hello";          // ERROR: unknown whether Supplier, Callable, ...
```

Even though the lambda body returns a `String` or `int`, the compiler still needs to know the **functional interface** whose abstract method matches that signature. Fix with a typed declaration or cast:

```java
java.util.function.Function<String, Integer> converter = text -> text.length();
var converter2 = (java.util.function.Function<String, Integer>)
        (text -> text.length());
```

The lambda inside the **cast** gets target type `Function<String,Integer>`. Local variable `converter2` is inferred from **the type of the entire cast expression**. This is valid because `var` is not asked to directly provide a target type to the lambda.

### 4.2. Method References

```java
var lengthFn = String::length; // ERROR: method reference needs a target functional interface.
```

Fix with:

```java
java.util.function.Function<String, Integer> lengthFn = String::length;
var lengthFn2 = (java.util.function.Function<String, Integer>) String::length;
```

The expression `String::length` by itself does not decide whether it should become `Function<String,Integer>`, `ToIntFunction<String>`, or another functional interface. The compiler needs a target type to check signature and compatibility rules.

### 4.3. Shorthand Array Initializer

```java
var letters = {"A", "B"}; // ERROR: {...} form needs an array type from context.
```

Fix in one of two ways:

```java
String[] letters = {"A", "B"};           // Explicit array type on the left-hand side.
var letters2 = new String[] {"A", "B"};  // Right-hand side is a typed array creation expression.
```

Do not confuse array type `String[]` with generic collections; here the difference stems from Java's grammar and initializer-processing rules.

### 4.4. `null` Carries No Concrete Type

```java
var value = null; // ERROR: initializer has null type; cannot infer variable type.
```

Fix with an explicit declaration or intentional cast:

```java
String value = null;
var value2 = (String) null; // Valid, but should have a real reason.
```

Do not cast merely to satisfy syntax when the data type has not been decided. In code design, keep explicit type declarations or initialize with semantically clear values.

### 4.5. `var` Also Does Not Rely on Future Usage Statements

```java
var values = new java.util.ArrayList<>(); // ArrayList<Object>
values.add("A");                          // Does not change the type to ArrayList<String>.
java.util.List<String> strings = values;  // ERROR: List<Object> cannot be assigned to List<String>.
```

Generic type arguments are *invariant* in Java: `List<Object>` is not a subtype of `List<String>`. Fix right at the first declaration using `new ArrayList<String>()` or `List<String> values = new ArrayList<>()`, depending on the use case.

## 5. Key Subtlety: The Right-Hand Side Is Standalone, Yet Sub-Expressions Still Have Targets

There is sometimes a misconception that "once `var` is used, there cannot be lambdas/method references or generic inference inside the initializer". That interpretation is overly broad.

Separate the **outermost expression** from **sub-expression contexts**:

```java
var lengths = java.util.List.of("Hi", "Java")
        .stream()
        .map(String::length)
        .collect(java.util.stream.Collectors.toList());
```

- The outermost level is the `collect(...)` call; the entire initializer is treated as standalone because the left-hand side is `var`.
- Inside, `Stream.map` requires a parameter of type `Function<? super String,? extends R>`. `map`'s signature supplies the context for the compiler to infer and verify `String::length`.
- `Stream<String>` and the method reference provide information to infer `R=Integer`; the collector call yields `List<Integer>`.
- The variable `lengths` is inferred as `List<Integer>`. There is no need to write `List<Integer>` on the left just for `map` to work.

Similarly, a lambda inside a call expecting `Predicate<String>` or `Function<String,Integer>` can be valid if the compiler knows that method's parameter type. **The missing-target-type rule applies to the overall initializer expression of `var`**, without erasing inference contexts arising inside that expression itself.

A clearer example:

```java
var message = java.util.Optional.of("abc")
        .map(s -> s.toUpperCase())
        .orElse("DEFAULT"); // String, because Optional.map provides a target type for the lambda.
```

`message` is inferred as `String`. The lambda `s -> s.toUpperCase()` receives its target type from the `map` method; `var` is not the source of that target type.

## 6. Quick Decision Table

| Initializer expression | Static type / result | Reason |
| --- | --- | --- |
| `var n = 10;` | `int` | Literal type is independently determined. |
| `var title = "Java";` | `String` | String literal has type `String`. |
| `var list = new ArrayList<>();` | `ArrayList<Object>` | Diamond receives no target from `var`; no arguments constrain `E`. |
| `List<String> list = new ArrayList<>();` | `List<String>` | Left-hand side explicitly declares element type. |
| `var list = new ArrayList<>(List.of("A"));` | `ArrayList<String>` | Constructor argument supplies `String` info. |
| `var empty = Collections.emptyList();` | `List<Object>` | Generic method has no arguments or target to determine `T`. |
| `var empty = Collections.<String>emptyList();` | `List<String>` | Type witness `<String>` supplies `T`. |
| `var f = s -> s.length();` | **Error** | Lambda lacks a target functional interface. |
| `var f = String::length;` | **Error** | Method reference lacks a target functional interface. |
| `var f = (Function<String,Integer>) String::length;` | `Function<String,Integer>` | Cast supplies the target type. |
| `var array = {"A", "B"};` | **Error** | Shorthand array initializer lacks an array type. |
| `var array = new String[]{"A","B"};` | `String[]` | Array creation expression has an explicit type. |
| `var nothing = null;` | **Error** | The `null` type cannot be used as a variable type. |
| `var maybe = (String) null;` | `String` | Cast supplies a type for the whole expression. |
| `var x = true ? 1 : 2L;` | `long` | Numeric conditional determines its own type via numeric promotion. |

Rows marked **Error** are intentionally invalid examples; do not combine them into a runnable Java file.

## 7. Common Traps When Refactoring from Explicit Types to `var`

### Trap A — Refactoring Silently Changes Generic Types

**Before:**

```java
java.util.List<String> tags = new java.util.ArrayList<>();
tags.add("java");
```

**After directly replacing `List<String>` with `var`:**

```java
var tags = new java.util.ArrayList<>();
tags.add("java");
```

The second snippet compiles, yet the variable has type `ArrayList<Object>`, losing the `List<String>` contract. Consequences can include lost compile-time type checking or errors when passing the data to an API expecting `List<String>`. The minimal fix is `var tags = new ArrayList<String>();`; if you want to restrict the variable to the `List` interface, keep the explicit type declaration.

### Trap B — Runtime Does Not Reveal Generic Type Arguments

`ArrayList<Object>` and `ArrayList<String>` often look identical when debugging or calling `getClass()`, because generic type arguments are not stored in a way directly retrievable from an instance at runtime (type erasure). Do not use `getClass().getSimpleName()` to "prove" the element type of a generic list; read the static type in the IDE or test with a compiler-checked assignment.

### Trap C — Confusing `var` with Dynamic Typing

`var name = "A";` creates a variable of static type `String`. `name = 123;` **does not compile**. Lacking a left-hand target type **only affects the initial type-selection phase**; it does not allow the variable's type to change later.

### Trap D — Missing Type Information in Generic Factories

`var empty = Collections.emptyList();` often fails to convey business intent if `List<Customer>` or `List<Order>` is needed later. Write `Collections.<Customer>emptyList()` or `List<Customer> empty = Collections.emptyList();` when the element type matters. In this example, `Customer` and `Order` are illustrative class names, not built-in JDK classes.

### Trap E — Overusing Casts on Lambdas

Casting to `Function<...>` is a good way to demonstrate target typing, but long casts can hurt readability. In real code, an explicit declaration like `Function<String,Integer> length = String::length;` is usually shorter and clearer.

## 8. Self-Practice Exercises with Answers

**Exercise 1 — Predict Types:** Given the following declarations, write the static types of `a`, `b`, and `c`:

```java
var a = new java.util.ArrayList<>();
var b = new java.util.ArrayList<>(java.util.List.of(2, 4));
var c = java.util.Collections.<String>emptyList();
```

**Answer:** `a` is `ArrayList<Object>`, `b` is `ArrayList<Integer>`, and `c` is `List<String>`. Trying `b.add("x")` will be rejected by the compiler, whereas `a.add("x")` has no type error.

**Exercise 2 — Fix Three Missing-Target Errors:** Which lines fail to compile?

```java
var supplier = () -> 5;
var chars = {'x', 'y'};
var ref = String::length;
```

**Answer:** All three fail to compile. Fix them as follows:

```java
java.util.function.Supplier<Integer> supplier = () -> 5;
var chars = new char[] {'x', 'y'};
java.util.function.Function<String, Integer> ref = String::length;
```

**Exercise 3 — Generic Methods With and Without Targets:** Explain why the following line is invalid:

```java
var data = java.util.Collections.emptyList();
java.util.List<String> strings = data; // Error: List<Object> cannot be assigned to List<String>.
```

**Answer:** `data` already has type `List<Object>` right after its declaration. Fix it to `List<String> data = Collections.emptyList();` or `var data = Collections.<String>emptyList();`.

**Exercise 4 — Target Inside an Expression:** Explain why the following compiles despite having a lambda and `var`:

```java
var values = java.util.List.of("a", "bb").stream()
        .map(s -> s.length())
        .collect(java.util.stream.Collectors.toList());
System.out.println(values); // [1, 2]
```

**Answer:** `map` supplies the `Function` context for the lambda. The `List<Integer>` result of `collect` is used to infer the type of `values`. This is a method call containing a lambda in its argument, not a lambda directly serving as `var`'s initializer.

**Exercise 5 — Safe Refactoring:** Replace `List<String> ids = new ArrayList<>();` with a `var` declaration while keeping `String` as the type argument. Two valid answers are `var ids = new ArrayList<String>();` and `var ids = new ArrayList<>(List.<String>of());`. Explain which part of the right-hand side lets the compiler know `String`.

### Self-Check Checklist

- [ ] Distinguish **target type from the left-hand side** from the static type inferred for a `var` variable.
- [ ] Correctly predict `ArrayList<Object>` for `var x = new ArrayList<>()` and `List<Object>` for `var x = Collections.emptyList()`.
- [ ] Explain why lambdas, method references, or shorthand array initializers cannot directly serve as `var` initializers.
- [ ] Fix errors using explicit type declarations, type witnesses, typed arguments, or appropriate casts.
- [ ] Recognize that a sub-expression still receives a target type from method signatures like `Stream.map(...)`.
- [ ] Run `VarInitializerContext.java` and match all nine output lines accurately.
- [ ] When refactoring, double-check generic types; do not assume the compiler infers types from statements using the variable after declaration.

## 9. Applying in Projects

Use `var` when the initializer makes the actual type obvious (e.g., `var request = new HttpRequest(...)` in a project with a suitable class, or `var names = List.of("A", "B")`). Keep explicit declarations or add type arguments when a generic result cannot determine the element type from the right-hand side. Be especially careful with `new ArrayList<>()`, `Collections.emptyList()`, `Optional.empty()`, and zero-argument generic factories: without a target type or type witness, they can infer `Object`.

You do not need to rely on outdated behavior to understand this rule. It is part of the modern Java Language Specification and is enforced by compilers of supported JDKs.

## Official References

- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): principle of initializers without a target type and limitations on poly expressions.
- [Java Language Specification — §14.4 Local Variable Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.4): `var` initializer expressions are processed as standalone expressions.
- [OpenJDK FAQ — Local Variable Type Inference](https://cr.openjdk.org/~briangoetz/jep-286/lvti-faq.html): explains diamond, array initializers, and type inference.
- [dev.java — Type Inference](https://dev.java/learn/language/fp/generics/type-inference/): target typing for generics and lambdas in method invocations.
