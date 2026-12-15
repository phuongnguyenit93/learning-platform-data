# Rule for Using `var` on All Parameters of the Same Lambda (Java 11+)

## 1. Core Rule

Starting from Java 11 (JEP 323), Java allows writing `var` on **lambda expression parameters**. When a lambda has multiple parameters, **if `var` is used for one parameter, `var` must be used for all remaining parameters in that same lambda**. You must not mix `var` with untyped parameters or with explicitly typed parameters.

For example, with a suitable functional interface:

~~~java
(a, b) -> a + b                    // VALID: both infer types, without writing var
(var a, var b) -> a + b            // VALID: both write var
(int a, int b) -> a + b            // VALID: both declare type int

(var a, b) -> a + b                // INVALID: var mixed with an untyped parameter name
(a, var b) -> a + b                // INVALID: the reverse is also invalid
(var a, int b) -> a + b            // INVALID: var mixed with an explicit type
(int a, var b) -> a + b            // INVALID: the reverse is also invalid
(int a, b) -> a + b                // INVALID: explicit type mixed with an untyped parameter
~~~

The lines marked **INVALID** are compile-error examples, not code permitted in a runnable program. Whether the parameter count is two, three, or more, the consistency rule applies to **the entire parameter list of a single lambda**.

**Scope of the rule:** "the same lambda" refers to the parameter list to the left of `->` for that lambda. Other lambdas, including nested lambdas inside, have their own parameter lists and styles; there is no rule forcing every lambda in the same method to use `var` uniformly.

## 2. Why Does Java Require Uniformity?

A lambda in Java is assigned a **target type**, typically a functional interface with exactly one abstract method (SAM). From that method's signature, the compiler knows the lambda's parameter types.

There are three consistent ways to write it:

| Declaration Style | Example | Where Do Parameter Types Come From? |
| --- | --- | --- |
| Inferred, without `var` | `(a, b) -> a + b` | From the lambda's target type |
| Inferred, with `var` | `(var a, var b) -> a + b` | Still from the lambda's target type |
| Explicit types | `(int a, int b) -> a + b` | The `int` types written in the parameter list, which must match the target type |

`var` is not a new data type, does not mean parameters have dynamic types, and does not turn parameters into `Object`. In a lambda, `var` merely asks the compiler to **infer static types** from the context. Therefore, given the same target type, `(a, b)` and `(var a, var b)` produce the exact same parameter types and execution semantics.

In terms of language grammar, Java does not allow mixing a list of inferred parameter names with a list of parameter declarations; it also forbids mixing explicitly typed parameters with implicitly typed parameters. Using `var` for all parameters keeps the syntax consistent and allows the compiler to parse the parameter list unambiguously.

## 3. Standalone Runnable Java 11 Example: Three Valid Forms

Create the file **LambdaVarRule.java**:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.IntBinaryOperator;

public class LambdaVarRule {
    public static void main(String[] args) {
        // Every parameter uses var.
        IntBinaryOperator sum =
                (var left, var right) -> left + right;

        // All parameters omit both type and var.
        IntBinaryOperator product =
                (left, right) -> left * right;

        // All parameters specify explicit types.
        IntBinaryOperator difference =
                (int left, int right) -> left - right;

        // Single-parameter lambda: parentheses are required when using var.
        Function<String, Integer> length =
                (var text) -> text.length();

        // BiFunction specifies both parameters have type String.
        BiFunction<String, String, String> join =
                (var first, var second) -> first + " " + second;

        System.out.println("sum=" + sum.applyAsInt(2, 3));
        System.out.println("product=" + product.applyAsInt(2, 3));
        System.out.println("difference=" + difference.applyAsInt(7, 3));
        System.out.println("length=" + length.apply("Java"));
        System.out.println("join=" + join.apply("Java", "11"));
    }
}
~~~

Compile and run with JDK 11 or later (if using a newer JDK, the `--release 11` option verifies Java 11 language/API level compatibility):

~~~bash
javac --release 11 LambdaVarRule.java
java LambdaVarRule
~~~

Exact output:

~~~text
sum=5
product=6
difference=4
length=4
join=Java 11
~~~

**Analysis:**

- `IntBinaryOperator` has the abstract method `int applyAsInt(int, int)`; thus `left` and `right` in the `sum` lambda are both `int`, even though `var` is written.
- `product` uses two untyped parameter names. `difference` declares `int` for both. These are two valid alternatives to `sum`.
- `Function<String, Integer>` makes `text` in `length` have type `String`; calling `text.length()` is type-checked at compile time.
- `BiFunction<String, String, String>` makes both `first` and `second` `String`. `var` does not guess types from the `"Java"` string passed at runtime.

The lambdas above coexist in one method yet **do not need to use the same declaration style**, because the uniformity rule only checks *each individual lambda*.

## 4. Diagnosing and Fixing Mixed-Style Errors

Suppose we have:

~~~java
IntBinaryOperator operation;
~~~

The following assignments all **fail to compile**:

~~~java
operation = (var x, y) -> x + y;
operation = (x, var y) -> x + y;
operation = (var x, int y) -> x + y;
operation = (int x, var y) -> x + y;
operation = (int x, y) -> x + y;
~~~

When encountering this error, choose **one** of the three styles for *both* parameters:

~~~java
operation = (var x, var y) -> x + y;
// or:
operation = (x, y) -> x + y;
// or:
operation = (int x, int y) -> x + y;
~~~

All three are valid for `IntBinaryOperator`. There is no need to change the `x + y` body; the error lies in how the parameter list is declared.

With a three-parameter lambda, writing just one parameter differently is enough to make the whole expression invalid:

~~~java
// INVALID: the third parameter omits var.
(a, b, c) -> a + b + c             // VALID if a matching target type exists
(var a, var b, c) -> a + b + c     // INVALID
(var a, var b, var c) -> a + b + c // VALID if a matching target type exists
~~~

The three-parameter examples above are **illustrative lambda snippets**, not standalone programs. They require a functional interface taking three arguments for which addition is valid.

## 5. Single-Parameter and Zero-Parameter Cases

A lambda with **one parameter** has no other parameter to mix with, yet parenthesis placement still matters:

~~~java
Function<String, Integer> count1 = text -> text.length();       // VALID
Function<String, Integer> count2 = (text) -> text.length();     // VALID
Function<String, Integer> count3 = (var text) -> text.length(); // VALID
Function<String, Integer> count4 = (String text) -> text.length(); // VALID

// INVALID: cannot omit parentheses around a declaration using var.
// Function<String, Integer> count5 = var text -> text.length();
~~~

Only when the single parameter is written as a **bare identifier** (`text -> ...`) can parentheses be omitted. When using `var`, an explicit type, an annotation, or a modifier, the parenthesized form `(var text) -> ...` is required.

A **zero-parameter** lambda uses `() -> ...`; there are no parameters to apply `var` to:

~~~java
Runnable task = () -> System.out.println("done");
~~~

## 6. When Should You Use `var`? Annotations and Modifiers

In many cases, `(x, y)` is shorter and easier to read than `(var x, var y)`. The standout value of `var` syntax in lambdas is allowing **annotations** and **modifiers** such as `final` on parameters while still letting the compiler infer types.

Self-contained example without external annotation libraries. Create the file **LambdaVarAnnotation.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;
import java.util.function.BiFunction;

@Target(ElementType.PARAMETER)
@interface Traced {}

public class LambdaVarAnnotation {
    public static void main(String[] args) {
        BiFunction<String, String, String> combine =
                (@Traced var first, final var second) ->
                        first.trim() + "-" + second.trim();

        System.out.println(combine.apply(" core ", " java "));
    }
}
~~~

Compile and run:

~~~bash
javac --release 11 LambdaVarAnnotation.java
java LambdaVarAnnotation
~~~

Output:

~~~text
core-java
~~~

Here:

- `@Traced` is an example-defined annotation with `@Target(ElementType.PARAMETER)`, attached to parameter `first`. This sample annotation itself **does not automatically log, check for null, or alter the behavior** of the lambda.
- `final var second` is valid: `final` prevents reassigning parameter `second` inside the lambda body; it does not require parameter `first` to also be `final`.
- **Both parameters still use `var`**. Having an annotation on one parameter or `final` on another does not break the uniformity rule.
- If annotations/modifiers are not needed, `(first, second) -> ...` is usually cleaner. If explicit types are desired, write actual types for **all** parameters, such as `(String first, String second) -> ...`.

Note: merely placing an annotation on a parameter does not mean that annotation is processed at runtime; how a library uses an annotation depends on the annotation itself and the corresponding tool/library.

## 7. `var` Still Needs a Target Type; It Does Not Determine the Lambda Type Alone

A lambda has no standalone type to be assigned directly to a local variable also declared with `var`. The compiler must know the target functional interface:

~~~java
// INVALID: no target functional interface to determine the lambda's type.
// var add = (var x, var y) -> x + y;

// VALID: the target type specifies two int parameters and return type int.
IntBinaryOperator add = (var x, var y) -> x + y;
~~~

The difference:

- `var` **to the left** of `=` in a local variable declaration requests inferring the *variable type* from the initializer expression.
- `var` **in a lambda parameter list** requests inferring *parameter types* from an existing functional interface.
- Writing `var` in a lambda does not change the target type, overload resolution, type safety, or Java's type conversion rules.

Do not treat `var` as a way to bypass type mismatch errors. If the lambda body calls a method that does not exist on the inferred parameter type, a compile error still occurs.

## 8. Comparison Table and Common Mistakes

| Case | Valid? | Explanation |
| --- | --- | --- |
| `(x, y) -> ...` | Yes | Two parameters both in inferred form, without `var` |
| `(var x, var y) -> ...` | Yes | Every parameter uses `var` |
| `(String x, String y) -> ...` | Yes, if matching target type | All parameters specify explicit types |
| `(var x, y) -> ...` | No | Mixes `var` and an untyped parameter |
| `(x, var y) -> ...` | No | Still mixes two inference styles |
| `(var x, String y) -> ...` | No | Mixes `var` and an explicit type |
| `(String x, var y) -> ...` | No | Mixes an explicit type and `var` |
| `x -> ...` | Yes | Single bare-name parameter, parentheses optional |
| `(var x) -> ...` | Yes | Single parameter with `var`, parentheses required |
| `var x -> ...` | No | Missing parentheses for `var` parameter declaration |
| `() -> ...` | Yes | Zero-parameter lambda, unrelated to `var` |
| `(@Traced var x, var y) -> ...` | Yes, if annotation is valid | All parameters still have `var` |
| `(final var x, var y) -> ...` | Yes | Modifiers may differ; `var` syntax remains uniform |

**Common mistakes and how to handle them:**

1. **Adding `var` to one parameter and forgetting the others.** Fix the entire list to use `var`, or remove `var` from all parameters.
2. **Wanting to show an explicit type for one parameter while keeping `var` for the rest.** Not allowed; if explicit types are needed, write types for every parameter of the lambda.
3. **Omitting parentheses when a lambda has a single `var` parameter.** Add `(` and `)` around `var paramName`.
4. **Assuming `var` gets its type from arguments passed at runtime.** Types are inferred **at compile time**, from the target functional interface.
5. **Assuming every lambda in the same file must use the same syntax.** Uniformity is only required *within each parameter list*.
6. **Using an annotation and expecting it to execute business logic automatically.** Annotations are metadata; specific effects depend on where they are declared and the tools processing them.

## 9. Checklist When Writing and Reviewing Code

When you see a lambda with `var`, check in order:

1. Is the target functional interface clearly identified with a matching signature?
2. Does **every parameter of this lambda** have `var`?
3. Did you accidentally mix in bare parameter names or explicit types?
4. If the lambda has only one parameter, are the parentheses present?
5. If annotations/`final` are present, are they valid for the corresponding parameters?
6. Are the operations on parameters valid for the types **inferred from the target type**?

Short takeaway: **One lambda, one parameter-list declaration style: all untyped; or all `var`; or all explicit types.** Once `var` is chosen, use `var` for **every parameter of that lambda**.

## Standard References

- [JEP 323 — Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): feature introduced in Java 11.
- [Java Language Specification, Java SE 27, §15.27.1 Lambda Parameters](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.27.1): current rules on lambda parameters, inferred types, and prohibition against mixing declaration forms.
- [Oracle — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): official examples of `var` in lambda parameters.

This lesson focuses on **syntax and type inference rules that remain in effect on current Java versions**; it requires no old APIs, legacy libraries, or preview features.