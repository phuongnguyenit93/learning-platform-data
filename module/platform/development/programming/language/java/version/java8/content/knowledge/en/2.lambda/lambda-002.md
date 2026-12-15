# Lambda Parameter Syntax, Arrow Token, and Body in Java

A lambda expression is a concise way of writing behavior to implement the **single abstract method** of a *functional interface*. Lambda syntax was introduced in Java 8 and remains essential knowledge in modern Java, especially when working with Collections, the Stream API, callbacks, and APIs that accept behavior as arguments.

This lesson explains the three components of a lambda: **the parameter list**, **the arrow token `->`**, and **the body**. Understanding all three helps you read, write, fix compilation errors, and choose the right representation for each data type.

## 1. Basic Structure

```java
(param1, param2, ...) -> expression

(param1, param2, ...) -> {
    // Java statements
}
```

- **Left of `->`**: the input parameter list, matching the parameter count and types of the target abstract method.
- **`->`**: the separator between the parameter list and the executable behavior.
- **Right of `->`**: either **an expression** (*expression body*) or **a block of statements** inside `{ }` (*block body*).
- A lambda requires a **target type** that is a functional interface; a lambda does not define a named method on its own.

For example, `Function<String,Integer>` has the abstract method `Integer apply(String value)`:

```java
Function<String, Integer> length = text -> text.length();
```

`text` is the parameter; `->` connects it to the expression `text.length()`; `String.length()` returns `int` and Java boxes it to `Integer` for the return type. The lambda executes when the program calls `length.apply("Java")`, which yields `4`. The lambda expression itself has no name; `length` is the name of the variable referencing the behavior.

## 2. Parameter List Syntax

### 2.1. Zero Parameters: Always Use `()`

```java
Runnable task = () -> System.out.println("Đã chạy");
Supplier<Integer> answer = () -> 42;
```

`Runnable.run()` takes no parameters and returns `void`; `Supplier.get()` takes no parameters and returns a value. You cannot omit `()` when the parameter list is empty.

### 2.2. One Parameter: Parentheses Can Be Omitted If Un-typed

```java
Function<String, String> upperA = s -> s.toUpperCase();
Function<String, String> upperB = (s) -> s.toUpperCase();
```

The two forms above are equivalent. When the compiler infers the type of a single parameter, `s -> ...` is the concise and common form. If an explicit type or modifier is declared, **parentheses must be used**:

```java
Function<String, String> trim = (String s) -> s.trim();
Function<String, String> trimFinal = (final String s) -> s.trim();
```

`String s -> s.trim()` is a syntax error. There is no return type placed before the parameter list as in a normal method declaration.

### 2.3. Two or More Parameters: `(...)` Is Mandatory

```java
BiFunction<Integer, Integer, Integer> add = (a, b) -> a + b;
Comparator<String> byLength =
        (left, right) -> Integer.compare(left.length(), right.length());
```

Explicit types can be written for **all** parameters:

```java
BiFunction<String, Integer, String> label =
        (String name, Integer age) -> name + ": " + age;
```

`a, b -> a + b` is invalid; you must write `(a, b) -> a + b`. Names like `left` and `right` are merely local parameter names, while the parameter count and types are determined by the interface's abstract method.

### 2.4. Type Inference and Explicit Type Declarations

The compiler infers types from the target functional interface:

```java
Predicate<String> hasText = s -> !s.trim().isEmpty();
// s is inferred as String; the expression returns boolean.

IntUnaryOperator square = (int n) -> n * n;
// n has explicit type int; applyAsInt returns int.
```

Within the same parameter list, do not mix explicitly typed parameters with inferred parameters: `(String first, second) -> ...` is invalid. Choose either `(first, second)` or `(String first, String second)`.

**Still-applicable update:** Java 11+ allows `var` in lambda parameter declarations:

```java
BiFunction<Integer, Integer, Integer> multiply = (var x, var y) -> x * y;
```

All parameters must use `var` if this form is chosen; do not mix `var` with explicit types or inferred parameters. `var` here does not mean the parameter type changes at runtime; the type is still statically inferred from context. The form `(var x, var y)` is **not supported by Java 8**. If a project must compile with `--release 8`, use `(x, y)` or `(Integer x, Integer y)`.

### 2.5. Parameter Count and Types Are Decided by the Functional Interface

| Functional interface | Abstract method | Lambda example | Meaning |
| --- | --- | --- | --- |
| `Runnable` | `void run()` | `() -> doWork()` | No parameters, no return value |
| `Supplier<T>` | `T get()` | `() -> "hello"` | No parameters, returns a result |
| `Consumer<T>` | `void accept(T value)` | `s -> System.out.println(s)` | One parameter, returns `void` |
| `Function<T,R>` | `R apply(T value)` | `s -> s.length()` | One parameter, returns a result |
| `Predicate<T>` | `boolean test(T value)` | `n -> n > 0` | One parameter, returns boolean |
| `BiFunction<T,U,R>` | `R apply(T a, U b)` | `(a, b) -> a + b` | Two parameters, returns a result |
| `IntUnaryOperator` | `int applyAsInt(int x)` | `n -> n * n` | `int` transformation, avoids boxing |

These interfaces belong to the standard Java library that remains in use. `T`, `U`, and `R` are the interface's type parameters, not lambda parameter names. Choosing the interface determines which parameter forms and body forms the compiler allows.

## 3. Role of the Arrow Token `->`

The `->` token marks the boundary between the **parameter declaration** on the left and the **executable behavior** on the right. It is not an assignment, not a comparison operator, and not the `=>` syntax from other languages.

```java
Function<Integer, Integer> twice = x -> x * 2;
BinaryOperator<Integer> add = (a, b) -> a + b;
```

When `twice.apply(5)` is called, parameter `x` holds `5` and the body computes `10`. When `add.apply(3, 4)` is called, `a` and `b` receive their respective values. Each parameter is only in scope inside the lambda body; those parameter names cannot be used outside their declaration scope.

Note the placement of `;`:

```java
Function<Integer, Integer> f = x -> x + 1;
Consumer<String> printer = s -> { System.out.println(s); };
```

On the first line, `;` terminates the **variable declaration statement**; the expression body is `x + 1`. On the second line, `System.out.println(s);` is a statement **inside the block**, while the `;` after `}` terminates the variable declaration statement. When a lambda is passed directly as a method argument, do not add a `;` between the lambda expression and the closing `)`:

```java
List<Integer> result = numbers.stream()
        .map(n -> n * 2)
        .collect(Collectors.toList());
```

The snippet above only illustrates syntax assuming a `numbers` variable of type `List<Integer>` and an import of `java.util.stream.Collectors`; it is not a standalone program.

## 4. Expression Body (*expression body*)

Use an expression body when the behavior needs only a single expression:

```java
Function<String, Integer> length = s -> s.length();
Predicate<Integer> positive = n -> n > 0;
BiFunction<Integer, Integer, Integer> max = (a, b) -> Math.max(a, b);
Consumer<String> log = s -> System.out.println(s);
```

If the functional interface returns a value, the value of the expression is **returned automatically** without writing `return`:

```java
Function<Integer, Integer> valid = x -> x + 1;

// INVALID: return cannot be used directly in an expression body.
// Function<Integer, Integer> invalid = x -> return x + 1;
```

To use `return`, switch to a block body `x -> { return x + 1; }`. A `;` inside a single expression body does not belong to the expression; the `;` at the end of an assignment lies outside the lambda.

**Common pitfall with `void`:** an expression serving as the body of a `void` lambda must be a valid *statement expression*, such as a method invocation, assignment, or increment/decrement. If a method invocation returns a value, that value can still be discarded in a `void` context:

```java
Runnable sayHi = () -> System.out.println("Xin chào");
Runnable discard = () -> System.currentTimeMillis();
Supplier<Long> keep = () -> System.currentTimeMillis();

// INVALID: 42 is not a statement expression allowed for Runnable.
// Runnable invalid = () -> 42;
```

`Runnable` cannot accept a lambda whose single body is a pure computation like `() -> 1 + 2`. For `Supplier<Integer>`, `() -> 1 + 2` is valid because the interface expects a result.

## 5. Block Body (*block body*)

When you need multiple operations, temporary variables, branching, or exception handling, use `{ ... }`:

```java
Function<String, Integer> normalizedLength = text -> {
    String normalized = text.trim();
    int n = normalized.length();
    return n;
};

Consumer<String> printer = text -> {
    String normalized = text.trim();
    System.out.println(normalized);
};
```

These are ordinary Java statements inside the block. The `Function` lambda needs `return n;`; the `Consumer` lambda returns `void`, so it has no return value.

### 5.1. `return` Rules

- **Expression body with a result:** Java uses the expression's value as the result; do not write `return`.
- **Block body with a result:** use `return value;` and ensure **every path that can complete normally** returns a value.
- **Block body returning `void`:** must not `return` a value; `return;` may be used for an early exit.
- A `return` inside a lambda only ends that lambda invocation; it does **not** exit the enclosing method.

```java
Function<Integer, Integer> sign = n -> {
    if (n < 0) {
        return -1;
    }
    if (n == 0) {
        return 0;
    }
    return 1;
};

Consumer<String> printNonBlank = text -> {
    if (text.trim().isEmpty()) {
        return;
    }
    System.out.println(text.trim());
};
```

An invalid example for `Function<Integer,Integer>`: `n -> { if (n > 0) return n; }`. When `n <= 0`, there is a path reaching the end of the block without returning a value. Fix it by adding a `return` for the remaining cases or switching to an expression body that always yields a result.

### 5.2. Choosing an Expression Body vs. a Block Body

The two forms below are equivalent:

```java
Function<Integer, Integer> a = n -> n + 1;

Function<Integer, Integer> b = n -> {
    return n + 1;
};
```

Use an expression body for short, readable logic. Use a block when multiple statements or conditions are needed. Avoid wrapping a single expression in `{ return ...; }` if it adds no clarity.

## 6. Complete, Compilable, and Runnable Java Example

Save the file as **`LambdaSyntaxDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import java.util.function.Predicate;
import java.util.function.Supplier;

public class LambdaSyntaxDemo {
    public static void main(String[] args) {
        // No parameters; expression body returns String.
        Supplier<String> greeting = () -> "Xin chào";

        // One inferred parameter; int is boxed to Integer.
        Function<String, Integer> length = text -> text.length();

        // Two inferred parameters.
        BiFunction<Integer, Integer, Integer> add = (a, b) -> a + b;

        // One explicitly typed parameter.
        Predicate<String> hasText = (String text) -> !text.trim().isEmpty();

        // Block body with multiple branches and a return value.
        IntUnaryOperator sign = n -> {
            if (n < 0) {
                return -1;
            }
            if (n == 0) {
                return 0;
            }
            return 1;
        };

        // Block returning void, with a local variable.
        Consumer<String> printClean = message -> {
            String cleaned = message.trim();
            System.out.println(cleaned);
        };

        System.out.println(greeting.get());
        System.out.println(length.apply("Java"));
        System.out.println(add.apply(3, 4));
        System.out.println(hasText.test("   "));
        System.out.println(sign.applyAsInt(-9));
        System.out.println(sign.applyAsInt(0));
        System.out.println(sign.applyAsInt(9));
        printClean.accept("  Lambda đang chạy  ");

        List<String> words =
                new ArrayList<>(Arrays.asList("a", "pear", "kiwi"));
        words.sort((left, right) ->
                Integer.compare(left.length(), right.length()));
        System.out.println(words);
    }
}
```

Run with JDK 17+; all example code is also Java 8 compatible:

```bash
javac LambdaSyntaxDemo.java
java LambdaSyntaxDemo
```

Exact stdout:

```text
Xin chào
4
7
false
-1
0
1
Lambda đang chạy
[a, pear, kiwi]
```

Explanation: `length.apply("Java")` is `4`; `add.apply(3,4)` is `7`; a whitespace-only string becomes empty after `trim()`, so `hasText.test("   ")` is `false`. The `sign` lambda returns `-1`, `0`, `1` based on input. `printClean` strips leading and trailing whitespace. `List.sort` uses a length comparator; `"pear"` and `"kiwi"` both have length 4 and keep their original relative order because this List sort is stable.

## 7. Type Context, Variable Scope, and Exceptions

### 7.1. A Lambda Must Have a Functional Interface as Its Target Type

A lambda cannot infer an arbitrary object type solely from `->`. The target type is supplied by an assignment, a method parameter, a method return type, or a valid cast:

```java
Function<Integer, Integer> inc = n -> n + 1;
Runnable task = () -> System.out.println("Run");
```

`var inc = n -> n + 1;` is invalid because there is no functional interface for the compiler to know the type of `n` and the result. `Object obj = () -> 1;` is also invalid because `Object` is not a functional interface. When a method call has multiple overloads accepting compatible functional interfaces, Java may report ambiguity; declaring the lambda in a variable with an explicit interface type before passing it is a simple fix.

### 7.2. Parameter Name Scope and Local Variable Capture

```java
int limit = 10;
Predicate<Integer> greater = value -> value > limit;
```

`value` is the lambda parameter; `limit` is a local variable captured from the enclosing scope. A lambda parameter cannot be declared with the same name as a local variable or parameter still in the enclosing scope; you cannot rename `value` to `limit` in this example.

A captured local variable must be `final` or **effectively final**: never reassigned after definite assignment. For example, adding `limit = 20;` after creating the lambda will prevent the code from compiling. That does not forbid mutating the state of an object referenced by the captured variable; however, side effects must be evaluated if the lambda executes concurrently.

Inside a lambda, `this` (in an instance context) refers to the enclosing class object; it does not point to a separate lambda instance as often misunderstood from anonymous classes. `return` inside a lambda only exits the lambda body.

### 7.3. Checked Exceptions

A lambda body must conform to the `throws` declaration of the target abstract method. For example, `Function.apply` does not declare `IOException`, so an unhandled `IOException` cannot be thrown directly from the body. Handle the exception meaningfully or use a functional interface with an appropriate `throws` contract when the application genuinely requires it. Do not swallow errors and return a fake result as if processing succeeded.

## 8. Common Mistakes and How to Fix Them

The "Incorrect" examples below are for learning to spot errors, not code to run:

| Incorrect | Correct | Reason |
| --- | --- | --- |
| `x, y -> x + y` | `(x, y) -> x + y` | Two parameters require `(...)`. |
| `String s -> s.length()` | `(String s) -> s.length()` | Typed parameter requires parentheses. |
| `(String a, b) -> a + b` | `(String a, String b) -> a + b` or `(a, b) -> a + b` | Do not mix explicit types with type inference. |
| `() => 1` | `() -> 1` | Java uses `->`, not `=>`. |
| `x -> return x + 1` | `x -> x + 1` or `x -> { return x + 1; }` | `return` only appears as a statement inside a block. |
| `x -> { x + 1; }` | `x -> { return x + 1; }` | `x + 1;` is not a valid statement expression. |
| `() -> 42` assigned to `Runnable` | `() -> System.out.println(42)` | `Runnable.run()` returns `void`; literal `42` is not a statement expression. |
| `var f = x -> x + 1` | `Function<Integer,Integer> f = x -> x + 1` | A lambda needs a target type. |
| `(var x, String y) -> ...` | `(x, y) -> ...` or declare all with types | Do not mix `var` and explicit types. |

Distinguish semicolon placement in valid cases:

```java
Function<Integer, Integer> a = n -> n * 2;
Function<Integer, Integer> b = n -> { return n * 2; };
Consumer<Integer> c = n -> { System.out.println(n); };
```

In `a`, the single `;` terminates the assignment statement. In `b`, the `;` after `return n * 2` is inside the block, and the `;` after `}` terminates the declaration statement. With an expression body, do not add a `;` before the enclosing syntactic construct (such as a `map(...)` call) ends.

## 9. Guidelines for Modern Code

- **Zero parameters**: always `() -> ...`.
- **One inferred parameter**: prefer `value -> ...`, or `(value) -> ...` when formatting requires.
- **Multiple parameters**: use `(first, second) -> ...`; pick names reflecting roles.
- **Explicit parameter types**: must use parentheses and declare types consistently for all parameters.
- **Short, clear result expression**: choose an expression body and let Java return the value automatically.
- **Multiple steps or conditions**: choose a block body, paying attention to `return` and all branches.
- **Target interface**: prefer standard `java.util.function` interfaces matching the signature; use primitive-specialized interfaces to avoid unnecessary boxing.
- **Java 8 compatibility**: do not use the Java 11+ `var` parameter syntax in code that must compile for Java 8. All other lambda syntaxes in this lesson remain valid in newer Java versions.

### Self-Check Questions

1. Why is `name -> name.trim()` valid while `String name -> name.trim()` is invalid?
2. When is `() -> service.call()` valid for `Runnable` even though `call()` may return a value?
3. Why is the block `n -> { if (n > 0) return n; }` insufficient for `Function<Integer,Integer>`?
4. Write two equivalent lambdas using `Function<Integer,Integer>`: one with an expression body and one with a block body.
5. How does the target type help the compiler infer parameter count, parameter types, and return type?

**Takeaway:** the parameter list must be compatible with the target functional interface; the exact separator is `->`; the body is either **an expression** or **a block**. An expression body can return a value automatically, whereas a block body requires an explicit `return` when the contract expects a result. This knowledge applies directly in modern Java.
