# Java 11 — `var` in Lambdas: Parenthesis Requirements and Invalid Declarations

## 1. What Does `var` in Lambda Parameters Mean?

Starting from Java 11 (JEP 323), you can write `var` before **each parameter** of a lambda so the compiler infers the parameter's type from the *target type*, typically a functional interface. For example:

```java
BiFunction<Integer, Integer, Integer> sum = (var a, var b) -> a + b;
```

Here both `a` and `b` are inferred as `Integer` because the target type is `BiFunction<Integer, Integer, Integer>`. Writing `(a, b) -> a + b` is also valid and has the same type semantics. `var` does **not** make parameters dynamically typed and does not determine types on its own without a functional interface context.

This lesson focuses on two practical questions: **when are parentheses `(...)` required before `->`, and which parameter forms are rejected by Java when using `var`?** These rules still apply in modern Java.

## 2. Parenthesis Rules

| Parameter List Before `->` | Valid? | Reason |
| --- | --- | --- |
| `() -> "ready"` | Yes | Zero-parameter lambda: empty parentheses are mandatory. |
| `name -> name.strip()` | Yes | Single parameter with **bare name only**, parentheses may be omitted. |
| `(name) -> name.strip()` | Yes | Single implicitly typed parameter name; parentheses are still valid. |
| `(var name) -> name.strip()` | Yes | With `var`, placing the parameter list in `(...)` is **mandatory**. |
| `var name -> name.strip()` | **No** | Parentheses cannot be omitted when `var name` is declared. |
| `(String name) -> name.strip()` | Yes | Explicitly typed parameters also require parentheses. |
| `(a, b) -> a + b` | Yes | Two or more parameters always require parentheses. |
| `(var a, var b) -> a + b` | Yes | All parameters are declared with `var`. |
| `(int a, int b) -> a + b` | Yes | All parameters declare explicit types. |

**Memory tip:** Only a lambda with **a single bare-name parameter** (`x -> ...`) may omit parentheses. Once you write `var`, an explicit type, `final`, or an annotation, you must use `(...)`. The parentheses here are part of parameter declaration syntax, not arbitrary expression grouping, so `((var x)) -> ...` is also invalid.

## 3. Do Not Mix Parameter Declaration Styles

For multi-parameter lambdas, choose **one** of three styles for the entire list:

1. **Inferred type, bare names only:** `(a, b) -> a + b`.
2. **Inferred type, `var` for all:** `(var a, var b) -> a + b`.
3. **Explicit type for all:** `(Integer a, Integer b) -> a + b`.

Do not combine these styles in the same list:

```java
// The following examples are intentionally INVALID; do not put them in a compilable program.
(var a, b) -> a + b           // var + bare name
(a, var b) -> a + b           // bare name + var
(var a, Integer b) -> a + b   // var + explicit type
(Integer a, var b) -> a + b   // explicit type + var
(a, Integer b) -> a + b       // bare name + explicit type
```

The uniformity rule applies to **how parameter types are represented**, not requiring every parameter to have the same data type. For instance, `(String key, Integer count) -> ...` is a valid explicit-type list if it matches the functional interface. With `var`, every parameter must have `var`, while `final` or annotations can appear on whichever parameters need them.

## 4. `final` and Annotations: Practical Reasons to Use `var`

Bare-name parameters such as `name -> ...` do not accept modifiers. When you need to attach parameter-applicable annotations or write `final`, you can write `(@InputChecked final var name) -> ...`. Annotations must be declared and have an appropriate target; `@InputChecked` below is a custom annotation for the example, not a built-in JDK annotation.

- `(final var name) -> ...`: valid; inside the lambda body, `name` cannot be reassigned.
- `(@InputChecked var name) -> ...`: valid when `@InputChecked` has `@Target(ElementType.PARAMETER)`.
- `(@InputChecked final var name) -> ...`: valid, combining an annotation and `final`.
- `(final name) -> ...` or `(@InputChecked name) -> ...`: invalid; missing `var` or an explicit type after the modifier.

There is no need to add `var` to every lambda: when not using annotations or modifiers, `x -> ...` or `(x, y) -> ...` is usually shorter and easier to read.

## 5. Runnable Java 11+ Example

Save the following into **`LambdaVarRulesDemo.java`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Supplier;

@Target(ElementType.PARAMETER)
@interface InputChecked {}

public class LambdaVarRulesDemo {
    public static void main(String[] args) {
        Supplier<String> noArgs = () -> "ready";
        Function<String, String> concise = word -> word.toUpperCase();
        Function<String, String> singleVar = (var word) -> word.strip();
        BiFunction<Integer, Integer, Integer> sum =
                (var left, var right) -> left + right;
        Function<String, String> annotated =
                (@InputChecked final var value) -> value.strip();
        BiFunction<String, String, String> typed =
                (String a, String b) -> a + "-" + b;

        System.out.println(noArgs.get());
        System.out.println(concise.apply("java"));
        System.out.println(singleVar.apply("  OK  "));
        System.out.println(sum.apply(7, 5));
        System.out.println(annotated.apply("  safe  "));
        System.out.println(typed.apply("left", "right"));
    }
}
```

Compile and run with JDK 11 or later (the `--release 11` option checks Java 11 compatibility):

```bash
javac --release 11 LambdaVarRulesDemo.java
java LambdaVarRulesDemo
```

Exact output:

```text
ready
JAVA
OK
12
safe
left-right
```

Explanation: `noArgs` uses `()`; `concise` has a single bare name so parentheses can be omitted; `singleVar` requires parentheses; `sum` uses `var` consistently; `annotated` shows `var` supporting modifiers/annotations; `typed` shows explicit declarations are also valid. The `String.strip()` method is available in Java 11+.

## 6. Invalid Declarations and How to Fix Them

The lines below are **standalone error examples**, intentionally non-compilable. They assume `java.util.function.Function` and `BiFunction` are imported:

| Invalid Declaration | Why Is It Wrong? | How to Fix |
| --- | --- | --- |
| `Function<String,String> f = var x -> x.strip();` | `var` is missing parameter parentheses. | `(var x) -> x.strip()` or `x -> x.strip()` |
| `BiFunction<Integer,Integer,Integer> f = (var a, b) -> a + b;` | Mixes `var` and a bare name. | `(var a, var b) -> a + b` |
| `BiFunction<Integer,Integer,Integer> f = (a, var b) -> a + b;` | Mixes a bare name and `var`. | `(a, b) -> a + b` |
| `BiFunction<Integer,Integer,Integer> f = (var a, int b) -> a + b;` | Mixes inferred and explicit types. | `(int a, int b) -> a + b` or both `var` |
| `BiFunction<Integer,Integer,Integer> f = (int a, var b) -> a + b;` | Mixes explicit type and `var`. | `(int a, int b) -> a + b` or both `var` |
| `Function<String,String> f = (var x,) -> x.strip();` | Trailing comma at the end of the list. | `(var x) -> x.strip()` |
| `Function<String,String> f = ((var x)) -> x.strip();` | Extra layer of parentheses around parameter declaration. | `(var x) -> x.strip()` |
| `Function<String[],Integer> f = (var values[]) -> values.length;` | Cannot append `[]` after the name of a parameter declared with `var`. | `(var values) -> values.length` |
| `Function<String[],Integer> f = (var... values) -> values.length;` | `var` cannot be used as the type of a varargs declaration. | `(String[] values) -> values.length` or `(String... values) -> values.length` |
| `Function<String,String> f = (final x) -> x.strip();` | The `final` modifier requires `var` or an explicit type. | `(final var x) -> x.strip()` |
| `BiFunction<Integer,Integer,Integer> f = (var x, var x) -> x;` | Two parameters have the same name. | Rename one, e.g., `(var x, var y) -> x` |
| `var f = (var x) -> x.strip();` | A lambda needs a target type to infer parameters; a standalone `var` variable provides no target type. | `Function<String,String> f = (var x) -> x.strip();` |

**Distinguishing syntax errors from type errors:** `(var values)` is completely valid when the inferred type is an array, for example `Function<String[], Integer> size = (var values) -> values.length;`. The error lies in writing `values[]` or `var...` in the declaration, not in whether `var` can infer an array type.

Even with valid syntax, the lambda must still match the functional interface's signature: parameter count, parameter types, return type, and checked exceptions. For example, `Function<String, Integer> length = (var s) -> s.length();` is valid because `s` is inferred as `String` and the body returns `int` (boxed into `Integer`).

## 7. Quick Checklist When the Compiler Reports an Error

1. **Count parameters:** zero parameters use `()`; a single bare name may omit parentheses; all `var` cases and two or more parameters use `(...)`.
2. **Check the entire list:** if `var` is chosen, every parameter must have `var`; do not mix with bare names or explicit types.
3. **Check modifiers:** `final` and annotations belong only in full declarations (`var` or concrete types); annotations need the right target.
4. **Check structure:** no trailing commas, extra nested parentheses, duplicate names, `var name[]`, or `var...`.
5. **Check the target type:** declare the variable with `Function`, `BiFunction`, or the corresponding functional interface; or pass the lambda where the target type is already determined.
6. **Compile with the right version:** `var` in lambda parameters starts in Java 11; the commands in Section 5 use `--release 11` to verify compatibility.

**Note on newer Java versions:** starting in Java 22, `_` can be used as an *unnamed parameter* in a lambda when the parameter name does not need to be referenced. That is a separate feature and does not change the `var`/parenthesis/type-mixing rules above. The runnable examples in this lesson are kept Java 11-compatible.

## 8. Key Takeaways

- `x -> ...` is the single bare-name parameter case where `(...)` may be omitted.
- `(var x) -> ...` is the required syntax when using `var`; `var x -> ...` is invalid.
- Multi-parameter lambdas: **all bare names**, **all `var`**, or **all explicit types**.
- `var` supports annotations and `final` on parameters; types are still inferred from the functional interface.
- A lambda declaration must have a valid target type; `var f = (var x) -> ...` does not provide a target type on its own.

### Reference Documentation

- [OpenJDK JEP 323 — Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323)
- [Java Language Specification, `15.27.1 — Lambda Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27.1)
- [Oracle Java Language Updates — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/20/language/local-variable-type-inference.html)