# `final`, Annotations, and `var` in Lambda Parameters (Java 11+)

## 1. Context and Goals

Starting from Java 11 (JEP 323), parameters of a **lambda expression** can use `var` so the compiler infers their types from the target *functional interface*. This notation is especially useful when attaching `final` or annotations to parameters without repeating long type names. This is standard Java syntax and continues to work on modern JDKs.

After this lesson, you should be able to distinguish three concepts:
- **`var`:** asks the compiler to infer the **static type** of a lambda parameter; does not create a dynamic type.
- **`final`:** forbids reassigning the **parameter variable** after receiving the argument; does not make the referenced object immutable.
- **Annotation:** attaches metadata/meaning according to the annotation definition and processing tools; by itself it does not guarantee runtime data checks.

## 2. Three Valid Ways to Declare Lambda Parameters

Suppose the target is `Function<String, Integer>`, meaning the abstract method takes `String` and returns `Integer`:

```java
Function<String, Integer> length1 = text -> text.length();
Function<String, Integer> length2 = (String text) -> text.length();
Function<String, Integer> length3 = (var text) -> text.length(); // Java 11+
```

All three have the same type semantics: `text` is `String`; the `text.length()` result is `int` and is boxed to `Integer` per the target return type. `var` does not infer from the argument passed at each invocation, but from the *target type* when the compiler checks the lambda.

For multiple parameters, the three corresponding forms are:

```java
BinaryOperator<Integer> add1 = (left, right) -> left + right;
BinaryOperator<Integer> add2 = (Integer left, Integer right) -> left + right;
BinaryOperator<Integer> add3 = (var left, var right) -> left + right;
```

These examples are **illustrative code snippets**; to compile them separately, place them inside a method/class and import `java.util.function.*`. `BinaryOperator<Integer>` specifies both arguments and the result as `Integer`.

**Mandatory uniformity rule:** within one lambda parameter list, either all parameters specify explicit types, all use `var`, or all use bare names. The two inferred-type forms (`var` and bare names) cannot be mixed either. When using `var`, even with only one parameter, parentheses are required: `(var text) -> ...`.

## 3. `final` on Lambda Parameters

`final` applies just as it does to method parameters: the compiler disallows reassigning a variable declared `final`. Java 11 allows placing it before `var`:

```java
Function<String, String> normalize =
    (final var text) -> text.trim().toUpperCase();
```

The declaration above is equivalent in `final` behavior to `(final String text) -> ...` while keeping parameter type inference. Without `final`, a regular lambda parameter **can** be reassigned inside the body (though this is usually best avoided for readability).

```java
// COMPILE ERROR: cannot reassign a final parameter.
Function<String, String> invalid = (final var text) -> {
    text = text.trim();
    return text;
};
```

`final` only fixes the *reference variable*; it does not freeze the state of the object:

```java
Function<StringBuilder, Integer> append =
    (final var builder) -> {
        builder.append("!");
        return builder.length();
    }; // VALID: calls a mutating method on the object, does not reassign builder.
```

You must distinguish parameter **`final`** from the **effectively final** rule for outer variables *captured* by a lambda:

```java
String prefix = "ID-";
Function<Integer, String> label = (var id) -> prefix + id; // VALID
// prefix = "NEW-"; // If uncommented, compiler errors because prefix is captured
```

Here `prefix` must be `final` or *effectively final* (never reassigned on any execution path after initialization), even though you did not write the `final` keyword. The capture rule exists independently of whether parameter `id` has `final` or uses `var`. Likewise, a lambda parameter captured by a nested lambda inside must also be effectively final.

## 4. Annotations on Parameters: The Primary Benefit of `var`

Annotations on lambda parameters can serve static analysis, API contracts, code analysis, or other tooling depending on the annotation type. Before Java 11, if an annotation was needed on a lambda parameter, an explicit type usually had to be written; Java 11 allows writing `(@Marker var value)` to preserve type inference.

Example declaring a simple annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.SOURCE)
@interface Reviewed {}
```

Using it on a lambda parameter can take these forms:

```java
Function<String, String> a = (@Reviewed var text) -> text.trim();
Function<String, String> b = (@Reviewed final var text) -> text.trim();
Function<String, String> c = (@Reviewed String text) -> text.trim();
```

`@Reviewed` here is merely a sample marker with `RetentionPolicy.SOURCE`: the compiler accepts the syntax and the annotation is not retained for runtime reflection. It does **not** automatically check `null`, string length, or business conditions. To have real checks, you must use an annotation and processor/tooling with a clear contract, or check in Java code.

An appropriate `@Target` must be declared for the annotation placement: `ElementType.PARAMETER` for parameter declaration annotations; `ElementType.TYPE_USE` for type-use annotations. Not every annotation is valid here. Familiar names like `@NotNull`/`@Nullable` do not exist by default in Java SE with a unified checking semantics; specific libraries and tools define their meaning.

When a lambda has multiple parameters, **all must still use `var` if this form is chosen**, though annotations and `final` can differ across parameters:

```java
BiFunction<String, String, String> combine =
    (@Reviewed final var left, var right) -> left + "-" + right;
```

The snippet above uses `BiFunction` from `java.util.function` and the `Reviewed` annotation declared earlier. `left` cannot be reassigned; `right` does not carry an explicit `final`.

## 5. Complete Example: Annotation + `final` + `var`

Save the following as **`LambdaParametersDemo.java`**. The program has no external library dependencies and uses Java 11+ syntax.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.function.Predicate;

public class LambdaParametersDemo {
    @Target(ElementType.PARAMETER)
    @Retention(RetentionPolicy.SOURCE)
    @interface Reviewed {}

    public static void main(String[] args) {
        Function<String, String> normalize =
            (final var text) -> text.trim().toUpperCase();

        Predicate<String> isLong =
            (@Reviewed var text) -> text.length() >= 4;

        BinaryOperator<Integer> sum =
            (@Reviewed final var left, @Reviewed final var right) -> left + right;

        String prefix = "ID-";
        Function<Integer, String> format = (var id) -> prefix + id;

        System.out.println(normalize.apply("  Java  "));
        System.out.println(isLong.test("Java"));
        System.out.println(sum.apply(3, 7));
        System.out.println(format.apply(42));
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 11 LambdaParametersDemo.java
java LambdaParametersDemo
```

If using JDK 11 directly, you can run `javac LambdaParametersDemo.java` and then `java LambdaParametersDemo`. Expected output:

```text
JAVA
true
10
ID-42
```

Explanation per lambda:
1. `normalize`: `Function<String, String>` causes `text` to be inferred as `String`; `final` forbids reassigning `text` while allowing calls to `trim()` and `toUpperCase()`.
2. `isLong`: `Predicate<String>` requires a `boolean` result; the `@Reviewed` annotation only illustrates syntactic placement and does not alter the `length() >= 4` comparison.
3. `sum`: both parameters are inferred as `Integer` from `BinaryOperator<Integer>`; `+` performs the required unboxing/boxing; both parameters have `final`.
4. `format`: `id` is inferred as `Integer`, while `prefix` is an outer local variable that is captured and must be effectively final.

## 6. Common Syntax Errors and Misconceptions

The following patterns are **intentionally invalid and do not compile**; `...` represents an illustrative body, not a standalone program.

| Invalid Pattern | Reason | How to Fix |
| --- | --- | --- |
| `(var x, y) -> ...` | Mixes `var` and a bare parameter name. | `(var x, var y) -> ...` or `(x, y) -> ...`. |
| `(var x, String y) -> ...` | Mixes inferred type and explicit type declaration. | `(var x, var y) -> ...` or `(String x, String y) -> ...` (when matching the target type). |
| `var x -> ...` | Using `var` requires parentheses around the parameter list. | `(var x) -> ...`. |
| `(final x) -> ...` | Cannot use modifiers on bare-name parameters. | `(final var x) -> ...` or write an explicit type. |
| `(@Reviewed x) -> ...` | Annotations require a parameter declaration form with a type or `var`. | `(@Reviewed var x) -> ...`. |
| `(var x[]) -> ...` | Postfix square brackets are not allowed on `var` parameters. | Infer as `(var x)` from an array target type or declare `(String[] x)` appropriately. |
| `(var... items) -> ...` | Cannot use `var` as a varargs parameter type. | Use the corresponding explicit type, such as `(String... items) -> ...`, if the functional interface matches. |
| `var fn = (var x) -> x;` | A lambda needs a target type (functional interface); local `var` alone does not supply a target type for the lambda. | `Function<String, String> fn = (var x) -> x;`. |

The pattern `(final var x) -> { x = ...; ... }` may be valid in **declaration syntax**, yet still fail to compile because it reassigns a `final` parameter. Separate parameter declaration errors from errors inside the body.

## 7. When to Use Which Form?

- **Bare name only** like `text -> text.trim()`: best suited when the lambda is short and does not need annotations or `final`.
- **Explicit type** like `(String text) -> ...`: useful when the type name aids reader comprehension or when a signature needs to be stated clearly.
- **Using `var`** like `(var text) -> ...`: most sensible when annotations/`final` are needed while letting the compiler infer types, especially with complex generics.
- **Using `final var`**: when you want the compiler to catch reassignment of the parameter variable. Do not treat it as a guarantee that the object is immutable.
- **Using annotations**: when the project has clear semantics and tooling for that annotation; do not treat arbitrary markers as data validation mechanisms.

For multi-parameter lambdas, choose **one** declaration style for the entire list. In codebases using formatters or static analyzers, follow project conventions to avoid switching forms back and forth without improving clarity.

## 8. Self-Check

**Q1.** Is `BiFunction<String, String, String> f = (final var a, var b) -> a + b;` valid? **Yes.** Both parameters use `var`; `final` applies specifically to `a`.

**Q2.** For `Function<String, Integer> length = (var s) -> s.length();`, does the compiler wait until `"abc"` is passed to decide the type of `s`? **No.** The type `String` is already determined at compile time from `Function<String, Integer>`.

**Q3.** Does placing `@Reviewed` on a parameter automatically ensure the data passes quality checks? **No.** The marker in the example only has `SOURCE` retention; checking behavior exists only when specific tools or code enforce it.

**Q4.** Is a lambda using an outer `prefix` variable without `final` written on that variable valid? **Yes**, if `prefix` is effectively final. Reassigning `prefix` in the same scope causes the code not to compile.

## 9. Key Takeaways and Standard References

`var` for lambda parameters is a Java 11 feature that **remains supported**; it preserves static type checking. Annotations and `final` are the practical reasons to choose this syntax. All parameters in the same lambda must obey the uniformity rule for type notation. `final` and the effectively final rule are two related concepts that apply to different variables in capture examples.

Specification references: [OpenJDK JEP 323 — Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323) and [Java Language Specification `15.27 — Lambda Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27).