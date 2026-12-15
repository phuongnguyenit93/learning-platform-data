# Java 10 — Lambdas and Method References Without a Target Type with `var`

## Lesson Objectives

After this lesson, you can:

- Explain why `var action = x -> x + 1;` and `var action = String::trim;` **do not compile**, even though lambdas and method references are valid Java syntax.
- Recognize the **target type** in assignments, method calls, `return` statements, and casts, and select an appropriate functional interface accordingly.
- Use `var` properly with results that **already have a static type**, such as return values from factories or methods taking a lambda as an argument.
- Distinguish `var` for local variables (Java 10) from `var` written in lambda parameter lists (Java 11), avoiding the misconception that the latter removed the target-type requirement.
- Read compilation errors and fix code without resorting to `Object` or arbitrary casts.

**Scope:** official Java language rules still apply in modern JDKs, along with the `java.util.function` library. Lambdas and method references were introduced in Java 8; **their interaction with `var` is essential to understand when learning Java 10**.

## 1. Three Key Concepts

### 1.1. Functional Interfaces and Single Abstract Method (SAM) Signatures

Lambdas and method references are assigned to a **functional interface**: an interface with exactly one abstract method under Java's rules. Methods corresponding to `Object` methods do not increase the count of abstract methods to implement. The `@FunctionalInterface` annotation helps the compiler verify design intent, though it is not required for an interface to qualify.

Commonly used types:

| Functional interface | Abstract method | Example purpose |
|---|---|---|
| `Function<T, R>` | `R apply(T value)` | Transform `String` into `Integer` |
| `UnaryOperator<T>` | `T apply(T value)` | Transform a value while keeping the same type |
| `Predicate<T>` | `boolean test(T value)` | Check a condition |
| `Consumer<T>` | `void accept(T value)` | Process a value without returning a result |
| `Supplier<T>` | `T get()` | Create/provide a value with no arguments |
| `Runnable` | `void run()` | Execute a task with no arguments |
| `IntUnaryOperator` | `int applyAsInt(int value)` | Transform an `int` without boxing |

For example, the declaration `Function<String, Integer> length = s -> s.length();` tells the compiler that the input `s` has type `String` and the result must be compatible with `Integer` (the `int` from `length()` is boxed). The target type governs how the lambda is type-checked.

### 1.2. Lambdas and Method References Are *Poly Expressions*

Both expressions are classified in the Java language as **poly expressions**: to determine whether they are valid and what type they correspond to, the compiler requires a context that supplies a **target type**.

```java
Function<String, String> clean = text -> text.trim();
Function<String, String> cleanAgain = String::trim;
```

These are **two illustrative snippets**, requiring `import java.util.function.Function;` and placement in a valid declaration scope. In both:

1. The left-hand side supplies `Function<String, String>`.
2. The abstract method is `String apply(String)`.
3. The lambda `text -> text.trim()` is checked with `text` having type `String`.
4. `String::trim` is mapped to an operation taking a `String` and invoking `trim()` on that object.

**By itself, `text -> text.trim()` does not have a standalone "generic lambda type" for the compiler to name.** Likewise, `String::trim` is syntax describing how to invoke a method; it does not turn into `Function<String, String>` without a suitable target.

### 1.3. `var` Needs an Inferable Type from the Initializer

Java 10's `var` is compile-time **local-variable type inference** (JEP 286). Given `var value = expression;`, the compiler takes the type from the initializer expression and assigns that static type to the variable. It does not arbitrarily pick a matching functional interface for a lambda, nor does it use assignments on later lines to retroactively guess the type.

```java
var count = 5;                             // int
var title = "Java";                        // String
var numbers = java.util.List.of(1, 2, 3); // List<Integer>
```

These initializers supply an inferable type on their own. By contrast, a lambda or method reference **placed directly on the right-hand side of `var`** lacks the context needed for a target type.

## 2. Core Errors: Lambdas/Method References Without a Target Type

The snippets below are **intentional compile-error examples; do not combine them into a runnable program**:

```java
// Error: the compiler cannot infer a functional interface for the lambda.
var doubleValue = n -> n * 2;

// Error: explicitly writing the parameter type still does not determine the target interface.
var clean = (String s) -> s.trim();

// Error: a method reference needs a target functional interface.
var trim = String::trim;

// Error: adding var to a lambda PARAMETER does not create a target type for the whole lambda.
var cleanAgain = (var s) -> s.trim();

// Error: Object is not a functional interface.
Object any = String::trim;
```

Common `javac`/JShell messages convey the equivalent meaning:

```text
cannot infer type for local variable ...
  (lambda expression needs an explicit target-type)

cannot infer type for local variable ...
  (method reference needs an explicit target-type)
```

Exact wording, line numbers, and caret positions of diagnostics may vary across JDKs/IDEs; **the violated rule is the absence of a target functional interface type**.

Why is `(String s) -> s.trim()` still invalid with `var`? Even though the input is clearly `String` and the lambda body returns `String`, multiple functional interfaces could still match—such as `Function<String, String>`, `UnaryOperator<String>`, or a custom interface. The compiler will not choose on the author's behalf.

Adding parentheses like `var fn = (String::trim);` or placing a lambda into an assignment to `Object` does not produce a valid target type. To use a lambda or method reference, **provide a functional interface in a context supported by Java**.

## 3. Sources of Target Types: Valid Contexts

| Context | Valid example | Where does the target type come from? |
|---|---|---|
| Explicit variable declaration | `UnaryOperator<String> op = String::trim;` | The variable's type `UnaryOperator<String>` |
| Assignment to a declared variable | `op = s -> s.strip();` | Existing type of `op`; assuming `op` is `UnaryOperator<String>` |
| Method argument | `applyText(" Hi ", String::trim);` | Type of the function-accepting parameter of `applyText` |
| Return from a method | `return String::trim;` | Declared return type is a functional interface |
| Explicit cast | `(UnaryOperator<String>) String::trim` | Target type inside the cast |
| Conditional operator with context | `UnaryOperator<String> op = flag ? String::trim : String::toUpperCase;` | Left-hand variable type propagated into the branches |
| Expression passed through a function | `var result = applyText(" Hi ", String::trim);` | Lambda/ref gets its type from the method parameter; `var` gets the **return type** |

Patterns referencing `op`, `flag`, or `applyText` are illustrative fragments that must be declared appropriately in a full program.

Note the last row: **`var` can stand on the left-hand side of a call containing a lambda** because the call itself has a clear return type. What is invalid is using a bare lambda/method reference as a direct initializer with no target.

## 4. How to Fix Errors and Choose Appropriately

### Approach 1 — Declare the Functional Interface Explicitly (Usually Clearer)

```java
IntUnaryOperator doubleValue = n -> n * 2;
UnaryOperator<String> clean = String::trim;
Predicate<String> nonBlank = s -> !s.isBlank();
Supplier<StringBuilder> create = StringBuilder::new;
```

Requires importing `java.util.function.IntUnaryOperator`, `UnaryOperator`, `Predicate`, and `Supplier`; these lines belong inside a method/block. `String.isBlank()` appeared in Java 11 and remains a standard API on modern JDKs.

Advantage: the interface name reveals the **contract intent**—returning a result, testing a condition, supplying data, or producing a side effect. For readers, `IntUnaryOperator` is clearer than casting a lambda to `Object` or an overly broad generic type.

### Approach 2 — Cast to a Functional Interface Before Using `var`

```java
var doubleValue = (IntUnaryOperator) (n -> n * 2);
var clean = (UnaryOperator<String>) String::trim;
```

Both initializers are valid because the cast supplies a target type to the lambda/method reference. `var` then infers **`IntUnaryOperator`** and **`UnaryOperator<String>`**, without creating any "var type" at runtime.

This works when `var` must be kept for a specific reason; in ordinary code, declaring the interface type directly as in Approach 1 usually involves fewer parentheses and reads more cleanly. Nor does a cast make a lambda with an incompatible signature valid.

### Approach 3 — Pass the Lambda to a Method with Known Parameter Types

```java
static String applyText(String source, UnaryOperator<String> transform) {
    return transform.apply(source);
}

// Inside another method:
var text = applyText("  Java  ", String::trim);
```

`String::trim` receives target type `UnaryOperator<String>` from the second parameter; `text` is inferred as `String` from the return type of `applyText`.

### Approach 4 — Obtain an Already-Typed Returned Functional Interface

```java
static UnaryOperator<String> selectRule(boolean trim) {
    return trim ? String::trim : String::toUpperCase;
}

// Inside another method:
var rule = selectRule(true);
```

The `return`/conditional branches have target type `UnaryOperator<String>` from the return type of `selectRule`. Afterward, `var rule` infers the exact interface type from the **method call**. There is no "untargeted" lambda in this example.

Avoid the misconception: `var rule = flag ? String::trim : String::toUpperCase;` is **not valid** merely because both branches look like functions. Both still need a target type, such as `UnaryOperator<String> rule = flag ? String::trim : String::toUpperCase;`.

## 5. Complete, Compilable, and Runnable Java 17+ Example

File: **`TargetTypingDemo.java`**

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import java.util.function.Supplier;
import java.util.function.UnaryOperator;

public class TargetTypingDemo {
    // Return type allows compiling both method references.
    static UnaryOperator<String> choose(boolean trim) {
        return trim ? String::trim : String::toUpperCase;
    }

    // Target type for parameter fn is known from the method declaration.
    static String apply(String text, UnaryOperator<String> fn) {
        return fn.apply(text);
    }

    static UnaryOperator<String> identityString() {
        return value -> value;
    }

    public static void main(String[] args) {
        // Functional interfaces supply the target type.
        IntUnaryOperator doubleIt = n -> n * 2;
        Function<String, String> trim = String::trim;
        Supplier<StringBuilder> factory = StringBuilder::new;

        // Cast supplies the target type; var infers the type from the cast.
        var plusThree = (IntUnaryOperator) (n -> n + 3);
        var viaCast = (UnaryOperator<String>) String::toUpperCase;

        // Call results already have static types; var can be used.
        var viaFactory = choose(false);
        var viaCall = apply("  Java  ", String::trim);
        var viaReturn = identityString();

        System.out.println("double=" + doubleIt.applyAsInt(4));
        System.out.println("trim=[" + trim.apply("  Java  ") + "]");
        System.out.println("factory=" + factory.get().length());
        System.out.println("castLambda=" + plusThree.applyAsInt(4));
        System.out.println("castMethod=" + viaCast.apply("java"));
        System.out.println("factoryFunction=" + viaFactory.apply("java"));
        System.out.println("callResult=[" + viaCall + "]");
        System.out.println("returnFunction=" + viaReturn.apply("ok"));
        System.out.println("conditional=[" + choose(true).apply("  Java  ") + "]");
    }
}
```

Compile with JDK 17 or later:

```bash
javac --release 17 TargetTypingDemo.java
java TargetTypingDemo
```

**Stdout output:**

```text
double=8
trim=[Java]
factory=0
castLambda=7
castMethod=JAVA
factoryFunction=JAVA
callResult=[Java]
returnFunction=ok
conditional=[Java]
```

**Analysis by group:**

- `doubleIt` and `trim` have directly written interface types; they do not use `var` to guess the lambda/ref.
- `factory` uses constructor reference `StringBuilder::new` with target `Supplier<StringBuilder>`: each `get()` call can create a new `StringBuilder`; a fresh builder has length 0.
- `plusThree` and `viaCast` are valid because the cast supplies the target type, and `var` then infers the type of the cast result.
- `viaFactory` has type `UnaryOperator<String>` because `choose` returns that interface; `viaReturn` behaves similarly.
- `viaCall` has type `String` because `apply` returns `String`. The method reference inside the call is checked against the `UnaryOperator<String>` parameter.
- `choose(true)` picks `String::trim`, while `choose(false)` picks `String::toUpperCase`. Both branches are checked against the same target type from the method's return type.

All of these use stable language APIs. No preview flags, external libraries, or special module declarations are needed.

## 6. Method References Need a Target Type to Match Signatures

A method reference does not invoke the method where it is written; it describes the invocation that will happen when the functional interface's abstract method is called. Therefore, parameter count and types, return type, and overload selection depend on the **target functional interface**.

| Form | Example with target type | Meaning mapping |
|---|---|---|
| Static method reference | `Function<String, Integer> parse = Integer::valueOf;` | Takes `String`, calls `Integer.valueOf(String)` |
| Bound instance method reference | `Supplier<String> get = "java"::toUpperCase;` | Takes no arguments, calls `toUpperCase()` on the bound string |
| Unbound instance method reference (by **type**) | `Function<String, String> clean = String::trim;` | `String` parameter becomes the receiver of `trim()` |
| Constructor reference | `Supplier<StringBuilder> make = StringBuilder::new;` | Invokes the no-arg constructor |
| Method reference with overloads | `Function<Integer, String> show = String::valueOf;` | Target forces a 1-arg `Integer` signature, resolving the right overload |

For `String::trim`, a developer might mentally picture the implicit receiver parameter. Yet for overloaded method references or parameterized constructors, the method/constructor name alone is not enough to determine the actual signature needed.

**Limitation:** The target must be compatible in argument count, parameter types, return type, and declared exceptions. Choosing the wrong functional interface still produces errors even after "adding a target type".

Intentional error example:

```java
Supplier<String> invalid = String::trim; // No String receiver
```

`Supplier<String>` has a zero-argument `get()` method, whereas `String::trim` as an unbound instance method requires a `String` receiver. Fix it to `Function<String, String> valid = String::trim;` or, if binding a specific object, `Supplier<String> valid = " Java "::trim;`.

## 7. Key Distinction: `var` in Java 10 vs. `var` in Lambda Parameters Since Java 11

- **Java 10 / JEP 286:** `var` replaces the type declaration of a **local variable**, provided the initializer has enough information to determine a type.
- **Java 11 / JEP 323:** `var` may be written on **lambda parameters**. Lambda parameter types are still inferred from the target functional interface. Using `var` here **does not** generate a functional interface for the whole lambda.

Runnable example on JDK 17+ (`var` parameter syntax available since Java 11):

File: **`LambdaParametersDemo.java`**

```java
import java.util.function.Function;

public class LambdaParametersDemo {
    public static void main(String[] args) {
        Function<String, String> normalize =
                (var text) -> text.strip();

        System.out.println("value=" + normalize.apply("  Java  "));
    }
}
```

```bash
javac --release 17 LambdaParametersDemo.java
java LambdaParametersDemo
```

```text
value=Java
```

The `Function<String, String>` context remains **indispensable**. Trying to change the declaration to `var normalize = (var text) -> text.strip();` still produces the missing target type error.

Additionally, when choosing `var` for lambda parameters, you must use `var` consistently across all parameters of the same lambda—never mix declaration styles such as `(var a, String b) -> ...`. Learners usually do not need `var` on lambda parameters unless needed for syntactic consistency or annotations; `text -> text.strip()` with an explicit target type remains easy to read.

## 8. `var`, Generic Types, and Broader-Than-Expected Inference

Do not confuse **return-type inference of a method call** with **functional-interface inference from a bare lambda**.

For instance, `Function.identity()` is a method with a declared return type, so using it with `var` is **valid**. However, without additional information, the generic type parameter may be inferred as `Object`:

```java
var broad = Function.identity();           // Function<Object, Object>
var precise = Function.<String>identity(); // Function<String, String>

Object a = broad.apply("hello");
String b = precise.apply("hello");
```

Requires `import java.util.function.Function;` and placement inside a method. The compiler knows the type of each `identity()` call, yet generic specificity depends on target type and type witnesses.

Avoid converting an untargeted lambda to `Object` just to "keep flexibility". To represent a zero-argument task, use `Runnable`; for transformations, use `Function`/`UnaryOperator`; for condition checks, use `Predicate`. If standard interfaces do not express the desired contract (e.g., different checked exceptions), define a custom functional interface.

Custom functional interface example:

```java
@FunctionalInterface
interface Formatter {
    String format(String source);
}

// With Formatter declared in the program:
Formatter formatter = value -> "[" + value.strip() + "]";
```

This form still needs target type `Formatter`; `var formatter = value -> ...` remains invalid.

## 9. Quick Diagnosis and Fixes in Projects

When encountering `cannot infer type` with a lambda/method reference:

1. **Inspect the initializer:** If the right-hand side of `var` is directly `->` or `::`, suspect a missing target type first.
2. **Identify the function contract:** How many parameters? What are the input/output types? Are there side effects or checked exceptions? Pick the right `Function`, `UnaryOperator`, `Predicate`, `Consumer`, `Supplier`, `Runnable`, or custom interface.
3. **Place the type where it reads clearest:** Usually on the variable declaration or method parameter. Use a cast only if it helps organize the code.
4. **If `var` precedes a method call:** Check the target type of the **lambda at the argument position**, then check the return type of **the entire call** to see what `var` infers.
5. **For method references:** Check static/bound/unbound/constructor reference form, parameter count, overloads, and return type. If hard to read, temporarily convert to an equivalent targeted lambda.
6. **Compile with the project's Java target:** e.g., `javac --release 17 ...`; fix genuine errors instead of hiding them with `Object` casts or `@SuppressWarnings`.

**Before/After Table:**

| Error: missing target type | Fix: has target type | Why |
|---|---|---|
| `var f = x -> x + 1;` | `IntUnaryOperator f = x -> x + 1;` | Specifies function taking/returning `int` |
| `var f = String::trim;` | `UnaryOperator<String> f = String::trim;` | Selects SAM `String apply(String)` |
| `var f = (String s) -> s.trim();` | `Function<String, String> f = s -> s.trim();` | Specifies the interface rather than just the parameter type |
| `var f = (var s) -> s.strip();` | `Function<String, String> f = (var s) -> s.strip();` | `var` in lambda still needs a target interface |
| `Object f = String::trim;` | `Object f = (Function<String, String>) String::trim;` | Cast provides target before upcasting to `Object` |
| `var f = flag ? String::trim : String::toUpperCase;` | `UnaryOperator<String> f = flag ? String::trim : String::toUpperCase;` | Both branches receive target type from the assignment |

Code cells in the table are **illustrative fragments**, assuming appropriate imports, variables, and declaration scope. The table compares type errors; it does not encourage storing functional interfaces as `Object` unnecessarily.

## 10. Self-Check Questions

**Question 1.** Why does `var convert = (String s) -> s.toUpperCase();` fail to compile, even though both parameter and return types are clear?

> Because Java requires a target functional interface for the entire lambda. Input/output signatures alone do not identify a concrete interface.

**Question 2.** Is `var f = (UnaryOperator<String>) String::trim;` valid? What is the static type of `f`?

> Yes. The cast supplies the target type; `f` has type `UnaryOperator<String>`.

**Question 3.** Is `var result = applyText("  hi  ", String::trim);` valid if `applyText` accepts `UnaryOperator<String>` and returns `String`?

> Yes. The method reference gets its target from `applyText`'s parameter; `result` is `String`.

**Question 4.** Does using Java 11's `(var s) -> s.trim()` allow writing `var f = (var s) -> s.trim();`?

> No. `var` in lambda parameters only changes how parameters are declared; the lambda still requires a target functional interface.

**Question 5.** Why is `Supplier<String> f = String::trim;` wrong, whereas `Function<String, String> f = String::trim;` is right?

> `String::trim` requires a `String` receiver. `Supplier` takes no parameters; `Function` takes one matching parameter.

**Question 6.** Is `var fn = Function.identity();` valid? Is its type guaranteed to be `Function<String, String>` because it is called with a string later?

> Valid, but without additional generic context the inferred type is typically `Function<Object, Object>`; later calls do not re-determine the type. Use `Function<String, String> fn = Function.identity();` or `var fn = Function.<String>identity();` when a specific type is needed.

## 11. Official Sources

- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): origin of `var` in Java 10 and initializer limits.
- [OpenJDK — FAQ for `var`/JEP 286](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md): explains why lambdas and method references cannot infer a type for `var`.
- [Java Language Specification, Java 17 — Method Reference Expressions (§15.13)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.13): target type rules, syntax, and method reference resolution.
- [Java Language Specification, Java 17 — Type of a Lambda Expression (§15.27.3)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.27.3): target types and functional interfaces.
- [OpenJDK JEP 323 — Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): distinguishes `var` in lambda parameters (Java 11) from `var` in local variable declarations (Java 10).
- [Java SE 17 — `java.util.function`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/package-summary.html): functional interfaces commonly used in modern code.

**Core takeaway:** `var` takes its type from an initializer that **already has a static type**. Standalone lambdas and method references are **poly expressions that require a target functional interface**. To combine them, supply a target through an interface declaration, method parameter/return type, or explicit cast. This rule still applies in modern JDKs.
