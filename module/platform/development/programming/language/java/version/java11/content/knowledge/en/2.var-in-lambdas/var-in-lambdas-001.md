# Declaring Lambda Parameters with `var` (Java 11+)

## 1. What Is `var` in Lambda Parameters?

A lambda is a concise way to write the implementation of a **functional interface** (an interface with a single abstract method). The types of lambda parameters are usually inferred by the compiler from the functional interface to which the lambda is assigned or passed.

Starting from **Java 11**, you can write `var` directly before **each lambda parameter** to explicitly indicate that the parameter's type is still inferred by the compiler:

```java
// The lines below are declarative expressions; place them inside an appropriate method or class.
java.util.function.Function<String, Integer> a = s -> s.length();
java.util.function.Function<String, Integer> b = (s) -> s.length();
java.util.function.Function<String, Integer> c = (var s) -> s.length();
java.util.function.Function<String, Integer> d = (String s) -> s.length();
```

In all four forms, `s` has type `String` and the return type is `Integer`. The `(var s)` form **does not create a dynamic data type**, does not turn `s` into `Object`, and does not change the behavior of the lambda. The compiler still performs type checking at compile time.

## 2. Syntax and Mandatory Rules

General form when parameters are present:

```java
(var param) -> expression
(var param1, var param2) -> expression
(var param) -> {
    // Processing statements.
}
```

- With **a single parameter**, parentheses `( )` are required if `var` is used: `(var name) -> name.length()`. Only the inferred form without `var` is allowed to omit parentheses: `name -> name.length()`.
- With **multiple parameters**, if you choose the `var` syntax, **all parameters must use `var`**: `(var left, var right) -> left + right`.
- You must not mix `var` with explicitly declared types, or mix `var` with bare parameter names. Forms such as `(var x, String y)`, `(String x, var y)`, and `(var x, y)` all fail to compile.
- Annotations or `final` can be used on individual parameters declared with `var`, for example `(@InputLabel var name)` or `(final var value)`. `final` forbids reassigning the parameter inside the lambda body; `var` itself does not imply `final`.
- For a lambda with no parameters, use `() -> ...`; there is no place to add `var`.

Example of the same addition operation:

```java
java.util.function.BinaryOperator<Integer> sum1 = (a, b) -> a + b;
java.util.function.BinaryOperator<Integer> sum2 = (var a, var b) -> a + b;
java.util.function.BinaryOperator<Integer> sum3 = (Integer a, Integer b) -> a + b;
```

All three are valid. There is no need to add `var` just because a lambda has multiple parameters; the `(a, b)` form is usually shorter and easier to read when no modifier or annotation is needed.

## 3. Where Is the Type of `var` Determined From?

`var` on a lambda parameter uses **target typing**: the compiler obtains parameter types from the abstract method of the target functional interface, including resolved generic type arguments.

For example, with `Predicate<String>`, the `test` method takes a `String` and returns `boolean`; therefore, `text` in the lambda below is `String`:

```java
java.util.function.Predicate<String> hasText = (var text) -> !text.isBlank();
```

With `BiFunction<Integer, Integer, Integer>`, both parameters are inferred as `Integer`:

```java
java.util.function.BiFunction<Integer, Integer, Integer> add =
        (var first, var second) -> first + second;
```

In method invocation contexts such as `stream().map(...)` or `stream().filter(...)`, the target type is provided by the stream API. Therefore, `var` does not allow bypassing the determination of the functional interface. The following example is **invalid** because a local variable declaration with `var` cannot infer the type of a standalone lambda on its own:

```java
// COMPILE ERROR: lambda lacks a functional interface target type.
// var action = (var text) -> text.length();

// VALID: a functional interface serves as the target type.
java.util.function.Function<String, Integer> action =
        (var text) -> text.length();
```

These are two different uses of the same keyword `var`: `var` on a **local variable** infers its type from the initializer expression; `var` on a **lambda parameter** infers its type from the target functional interface.

## 4. When Is `var` Actually Useful?

The clearest benefit is the ability to **attach annotations to type-inferred parameters** without having to rewrite explicit types, especially when the parameter list contains long generics. An annotation must be declared with an appropriate target; an annotation by itself **does not automatically check for null and does not automatically validate data** without a tool or logic processing it.

The complete example below uses both `var` with a single parameter and annotations with two parameters. The `@InputLabel` annotation serves only as illustrative metadata and does not add data validation rules.

Create the file **`VarLambdaDemo.java`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Predicate;

public class VarLambdaDemo {
    @Target(ElementType.PARAMETER)
    @interface InputLabel {}

    public static void main(String[] args) {
        Predicate<String> nonBlank = (var text) -> !text.isBlank();

        BiFunction<String, String, String> describe =
                (@InputLabel var name, @InputLabel var course) ->
                        name + " studies " + course;

        List.of("An", "  ", "Binh").stream()
                .filter(nonBlank)
                .map(name -> describe.apply(name, "Java 11"))
                .forEach(System.out::println);
    }
}
```

Compile and run with **JDK 11 or later** (if you want to verify Java 11 compatibility using a newer JDK, keep the `--release 11` option):

```bash
javac --release 11 -encoding UTF-8 VarLambdaDemo.java
java VarLambdaDemo
```

Expected output:

```text
An studies Java 11
Binh studies Java 11
```

Explanation:

1. `Predicate<String>` causes `text` to have type `String`; `String.isBlank()` identifies empty or whitespace-only strings.
2. `BiFunction<String, String, String>` causes both `name` and `course` to have type `String` even though they are declared with `var`. Both parameters use `var` consistently and have `@InputLabel`.
3. `filter` removes the string `"  "`; `map` produces two result strings; `forEach` prints in the order of the sequential stream from `List.of(...)`.
4. The output and behavior remain identical if `(var text)` is replaced with `text` and the `@InputLabel var` parameters are replaced with the corresponding `String` type (along with the annotation if still needed).

## 5. Common Errors and How to Fix Them

| Syntax or Assumption | Why It Is Wrong | Correct Form |
| --- | --- | --- |
| `var text -> text.length()` | Using `var` requires placing the parameter in parentheses | `(var text) -> text.length()` |
| `(var a, b) -> a + b` | Mixes two parameter declaration styles | `(var a, var b) -> a + b` or `(a, b) -> a + b` |
| `(var a, Integer b) -> a + b` | Mixes an inferred parameter and an explicitly typed parameter | `(var a, var b)` or `(Integer a, Integer b)` |
| `var f = (var x) -> x + 1;` | Lacks a functional interface as the target type for the lambda | `UnaryOperator<Integer> f = (var x) -> x + 1;` |
| Using `var` for parameters of a regular method | This feature applies to **lambda** parameters, not method parameters | Declare `void process(String text)` |
| Assuming `var` bypasses type mismatch errors | The inferred type is still static and checked by the compiler | Use the proper functional interface, generic types, and operations |

The error-illustrating snippets in the table are **not standalone runnable programs**; their purpose is to identify syntax rules.

## 6. Usage Guidelines in Modern Code

- **Prefer `name -> ...` or `(a, b) -> ...`** if the lambda is short and does not need annotations or `final`. Adding `var` does not improve performance or change how streams operate.
- **Use `(var name)` or `(var a, var b)`** when annotations/modifiers are needed on parameters while still letting the compiler infer types, or when consistency is needed within a code block per project conventions.
- **Use explicit types** such as `(String name) -> ...` when the type needs to be clearly shown so readers understand the operation or to assist with selecting the right overload.
- The project must compile with **Java 11+ language level**. If targeting Java 8 or 10, `var` syntax in lambda parameters is not supported.

## 7. Key Takeaways

`var` in lambda parameters is a **type-inferred declaration syntax** supported since Java 11 and remains valid in modern Java versions. It requires parentheses, must be used consistently across all parameters of the same lambda, and still depends on the target functional interface. Its practical value lies in combining **inferred types** with **annotations or `final`**, rather than being a new data-type mechanism.

**Technical references:** [JEP 323 — Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323); [Java Language Specification `15.27.1 — Lambda Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27.1).