# Relationship Between `var` and the Lambda Target Type (Java 11+)

## 1. Main Idea: The Target Type Determines the Type of `var` Parameters

Starting from Java 11, you can write `var` before each parameter of a lambda expression, for example `(var s) -> s.length()`. Here `var` is **implicitly typed lambda parameter declaration syntax**, not the name of a data type; it does not create a dynamically typed variable and does not determine the type of the entire lambda on its own.

The **target type** is the functional type that the context requires the lambda to be compatible with, typically a *functional interface* (an interface with a single abstract functional method, also called SAM). The relationship works as follows:

1. The compiler determines the functional interface required by the lambda's usage site (via assignment, method argument, `return` statement, or cast).
2. From the signature of the functional method, the compiler determines the number and types of the lambda parameters; these are applied to the parameters declared with `var`.
3. The compiler checks whether the lambda expression/body, return type, and checked exceptions are compatible with the functional signature.
4. If no suitable target type can be determined, or if the lambda signature/body does not match, the program fails at compile time.

You can remember the path as: **context → functional interface → SAM signature → type of `var` → lambda body check**. This is *target typing*: a lambda is a *poly expression* that depends on a target type, rather than having an independent type based solely on the `-> ...` part.

Example:

```java
import java.util.function.Function;

Function<String, Integer> first = (var s) -> s.length();
Function<CharSequence, Integer> second = (var s) -> s.length();
```

In `first`, the parameter `s` has static type `String`; in `second`, `s` has static type `CharSequence`. The body `s.length()` is the same, yet the parameter types differ because the target types differ. Both use the `apply` method and return an `Integer` result (the `int` value from `length()` is boxed).

**`var` does not mean `Object`** and does not disable compile-time type checking. The following example **does not compile**:

```java
Function<CharSequence, Boolean> invalid = (var s) -> s.isBlank();
```

Reason: `CharSequence` does not declare `isBlank()`, even though at runtime a `String` object might be passed in. To call `String.isBlank()`, use a target type with a `String` parameter, or handle/check the type explicitly.

## 2. Comparing Three Ways to Write Lambda Parameters

With the same target type `Function<String, Integer>`, the following three expressions are compatible and all compute string length:

```java
Function<String, Integer> a = s -> s.length();
Function<String, Integer> b = (var s) -> s.length();
Function<String, Integer> c = (String s) -> s.length();
```

| Syntax | Parameter Type | Meaning |
| --- | --- | --- |
| `s -> ...` or `(s) -> ...` | Inferred from target type | Concise when modifiers/annotations are not needed |
| `(var s) -> ...` | **Still inferred from target type** | Allows full declaration syntax, such as `final` or annotations |
| `(String s) -> ...` | Explicitly declared `String` | Signature must be compatible with the target type |

Both `s` and `var s` belong to the group of **implicitly typed lambda parameters**. Writing `var` does not make the parameter "explicitly typed". If the functional interface changes, the type of `var s` changes accordingly.

With multiple parameters:

```java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> add =
        (var left, var right) -> left + right;
```

Both `left` and `right` are `Integer` according to the `BiFunction<Integer, Integer, Integer>` signature; addition automatically unboxes to compute and then boxes the result back into `Integer`.

### Mandatory Syntax Rules

- If `var` is chosen, **every named parameter in the list must use `var`**; do not mix `var` with untyped parameters or explicitly typed parameters.
- With `var`, the parameter list must have parentheses, even when there is only one parameter.
- The `final` modifier and valid annotations can be placed on `var` parameters; their scope of effect still follows normal Java parameter rules.
- The parameter count, inferred types, return type, and checked exceptions must still be compatible with the target type's functional method.

Syntax error examples (for recognition only, **do not put these lines in a program to be compiled**):

```java
// (var x, y) -> x + y;         // Invalid: mixes var with an untyped parameter
// (x, var y) -> x + y;         // Invalid: same reason
// (var x, int y) -> x + y;     // Invalid: mixes var with an explicit type
// var s -> s.length();        // Invalid: missing parentheses around var parameter
```

The corresponding valid forms are `(x, y) -> x + y`, `(var x, var y) -> x + y`, and `(int x, int y) -> x + y` (all must still appear in a context with an appropriate target type).

## 3. Where Does the Target Type Come From?

### 3.1. Assignment to a Variable of a Functional Interface Type

```java
import java.util.function.Predicate;

Predicate<String> nonBlank = (var s) -> !s.isBlank();
boolean result = nonBlank.test("Java"); // true
```

Because `Predicate<String>` has the functional method `boolean test(String value)`, `s` is `String`; the body must produce a result compatible with `boolean`.

### 3.2. Argument to a Method, Including the Stream API

```java
import java.util.List;

long count = List.of("Java", " ", "lambda")
        .stream()
        .filter((var s) -> !s.isBlank())
        .count(); // 2
```

`Stream<String>.filter` expects `Predicate<? super String>`. In this context, parameter `s` is inferred as `String`. Using `var` does not alter how filtering works, the stream's element type, or the result of `count()`.

### 3.3. Return Type of a Method

```java
import java.util.function.UnaryOperator;

static UnaryOperator<String> cleaner() {
    return (var value) -> value.strip();
}
```

The return type `UnaryOperator<String>` supplies the target type for the lambda in the `return` statement. `value` is `String` and the body returns `String`.

### 3.4. Argument to a Generic Method

```java
import java.util.function.Function;

static <T, R> R transform(T input, Function<T, R> mapper) {
    return mapper.apply(input);
}

// Inside a method:
String text = transform(" Java ", (var s) -> s.strip());
```

The call provides constraints for generic type inference: `T` corresponds to `String` from `input`, so parameter `s` of `Function<T, R>` is treated as `String`; the result of `strip()` helps determine `R` as `String`. Generic inference and target typing work together, though `var` on the lambda does not create a target type by itself.

### 3.5. Explicit Cast

```java
import java.util.function.UnaryOperator;

var cleaner = (UnaryOperator<String>) (var s) -> s.strip();
```

Here, the cast `(UnaryOperator<String>)` provides the target type for the lambda; then `var cleaner` of the **local variable** is inferred from the cast expression. These are two `var` positions with different roles, not a case where a lambda carries its own type.

## 4. Distinguishing `var` in Lambda Parameters from `var` in Local Variables

```java
var number = 42; // Valid: type of variable number is inferred from initializer 42 (int)

Function<String, Integer> length = (var s) -> s.length();
// Valid: type of s is inferred from target type Function<String, Integer>

// var action = (var s) -> s.length(); // Invalid: lambda lacks a target type
// Object action = (var s) -> s.length(); // Invalid: Object is not a functional interface
```

In `var number = 42`, the initializer expression has a sufficiently concrete type to infer the variable's type. Conversely, a lambda needs a functional interface context to know its functional signature; `(var s) -> s.length()` alone cannot determine whether `s` is `String`, `CharSequence`, or another type. To declare a variable holding a lambda, declare the functional interface type directly or provide a corresponding cast.

## 5. The Target Type Also Constrains the Result and Checked Exceptions

Beyond parameter types, the target type also governs what the lambda body is allowed to do:

```java
import java.util.Comparator;
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, Integer> length = (var s) -> s.length(); // Valid
Comparator<String> compare = (var a, var b) -> a.compareTo(b); // Valid

// Predicate<String> wrong = (var s) -> s.length();
// Invalid: Predicate.test must return boolean, not int
```

When a functional method declares a checked exception type, the lambda body may throw a compatible checked exception; otherwise, it must catch/handle it or use a functional interface with a matching signature. `var` **does not** relax those requirements.

Distinguishing example:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

@FunctionalInterface
interface FileLoader {
    String load(Path path) throws IOException;
}

// Placed inside a method:
FileLoader loader = (var path) -> Files.readString(path); // Valid
```

`path` is `Path` because of the `FileLoader.load(Path)` signature. The lambda body is allowed to propagate `IOException` because the SAM declares `throws IOException`. In contrast, placing the same lambda body into `Function<Path, String>` causes a compile error because `Function.apply` does not declare this checked exception.

## 6. When Is `var` Useful? Annotations and `final`

`var` is beneficial when you want to attach annotations or modifiers to parameters while still letting the type be inferred from the functional interface:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.function.BiFunction;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.SOURCE)
@interface ReviewedParameter {}

BiFunction<String, String, String> join =
        (@ReviewedParameter var left, final var right) -> left + right;
```

The snippet above is **illustrative code with declarations placed in proper context**: the annotation is declared at type level; the `join` variable is declared inside a class/method. `left` and `right` still have type `String` from `BiFunction`. The annotation is allowed because it targets `PARAMETER`; this `SOURCE`-retention annotation does not perform runtime data checks on its own. `final var right` prevents reassigning the `right` parameter variable inside the lambda body; it does not make the referenced object immutable.

If neither annotations nor modifiers are needed, the `s -> ...` form is usually easier to read; use `var` when uniform declarations or attaching metadata to parameters is genuinely helpful.

## 7. `var` Does Not Automatically Resolve Overload Ambiguity

Suppose a class declares two different functional interfaces with similar method signatures:

```java
interface First {
    String run(String text);
}

interface Second {
    String run(String text);
}

static void choose(First f) { /* ... */ }
static void choose(Second f) { /* ... */ }

// choose((var s) -> s.strip()); // Error: ambiguous call to choose
choose((First) (var s) -> s.strip()); // Valid: cast selects First
```

This is an **illustrative snippet meant to be placed inside a class**. Both overloads match the lambda `(var s) -> s.strip()`; writing `var` is not enough to pick one over the other. An explicit cast clarifies the target type. Note that changing to `(String s) -> ...` also does not automatically resolve ambiguity if both overloads remain compatible; the root cause is the overload signatures, not the `var` syntax.

## 8. Complete Java 11+ Program

Save the following content as `LambdaTargetTypingDemo.java`. The example demonstrates two different target types, annotations, `final`, a generic method, and type inference via `Predicate`:

```java
import java.lang.annotation.*;
import java.util.List;
import java.util.function.*;

public class LambdaTargetTypingDemo {
    @Target(ElementType.PARAMETER)
    @Retention(RetentionPolicy.SOURCE)
    @interface CheckedByTool {}

    static <T, R> R apply(T input, Function<T, R> mapper) {
        return mapper.apply(input);
    }

    static Predicate<String> nonBlank() {
        return (var s) -> !s.isBlank();
    }

    public static void main(String[] args) {
        Function<String, Integer> lengthOfString =
                (var s) -> s.length();

        Function<CharSequence, Integer> lengthOfChars =
                (var s) -> s.length();

        BiFunction<String, String, String> join =
                (@CheckedByTool var left, final var right) ->
                        left.strip() + "-" + right.strip();

        System.out.println(lengthOfString.apply("Java"));
        System.out.println(lengthOfChars.apply(new StringBuilder("target")));
        System.out.println(join.apply(" A ", " B "));

        String normalized = apply(" java ",
                (var s) -> s.strip().toUpperCase());
        System.out.println(normalized);

        System.out.println(List.of(" ", "Java")
                .stream()
                .filter(nonBlank())
                .count());
    }
}
```

Compile and run on JDK 11 or later:

```bash
javac --release 11 LambdaTargetTypingDemo.java
java LambdaTargetTypingDemo
```

Expected output:

```text
4
6
A-B
JAVA
1
```

Explanation: `lengthOfString` takes a 4-character `String`; `lengthOfChars` takes a `CharSequence`, so it can handle `StringBuilder("target")` of length 6; `join` trims leading and trailing whitespace and joins with a hyphen; `apply` receives a string, infers `s` as `String`, and returns `"JAVA"`; `nonBlank` filters out whitespace-only elements, leaving 1 element in the stream.

## 9. Common Error Diagnostic Table

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| `var f = (var s) -> ...` does not compile | No target type for the lambda | Use `Function<...>`, `Predicate<...>`, or cast to an appropriate functional interface |
| Calling a `String` method on a `var` parameter fails | The target type's SAM declares a broader parameter type, e.g., `CharSequence` | Check the SAM signature, pick the right target type, or handle the type explicitly |
| `(var x, y)` / `(var x, int y)` fails | Mixes parameter declaration styles | Consistently use `(var x, var y)`, `(x, y)`, or explicit types for all |
| Lambda returns the wrong type | Result is incompatible with the SAM's return type | Check the return type / `void` in the functional interface signature |
| Lambda calling an API that throws a checked exception fails | The SAM does not allow that checked exception | Catch the exception or use an interface with a matching `throws` clause |
| Ambiguous overload | Multiple functional interfaces match | Select the overload explicitly via variable type, cast, or more specific API design |

### Self-Check

1. In `Predicate<List<String>> p = (var items) -> !items.isEmpty();`, what type does `items` have? **`List<String>`**, because `Predicate<T>.test` takes parameter `T`.
2. Is replacing `(var left, var right)` with `(var left, right)` valid? **No**, because it mixes two declaration styles.
3. Does writing `Function<String, Integer> f = (var s) -> s.length();` differ in parameter type from `s -> s.length()`? **No**, both infer `s` as `String` from the target type.
4. Does `var` on a parameter cause the compiler to infer the type solely from statements in the lambda body? **No**; the functional interface provides type constraints before checking the body.

## Standard References Still Applicable

- [Java Language Specification, Java SE 26 — Lambda Expressions (`15.27)](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html#jls-15.27): syntax, target typing, and compatibility rules.
- [JEP 323 — Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): rationale for adding `var` to lambda parameters in Java 11.
- [Oracle — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): distinguishing local variable type inference from `var` syntax in lambdas.

**Technical conclusion:** In `(var x) -> body`, `var` only requests inference of the parameter's type. The functional interface context still determines the target type and type constraints; all static type checking, generic, overload, and checked exception rules still apply.