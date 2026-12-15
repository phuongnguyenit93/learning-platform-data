# Attaching Annotations to Inferred Parameters in Lambdas (`var`, Java 11+)

## 1. The Problem to Solve

Java lambdas often let the compiler infer parameter types from the target **functional interface**:

```java
Function<String, Integer> length = text -> text.length();
```

Here `text` has type `String`, even though `String` is not written next to the variable name. However, the shorthand parameter syntax `text -> ...` or `(text) -> ...` **does not allow attaching annotations directly to the parameter declaration**. If an annotation was needed before Java 11, an explicit type had to be written, such as `(@InputHint String text) -> ...`.

Starting from **Java 11**, JEP 323 allows using `var` in the lambda parameter list to **still infer the type** while having a place to write annotations or the `final` modifier:

```java
Function<String, Integer> length = (@InputHint var text) -> text.length();
```

`@InputHint` is an example annotation defined in the complete program section below. This `var` syntax continues to be supported in modern Java versions.

## 2. How Does `var` Infer Types?

In `Function<String, Integer>`, the abstract method has the form `Integer apply(String value)`. Therefore, for `(@InputHint var text) -> text.length()`, the compiler infers that the `text` parameter has type **`String`** from the target functional interface. The annotation does not participate in type selection, does not make the parameter dynamically typed, and does not disable compile-time type checking.

The following three forms have the same parameter type when the target is `Function<String, Integer>`:

```java
Function<String, Integer> a = text -> text.length();
Function<String, Integer> b = (String text) -> text.length();
Function<String, Integer> c = (var text) -> text.length();
```

- `a`: shorthand parameter, type inferred.
- `b`: explicit `String` type declaration.
- `c`: type still inferred, but using the full declaration form so annotations or `final` can be attached.

**Key point:** `var` on a lambda parameter does **not** take its type from a variable's initializer expression like `var` in a normal local variable declaration. It relies on the lambda's target type: `Function`, `Predicate`, `BiFunction`, a custom functional interface, etc. Because a lambda needs a target type, `var fn = (var x) -> x;` is invalid.

## 3. Standalone Runnable Java 11+ Example

Create the file **`LambdaVarAnnotationDemo.java`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.function.BiFunction;
import java.util.function.Function;

public class LambdaVarAnnotationDemo {

    @Target(ElementType.PARAMETER)
    @Retention(RetentionPolicy.SOURCE)
    @interface InputHint {}

    public static void main(String[] args) {
        Function<String, String> clean =
                (@InputHint var text) -> text.strip().toUpperCase();

        BiFunction<Integer, Integer, Integer> plus =
                (@InputHint var left, @InputHint var right) -> left + right;

        Function<String, Integer> count =
                (final var text) -> text.length();

        System.out.println(clean.apply("  java 11  "));
        System.out.println(plus.apply(7, 5));
        System.out.println(count.apply("lambda"));
    }
}
```

Compile and run from the directory containing the file using JDK 11 or later (e.g., JDK 17/21):

```bash
javac LambdaVarAnnotationDemo.java
java LambdaVarAnnotationDemo
```

Expected output:

```text
JAVA 11
12
6
```

Explanation:

1. `@Target(ElementType.PARAMETER)` declares that `@InputHint` is allowed on **parameter declarations**; `@Retention(RetentionPolicy.SOURCE)` specifies that the annotation is used at source level.
2. `clean` receives `String`, so `text.strip()` is valid; `strip()` was added in Java 11 and removes leading and trailing whitespace.
3. `plus` uses two `var` parameters: `left` and `right` are both inferred as `Integer` from `BiFunction<Integer, Integer, Integer>`. The addition expression applies unboxing, yielding `12`.
4. `count` demonstrates the `final` modifier with an inferred type: `text` is still `String` and cannot be reassigned inside the lambda body.

The `@InputHint` annotation in the example is **merely an illustrative label**; it does not automatically validate input data, reject `null`, or alter the program's output.

## 4. How to Attach Annotations Properly

Common structure:

```java
(@SomeAnnotation var parameter) -> expression
```

When there are multiple parameters:

```java
(@SomeAnnotation var first, var second) -> expression
```

Different annotations can be attached to individual parameters if those annotations have an appropriate `@Target`. Once `var` is used for one parameter in a lambda, **all remaining parameters must also use `var`**; it is not mandatory to annotate all of them.

When you need both an annotation and to prevent parameter reassignment, you can combine with `final`:

```java
Function<String, Integer> length =
        (@InputHint final var text) -> text.length();
```

The example above uses `@InputHint` declared in the previous program. `final` prevents reassigning the `text` variable inside the lambda body; it does not make the object referenced by `text` immutable.

With only a single parameter using `var`, **parentheses are required**: `(var text) -> ...` or `(@InputHint var text) -> ...`. Parenthesis-free syntax is only for the shorthand parameter form, such as `text -> ...`.

## 5. Understanding the Role of Annotations Correctly

An annotation is metadata whose applicability is governed by `@Target` and whose retention is governed by `@Retention`; **an annotation itself does not execute checks or business logic**. If a library provides an annotation such as `@NotNull`/`@NonNull`, the checking semantics depend on the tool or framework that actually supports it. Java does not automatically insert `null` checks just because a lambda parameter carries that annotation.

Two cases must be distinguished:

- **Declaration annotations on parameters** (`ElementType.PARAMETER`): source analysis tools can make use of them. According to the Java Language Specification, annotations placed on *lambda parameter declarations* **are not emitted into `.class` files**, even when the annotation specifies `CLASS` or `RUNTIME` retention. Therefore, do not design functionality assuming you can retrieve such parameter declaration annotations via reflection at runtime.
- **Type-use annotations** (`ElementType.TYPE_USE`): these are a different kind of annotation with their own retention rules; do not equate them with parameter declaration annotations. Which annotations a framework or static checker reads and interprets should be verified against that specific tool's documentation.

If actual runtime validation is required upon receiving data, write explicit check logic (such as `Objects.requireNonNull(text)`) or use a validation mechanism supported by your framework and verify it at the right integration point. Adding `@InputHint` to a lambda is not enough to create validation.

## 6. Easily Confused Syntax Rules

### Rule 1 — Do Not Mix Parameter Declaration Styles in the Same Lambda

The following snippets are **intentionally invalid; do not use them in runnable programs**:

```java
// Invalid: mixes var with shorthand parameter
BiFunction<Integer, Integer, Integer> a = (var x, y) -> x + y;

// Invalid: mixes inferred type with explicit type
BiFunction<Integer, Integer, Integer> b = (var x, Integer y) -> x + y;

// Invalid: mixes explicit parameter and var
BiFunction<Integer, Integer, Integer> c = (Integer x, var y) -> x + y;
```

The corresponding two valid forms:

```java
BiFunction<Integer, Integer, Integer> a = (x, y) -> x + y;
BiFunction<Integer, Integer, Integer> b = (var x, var y) -> x + y;
```

### Rule 2 — Do Not Omit the Type/`var` When Writing an Annotation

```java
// Invalid: @InputHint does not turn "text" into a valid parameter declaration
Function<String, Integer> bad = (@InputHint text) -> text.length();

// Valid: var lets the compiler infer the type
Function<String, Integer> good = (@InputHint var text) -> text.length();

// Also valid: write the explicit type
Function<String, Integer> explicit = (@InputHint String text) -> text.length();
```

### Rule 3 — A Lambda Must Have a Target Type

```java
// Invalid: lambda lacks a sufficient target type to infer parameters
var bad = (@InputHint var text) -> text.length();

// Valid
Function<String, Integer> good = (@InputHint var text) -> text.length();
```

### Rule 4 — Check the Annotation's `@Target`

If an annotation only allows `ElementType.METHOD`, you cannot attach it to a lambda parameter. To demonstrate an annotation on a parameter declaration, declare `@Target(ElementType.PARAMETER)` as in the complete example. For library annotations, read their `@Target` and official documentation before using them; do not arbitrarily swap annotations just to make the code compile.

### Rule 5 — `var` Does Not Relax the Type System

When the target is `Function<String, Integer>`, the parameter is still `String`. Calling a method that does not exist on `String` causes a compile error even when the parameter is written with `var`. For generic types, the inferred type must satisfy the functional interface's contract; `var` does not bypass generic rules.

## 7. Which Style Should You Choose in Practice?

- **No annotation or modifier needed:** prefer the short, readable form, such as `text -> text.strip()` or `(x, y) -> x + y`.
- **Need to attach an annotation while still inferring types:** use `(@Annotation var x) -> ...`, ensuring `@Target` matches and the entire parameter list obeys `var` rules.
- **Need to actively show types in source code:** use explicit types `(@Annotation String x) -> ...` when appropriate for the context; Java 11 does not require using `var`.
- **Need actual runtime behavior:** implement check logic or use a supporting framework; do not assume runtime execution from an annotation placed on a lambda parameter.

A self-check exercise: if `BiFunction<String, String, String> combine` needs `@InputHint` on the first parameter, the valid form is:

```java
BiFunction<String, String, String> combine =
        (@InputHint var left, var right) -> left + " / " + right;
```

Both `left` and `right` are inferred as `String`. You do not need to attach `@InputHint` to `right`, but you still must write `var right`.

## 8. Key Takeaways

`var` in lambda parameters is syntax added in Java 11 to preserve **static type inference** while allowing **annotations/`final`** on parameters. Types still come from the target functional interface; every parameter in the same lambda must follow a consistent style. Annotations must be valid per `@Target` and do not generate validation on their own; in particular, **declaration** annotations on lambda parameters are not preserved in `.class` files.

### Official References

- [JEP 323 — Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323)
- [Java Language Specification, `15.27.1 — Lambda Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27.1)
- [Java Language Specification, `9.6.4.2 — Retention and `9.7.4 — Where Annotations May Appear](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.2)