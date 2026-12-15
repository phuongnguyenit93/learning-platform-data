# `var` in Lambdas: Type Inference Does Not Make Variables Dynamically Typed

## 1. Meaning of `var` in Lambda Parameters

Starting from Java 11, lambda parameters can be declared with `var`, such as `(var text) -> text.length()`. This is **static type inference**: the compiler determines the type of `text` at compile time, and then checks assignments, operations, and method calls against that type.

`var` does **not** mean "any type", is not synonymous with `Object`, and does not cause a parameter to change type across calls. Every lambda expression must have a **target type** that is a functional interface; the single abstract method of that interface supplies the parameter types for the lambda.

The `var` syntax for local variables was introduced in Java 10; specifically, `var` **in lambda parameter lists** was added in Java 11. Both remain supported in modern Java versions.

## 2. Where Is the Type Inferred From?

Consider three equivalent forms:

```java
Function<String, Integer> a = (String text) -> text.length();
Function<String, Integer> b = text -> text.length();
Function<String, Integer> c = (var text) -> text.length();
```

In all three cases, `Function<String, Integer>` provides the contract `Integer apply(String text)`. Therefore, `text` has **static type `String`**, and the `int` result of `text.length()` is boxed into `Integer`. Writing `var` only changes the syntactic representation, not the type contract.

Conceptually, the compiler performs these steps:

1. Identifies the target functional interface from the assignment, method parameter, or context requiring the lambda.
2. Extracts the parameter types of the corresponding abstract method (after resolving generic type arguments).
3. Assigns those **compile-time fixed** types to the parameters written with `var`.
4. Checks the lambda body and return value type against the functional interface's contract.

For example, in `BiFunction<Integer, Integer, Integer>`, the expression `(var left, var right) -> left + right` has `left` and `right` with static type `Integer`; the `+` operator performs unboxing and the result is boxed to match the return type. No step turns `left` or `right` into a dynamically typed variable.

## 3. Runnable Java Example

Save the program as **`VarLambdaStaticType.java`**:

```java
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Predicate;

public class VarLambdaStaticType {
    public static void main(String[] args) {
        Function<String, Integer> length =
                (var text) -> text.length();

        BiFunction<Integer, Integer, Integer> sum =
                (var left, var right) -> left + right;

        Predicate<String> hasVisibleText =
                (var text) -> !text.isBlank();

        System.out.println(length.apply("Java 11"));
        System.out.println(sum.apply(4, 6));
        System.out.println(hasVisibleText.test("   "));
    }
}
```

Compile and run with JDK 17 or later (the code only uses features from Java 11):

```bash
javac VarLambdaStaticType.java
java VarLambdaStaticType
```

Exact output:

```text
7
10
false
```

Explanation: `length` takes `String`, so `text.length()` is valid and `"Java 11"` has length 7 characters. `sum` takes two `Integer` values and computes `4 + 6 = 10`. `hasVisibleText` takes `String`; a whitespace-only string has `isBlank() == true`, so the negated expression returns `false`. Even though `var` is written in each, the type of every parameter is determined from the functional interface of that specific lambda.

## 4. Cases Still Rejected at Compile Time

The following snippets are **intentionally invalid** to illustrate type errors; do not put them into the runnable program above.

**Cannot assign a value of a different type to a lambda parameter:**

```java
Function<String, Integer> wrong = (var text) -> {
    text = 123; // Compile error: text has type String, cannot accept int.
    return text.length();
};
```

Despite using `var`, the variable `text` is still `String`. You may assign *another `String`* to it if it is not declared `final`; doing so does not change its type either.

**Different target types yield different sets of valid methods:**

```java
Function<Object, Integer> wrong = (var value) -> value.length();
// Compile error: Object does not declare a length() method.
```

An actual object at runtime might be a `String`, but the compiler checks `value` against its declared/inferred type `Object` rather than guessing the type based on runtime values. If `String`-specific operations are truly needed on an `Object`, the program must check the type or use an appropriate interface/API.

**A lambda needs a target type:**

```java
var fn = (var text) -> text.length();
// Compile error: the lambda expression alone does not supply
// a target functional interface to infer types for fn and text.
```

Write `Function<String, Integer> fn = (var text) -> text.length();` to provide the target type. This rule also applies when `var` is not written on the parameter.

## 5. Syntax Rules to Remember

- When **one** lambda parameter uses `var`, **all** parameters in the same list must use `var`: `(var x, var y) -> x + y` is valid; `(var x, y)` and `(var x, Integer y)` are invalid.
- With `var`, parentheses are required around the parameter list, even with a single parameter: `(var text) -> text.length()`.
- The `final` modifier can be used on parameters written with `var`, such as `(final var text) -> text.length()`; in that case, the parameter cannot be reassigned. The `var` syntax also allows placing valid annotations on parameters when needed.
- `var` does not replace return types, field types, or places where Java requires an explicit type. In a lambda context, type inference relies on the functional interface; it does not create a "dynamic" parameter kind.

## 6. How to Apply and Common Mental Mistakes

Read `Function<String, Integer> formatter = (var s) -> s.length();` as if `(String s)` had been written. When diagnosing errors, **look at the target type first**, then check the API and the lambda body's return type. If the target type is `Function<Object, Integer>`, you cannot call `s.length()` merely hoping the runtime object will be a `String`.

You can use `var` to keep parameter declaration styles consistent and add annotations/modifiers when needed. If you only want fewer characters, implicit lambda syntax like `s -> s.length()` suffices. When clarity outweighs brevity, explicitly writing `(String s)` is also completely valid.

**Takeaway:** `var` in lambdas is a way to ask the compiler to **infer types at compile time** from the functional interface. Java remains a statically typed language; a parameter does not become dynamically typed just because the type name is omitted in the syntax.