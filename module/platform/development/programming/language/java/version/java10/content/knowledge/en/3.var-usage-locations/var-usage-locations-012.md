# Distinguishing Java 10 Local `var` from `var` in Lambda Parameters Since Java 11

**Topic:** Where `var` can be used. This lesson focuses on two features still supported in modern Java: *local-variable type inference* from Java 10 (JEP 286) and `var` syntax for lambda parameters from Java 11 (JEP 323). The complete examples at the end are verified using the Java compiler with `--release 10`, `--release 11`, or `--release 17` respectively.

## 1. Same `var` Keyword, Two Different Roles

In both cases, `var` represents a type **determined by the compiler at compile time**, without creating variables whose type changes arbitrarily at runtime. The key difference lies in the **declaration location and the source used for type inference**.

| Criterion | `var` for Local Variables (Java 10+) | `var` in Lambda Parameter Lists (Java 11+) |
| --- | --- | --- |
| Where it appears | Local variable declarations in blocks, `for`/`for-each` loops, `try-with-resources` resource declarations | Parameter list of a lambda expression |
| Typical form | `var size = names.size();` | `(var name) -> name.length()` |
| Where does the type come from? | From the **initializer expression** on the right-hand side of assignment at declaration (or the source expression of `for-each`) | From the **target type**, which is a functional interface—specifically its single abstract method signature |
| Does it need an inline initializer expression? | Yes, for ordinary local variable declarations: `var n = 3;` | No initializer value is written for parameters; values are passed when the lambda is invoked |
| First supported in | Java 10 | Java 11 |
| Runtime behavior | Identical to a local variable declared with an explicit type | Identical to a lambda declaring parameters via standard type inference |
| Practical value | Reduces repetition of types already obvious from the initializer | Keeps parameter syntax uniform, allowing annotations or modifiers like `final` alongside type inference |

Comparison example:

~~~java
var count = 3;  // local variable; compiler infers int from 3

java.util.function.Function<String, Integer> length =
        (var text) -> text.length();
// text is a lambda parameter; compiler infers String from Function<String, Integer>
~~~

These are **two illustrative lines placed inside a method**. The first line is valid from Java 10; the second requires Java 11 or higher. `var` in the second line does not infer `text`'s type from `text.length()`; `String` is already determined by `Function<String, Integer>`.

## 2. Java 10: `var` Declaring Local Variables

### Valid Locations

~~~java
var total = 10;                    // local variable; type int
var title = "Java";                // local variable; type String
var names = java.util.List.of("An", "Binh"); // type List<String>

for (var i = 0; i < 3; i++) {     // for loop initialization variable
    System.out.println(i);
}
for (var name : names) {           // for-each loop variable
    System.out.println(name);
}
~~~

This is an **illustrative snippet** suitable inside a method. Java 10 also supports `var` when **declaring** resources in `try-with-resources`, such as `try (var reader = Files.newBufferedReader(path)) { ... }` when types and required exceptions are handled properly. With `var`, the inferred type remains static and cannot change across assignments.

### Runnable Example at the Java 10 Language Level

Save with the exact name **`Java10LocalDemo.java`**:

~~~java
import java.util.function.Function;

public class Java10LocalDemo {
    public static void main(String[] args) {
        var base = 10;

        Function<String, Integer> measure = text -> {
            var length = text.length();
            return length + base;
        };

        System.out.println(measure.apply("abc"));
    }
}
~~~

Compile and run with a modern JDK supporting `--release 10`:

~~~bash
javac --release 10 Java10LocalDemo.java
java Java10LocalDemo
~~~

Stdout:

~~~text
13
~~~

Here `base` and `length` are both **local variables** declared with `var`; `length` sits inside the **lambda body**. That has been valid since Java 10 because `length` is not a *lambda parameter*. The parameter `text` uses the inferred-type syntax `text -> ...`, which already existed before Java 10.

`base` is captured by the lambda from its enclosing scope. Because it is never reassigned, it is *effectively final*; writing `var` does not change that rule.

### Restrictions That Still Apply

- Do not use `var` as a field type, method return type, regular method parameter type, or constructor parameter type.
- Declaring `var item;` without an initializer is invalid; `var item = null;` is also invalid because no suitable type can be inferred.
- A standalone lambda expression provides no target type for `var f = x -> x + 1;` or `var f = (var x) -> x + 1;`. A functional interface must be provided, such as `java.util.function.IntUnaryOperator f = x -> x + 1;`.
- `var total = 10;` is inferred as `int`. The statement `total = "ten";` causes a compile-time type error.

## 3. Java 11: `var` for Lambda Parameters

Java 11 extended **implicitly typed lambda parameter** syntax so `var` can be written right on parameters. This form does not create a local variable inferred from an initializer like Java 10 does.

With a functional interface:

~~~java
java.util.function.BiFunction<Integer, Integer, Integer> add =
        (var a, var b) -> a + b;
~~~

The compiler infers `a` and `b` as `Integer` from the signature `BiFunction<Integer, Integer, Integer>`. Values for both parameters are passed only when `add.apply(...)` is called. `var` represents an **inferred parameter type**, not a new type, and does not make the lambda dynamically typed.

The three declarations below are semantically equivalent for this lambda:

~~~java
java.util.function.BiFunction<Integer, Integer, Integer> sum1 =
        (a, b) -> a + b;                         // inferred, without var
java.util.function.BiFunction<Integer, Integer, Integer> sum2 =
        (var a, var b) -> a + b;                 // Java 11+
java.util.function.BiFunction<Integer, Integer, Integer> sum3 =
        (Integer a, Integer b) -> a + b;         // explicit type declaration
~~~

This is an **illustrative snippet** suitable inside a method. `sum1` and `sum2` are two ways of using inferred-type parameters. In `sum3`, the types are explicitly written. None of these choices change the computation result in the example.

**Mandatory syntax when using `var`:** the parameter list must be enclosed in parentheses, even with a single parameter: `(var text) -> text.length()`. The syntax `var text -> ...` is invalid.

### Runnable Example at the Java 11 Language Level

Save with the exact name **`Java11LambdaDemo.java`**:

~~~java
import java.util.function.BiFunction;

public class Java11LambdaDemo {
    public static void main(String[] args) {
        var offset = 10;
        BiFunction<Integer, Integer, Integer> add =
                (var a, var b) -> a + b + offset;

        System.out.println(add.apply(2, 3));
    }
}
~~~

Compile and run:

~~~bash
javac --release 11 Java11LambdaDemo.java
java Java11LambdaDemo
~~~

Stdout:

~~~text
15
~~~

`offset` is a **Java 10-style local `var`**; `a` and `b` are **Java 11-style lambda parameter `var`s**. A single program can use both when compiled with Java 11 or higher. `offset` is *effectively final*, so the lambda is allowed to capture it.

If you compile this exact code with `javac --release 10 Java11LambdaDemo.java`, the compiler rejects `var` in the **lambda parameters** because that capability did not exist in Java 10. That rejection concerns only the parameter-position syntax; `var offset = 10;` remains valid Java 10 code.

## 4. Why Need `var` on Lambda Parameters When Types Are Already Inferred?

When no annotations or modifiers are needed, `text -> text.length()` is typically concise and clear. Java 11 added `var` so parameters can **both have inferred types and carry annotations or modifiers** using typed-parameter syntax. For example, `(@Tagged var text) -> ...` and `(final var text) -> ...` are both valid once the `Tagged` annotation is defined and used with an appropriate target.

Save **`VarVsLambdaDemo.java`** to see both kinds of `var` in one Java 17+ program:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Function;

public class VarVsLambdaDemo {
    @Target(ElementType.PARAMETER)
    @interface Tagged {}

    public static void main(String[] args) {
        var words = List.of("Java", "var", "lambda");
        var total = words.size();
        System.out.println("local-size=" + total);

        for (var word : words) {
            if (word.length() == 3) {
                System.out.println("local-item=" + word);
            }
        }

        Function<String, Integer> length = (var text) -> text.length();
        System.out.println("len=" + length.apply("Java"));

        BiFunction<Integer, Integer, Integer> add =
                (@Tagged var left, @Tagged var right) -> left + right;
        System.out.println("sum=" + add.apply(2, 5));

        Function<String, String> decorate =
                (final var value) -> "[" + value + "]";
        System.out.println("decorated=" + decorate.apply("ok"));

        Function<String, Integer> bodyLocal = text -> {
            var n = text.length();
            return n * 2;
        };
        System.out.println("body-local=" + bodyLocal.apply("abc"));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 VarVsLambdaDemo.java
java VarVsLambdaDemo
~~~

Stdout:

~~~text
local-size=3
local-item=var
len=4
sum=7
decorated=[ok]
body-local=6
~~~

Breakdown by group:

1. `words`, `total`, `word`, and `n` are inferred from initializers or an iteration source: **local `var`** (available since Java 10). `n` is inside a lambda body, yet it is still a local variable.
2. `text` in `(var text)`, `left` and `right` in `(@Tagged var ...)`, and `value` in `(final var value)` are **lambda parameters** (`var` syntax available since Java 11). Their types come from `Function` or `BiFunction`.
3. `@Tagged` is an illustrative annotation declared by the program with `@Target(ElementType.PARAMETER)`. Parameter annotations do not automatically insert null checks, alter types, or change runtime output.
4. `final var value` illustrates a valid modifier. For ordinary lambdas, `final` is unnecessary without a clear reason; the keyword forbids reassigning the parameter inside the lambda body.

The example uses Java 17 as the compilation target to ensure compatibility on modern Java environments; the lambda parameter `var` syntax itself has existed since Java 11.

## 5. No-Mixing Rules and Compile-Time Errors

### Uniform Parameter List Rule

When a lambda has multiple parameters, **do not mix** `var` with explicitly typed parameters or untyped parameters. The snippets below are **intentionally invalid** and serve only to recognize errors:

~~~java
// BiFunction<Integer, Integer, Integer> bad1 = (var a, Integer b) -> a + b;
// BiFunction<Integer, Integer, Integer> bad2 = (var a, b) -> a + b;
// Function<String, Integer> bad3 = var text -> text.length();
// var bad4 = (var text) -> text.length();
~~~

- `bad1`: cannot mix `var` with an explicit `Integer` type in the same parameter list.
- `bad2`: cannot mix a `var` parameter with an untyped parameter.
- `bad3`: a parameter with `var` must be enclosed in parentheses.
- `bad4`: a local `var` variable requires an initializer with a definite type, whereas a standalone lambda requires a functional interface as its target type.

Corresponding fixes (illustrative snippet inside a method, assuming `Function` and `BiFunction` are imported):

~~~java
BiFunction<Integer, Integer, Integer> ok1 = (var a, var b) -> a + b;
BiFunction<Integer, Integer, Integer> ok2 = (a, b) -> a + b;
Function<String, Integer> ok3 = (var text) -> text.length();
Function<String, Integer> ok4 = text -> text.length();
~~~

You can also write all parameters with explicit types if truly needed, such as `(Integer a, Integer b) -> a + b`.

### Easy-to-Misunderstand Points

| Misconception | Reality |
| --- | --- |
| `var` in lambdas has existed since Java 10 because `var` was introduced in Java 10 | `var` inside a **lambda body** as a local variable is valid from Java 10; `var` in the **parameter list** requires Java 11+ |
| `(var x)` infers its type from how `x` is used in the lambda body without context | The lambda must have a **target functional interface**; the interface signature supplies the parameter type |
| `var` lets `x` change types while the lambda executes | The static type is fixed; type errors are still caught at compile time |
| `var` in lambdas substitutes for `var` in regular method parameters | Regular method parameters must state types; the exception is syntax specific to lambdas since Java 11 |
| You must use `var` in every new lambda | `x -> ...` or `(x, y) -> ...` remains valid and is often the simpler choice |
| You can mix `var`, explicit types, and inferred types in one lambda | Syntax must be uniform across valid forms, never mixed like `bad1`/`bad2` |
| `var` automatically lets a lambda capture a reassigned variable | Capturing still requires outer local variables to be `final` or *effectively final* |

## 6. Choosing the Right Style in Real Projects

- **Use local `var`** when the initializer clearly shows the type or when long type names cause needless repetition. If the inferred type is surprising, use an explicit type for better readability.
- **Use untyped lambda parameters** like `name -> name.trim()` when short, clear, and no annotations or modifiers are needed.
- **Use `(var name)` on lambda parameters** when annotations, `final`, or team style consistency are needed. Adding `var` yields no performance benefit.
- **Use explicit lambda parameter types** when it aids comprehension or resolves a case where inferred declarations do not fit.
- **Check your project's Java level:** if configured for Java 10, local `var` is allowed while `(var x) -> ...` must be avoided; from Java 11 onward, both forms are supported. For Java 17+ codebases, all examples in this lesson apply.

A quick memory rule: **local `var` reads its type from the initializer value; `var` in lambda parameters reads its type from the target functional interface**. The keyword is identical, yet the valid positions and supported Java releases differ.

## 7. Self-Check

1. Why can `var length = text.length();` inside a lambda body run on Java 10, whereas `(var text) -> text.length()` had to wait until Java 11?
2. In `Function<String, Integer> f = (var s) -> s.length();`, where does the type of `s` come from?
3. Why is `(var a, Integer b) -> a + b` invalid?
4. What is needed to make `var operation = x -> x + 1;` valid?
5. Are annotations or `final` mandatory on lambda parameters?

**Answers:** (1) `length` is a local variable, while `text` is a lambda parameter; (2) from the `String` type argument of `Function<String, Integer>`; (3) it mixes two parameter declaration styles; (4) provide a target functional interface type, e.g., `IntUnaryOperator operation = x -> x + 1;`; (5) no, they are only used when specifically needed.
