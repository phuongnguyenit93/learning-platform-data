# Explicit vs. Inferred Parameter Types in Java Lambdas

## Objectives

Lambda expressions, introduced in Java 8 and still widely used in current Java, offer two ways to declare parameters: **explicitly typed** or **implicitly typed** (type-inferred by the compiler). Which to choose depends on the target type, readability, and the Java version you need to support.

After this lesson, you will understand where lambda parameter types come from; write correct syntax for single, multiple, and zero parameters; distinguish valid cases from compilation errors; read the effects of generics and overloads; and know when to use the `var` syntax added in Java 11.

## 1. Where Does the Compiler Get Parameter Types?

A lambda is a way of writing the implementation for the **single abstract method** (SAM) of a **functional interface**. For example:

~~~java
@FunctionalInterface
interface TextLength {
    int lengthOf(String text);
}
~~~

When assigning a lambda to a functional interface:

~~~java
TextLength length = text -> text.length();
~~~

The compiler learns from `lengthOf(String)` that `text` in the lambda has type `String` and the body must produce a value compatible with `int`. Determining types from the **context where the lambda is placed** is called **target typing**.

~~~text
TextLength (functional interface)
  -> int lengthOf(String text) (SAM)
  -> text -> text.length() (lambda)
  -> text has type String at compile time
~~~

Types are inferred at **compile time**, not dynamically chosen at runtime. The compiler relies on the target type, not merely on variable names or operations inside the body alone.

A target type can come from a variable declaration, method parameter, return type, cast expression, or an expression context where Java allows target typing. For example:

~~~java
java.util.function.Function<String, Integer> length =
        s -> s.length();

java.util.function.Predicate<String> nonEmpty =
        s -> !s.isEmpty();

java.util.function.BiFunction<Integer, Integer, Integer> sum =
        (left, right) -> left + right;
~~~

In the first two lambdas, `s` is `String`. In the third lambda, `left` and `right` are `Integer` according to the target type `BiFunction<Integer, Integer, Integer>`.

A lambda **does not have a target type on its own** just because it looks like a function. The following line is invalid even on modern JDKs:

~~~java
// Invalid: compiler does not know the target functional interface yet
// var length = s -> s.length();
~~~

An explicit target type must be declared, such as `Function<String, Integer>` above. Local variable `var` cannot determine a functional interface from a lambda alone.

## 2. Inferred Parameter Types (Implicitly Typed)

When the target type is already clear, parameter type declarations can be omitted:

| Parameter count | Valid syntax | Why |
| --- | --- | --- |
| Zero parameters | `() -> "ready"` | Empty parentheses are required |
| One parameter | `value -> value.length()` | Parentheses can be omitted if writing only the parameter name |
| One parameter | `(value) -> value.length()` | Keeping parentheses is also valid |
| Multiple parameters | `(left, right) -> left + right` | Parentheses and commas are required |

Examples:

~~~java
java.util.function.Function<String, String> upper =
        word -> word.toUpperCase();

java.util.Comparator<String> byLength =
        (left, right) ->
                Integer.compare(left.length(), right.length());
~~~

`Comparator<String>` has the SAM `int compare(String, String)`. Thus the compiler knows `left` and `right` are `String` and checks that the body returns `int`.

You cannot write `left, right -> ...` without parentheses: omitting parentheses applies only to a **single simple parameter with no explicit type**.

## 3. Explicit Parameter Types (Explicitly Typed)

If you want the types visible directly in the lambda, declare them like method parameters:

~~~java
java.util.function.Function<String, Integer> length =
        (String word) -> word.length();

java.util.function.BiFunction<Integer, Integer, Integer> sum =
        (Integer left, Integer right) -> left + right;
~~~

Rules:

1. **With a type, parentheses are required:** `(String word) -> ...` is valid; `String word -> ...` is invalid.
2. **With multiple parameters, all must have explicit types**, e.g. `(String first, String second) -> ...`.
3. The written types must match the parameter types in the target functional interface's function type according to Java rules; you cannot arbitrarily substitute a supertype or subtype.
4. Parameter names are chosen for usage meaning and do not need to match the SAM declaration; however, they must not collide with local variable names already in the enclosing scope.

For example, `Function<String, Integer>` rejects a lambda declaring parameter `Object` instead of `String`:

~~~java
java.util.function.Function<String, Integer> correct =
        (String word) -> word.length();

// Invalid: parameter type Object does not match SAM's String.
// java.util.function.Function<String, Integer> wrong =
//         (Object word) -> word.toString().length();
~~~

Explicit typing is often helpful when types are hard to see, annotations or modifiers are needed on parameters, or the compiler needs help selecting an overload. When the target type is obvious and the body is short, inferred parameters are usually easier to read.

## 4. Do Not Mix Forms Within the Same Lambda

With multiple parameters, you must pick **one consistent form**:

~~~java
// Valid: all inferred from BiFunction<String, String, String>
java.util.function.BiFunction<String, String, String> a =
        (left, right) -> left + right;

// Valid: all explicitly typed
java.util.function.BiFunction<String, String, String> b =
        (String left, String right) -> left + right;

// Invalid: mixing explicit type with inferred type
// java.util.function.BiFunction<String, String, String> c =
//         (String left, right) -> left + right;

// Invalid: mixing inferred type with explicit type
// java.util.function.BiFunction<String, String, String> d =
//         (left, String right) -> left + right;
~~~

The two invalid lines are rejected at **compile time**; this is not merely a style rule. Changing one parameter to an explicit type requires doing the same for all other parameters in the same lambda.

Zero-parameter lambdas are still written `() -> ...`; by the Java Language Specification's definition, a zero-parameter lambda is classified as **explicitly typed** even though there are no parameter types to write.

## 5. Complete Runnable Example on JDK 17+, Compatible with Java 8 Syntax and APIs

Save as **`LambdaParameterTypesDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class LambdaParameterTypesDemo {
    public static void main(String[] args) {
        Function<String, Integer> lengthInferred =
                text -> text.length();

        Function<String, Integer> lengthExplicit =
                (String text) -> text.length();

        BiFunction<Integer, Integer, Integer> sumInferred =
                (left, right) -> left + right;

        BiFunction<Integer, Integer, Integer> sumExplicit =
                (Integer left, Integer right) -> left + right;

        Predicate<String> nonEmpty =
                (String text) -> !text.isEmpty();

        List<String> names =
                new ArrayList<>(Arrays.asList("Binh", "An", "Chi"));

        names.sort((left, right) ->
                Integer.compare(left.length(), right.length()));

        List<String> filtered = names.stream()
                .filter(name -> name.length() >= 3)
                .collect(Collectors.toList());

        System.out.println("inferred=" + lengthInferred.apply("Java"));
        System.out.println("explicit=" + lengthExplicit.apply("Lambda"));
        System.out.println("sum-inferred=" + sumInferred.apply(2, 3));
        System.out.println("sum-explicit=" + sumExplicit.apply(2, 3));
        System.out.println("non-empty=" + nonEmpty.test("OK"));
        System.out.println("sorted=" + names);
        System.out.println("filtered=" + filtered);
    }
}
~~~

Use JDK 17 or newer supporting `--release 8`:

~~~bash
javac --release 8 LambdaParameterTypesDemo.java
java LambdaParameterTypesDemo
~~~

Exact stdout:

~~~text
inferred=4
explicit=6
sum-inferred=5
sum-explicit=5
non-empty=true
sorted=[An, Chi, Binh]
filtered=[Chi, Binh]
~~~

Explanation by target type:

- `Function<String, Integer>` specifies parameter `String` and result `Integer`. `String.length()` returns `int` and is boxed to match `Integer`.
- `BiFunction<Integer, Integer, Integer>` specifies two `Integer` parameters; addition in the body uses unboxing and then boxes the result.
- `List.sort` takes a comparator for `String` elements, so `left` and `right` are inferred to match `String`.
- `Stream<String>.filter` takes a predicate on `String`, so `name` is `String`.
- `lengthInferred` and `lengthExplicit` differ in parameter declaration syntax; they **do not differ in the `Function` contract**.

The example targets a Java 8 baseline to illustrate compatibility; when building real software, use a supported JDK. You do not need to run an outdated runtime just to learn Java 8 syntax.

## 6. Target Type When a Lambda Is a Method Argument

A target type does not have to sit directly to the left of `=`. It can come from the parameter type of a method receiving the lambda.

Save as **`LambdaTargetExample.java`**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Predicate;

public class LambdaTargetExample {
    static long countMatching(List<String> values,
                              Predicate<String> condition) {
        return values.stream().filter(condition).count();
    }

    public static void main(String[] args) {
        List<String> words = Arrays.asList("java", "a", "lambda");
        long count = countMatching(
                words, word -> word.length() >= 4);
        System.out.println(count);
    }
}
~~~

Compile and run:

~~~bash
javac --release 8 LambdaTargetExample.java
java LambdaTargetExample
~~~

Stdout:

~~~text
2
~~~

The compiler determines `word` is `String` because the second parameter of `countMatching` has type `Predicate<String>`, whose SAM is `boolean test(String)`. Thanks to target typing, a lambda can be passed straight into generic APIs without retyping full type names.

**Distinguish two related mechanisms:** the compiler can **infer generic type arguments** of an invocation and can also **infer lambda parameter types** from the functional interface after applying type constraints. They interact with each other, yet you should not deduce a lambda's types solely from a parameter's name or return type.

## 7. Overloads and Ambiguity Errors

When multiple overloads accept different functional interfaces, an inferred lambda may be compatible with more than one choice. The following is **illustrative code**, not a standalone program:

~~~java
@FunctionalInterface
interface StringRule {
    boolean test(String text);
}

@FunctionalInterface
interface IntegerRule {
    boolean test(Integer value);
}

// Suppose there are two overloads:
// void check(StringRule rule) { ... }
// void check(IntegerRule rule) { ... }

// Invalid: body true fits both targets
// check(value -> true);

// Explicit parameter selects StringRule
// check((String value) -> true);

// Or cast to specify the exact target type
// check((StringRule) value -> true);
~~~

With `value -> true`, the body provides no information to rule out either interface. When declaring `(String value)`, the overload taking `IntegerRule` is no longer compatible because its SAM parameter is `Integer`. In harder cases, explicit parameter types might still not resolve ambiguity: check the exact overload signatures or assign the lambda to an explicitly typed variable before passing it.

The error `reference to ... is ambiguous` is an **overload resolution / target typing** issue. Do not fix it with arbitrary casts without checking the API contract you actually intend.

## 8. Java 11 Adds `var` to Lambda Parameters

Since **Java 11**, an additional syntax is available:

~~~java
java.util.function.BiFunction<String, String, String> join =
        (var first, var second) -> first + second;
~~~

Here `var` still receives its type from the functional interface: `first` and `second` are `String` at compile time. It is **not a dynamic type** and does not replace target typing.

| Declaration style | First supported version | Parameter typing |
| --- | --- | --- |
| `(first, second) -> first + second` | Java 8 | Inferred |
| `(String first, String second) -> first + second` | Java 8 | Explicit |
| `(var first, var second) -> first + second` | Java 11 | Still inferred |

`var` rules:

- If one parameter uses `var`, **every other parameter** in the same lambda must also use `var`.
- `(var first, second)` and `(var first, String second)` are both invalid.
- Even a single `var` parameter must be enclosed in parentheses: `(var text) -> ...` is valid; `var text -> ...` is invalid.
- Valid modifiers such as `final var` can be added; one benefit of this syntax is supporting annotations/modifiers while still inferring types.
- Do not confuse the **Java 10** milestone of `var` for **local variables** with the **Java 11** milestone of `var` for **lambda parameters**.

### Runnable Java 11+ Example

Save as **`LambdaVarDemo.java`**:

~~~java
import java.util.function.BiFunction;
import java.util.function.Predicate;

public class LambdaVarDemo {
    public static void main(String[] args) {
        BiFunction<String, String, String> join =
                (var first, var second) ->
                        first.strip() + " " + second.strip();

        Predicate<String> hasText =
                (final var value) -> !value.isBlank();

        System.out.println(join.apply(" java ", " lambda "));
        System.out.println(hasText.test("  "));
    }
}
~~~

Use JDK 17+ to compile against Java 11 APIs:

~~~bash
javac --release 11 LambdaVarDemo.java
java LambdaVarDemo
~~~

Exact stdout:

~~~text
java lambda
false
~~~

This example uses `var` in lambda parameters along with `String.strip()` and `String.isBlank()`, all supported since Java 11. Changing `--release 8` will cause the code **not to compile**. When a project needs Java 8 compatibility, continue using `text -> ...` or `(String text) -> ...` and APIs present in that baseline.

Do not treat the syntax without `var` as obsolete: `text -> ...` remains valid and widely used in modern Java.

## 9. Name Scope and Captured Outer Variables

Lambda parameter names must not conflict with local variables already declared in the enclosing scope:

~~~java
String label = "Java";

// Invalid: lambda parameter has the same name as an outer local variable
// java.util.function.Function<String, String> bad =
//         label -> label.toUpperCase();

// Valid: use a different parameter name
java.util.function.Function<String, String> good =
        text -> label + " " + text;
~~~

Outer local variables used by a lambda such as `label` must be `final` or **effectively final**, meaning they are never reassigned after initialization. This rule is the same whether you use inferred, explicit, or `var` parameters. Do not confuse it with reassigning a parameter **inside** the lambda; in practice, avoid reassigning parameters unless genuinely necessary.

## 10. Which Syntax Should You Use?

| Situation | Style to consider | Reason |
| --- | --- | --- |
| Short lambda, clear target type | `item -> item.getName()` | Less type repetition, readable |
| Comparator with clear generic type | `(left, right) -> ...` | Parameters are already decided by the SAM |
| Want data type visible immediately | `(String text) -> ...` | Clear at the lambda call/reading site |
| Compiler reports ambiguous overload | `(String text) -> ...` or target cast | Can clarify the function type |
| Using modifiers/annotations with inference, Java 11+ | `(final var text) -> ...` | Supports declaration modifiers while inferring type |
| Need `--release 8` compatibility | `text -> ...` or `(String text) -> ...` | Lambda `var` did not exist yet |

Prioritize making the **target type easy to recognize**. If a lambda is long or hard to read, extract it into a variable with an explicit `Predicate<String>`/`Function<String, R>`/`Comparator<T>` type, give the variable a meaningful name, and write explicit parameter types only when they help the reader.

## 11. Common Mistakes and How to Fix Them

1. **Forgetting parentheses with explicit types:** `String text -> ...` is wrong; write `(String text) -> ...`.
2. **Mixing typed and inferred parameters:** `(String a, b)` is wrong; choose `(a, b)` or `(String a, String b)`.
3. **Mistaking `var` for a Java 8 feature:** `(var a, var b)` exists only from Java 11 onward.
4. **Mixing `var` with other forms:** `(var a, String b)` and `(var a, b)` both fail to compile.
5. **Missing target type:** `var fn = x -> ...` lacks the functional interface the compiler needs.
6. **Explicit type mismatch with SAM:** `(Object x)` cannot replace `(String x)` for `Function<String, ...>`.
7. **Using raw generics:** `Function` without `<T, R>` loses type information; use concrete generic type arguments.
8. **Multiple matching overloads:** the compiler may not pick automatically; check signatures and clarify the target type.
9. **Confusing capture with inference:** effectively final governs outer local variables used by a lambda, not how parameter types are inferred.

When encountering a compilation error, check in order: target functional interface -> SAM signature -> parameter count and declaration form -> actual data types -> body content -> Java level of `--release`.

## 12. Self-Check Exercises

1. Convert `Predicate<String> valid = text -> text.length() > 2;` to the explicitly typed parameter form.
2. Given `BiFunction<Integer, Integer, Integer> multiply = (a, b) -> a * b;`, where does the compiler infer the types of `a` and `b` from?
3. Why is `(String left, right) -> left + right` invalid? Write valid versions for both styles.
4. Can `(var text) -> text.length()` be used with `--release 8`? Why or why not?
5. Why can `value -> true` be ambiguous when passed to two overloads taking `StringRule` and `IntegerRule`? Write ways to specify the target type clearly.
6. Why is `var formatter = x -> x.toString();` invalid? How does declaring `Function<String, String>` solve it?

**Passing criteria:** You can explain target typing, write typed and inferred parameters correctly, recognize Java 11 `var` syntax, diagnose compile-time errors, and choose the style appropriate for your project's Java version.

## Official Documentation

- Java Language Specification (Java SE 26), §15.27 Lambda Expressions, especially §15.27.1 and §15.27.3: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html
- Oracle Java Language Changes for Java SE 11 and JEP 323: https://docs.oracle.com/en/java/javase/11/language/java-language-changes-release.html
- Oracle Local Variable Type Inference (`var` rules with lambdas): https://docs.oracle.com/en/java/javase/20/language/local-variable-type-inference.html
- Oracle Java 8 Tutorial, Lambda Expressions and Target Typing (historical source on Java 8 feature): https://docs.oracle.com/javase/tutorial/java/javaOO/lambdaexpressions.html

When building new software, read the specification of a currently supported JDK; use Java 8 sources only to confirm **historical milestones and compatibility baselines** of the original syntax. Both parameter declaration styles continue to be valuable in modern Java.
