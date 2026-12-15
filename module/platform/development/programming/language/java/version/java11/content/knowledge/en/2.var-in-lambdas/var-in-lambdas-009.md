# Choosing `var` When It Clarifies Metadata or Intent in Lambdas (Java 11+)

## Goal

After this lesson, you will be able to decide when to write lambda parameters with `var`, when to omit `var`, and when to declare explicit types. The focus is **using `var` purposefully to attach annotations or modifiers such as `final`**, rather than adding syntax merely because Java allows it.

This knowledge applies to Java 11 and modern Java versions supporting JEP 323. No libraries outside the JDK are needed to run the main example.

## 1. Understanding the True Role of `var` in Lambdas

Java infers lambda parameter types from the **target type**, typically a functional interface such as `Function<T, R>`, `BiFunction<T, U, R>`, or `Predicate<T>`. Starting from Java 11, you can write:

```java
Function<String, String> a = text -> text.strip();
Function<String, String> b = (var text) -> text.strip();
Function<String, String> c = (String text) -> text.strip();
```

All three expressions above take `String` and return `String` in the given context. Writing `var` **does not infer types any better** than `text -> ...`; both rely on the target type. Nor does `var` turn Java into a dynamically typed language. The compiler still performs type checking at compile time.

The practical difference: `(var text)` allows using parameter declaration syntax, including **annotations** and **`final`**, without repeating `String`.

| Syntax | When Appropriate |
| --- | --- |
| `text -> ...` | Default for single-parameter lambdas when no annotation/modifier is needed. |
| `(left, right) -> ...` | Default for multiple parameters when the target type is clear. |
| `(var text) -> ...` | Need parameter declaration in `var` syntax, usually to add metadata/modifiers. |
| `(@NonNull var text) -> ...` | Want to attach an annotation meaningful to project tools/conventions. |
| `(final var left, final var right) -> ...` | Want to explicitly declare that parameter variables are not reassigned. |
| `(String text) -> ...` | Explicit type helps readers understand better or is needed in a typed declaration context. |

## 2. Use `var` When Annotations Clarify Metadata

Annotations can record contracts, intent, or information for source/static analysis tools to process. For example, a project has a convention marking parameters expected to be non-`null`. The syntax `(@NonNull var value) -> ...` expresses that convention right on the parameter without writing `String` again.

**Important:** an annotation only has effect according to its definition and the tools that consume it. A custom annotation named `@NonNull` **does not automatically check for null**, does not automatically make the standard Java compiler reject `null`, and does not automatically appear in reflection. Availability in bytecode/runtime depends on `@Retention` and how tools process annotations. To check at runtime, executable logic such as `Objects.requireNonNull(...)` must be used.

The complete example below illustrates both metadata via an annotation and non-reassignment intent via `final var`.

**File: `VarLambdaIntentDemo.java`** (Java 11+)

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public class VarLambdaIntentDemo {

    @Target(ElementType.PARAMETER)
    @Retention(RetentionPolicy.SOURCE)
    @interface NonNull {}

    public static void main(String[] args) {
        Function<String, String> canonicalName =
                (@NonNull var name) ->
                        Objects.requireNonNull(name, "name").strip();

        BiFunction<String, String, String> key =
                (final var namespace, final var identifier) ->
                        namespace + ":" + identifier;

        System.out.println(canonicalName.apply("  Alice  "));
        System.out.println(key.apply("user", "42"));
    }
}
```

Run:

```bash
javac VarLambdaIntentDemo.java
java VarLambdaIntentDemo
```

Exact output:

```text
Alice
user:42
```

Analysis:

- `Function<String, String>` tells the compiler `name` is `String`; `var` does not pick a type independently.
- `@NonNull` in the example is allowed on **parameter declarations** thanks to `@Target(ElementType.PARAMETER)`. `@Retention(SOURCE)` means this annotation is retained only in source code, not as a runtime checking mechanism.
- `Objects.requireNonNull(name, "name")` is the actual runtime null check; `strip()` trims leading/trailing whitespace and has been available since Java 11.
- `final var namespace` and `final var identifier` indicate that the two **parameter variables** cannot be assigned new values inside the lambda body. They are still inferred as `String` from `BiFunction<String, String, String>`.

In real projects, annotations may come from libraries or static analysis systems. Use the exact annotation, `@Target`, `@Retention`, and tool configuration specified by your project; do not assume annotations with the same name share the same behavior.

## 3. Use `final var` When Clarifying Intent

`final` on a lambda parameter prevents **reassigning the parameter variable** inside the lambda body. This can be helpful if a team wants to keep input parameters stable when reading long or critical logic.

```java
BiFunction<Integer, Integer, Integer> sum =
        (final var first, final var second) -> first + second;
```

Because the target type is `BiFunction<Integer, Integer, Integer>`, both parameters are inferred as `Integer`. The `final` modifier communicates intent; it is **not required** for this addition snippet to work. For small lambdas, `(first, second) -> first + second` is usually more concise and sufficiently clear.

Note: `final` only forbids reassigning the parameter reference/variable; it **does not automatically make the referenced object immutable**. With a mutable `List`, `final var items` can still call `items.add(...)` if the API and context allow it. For data immutability, an appropriate immutable type or design is required.

## 4. Mandatory Syntax Rules

1. **If `var` is chosen, all parameters of the same lambda must use `var`.** Annotations or `final` can be attached to select parameters as needed, but declaration forms must not be mixed.
2. **Do not mix `var` with untyped parameters or explicitly typed parameters** in the same list.
3. **A single parameter using `var` must have parentheses**: `(var value) -> ...`. The shorthand `value -> ...` is only for when no type/modifier is declared.
4. **A lambda needs a target type.** `var` on parameters does not supply a target type for the entire lambda expression on its own.

Valid examples in contexts with a target type:

```java
BiFunction<Integer, Integer, Integer> add1 = (x, y) -> x + y;
BiFunction<Integer, Integer, Integer> add2 = (var x, var y) -> x + y;
BiFunction<Integer, Integer, Integer> add3 = (Integer x, Integer y) -> x + y;
Function<String, Integer> length = (var s) -> s.length();
```

The following lines are **intentionally invalid; do not use them as a runnable program**:

```java
// Invalid: mixes var with implicitly typed parameter without var.
BiFunction<Integer, Integer, Integer> bad1 = (var x, y) -> x + y;

// Invalid: mixes var with explicit type.
BiFunction<Integer, Integer, Integer> bad2 = (var x, Integer y) -> x + y;

// Invalid: var must be inside a parenthesized parameter list.
Function<String, String> bad3 = var s -> s.strip();

// Invalid: no target type for the lambda.
var bad4 = (var s) -> s.strip();
```

Distinguish the errors above from **intentionally using explicit types for all parameters**; for instance, `(String left, String right) -> ...` is valid when a suitable target type is present.

## 5. Choosing a Style Through Practical Scenarios

### Scenario A — No Metadata Needed: Prefer Conciseness

```java
Function<String, String> normalize = value -> value.strip();
```

`(var value) -> value.strip()` is also valid, yet adds no clarity about data types, contracts, or intent. In this example, `var` only adds characters. Keep the shortest style that your team finds easy to read.

### Scenario B — Meaningful Annotation Present: Consider `var`

Suppose the project has established conventions or an appropriate nullness checker:

```java
Function<String, String> normalize =
        (@NonNull var value) -> value.strip();
```

This snippet is an **illustrative pattern depending on the `@NonNull` declaration and project conventions**; you can use the annotation definition in the Section 2 program to compile it. Static checking semantics of `@NonNull` apply only when a tool recognizes that annotation. When runtime null enforcement is needed, appropriate runtime logic must still be used.

If declaring the type explicitly is already desired, `(@NonNull String value) -> ...` is also a valid option; `var` is not the only way to attach annotations.

### Scenario C — Need to Express Non-Reassignment: Use `final` Selectively

```java
BiFunction<String, String, String> combine =
        (final var prefix, final var id) -> prefix + "-" + id;
```

Use this when team rules or code complexity make `final` helpful. Do not add `final var` across every tiny lambda if it hurts readability.

### Scenario D — Unclear Target Type: Clarify the Target Type First

```java
Function<String, Integer> countCharacters = s -> s.length();
```

The variable name, the `Function<String, Integer>` type, and the `length()` method already make the data flow readable. If written `(var s)`, `s`'s type still comes only from the target type. To clarify an unclear contract, consider naming, declaring the functional interface, or explicitly typing parameters as appropriate; `var` alone does not resolve ambiguity.

## 6. Common Misconceptions

- **"Using `var` makes lambdas run faster/slower."** There is no performance difference from changing `(x)` to `(var x)`; this is a source syntax choice, not an optimization setting.
- **"With `var`, no target type is needed."** False: lambdas still depend on the functional interface's type context.
- **"`@NonNull var` automatically blocks `null`."** False without a corresponding tool or runtime logic. Distinguish contract documentation, static checks, and runtime checks.
- **"`final var` makes data immutable."** False: it prevents reassigning the parameter variable, without locking internal object state.
- **"You can switch just one parameter to `var`."** False if the lambda has multiple parameters: `var` must be used for all parameters in the list.
- **"Using `var` is always cleaner than explicit types."** Not necessarily; the choice should help readers understand functionality, contracts, and data types.

## 7. Code Review Checklist

Before adding `var` to lambda parameters, ask yourself:

1. Is there a specific annotation to attach to the parameter, with a clear `@Target` and processing tool?
2. Does `final` express an important intent about not reassigning the parameter variable?
3. Is the target type already clear enough for readers to know the inferred type?
4. If there are multiple parameters, do all of them use the same `var` form?
5. Is the revised form easier to read than omitting `var` or using explicit types?

**Guiding principle:** default to concise implicitly typed lambda parameters; choose `var` when annotations/modifiers add real meaning; choose explicit types when type information genuinely aids readability. All three remain supported Java syntax.

## Quick Self-Check

Given `BiFunction<String, String, String> f = ...`, inspect three ways of writing it:

- `(left, right) -> left + right`: valid, suitable when no metadata is needed.
- `(@NonNull var left, var right) -> left + right`: valid if `@NonNull` is declared with the right annotation target; all parameters use `var`.
- `(@NonNull var left, String right) -> left + right`: invalid because it mixes `var` with an explicit type.

When analyzing a real lambda, state clearly what information a specific annotation or modifier contributes. Without a compelling answer, `var` is usually unnecessary.

## Standard References

- [OpenJDK JEP 323 — Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): feature finalized in Java 11, rationale and uniformity rule for `var`.
- [Oracle — Local Variable Type Inference (Java 17)](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): syntax, target types, and invalid parameter mixing forms.
- [Java Language Specification, Java SE 25 — §15.27 Lambda Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27): lambda semantics, parameters, modifiers, and type checking per language specification.